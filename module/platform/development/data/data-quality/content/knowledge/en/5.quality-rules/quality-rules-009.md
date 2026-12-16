# Detecting Duplicate, Conflicting, and Obsolete Quality Rules

In a **DATA_QUALITY** system, data quality rules tend to multiply over time alongside new data sources, departments, software releases, and business changes. The same rule can be created multiple times under different names; two rules can demand conditions that **cannot simultaneously hold**; or an outdated rule can keep raising errors even after policy has changed.

For example, across the same VND paid orders, rule A requires **`amount_vnd >= 0`**, rule B writes **`0 <= amount_vnd`**, while rule C requires **`amount_vnd < 0`**. Rules A and B share identical meaning over defined numeric values; rule C contradicts them if all are mandatory acceptance criteria for a row. Before retiring or editing a rule, verify its **applicability scope, effective window, purpose, and owner**.

This lesson in the **Quality Rules** chapter guides you in identifying three problems: **duplicate/redundant rules**, **conflicting rules**, and **obsolete/stale rules**. Learners use rule profiles, logical comparisons, SQL, and Java to surface review candidates, assess impact across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, and manage changes traceably.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **syntactically duplicate rules**, **semantically duplicate rules**, **subsumed rules**, **conflicting rules**, and **business-obsolete rules**.
2. Compare rules by **subject, field, applicable record cohort, effective period, expected outcome, and enforcement level** before drawing conclusions.
3. Detect duplicate/conflict candidates using PostgreSQL queries and Java 17 code with explicitly stated edge cases.
4. Identify obsolete rules via **policy evidence, versions, and effective timestamps**, rather than relying solely on low `FAIL` counts.
5. Design workflows to review, replace, measure impact, preserve historical outcomes, and roll out changes safely into pipelines.

## 2. Definitions: three distinct problems

| Problem type | Signal | Caution required | Handling path |
|---|---|---|---|
| **Duplicate** | Two rules check the same condition on the same set and effective period | Could be exact duplicate, logical equivalent, or only partial-scope overlap | Select canonical rule, check dependencies, then merge/retire redundant rule |
| **Subsumption/redundancy** | Passing a stricter rule always guarantees passing a weaker rule on the same data | Not synonymous with equivalence; weaker rule may still classify severity | Review goals and retain needed thresholds |
| **Conflict** | No value can simultaneously satisfy all mandatory conditions in the domain | True conflict only when conditions **apply together**, share interpretation, and overlap in time | Identify owner, authoritative policy, and priority version |
| **Obsolete/stale** | Rule relies on superseded assumptions/processes, retired references, or old schemas | Few errors or past end dates alone do not prove uselessness | Verify evidence, transition lifecycle safely, retain history |

**Distinguish rule duplication from data duplication.** Two records sharing `order_id` relate to **data uniqueness**; two definitions both checking unique `order_id` indicate **rule duplication**. Both need tracking, yet use different denominators and handling mechanisms.

## 3. Why do rules frequently overlap?

Large systems often have independent teams managing rules:

- Data ingestion validates payload structure, numeric formats, and NULLs.
- Data warehouses validate table integrity and key relationships.
- Finance validates monetary amounts, reconciliation, and document accuracy.
- Operations validates late data, event volumes, and SLAs.
- Monitoring platforms recompute failure metrics and detect anomalies.

Without a **versioned catalog**, the same condition gets implemented in multiple places with slightly different names, syntax, or datasets. Conversely, one team updates a rule while another does not, introducing conflicts.

**Example:** a vendor shifts fulfillment from home delivery to in-store pickup. A rule stating “every order must have a shipping address” keeps flagging pickup orders, even though that field is no longer mandatory in that context. This is a candidate for **obsolete or mis-scoped rule**, not necessarily missing input data.

## 4. To compare rules, describe every rule completely

Never store only a bare SQL snippet like `amount_vnd >= 0`. You need a comparable **rule contract**:

| Attribute | Example | Why needed? |
|---|---|---|
| **rule_id / rule_version** | AMOUNT_NON_NEGATIVE / v3 | Immutable identity and change history |
| **rule_name / description** | Paid order amount is non-negative | Understand business intent |
| **entity / grain** | orders / one order row | Avoid confusing event rows with order entities |
| **field / type / unit** | amount_vnd / numeric / VND | Prevent comparing mismatched types or units |
| **population / predicate** | status = PAID, country = VN | Pinpoint exact applicable set |
| **check expression / normalized predicate** | amount_vnd >= 0 | Compare logic instead of raw text strings |
| **null policy** | NULL = UNKNOWN; completeness tracked separately | Avoid treating SQL NULL as boolean FALSE |
| **valid_from / valid_to** | [Dec 01, open-ended) | Know when the rule is active |
| **severity / enforcement** | BLOCK / WARN / MONITOR | Know whether the rule is mandatory |
| **owner / evidence / reference** | Finance / policy FIN-2026-04 | Know who verifies rule correctness |
| **lifecycle / replacement_id** | ACTIVE / replaced by AMOUNT_V4 | Govern replacement and retain history |
| **metric_id / downstream consumers** | dq.amount_validity.v3 | Avoid deleting rules relied upon by reports/alerts |

Also record **source schema version**, reference source, timezone/window, creation/update timestamps, and change rationale. When the same rule exists at both producer and warehouse layers as **two intentional lines of defense**, keep both while naming their roles clearly. Identical expressions do not automatically mean one copy should be deleted.

### 4.1. Applicability scope is mandatory during comparison

Suppose:

- A: `amount_vnd >= 0` **for PAID orders in Vietnam**.
- B: `amount_vnd < 0` **for PENDING orders in Vietnam**.
- C: `amount_usd >= 0` **for PAID orders in the US**.

A and B **do not conflict at record level** if PAID and PENDING are mutually exclusive statuses in the same snapshot. A and C are also not identical checks because **units, fields, and populations** differ.

Compare at minimum: **entity/grain, record cohort, field/unit, effective window, NULL policy, and enforcement level**. If two populations **partially overlap**, conflicts or duplicates may exist only **within the intersection**.

## 5. Detecting duplicates: from identical text to identical meaning

### 5.1. Exact definition duplicates

Two rules share the same normalized expression, scope, effective window, and evaluation logic:

- R01: `amount_vnd >= 0`.
- R02: `amount_vnd >= 0`.

If both run on the exact same cohort with matching enforcement, they are **exact duplicate candidates**. Still check for differences in **owner, deployment point, accountability, and downstream consumers** before merging.

### 5.2. Semantically duplicate yet syntactically different

For example, over non-NULL numeric values:

- `amount_vnd >= 0`.
- `0 <= amount_vnd`.
- `NOT (amount_vnd < 0)`.

All three yield identical PASS/FAIL on finite numbers within the same comparison domain. However, when NULL or NaN can appear, or missing values follow different rules, verify **UNKNOWN** handling and engine semantics. Never rely solely on **SQL string matching** to claim equivalence.

One strategy is **structural normalization**: convert comparisons into `(field, operator, constant)` form, sort AND clauses when valid, and store data types, NULL policy, and rule versions. Normalization is a **candidate-generation tool**, not a universal proof of equivalence for arbitrary formulas.

### 5.3. Partial scope or time overlap

- R01: `amount_vnd >= 0` for PAID orders starting Dec 01.
- R06: `amount_vnd >= 0` for PAID orders from Dec 05 up to Dec 20.

Both rules repeat the same check **within [Dec 05, Dec 20)**, while R01 spans a wider window. Running both on Dec 10 data emits duplicate violations/alerts for the same row. This is a **partial overlap**, requiring review of applicability and intent.

### 5.4. Subsumption: stricter does not mean equivalent

Over numeric values, **`amount_vnd > 0`** implies **`amount_vnd >= 0`**, yet the converse fails because **0** satisfies the second without satisfying the first.

If both are **BLOCK** rules on the exact same population, `>= 0` does not change which records pass once `> 0` is enforced. Still, `>= 0` can distinguish **negative** from **zero** in root-cause investigation or satisfy legacy contracts. Tag it **IMPLICATION_REVIEW** rather than auto-deleting.

## 6. Detecting conflicts: checking satisfiability

Two rules **conflict on acceptance criteria** if on the **same eligible data**, no value can make both mandatory conditions PASS simultaneously.

For example:

\[
x \ge 0 \quad\land\quad x < 0
\]

No finite real number satisfies both inequalities. If both are **BLOCK** rules with matching scope and effective time, the pipeline cannot accept any record with a valid `x`.

| Rule pair with same scope | Conclusion | Notes |
|---|---|---|
| `x >= 0` and `x < 0` | **Conflict** | No number satisfies both |
| `x > 0` and `x <= 0` | **Conflict** | No number satisfies both |
| `x >= 0` and `x <= 0` | **No conflict** | `x = 0` satisfies both |
| `x > 0` and `x >= 0` | **Subsumption** | Rule `> 0` is stricter |
| `status = PAID` and `status = FAILED` | **Conflict if** same record, same snapshot, both mandatory | Across two distinct timestamps, could be valid |
| `event_at <= cutoff` and `ingested_at > cutoff` | **Cannot conclude from expression** | Two distinct variables; a late event satisfies both |

**UNKNOWN is not an escape hatch from conflicts:** when data lacks prerequisites for evaluation, manage missingness/unverified defects separately. Never treat a NULL record as passing two contradictory rules just because SQL uses three-valued logic.

With complex expressions, exceptions, nested ORs, reference lookups, or UDFs, syntactic pattern matching is **insufficient**. You may need counterexample datasets, logical/SMT solvers, or business-owner review. Automated tools should output **“conflict candidates”** with evidence and confidence rather than claiming formal proof across all rule types.

### 6.1. Different actions are not necessarily a conflict

Rule A may alert (**WARN**) when missing rate > 0.5%, while rule B blocks (**BLOCK**) at > 2%. These serve **different severity tiers**: 1% triggers WARN, 3% triggers both. That is not a conflict.

Conversely, if one policy demands “always accept” and another demands “always reject” the exact same transaction under identical conditions, review **action/precedence logic**, even if the check predicates match. Hence catalogs must record both **predicates** and **decision/action semantics**.

## 7. Detecting obsolete rules: evidence is required

A rule may become **obsolete** when business policies, schemas, reference sources, ingestion channels, or SLA targets change. Yet three distinct phenomena exist:

- **Expired effective window:** does not apply to new events after `valid_to`, yet may still be needed when **backfilling historical data**.
- **Unexecuted rule:** possibly dropped by a pipeline bug or deployment omission; does not prove business no longer needs it.
- **Business-obsolete rule:** data owner confirmed it was superseded, has no remaining target, or no longer measures the right requirement.

Evidence-backed example:

**Before 2026-12-05:** PAID orders sent SMS notifications and required a phone number. **From 2026-12-05:** the business switched to email notifications; once the new policy is confirmed, phone numbers are **no longer required for new orders**, replaced by email. End-date the old rule for new data while keeping it available to check records originating **before the cutover date**.

Signals to place in a **review queue** rather than auto-declaring stale:

| Signal | Hypothesis to verify |
|---|---|
| Zero records in applicable cohort across many periods | Did the source stop, filter break, schema change, or business really retire? |
| Rule stays 100% PASS for a long stretch | Is data clean, enforced upstream by producer, or is the rule broken/ineffective? |
| Target column renamed/removed in new schema | Is there an un-updated mapping or version migration? |
| Reference source hasn't updated in a long time | Did the feed stop, or is reference data naturally static? |
| Rule points to an expired policy | Is there an official replacement policy and cutover date? |
| Sudden spike in UNKNOWN/SKIPPED rate | Broken connection, missing reference, or applicability condition drifted? |

**Never retire a rule solely because it stops emitting failures.** A non-negative amount check remains vital even across years with zero negative records.

## 8. Example catalog and pairs needing review

Suppose rules validate **`amount_vnd`** on **PAID orders in Vietnam**. Effective intervals follow **`[valid_from, valid_to)`**; blank `valid_to` means open-ended.

| Rule | Applicable cohort | Condition | Effective window | Status | Remarks |
|---|---|---|---|---|---|
| **Q01** | PAID:VN | amount_vnd >= 0 | From 2026-12-01 | ACTIVE | Baseline rule |
| **Q02** | PAID:VN | amount_vnd >= 0 | From 2026-12-01 | ACTIVE | Duplicate candidate of Q01 |
| **Q03** | PAID:VN | amount_vnd < 0 | From 2026-12-01 | ACTIVE | Conflicts with Q01/Q02 if both BLOCK |
| **Q04** | PENDING:VN | amount_vnd >= 0 | From 2026-12-01 | ACTIVE | Different cohort |
| **Q05** | PAID:VN | amount_vnd > 0 | From 2026-12-01 | ACTIVE | Stricter than Q01; review zero-value policy |
| **Q06** | PAID:VN | amount_vnd >= 0 | 2026-12-05 to before 2026-12-20 | ACTIVE | Overlaps Q01 over part of window |
| **Q07** | PAID:VN | customer_phone required | Up to before 2026-12-05 | RETIRED | Documented email cutover; still needed for history |

Key examples:

- **Q01 and Q02:** identical condition, scope, and effective period.
- **Q01 and Q03:** conditions cannot both pass; verify whether both carry **BLOCK** enforcement.
- **Q01 and Q04:** same non-negative check yet different order cohorts; do not flag duplicate merely for matching expressions.
- **Q01 and Q05:** subsumption relationship; does not prove Q01 can be dropped.
- **Q01 and Q06:** duplicate during overlapping effective dates.
- **Q07:** retired for current policy; historical backfills still require the old version for accurate evaluation.

A single rule can appear in **multiple candidate pairs**. Never sum conflict pairs to report “number of broken rules”: distinguish **detected pairs**, **affected rules**, and **impacted business units**.

## 9. PostgreSQL practice: finding basic duplicate and conflict pairs

The PostgreSQL snippet below constructs Q01–Q07 and surfaces candidate pairs on **evaluation date 2026-12-10**. For automated comparison, numeric rules are normalized into **field, operator, and boundary**; normalizing real-world SQL expressions is a separate step that must itself be verified.

~~~sql
WITH rules (
    rule_id, entity_name, cohort, field_name, op, boundary,
    valid_from, valid_to, lifecycle_status
) AS (
    VALUES
        ('Q01', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q02', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q03', 'orders', 'PAID:VN', 'amount_vnd', '<', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q04', 'orders', 'PENDING:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q05', 'orders', 'PAID:VN', 'amount_vnd', '>', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q06', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-05', DATE '2026-12-20', 'ACTIVE'),
        ('Q07', 'orders', 'PAID:VN', 'customer_phone', 'IS_NOT_NULL',
         NULL::numeric, DATE '2026-01-01',
         DATE '2026-12-05', 'RETIRED')
),
applicable AS (
    SELECT *
    FROM rules
    WHERE lifecycle_status = 'ACTIVE'
      AND daterange(valid_from, valid_to, '[)')
          @> DATE '2026-12-10'
),
pairs AS (
    SELECT
        a.rule_id AS rule_a,
        b.rule_id AS rule_b,
        a.op AS op_a,
        b.op AS op_b,
        a.boundary AS value_a,
        b.boundary AS value_b,
        a.valid_from AS from_a,
        b.valid_from AS from_b,
        a.valid_to AS to_a,
        b.valid_to AS to_b
    FROM applicable AS a
    JOIN applicable AS b
      ON a.rule_id < b.rule_id
     AND a.entity_name = b.entity_name
     AND a.cohort = b.cohort
     AND a.field_name = b.field_name
     AND a.boundary IS NOT DISTINCT FROM b.boundary
     AND daterange(a.valid_from, a.valid_to, '[)')
         && daterange(b.valid_from, b.valid_to, '[)')
),
classified AS (
    SELECT
        rule_a, rule_b,
        CASE
            WHEN op_a = op_b
             AND from_a = from_b
             AND to_a IS NOT DISTINCT FROM to_b
                THEN 'EXACT_DUPLICATE'
            WHEN op_a = op_b
                THEN 'OVERLAP_DUPLICATE'
            WHEN (
                op_a IN ('>', '>=')
                AND op_b IN ('<', '<=')
                AND (op_a = '>' OR op_b = '<')
            ) OR (
                op_b IN ('>', '>=')
                AND op_a IN ('<', '<=')
                AND (op_b = '>' OR op_a = '<')
            )
                THEN 'CONTRADICTION_CANDIDATE'
            WHEN (op_a = '>' AND op_b = '>=')
              OR (op_a = '>=' AND op_b = '>')
              OR (op_a = '<' AND op_b = '<=')
              OR (op_a = '<=' AND op_b = '<')
                THEN 'IMPLICATION_REVIEW'
            ELSE 'NONE'
        END AS finding
    FROM pairs
)
SELECT rule_a, rule_b, finding
FROM classified
WHERE finding <> 'NONE'
ORDER BY finding, rule_a, rule_b;
~~~

Applied to the sample catalog, **candidate pairs** are:

| Finding type | Pair count | Examples |
|---|---:|---|
| EXACT_DUPLICATE | **1** | Q01–Q02 |
| OVERLAP_DUPLICATE | **2** | Q01–Q06, Q02–Q06 |
| CONTRADICTION_CANDIDATE | **4** | Q01–Q03, Q02–Q03, Q03–Q05, Q03–Q06 |
| IMPLICATION_REVIEW | **3** | Q01–Q05, Q02–Q05, Q05–Q06 |

**Q04 is excluded** because `PENDING:VN` differs from `PAID:VN`. **Q07 is excluded** because it is RETIRED and inactive on 2026-12-10. These pairs are **arithmetic-form candidates** only; confirming a real data-blocking conflict requires verifying both rules are **mandatory enforcement**, share NULL policies, and have no overriding exceptions.

### 9.1. Limitations of the sample SQL detector

The query only checks **comparisons against the same constant** in a normalized catalog. It does not:

- Prove equivalence across arbitrary SQL expressions, OR branches, UDFs, or reference-table joins.
- Determine whether differently named cohorts overlap; `PAID:VN` is merely a governed scope label.
- Handle **different thresholds** (e.g., `x > 10` vs. `x < 5`), non-numeric data, NULL semantics, or waivers.
- Replace severity evaluation and keep/delete decisions.

Therefore, route outputs into a **review queue** with owners and evidence; never use the query to auto-delete rules.

## 10. Java 17 practice: modeling and checking simple rule pairs

The Java example below uses explicit types, checks **overlap of `[from, to)` intervals**, and classifies basic numeric forms. The same detection pattern fits catalog-review tooling; avoid attempting to parse arbitrary SQL expressions via regex.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;

public final class RuleCatalogReview {
    enum Op { GE, GT, LE, LT }
    enum Finding {
        NONE, EXACT_DUPLICATE, OVERLAP_DUPLICATE,
        CONTRADICTION_CANDIDATE, IMPLICATION_REVIEW
    }

    record Rule(
        String id, String entity, String cohort, String field,
        Op op, BigDecimal bound,
        LocalDate from, LocalDate to, boolean active
    ) {}

    // null in 'to' means open-ended.
    static boolean overlaps(Rule a, Rule b) {
        return (a.to() == null || b.from().isBefore(a.to()))
            && (b.to() == null || a.from().isBefore(b.to()));
    }

    static boolean lower(Op op) {
        return op == Op.GE || op == Op.GT;
    }

    static boolean upper(Op op) {
        return op == Op.LE || op == Op.LT;
    }

    static Finding review(Rule a, Rule b) {
        if (!a.active() || !b.active()
                || !Objects.equals(a.entity(), b.entity())
                || !Objects.equals(a.cohort(), b.cohort())
                || !Objects.equals(a.field(), b.field())
                || !overlaps(a, b)
                || a.bound().compareTo(b.bound()) != 0) {
            return Finding.NONE;
        }

        if (a.op() == b.op()) {
            boolean samePeriod =
                a.from().equals(b.from())
                && Objects.equals(a.to(), b.to());
            return samePeriod
                ? Finding.EXACT_DUPLICATE
                : Finding.OVERLAP_DUPLICATE;
        }

        boolean noSharedNumericValue =
            (lower(a.op()) && upper(b.op())
                && (a.op() == Op.GT || b.op() == Op.LT))
            || (lower(b.op()) && upper(a.op())
                && (b.op() == Op.GT || a.op() == Op.LT));

        if (noSharedNumericValue) {
            return Finding.CONTRADICTION_CANDIDATE;
        }

        boolean implication =
            (a.op() == Op.GE && b.op() == Op.GT)
            || (a.op() == Op.GT && b.op() == Op.GE)
            || (a.op() == Op.LE && b.op() == Op.LT)
            || (a.op() == Op.LT && b.op() == Op.LE);

        return implication
            ? Finding.IMPLICATION_REVIEW
            : Finding.NONE;
    }

    static Rule create(
        String id, String cohort, Op op,
        String from, String to
    ) {
        return new Rule(
            id, "orders", cohort, "amount_vnd",
            op, BigDecimal.ZERO,
            LocalDate.parse(from),
            to == null ? null : LocalDate.parse(to), true
        );
    }

    public static void main(String[] args) {
        Rule q01 = create(
            "Q01", "PAID:VN", Op.GE, "2026-12-01", null);
        Rule q02 = create(
            "Q02", "PAID:VN", Op.GE, "2026-12-01", null);
        Rule q03 = create(
            "Q03", "PAID:VN", Op.LT, "2026-12-01", null);
        Rule q04 = create(
            "Q04", "PENDING:VN", Op.GE, "2026-12-01", null);
        Rule q05 = create(
            "Q05", "PAID:VN", Op.GT, "2026-12-01", null);
        Rule q06 = create(
            "Q06", "PAID:VN", Op.GE, "2026-12-05", "2026-12-20");

        List<Rule> samples = List.of(
            q01, q02, q03, q04, q05, q06);

        for (int i = 0; i < samples.size(); i++) {
            for (int j = i + 1; j < samples.size(); j++) {
                Rule a = samples.get(i);
                Rule b = samples.get(j);
                Finding finding = review(a, b);
                if (finding != Finding.NONE) {
                    System.out.println(
                        a.id() + " / " + b.id() + ": " + finding);
                }
            }
        }
    }
}
~~~

Partial output:

~~~text
Q01 / Q02: EXACT_DUPLICATE
Q01 / Q03: CONTRADICTION_CANDIDATE
Q01 / Q05: IMPLICATION_REVIEW
Q01 / Q06: OVERLAP_DUPLICATE
~~~

This Java code illustrates **structural rule classification**, not evaluating individual order rows. For a production catalog:

1. Filter by **evaluation date** and rule lifecycle status before comparing.
2. Validate **`from < to`** when `to` is non-null, matching units, data types, and NULL policies.
3. Extend analysis for differing bounds, value sets, expression trees, and intersecting cohorts.
4. Persist **`finding_id`, `rule_a_version`, `rule_b_version`, `detector_version`, `evidence`**, and review state.

For catalogs with tens of thousands of rules, avoid unconditional O(n²) all-pairs comparisons. Partition by **`entity/field/cohort/type`**, index by time intervals, and compare only within relevant buckets.

## 11. Detecting rules past their effective window yet unretired

A query can flag **review candidates** where a rule stays ACTIVE even after its effective end date has passed:

~~~sql
WITH catalog (
    rule_id, lifecycle_status, valid_to,
    replacement_id, retirement_approved
) AS (
    VALUES
        ('Q07', 'RETIRED', DATE '2026-12-05',
         'Q08', TRUE),
        ('Q08', 'ACTIVE', NULL::date,
         NULL::text, FALSE),
        ('Q09', 'ACTIVE', DATE '2026-11-30',
         NULL::text, FALSE)
)
SELECT
    rule_id,
    CASE
        WHEN lifecycle_status = 'RETIRED'
             AND retirement_approved THEN 'RETIRED_CONFIRMED'
        WHEN lifecycle_status = 'ACTIVE'
             AND valid_to <= DATE '2026-12-10'
            THEN 'REVIEW_EXPIRED_SCOPE'
        ELSE 'NO_FINDING'
    END AS review_state
FROM catalog
ORDER BY rule_id;
~~~

Output: **Q07 = RETIRED_CONFIRMED**, **Q08 = NO_FINDING**, **Q09 = REVIEW_EXPIRED_SCOPE**. Q09 **cannot automatically be declared obsolete**: it might remain active for validating historical events, or its lifecycle metadata simply wasn't updated.

A retirement confirmation record should include: **new policy, owner sign-off, effective date, replacement rule, dependent pipelines, backfill plan, metric versions, and rollback procedure**. Marking RETIRED must not delete historical definitions—old rules are needed to explain past reports under the versions active back then.

## 12. Measuring impact before merging or retiring rules

Before editing the catalog, **evaluate in parallel** the current rule and proposed change against the **same snapshot**. Suppose 1,000 PAID orders contain:

- 20 orders with `amount_vnd < 0`;
- 10 orders with `amount_vnd = 0`;
- 970 orders with `amount_vnd > 0`.

Applying both Q01 (`>= 0`) and Q05 (`> 0`):

| Record type | Row count | Q01 (`>= 0`) | Q05 (`> 0`) |
|---|---:|---|---|
| Negative | 20 | FAIL | FAIL |
| Zero | 10 | PASS | FAIL |
| Positive | 970 | PASS | PASS |

Q01 achieves **980/1,000 = 98%**; Q05 achieves **970/1,000 = 97%**. Dropping Q05 and keeping only Q01 **accepts 10 additional zero-amount rows**. Thus even though Q05 subsumes Q01, removing the **stricter rule** changes business behavior. If both are BLOCK, dropping Q01 while keeping Q05 keeps accepted rows unchanged, yet may break **an error code** or dashboard keyed to Q01.

Even for exact duplicates, removing one copy may remove a **defense-in-depth layer** even if accepted rows stay identical. Check **alerts, SLAs, reports, audits, downstream rule dependencies, and owner lists**.

For potential conflicts, examine:

- **Frequency in the intersection:** a logical conflict may go unnoticed if the intersection cohort is currently empty.
- **FAIL/WARN policy impact:** two opposing WARN rules do not automatically halt records in the pipeline.
- **Historical status:** errors caused by rule changes vs. real data changes vs. UNKNOWN rows.
- **Coverage:** evaluable units, available references, and outcomes across comparable timestamps.

When pass-rate definitions or populations change, issue a new **`metric_version`** or clearly annotate breaks in direct comparability.

## 13. Workflow for reviewing and resolving findings

A clear governance workflow:

~~~mermaid
flowchart TD
    A["Collect versioned rule catalog"] --> B["Filter by matching entity, scope, window, NULL policy"]
    B --> C["Normalize expressions / surface candidate pairs"]
    C --> D["Classify: duplicate, subsumption, conflict, stale"]
    D --> E["Gather evidence: policy, sample data, shadow results"]
    E --> F{"Owner confirms finding?"}
    F -- "Not yet" --> G["Keep REVIEW state, gather more evidence"]
    G --> E
    F -- "Yes" --> H["Decide: keep, merge, edit, retire, or replace"]
    H --> I["Impact assessment, versioning, rollout, rollback plan"]
    I --> J["Monitor outcomes and retain audit history"]
~~~

Concrete execution steps:

1. **Intake finding:** record rule pair, versions, overlapping scope, and suspicion reason.
2. **Clarify semantics:** review data contract, NULL handling, timezone, applicability, and enforcement level.
3. **Verify evidence:** use counterexamples, snapshots, and business docs; for reference rules, check effective dates and authoritative sources.
4. **Measure impact:** dual-run both versions on identical data, measuring `PASS`/`FAIL`/`UNKNOWN` deltas by source and severity.
5. **Approve decision:** pick the canonical rule; document which rule is replaced, from when, why, and by whom.
6. **Versioned rollout:** include transition plans for legacy sources, backfills, dashboards, downstream consumers, and rollback.
7. **Post-change monitoring:** watch error counts, coverage, and alerts. If unexpected discrepancies occur, use history to restore.

Never immediately purge retired rules if the system needs to reproduce reports, investigate incidents, or reconcile historical data. Keep **published versions immutable** with explicit lifecycle/replacement links.

## 14. Monitoring the health of the rule set itself

Beyond data pass rates, `DATA_QUALITY` should track **rule-catalog health metrics**:

| Metric | Suggested definition | Interpretation |
|---|---|---|
| **Duplicate candidate count** | Duplicate candidate pairs in a catalog snapshot | Drives review backlog, not confirmed broken rules |
| **Conflict candidate count** | Pairs with overlapping scope and unsatisfiable predicates per detector | Requires owner verification |
| **Unreviewed finding age** | Time findings remain in REVIEW | Measures governance backlog |
| **Stale review coverage** | Rules reviewed per policy / rules due for review | Measures rule maintenance cadence |
| **Rule ownership coverage** | Rules with valid owners / total in-scope rules | Supports incident routing |
| **Unknown outcome rate** | Checks returning UNKNOWN / applicable checks needing evidence | Surfaces missing references and dependencies |
| **Rule version churn** | Rule edits during period | Flags high churn needing root-cause review |

**Denominators must be explicit.** Candidate pairs can surge simply because total rules grew; monitor both rule count and reviewed pairs. Never make “zero alerts” the sole success metric: disabling a rule drops alerts without improving data quality.

Slice monitoring by **source, business domain, quality dimension, and severity**. For instance, two rules checking `customer_id` completeness may look identical in one source yet diverge sharply once one adds “mandatory only for home delivery.”

## 15. Common pitfalls

| Hasty claim | Why it can be wrong | Proper practice |
|---|---|---|
| “Two SQL snippets look alike, delete one” | Scope, owner, or defense layer may differ | Compare full contracts and downstream dependencies |
| “Different names mean no duplicate” | Predicates may be logically equivalent | Normalize structure and check semantics |
| “One rule > 0, one >= 0, so exact duplicate” | Value 0 separates the two rules | Record subsumption and measure impact |
| “One >= 0, one < 0, always conflicting” | May target disjoint cohorts or windows | Check intersection of scope and time |
| “Rule stopped failing, so it's obsolete” | The rule itself may be preventing defects | Require business evidence |
| “Expired rule can be deleted completely” | Historical backfills need old rules | Retain versions and effective windows |
| “UNKNOWN means PASS” | Artificially inflates pass rates | Measure indeterminate outcomes separately |
| “Merging rules has no metric impact” | Denominators, error codes, alerts, or bounds may shift | Shadow-run and version metrics |
| “Duplicate data and duplicate rules are the same” | Different units and root causes | Measure both separately |
| “Automated detectors can auto-resolve” | Complex logic requires business semantics | Treat findings as owner-reviewed candidates |

## 16. Practice exercise

A logistics unit has the following rules inspecting normalized parcel events. Evaluation window is **2026-12-10**, weight unit is kg:

| Code | Cohort | Condition | Validity |
|---|---|---|---|
| L01 | Handed-over orders in VN | `weight_kg > 0` | From Dec 01 |
| L02 | Handed-over orders in VN | `0 < weight_kg` | From Dec 01 |
| L03 | Handed-over orders in VN | `weight_kg >= 0` | From Dec 01 |
| L04 | Handed-over orders in VN | `weight_kg <= 0` | From Dec 01 |
| L05 | Preparing orders in VN | `weight_kg <= 0` | From Dec 01 |
| L06 | Handed-over orders in VN | `weight_kg > 0` | From Nov 01 to before Dec 01 |
| L07 | Handed-over orders in VN | `carrier_code` in set A/B | Until Dec 05; new policy adds C from Dec 05 |

Assume L01–L05 are all **BLOCK**, share the same NULL policy, and operate on parsed numeric values.

**Questions**

1. Which pair is a **semantic duplicate** candidate despite differing syntax?
2. Which pair has a **subsumption** relationship? If keeping only one of L01 and L03 to enforce positive weight when business forbids zero weight, which stays?
3. Do L01 and L04 conflict? What about L03 and L04?
4. Should a conflict be flagged between L01 and L05?
5. Does L06 duplicate L01 **on 2026-12-10**? Should L06 be erased from all historical records?
6. Why is L07 a **stale candidate**? What evidence and steps are needed to handle it?
7. If tested on 100 handed-over parcels—5 negative weight, 3 zero weight, 92 positive weight—compute PASS rates for L01 and L03.
8. Name at least **six metadata fields** mandatory for a rule detector to yield reliable findings.

### Suggested answers

1. **L01 and L02**, over numbers in the same domain, have identical meaning. Verify NULL/type handling and scopes in production.
2. **L01 is stricter than L03**: `weight > 0` implies `weight >= 0`. When 0 is forbidden, **keep L01** for enforcement; L03 may remain as an informational rule if justified.
3. **L01 and L04 conflict** because `x > 0` and `x <= 0` share no common value. **L03 and L04 do not conflict** because `x = 0` satisfies both.
4. **Do not auto-declare conflict** if “handed-over” and “preparing” are mutually exclusive cohorts at the same point in time.
5. **No**: L06 expired before Dec 10. Retain L06's version to evaluate November historical data when needed.
6. Verify the **policy adding carrier C**, approver, cutover timestamp, L07 status, replacement rule, historical datasets, and consumers; then transition with versions while preserving backfill capability.
7. **L01: 92/100 = 92%**; **L03: 95/100 = 95%**. The difference is exact: the 3 parcels with `weight = 0`.
8. Examples: **`rule_id`, `version`, `entity`, `grain`, `population`, `field/type/unit`, `normalized predicate`, `null policy`, `valid_from/to`, `severity`, `enforcement`, `owner`, `lifecycle`, `policy reference`, `replacement_id`**.

## 17. Key takeaways

- **Duplication** requires comparing **semantics, scope, and effective period**, not merely names or SQL strings.
- **Subsumption** is one-directional; stricter and weaker rules can serve distinct analytical or diagnostic goals.
- **Conflicts** require **co-applicable** conditions that **cannot simultaneously PASS** within the same verified context.
- **Obsolescence** is a governance conclusion requiring **business evidence, owners, versions, and timestamps**, never inferred solely from zero failures.
- SQL/Java generate **candidate findings**, while merging, replacing, and retiring rules require impact analysis, history preservation, and traceable approval.

In `DATA_QUALITY`, the quality of the **rule set itself** governs how accurately the six data quality dimensions are measured. A versioned catalog, candidate detection, review workflows, and trusted reference data keep pipelines free of duplicate alerts, contradictory rules, and stale checks misaligned with live operations.
