# Using Anonymized Data for Analytics

Data analytics helps organizations understand product usage behavior, measure service quality, and make decisions. However, analytical reports rarely need to know **who a specific individual is**. Using appropriately anonymized data can meet that need while reducing the personal data accessible to analysts, partners, or reporting systems.

In privacy protection practice, the goal is not merely deleting names and phone numbers. Analytical outputs must be designed around the purpose of use, limiting the ability to single out an individual, link records belonging to the same person, or infer private information from results. This is an application of **Privacy by Design** across the entire data lifecycle: minimal collection, access control, processing, sharing, retention, and timely deletion.

After this lesson, learners will be able to:

- Distinguish data with direct identifiers removed, pseudonymized data, and data assessed as anonymized within a specific usage context.
- Select an aggregation level, re-identification risk reduction techniques, and risk checks aligned with the analytical question.
- Design an analytics and reporting pipeline that does not expose personal data at the record level.
- Recognize limitations of anonymization, particularly when sharing outputs with third parties or allowing repeated queries.

## 1. Understanding "Anonymized Data" Properly in Analytics

**Raw personal data** may contain direct identifiers like names, emails, phone numbers, and customer IDs, as well as indirect attributes such as locations, activity timestamps, devices, or transaction histories. Combining multiple indirect attributes can sometimes suffice to identify a person even after names are stripped.

**Pseudonymization** replaces identifying information with substitute codes—for instance, changing `user_id` to `subject_token`. If mapping tables, decryption keys, the ability to link multiple events of one person, or sufficient auxiliary data still exist, the dataset retains privacy risks and generally must be governed as personal data.

**Anonymization** aims to ensure an individual can no longer be identified by means reasonably likely to be used in a given context. This is an outcome that must be **evaluated and verified**, not an automatic label gained after running a column-drop or identifier-hashing function. Linkability to new data, technological shifts, and publication scope can cause risk levels to change over time.

| Data Form | Example | Analytical Suitability | Privacy Considerations |
| --- | --- | --- | --- |
| Raw data | Individual events with email, exact timestamp, and exact location | Most detailed analysis | Strictly restrict access, purpose, retention, and scope of use |
| Pseudonymized data | Events with `subject_token`, email dropped, per-person history retained | Behavioral sequences, cohorts, user journeys | Events can still be linked; protect keys, mapping tables, and auxiliary attributes |
| Aggregated data | Active user counts by month and broad region | Dashboards, trend comparisons, planning | Small groups, cross-tabs, and overlapping queries can still expose individuals |
| Data assessed as anonymized | Outputs with reduced granularity verified against intended use | Analysis or sharing within the evaluated scope | Not inherently safe across all data sources, recipients, or points in time |

**Counterexample:** replacing `nguyen.a@example.com` with `8f3a...` does not make a row stating "visited a medical facility at 09:13 at a specific address" anonymous. Someone knowing schedules or holding external location data can still match and identify the subject. Hashing emails without an adequate mechanism can also be probed using common email lists; persistent hashes additionally allow tracking the same individual across tables.

## 2. Start from the Analytical Question, Not the Data Table

Before building a dataset for analysts, describe the **decision to be made** and the **minimum metrics** sufficient to answer it. For example:

> "We need to know monthly active user counts by broad region to allocate operational capacity."

This question typically does not require emails, phone numbers, GPS coordinates, per-second timestamps, individual purchase histories, or identifiers persistent across months. The output may need only three fields: `month`, `region`, `active_users`.

A sound output design should specify:

1. **Purpose and appropriate processing basis:** what question is the data answering, who is allowed to use it, and does it align with privacy notices and subject expectations? Subsequent anonymization does not retroactively legitimize initial collection or processing.
2. **Unit of measurement:** unique user, session, transaction, or device? Never equate "event count" with "person count".
3. **Actual granularity needed:** month instead of second; broad region instead of street address; age band instead of birth date; counts instead of individual rows.
4. **Recipient audience:** internal staff, processing vendors, research partners, or the public? Broader reach demands stricter risk assessment and output controls.
5. **Retention limits:** how long should source data, intermediate data, outputs, and backups be kept, and when should they be deleted or re-aggregated?

If the objective genuinely requires individual behavioral sequences, **pseudonymized data in a controlled environment** may be necessary rather than claiming anonymity. For overall statistics, prefer aggregating as early as possible.

## 3. Techniques for Generating Analytics-Ready Outputs

No single technique guarantees safety in every scenario. Typically, multiple techniques must be combined and re-evaluated together afterward.

| Technique | How It Is Applied | Analytical Value | Limitations to Check |
| --- | --- | --- | --- |
| **Field removal** | Exclude email, phone, detailed address, device ID from the analytics set | Eliminates unnecessary data | Remaining attributes may still allow indirect identification |
| **Aggregation** | Count users by month/region instead of exporting individual events | Suitable for KPIs and trends | Overly small groups, totals, and sub-tables can disclose suppressed figures |
| **Generalization** | Date → month; exact age → age band; ward → broad region | Preserves segment comparisons | Combining attributes may still form rare combinations |
| **Small-group suppression** | Suppress cells with few subjects; merge rare groups into larger ones where appropriate | Reduces risk of exposing one person or small group | Suppressed cells may be deduced from totals, percentages, or other exports |
| **Controlled perturbation** | Adjust statistics using designed mechanisms and error bounds | Supports large-scale data releases | Arbitrary noise does not equal a privacy guarantee |
| **Differential Privacy (DP)** | Query/release mechanism with contribution bounds, sensitivity, and privacy budget | Can quantify a privacy guarantee for the designed mechanism | Requires managing repeated queries, budget, and error; cannot simply add noise and call it DP |
| **Synthetic data** | Generate artificial datasets to test or explore patterns | Reduces need to give testers original records | Models may memorize or leak training data; must assess leakage |

### 3.1. k-anonymity and Related Metrics

**k-anonymity** checks whether every value combination of quasi-identifying attributes (*quasi-identifiers*, e.g., age band + region + occupation) appears in at least `k` corresponding records. When applied at the person level, avoid counting multiple records from the same individual as distinct subjects.

For example, after bucketing ages and generalizing addresses into regions, the combination `30–39 years + West region + rare occupation` has only one person. Even without a name, that individual stands out. You may need to merge occupations, widen age bands, or omit that slice.

However, **k-anonymity does not guarantee secrecy of sensitive attributes**: if everyone in the same group shares an identical diagnosis or private characteristic, that information can be inferred without pinpointing which row belongs to whom. Concepts like *l-diversity* and *t-closeness* examine sensitive attribute diversity or distribution, yet also offer no absolute guarantee against auxiliary data and new queries.

**Note:** a rule like "only display groups with at least 20 people" in a dashboard is a small-group suppression control; it **does not prove** the dataset satisfies k-anonymity or is anonymized.

### 3.2. When to Consider Differential Privacy?

If multiple users or partners can submit batches of statistical queries, simple small-group blocking may be insufficient. They can tweak filter conditions slightly, take the difference between two returned results, and infer information about an individual.

Differential Privacy provides a framework for designing analytical mechanisms so outputs resist significant change when one person's data is added or removed, under selected guarantee parameters. Proper implementation requires defining **one person as the unit of protection**, bounding each person's contribution, calculating query sensitivity, choosing a suitable noise mechanism, managing privacy budgets, and handling repeated queries. Smaller privacy parameters typically provide stronger protection at the cost of higher error; verify whether accuracy remains sufficient for business decisions.

Do not write an ad-hoc function adding/subtracting random numbers to every cell and claim "protected by DP". When this mechanism is needed in production, rely on professionally reviewed implementations and test both privacy and utility.

## 4. End-to-End Example: Monthly Active Users Report

Suppose a platform wants to evaluate regional demand to plan infrastructure placement. The source event table is managed inside a restricted-access zone:

| Source Field (Illustrative) | Include in Report? | Rationale |
| --- | --- | --- |
| `person_id` | No; used transiently only to count unique people | Contains per-person linkage |
| `occurred_at` | Not in exact form; truncate to month | Analysis only needs monthly trends |
| `macro_region` | Yes, at broad region level | Needed for infrastructure allocation decisions |
| `gps_location` | No | Detailed location does not serve the goal |
| `device_id`, `email` | No | Unneeded to compute metrics |
| `event_type`, `event_metadata` | Not for this question | May contain extensive out-of-scope behavioral data |

Recommended processing flow:

```mermaid
flowchart LR
    A[Identified event store<br/>Restricted access] --> B[Select purpose and minimal fields]
    B --> C[Normalize month and broad region]
    C --> D[Count unique people inside secure processing zone]
    D --> E[Check small groups and cross-table inference]
    E --> F[Assess risk and approve release]
    F --> G[Export aggregated report only]
```

Illustrative **PostgreSQL** SQL example (run inside an authorized analytics environment on source data with an appropriate processing basis):

```sql
-- Each person is assigned the region of their most recent event in each month.
-- The events_private table and intermediate records must not be exported externally.
WITH user_month AS (
    SELECT DISTINCT ON (
        date_trunc('month', occurred_at)::date,
        person_id
    )
        date_trunc('month', occurred_at)::date AS report_month,
        person_id,
        macro_region
    FROM events_private
    WHERE occurred_at >= DATE '2026-01-01'
      AND occurred_at <  DATE '2027-01-01'
      AND macro_region IS NOT NULL
    ORDER BY
        date_trunc('month', occurred_at)::date,
        person_id,
        occurred_at DESC
), monthly_counts AS (
    SELECT report_month, macro_region, COUNT(*) AS active_users
    FROM user_month
    GROUP BY report_month, macro_region
)
SELECT report_month, macro_region, active_users
FROM monthly_counts
WHERE active_users >= 20
ORDER BY report_month, macro_region;
```

Example output:

| report_month | macro_region | active_users |
| --- | --- | ---: |
| 2026-10-01 | North Region | 5,820 |
| 2026-10-01 | South Region | 7,410 |
| 2026-11-01 | North Region | 5,970 |

*Figures in the table are illustrative only and do not represent real data.* The query retains `person_id` during internal computation because counting unique individuals is required, yet **does not output** that field in the result. If a person's activity spans multiple regions within a month, the rule picking the latest event's region must be documented to avoid double-counting. If regional breakdown is unnecessary, `macro_region` can be dropped entirely to further minimize granularity.

The SQL query above illustrates only the **aggregation and small-group filtering step**. It is **insufficient** to declare the output anonymous: published totals, other accessible tables, rare group distributions, repeated query requests, and recipient external knowledge must also be examined. Never treat a `HAVING COUNT(*) >= 20` clause as an automatic safety certification.

### Scenario: Suppressed Cells Can Still Be Inferred

Suppose a report publishes `Region A = 120 people` and `Total = 125 people`, while hiding `Region B` because it has fewer than 20 people. Any reader can calculate `Region B = 125 - 120 = 5`. If only a very specific group of people resides in that region, that information may be sensitive.

This is **inference by subtraction (differencing)**. Mitigations include suppressing complementary cells (*complementary suppression*), merging regions, reducing overlapping published tables, or using statistical mechanisms with appropriate privacy guarantees. You must evaluate the **entire set of outputs a recipient can combine**, not merely individual cells in isolation.

## 5. Checking Re-identification Risk Before Use or Sharing

The assessment must reflect the data, recipients, accessible auxiliary sources, and impact if identified. Use these questions for review:

| Risk Type | Verification Question | Example Scenario |
| --- | --- | --- |
| **Singling out** | Is there a unique record, group, or attribute combination? | An employee of very advanced age in a small branch |
| **Linkability** | Can this table be joined with another via time, region, device, persistent ID, or other attributes? | Matching location reports with public event schedules |
| **Inference** | Can a sensitive attribute be deduced from a group or overlapping reports? | Everyone in a rare group shares the same health condition |
| **Adaptive querying** | Can users repeat queries with slightly altered filter conditions? | Comparing counts of "entire group" vs. "group minus one person" |
| **Context shift** | If the report is published more broadly or new datasets emerge, does risk rise? | A partner receives both an aggregated table and a detailed activity map |

A practical verification process typically covers:

1. **Check fields and granularity:** list direct identifiers, quasi-identifiers, sensitive attributes, and potentially identifying combinations.
2. **Test rare groups:** profile tiny groups, outliers, and highly homogeneous groups; compute at the person level when protecting individuals.
3. **Test linkage and inference:** adopt the recipient's viewpoint with reasonable external information; attempt to deduce suppressed cells from totals, ratios, or other report versions.
4. **Assess utility:** compare error and information loss against analytical requirements. If grouping or suppression distorts the report, refine the question or choose a more tightly controlled analytics environment.
5. **Approve by usage scope:** record assumptions, residual risks, approver, and authorized recipients. For high-risk processing, consider a privacy impact assessment under applicable laws and procedures.
6. **Re-assess upon change:** adding analytical dimensions, publishing extra tables, opening a query API, or sharing with new partners can all alter risk levels.

A report "safe to view internally" is not necessarily safe to post publicly. For the same table, differing recipient access rights and auxiliary data can lead to different conclusions.

## 6. Data Governance Across the Analytics Lifecycle

Using anonymized data is most meaningful when paired with operational controls rather than being treated as a final technical step.

### Before Analysis

- **Clear purpose specification and transparent notice:** explain collection scope, analytical purposes, and sharing appropriately; use data strictly for permitted purposes and bases.
- **Minimize collection upfront:** do not collect exact coordinates or device identifiers if only regional totals are required.
- **Role-based access control:** only necessary processing teams read source data; ordinary analysts use aggregated tables or controlled environments.

### During Processing

- **Segregate data zones:** keep source data and pseudonym mapping tables in separate protected zones; restrict copying into notebooks, logs, CSV files, or collaboration tools.
- **Control queries:** enforce limits on filter conditions, granularity, and export counts; log activity in compliance with data protection rules.
- **Manage documentation and versions:** record purpose, metric definitions, processing techniques, small-cell thresholds, release dates, and accountable teams.
- **Protect intermediate data:** CTEs, temporary tables, caches, and test exports can still hold personal data. Define clear access permissions and cleanup schedules.

### When Sharing and After Use

- **Re-verify release scope:** export strictly approved fields; strip hidden columns, metadata, extra tabs, or embedded source files. Partners do not receive person-level data by default.
- **Restrict reuse:** contracts or internal policies should specify purpose, access rights, combining with external sources, retention, and deletion within applicable scope.
- **Timely retention and deletion:** source data, pseudonym tables, intermediate tables, and reports have distinct retention schedules. Never retain granular data indefinitely just because the final report shows totals.
- **Review data subject rights:** handle requests for access, correction, deletion, or other rights on data that remains identifiable under applicable laws. Fulfilling a request on genuinely anonymized data may differ from raw or pseudonymized data; never use "already hashed" as an excuse to ignore requests.
- **Monitor risk changes:** when external sources are added, sharing scope shifts, or new re-identification methods emerge, re-evaluate and adjust safeguards.

## 7. Choosing an Analytics Approach by Need

| Need | Typically Suitable Approach | Additional Decisions Required |
| --- | --- | --- |
| Monthly KPI dashboard | Low-dimensional aggregated output, small-group and cross-table checks | Release thresholds, per-slice viewing permissions |
| User journey analysis | Pseudonymized data in a secure environment, limited retention | Who accesses persistent codes, when linkage tables are deleted |
| Sharing metrics with partners | Aggregated reports risk-assessed for recipient context; consider DP if many queries | Whether combining with other data or republishing is allowed |
| Opening a research dataset | Dedicated assessment of linkability, sensitivity, rare groups, access model | Fully public vs. access granted via a secure environment |
| Generating test data | Synthetic data checked for leakage, or manually crafted datasets | How closely it must match real data, whether source records are memorized |

If record-level data remains necessary for modeling or research, choose a **controlled-access environment** and let only vetted results exit. The granularity needed for analysis does not have to become the granularity shared externally.

## 8. Common Mistakes

**"Name column was removed so it is anonymous."** Location, timestamp, exact age, or behavioral sequences can suffice for indirect identification. Review attribute combinations and auxiliary data.

**"Replacing user IDs with hashes is enough."** Persistent hashes still allow linking history; predictable inputs can be guessed. This is generally only a step to reduce direct identifier exposure, not proof of anonymity.

**"Only exporting counts has no risk."** Low-count cells, totals, and overlapping slices can still leak information. Inspect the entire reporting system and repeated query capabilities.

**"Having a threshold of 20 makes every report safe."** This threshold helps, yet does not solve attribute inference, differencing, or auxiliary data sources.

**"Synthetic data is always harmless."** Generative models can reproduce training records; memorization, membership inference, and joinability must still be evaluated.

**"Anonymization lets us skip data governance."** Initial collection, intermediate processing, sharing, retention, and data subject rights for data that remains identifiable must still be properly managed.

## 9. Pre-release Report Checklist

Require data owners and analytics leads to answer the following before marking an output as properly assessed:

- [ ] Purpose, recipients, and processing basis are defined; output contains only necessary metrics and dimensions.
- [ ] Direct identifiers and unneeded granular fields are excluded from output; source data remains controlled.
- [ ] Rare attribute combinations, small groups, outliers, and sensitive attributes have been checked.
- [ ] Risks of linkage with external data, inference from totals, and overlapping reports have been examined.
- [ ] If filtering or repeated queries are allowed, appropriate controls and cumulative risk assessments are in place.
- [ ] Error rates, merged/suppressed groups, and their impact on analytical conclusions have been evaluated.
- [ ] Sharing scope, access permissions, retention duration, deletion timing, and approval accountability are documented.
- [ ] Triggers exist to re-assess when data, recipients, or release format change.

**Core message:** to use anonymized data for analytics, design from **the question to answer**, produce **minimal outputs**, combine techniques that reduce identifiability, and **assess risk within the exact sharing context**. These steps unlock statistical value while respecting individual privacy.
