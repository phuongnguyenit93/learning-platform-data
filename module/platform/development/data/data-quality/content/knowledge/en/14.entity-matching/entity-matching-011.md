# Choosing Representative Values When Consolidating Records

**Chapter:** Entity Matching  
**Module:** `DATA_QUALITY`

One person has three profiles: CRM records full name **"Nguyễn Thị Mai"**, the sales app records **"Nguyen Thi Mai"**, and Support records **"Mai Nguyễn"**. All three may point to the same customer entity. Yet once confirmed as the **same person**, which **name** should the system display, which **phone number** should it pick, which **address** should it keep, and what should happen if two sources supply **conflicting birth dates**?

A common yet dangerous shortcut is taking the **most recently updated row** and copying every attribute into the "golden profile". That can replace a verified legal name with a user nickname, overwrite a shipping address with a billing address, resurrect a revoked phone number, or erase source provenance.

In data governance, picking the value that represents an attribute across linked records is called **survivorship** or **attribute-level mastering**. A "golden record" is a **governed representation** of an entity, not whichever source row happened to win a timestamp race.

This lesson explains how to select representative values by **usage purpose, source reliability, verification status, temporal validity, conflicts, privacy, and auditability**. It connects directly to `DATA_QUALITY`: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, profiling, rules and metrics, error-record handling, and pipeline monitoring with SQL/Java.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **identifying the same entity (matching/linkage)**, **consolidating information (merging/mastering)**, and **selecting representative values (survivorship)**.
2. Build value-selection policies **per attribute and usage purpose**, rather than defaulting to one source row for everything.
3. Classify values as **valid, missing, placeholder, unverified, revoked, conflicting, expired, and explicitly cleared** before selecting.
4. Apply source priority, verification evidence, recency, and effective intervals under a **deterministic, versioned** rule.
5. Separate **unresolved conflicts** from cases yielding a single clear winner; avoid arbitrarily picking via `MAX(updated_at)`.
6. Write PostgreSQL queries to profile candidates, determine authoritative sources, detect conflicts, and publish results with **provenance**.
7. Write Java 17+ to model `SELECTED`, `CONFLICT_REVIEW`, and `NO_ELIGIBLE_VALUE` states without losing evidence.
8. Design tests, metrics, human review, rollback, and idempotent recovery for golden records.

## 1. Matching Alone Does Not Yield a Correct Golden Record

### 1.1. Three distinct decisions

| Stage | Question to answer | Output | Risk if stages are conflated |
| --- | --- | --- | --- |
| **Entity matching** | Do two records belong to the same entity? | Linked pair and evidence; `CONFIRMED_LINK` or review. | Merging two distinct people just from matching email/phone/name. |
| **Entity resolution** | Which records belong to the same entity group and is the group consistent? | `entity_id` and confirmed member list. | Transitively chaining predicted pairs into bad clusters. |
| **Survivorship/mastering** | For a **specific attribute**, which value should be served at the point of use? | Representative value, source, evidence, policy, and status. | Overwriting all fields with latest row, hiding conflicts. |

**Prerequisite:** run survivorship only on **link groups confirmed under policy**. A pair still at `CANDIDATE` or `MATCH_REVIEW` **lacks authority** to blend two individuals' personal data into one golden record.

Example:

~~~text
Entity E-100 (confirmed same PERSON within tenant A)
  ├─ CRM / C-017
  ├─ APP / U-552
  └─ SUPPORT / S-443

Independent per-field decisions:
  legal_name   <- CRM / C-017
  mobile_phone <- APP / U-552
  ship_address <- APP / U-552 (per effective timestamp)
  birth_date   <- CONFLICT_REVIEW
~~~

Do not infer from this diagram that all data across the three sources is accurate. One source can be **authoritative for legal name** yet **weak for shipping address**; another can hold the freshest phone number while lacking authority over tax info.

### 1.2. Define golden record grain and scope

| Object | Typical grain | Appropriate consolidation |
| --- | --- | --- |
| `raw_ingest` | One physical receipt; retries may repeat. | Keep raw/audit; **never pick a winner** from retries. |
| `source_customer` | One record per tenant, source system, source ID. | Preserve original and versions; do not delete after linking. |
| `master_person` | One PERSON entity per identity contract. | Select representative **per field**, with lineage. |
| `customer_contact_history` | One contact point per effective interval. | Pick **currently effective contact**, preserving history. |
| `order_facts` | One logical transaction by business key. | **Never** "merge" orders merely because customers linked. |
| `customer_preference` | One choice/consent for a specific purpose. | Enforce consent, revocation, and timestamps; never resurrect old opt-ins. |

If sources share `customer_id=17` across two tenants, keys must include **tenant/namespace**. Consolidation is valid only within the proper **identity scope** and approved data-processing boundaries.

### 1.3. A golden record is a revisable view, not "absolute truth"

A selected value may be the best choice **given what was known at `as_of`**, rather than absolute truth. When new verification arrives, information is revoked, or a link is found erroneous, the system must:

- Know **where the old value came from and why it was chosen**.
- Record **rule version, snapshot, timestamp, and approver**.
- Recompute impacted fields without deleting raw evidence.
- Support controlled **replay, restatement, and split/unmerge** of entity groups.

## 2. No Single "Latest Record Wins" Rule Fits Every Field

### 2.1. Common survivorship strategy families

| Strategy | Valid applicability | Main risk |
| --- | --- | --- |
| **Per-field authoritative source** (*source authority*) | Sources approved for legal names, tax IDs, pricing, identifiers. | A source authoritative for one field may not be for another. |
| **Verified value** | Phone/email with verified ownership for the right purpose and still valid. | Stale verification or shared accounts do not prove current truth. |
| **Currently effective value** | Address, customer tier, contract status carrying valid time. | Substituting `updated_at` for valid time corrupts history. |
| **Newer value among equal-authority sources** | Only with a contract defining **newer supersedes older** and reliable revision/order. | Two equal-rank sources disagreeing cannot be resolved by arrival time. |
| **More complete value** | Structured address components, product descriptions. | Longer strings are not automatically more accurate; can include noise. |
| **Conditional consensus** | Multiple **independent** sources agree with zero strong conflicts. | Data may be synced/copied from one origin, creating fake consensus. |
| **Recomputed from business ledger** | Balances, loyalty points, total revenue from transaction ledgers. | Picking a pre-existing number by "latest" breaks accounting invariants. |
| **Human review / approved override** | High-consequence conflicts, unclear sources, or required sign-off. | Overrides lacking expiry/owner persist indefinitely. |
| **Select nothing** | Lacking evidence, no valid value, or active deletion order. | Fabricating placeholder values masks completeness and rights violations. |

**General rule:** select per **attribute contract**, never by "highest-scoring entire row". If scoring is used, it also needs evidence, weight versions, tie handling, and review thresholds.

### 2.2. Illustrative per-field policy for PERSON

| Canonical field | Usage purpose | Illustrative policy |
| --- | --- | --- |
| `legal_name` | Contracts / legal docs | Prefer verified identity/KYC source, then evidenced CRM. Self-entered display names never overwrite. |
| `display_name` | Greeting UI | May prefer user-chosen display name **if policy-compliant**, independent of legal name. |
| `birth_date` | Birth-date verification | Prefer authoritatively verified evidence; two differing verified DOBs → review. |
| `mobile_phone` | Contact / SMS | Prefer ownership-verified phone, **currently valid**, matching contact type and consent. |
| `primary_email` | Contact / email | Separate parsing, ownership verification, unsubscribe/consent status; never pick revoked emails. |
| `shipping_address` | Delivery | Choose address effective for **the specific order/delivery point**, never apply current address to historical orders. |
| `tax_identifier` | Tax / legal entity | Authoritative registry source; distinguish PERSON/ORGANIZATION and access rights. |
| `loyalty_balance` | Current points | Compute from complete/unique/reconciled transaction ledger; never pick "latest updated" number. |
| `marketing_consent` | Data usage rights | Enforce consent laws and **revocations**; never resurrect `TRUE` from old profiles. |

This is a **training policy**, not a default rule for every company. Business owners must confirm authoritative sources, thresholds, effective windows, and access permissions per field.

### 2.3. Older values are not necessarily wrong; newest values are not necessarily right

A DOB verified in 2022 can still be valid in 2026. A phone verified in 2022 may have changed owners. Thus **data age** matters only when a field has freshness requirements:

- `legal_name`: relatively stable, though name-change evidence still needs tracking.
- `phone`: check `verified_at` or `ownership_valid_to` and policy expiry.
- `address`: distinguish `billing`, `shipping`, residential address, and effective dates.
- `account_status`: track status events and reliable sequence/commit order, not merely ingestion clock.

Never apply one fixed `max_age_days` across every field, and never equate `source_updated_at` (when any column on a source row changed) with `field_verified_at`.

## 3. Preparing Data Before Selecting Values

### 3.1. Three value layers must be stored separately

~~~text
raw_value         = "  NGUYỄN   THỊ  MAI "
canonical_value   = "Nguyễn Thị Mai"
comparison_key    = "nguyen thi mai"    # weak, for candidate search
normalization_ver = "PERSON-NAME-v3"
~~~

- **Raw** is source evidence.
- **Canonical** is the standardized representation per data contract and field semantics.
- **Comparison/weak blocking key** may fold diacritics or lose detail, and **must never be chosen as the representative value** for legal names.

If canonicalization changes, version it and re-evaluate; two records "matching on weak key" do not prove their canonical values agree.

### 3.2. Classifying value states

| State | Example | Eligible for auto-selection? |
| --- | --- | --- |
| `VALID` | Full Y-M-D DOB parsed cleanly, permitted by source. | **Potentially**, depending on trust, validity, and policy. |
| `MISSING` | NULL or attribute omitted. | **No**; never treat as evidence "two people match". |
| `PLACEHOLDER` | `"UNKNOWN"`, `"N/A"` per field/source registry. | No; never let a placeholder win via "recently updated". |
| `INVALID_FORMAT` | DOB `2026-02-30`, malformed phone. | No; route to validity rules. |
| `UNVERIFIED` | Syntactically valid email lacking owner confirmation. | Only if policy permits, tagged with appropriate confidence. |
| `VERIFIED` | Phone/email with currently valid verification evidence. | Eligible, **not guaranteed valid forever**. |
| `REVOKED` | Phone reported as no longer belonging to user. | No, unless independently re-verified. |
| `EXPLICITLY_CLEARED` | Subject cleared phone via valid action. | **Never re-select an old value** just because new data is missing. |
| `ERASURE_REQUIRED` | Approved deletion/processing-restriction request. | Must obey dedicated suppression/erasure workflow. |
| `CHECK_ERROR` | Failed to load source metadata, registry, or snapshot. | Never PASS; retry/isolate. |

**Missing data differs from intentional deletion.** In many apps, NULL carries at least three meanings: *unknown*, *not applicable*, and *user requested deletion*. Collapsing them into one NULL and "backfilling from an older source" violates business semantics and privacy.

### 3.3. Field-specific validation

| Field | Checks required before scoring/selection |
| --- | --- |
| Name | Unicode NFC, whitespace, contract length, never use diacritic-folded weak key as canonical. |
| Birth date | Parse `DATE` per source format, separate `YEAR_ONLY` from full date; never pad 01/01. |
| Email | Domain/syntax per validator, verification status and contact permissions; never strip `+tag` across all providers by default. |
| Phone | Parse to E.164 with justified country, verification/time window, reassignment/revocation status. |
| Address | Type `billing/shipping/legal`, country, components, valid time, and business unit. |
| Identifier code | Namespace, length, checksum if applicable, issuer, access rights/reuse potential. |
| Balance/total points | Calculation definition, expected ledger, transaction status, and version. |

**Format validity does not equal accuracy**: an email with `@` and an E.164 phone may no longer belong to that person. Each source must supply verification/effective metadata so selection is evidenced.

## 4. Explainable Priority Rules

### 4.1. Lock a per-field decision function

For entity \(e\), field \(f\), and evaluation time \(t\), let \(C(e,f,t)\) be candidates passing eligibility:

\[
\begin{aligned}
C(e,f,t)=\{c: {}&
\operatorname{memberConfirmed}(c,e)\\
&\land \operatorname{validForField}(c,f)\\
&\land \operatorname{permittedSource}(c,f)\\
&\land \operatorname{validAt}(c,t)\\
&\land \operatorname{recordedAsOf}(c,t)\\
&\land \operatorname{verificationRequirementsMet}(c,f,t)\}.
\end{aligned}
\]

Each candidate carries an owner-approved **authority rank** \(r(c,f)\): **smaller** numbers mean **higher** priority.

\[
r_\min=\min_{c\in C(e,f,t)}r(c,f),
\quad
T=\{c\in C(e,f,t):r(c,f)=r_\min\}.
\]

Then:

1. **No candidates:** `NO_ELIGIBLE_VALUE`; never fabricate a value.
2. **Top-ranked candidates share one canonical value:** `SELECTED`. Pick one representative evidence record in a **deterministic, versioned** order while retaining all agreeing sources.
3. **Two or more distinct canonical values at top rank:** `CONFLICT_REVIEW`. Never let latest update date silently resolve it.
4. **Valid suppression/erasure order present:** apply **`SUPPRESSED` before** any selection; never backfill from old versions.
5. **Snapshot/registry error:** `CHECK_ERROR`; never substitute an empty candidate list.

This is a **cautious teaching policy**, not a rule that every disagreement requires human review. Systems may grant one source absolute priority or break ties by **source revision** under an explicit contract; log reasons and test thoroughly.

### 4.2. "Latest value" requires defining "latest"

| Timestamp | What it measures | Automatically suitable for survivorship? |
| --- | --- | --- |
| `source_updated_at` | When source record changed (could be an unrelated column). | **No**, unless you know which field changed. |
| `attribute_effective_from` | When the attribute value took business effect. | Often critical for address/status. |
| `verified_at` | When value/ownership was verified. | Critical for phone/email; may need verification age limits. |
| `recorded_at` | When warehouse/mastering received the observation. | Used to reproduce `as_of`, **not** proof a value is more accurate. |
| `event_at` | When business event occurred. | Needs trustworthy clock/zone; do not replace with ingest time. |
| `as_of` | Cutoff of data allowed for the decision. | Must stay consistent across the evaluation run. |

**Do not use `MAX(source_updated_at)` across all fields**, especially when sources lack synchronized clocks or run backfills. A record ingested today could describe an address that expired last year.

### 4.3. Deterministic ordering without hiding conflicts

When **equal-rank sources agree on the canonical value**, picking the smallest observation ID or most recent `recorded_at` as *representative evidence* is fine. That **only** selects one provenance pointer because **the value itself is unanimous**.

When **equal-rank sources disagree on the canonical value**, picking the newer one as the selected value is a **conflict-resolution rule**, not a harmless tie-breaker. Apply it only with an explicit contract such as "source X emits monotonically increasing revisions where newer supersedes older", backed by version and valid-time checks.

### 4.4. When can a "first non-null fallback" rule be used?

If the highest-priority source **lacks** usable data, a lower-ranked source may supply a fallback. Yet you must distinguish:

- Top source **MISSING**: fallback may be allowed per policy.
- Top source **UNVERIFIED**: fallback may be allowed if verification is required.
- Top source **EXPLICITLY_CLEARED/ERASURE_REQUIRED**: **never** fall back to resurrect cleared data.
- Top source **CHECK_ERROR**: never treat as MISSING to fall back if the contract requires that source to be available.

## 5. Running Example: One Entity, Multiple Fields, Multiple Sources

These records have already matched to `entity_id=E-100` in **tenant A**, with `CONFIRMED_LINK` evidence at snapshot `ER-SNAP-20261205`. This is synthetic training data, not real personal information.

### 5.1. Data from three sources

| Source / record | legal_name | phone | email | shipping_address |
| --- | --- | --- | --- | --- |
| CRM / C-017 | Nguyễn Thị Mai — **KYC verified** | `+84901111222` — verified **2024** | `mai.old@example.test` — verified | `12 Đường A` — valid until Nov 30 |
| APP / U-552 | Nguyen Thi Mai — self-reported | `+84903334444` — verified **Nov 25, 2026** | `mai.new@example.test` — verified | `58 Đường B` — valid from Dec 01 |
| SUPPORT / S-443 | Mai Nguyễn — from support ticket | Old unverified number | Unverified ticket email | None |

Evaluated at `as_of=05/12/2026 12:00+07`, under illustrative policy:

| Field | Policy | Sound outcome |
| --- | --- | --- |
| `legal_name` | CRM/KYC highest priority; requires evidence. | **Nguyễn Thị Mai** from CRM. |
| `mobile_phone` | Consider only phones verified within **180 days**, still valid. | **`+84903334444`** from APP if consent/verification valid. |
| `shipping_address` | Proper address type, valid at `as_of`. | **`58 Đường B`** from APP; never retroactively apply to past orders. |
| `primary_email` | Two verified sources of **equal authority rank** with differing values require supersession proof. | **CONFLICT_REVIEW** if unclear which supersedes which. |
| `birth_date` | Two equal-authority sources with differing birth dates. | **CONFLICT_REVIEW**; do not pick later-updated date. |
| `loyalty_balance` | Must recompute from reconciled transaction ledger. | **DERIVED_PENDING/COMPUTED**, never copy raw balance from one record. |

**A golden record can select three fields while leaving two in review.** You do not have to "resolve every field" to persist an entity, yet consumers must see which fields are eligible.

### 5.2. Why not copy the entire APP row?

APP happens to have the freshest verified phone and current address, yet APP's display name is self-reported. Picking APP as the "winning record" loses **CRM's KYC-verified `legal_name`**. Picking CRM as the winning record sends SMS to a **2024 phone number** and ships to an expired address.

The solution is **per-field** selection with metadata:

~~~text
entity_id                  = E-100
field_name                 = mobile_phone
selected_value             = +84903334444
source_system              = APP
source_record_id           = U-552
source_observation_id      = 8103
verification_evidence_ref  = secured:verify/...
valid_from                 = 2026-11-25T00:00:00+07:00
as_of                      = 2026-12-05T12:00:00+07:00
source_snapshot_id         = ER-SNAP-20261205
survivorship_policy_ver    = SV-v1
normalization_version      = PHONE-E164-v2
selection_state            = SELECTED
~~~

In practice, **do not write full phones/emails or verification codes into public operational logs**; this shows structure only. Production outputs need access control and tokenization/masking where appropriate.

## 6. Conflicts Are More Than "Two Unequal Strings"

### 6.1. Comparing canonical values meaningfully

| Pair of values | Assessment |
| --- | --- |
| `" NGUYỄN  THỊ  MAI "` and `"Nguyễn Thị Mai"` | Can yield identical canonical name after NFC/whitespace, **if** transform is approved. |
| `"Nguyen Thi Mai"` and `"Nguyễn Thị Mai"` | Weak keys may match, yet legal names **must not be auto-equated purely by diacritic folding**. |
| `0903334444` and `+84903334444` | Can represent the same E.164 number given verified country hint and parse. |
| `mai+shop@example.test` and `mai@example.test` | Not assumed equal by default; alias rules are **provider-specific**. |
| `1993-05-12` and `1993-12-05` | Different ISO birth dates; may be swapped day/month, must investigate. |
| `58 Đường B` shipping and `12 Đường A` billing | Different **address types**, not necessarily a conflict. |
| NULL phone in one source, populated in another | **Missing** is neither "different" nor "agreed to restore". |

### 6.2. Attribute conflict vs. identity conflict

**Attribute conflict:** two records are confirmed as the same person yet disagree on a field value. Causes include temporal change, typos, aliases, or unsynced sources.

**Identity conflict:** two records believed to be the same person receive new evidence indicating they may be **different people**. Stop picking winning fields for a golden record; **pause/revoke the link** and inspect splitting.

For instance, two independent, authoritatively issued IDs conflicting inside one `entity_id` should trigger `IDENTITY_REVIEW`, rather than picking whichever ID "fits a rule" and discarding the other.

### 6.3. Consensus does not prove independence

Three systems showing the same DOB are not necessarily three independent proofs: APP and SUPPORT may both sync from CRM. Using majority vote without **data lineage** turns one typo in CRM into "3/3 sources agree".

To leverage consensus, track which source **originated** the data, which **synced** it, when evidence was verified, whether strong conflicts exist, and how source independence is weighted.

## 7. Data Model and Illustrative Policy

Subsequent PostgreSQL queries assume this model:

~~~text
entity_memberships (
    tenant_id TEXT,
    entity_id TEXT,
    source_system TEXT,
    source_record_id TEXT,
    source_snapshot_id TEXT,
    membership_state TEXT          -- CONFIRMED / REVIEW / REJECTED
)

source_attribute_values (
    observation_id BIGINT,         -- unique, immutable
    tenant_id TEXT,
    source_system TEXT,
    source_record_id TEXT,
    source_snapshot_id TEXT,
    field_name TEXT,
    raw_value TEXT,                -- access-controlled store
    canonical_value TEXT,
    value_state TEXT,              -- VALID / MISSING / INVALID / ...
    verification_state TEXT,       -- VERIFIED / UNVERIFIED / REVOKED
    verified_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,          -- NULL: open upper bound per contract
    recorded_at TIMESTAMPTZ,
    normalization_version TEXT
)

field_source_policy (
    tenant_id TEXT,
    field_name TEXT,
    source_system TEXT,
    policy_version TEXT,
    authority_rank INTEGER,        -- smaller number = higher priority
    require_verified BOOLEAN,
    max_verified_age_days INTEGER, -- NULL: no age limit
    normalization_version TEXT
)

field_suppressions (
    tenant_id TEXT,
    entity_id TEXT,
    field_name TEXT,
    source_snapshot_id TEXT,
    action_state TEXT,             -- SUPPRESS_APPROVED / ...
    effective_from TIMESTAMPTZ,
    effective_to TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ
)
~~~

**Data assumptions:**

1. `entity_memberships` holds links at a **finalized snapshot**; the same `(tenant, source, source_record, snapshot)` must not point to two different `entity_id`s. Check uniqueness and link quality separately.
2. `source_attribute_values` stores attribute observations/versions; `observation_id` is unique. `canonical_value` matches the field's **normalization_version**.
3. `valid_from/valid_to` represent **business valid time**, interval **[start,end)**; `recorded_at` is when the system stored it. This example omits `recorded_to`; reproducing past snapshots accurately relies on **immutable snapshots** with pinned IDs rather than reading arbitrary live current tables.
4. `field_source_policy` is approved by the Data Owner and has **one policy row** per `(tenant, field, source, policy_version)`.
5. For fields requiring verification, `verified_at` must be evidenced, **not in the future relative to `as_of`**, and within any policy age limit.
6. `field_suppressions` stores **approved, effective suppression actions**, not arbitrary source NULLs. Production systems also track **record-time end, decision revocations, and approval history** when full bitemporal reconstruction is required.
7. Sensitive fields such as consent, legal IDs, or ledger balances may need **specialized processors outside generic TEXT selection rules**. Never let generic SQL replace their legal semantics.

### 7.1. Three versions must stay separate

| Version | What it determines |
| --- | --- |
| `source_snapshot_id` | Which records/links were **known at that evaluation run**. |
| `normalization_version` | Under **which transformation** raw values became canonical. |
| `policy_version` | Under **which rules** source priority, verification/freshness, and ties were resolved. |

Storing only `entity_id + golden_value` cannot explain why yesterday showed phone A and today shows phone B.

### 7.2. Handle fields missing from policy

A field lacking a row in `field_source_policy` is **`POLICY_MISSING/CHECK_ERROR`**, not simply `NO_ELIGIBLE_VALUE`. Suppressed fields must be handled before selection. When a source experiences connectivity failure, **do not emit new decisions** from an incomplete set of sources and call them complete.

## 8. PostgreSQL: Profiling Candidates and Validating Contracts

### 8.1. Counts by state and source

~~~sql
SELECT
    tenant_id, source_system, field_name,
    COUNT(*) AS attribute_observations,
    COUNT(*) FILTER (
        WHERE value_state = 'VALID'
          AND canonical_value IS NOT NULL
          AND BTRIM(canonical_value) <> ''
    ) AS valid_nonempty_values,
    COUNT(*) FILTER (
        WHERE value_state = 'MISSING'
    ) AS missing_values,
    COUNT(*) FILTER (
        WHERE value_state IN ('PLACEHOLDER','INVALID_FORMAT')
    ) AS invalid_or_placeholder,
    COUNT(*) FILTER (
        WHERE verification_state = 'VERIFIED'
    ) AS verified_observations,
    COUNT(*) FILTER (
        WHERE verification_state = 'REVOKED'
    ) AS revoked_observations,
    COUNT(DISTINCT canonical_value) AS distinct_canonical_values
FROM source_attribute_values
WHERE source_snapshot_id = 'ER-SNAP-20261205'
GROUP BY tenant_id, source_system, field_name
ORDER BY tenant_id, field_name, attribute_observations DESC;
~~~

**Note:** `COUNT(DISTINCT canonical_value)` ignores NULL; never use it instead of counting missingness. Results count **observations**, not entities or selected values. One record with multiple revisions can emit multiple observations if snapshot/valid time are not filtered properly.

### 8.2. Check whether one source record maps to multiple entities

~~~sql
SELECT
    tenant_id, source_system, source_record_id,
    COUNT(DISTINCT entity_id) AS confirmed_entities,
    COUNT(*) AS membership_rows
FROM entity_memberships
WHERE source_snapshot_id = 'ER-SNAP-20261205'
  AND membership_state = 'CONFIRMED'
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(DISTINCT entity_id) > 1
    OR COUNT(*) > 1
ORDER BY confirmed_entities DESC, membership_rows DESC;
~~~

If the same record links to two `entity_id`s in the same snapshot, never publish golden records for those groups before verifying **identity**. Doing so risks leaking contacts between two people or duplicating data.

### 8.3. Check for duplicated or malformed policies

~~~sql
SELECT
    tenant_id, field_name, source_system, policy_version,
    COUNT(*) AS policy_rows,
    COUNT(*) FILTER (
        WHERE authority_rank IS NULL OR authority_rank < 1
           OR require_verified IS NULL
           OR normalization_version IS NULL
           OR BTRIM(normalization_version) = ''
           OR max_verified_age_days < 0
    ) AS invalid_policy_rows
FROM field_source_policy
WHERE policy_version = 'SV-v1'
GROUP BY tenant_id, field_name, source_system, policy_version
HAVING COUNT(*) > 1
    OR COUNT(*) FILTER (
        WHERE authority_rank IS NULL OR authority_rank < 1
           OR require_verified IS NULL
           OR normalization_version IS NULL
           OR BTRIM(normalization_version) = ''
           OR max_verified_age_days < 0
    ) > 0;
~~~

A duplicate policy row **multiplies candidate rows** on JOIN, skewing evidence counts. Production requires a **unique constraint** on `(tenant_id,field_name,source_system,policy_version)` plus NOT NULL/check constraints rather than relying solely on profiling queries.

## 9. PostgreSQL: Selecting Values by Policy and Blocking Conflicts

### 9.1. Rules of the example

Set:

~~~text
source_snapshot_id = ER-SNAP-20261205
survivorship_rule   = SV-v1
as_of               = 2026-12-05 12:00:00+07
~~~

Eligible candidates must:

- Belong to a **CONFIRMED member** at the right snapshot and tenant.
- Have a **VALID, non-empty** canonical value matching the policy's normalization version.
- Be recorded **no later than as-of** and lie within valid-time at `as_of`.
- Not have revoked verification; for fields requiring verification, status must be VERIFIED with `verified_at` within age limits.
- Originate from a source allowed by field policy.

If an approved suppression exists for the entity/field at as-of, the result must be **SUPPRESSED** ahead of any candidate. If no candidate qualifies, return `NO_ELIGIBLE_VALUE`; if two distinct canonical values tie at top rank, return `CONFLICT_REVIEW`.

### 9.2. SQL computing results without last-write-wins

~~~sql
WITH params AS (
    SELECT
        'ER-SNAP-20261205'::text AS snapshot_id,
        'SV-v1'::text AS policy_version,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
entities AS (
    SELECT DISTINCT m.tenant_id, m.entity_id
    FROM entity_memberships AS m
    CROSS JOIN params AS x
    WHERE m.source_snapshot_id = x.snapshot_id
      AND m.membership_state = 'CONFIRMED'
),
fields AS (
    SELECT DISTINCT p.tenant_id, p.field_name
    FROM field_source_policy AS p
    CROSS JOIN params AS x
    WHERE p.policy_version = x.policy_version
),
suppressed AS (
    SELECT DISTINCT
        s.tenant_id, s.entity_id, s.field_name
    FROM field_suppressions AS s
    CROSS JOIN params AS x
    WHERE s.source_snapshot_id = x.snapshot_id
      AND s.action_state = 'SUPPRESS_APPROVED'
      AND s.recorded_at <= x.as_of
      AND s.effective_from <= x.as_of
      AND (s.effective_to IS NULL
           OR x.as_of < s.effective_to)
),
eligible AS (
    SELECT
        m.tenant_id, m.entity_id, a.field_name,
        a.canonical_value,
        a.observation_id, a.source_system,
        a.recorded_at, p.authority_rank
    FROM entity_memberships AS m
    JOIN source_attribute_values AS a
      ON a.tenant_id = m.tenant_id
     AND a.source_system = m.source_system
     AND a.source_record_id = m.source_record_id
     AND a.source_snapshot_id = m.source_snapshot_id
    JOIN field_source_policy AS p
      ON p.tenant_id = a.tenant_id
     AND p.field_name = a.field_name
     AND p.source_system = a.source_system
     AND p.normalization_version = a.normalization_version
    LEFT JOIN suppressed AS suppression
      ON suppression.tenant_id = m.tenant_id
     AND suppression.entity_id = m.entity_id
     AND suppression.field_name = a.field_name
    CROSS JOIN params AS x
    WHERE m.source_snapshot_id = x.snapshot_id
      AND m.membership_state = 'CONFIRMED'
      AND p.policy_version = x.policy_version
      AND suppression.entity_id IS NULL
      AND p.authority_rank >= 1
      AND p.require_verified IS NOT NULL
      AND a.value_state = 'VALID'
      AND a.canonical_value IS NOT NULL
      AND BTRIM(a.canonical_value) <> ''
      AND a.recorded_at IS NOT NULL
      AND a.recorded_at <= x.as_of
      AND a.valid_from IS NOT NULL
      AND a.valid_from <= x.as_of
      AND (a.valid_to IS NULL OR x.as_of < a.valid_to)
      AND a.verification_state IN ('VERIFIED', 'UNVERIFIED')
      AND (
          p.require_verified = FALSE
          OR (
              a.verification_state = 'VERIFIED'
              AND a.verified_at IS NOT NULL
              AND a.verified_at <= x.as_of
              AND (
                  p.max_verified_age_days IS NULL
                  OR a.verified_at >=
                     x.as_of -
                     MAKE_INTERVAL(days => p.max_verified_age_days)
              )
          )
      )
),
ranked AS (
    SELECT
        e.*,
        MIN(authority_rank) OVER (
            PARTITION BY tenant_id, entity_id, field_name
        ) AS best_authority_rank
    FROM eligible AS e
),
top_candidates AS (
    SELECT *
    FROM ranked
    WHERE authority_rank = best_authority_rank
),
top_summary AS (
    SELECT
        tenant_id, entity_id, field_name,
        COUNT(*) AS supporting_observations,
        COUNT(DISTINCT canonical_value) AS distinct_top_values,
        ARRAY_AGG(observation_id ORDER BY observation_id)
            AS evidence_ids
    FROM top_candidates
    GROUP BY tenant_id, entity_id, field_name
),
preferred_evidence AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, entity_id, field_name
            ORDER BY recorded_at DESC, observation_id DESC
        ) AS evidence_rank
    FROM top_candidates AS t
)
SELECT
    e.tenant_id, e.entity_id, f.field_name,
    CASE
        WHEN s.entity_id IS NOT NULL
            THEN 'SUPPRESSED'
        WHEN t.entity_id IS NULL
            THEN 'NO_ELIGIBLE_VALUE'
        WHEN t.distinct_top_values > 1
            THEN 'CONFLICT_REVIEW'
        ELSE 'SELECTED'
    END AS selection_state,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.canonical_value
        ELSE NULL
    END AS selected_value,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.observation_id
        ELSE NULL
    END AS chosen_observation_id,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.source_system
        ELSE NULL
    END AS chosen_source_system,
    CASE WHEN s.entity_id IS NULL
         THEN t.supporting_observations
         ELSE NULL END AS supporting_observations,
    CASE WHEN s.entity_id IS NULL
         THEN t.distinct_top_values
         ELSE NULL END AS distinct_top_values,
    CASE WHEN s.entity_id IS NULL
         THEN t.evidence_ids
         ELSE NULL END AS evidence_ids
FROM entities AS e
JOIN fields AS f
  ON f.tenant_id = e.tenant_id
LEFT JOIN suppressed AS s
  ON s.tenant_id = e.tenant_id
 AND s.entity_id = e.entity_id
 AND s.field_name = f.field_name
LEFT JOIN top_summary AS t
  ON t.tenant_id = e.tenant_id
 AND t.entity_id = e.entity_id
 AND t.field_name = f.field_name
LEFT JOIN preferred_evidence AS w
  ON w.tenant_id = e.tenant_id
 AND w.entity_id = e.entity_id
 AND w.field_name = f.field_name
 AND w.evidence_rank = 1
ORDER BY e.tenant_id, e.entity_id, f.field_name;
~~~

**Reading the output accurately:**

1. `entities` locks linked groups. `fields` lists fields configured in `SV-v1`. A required field **missing from policy** must be caught by a registry completeness rule **outside this query**.
2. `eligible` filters by **source scope, normalization version, valid time, recorded time, and verification/freshness**. A record ingested today that expired yesterday does not automatically win.
3. `MIN(authority_rank)` picks the top source rank. Within that rank, `COUNT(DISTINCT canonical_value)` checks whether there is truly **one** value or multiple differing values.
4. `ROW_NUMBER()` picks **one representative evidence pointer** among equal-ranked candidates. **It is never used to resolve conflicts**, because `selected_value` is emitted only when `distinct_top_values=1`.
5. `SUPPRESSED` is checked **before** any selection; `selected_value=NULL`. CTE `eligible` drops suppressed fields early from scoring, and evidence IDs are omitted from normal output. For deletion/restriction orders, security layers must enforce access control and purge policies at read/write time rather than relying solely on a final `SELECT`.
6. `NO_ELIGIBLE_VALUE` does not mean sources truly lacked data: it may stem from unverified values, expiry, mismatched normalization versions, missing snapshots, or out-of-window valid times. Report exclusion reasons and coverage for investigation.
7. `CONFLICT_REVIEW` has no `selected_value`. Never wrap it in `COALESCE(w.canonical_value,'')` as a "temporary value".
8. `evidence_ids` stores audit IDs **in access-controlled storage**; for sensitive fields, never expose these values or evidence pointers through public APIs/logs.

**Design limits to keep in mind:**

- This query assumes **membership snapshots, policies, and suppression registries are complete**. If a mandatory source is unreadable, return `CHECK_ERROR`; never emit a normal-looking `NO_ELIGIBLE_VALUE`.
- `recorded_at` here is observation time with `<= as_of`; it **does not** reconstruct overwritten corrections without immutable snapshots or full recorded-time history.
- When `require_verified=FALSE`, the query ignores verification freshness for ranking; that is a **policy choice**. Rows with `verification_state='VERIFIED'` and future `verified_at` should also be caught by separate validity rules.
- `REVOKED` values are excluded, yet **explicit clear/erasure** must be governed by `field_suppressions`/dedicated data-rights flows. Never assume a `NULL` observation explains every deletion type.
- Equal-ranked sources may hold **multiple revisions of one field**. If snapshots are not cleanly pinned, conflicts can arise from overlapping valid-time versions; check source history before manual review.
- Valid-time datetimes are compared as `TIMESTAMPTZ`. Birth dates should use `DATE` without arbitrary timezone conversions.
- The query compares canonical text and therefore suits only **text-comparable canonical fields**. Monetary balances, multi-valued contact lists, consents, and sensitive IDs need dedicated types/policies.

### 9.3. Selection metrics need denominators

Suppose Section 9.2 outputs are written to a results table with `tenant_id`, `field_name`, `selection_state`, `snapshot_id`, and `policy_version`. An aggregation:

~~~sql
SELECT
    tenant_id, field_name,
    COUNT(*) AS evaluated_entity_fields,
    COUNT(*) FILTER (
        WHERE selection_state = 'SELECTED'
    ) AS selected,
    COUNT(*) FILTER (
        WHERE selection_state = 'CONFLICT_REVIEW'
    ) AS conflicts,
    COUNT(*) FILTER (
        WHERE selection_state = 'NO_ELIGIBLE_VALUE'
    ) AS no_eligible,
    COUNT(*) FILTER (
        WHERE selection_state = 'SUPPRESSED'
    ) AS suppressed,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE selection_state = 'SELECTED'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE selection_state <> 'SUPPRESSED'
            ), 0
        ), 2
    ) AS selection_rate_on_permitted_fields
FROM golden_field_decisions
WHERE snapshot_id = 'ER-SNAP-20261205'
  AND policy_version = 'SV-v1'
GROUP BY tenant_id, field_name
ORDER BY evaluated_entity_fields DESC;
~~~

**Denominator explanation:** `SUPPRESSED` is excluded from **publishable permitted fields**, not treated as "missing data to backfill". Even so, dashboards must display suppressed counts separately, and legal **restriction/erasure** mandates may prohibit retaining values in golden tables or general audits.

**Never** drop `CONFLICT_REVIEW` or `NO_ELIGIBLE_VALUE` from the denominator and call the remainder 100% golden-record completeness. When observation count is 0, `NULL` means "undefined", not 100%.

## 10. Persisting Golden Field Decisions for Reproducibility and Undo

### 10.1. Versioned decision storage model

~~~sql
CREATE TABLE golden_field_decisions (
    tenant_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    selection_state TEXT NOT NULL CHECK (
        selection_state IN (
            'SELECTED', 'NO_ELIGIBLE_VALUE',
            'CONFLICT_REVIEW', 'SUPPRESSED',
            'CHECK_ERROR', 'REVIEW_PENDING'
        )
    ),
    selected_value TEXT,
    chosen_observation_id BIGINT,
    decision_reason TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, entity_id, field_name,
        snapshot_id, policy_version
    ),
    CONSTRAINT chk_selected_payload CHECK (
        (
            selection_state = 'SELECTED'
            AND selected_value IS NOT NULL
            AND chosen_observation_id IS NOT NULL
        )
        OR (
            selection_state <> 'SELECTED'
            AND selected_value IS NULL
            AND chosen_observation_id IS NULL
        )
    )
);
~~~

**This is a teaching schema.** In real systems, never store all sensitive PII as freeform `TEXT` in one wide table lacking encryption/access controls. Store **references pointing into secure vaults** or controlled per-field/type tables; `selected_value` is illustrative only.

### 10.2. What does a decision trace require?

An auditable decision trace:

~~~text
entity_id / identity_cluster_version
field_name / usage_context
source_snapshot_id / as_of
policy_id / policy_version
normalization_version / source_data_contract
candidate_observation_refs / eliminated_reason_codes
source_authority_rank / verification_evidence_ref
selected_observation_ref (if SELECTED)
selection_state / decision_reason / conflict_reason
reviewer / approved_at / override_expiry (if any)
evaluated_at / downstream_publish_version
~~~

When rules change, create a **new snapshot/decision version**, compare before/after, and publish via change control. Never overwrite history so you cannot explain why a customer received an email at an old address.

### 10.3. Guarding against contention and race conditions

Suppose two jobs run concurrently:

1. Job A selects phone from APP.
2. Job B receives a phone revocation event from APP.
3. Job A writes the golden phone into the serving store **after** revocation was already accepted.

Use **versioning/transactions/optimistic concurrency** and re-check suppressions at the publish point. A `SELECT` valid at 10:00 does not guarantee the value is still publishable at 10:05.

Distinguish:

- **Source update** changing a field.
- **Revocation/consent/erasure** carrying dedicated priority.
- **Matching correction** altering `entity_id` membership.
- **Policy upgrade** changing source priority.

Any of these four events can trigger **recomputation and publish blocking** for affected fields.

### 10.4. Do not assume golden fields are just a copy of a master row

A master record can be a **materialized view** of selected fields, yet must retain per-field states. Example:

~~~text
E-100:
  legal_name:
    value = Nguyễn Thị Mai
    state = SELECTED
  mobile_phone:
    value = +84903334444
    state = SELECTED
  birth_date:
    value = NULL
    state = CONFLICT_REVIEW
  marketing_consent:
    value = NULL
    state = SUPPRESSED
~~~

Serving APIs must state which fields are **unavailable** or **not permitted for use**, rather than returning an unannotated struct that tempts downstream into silently `COALESCE`ing from elsewhere.

## 11. Java 17+: Selector with Verification Thresholds and Conflict Detection

The Java example below receives **permitted observations for an entity + field + snapshot** along with per-source policies. It checks effective intervals, recorded timestamps, and verification freshness, then selects by authority rank.

Its main purpose is illustrating **eligibility conditions and decision states**. In-memory Java does not replace durable database locks, privacy controls, and production concurrency mechanisms.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

enum ValueState {
    VALID, MISSING, INVALID, PLACEHOLDER, EXPLICITLY_CLEARED
}

enum VerificationState {
    VERIFIED, UNVERIFIED, REVOKED
}

enum DecisionState {
    SELECTED,
    CONFLICT_REVIEW,
    NO_ELIGIBLE_VALUE,
    SUPPRESSED
}

record SourceRule(
        String sourceSystem,
        int authorityRank,
        boolean requireVerified,
        Duration maxVerifiedAge) {}

record AttributeCandidate(
        String observationId,
        String sourceSystem,
        String canonicalValue,
        ValueState valueState,
        VerificationState verificationState,
        Instant verifiedAt,
        Instant validFrom,
        Instant validTo,
        Instant recordedAt) {}

record RankedCandidate(
        AttributeCandidate candidate,
        SourceRule rule) {}

record FieldDecision(
        DecisionState state,
        String selectedValue,
        String selectedObservationId,
        List<String> evidenceObservationIds,
        String reasonCode) {}

final class FieldSurvivorship {
    private static boolean hasText(String s) {
        return s != null && !s.isBlank();
    }

    private static boolean validAt(
            AttributeCandidate c, Instant asOf) {
        return c.validFrom() != null
                && !asOf.isBefore(c.validFrom())
                && (c.validTo() == null
                    || asOf.isBefore(c.validTo()));
    }

    private static boolean eligible(
            AttributeCandidate c,
            SourceRule r,
            Instant asOf) {
        if (c == null || r == null
                || !hasText(c.observationId())
                || !hasText(c.canonicalValue())
                || c.valueState() != ValueState.VALID
                || c.verificationState() == VerificationState.REVOKED
                || c.recordedAt() == null
                || c.recordedAt().isAfter(asOf)
                || !validAt(c, asOf)) {
            return false;
        }
        if (!r.requireVerified()) {
            return true;
        }
        if (c.verificationState() != VerificationState.VERIFIED
                || c.verifiedAt() == null
                || c.verifiedAt().isAfter(asOf)) {
            return false;
        }
        if (r.maxVerifiedAge() != null
                && c.verifiedAt().isBefore(
                    asOf.minus(r.maxVerifiedAge()))) {
            return false;
        }
        return true;
    }

    // approvedSuppression must be verified by field,
    // timestamp, tenant, snapshot, and permission before calling.
    static FieldDecision choose(
            List<AttributeCandidate> candidates,
            Map<String, SourceRule> rulesBySource,
            Instant asOf,
            boolean approvedSuppression) {
        if (candidates == null || rulesBySource == null
                || asOf == null) {
            throw new IllegalArgumentException(
                    "Missing snapshot/policy context");
        }
        if (approvedSuppression) {
            return new FieldDecision(
                    DecisionState.SUPPRESSED,
                    null, null, List.of(), "APPROVED_SUPPRESSION");
        }

        List<RankedCandidate> accepted = new ArrayList<>();
        for (AttributeCandidate c : candidates) {
            if (c == null || c.sourceSystem() == null) {
                continue;
            }
            SourceRule rule = rulesBySource.get(c.sourceSystem());
            if (rule == null) {
                // Source is not on the allowed list.
                continue;
            }
            if (rule.authorityRank() < 1) {
                throw new IllegalArgumentException(
                        "Invalid policy authority rank");
            }
            if (rule.maxVerifiedAge() != null
                    && rule.maxVerifiedAge().isNegative()) {
                throw new IllegalArgumentException(
                        "Negative verification-age policy");
            }
            if (eligible(c, rule, asOf)) {
                accepted.add(new RankedCandidate(c, rule));
            }
        }

        if (accepted.isEmpty()) {
            return new FieldDecision(
                    DecisionState.NO_ELIGIBLE_VALUE,
                    null, null, List.of(), "NO_ELIGIBLE_SOURCE_VALUE");
        }

        int bestRank = accepted.stream()
                .mapToInt(r -> r.rule().authorityRank())
                .min()
                .orElseThrow();

        List<RankedCandidate> top = accepted.stream()
                .filter(r -> r.rule().authorityRank() == bestRank)
                .toList();

        List<String> evidenceIds = top.stream()
                .map(r -> r.candidate().observationId())
                .sorted()
                .toList();

        long distinctValues = top.stream()
                .map(r -> r.candidate().canonicalValue())
                .distinct()
                .count();

        if (distinctValues > 1) {
            return new FieldDecision(
                    DecisionState.CONFLICT_REVIEW,
                    null, null, evidenceIds,
                    "TOP_AUTHORITY_VALUES_DISAGREE");
        }

        // Value is unanimous: pick representative evidence ID only.
        // recordedAt here never resolves disagreeing values.
        RankedCandidate representative = top.stream()
                .max(Comparator
                        .comparing(
                            (RankedCandidate r) ->
                                r.candidate().recordedAt())
                        .thenComparing(
                            r -> r.candidate().observationId()))
                .orElseThrow();

        return new FieldDecision(
                DecisionState.SELECTED,
                representative.candidate().canonicalValue(),
                representative.candidate().observationId(),
                evidenceIds,
                "ONE_VALUE_AT_TOP_AUTHORITY");
    }
}
~~~

### 11.1. States and limitations to understand

1. The method never selects `MISSING/INVALID/PLACEHOLDER/EXPLICITLY_CLEARED` as a value; however, **EXPLICITLY_CLEARED** must feed into an **authoritative suppression flow**, not simply be filtered out to fall back. `approvedSuppression` models that policy gate.
2. If no valid candidates exist, it returns `NO_ELIGIBLE_VALUE`. If two differing values tie at top rank, it returns `CONFLICT_REVIEW`—**never auto-picking the latest**.
3. `recordedAt` selects only the **observation ID** when canonical values already agree. It never makes one value more valid than another.
4. `maxVerifiedAge` measures elapsed time from verification evidence to `asOf`. It makes sense for phone/email per policy, not necessarily for DOB or name.
5. Candidate lists and policies must come from **the same snapshot, exact entity, tenant, field, and normalization version**, with authorized usage. This method **does not check** those invariants; the integration layer must guarantee them or return `CHECK_ERROR`.
6. `evidenceObservationIds` should hold reference IDs only; store PII details in access-controlled storage.
7. This Java code performs no DB updates, offers no concurrency protection against parallel writers, does not enforce legal consent/erasure, does not calculate balances, and does not handle cluster unmerges. Production needs transactions/versions/snapshots and domain-specific policies.
8. If a mandatory source fails or the policy registry cannot load, **never pass an empty list** into the function to get `NO_ELIGIBLE_VALUE`; classify `CHECK_ERROR` externally.

### 11.2. Simulation example

~~~java
Instant asOf = Instant.parse("2026-12-05T05:00:00Z");

Map<String, SourceRule> phonePolicy = Map.of(
        "CRM", new SourceRule(
                "CRM", 1, true, Duration.ofDays(180)),
        "APP", new SourceRule(
                "APP", 1, true, Duration.ofDays(180)));

List<AttributeCandidate> phoneCandidates = List.of(
        new AttributeCandidate(
                "obs-crm-01", "CRM", "+84901111222",
                ValueState.VALID, VerificationState.VERIFIED,
                Instant.parse("2024-02-01T00:00:00Z"),
                Instant.parse("2024-01-01T00:00:00Z"),
                null,
                Instant.parse("2026-12-01T00:00:00Z")),
        new AttributeCandidate(
                "obs-app-02", "APP", "+84903334444",
                ValueState.VALID, VerificationState.VERIFIED,
                Instant.parse("2026-11-25T00:00:00Z"),
                Instant.parse("2026-11-25T00:00:00Z"),
                null,
                Instant.parse("2026-12-02T00:00:00Z"))
);

FieldDecision result = FieldSurvivorship.choose(
        phoneCandidates, phonePolicy, asOf, false);

// result.state() == SELECTED
// result.selectedValue() == "+84903334444"
// obs-crm-01 fails the 180-day verification freshness requirement.
~~~

This is an **illustrative phone example** with UTC-standardized timestamps. Production rules must also account for **revoked numbers, ownership verification, contact consent, phone type, and effective dates**. A well-formatted phone number alone does not authorize sending SMS.

## 12. Human Review and Lifecycle-Managed Overrides

### 12.1. When is review needed?

| Situation | Recommendation |
| --- | --- |
| Two equal-ranked verified sources report different DOBs | `CONFLICT_REVIEW`, verify against authoritative source. |
| Legal name from KYC conflicts with approved registry | Review and verify source; never just pick the longer name. |
| One source record is linked to two entities | `IDENTITY_REVIEW` prior to any field selection. |
| Email/phone expired for a required field | `NO_ELIGIBLE_VALUE` or prompt contact update. |
| Deletion/restriction request exists | `SUPPRESSED`; compliance flow takes precedence before selection. |
| Values look valid yet one source missed a day of ingestion | `CHECK_ERROR/PENDING_SOURCE` per source SLA; do not publish ungrounded decisions. |
| Support indicates address changed after an order date | Keep history per valid time; never mutate delivered order address without valid correction. |

### 12.2. Controlled review workflow

1. Display **permitted candidate values**, statuses, sources, effective times, and evidence.
2. Show the field policy, authority ranks, elimination reasons per candidate, and conflicting equal-ranked values.
3. Authorized staff inspect **trusted sources**, avoiding personal guesswork.
4. Record **SELECTED / SUPPRESSED / NO_ELIGIBLE / UNLINK** and reason codes.
5. Store `reviewer_id`, `approved_at`, `evidence_ref`, `override_expiry` (if applicable), and tenant/entity/field/snapshot scope.
6. When an override expires, sources change, or an identity link reverses, trigger **re-evaluate**.
7. Provide **appeal, correction, and rollback** mechanisms aligned with business impact.

An eternal override leaves data **stale** even after sources fix mistakes. If an override reveals **two people were wrongly merged** rather than a single-field error, trigger an identity review first.

### 12.3. Do not let reviewers become an unverified data source

A review action can serve as **new prioritized evidence**, yet requires training, permissions, dual verification for high risk, and reviewer quality audits. Never let "someone clicked it" turn into unquestioned truth outside the reviewed source/evidence scope.

## 13. Selecting Golden Values by Valid Time and Bitemporal History

### 13.1. Present and history may pick two different values

Suppose:

~~~text
Address A: [2026-01-01, 2026-12-01)
Address B: [2026-12-01, ∞)

Order O-1 created: 2026-11-14
Order O-2 created: 2026-12-03
~~~

- When looking up the address **at O-1's creation**, use A if that was the valid, evidenced shipping address.
- When looking up the address **at O-2's creation**, use B.
- When showing the **current address** on Dec 05, B may be the representative value.

Changing O-1 to B merely because today's master holds B corrupts history. Separate `valid_time`, `recorded/system_time`, and evaluation `as_of`.

### 13.2. Selecting values does not mean "collapsing all intervals into one row"

A field can change over time:

\[
v(e,f,t_1)\neq v(e,f,t_2).
\]

That is not a **conflict** if both effective intervals are **disjoint**. Conversely, two different values effective concurrently within **the same scope, timestamp, and authority rank** are a conflict.

For addresses/tax/customer tiers, master field history may follow:

~~~text
entity_id / field_name
selected_value_ref
valid_from / valid_to
recorded_from / recorded_to
source_lineage / policy_version / decision_state
~~~

When sources allow retroactive corrections, preserve **recorded-time** versions or immutable snapshots to reproduce "what the system knew on that date".

### 13.3. Timestamps must be reliable

Do not use zoneless `LocalDateTime` to compare effective intervals across countries. Use `Instant` in Java, `TIMESTAMPTZ` in PostgreSQL, and `[start,end)` intervals for time-based policies.

For birth dates use **`DATE`**, never converting birth dates to midnight UTC timestamps for comparison. For consents, legal effective dates may carry specific rules requiring owner confirmation.

## 14. How Does Survivorship Impact DATA_QUALITY Dimensions?

| Quality dimension | Related rules / checks |
| --- | --- |
| **Completeness** | How many required fields hold eligible values? How many `NO_ELIGIBLE_VALUE`? Are sources/manifests/snapshots missing? |
| **Validity** | Do canonical names, DOBs, emails, phones, and tax IDs match schema/format? Were placeholders filtered out before selection? |
| **Accuracy** | Do values come from trusted sources/evidence, verification, and right purpose? Is there a fix process when errors appear? |
| **Consistency** | Do equal-ranked sources disagree? Is the golden value consistent with history, relationships, and consent state? |
| **Uniqueness** | Is a source record linked to multiple entities? Are entities falsely merged/split? Are field decisions duplicated for one snapshot/version? |
| **Timeliness** | Are values still effective and verifications fresh? Are golden records recomputed after new events within deadlines? |

**A golden record with 100% populated fields does not prove 100% quality.** If every field came from a broken source or revoked values, completeness looks high while accuracy/consistency/timeliness are poor.

### 14.1. Metrics that must be separated

| Metric | Calculation / unit | Reflects |
| --- | --- | --- |
| `selection_coverage_pct` | `SELECTED` / **permitted** entity-fields in snapshot. | Publishing capability, not absolute correctness. |
| `conflict_review_pct` | `CONFLICT_REVIEW` / evaluated entity-fields. | Unresolved disagreements. |
| `no_eligible_pct` | `NO_ELIGIBLE_VALUE` / permitted entity-fields. | Missing or insufficiently trusted values. |
| `suppressed_count` | Approved suppressed entity-fields. | Policy compliance, not missing-data error. |
| `verified_selection_pct` | SELECTED values with valid VERIFIED evidence / SELECTED fields requiring verification. | Verification quality of published data. |
| `decision_provenance_coverage` | Decisions carrying rule/version/source/evidence / auditable decisions. | Explainability/replay readiness. |
| `stale_golden_field_count` | Selected values past freshness limits or awaiting recompute. | Master field freshness. |
| `wrong_survivor_audit_rate` | Survivor decisions confirmed wrong / representative audit sample. | Real accuracy, not mere populated rate. |
| `review_backlog_age` | Open conflict count and backlog age. | Error-resolution SLA. |
| `recompute_lag_p95` | p95 time from source change to updated golden decision. | Mastering pipeline timeliness. |
| `false_merge / unmerge_count` | Confirmed wrong links or reversed merges. | Entity resolution risk affecting survivorship. |

**Denominators need clear definitions and absolute counts.** If every sensitive field is `SUPPRESSED`, never report 100% selected by dropping them all and dividing by 0; report **undefined** alongside the suppressed count.

### 14.2. Purpose-driven thresholds, not system-wide only

Across 10,000 entities, 50 DOB conflicts seem small as a percentage yet are critical if used for identity verification. By contrast, 500 unselected nicknames carry far lower risk.

Segment by **tenant, source pair, field_name, source_snapshot_id, policy_version, normalization_version, entity type, verification age, business segment, and time**. Never let company-wide averages mask failures in a small source.

## 15. Controlled Processing and Recovery Flow

### 15.1. Decision flowchart

~~~mermaid
flowchart TD
    A[Entity group with CONFIRMED_LINK] --> B[Check scope/tenant and identity version]
    B --> C{Snapshot & policy readable?}
    C -->|No| D[CHECK_ERROR: do not publish new decision]
    C -->|Yes| E{Approved suppression/erasure?}
    E -->|Yes| F[SUPPRESSED: block resurrecting old value]
    E -->|No| G[Check field state, format, valid time]
    G --> H[Check source authority & verification freshness]
    H --> I{Eligible candidates exist?}
    I -->|No| J[NO_ELIGIBLE_VALUE: preserve reason]
    I -->|Yes| K[Pick highest authority rank]
    K --> L{Top-rank values unanimous?}
    L -->|No| M[CONFLICT_REVIEW: no last-write-wins]
    L -->|Yes| N[SELECTED + source evidence & policy version]
    M --> O[Review / correction / approved override]
    O --> P[Recompute with new snapshot/version]
    N --> Q[Controlled publish and audit]
    F --> Q
    J --> Q
    P --> Q
    Q --> R[Monitor accuracy, freshness, conflict, unmerge]
~~~

### 15.2. Root-cause handling

| Finding | Recommended action | What not to do |
| --- | --- | --- |
| `NO_ELIGIBLE_VALUE` | Inspect raw, placeholders, verification, policy, source completeness. | Use `COALESCE(value,'UNKNOWN')` and write `SELECTED`. |
| `CONFLICT_REVIEW` | Reconcile sources, effective times, semantics, source authority. | Pick `MAX(updated_at)` or longest string arbitrarily. |
| `SUPPRESSED` | Respect suppression/erasure, prevent backfill resurrection. | Fall back to an older source. |
| `STALE_VERIFICATION` | Request fresh verification or switch to still-valid source. | Extend freshness limits arbitrarily just to raise coverage. |
| `WRONG_ENTITY_LINK` | Halt link usage, review unmerge, recompute all fields. | Force a winning field inside a bad identity group. |
| `POLICY_MISSING` | Update field/source registry with owner approval. | Assign default rank to unauthorized sources. |
| `CHECK_ERROR` | Bounded retry; keep prior snapshot if policy permits **and mark stale**; never report new as PASS. | Pass empty candidate list as true missingness. |
| `LATE_SOURCE_CORRECTION` | Re-evaluate by as-of, store restatement and downstream impact. | Overwrite history and delete old decisions. |

### 15.3. Seven steps for publishing and amending golden records

1. **Lock scope:** entity type, tenant, identity cluster version, snapshot, as-of, usage purpose.
2. **Verify membership:** include confirmed members only; provenance-backed source keys, never mixing retries or wrong historical versions.
3. **Profile and standardize:** keep raw/canonical, NULL/placeholder/invalid states, normalization version, valid time, and access permissions.
4. **Apply field policy:** source authority, verification freshness, suppression/consent, thresholds, and audit costs.
5. **Classify unambiguously:** SELECTED, NO_ELIGIBLE, CONFLICT_REVIEW, SUPPRESSED, CHECK_ERROR; persist all reasons and source refs.
6. **Versioned publish:** transaction or optimistic lock, check suppressions at write time, idempotent across reruns/backfills.
7. **Reconcile and monitor:** coverage, wrong survivors, staleness, conflicts, downstream effects, link-fix procedures, and rollback.

**Crucial:** once a false merge is found, verify whether selected values already flowed into **orders, CRM outreach, loyalty points, or reports**. Unmerging the master record does not automatically repair downstream data.

## 16. Common Design Errors

| Error | Consequence | Fix |
| --- | --- | --- |
| Copying the entire row with newest `updated_at`. | Replaces verified legal name with nickname, old phone/bad info. | Select **per field**, purpose, and authority. |
| Treating matching phone/email as guaranteed same person. | False merges, data leaks. | Confirmed entity resolution precedes survivorship. |
| Picking longest value as "most complete". | Longer strings can be erroneous. | Field-specific completeness and source evidence. |
| Treating valid regex/format as accuracy. | Valid phone/email no longer belongs to user. | Verification, valid time, and clock/source trust. |
| Treating NULL = "intentional clear". | Loses valid data. | MISSING differs from EXPLICITLY_CLEARED. |
| Treating NULL = "just fall back to old source". | Violates suppressions and privacy. | Separate explicit clear/erasure; priority gates. |
| Unversioned policies/rules. | Cannot explain why results shifted after deploy. | Record policy version, normalization version, snapshot. |
| No verification age limit on phones. | SMS sent to reassigned number. | Owner-governed freshness, effective time, revocation. |
| Merging values via diacritic-folded weak key. | "An" and "Ân" collapse in legal names. | Keep accent-preserving canonical; weak key for matching only. |
| Breaking ties across differing equal-rank sources with `LIMIT 1`. | Hides conflicts, query-order dependent. | `CONFLICT_REVIEW`; break ties only when values agree. |
| Treating 3 sources with same DOB as 3 independent proofs. | Fake consensus from copied data. | Track source lineage, authority, and independence. |
| Joining parent/attributes without history controls. | Duplicates candidates or selects expired revisions. | Point-in-time snapshots, valid time, uniqueness. |
| Using `ingested_at` as `valid_from`. | Backfills make old facts look brand new. | Define each timestamp explicitly. |
| Storing selected value without evidence. | Cannot explain or roll back. | Record source observation, rule, as-of, decision trace. |
| Treating `CHECK_ERROR` as NO_ELIGIBLE. | Source outage looks like true missing data. | Track errors separately; block bad publication. |
| Unconditionally backfilling from old snapshots. | Resurrects revoked phones/consents. | Version checks, suppression precedence, idempotent replay. |
| Coercing all fields to TEXT under one rule. | Balances, DOBs, consents mishandled semantically. | Domain-specific policy/types; recompute when needed. |
| Reporting 100% selection by dropping conflicts from denominator. | Fake green dashboard. | Denominator includes all eligible fields; distinct states. |
| Lacking unmerge/restatement procedures. | False merges cause persistent downstream errors. | Preserve lineage and recovery plan. |
| Logging raw PII and verification evidence to dashboards. | Exposes personal data. | Access controls, encryption, token/evidence references. |

## 17. Practice Exercises

### Scenario A: per-field value selection

A PERSON `E-100` in tenant A has `CONFIRMED_LINK` across three sources. At `as_of=05/12/2026`:

| Field | CRM | APP | SUPPORT | Policy |
| --- | --- | --- | --- | --- |
| legal_name | "Nguyễn Thị Mai", KYC verified | "Nguyen Thi Mai", self-reported | "Mai", nickname | CRM/KYC rank 1; APP rank 2, SUPPORT rank 3. |
| phone | `+84901111222` verified 02/2024 | `+84903334444` verified 25/11/2026 | Blank | Consider verifications within 180 days only; CRM/APP equal rank. |
| shipping_address | A, valid until 30/11 | B, valid from 01/12 | Blank | Select address valid at time and of shipping type. |
| primary_email | `mai.old@example.test` verified, rank 1 | `mai.new@example.test` verified, rank 1 | Unverified ticket email | Differing equal-rank values without supersession → review. |
| birth_date | `1993-05-12` verified rank 1 | `1993-12-05` verified rank 1 | Blank | Differing equal-rank DOBs → review. |
| marketing_consent | TRUE on 01/11 | FALSE from revocation recorded 02/12 | Blank | Valid revocation exists; never resurrect old consent. |

**Questions:**

1. Why not pick the entire CRM row or entire APP row?
2. Determine outcomes at as-of for `legal_name`, `phone`, and `shipping_address`.
3. What state should two differing equal-rank verified emails receive? Why not pick `"new"` based on the string name?
4. What action do two conflicting verified DOBs require?
5. How must `marketing_consent` be handled? If a CRM TRUE record arrives via backfill tomorrow, may marketing emails resume?
6. If SUPPORT's record has a similar name yet belongs to **another person**, is that an **entity matching** or **survivorship** bug? What must happen first?
7. List at least five lineage columns to store for the phone decision.
8. On Nov 20, was address A or B effective? Should order Nov 20's address be updated to B simply because the Dec 05 master chose B?

### Scenario B: conflicts and denominators

An evaluation run checks **1,000 entity-fields** under policy v1:

| `selection_state` | Entity-field count |
| --- | ---: |
| `SELECTED` | 760 |
| `CONFLICT_REVIEW` | 80 |
| `NO_ELIGIBLE_VALUE` | 100 |
| `SUPPRESSED` | 40 |
| `CHECK_ERROR` | 20 |
| **Total** | **1,000** |

**Questions:**

1. How many entity-fields are **permitted for publication** assuming SUPPRESSED is excluded from the permitted set?
2. If `CHECK_ERROR` is treated as **unevaluable**, compute the **selection rate on decided permitted entity-fields** and state the denominator.
3. If reporting selection rate across all non-suppressed entity-fields, what is it? Why must `CHECK_ERROR` counts be reported?
4. What is the conflict rate on permitted fields before excluding CHECK_ERROR?
5. Why must 100% selected never be reported by counting only SELECTED fields?
6. If 30 conflicts originate from a small 100-field source, what is that source's conflict rate and how should alerts fire?

### Scenario C: policy/SQL/Java design

An entity-field `primary_email` has three observations:

~~~text
Obs 101: CRM     rank=1, verified, email=a@example.test, recorded=01/12
Obs 102: APP     rank=1, verified, email=b@example.test, recorded=03/12
Obs 103: SUPPORT rank=2, unverified, email=a@example.test, recorded=04/12
~~~

All were recorded prior to `as_of=05/12`, no supersession exists, and source policies allow corresponding verification.

**Questions:**

1. What state does the rank selector return, and is there a `selected_value`?
2. If Obs 102 has canonical email **a@example.test** matching Obs 101, what happens? Can Obs 102 be chosen as provenance because it was recorded later?
3. If Obs 102 is `REVOKED` while Obs 101 is valid, what changes?
4. If an `SUPPRESS_APPROVED` order matches the field and as-of, what takes precedence?
5. If `field_source_policy` fails to load due to a DB outage, should `rulesBySource=Map.of()` be passed to return `NO_ELIGIBLE_VALUE`?
6. Name at least five boundary unit tests for SQL/Java and one way to verify **idempotent replay**.

### Suggested Answers

**Scenario A:**

1. CRM excels on KYC `legal_name`; APP excels on fresh phone and current address. Picking one entire row overwrites distinct authoritative fields.
2. `legal_name="Nguyễn Thị Mai"` (`SELECTED` from CRM); `phone=+84903334444` (`SELECTED` from APP since CRM phone exceeded 180 days); `shipping_address=B` because valid-time starts Dec 01.
3. **`CONFLICT_REVIEW`**, no selected value; `"new"` in a string or recording timestamp does not prove one email supersedes another.
4. **Review via authoritative source**, verify ISO date format, raw source, and corrections; never pick the later-arriving date.
5. An active **consent revocation** must be respected; a backfilled historical TRUE **must not resurrect** marketing permission. Compliance/consent holds independent precedence.
6. That is first and foremost an **identity link** error. Pause the link / re-evaluate the cluster (unmerge if needed) prior to field selection.
7. Examples: `tenant/entity/field`, `source_system`, `source_record_id`, `observation_id`, `verified_at`, `policy_version`, `normalization_version`, `as_of`, `snapshot_id`, and evidence ref.
8. On Nov 20, **A** was effective. Never overwrite historical order addresses with current B unless a valid audited business correction occurs.

**Scenario B:**

1. **960 non-suppressed entity-fields**; **20 CHECK_ERROR** remain unevaluated.
2. **Decided and permitted** set is `760+80+100=940`; rate `760/940≈80.85%`. Explicitly label it "selection on decided and permitted".
3. Including all permitted fields gives `960`, rate = `760/960≈79.17%`. That represents **coverage including unevaluated CHECK_ERROR**, distinct from (2); report `CHECK_ERROR=20` separately.
4. Conflict on **decided permitted** fields is `80/940≈8.51%`. If choosing another denominator (e.g., `80/960≈8.33%`), state it explicitly.
5. Dropping conflicts/ineligible/errors from denominators manufactures a fake 100% selection rate, hiding DQ problems.
6. `30/100=30%`; alert by source/field and impact rather than watching only system-wide totals.

**Scenario C:**

1. **`CONFLICT_REVIEW`** because Obs 101 and 102 share rank 1 yet have differing canonical emails; `selected_value=NULL`. Rank-2 Obs 103 cannot "break the tie by vote".
2. When both rank-1 values are `a@example.test`, state is **SELECTED**. Obs 102 may serve as **representative observation ID** via later `recorded_at` without changing the value; keep both Obs 101/102 in evidence.
3. If Obs 102 is revoked and ineligible, Obs 101 becomes the sole valid top candidate → SELECTED assuming remaining checks pass.
4. **SUPPRESSED**; never re-select email from old sources.
5. **No.** Registry outages must raise **CHECK_ERROR** in integration rather than claiming no eligible value exists.
6. Example tests: as-of equals `valid_from` included; as-of equals `valid_to` excluded; future `verified_at`; verification just past age threshold; two differing equal-rank values; two agreeing equal-rank values; explicit clear; registry failure; cross-tenant source; rule version shift; snapshot with duplicate revisions. Verify idempotency by re-running identical input/snapshot/policy and asserting **identical decision/evidence** without creating duplicate rows under the same version key.

## Key Takeaways

- **Matching determines whether records belong to the same entity; survivorship chooses the representative value per attribute.** Never consolidate data while an entity link is merely a candidate.
- **A golden record is not the newest source row.** Legal name, phone, address, DOB, consent, and balance each require field- and purpose-specific rules.
- Select candidates using **validity, source authority, verification, valid time, recorded time, normalization version, and as-of**; never turn missing/placeholder values into evidence.
- **Ties between differing values at top rank must be handled as conflicts**, unless an approved supersession rule applies. Pick representative evidence by timestamp only when **values agree**.
- **EXPLICITLY_CLEARED/ERASURE/REVOKED are not ordinary NULLs**; suppression and data-usage rights take precedence over fallback rules.
- Store **raw, canonical, observation IDs, source lineage, snapshot, as-of, policy version, selection reason, and review state**; maintain recompute, restatement, and unmerge capability.
- SQL/Java enable deterministic decisions and coverage metrics, yet safe operations require **reliable snapshots, transactions/versioning, PII security, human review, and downstream controls**.
- In `DATA_QUALITY`, good representative values must be governed alongside **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; a "fully populated" record is not automatically trustworthy.
