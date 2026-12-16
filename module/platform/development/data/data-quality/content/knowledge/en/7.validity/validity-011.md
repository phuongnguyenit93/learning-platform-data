# Managing Valid Exceptions Without Loosening the Entire Rule

**Chapter:** Validity  
**Module:** `DATA_QUALITY`

A team finds 250 order codes formatted as `LG-123456` while the current rule requires `ORD-12345678`. Widening the regex to `.*` or allowing any alphabetic prefix makes dashboard error counts drop quickly, yet the system begins admitting **genuinely invalid codes**. Blocking all 250 rows when an older POS connector is still contracted to send legacy codes during a migration window wrongly rejects valid business data.

The solution is neither "blind rigidity" nor "loosening for everyone," but **designing conditional exceptions that are evidence-backed, tightly scoped, and verifiable**. A contracted variant is evaluated as **passing under its approved policy branch**; a genuinely non-conforming record accepted temporarily under governance is an **exemption (waiver)** and must never be counted as passing data.

This lesson covers managing exceptions for **validity** in the `DATA_QUALITY` module: from data profiling, rule contracts, denominator-accurate metrics, SQL/Java, and evidence logging to pipeline monitoring and handling failing records. **Completeness, accuracy, consistency, uniqueness, and timeliness** must still be verified independently; matching a format never proves data is right on those dimensions.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **valid policy variant**, **not applicable**, **temporary waiver**, and **unverified anomaly**.
2. Scope exceptions by **entity, source, schema version, transaction type, time window, and evidence** rather than broad wildcards.
3. Design **strict-by-default policies permitting only approved exceptions**, backed by positive and negative test suites.
4. Measure rates across **standard format**, **approved variant branch**, **failures**, **exemptions**, and **unknown context** with consistent denominators.
5. Implement SQL and Java enforcing scoped policies, logging outcome reasons, detecting out-of-scope exception usage, and managing expirations.
6. Propose remediation actions, trend monitoring, legacy retirement plans, and re-verification workflows after contract updates.

## 1. Why Should You Never Loosen Rules System-Wide?

Suppose the primary contract for `order_ref` is:

~~~regex
^ORD-[0-9]{8}$
~~~

Codes start with `ORD-` followed by eight ASCII digits. Meanwhile, an older POS connector emits:

~~~regex
^LG-[0-9]{6}$
~~~

Neither format is inherently right or wrong. The real question is **which source may send which format, during which window, and under which contract version**. If legacy POS is approved to emit legacy codes within a defined period, that is a **conditional valid branch**. If a modern API suddenly sends `LG-123456`, that exact pattern must **fail** on the API source.

| Data and Context | Outcome Under Example Policy |
| --- | --- |
| `API_V2` sends `ORD-12345678` | **PASS_STANDARD**: matches standard pattern. |
| `POS_LEGACY`, tenant A, schema v1 sends `LG-123456` within approved window | **PASS_APPROVED_VARIANT**: valid variant for the exact cohort. |
| `API_V2` sends `LG-123456` | **FAIL_PATTERN**: no legacy branch exists for `API_V2`. |
| `POS_LEGACY` v2 sends `LG-123456` | **FAIL_PATTERN**: schema v2 is excluded from v1's exception. |
| `POS_LEGACY` v1 sends `LG-123456` past allowed intake cutoff | **FAIL_PATTERN** or cutoff-violation incident per policy. |
| Order missing `order_ref` | **MISSING**: completeness error, not a pattern exception. |
| Missing source/version needed to pick branch | **UNKNOWN_CONTEXT**: insufficient basis; never assume valid. |

Writing `^(ORD-[0-9]{8}|LG-[0-9]{6})$` **for every source and all time** erases the very context determining whether the legacy format is allowed. PASS rates rise while quality semantics degrade.

### Separating "Permitted by Contract" from "Granted a Waiver"

| Situation | Meaning | Status to Use |
| --- | --- | --- |
| Source is contracted to use legacy format under verified context | **Genuinely valid** under an approved policy branch. | `PASS_APPROVED_VARIANT` |
| Field is optional/excluded for a specific transaction type | Rule is **not applicable**; record remains subject to other rules. | `NOT_APPLICABLE` |
| Value violates contract yet business accepts temporary risk under an approval record | Still a **violating** value, merely covered by an exception decision. | `EXEMPTED` |
| Unfamiliar value seen in profiling, contract unconfirmed | Signal needing verification; **never auto-approve as valid**. | `FAIL_PATTERN` or `NEEDS_VALIDATION` during profiling |
| Cannot determine source/transaction type/version | Insufficient context to evaluate rule. | `UNKNOWN_CONTEXT` |
| Policy lookup/validator unavailable | Unchecked; **no evidence of PASS**. | `CHECK_ERROR` |

Never assign `EXEMPTED` to a case that is **valid by contract**; equally, never assign `PASS_APPROVED_VARIANT` to invalid data merely because someone agreed to tolerate it temporarily.

## 2. Two-Tier Design: Standard Rule and Narrow Valid Branch

An auditable structure:

1. **Standard rule** applies to the defined population, e.g., `order_ref` is `ORD-` + eight digits.
2. **Variant branch** applies **only when every context condition matches**: tenant, source, channel, schema version, event type, and time window.
3. **Context verification rules** ensure discriminator attributes are present and trustworthy.
4. **Separate waiver mechanism** for non-conforming data, with approval authority, justification, expiration, and remediation plan.
5. **Granular outcome labels** distinguishing standard pass from exception pass, rather than collapsing into one `is_valid` boolean.

### 2.1. Example Legacy Branch Profile

Suppose only one legacy branch has business approval:

| Attribute | Illustrative Value | Meaning |
| --- | --- | --- |
| `policy_id` | `LEGACY-ORDER-REF-001` | Unique ID of the policy branch. |
| `rule_id` / `rule_version` | `VAL-ORDER-REF-01 / v1.2` | Binds the branch to a specific rule version. |
| `tenant_id` | `A` | Does not apply to tenant B. |
| `source_system` | `POS_LEGACY` | Does not apply to `API_V2`. |
| `schema_version` | `1` | Only when message matches schema v1. |
| `channel` | `STORE` | Does not apply to WEB or MOBILE channels. |
| `allowed_pattern` | `^LG-[0-9]{6}$` | Approved pattern, **not `.*`**. |
| `event_from` | `2026-10-01 00:00:00+07` | Earliest event timestamp covered. |
| `event_until` | `2026-12-01 00:00:00+07` | **Exclusive** upper bound for event timestamps. |
| `ingest_before` | `2026-12-03 00:00:00+07` | Exclusive backfill intake deadline for this branch. |
| `status` | `APPROVED` | Approved, not draft or revoked. |
| `approved_by` / `evidence_ref` | Data Owner / source contract ID | Verifiable owner and evidence. |
| `replacement_plan` | Upgrade connector to v2; track declining LG share | Explicit retirement plan for legacy format. |

All values, timestamps, and patterns in this lesson are **illustrative**, not active policies for a real system. In production, source-contract owners must confirm every parameter.

### 2.2. Multi-Factor Applicability—All Conditions Must Hold Simultaneously

Let \(x\) be a record with verified context. Acceptance condition:

\[
\operatorname{Accepted}(x)
= \operatorname{MatchesStandard}(x)
\ \lor\
\bigl(\operatorname{InApprovedCohort}(x)
\land\operatorname{WithinEventWindow}(x)
\land\operatorname{WithinIngestCutoff}(x)
\land\operatorname{MatchesLegacy}(x)\bigr).
\]

Where:

- `MatchesStandard` is source-independent: valid standard format passes.
- `InApprovedCohort` requires exact tenant, source, schema version, and channel per profile.
- `WithinEventWindow` checks a trustworthy **event occurrence timestamp**.
- `WithinIngestCutoff` checks **system receipt time** to bound late backfill.
- `MatchesLegacy` remains a **strict** format check—never skipped simply because the source is legacy.

Missing **even one condition** disqualifies the branch. If context attributes are unverified, emit `UNKNOWN_CONTEXT` or fail a separate context rule; never infer source from filename or code prefix.

### 2.3. Should You Infer Source from Data Patterns?

**No.** Seeing `LG-123456` **does not prove** it originated from `POS_LEGACY`. If a pipeline sets `source_system='POS_LEGACY'` based on the `LG-` prefix alone, spoofed or misrouted records can "self-authorize" into the exception branch.

Policy-selection attributes must come from **authoritative metadata** (connector identity, tenant, schema registry, transport contract) validated independently of the payload field under test. Cross-check `schema_version` against source and fail mismatches.

## 3. Workflow for Onboarding a Valid Exception

Seeing an unfamiliar value during profiling is **never enough** to add it to the allowed set. Illustrative governance workflow:

| Step | Question to Answer | Evidence Output |
| --- | --- | --- |
| **1. Detect** | Which field, how many rows, which source, starting when? | Grouped counts/rates, redacted samples. |
| **2. Verify Contract** | Is the source genuinely permitted to emit this pattern, and when? | API/schema contract, changelog, Data Owner/source confirmation. |
| **3. Bound Scope** | Which tenant/source/schema/event type, and for what time window? | Testable applicability predicate and counterexamples. |
| **4. Assess Risk** | Could this pattern cause ID collisions, reconciliation breaks, or downstream failures? | Impact analysis and severity; approve or block decision. |
| **5. Approve & Version** | Who has approval authority, and when does the policy take effect? | `policy_id`, `rule_version`, approver, effective dates, evidence. |
| **6. Scope Test** | Does it accept valid cohort inputs and reject out-of-scope inputs? | Positive, negative, boundary-time, and cross-source test cases. |
| **7. Deploy & Observe** | Is legacy usage spiking unexpectedly or leaking outside its cohort? | Metrics, dashboards, policy-match logs, alerts. |
| **8. Retire Branch** | Once the source upgrades, how do we stop new legacy codes while explaining old ones? | Migration plan, sunset date, versioned rules, historical lineage. |

Reject an exception proposal if there is no verifying owner/contract, scope cannot be bounded, or identity reconciliation faces high risk. When urgent continuity is needed, issue a **controlled risk waiver** rather than pretending the original rule passed.

### Do Variants Apply by Event Date or Evaluation Date?

Separate two questions:

1. **Was the value valid when the data was created?** Determined by `event_at` and the contract version active then. A valid legacy order in November **does not become historically invalid** when the platform upgrades to v2 in December.
2. **Is the pipeline still allowed to accept or publish new legacy records?** Bounded by `ingested_at`, `ready_at`, or an approved cutoff timestamp.

In this example, the branch applies only when **`event_at` is in Oct–Nov** and **`ingested_at` is before Dec 03**. A late backfill may still be preserved for historical reconciliation, yet must route through a **governed backfill flow** rather than slipping past normal intake gates. When re-running later, publish **`policy version`, `input snapshot`, and backfill handling** so historical metrics do not shift inexplicably.

## 4. Waivers for Genuine Defects Must Stay Separate from Valid Variants

Suppose 20 orders during a migration carry `order_ref` values matching **neither the standard nor the legacy pattern**, yet the source provides a mapping table enabling temporary tracing. If authorized stakeholders allow them into an internal report with warnings, their status must be **`EXEMPTED`**, never `PASS_APPROVED_VARIANT`.

| Aspect | Valid Variant | Defect Waiver |
| --- | --- | --- |
| Nature | Conforms to an **approved contract branch**. | Violates contract; governed risk acceptance. |
| Quality Verdict | `PASS_APPROVED_VARIANT`. | `EXEMPTED`; **never counted as PASS**. |
| Scope | Can cover a valid source/schema/period cohort. | Should be **as narrow as possible**: ID, batch, tenant, field, rule. |
| Evidence Needed | Branch contract, owner, versioned rule. | Defect ticket, risk assessment, sign-off, compensating controls, expiry, fix plan. |
| On Expiration | Stop accepting new variant rows; retain valid history. | Revoke waiver, re-evaluate unfixed errors, block/quarantine accordingly. |

An **unbounded tenant-wide waiver with no expiration** normalizes chronic defects. If a legitimate long-term business variant exists, **update the contract and add a proper rule branch** instead of renewing waivers indefinitely.

**Note:** Waivers may be disallowed at mandatory control gates such as financial postings, payment reconciliation, or regulatory compliance checks. Approval authority must match impact, and waivers must never bypass constraints an owner lacks authority to waive.

## 5. Outcome Model and Denominators That Do Not "Cosmetically Boost" Metrics

Store granular outcome labels:

| Outcome | Meaning | In Rule's Applicable Set? | Counted as Passing? |
| --- | --- | --- | --- |
| `PASS_STANDARD` | Present, matches standard format. | Yes | Yes |
| `PASS_APPROVED_VARIANT` | Present, matches legacy branch and all approved conditions. | Yes | Yes, reported separately |
| `MISSING` | Required field empty/absent. | Yes | No |
| `FAIL_PATTERN` | Present value matches no valid branch. | Yes | No |
| `EXEMPTED` | Violates rules yet covered by valid waiver; risk tracked separately. | Yes | **No** |
| `NOT_APPLICABLE` | Record is exempt from this rule's obligation. | No | No |
| `UNKNOWN_CONTEXT` | Insufficient context to resolve branch/scope. | Unresolved | No |
| `CHECK_ERROR` | Check failed to execute. | Unverified | No |

**Illustrative figures:** out of 10,000 in-scope intakes:

| Status | Rows | Explanation |
| --- | ---: | --- |
| `PASS_STANDARD` | 9,300 | Matches standard pattern. |
| `PASS_APPROVED_VARIANT` | 250 | Matches legacy pattern **and** approved source/version/window. |
| `MISSING` | 120 | Missing code. |
| `FAIL_PATTERN` | 180 | Value present yet matches no branch. |
| `EXEMPTED` | 50 | Violating, covered by specific ID/record waiver. |
| `UNKNOWN_CONTEXT` | 100 | Missing source/schema/window metadata. |
| **Total** | **10,000** | No `CHECK_ERROR` or `NOT_APPLICABLE` in this sample. |

Applicable cohort with resolved context: \(A = 9,300+250+120+180+50 = 9,900\). Then:

\[
\begin{aligned}
\text{Standard-Only Compliance Rate on Applicable}
  &= 9,300/9,900 \approx 93{.}94\%,\\
\text{Policy-Valid Rate on Applicable}
  &= (9,300+250)/9,900 \approx 96{.}46\%,\\
\text{Non-Exempt Violation Rate}
  &= (120+180)/9,900 \approx 3{.}03\%,\\
\text{Exempted Share}
  &= 50/9,900 \approx 0{.}51\%.
\end{aligned}
\]

- **250** legacy variants are **valid** and excluded from violations if contract-compliant.
- **50** waivers are **never** added to PASS. To track "operationally cleared rate," use a **separate metric name** disclosing the accepted risk—never call it passing quality.
- **100** `UNKNOWN_CONTEXT` records = 1% of observed intakes; never omit them from coverage reporting.
- Tracking **standard-only compliance** (93.94%) helps monitor migration progress, yet is not the "validity error rate" since the 250 legacy records are valid variants.
- `MISSING`, `FAIL_PATTERN`, and `EXEMPTED` cannot be summed with other rules' errors to compute **distinct failing records**; a single record can fail multiple quality dimensions.

### Monitoring by Cohort to Detect Exception Abuse

Track `PASS_APPROVED_VARIANT` and `EXEMPTED` by **tenant × source × schema_version × hour**, alongside raw counts and denominators. A falling legacy rate on `POS_LEGACY` may mean good migration progress—or that the POS feed went silent. Monitor expected event volume and completeness alongside legacy branch share.

If `PASS_APPROVED_VARIANT` ever appears on an **unapproved source**, do not merely tweak alert thresholds: audit **applicability enforcement**, data lineage, and source-metadata integrity.

## 6. PostgreSQL SQL Practice: Separating Standard and Legacy Branches

Assume the raw event table holds **one row per physical intake**, possibly including retries:

~~~text
raw_order_events(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    schema_version TEXT,
    channel TEXT,
    event_id TEXT,
    order_ref TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)

approved_format_policies(
    policy_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    tenant_id TEXT,
    source_system TEXT,
    schema_version TEXT,
    channel TEXT,
    kind TEXT,             -- LEGACY_ORDER_REF
    status TEXT,           -- APPROVED, DRAFT, REVOKED
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    evidence_ref TEXT,
    event_from TIMESTAMPTZ,
    event_until TIMESTAMPTZ,
    ingest_before TIMESTAMPTZ
)
~~~

**Illustrative measurement setup:** Intakes with `ingested_at` in **[2026-11-01 00:00, 2026-11-02 00:00), UTC+07**; policy snapshot pinned at `as_of = 2026-11-02 06:00+07`. Rule `VAL-ORDER-REF-01 / v1.2` requires `order_ref` on every row in this cohort. Context fields must be present and trustworthy; otherwise outcome is `UNKNOWN_CONTEXT`.

### 6.1. Classifying by Evidence-Backed Policy Branch

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped AS (
    SELECT r.*, p.as_of
    FROM raw_order_events AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND r.ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
classified AS (
    SELECT
        r.ingest_id,
        r.tenant_id,
        r.source_system,
        r.schema_version,
        CASE
            WHEN r.order_ref IS NULL
              OR BTRIM(r.order_ref) = ''
                THEN 'MISSING'
            WHEN r.tenant_id IS NULL OR BTRIM(r.tenant_id) = ''
              OR r.source_system IS NULL OR BTRIM(r.source_system) = ''
              OR r.schema_version IS NULL
              OR BTRIM(r.schema_version) = ''
              OR r.channel IS NULL OR BTRIM(r.channel) = ''
              OR r.event_at IS NULL
                THEN 'UNKNOWN_CONTEXT'
            WHEN r.order_ref ~ '^ORD-[0-9]{8}$'
                THEN 'PASS_STANDARD'
            WHEN r.order_ref ~ '^LG-[0-9]{6}$'
             AND EXISTS (
                SELECT 1
                FROM approved_format_policies AS p
                WHERE p.rule_id = 'VAL-ORDER-REF-01'
                  AND p.rule_version = 'v1.2'
                  AND p.kind = 'LEGACY_ORDER_REF'
                  AND p.status = 'APPROVED'
                  AND p.tenant_id = r.tenant_id
                  AND p.source_system = r.source_system
                  AND p.schema_version = r.schema_version
                  AND p.channel = r.channel
                  AND p.approved_by IS NOT NULL
                  AND BTRIM(p.approved_by) <> ''
                  AND p.evidence_ref IS NOT NULL
                  AND BTRIM(p.evidence_ref) <> ''
                  AND p.approved_at <= r.as_of
                  AND p.event_from <= r.event_at
                  AND r.event_at < p.event_until
                  AND r.ingested_at < p.ingest_before
             )
                THEN 'PASS_APPROVED_VARIANT'
            ELSE 'FAIL_PATTERN'
        END AS result
    FROM scoped AS r
)
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COALESCE(NULLIF(BTRIM(schema_version), ''),
             '__MISSING_SCHEMA__') AS schema_group,
    result,
    COUNT(*) AS received_rows
FROM classified
GROUP BY
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__'),
    COALESCE(NULLIF(BTRIM(schema_version), ''),
             '__MISSING_SCHEMA__'),
    result
ORDER BY source_group, schema_group, result;
~~~

**Key details:**

- Standard and legacy branches **use two explicit regexes**. Legacy passes only when `EXISTS` finds a matching **APPROVED policy record**; without a matching policy, it yields `FAIL_PATTERN`.
- `EXISTS` prevents row multiplication from overlapping policies, yet **overlapping policies** remain a governance defect needing an independent check.
- `BTRIM` detects whitespace-only strings for `MISSING` or missing context; **never trim `order_ref` before regex matching**. `' ORD-12345678'` fails because raw input contains whitespace.
- `MISSING` is checked before `UNKNOWN_CONTEXT` so missing codes are still counted when source metadata fails; pair this with **independent completeness rules** on tenant/source/schema/`event_at`.
- Counts here reflect **physical intakes**, not logical events: retries inflate both numerator and denominator. Measuring per logical event requires key `(tenant_id, source_system, event_id)` and an approved retry/conflict policy.
- Policies must be read from a **reproducible snapshot/version**. A mutable current-state `approved_format_policies` table cannot prove a policy was `APPROVED` at historical `as_of` if overwritten later.
- Timestamp and metadata integrity must be enforced at ingestion. `ingested_at NOT NULL` is an example contract; events that never enter the table require source/manifest reconciliation, invisible to this query.

### 6.2. Separating "Standard Pass" from "Policy-Valid" Rates

**Reuse the exact three CTEs `params`, `scoped`, and `classified` above**, replacing the final `SELECT` with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE result = 'PASS_STANDARD'
    ) AS standard_pass,
    COUNT(*) FILTER (
        WHERE result = 'PASS_APPROVED_VARIANT'
    ) AS approved_variant_pass,
    COUNT(*) FILTER (WHERE result = 'MISSING') AS missing_count,
    COUNT(*) FILTER (
        WHERE result = 'FAIL_PATTERN'
    ) AS fail_pattern_count,
    COUNT(*) FILTER (
        WHERE result = 'UNKNOWN_CONTEXT'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE result <> 'UNKNOWN_CONTEXT'
    ) AS known_context_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result IN (
                'PASS_STANDARD', 'PASS_APPROVED_VARIANT'
            )
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE result <> 'UNKNOWN_CONTEXT'
            ), 0
        ), 2
    ) AS policy_valid_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result = 'PASS_STANDARD'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE result <> 'UNKNOWN_CONTEXT'
            ), 0
        ), 2
    ) AS standard_only_pct
FROM classified
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY observed_receipts DESC;
~~~

**Interpretation:** `policy_valid_pct` includes both standard and approved variants; `standard_only_pct` isolates new-standard compliance for migration tracking. Report both `approved_variant_pass` and `unknown_count`. Rows with `known_context_count = 0` yield `NULL`, not 100% pass.

In this sample query, `MISSING` enters the decided set even if context metadata is incomplete; thus `known_context_count` actually denotes **rows with a resolved rule verdict**, not proof that all metadata is complete. When measuring *pass rate among rows with verified full context*, track an explicit `context_known` flag in the CTE for an exact denominator rather than inferring it from outcome labels. Never compare periods across different denominator definitions.

### 6.3. Auditing Overbroad or Malformed Exception Policies

The policy registry itself must be audited **as a data quality dataset**. The query below catches legacy profiles missing critical constraints:

~~~sql
SELECT
    policy_id, rule_id, rule_version, status,
    CASE
        WHEN rule_id IS DISTINCT FROM 'VAL-ORDER-REF-01'
          OR rule_version IS DISTINCT FROM 'v1.2'
            THEN 'WRONG_RULE_OR_VERSION'
        WHEN NULLIF(BTRIM(tenant_id), '') IS NULL
          OR NULLIF(BTRIM(source_system), '') IS NULL
          OR NULLIF(BTRIM(schema_version), '') IS NULL
          OR NULLIF(BTRIM(channel), '') IS NULL
            THEN 'SCOPE_MISSING'
        WHEN NULLIF(BTRIM(approved_by), '') IS NULL
          OR NULLIF(BTRIM(evidence_ref), '') IS NULL
          OR approved_at IS NULL
            THEN 'APPROVAL_EVIDENCE_MISSING'
        WHEN event_from IS NULL OR event_until IS NULL
          OR ingest_before IS NULL
          OR event_from >= event_until
            THEN 'INVALID_TIME_BOUNDARY'
        ELSE 'REVIEW_REQUIRED'
    END AS finding
FROM approved_format_policies
WHERE kind = 'LEGACY_ORDER_REF'
  AND status = 'APPROVED'
  AND (
       rule_id IS DISTINCT FROM 'VAL-ORDER-REF-01'
    OR rule_version IS DISTINCT FROM 'v1.2'
    OR NULLIF(BTRIM(tenant_id), '') IS NULL
    OR NULLIF(BTRIM(source_system), '') IS NULL
    OR NULLIF(BTRIM(schema_version), '') IS NULL
    OR NULLIF(BTRIM(channel), '') IS NULL
    OR NULLIF(BTRIM(approved_by), '') IS NULL
    OR NULLIF(BTRIM(evidence_ref), '') IS NULL
    OR approved_at IS NULL
    OR event_from IS NULL OR event_until IS NULL
    OR ingest_before IS NULL
    OR event_from >= event_until
  );
~~~

This checks only **minimum completeness and structure**—it does not verify approver authority, evidence authenticity, overlapping policies, or whether a legacy branch exceeds the source contract. Those require governance rules and owner sign-off.

Never execute arbitrary user-supplied regex stored dynamically in a table. Permitted patterns must live in a **controlled registry**, verified for syntax and performance prior to deployment; the SQL example hardcodes patterns so an exception can never become a system-wide wildcard backdoor.

## 7. Java 17+: Narrow Policies Instead of Combined Regex

In Java, model each branch via an approved policy record. The code below illustrates **evaluating a single intake**; loading versioned policies from governance storage, verifying signatures/approvers, and recording history are handled separately.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.regex.Pattern;

enum ValidityResult {
    PASS_STANDARD,
    PASS_APPROVED_VARIANT,
    MISSING,
    FAIL_PATTERN,
    UNKNOWN_CONTEXT
}

record OrderReceived(
        String tenantId,
        String sourceSystem,
        String schemaVersion,
        String channel,
        String orderRef,
        Instant eventAt,
        Instant ingestedAt) {}

record LegacyPolicy(
        String policyId,
        String ruleId,
        String ruleVersion,
        String kind,
        String tenantId,
        String sourceSystem,
        String schemaVersion,
        String channel,
        boolean approved,
        String approvedBy,
        String evidenceRef,
        Instant approvedAt,
        Instant eventFrom,
        Instant eventUntil,
        Instant ingestBefore) {}

record Assessment(ValidityResult result, String policyId) {}

final class OrderRefValidity {
    private static final Pattern STANDARD =
            Pattern.compile("ORD-[0-9]{8}");
    private static final Pattern LEGACY =
            Pattern.compile("LG-[0-9]{6}");

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static boolean policyMatches(
            LegacyPolicy p, OrderReceived e, Instant asOf) {
        return p != null
                && p.approved()
                && "VAL-ORDER-REF-01".equals(p.ruleId())
                && "v1.2".equals(p.ruleVersion())
                && "LEGACY_ORDER_REF".equals(p.kind())
                && !blank(p.policyId())
                && !blank(p.approvedBy())
                && !blank(p.evidenceRef())
                && p.approvedAt() != null
                && !p.approvedAt().isAfter(asOf)
                && e.tenantId().equals(p.tenantId())
                && e.sourceSystem().equals(p.sourceSystem())
                && e.schemaVersion().equals(p.schemaVersion())
                && e.channel().equals(p.channel())
                && p.eventFrom() != null
                && p.eventUntil() != null
                && p.eventFrom().isBefore(p.eventUntil())
                && !e.eventAt().isBefore(p.eventFrom())
                && e.eventAt().isBefore(p.eventUntil())
                && p.ingestBefore() != null
                && e.ingestedAt().isBefore(p.ingestBefore());
    }

    static Assessment evaluate(
            OrderReceived e, List<LegacyPolicy> policies,
            Instant asOf) {
        if (e == null) {
            return new Assessment(
                    ValidityResult.UNKNOWN_CONTEXT, null);
        }
        if (blank(e.orderRef())) {
            return new Assessment(ValidityResult.MISSING, null);
        }
        if (asOf == null
                || blank(e.tenantId())
                || blank(e.sourceSystem())
                || blank(e.schemaVersion())
                || blank(e.channel())
                || e.eventAt() == null
                || e.ingestedAt() == null) {
            return new Assessment(
                    ValidityResult.UNKNOWN_CONTEXT, null);
        }
        if (STANDARD.matcher(e.orderRef()).matches()) {
            return new Assessment(ValidityResult.PASS_STANDARD, null);
        }
        if (LEGACY.matcher(e.orderRef()).matches()
                && policies != null) {
            for (LegacyPolicy p : policies) {
                if (policyMatches(p, e, asOf)) {
                    return new Assessment(
                            ValidityResult.PASS_APPROVED_VARIANT,
                            p.policyId());
                }
            }
        }
        return new Assessment(ValidityResult.FAIL_PATTERN, null);
    }
}
~~~

**Technical notes to keep in mind:**

- `Matcher.matches()` checks the **full string**. Never use `find()` or relax regex to `.*` to "accept more."
- Both standard and legacy patterns are **pre-compiled**, while the legacy branch depends on **`policyId` and metadata**. Results retain `policyId` to explain why a record passed.
- When `policies` fails to load due to an **infrastructure error**, production code must return **`CHECK_ERROR`/gate publication by risk**; the demo snippet treats `null` as an empty policy list, so integration layers must distinguish **load failure** from a **valid empty registry**.
- Verify source metadata and `event_at` are authentic; otherwise a record could spoof context to claim the legacy branch.
- If multiple policies match, the governance service should **flag overlaps** rather than silently taking the first match. Production registries should enforce uniqueness/non-overlap over key and time windows.
- This snippet does not evaluate per-ID waiver lists, and **`PASS_APPROVED_VARIANT` must never substitute for `EXEMPTED`**.

### 7.1. Ensuring SQL and Java Consistency

Given the same data snapshot, rule version, and policy set, SQL and Java must yield **identical verdicts**. A subtle mismatch such as Java accepting Unicode digits while PostgreSQL accepts only ASCII can cause pipeline metrics to diverge from profiling metrics.

Maintain a **golden test suite** specifying input, context, timestamps, policy version, and expected verdict. Run it on both implementations; PostgreSQL and Java regex syntax/escaping differ, so never judge equivalence merely by looking at two patterns.

## 8. Test Suite to Ensure Exceptions Stay "Narrow in the Right Places"

Assume records carry accurate metadata. Date bounds below are **illustrative policy thresholds from this lesson**, not universal defaults.

| Case | Input / Cohort | Expected Outcome | What It Proves |
| --- | --- | --- | --- |
| T01 | `API_V2`, schema v2, `ORD-12345678` | `PASS_STANDARD` | Standard pattern still passes. |
| T02 | `POS_LEGACY`, tenant A, schema 1, STORE, `LG-123456`, inside window | `PASS_APPROVED_VARIANT` | Approved branch accepts valid cohort. |
| T03 | `API_V2` sends `LG-123456` | `FAIL_PATTERN` | Other sources cannot borrow exceptions. |
| T04 | `POS_LEGACY`, tenant B, `LG-123456` | `FAIL_PATTERN` | Exceptions do not leak across tenants. |
| T05 | `POS_LEGACY`, tenant A, schema 2, `LG-123456` | `FAIL_PATTERN` | Exceptions do not carry into newer schemas. |
| T06 | `POS_LEGACY`, tenant A, schema 1, channel WEB, `LG-123456` | `FAIL_PATTERN` | Channel scope stays tight. |
| T07 | Legacy cohort with `event_at` past `event_until` | `FAIL_PATTERN` | Event window upper bound is **exclusive**. |
| T08 | Legacy cohort with `ingested_at` equal to `ingest_before` | `FAIL_PATTERN` | Intake deadline is **exclusive**. |
| T09 | Legacy cohort with policy in `DRAFT` status | `FAIL_PATTERN` | Unapproved policies have no effect. |
| T10 | Legacy cohort missing approver or evidence | `FAIL_PATTERN` | Unsubstantiated policies are rejected. |
| T11 | `order_ref = NULL` or `'   '` | `MISSING` | Never conflate missing fields with malformed values. |
| T12 | `LG-123456` with missing source/schema | `UNKNOWN_CONTEXT` | Never infer source from prefix. |
| T13 | `LG-12345X` inside approved legacy cohort | `FAIL_PATTERN` | Legacy branch still enforces strict regex. |
| T14 | `order_ref = ' ORD-12345678'` | `FAIL_PATTERN` | Never auto-trim to hide source defects. |
| T15 | `ORD-１２３４５６７８` with full-width digits | `FAIL_PATTERN` | Contract requires ASCII digits. |
| T16 | Registry connection failure preventing policy snapshot load | `CHECK_ERROR` at integration layer | Never treat "unable to check" as PASS. |
| T17 | Two policies match the same legacy record | Policy-overlap alert | Prevent non-deterministic exception governance. |

**The most critical test cases are usually negative tests**, because a tiny regex tweak can accidentally whitelist bad data across every source. Test `valid_from`/`valid_to` boundaries, timezone transitions, and backfill intakes right on cutoff edges.

## 9. Monitoring, Alerting, and Handling Rejected Records

Exception management is part of the **data control lifecycle**—it does not end after editing SQL or Java. Collect these signals:

| Metric / Alert | Breakdown | Meaning |
| --- | --- | --- |
| `standard_pass_count` & rate | Source, schema, date | Adoption of new standard format. |
| `approved_variant_count` & rate | `policy_id`, tenant, source, schema | Variant usage volume and whether it declines on schedule. |
| `fail_pattern_count` & samples | Source, channel, prefix, version | Real errors or unconfirmed new source format. |
| `missing_count` | Source, event type | **Completeness** defects separate from regex validity. |
| `unknown_context_count` | Connector, pipeline stage | Missing/invalid context hiding true outcomes. |
| `exempted_count` & expiring waivers | Owner, rule, expiry date | Are waivers growing instead of fixing root causes? |
| `policy_expiry_risk` | Policy & source | Are legacy codes still arriving near sunset date? |
| `policy_overlap_count` / `registry_check_error` | Governance store | Conflicting decisions or failed check execution? |
| `no_data` / missing expected events | Source / manifest | Is a clean PASS rate caused by a silent source? |

### 9.1. Do Not Look Only at Aggregate Rates

Suppose a stream receives 9,800 events from a new API and 200 events from legacy POS; the new API passes at 99.9% while POS is only 50% valid. Aggregate metrics hide that POS is hitting the wrong branch or sending broken metadata. Reports should include:

- **Numerators and denominators** per cohort, not percentages alone.
- Standard rate, approved-variant rate, failures, exemptions, and unknown context.
- **Expected** vs. arrived source event counts so missing records cannot pass silently.
- **Rule version, policy ID, as-of timestamp, cohort, time window**, and link to approval evidence.
- Latency and quarantine counts so well-validated data that misses SLAs is still visible.

When a cohort has only 1–2 rows, report sample size and uncertainty; yet **never ignore critical defects merely because sample size is small**.

### 9.2. Flow When a Record Fails

~~~mermaid
flowchart TD
    A[Ingest record and preserve raw value] --> B[Verify authoritative context]
    B --> C{Sufficient context?}
    C -->|No| D[UNKNOWN_CONTEXT: verify/quarantine]
    C -->|Yes| E{Matches standard pattern?}
    E -->|Yes| F[PASS_STANDARD]
    E -->|No| G{Matches legacy pattern?}
    G -->|No| H[FAIL_PATTERN or MISSING: log error]
    G -->|Yes| I{Approved policy and within window?}
    I -->|Yes| J[PASS_APPROVED_VARIANT + policy_id]
    I -->|No| H
    H --> K{Valid waiver for this violation?}
    K -->|Yes| L[EXEMPTED: risk + approval + expiry]
    K -->|No| M[FAIL: quarantine/alert by severity]
    D --> N[Reconcile source, fix context or data]
    M --> N
    N --> O[Re-run versioned rule, idempotent backfill]
    J --> P[Monitor legacy branch usage rate]
    F --> P
    L --> P
    O --> P
~~~

Simplified diagram: when a record **lacks** a required value, classify `MISSING` **before** running regex. If the policy registry fails, emit `CHECK_ERROR` and route to system error handling—never turn it into `FAIL_PATTERN` or `PASS`.

**Handling principles:**

1. **Preserve raw values** and source metadata; never alter data to inflate PASS.
2. Attach `rule_id`, `rule_version`, `policy_id`, `reason_code`, `run_id`, `as_of`, and safe trace keys to every verdict.
3. For `FAIL_PATTERN`, record specifically why it failed legacy eligibility—not just "regex mismatch"—to aid source reconciliation.
4. Quarantine/block at **high-risk points of use**; do not necessarily halt all sources over one bad record.
5. Never infinitely retry malformed records; retries belong only to transient execution errors. After fixing the source or updating approved policies, replay with **idempotency**.
6. Never relabel late records as "on time" simply because they were eventually backfilled; validity and timeliness remain independent dimensions.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing new values in profiling and adding `.*` to regex. | Nearly anything passes, destroying control value. | Verify contract and build a narrowly scoped branch. |
| Extending legacy allowance to all tenants/sources. | Unapproved sources slip past rules. | Constrain source, tenant, channel, schema, and time simultaneously. |
| Determining source from prefix of the field under test. | Records can "self-grant" exceptions. | Use authoritative source metadata validated separately. |
| Counting waivers as validity-passing data. | Quality rates inflate artificially; accepted risk becomes invisible. | Keep `EXEMPTED` separate from PASS. |
| Creating legacy rules with no sunset date. | Old contracts linger forever, stalling migration. | Set generation sunset, intake cutoff, owner, and migration plan. |
| Rewriting history with a new `as_of` without saving policy versions. | Historical results become non-reproducible. | Snapshot policies, audit approvals, and define backfill rules. |
| Sending `NULL` into legacy branches before completeness checks. | Missing fields turn into format errors or fake PASSes. | Keep an explicit `MISSING` branch and check applicability. |
| Hiding no-data sources or `UNKNOWN` sources from dashboards. | Local failures and silent drops go unnoticed. | Monitor `NO_DATA`, `UNKNOWN_CONTEXT`, and source manifests. |
| Replaying quarantined records without key checks. | Risks duplicate records or events. | Enforce idempotency, manifest reconciliation, and uniqueness checks. |
| Copying regex between SQL and Java without testing. | Divergent escaping, Unicode, full-match, and flags. | Run shared test suites against identical rule/policy snapshots. |
| Approving policies lacking justification or overlapping others. | Unclear accountability and weak auditability. | Require approval, evidence, uniqueness, and conflict checks. |
| Silently normalizing inputs before evaluation. | Loses evidence of bad source inputs and risks ID collisions. | Normalize only per contract; retain raw and two-stage outcomes. |

## 11. Hands-on Exercise

A commerce platform has two sources: `API_V2` using standard `^ORD-[0-9]{8}$`, and `POS_LEGACY`. A legacy branch `LG-[0-9]{6}` is approved **only** for tenant A, source `POS_LEGACY`, schema version 1, channel STORE, events in November 2026, and intakes before **2026-12-03 00:00+07**. Metadata, versions, and timestamps are reliably stored.

Across 1,000 intakes in one day:

- **850** match the standard pattern.
- **70** `LG-xxxxxx` match the legacy pattern and **meet the full approved scope**.
- **20** `LG-xxxxxx` match the legacy shape yet arrived from `API_V2`.
- **25** have non-empty values matching neither pattern.
- **15** are missing/empty.
- **10** violate rules yet hold valid, authorized, unexpired **per-ID waivers**.
- **10** intakes lack identifiable source/schema metadata.

**Tasks:**

1. Classify all 1,000 rows into `PASS_STANDARD`, `PASS_APPROVED_VARIANT`, `FAIL_PATTERN`, `MISSING`, `EXEMPTED`, and `UNKNOWN_CONTEXT`.
2. Compute the **contract-valid rate on the decided applicable cohort**, keeping waivers out of the numerator. Compare with the standard-only match rate.
3. Explain why the 20 legacy-shaped codes from `API_V2` cannot pass merely because they look like `POS_LEGACY`.
4. If `POS_LEGACY` upgrades to schema v2, should `LG-[0-9]{6}` continue automatically? What evidence and changes are required?
5. A legacy order has `event_at` on Nov 30 yet `ingested_at` at exact **Dec 03 00:00+07**. What does the illustrative rule return? How should valid backfill be handled?
6. List the **three most important negative test cases** and **two monitoring metrics** to stop exceptions from leaking out of scope.
7. If the policy registry is unreachable during a batch load, what must the system do to avoid turning "unable to check" into PASS?

### Suggested Answers

1. `PASS_STANDARD = 850`, `PASS_APPROVED_VARIANT = 70`, `FAIL_PATTERN = 20+25=45`, `MISSING = 15`, `EXEMPTED = 10`, `UNKNOWN_CONTEXT = 10`; total **1,000**.
2. Decided applicable cohort = `1,000-10=990`. Contract-valid rate = `(850+70)/990 ≈ 92.93%`; standard-only rate = `850/990 ≈ 85.86%`. **10 waivers are not PASS**; 10 unknown-context cases are reported separately.
3. Policy eligibility is a **conjunction of simultaneous constraints**: legacy pattern + `POS_LEGACY` + tenant A + schema 1 + channel STORE + time windows. `API_V2` fails the source constraint, so it stays `FAIL_PATTERN`.
4. **No.** Confirm the schema v2 contract, approve a new legacy policy if genuinely needed, and test across versions; by default v2 follows the standard format or newly published rules.
5. `ingest_before` is **exclusive**, so an intake landing exactly on that boundary does not get `PASS_APPROVED_VARIANT` in the normal stream even though `event_at` was in the old window. For backfill, route through an approved backfill workflow with explicit authorization, deadlines, and controls rather than loosening global regex.
6. Example tests: `API_V2` sending `LG-123456` must FAIL; `POS_LEGACY` schema v2 sending legacy code must FAIL; right source past cutoff must FAIL. Metrics: `approved_variant_count` by source/schema/`policy_id`; `fail_pattern_count` and `unknown_context_count` by source/time; also monitor expected source volumes.
7. Emit `CHECK_ERROR` at the integration layer, preserve unverified status, perform bounded retries, and protect points of use per severity. Only fall back to a verified cached policy snapshot if operational policy **explicitly permits it**; never treat registry failures as "exceptions granted to all."

## Key Takeaways

- A **valid exception** is a **conditional contract branch**, never an excuse to turn regex into `.*` or whitelist an entire source.
- Distinguish **PASS_STANDARD**, **PASS_APPROVED_VARIANT**, **MISSING**, **FAIL_PATTERN**, **EXEMPTED**, **UNKNOWN_CONTEXT**, and **CHECK_ERROR**; never collapse everything into a single `valid` boolean.
- Anchor exception branches to **authoritative context, version, scope, time windows, evidence, and approval**; admit records only when all conditions hold.
- Track **numerators, denominators, standard pass rate, variant pass rate, waivers, and unknown context**; never polish metrics by dropping hard-to-check records.
- Exceptions require **negative tests, cohort monitoring, retirement plans, and audit trails**; historical backfills and point-in-time validity must be governed explicitly.
- In `DATA_QUALITY`, SQL/Java detect and classify defects, while data trustworthiness still requires checking **completeness, accuracy, consistency, uniqueness, timeliness**, plus defect remediation, backfill, and purpose-aligned pipeline monitoring.
