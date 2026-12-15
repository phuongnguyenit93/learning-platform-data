# Aggregated Data and Re-Identification Limits

> **Chapter:** Personal Data  
> **Scope:** Understand how data aggregation helps minimize collection and exposure of personal information; identify re-identification risks when publishing, querying, sharing, and retaining metrics in software systems.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **raw data**, **aggregated data**, **pseudonymized data**, and **anonymized data**, avoiding the false conclusion that “no names” means “no personal data”.
2. Explain why statistical outputs can still expose an individual through **overly small groups**, **rare attributes**, **differencing across multiple queries**, or **linkage with external sources**.
3. Recognize risk-reduction techniques such as coarsening granularity, group thresholds, cell suppression, filter controls, query controls, access permissions, and *differential privacy*, along with each technique's limits.
4. Embed re-identification controls into **Privacy by Design**: product design, analytics pipelines, dashboards, APIs, data sharing, retention, and deletion.
5. Evaluate a real-world scenario, balance **analytical utility** against **privacy protection**, and identify when a privacy impact assessment is needed.

## 1. What Is Aggregated Data and Why Is It Used?

**Aggregated data** is the result of combining multiple records, users, or events into summary figures such as totals, rates, averages, distributions, or trends over time. Instead of supplying each individual's full learning history, a system can return:

- “**1,280 lesson completions** this week”.
- “**76%** of eligible learners completed the course”.
- “**Median study duration of 24 minutes** per session”.
- “Active learners by **month** and **course group**”.

Aggregation is useful because it reduces detail in reports, supports operational analytics, and can curtail individual-level data sharing. It aligns with **data minimization**: a screen needing only high-level KPIs does not need a list of every account.

However, **“aggregated” does not equal “safely anonymized”**. Aggregated data can still reflect a single person's behavior if only one person is in a group, the group is too small, or other figures allow deducing that person's value.

### Same purpose, three data levels

Suppose Product asks: “How many people completed Course A this week?”

| Data Level | Example Response | Initial Assessment |
| --- | --- | --- |
| Individual records | `learner_id, completed_at, course_id` per learner | More granular than counting needs; increases who/which systems can link to individuals. |
| Summary table | `course_id=A, week=47, completed_count=186` | Usually better suited to overview questions; still requires evaluating context and other filters. |
| Public figure | “186 people completed Course A this week” | May suffice for publication, yet safety depends on group size, linkability, and other published queries/tables. |

**Design lesson:** less granular metrics generally reduce risk, yet concluding data is no longer identifiable requires evaluating the **entire context**, not looking at a single output row.

## 2. Distinguishing Four Easily Confused Concepts

| Concept | Action | Does It Automatically Eliminate Identification Risk? |
| --- | --- | --- |
| **Raw personal data** | Stores IDs, emails, progress, scores, behavioral events | No; directly or indirectly tied to individuals. |
| **Pseudonymization** | Replaces IDs with codes; protects mapping table and separate keys | No. If still linkable to a person, it still requires controls as personal data. |
| **Aggregation** | Rolls records into sums, rates, averages, groups | No. Can disclose information about a person or small group via contents, filters, and comparisons. |
| **Anonymization** | Transforms data so individuals are no longer identifiable by means reasonably likely to be used in the evaluation context | Must be assessed and maintained in context; deleting names or averaging alone is insufficient. |

**Aggregated data** describes *how data is transformed*. **Anonymization** is a *conclusion about identifiability* after examining techniques, environment, linked data sources, recipients, and emerging risks over time.

For instance, a report with `department=Executive` and `average_salary`, though showing only an average, equals that person's exact salary if the department has one person. Even with several people, an average can expose a value when the remaining members' values are already known.

**Encrypting** data at rest or in transit does not make data anonymous either: key holders can still decrypt it. **Hashing** identifiers does not guarantee anonymity if inputs can be guessed, matched, or joined across sources.

## 3. How Does “Re-Identification” Actually Happen?

*Re-identification* occurs when seemingly non-identifying information is linked or inferred to recognize an individual, distinguish them from others, or learn additional private attributes about them.

Three risk types must be distinguished:

1. **Singling out:** deducing that a record or group reflects one specific individual, even without knowing their name.
2. **Linkability:** connecting multiple appearances of the same person across tables, reports, or time periods.
3. **Attribute inference:** deducing health status, behavior, grades, or private information from statistics, even when that person's identity is known externally.

In practice, the exploiting party could be a dashboard viewer, a partner receiving reports, an employee authorized to download CSVs, or a third party combining public figures. They do not have to be hackers; access may be technically authorized yet analysis or reuse still creates privacy risks.

### 3.1. Group of one person

A report of “average exam score of learners in Class C at Branch X on Day Y” may return `9.2`. If only one person matches the filter, the report exposes an individual score without any name or learner ID column.

**Renaming columns or hiding IDs does not change the fact that the group has one person.**

### 3.2. Rare attributes within a group

A group of 20 people does not protect every attribute. If a report states “1 person in the group has trait Z” and the viewer has external information identifying that person, the output can disclose Z.

Rare combinations like small region + rare job + age bracket + timestamp can create a “fingerprint” even when no single field is unique.

### 3.3. Subtracting between two reports (*differencing attack*)

For example, a dashboard publishes only lesson completion counts:

| Query | Result |
| --- | ---: |
| Total learners completing Lesson A in the entire group | 48 |
| Total learners completing Lesson A, **excluding learner M** | 47 |

If two queries differ only by the presence or absence of M, the viewer deduces M completed Lesson A, even though both tables show **large aggregate counts**.

Principle:

\[
\text{Contribution of M} = \text{Group total with M} - \text{Group total without M}
\]

Similarly, if last month's count was 103 and this month's is 104, knowing for certain that only one new member joined **and all else remained constant** can expose that member's contribution. However, a difference of 1 **does not automatically** prove a specific individual performed the event; inference depends on context and auxiliary facts.

### 3.4. Repeated queries and intersecting filter attacks

A UI lets users freely filter by `city`, `age_band`, `course`, `job_title`, `time_range`. Each query may return a sufficiently large group, yet a viewer runs combinations:

- Result for group with trait A;
- Result for group with A and B;
- Result for group with A but without B.

Comparing outputs can isolate information on a tiny group. A naive rule like “suppress results under 5 people” **can fail if outputs can be combined by subtraction**.

### 3.5. Linking with public info or other internal sources

Suppose a table strips names yet keeps “course, branch, study week, occupation”. The recipient knows the roster of participating staff and work schedules; they can match them to infer each person's profile.

The protection level of aggregated data always depends on **who receives it, what else they hold, and which additional queries they can ask**. Figures safe for a restricted internal report may be unsafe for open publication.

## 4. End-to-End Example: Learning Progress Dashboard

A platform wants to publish course completion rates by branch, age group, and week to aid training quality management.

Hypothetical source data:

| Learner ID | Branch | Age Group | Course | Completed |
| --- | --- | --- | --- | --- |
| L001 | North | 18–24 | A | Yes |
| L002 | North | 18–24 | A | No |
| L003 | North | 25–34 | A | Yes |
| L004 | South | 18–24 | A | Yes |
| L005 | South | 25–34 | A | No |
| L006 | South | 25–34 | A | Yes |

A system-wide report can return “4/6 learners completed Course A”. Data is granular enough for analysis yet the cohort is tiny, requiring strict viewer and sharing limits.

Filtering by **North branch + age 25–34** leaves **one learner**, turning the 100% completion rate into information about that individual.

Publishing “North: 2/3 completed” alongside “North, 18–24: 1/2 completed” lets a viewer subtract the two groups and deduce that the sole learner in “North, 25–34” completed it.

**What requires control is not just individual cells:** relationships among totals, subgroups, filters, and update timings are also inference channels.

### Better approach for the dashboard

- Display only the aggregation level genuinely serving management goals.
- Merge age brackets or regions when splits become overly granular.
- Suppress cells with few contributors **and** check total or complementary cells that could expose hidden values.
- Restrict arbitrary filter combinations; prefer pre-evaluated analytical dimensions.
- Consider monthly frequency instead of per-minute/daily if sufficient for business needs.
- Authorize viewing, downloading, and API querying; govern impacts of already published reports.
- For public data, consider probabilistic protections and query budget limits where appropriate.

**Note:** there is no universal “at least N people is always safe” rule for all reports. A minimum threshold is a risk-reduction tool that must accompany inference analysis and publication-context checks.

## 5. Risk Assessment Based on Context, Not Labels

Before sharing aggregated figures, answer these questions:

| Factor | Inspection Question | Risk Signal |
| --- | --- | --- |
| **Group size** | How many **distinct people**, not events, contribute to each cell? | Small groups or one person generating many events. |
| **Rare traits** | Are there values, combinations, or outliers belonging to few people? | Rare occupation/location/age groups, extreme values. |
| **Granularity** | How narrow are filters for time, location, role, or course? | Exact date/hour, narrow locale, many split dimensions. |
| **Linkability** | Does the recipient hold rosters, public data, or other reports? | Ability to know group membership or spot recent entrants. |
| **Repeated queries** | Can users call APIs with unrestricted filters or compare consecutive periods? | Subtraction, intersection, and comparison can isolate one person. |
| **Sensitivity** | Do metrics relate to health, finances, grades, discipline, or behavioral profiles? | Severe consequences even from knowing a binary “yes/no” attribute. |
| **Recipient/purpose** | Access-restricted internal dashboard or open data? | Broad release, partner transfers, undefined purposes. |
| **Persistence** | Can months/years of releases be joined or exports saved? | Auxiliary data and analytical reach grow over time. |

Assessment does not only weigh the odds of learning an exact name. Classifying, tracking, or inferring about **a very small group** can also cause real harm.

### Contributors differ from event counts

A report stating “10,000 visits” coming from just **three learners** does not enjoy the same protection as 10,000 distinct users. When setting thresholds, define the **unit of protection** as account, individual, or event; one person can hold multiple accounts or generate countless visits.

Using `COUNT(*)` alone to judge group safety can misestimate group size when many rows belong to the same person.

## 6. Re-Identification Risk-Reduction Techniques

No single measure solves every scenario. Select methods based on purpose, recipient, and sensitivity.

### 6.1. Coarsening granularity (*generalization/coarsening*)

Replace dates with months, exact locations with regions, exact ages with age bands, or specific courses with subject groups.

Examples:

| Before | After Grouping |
| --- | --- |
| 08:35 on Nov 12 | November |
| 23 years old | Age group 18–24 |
| Specific classroom | Campus/branch |
| Lesson with two users | Broader course category |

Grouping reduces the chance of singling out a unique individual, while also lowering analytical precision. Start with the lowest granularity the business needs, then evaluate carefully before adding new dimensions.

### 6.2. Minimum contributor threshold

A system can withhold groups with fewer than `k` distinct contributors. With an illustrative threshold `k = 10`, a cell with 7 people is not released as-is.

**Limits:** `k` is a design parameter grounded in risk assessment, not a universal statutory constant or guarantee of anonymity. If group totals and other groups are published, a small cell's value can be deduced by subtraction.

### 6.3. Complementary/secondary cell suppression

Suppose a report shows:

| Group | People |
| --- | ---: |
| A | 21 |
| B | 14 |
| C | *Suppressed (small group)* |
| **Total** | **38** |

A viewer immediately knows C has `38 - 21 - 14 = 3` people. Suppressing cell C alone is **not enough**. You may need to suppress another cell, hide the total, or merge groups to prevent deducing the hidden value.

Suppression decisions must consider all cells and linkable reports together; masking a cell on one page does not prevent inference from another page.

### 6.4. Rounding, value banding, and outlier capping

Display “about 1,200” instead of “1,203”, use score bands instead of exact scores, or fold tiny groups into “Other”. However:

- Rounding can still expose information in small groups.
- Extreme outliers can let an average reveal one person's data.
- Merging into “Other” is unsafe if the new bucket holds only one individual.
- Multiple rounded figures across filters can still aid inference.

Thus, rounding is a complementary measure, not standalone proof of anonymity.

### 6.5. Limiting queries, filters, and access rights

Constrain filter granularity, query counts, bulk exports, time windows, and generation of near-identical queries. For internal dashboards, authorize by role and business need, log access **proportionately**, and audit for out-of-purpose use.

**Simple rate limiting** only slows queries down; it cannot stop differencing if just a few queries suffice. Examine query structure, relationships across reports, and total data accessibility.

### 6.6. Separating source data and aggregated tables

Serve dashboards from dedicated aggregate tables with restricted permissions. Report viewers do not need access to raw event tables. Govern the aggregation pipeline, staging areas, snapshots, CSV exports, and query logs too.

Even though aggregate tables reduce detail, source and intermediate data remain personal data and must be protected throughout retention.

## 7. K-Anonymity, L-Diversity, T-Closeness: Understanding Scope

Several classic methods apply when releasing de-identified record-level tables.

### 7.1. K-anonymity

A table satisfies **k-anonymity** with respect to a chosen set of *quasi-identifiers* if every combination of those attributes appears at least `k` times. For example, `{region, age_band, occupation}` must have at least 5 records per combination when `k=5`.

Strength: reduces cases where a quasi-identifier combination points to a single record. Limits:

- Depends on the **chosen quasi-identifier set** and external data an analyst may know.
- If all records in an equivalence class share the same sensitive attribute, viewers can still deduce that attribute without distinguishing which record is whose.
- Does not inherently protect dynamic statistical outputs, sequential queries, or new data released over time.

### 7.2. L-diversity

**L-diversity** adds a diversity requirement on sensitive attributes within each equivalence class to reduce the risk of a class holding a single sensitive value. Implementations have multiple variants; having `l` distinct values is insufficient in all situations if distributions are heavily skewed or values carry identical sensitive meaning.

### 7.3. T-closeness

**T-closeness** measures distance between the sensitive-attribute distribution in a group and the overall dataset distribution, limiting how much can be learned from knowing someone belongs to that group.

These are supporting techniques for certain data-release models, **not safety certificates**. They can be hard to satisfy when data is high-dimensional, sparse, or continuously changing. Teams must assess concrete linkability and inference channels rather than merely writing “achieved k-anonymity”.

> **Distinction:** a rule that “every report cell must have at least k people” and the k-anonymity standard for record-level tables share an intuition of minimum group size, yet are not the same technical definition.

## 8. Differential Privacy: Bounding One Individual's Influence on Outputs

**Differential privacy (DP)** is a mathematically defined protection framework: an analytical mechanism's output is designed so it is hard to distinguish whether an individual is present in or absent from the dataset, within specific protection parameters.

Intuition: if adding or removing one person's data noticeably changes published results, an observer can infer about that person. DP aims to **bound how much the output distribution shifts** between two datasets differing by one privacy unit's contribution.

A common formulation of `(\varepsilon,\delta)`-DP is:

\[
\Pr[M(D)\in S] \le e^{\varepsilon}\Pr[M(D')\in S] + \delta
\]

where:

- `M` is a randomized analytical mechanism;
- `D` and `D'` are two “neighboring” datasets under the chosen privacy-contribution definition;
- `S` is an observable set of outcomes;
- `\varepsilon` and `\delta` govern the permitted bound on difference.

Simply put, smaller `\varepsilon` usually corresponds to stronger protection **within the same model**, though typically requiring more noise or trading off accuracy. There is no single “good enough” `\varepsilon` for all cases; one must weigh dataset, query type, threats, repeated releases, neighborhood model, and other parameters.

### 8.1. Noisy count example

Instead of returning an exact “47 learners completed”, the mechanism can return a randomized value near 47. Noise scale must be computed from **query sensitivity**, the definition of “one person's contribution”, and privacy budget.

If one person can generate thousands of events, one cannot assume the sensitivity of `COUNT(*)` is 1 at the **individual** level. Per-person contributions must be bounded or the metric definition changed before calibrating noise.

Conceptual formula example for a count statistic with sensitivity `\Delta f` under pure Laplace DP:

\[
\text{Published result} = f(D) + \operatorname{Laplace}(0,\Delta f/\varepsilon)
\]

This formula illustrates the mechanism; it is **not production implementation code**. Neighboring datasets, contribution bounds, parameters, repeated-query handling, and proper library/mechanism verification must be established before use.

### 8.2. What DP does not automatically solve

- **Input data still needs protection:** DP on outputs does not encrypt or delete raw data.
- **Not absolute protection:** DP delivers quantitative guarantees under a chosen model and budget; it does not guarantee no attribute of an individual can ever be inferred.
- **Repeated queries consume protection:** publishing multiple outputs accumulates privacy loss (*composition*). Just “adding noise” per report without budget management is insufficient.
- **Does not replace purpose/legal basis:** using DP does not waive obligations for notice, purpose limitation, sharing governance, or retention.
- **Does not erase group risks:** aggregate metrics can still yield conclusions about a group even when individual contributions are DP-bounded.

DP suits scenarios requiring publishing/running many statistical analyses with operational maturity to define privacy units, cap contributions, manage budgets, evaluate utility, and monitor.

## 9. Designing Safer Aggregation APIs and Pipelines

### 9.1. Separating data paths

~~~mermaid
flowchart LR
    A["Learning application"] --> B["Essential events<br/>collection-minimized"]
    B --> C[("Raw data store<br/>restricted access")]
    C --> D["Aggregation pipeline<br/>for approved purpose"]
    D --> E["Threshold, filter, and<br/>inference risk checks"]
    E --> F[("Controlled<br/>metrics table")]
    F --> G["Dashboard / API<br/>need-based authorization"]
    G --> H["Internal users<br/>or authorized recipients"]
    C --> I["Source retention / deletion"]
    F --> J["Retention limit and<br/>table/export revocation"]
~~~

In this design, the dashboard does not query the individual event table directly. The pipeline builds only necessary dimensions and metrics, with release rules, identified recipients, retention limits, and handling for updates or withdrawals.

### 9.2. Illustrative SQL pattern: counting distinct people

Suppose table `learning_events` has `learner_id`, `course_id`, `completed_at`. If the goal is counting distinct completers by course and month, start with:

~~~sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS month_bucket,
    COUNT(DISTINCT learner_id) AS distinct_learners
FROM learning_events
WHERE event_type = 'course_completed'
GROUP BY course_id, DATE_TRUNC('month', completed_at);
~~~

`DATE_TRUNC` syntax depends on the DBMS; this SQL merely illustrates the idea and does not self-protect privacy. Remaining issues to resolve:

1. One person may have multiple IDs or accounts; the true contributor unit must be defined.
2. Small-group outputs or rare attributes can leak information.
3. Totals, subgroups, and different periods may permit subtraction.
4. One person completing many courses may make reports linkable across behaviors.
5. Viewing dashboards, exporting CSVs, and running custom queries still need access controls.

### 9.3. Group thresholds are a check, not a conclusion

For instance, add `HAVING COUNT(DISTINCT learner_id) >= 10` to exclude groups below an illustrative threshold:

~~~sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS month_bucket,
    COUNT(DISTINCT learner_id) AS distinct_learners
FROM learning_events
WHERE event_type = 'course_completed'
GROUP BY course_id, DATE_TRUNC('month', completed_at)
HAVING COUNT(DISTINCT learner_id) >= 10;
~~~

**Design warning:** this query **does not guarantee anti-re-identification**. If the application simultaneously shows totals, overlapping subgroups, or multi-filter queries, outputs can expose hidden groups. Use thresholds as **one step** in an evaluation process, alongside complementary suppression checks, dimension limits, access controls, and suitable additional methods.

### 9.4. Which events belong in logs and analytics?

Even a product showing only totals might collect full user info at the telemetry layer and aggregate afterward. That fails collection minimization if raw data is unnecessary.

An event spec should explicitly define: purpose, required fields, data subjects, retention period, destinations, linkage risks, and how data subject requests are handled. Consider **counting at source**, sending batched statistics, or using aggregate data in separate systems when business needs are met and risks governed.

## 10. How Public Datasets Differ from Internal Reports

Outputs may share the exact same table shape yet carry different risk levels:

| Context | Points to Watch |
| --- | --- |
| Internal dashboard for operations | Viewers may possess detailed knowledge of learners; govern permissions and monitor data joining. |
| Partner reports under contract | Partners may hold their own customer data; govern purpose, granularity, contracts, and reuse. |
| Open publication on website | Auxiliary data sources are uncontrollable; outputs can be archived and combined long-term. |
| Flexible query API | Someone can issue many nearly identical queries, including around directly suppressed small groups. |
| Periodic downloads | This month's release can be compared against last month's, exposing one individual's or group's change. |

Before releasing metrics externally, check **who may access outputs in the future**, whether shared copies can be revoked, and what auxiliary datasets may emerge later. An assessment of “unidentifiable today” may not hold as data sources and linking techniques evolve.

## 11. Integrating Data Lifecycle and Privacy by Design

Aggregation is a risk-reduction measure, not a replacement for legal and governance questions across the personal data lifecycle.

### 11.1. Purpose and processing basis

Ask before collecting: what statistics does management need to operate or improve courses? Can totals be used instead of storing individual histories? What valid legal basis supports collection and processing under applicable law?

Do not treat “used only for aggregate stats” as automatic permission to collect arbitrary data. Shifting to a new purpose requires re-assessing necessity, processing basis, and appropriate notice.

### 11.2. User transparency

Notices should explain collected data categories, analytics purposes, sharing, retention, and exercisable rights. Never claim data is “completely anonymous” when in reality only names were removed or substantial re-identification risk persists.

Displaying aggregate figures does not erase responsibility for personal data **in steps preceding aggregation**.

### 11.3. Data subject rights

Raw data and pseudonymous data still linkable to individuals can fall under rights of access, rectification, erasure, restriction/objection, or other rights depending on legal context. Workflows must identify each relevant source and recipient.

For genuinely anonymized statistics, fulfilling a request on the aggregate output may differ from raw data because it no longer links to an individual. Never automatically assume every table labeled “aggregate” sits outside individual rights; evaluate actual identifiability.

### 11.4. Retention limits and deletion

Define separate rules for:

- **Raw data:** personal info, event streams, logs, queue copies, backups.
- **Intermediate data:** temp tables, join outputs, training datasets, snapshots.
- **Aggregated outputs:** dashboards, API caches, periodic reports, internal/partner exports.

Aggregated data may hold a different retention period if properly assessed, yet indefinite retention is not automatically justified. Particularly, small-group tables or re-identifiable aggregates may still require governance as personal data.

When a valid deletion request executes at the source, the workflow must evaluate shared outputs: which copies remain linkable, whether stats must be recomputed or continued use blocked, and which obligations apply to recipients.

### 11.5. Sharing and accountability

Before sharing with partners, determine purpose, granularity, reuse rights, combinability with partner's own data, retention, sub-processors, and incident duties. TLS and API keys protect transit yet **do not prove the recipient cannot re-infer individuals**.

### 11.6. Privacy impact assessment

Consider conducting a Privacy Impact Assessment (PIA) or Data Protection Impact Assessment (DPIA), per applicable statutory criteria and organizational processes, when publishing highly granular data, small groups, sensitive data, large-scale tracking, or multi-dimensional open query APIs.

The assessment should describe data and recipients, potential threat actors, auxiliary info sources, inference capabilities, harm severity, risk mitigations, and residual risk.

## 12. Case Study: Should “Learning Health” Metrics Be Shared with Enterprises?

A platform delivers upskilling courses for employees. An enterprise client wants a dashboard on “non-completion risk” by **unit, branch, role, and week**.

The Data team proposes sending percentages only so “it's already aggregated data”. However, many departments have only 2–3 employees; managers already know participant rosters and leave schedules. Weekly outputs of 0%, 50%, or 100% can expose each person's status.

### Initial assessment

| Question | Identification and Privacy Risk |
| --- | --- |
| Does the recipient know who belongs to each department? | Yes; small groups tie percentages directly to individuals. |
| Can weeks be compared? | Yes; shifting percentages can disclose one person's behavior. |
| Can viewers filter freely by role/branch? | Yes; intersecting conditions create tiny groups. |
| Could the metric cause adverse impact? | Yes; “non-completion risk” can affect HR evaluations. |
| Is individual-level data needed to support learning? | Unproven; program-level or larger-cohort evaluation may suffice. |

### Proposed risk-mitigating design

1. **Revisit purpose:** does the partner need to evaluate program quality or monitor individual employees? Retain only the specifically validated legitimate purpose.
2. **Group appropriately:** provide figures at a sufficiently broad level, reduce combinable dimensions, prefer monthly trends if business needs allow.
3. **Protect small and complementary cells:** check totals, subgroups, and other reports susceptible to addition/subtraction.
4. **Restrict query APIs:** define approved dimension sets; do not permit arbitrary multi-condition filtering down to individuals by default.
5. **Control recipients:** enforce permissions, limit usage, execute processing agreements where appropriate, prohibit out-of-purpose re-sharing.
6. **Evaluate consequences:** avoid using predictive scores for adverse treatment of individuals without assessing accuracy, transparency, rights, and legal conditions.
7. **Document decisions:** record risks, chosen aggregation levels, alternatives, and rationale for accepting residual risk.

**Case conclusion:** percentages do not automatically guarantee privacy. When the recipient knows who belongs to a group, a single “100%” cell can suffice to expose each individual's status.

## 13. Common Mistakes and Fixes

| Mistake | Why Wrong | Appropriate Approach |
| --- | --- | --- |
| “Removed names and emails so it's anonymous.” | Attribute combinations, pseudonymous IDs, or external sources can still identify. | Assess singling out, linkability, and inference in context. |
| “Only showing totals or averages so nobody is exposed.” | One-person groups, small groups, or subtraction can disclose individual values. | Check contributor counts, complementary cells, and all linkable outputs. |
| “Threshold k=5/10/20 guarantees safety.” | Thresholds do not block all inferences, repeated queries, or auxiliary info. | Combine thresholds with other controls and evaluate real risks. |
| “100,000 events means a huge group.” | Could come from just a handful of users. | Count distinct contributing individuals and cap per-person contributions. |
| “Rounding numbers is enough.” | Values can still be deduced across multiple figures or rare groups. | Assess reports collectively; reduce dimensions and add complementary safeguards. |
| “Adding noise is differential privacy.” | Requires defining neighborhood, sensitivity, parameters, and repeated-release budget. | Design verifiable DP mechanisms with budget management. |
| “Only publishing aggregates so raw data doesn't matter.” | Pipelines may still collect, store, and share individual records. | Minimize data at collection and govern the full lifecycle. |
| “No hackers means no risk.” | Inference from authorized queries can still expose data or enable misuse. | Combine security controls with privacy and purpose evaluations. |

## 14. Practice Exercise: Designing an Inference-Resistant Dashboard

An enterprise has 36 learners across three departments. The current dashboard provides:

| Department | Learners | Completions |
| --- | ---: | ---: |
| A | 19 | 13 |
| B | 15 | 10 |
| C | 2 | 1 |
| Total | 36 | 24 |

The manager already knows the two people in Department C. Engineering proposes suppressing only the “Completions” cell for Department C while displaying the remaining numbers.

**Questions**

1. Why does hiding only Department C's cell fail to solve the risk?
2. Can Department C's value be deduced from the current numbers? Show the calculation.
3. If Department C's result is masked, yet the API lets users query “all except Department C”, what risk remains?
4. Name at least three ways to modify the report to evaluate program quality while lowering inference risk.
5. If the organization wants to publish this dashboard on the Internet, what additional factors must be assessed compared to restricted internal sharing?

**Self-check hints**

1. Department C's value can be deduced from the total and the remaining two groups; the recipient also knows the roster of those two people.
2. `24 - 13 - 10 = 1`. Thus masking one cell while leaving totals and other cells unmasked is insufficient.
3. The hidden group's metric can be recovered by subtracting between overlapping queries.
4. Merge Department C into a larger group; suppress additional cells/totals so values cannot be deduced; restrict filters; aggregate over longer periods; use company-wide statistics only if aligned with purpose.
5. Assess linkability with public sources, unrestricted queries/downloads, future reuse risks, and inability to revoke published numbers.

**Evaluation condition:** no single “cell-suppression” technique applies mechanically to every case. Solutions must be tested across **all tables, totals, APIs, time periods, and auxiliary data** a recipient might use.

## 15. Pre-Release Checklist for Publishing or Sharing Aggregated Data

- [ ] Clearly defined **purpose** and why metrics must be generated/shared.
- [ ] Minimized collection and detail at source; unneeded raw data is not stored “just in case”.
- [ ] Defined **contributor unit as individual**, avoiding confusing event counts with headcount.
- [ ] Checked small groups, rare traits, extreme outliers, and whether any cell reflects a single person.
- [ ] Checked linkage across totals, subgroups, release periods, and different filters.
- [ ] Assessed auxiliary data the recipient may hold or reasonably obtain.
- [ ] Selected appropriate controls: grouping, primary and complementary suppression, filter limits, authorization, DP if needed.
- [ ] Evaluated accuracy-utility trade-offs and documented metric limitations.
- [ ] Established access permissions, sharing policies, retention limits, export controls, and data request handling where applicable.
- [ ] Considered PIA/DPIA and obtained residual-risk approval for the sharing context.
- [ ] Established re-assessment triggers when data sources, scale, filters, recipients, or purposes change.

## Key Takeaways

**Data aggregation is a useful way to reduce the amount of personal information processed, yet does not automatically eliminate re-identification capability.** A nameless metric can still disclose information about someone in a small group, distinguished by rare traits, or deduced via differencing and linking multiple results. Protecting privacy requires evaluating **purpose, contributors, granularity, recipients, combinability, and the entire lifecycle**. Privacy by Design embeds these controls right into dashboards, APIs, and analytics pipelines while preserving transparency, data subject rights, sharing governance, retention, and deletion.
