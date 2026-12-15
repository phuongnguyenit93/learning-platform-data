# Reducing Data Granularity

> **Chapter:** Data Minimization  
> **Scope:** Reducing the level of detail of personal data right at collection or when creating copies, transmitting across services, storing, analyzing, and sharing. Integrates Privacy by Design, purpose management, transparency, data subject rights, storage limitation, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **granularity reduction** from dropping fields entirely, pseudonymization, aggregation, and anonymization.
2. Determine the level of detail **truly necessary** by purpose: time, location, age, numeric precision, text content, behavioral events, and identifiers.
3. Choose appropriate techniques—**rounding, bucketing, grouping, resolution limits, truncation, reduced sampling frequency, or replacing with statistics**—aligned with business requirements.
4. Identify risks of **re-identification, overly small groups, differencing across multiple queries, linked data sources, and copies retaining original detail**.
5. Design pipelines, APIs, event schemas, dashboards, and test mechanisms so data of appropriate granularity is protected across its entire lifecycle.
6. Evaluate benefits, limitations, and impacts on accuracy, debuggability, exercising data rights, retention, and sharing.

## 1. What Is Data Granularity?

**Data granularity** describes the level of resolution at which a value or dataset is represented. The same piece of information can be recorded at multiple levels:

- **Time:** exact millisecond timestamp → minute → hour → day → month.
- **Location:** exact GPS coordinates → geographic grid cell → district → province/city → country.
- **Age:** date of birth → age in years → 5-year or 10-year age band → broader group.
- **Measurements:** numbers with many decimal places → rounded values → value ranges → level labels.
- **Behavior:** individual clicks → counts per session → counts per day → weekly trends.
- **Content:** free-text input → topic labels → broad categories → counts by group.
- **Identifiers:** records tied to individual IDs → group results → metrics no longer needing IDs in reports.

For example, a feature counting monthly active learners may need to know **the month of activity**, yet does not need **the exact second the person opened each lesson**. If a dashboard only needs totals, copying millisecond timestamps and learner IDs into every BI layer creates extra detail unneeded by the display purpose.

**Reducing granularity** means proactively lowering resolution to fulfill a purpose with less private information. It is **one way to implement the data minimization principle**: processing only personal data that is adequate, relevant, and necessary for a specified purpose.

However, reducing granularity does **not automatically** equate to anonymization. A login date without the time of day can still be personal data if tied to `learner_id`. A report containing only counts can still reveal one person's behavior if the observed group is too small.

## 2. How Does Granularity Reduction Differ from Neighboring Techniques?

| Technique | Example | Primary Effect | What Remains Unassured |
|---|---|---|---|
| **Non-collection** | Do not ask for GPS if feature only needs language choice | Completely eliminates risk source from unneeded field | Remaining collected fields still require governance. |
| **Granularity reduction** | Store only month instead of full event date and time | Reduces precision and ability to infer individual actions | A record tied to an ID can still identify an individual. |
| **Rounding / quantization** | 23.74 minutes → 20–30 minute bucket | Limits precision of a measurement | Bucket boundaries and repeated measurements can reveal extra info. |
| **Grouping / aggregation** | 1,000 events → monthly active user count | Reduces record counts and detail in output | Small groups, repeated queries, or external linkage remain dangerous. |
| **Pseudonymization** | Replace email with reference code having a separate lookup table | Reduces appearance of direct identifiers | Reference codes can still link back to real people. |
| **Anonymization** | Process so identification is no longer possible by means reasonably likely to be used in context | Can eliminate individual identifiability when practical criteria are met | Requires re-identification assessment; renaming fields or single aggregation is insufficient. |
| **Frequency limiting** | Sample every 30 minutes instead of every second | Reduces volume and history density | Fewer samples can still carry sensitive personal signals. |
| **Storage limitation** | Auto-delete detailed records once purpose ends | Reduces duration data exists | Does not solve over-collection while data is still retained. |

These techniques can be combined. For instance: drop `precise_location`, convert event timestamps to dates, aggregate by course, strip personal IDs from reporting tables, and set retention limits. Each layer addresses a different portion of risk.

Distinguish **rounding a single value** from **limiting what the system retains**: rounding only in the UI while APIs, logs, and warehouses still hold raw values fails to achieve end-to-end data reduction.

## 3. Start from the Business Decision: How Accurate Must It Be?

There is no single "low-detail" level suited for every scenario. Lowering precision too far can break features, distort results, or cause flawed decisions. Determine the **minimum granularity that still satisfies the defined objective**.

### 3.1. Purpose-Based Decision Table

| Need | Information That May Be Needed | Details Often Unneeded for This Same Need |
|---|---|---|
| Display an account's unfinished lesson | Lesson ID and resume position for that account | Coordinates, detailed IP, and logs of every scroll |
| Monthly course completion report | Month, course ID, and completion count | Emails, exact millisecond timestamps of clicking "Complete" |
| Suggest study schedule by time zone | User-selected time zone | Continuous GPS coordinates or home address |
| Broad age distribution statistics | Age bands suited to the purpose | Exact day, month, year of birth if no independent need exists |
| Send personal reminder email | Email address and sufficiently accurate send time | Full browsing history, payments, or device info |
| Detect anomalous logins | Sufficiently detailed timestamps, source addresses, and security signals | Copying raw security logs into ad warehouses or public reports |
| Transaction and receipt reconciliation | Exact monetary amounts and timestamps needed for business/obligations | Rounding amounts in ways that corrupt receipts or dropping required records |

These examples are design suggestions, **not legally pre-established timelines, bases, or granularity levels**. Data may require high precision in an operational layer yet only aggregate values in another report.

### 3.2. Questions Before Choosing a Granularity Level

1. What specific decision is being made from this data?
2. If exact numbers are replaced with buckets or groups, does that decision remain valid?
3. Can the result be computed in the source service and only a less-detailed output transmitted?
4. Are there genuine exceptions needing high precision, and what process handles them?
5. Who can view the results, combine them with other data sources, or repeat queries?
6. How long will data be retained after granularity reduction, and where else are copies created?

For example, an app needing a time zone to suggest study times does not need to request GPS. When routing a delivery, precise location may be needed during the transaction itself, yet need not flow into learning analytics or be stored long-term by default.

## 4. Data Dimensions Commonly Needing Granularity Reduction

### 4.1. Time: From Milliseconds to Suitable Intervals

High-resolution timestamps can reveal sleep schedules, daily routines, work hours, or enable correlating events across systems.

| Level | Example Value | Typical Usage |
|---|---|---|
| Exact timestamp | `2026-11-30T09:08:43.527+07:00` | Bounded error investigation and transactions needing exact ordering |
| Hour | `2026-11-30 09:00–09:59` | Hourly load trend analysis |
| Day | `2026-11-30` | Daily active learners report |
| Week | `2026-W49` | Weekly activity report |
| Month | `2026-11` | Monthly course completion report |

**Implementation:** take time buckets (`date_trunc`), assign week/month labels using a consistent rule, or count events per bucket and omit individual timestamps at reporting targets.

**Technical note:** time zones can shift day/month boundaries. For example, an event late in the day in UTC may belong to the next day in Vietnam. Define which time zone governs "day" before rounding or grouping, especially when metrics support business obligations or SLAs.

Retain exact timestamps in security logs if genuinely needed for investigations, but isolate access permissions, purpose, and retention. Do not copy that precision to dashboards needing only monthly trends.

### 4.2. Location: From Exact Coordinates to Necessary Regions

GPS coordinates or continuous location trails can reveal home, workplace, commutes, and places visited. Lowering location resolution can include:

- Asking only for **country, province/city, or time zone** instead of requesting device location access.
- Converting coordinates into **geographic regions**, appropriately sized grid cells, or administrative units.
- Recording **one location per session** where appropriate instead of continuous trails.
- Computing regional aggregates and dropping individual coordinates from reporting datasets.

For example, to compile learner distribution by province, the registration screen can let learners select a province. No device GPS permission is needed if the purpose does not require it.

**Pitfall:** rounded location can still be highly distinctive in sparsely populated areas; a grid cell containing a single person does not create anonymization. Broader regions, cell-count checks, and viewer restrictions may be needed.

### 4.3. Age and Date of Birth: From Full Date to Age Bands

To display reports like "learner distribution 18–24, 25–34, 35–44...", exact dates of birth need not be distributed to the warehouse. Age bands can be generated at the source and only bands exported.

Illustrative example:

| Raw Data | Granularity Used for Reporting |
|---|---|
| Born 1996-07-11 | 25–34 band, if computed against an appropriate reference date |
| Born 1982-02-09 | 35–44 band, if computed against an appropriate reference date |

**Warning:** age changes over time. Age-banding rules must record the **reference date** or calculation baseline. Computing an age band once and storing it forever can skew future reports. When only needing to know "meets age threshold for a feature," consider storing an appropriate verification status rather than passing date of birth to every service; however, proof requirements and applicable laws must be evaluated.

### 4.4. Metrics: Rounding, Bucketing, and Tail Capping

If a feature only needs to classify study duration, use `0–10 min`, `10–30 min`, `30–60 min`, and `>60 min` instead of exact seconds.

**Rounding:** e.g., 24.7 minutes → 25 minutes.  
**Bucketing:** e.g., 24.7 minutes → `10–30 min` group.  
**Top-coding:** e.g., `>10 hours` instead of very large or rare values.  
**Bottom-coding / dropping small values:** only when aligned with purpose and without making results misleading.

Do not round numbers requiring exactness: transaction amounts, benefit-calculation data, clinically precise health metrics, legal request deadlines, etc., if doing so corrupts the purpose or causes harm. **Granularity reduction is a constrained optimization problem**, not a mandate to round everything.

### 4.5. Usage Behavior: From Clickstream to Minimal Signals

An SDK can emit hundreds of events: mouse moves, scrolls, tab switches, every video pause, cursor coordinates. If the purpose is evaluating **course completion rates**, that detailed stream exceeds the need.

Potentially suitable alternatives:

- Replace per-second events with `lesson_started` and `lesson_completed`.
- Keep only interaction counts per session instead of the exact sequence of every action.
- Sum time into buckets when displaying usage charts.
- Send group totals rather than per-ID records to management dashboards.
- Reduce telemetry frequency when the purpose is solely identifying overall load or performance trends.

However, do not strip signals needed to diagnose critical bugs or protect accounts; flows requiring high detail can be governed **separately** with different permissions, purposes, and retention than product reporting flows.

### 4.6. Free Text: Reducing Unintended Disclosures

Free-text feedback fields can contain names, phone numbers, health info, or personal stories even when the product team only wants to know the **error category**.

Options include fixed cause categories, topic classification at the source, extracting low-detail features, or exporting counts per error type. If verbatim text must be kept to resolve tickets, apply separate access control and retention; do not copy verbatim text to all analytics systems or AI vendors by default.

**Caution:** automated summarization or classification tools also process the original content, so those tools themselves must be evaluated for purpose, recipients, retention, and information leakage risks.

## 5. Choose Granularity by System Layer, Not One Level Everywhere

A software system can reasonably keep raw data where genuinely required while creating reduced-detail copies for other purposes.

~~~mermaid
flowchart LR
    U["Learner<br/>Web / Mobile"] --> A["API and business service"]
    A --> DB[("Data necessary<br/>to operate account")]
    A --> T["Granularity-reduction<br/>transformer"]
    T --> E["Reporting events<br/>fewer fields / lower detail"]
    E --> Q["Analytics Pipeline"]
    Q --> W[("Reporting warehouse<br/>appropriately grouped")]
    W --> D["Dashboard<br/>by month / region"]
    A --> S["Security logs<br/>separate scope"]
    S --> R["Restricted retention<br/>and access control"]
    DB --> RIGHTS["Data subject<br/>rights flow"]
    W --> RIGHTS
    S --> RIGHTS
~~~

The diagram illustrates two distinct decisions:

1. **Where is detailed data kept and why?** For example, exact login timestamps exist only within the security system per evaluated needs.
2. **What granularity do recipients need?** For example, the reporting warehouse holds only monthly active user counts, needing neither emails nor IPs.

Reducing data before crossing a **service boundary** limits both personal data copies and out-of-purpose reuse risks. Still, the pipeline needs access controls and valid usage criteria; "granularity reduced" does not mean "usable for any purpose."

## 6. Practical Example: Reducing Learning Data Granularity

### 6.1. Original Dataset

Suppose the Learning Service emits an event when a learner opens a lesson:

~~~json
{
  "learner_id": "demo-102",
  "lesson_id": "privacy-004",
  "event_type": "lesson_opened",
  "occurred_at": "2026-11-30T09:08:43.527+07:00",
  "duration_seconds": 84.37,
  "ip_address": "192.0.2.15",
  "device_id": "device-demo-52"
}
~~~

This data is **hypothetical**, with an IP address from a documentation-reserved range. The raw record may be useful in certain service and security flows, yet is inappropriate to copy intact to a dashboard wanting only monthly usage trends.

### 6.2. Define the Analytical Question

Operations wants to know: "How many unique learners open each course group each month?"

For this goal, outputs need `month`, `course_group`, and `active_learners`. There is no need to export individual learner IDs, IPs, device IDs, exact timestamps, or individual open durations.

### 6.3. Compute Metrics in a Controlled Zone

PostgreSQL-syntax example over a hypothetical event table containing `course_group` and `timestamptz` column `occurred_at`:

~~~sql
-- Illustrative sample; configure business time zone explicitly.
WITH monthly_activity AS (
    SELECT
        date_trunc('month', occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh') AS activity_month,
        course_group,
        learner_id
    FROM learning_events
    WHERE event_type = 'lesson_opened'
)
SELECT
    activity_month,
    course_group,
    COUNT(DISTINCT learner_id) AS active_learners
FROM monthly_activity
GROUP BY activity_month, course_group
HAVING COUNT(DISTINCT learner_id) >= 20
ORDER BY activity_month, course_group;
~~~

This example **counts unique learners per group** rather than total opens. The threshold of 20 is purely illustrative to avoid publishing overly small groups, **not an anonymization guarantee** or mandatory standard.

Additional limitations to check:

- A group above the threshold can still leak data via **differencing across queries**, subgroup reports, or changes over time.
- Reporting only "sufficiently large" groups can introduce **statistical bias** if small groups are excluded.
- If the warehouse still holds a detailed `monthly_activity` table with `learner_id`, low-detail outputs **do not mean the pipeline eliminated personal copies**.
- The system must restrict allowed queries, filters, and export capabilities per recipient design.

### 6.4. Displayed Output

| Month | Course Group | Active Learners |
|---|---|---:|
| 2026-09 | Security | 186 |
| 2026-09 | Data | 132 |
| 2026-10 | Security | 204 |
| 2026-10 | Data | 149 |

Figures in the table are illustrative only. The dashboard can return reduced-detail results without exposing the list of accounts contributing to each value.

### 6.5. When Finer Detail Is Still Needed

If the task is investigating exactly why a learner lost progress at a specific second, timestamps and identity may be needed in a support flow. Access them via dedicated authentication and authorization, restrict data in responses, record appropriate processing evidence, and do not expand the reporting warehouse's purpose.

**The goal is allocating the right granularity to each activity**, not destroying data needed for product functionality or valid obligations.

## 7. Choosing Intervals and Boundaries Sensibly

"Bucketing" is not automatically safe if intervals are too narrow, boundaries are easy to infer, or data is skewed.

### 7.1. Uniform vs. Contextual Intervals

For study duration, `0–10`, `10–30`, `30–60`, `>60` minutes can be used instead of every 5 minutes. The choice depends on what the product team needs to distinguish.

For location, equal-width grid cells might hold thousands of people in a city and just one person in a rural area. Density-adaptive regions or small-group suppression may be necessary.

### 7.2. Top-Coding and Bottom-Coding

**Top-coding** merges all values above a threshold into one group, e.g., study time above 180 minutes becomes `>180`. This avoids letting rare extreme values act as identifiers.

**Bottom-coding** can merge values below a threshold, e.g., `0–2` study sessions into one group if distinguishing 0, 1, and 2 is non-essential. However, if 0 vs. 1 directly signals completing an obligation or benefit, merging them can distort business outcomes.

### 7.3. Rounding Can Change Meaning at Boundaries

Suppose eligibility for a benefit requires at least 60 minutes of study. Rounding 59.6 to 60 before checking eligibility could evaluate the learner differently from reality.

A sound strategy is **preserving precision needed for valid decisions at the decision-making point**, then using buckets only in general descriptive reports. Never feed quantized data into tasks that inherently demand exact original values.

### 7.4. Tracking Transformation Rules

Every granularity-reduced field should document:

- Transformation rule and version.
- Time baseline / time zone or coordinate reference system.
- Bucket width / resolution.
- Handling of missing values, boundary values, and outliers.
- Purpose, recipients, owner, and retention period.
- Post-transformation output quality and rule-change criteria.

If two dashboards use different time zones or different age-band boundaries without documentation, results may conflict even with zero software bugs.

## 8. Granularity Reduction Alone Does Not Prevent Re-Identification

A system might strip emails, bucket timestamps by day, and round locations, yet still expose individuals when outputs combine with external information.

### 8.1. Group of Exactly One Person

For example, a report showing "number of people completing course X in branch Y in week 48" returns 1. If a viewer knows only one employee from that branch enrolled in the course, they can infer that employee's behavior even though the output is merely a **count**.

### 8.2. Larger Group with a Rare Attribute

A table showing "completion rate of learners aged 55+" can be sensitive if the group is tiny and viewers know members' traits. Age-band width alone does not determine safety.

### 8.3. Differencing Across Queries

Example:

| Permitted Query Result | Value |
|---|---:|
| Count of course A completers across the whole team | 30 |
| Count of course A completers excluding person M | 29 |

If a viewer knows for sure the two queries differ solely by M's contribution, they infer M completed the course. **Each number exceeding a threshold** does not block this inference.

A dashboard may need to restrict filters, complementary groups, query counts, export rights, and risky grouping combinations. Where stronger protection is required, evaluate statistical methods with formal guarantees rather than simply hiding one cell.

### 8.4. Combining Multiple Low-Detail Values

An active day, a geographic region, and an age band may not be unique individually. Combining **day + region + age band + rare course** can suffice to single out an individual in a small organization.

Similarly, two monthly headcount releases can reveal a change in a group when only one member joined/left between periods. Risk depends on practical auxiliary data, not just a single isolated table.

### 8.5. Anonymization Is a Conclusion Requiring Verification

**When can data be considered anonymous?** You must evaluate the likelihood of identifying individuals using means reasonably likely to be used, considering technology, recipients, linkable sources, cost, and context. Never conclude "anonymous" solely from dropping names, coarsening timestamps, or computing averages.

If records remain linkable to an account, continue governing them as personal data under applicable rules.

## 9. Control Layers When Sharing Reduced-Granularity Data

Granularity reduction is one part of a control suite and must be paired with:

| Layer | Control Example | Objective |
|---|---|---|
| Field limits | Do not export email, IP, or date of birth when unneeded | Avoid transferring excess data. |
| Resolution limits | Export only by month, age band, or region | Reduce identifying and inferential detail. |
| Group limits | Suppress overly small cells; consider complementary suppression | Limit individual disclosure via small groups. |
| Query limits | Block filter combinations or differencing that leak info | Mitigate risk from multiple individually valid queries. |
| Viewer limits | Access control on dashboards, datasets, exports, and APIs | Control recipient context. |
| Purpose limits | Bind datasets to approved purposes | Prevent reuse for individual evaluation or out-of-scope marketing. |
| Time limits | TTLs, retention, and copy deletion after basis ends | Avoid extending risk beyond need. |
| Partner checks | Verify recipients, fields, storage locations, and processing terms | Maintain accountability when transferring outside the organization. |

One technique to consider where appropriate is **differential privacy**: designing statistical mechanisms so an individual's participation in a dataset has bounded impact according to a guarantee defined by privacy parameters. This is not simply "adding random noise to a table." It requires proper mechanism design, bounding contributions, managing privacy budgets across multiple queries, utility evaluation, and sound engineering; never claim guarantees merely because noise was added.

Similarly, **k-anonymity** or minimum group-size thresholds can help in certain contexts, yet have limits against attribute homogeneity, auxiliary data, and combined queries. A specific number `k` does not guarantee safety across all sources, purposes, or recipients.

## 10. Privacy by Design in Pipelines and Data Contracts

Good design turns **approved granularity** into a purpose-driven output rule, with an accountable owner and checks on schema changes.

### 10.1. Sample Data Contract

~~~yaml
data_product: learning_activity_monthly
source_owner: learning_product_team
subject_type: learner
purpose: monthly_usage_reporting
recipient: internal_reporting_service

source_inputs:
  - learner_ref
  - course_group
  - event_type
  - occurred_at

output_fields:
  - activity_month
  - course_group
  - unique_active_learners

granularity_policy:
  time_bucket: calendar_month
  timezone: Asia/Ho_Chi_Minh
  individual_identifiers_in_output: false
  precise_location_in_output: false
  suppress_small_groups: true
  release_rule: requires_privacy_review

retention:
  raw_source: approved_operational_policy
  published_statistics: approved_reporting_policy
  intermediate_records: delete_after_authorized_processing

governance:
  data_owner: learning_product_team
  privacy_review: required_for_new_filters_or_recipients
  review_triggers:
    - new_output_dimension
    - new_recipient
    - change_in_time_bucket
    - new_join_or_linkage
    - longer_retention
~~~

These values are **illustrative documentation**, not a ready-to-run policy. Placeholders like `approved_reporting_policy` must be replaced by approved rules and responsibilities. Setting `suppress_small_groups: true` does not fully describe cross-query protections; review against the full set of publishable outputs.

### 10.2. Transformation Flow

~~~mermaid
flowchart TD
    A["Define purpose and<br/>minimum granularity"] --> B["Classify data<br/>and processing sources"]
    B --> C["Choose fields / boundaries<br/>time, location, metrics"]
    C --> D["Transform in a<br/>controlled zone"]
    D --> E["Test utility<br/>and output distortion"]
    E --> F["Test disclosure risks<br/>small groups, cross-queries"]
    F --> G{"Meets both purpose<br/>and protection needs?"}
    G -->|"Not yet"| C
    G -->|"Yes"| H["Export bounded data<br/>to approved recipient"]
    H --> I["Monitor, retain,<br/>delete, and re-evaluate"]
~~~

Integrate this workflow into design reviews and data changes. If a team wants to add `age_band`, `province`, or `day` to a monthly-only report, that can create rare combinations or shrink group sizes. Every **added analytical dimension** must be treated as a change that can raise risk, even when its values are coarsened.

### 10.3. Prevent Raw Data Leaks via Side Channels

Common bugs:

- API returns a reduced-detail table yet logs full request/response bodies.
- Frontend displays month while JSON still carries exact timestamps.
- Dashboard shows only aggregates, yet an **Export raw CSV** button still works.
- Aggregation queries materialize temporary tables containing personal IDs and retain them for years.
- Caches store per-user query results even though the screen needs only metrics.
- Event brokers broadcast raw payloads to all consumers before a downstream service later rounds them.
- Backups or test environments still hold detailed copies lacking retention limits and isolated permissions.

Safe data paths require **data mapping**: knowing what flows through APIs, queues, logs, backups, warehouses, and vendors, rather than inspecting only one transformation function's output.

## 11. Trade-Offs Between Privacy and Data Quality

Reducing granularity can alter data meaning. Measure both **risk reduction** and **decision quality** rather than assuming coarser data is always better in every case.

### 11.1. Common Types of Distortion

| Phenomenon | Example | How to Reduce Distortion |
|---|---|---|
| Loss of peak load info | Keeping only monthly visits hides 9 AM congestion | Keep hourly performance metrics in operational flow if needed. |
| Boundary shift | Events near 00:00 fall on different days by time zone | Standardize one time zone rule and version the calculation. |
| Wrong threshold decisions | Rounding 59.8 minutes to 60 for completion rule | Evaluate rules on raw values in an authorized service; round only for display. |
| Masked distribution | Publishing only averages hides outlier groups | Consider appropriate percentiles or bands; control small groups. |
| Loss of rare-group info | Merging distinct groups hides groups needing support | Evaluate granularity by objective and alternative safeguards. |
| Bias from dropping small groups | Reports omit small branches | Annotate scope, merge regions, or use suitable statistical methods. |
| Unexplainable shifts | Changing bucket definitions without versioning | Document methodology, effective dates, and schema changes. |

### 11.2. Measuring Data Usability

For course completion reports, compare:

- Results computed from raw data in a controlled zone against results from monthly data.
- Errors caused by rounding measurements or grouping.
- Ability to detect necessary operational incidents.
- Proportion of suppressed groups, distribution of remaining groups, representativeness.
- Re-identification risk across published reports and linkable sources.
- Security and privacy gains from reducing records, fields, and collection points.

Set purpose-driven acceptance criteria, e.g., "monthly completion rate report accurate to the level needed for management decisions," rather than declaring any deviation under a fixed percentage acceptable.

## 12. Granularity and Data Subject Rights

Reducing granularity affects the ability to locate, rectify, export, and delete data. Distinguish these tiers:

1. **Raw data still tied to an account:** must be managed under applicable rights; upon a qualifying request, locate in active stores.
2. **Coarsened data still tied to an account:** can still be personal data; include in rights fulfillment flows.
3. **Aggregated data with reverse-linkage potential:** assess context and feasibility of tracing an individual's record/contribution.
4. **Data verified to no longer permit reasonable identification:** requires documented assessment; do not assume merely because `learner_id` is absent from the output table.

Example: a learner submits a valid request to delete activity history. If `Learning DB` deletes it yet `Analytics Warehouse` still holds a daily table tied to learner ID, the process is incomplete in that scope. If a warehouse holds only aggregate counts verified as truly anonymous, handling may differ and must be determined by context rather than guessed upfront.

### When Aggregation Complicates Rectification/Erasure

Once links to individuals are removed, certain statistical figures cannot adjust a single person's contribution. This can be a legitimate property of anonymous statistics, provided the pipeline was designed and assessed **prior to transformation**. If the organization still has rectification/erasure duties under applicable law, choose an architecture capable of meeting them—such as recomputing metrics from controlled sources where appropriate or processing statistics under an evaluated basis.

Rights management must clearly distinguish which data is kept under which purpose, valid exceptions, and outcomes per system. **Do not report "all data deleted"** if copies or outputs linkable to the individual remain.

## 13. Reducing Granularity When Sharing with Partners or Publishing

Internal and public contexts may require different policies. A daily, per-branch table might be usable within a narrowly authorized internal team yet inappropriate for public release.

### 13.1. Three Illustrative Recipient Tiers

| Recipient Tier | Data Considered for Provision | Additional Controls |
|---|---|---|
| Direct business services | Fields and precision needed for the operation | Authentication, resource- and purpose-based authorization, retention limits. |
| Internal analytics teams | Aggregated metrics, weekly/monthly buckets, or necessary groups | Dataset-level access control, query review, inference-query prevention, export management. |
| Partners / broad publication | Aggregated figures at granularity assessed specifically for the recipient | Check linkage with external sources, release thresholds, contractual limits, and usage rights. |

Determine recipient roles, purpose, processing basis, and transparency to individuals. **Coarser data does not automatically legitimize sharing or a new purpose.**

### 13.2. Adding Filters Increases Risk

A dashboard with only `month` and `course_group` may form sufficiently large groups. When a partner requests adding `province`, `age_band`, and `job_title`, each intersection shrinks group size. Hence, **evaluate all permitted dimension combinations together**, not merely whether each individual column was coarsened.

### 13.3. Assessing Recipient Linkage Capabilities

Recipients may possess employee rosters, training schedules, local directory info, or prior releases. Those sources can heighten re-identification likelihood. Release policies must reflect the recipient's context and reasonable capabilities, not solely the export file schema.

## 14. Privacy Impact Assessment When Changing Granularity

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)** helps evaluate impacts before a new feature collects, analyzes, or shares granular data. Whether a DPIA is mandatory and which criteria apply depend on jurisdiction, data types, and processing forms.

Changes warranting close scrutiny include:

- Moving from monthly buckets to daily/hourly or real-time data.
- Moving from province/city location to GPS coordinates, travel histories, or continuous location.
- Moving from aggregated results to individual labeling or predictions.
- Adding multiple filter dimensions that create rare groups or re-identification.
- Enabling record-level export permissions from an aggregate dashboard.
- Sending raw events to vendors "so they can aggregate them," instead of aggregating in the source system.
- Extending raw data retention or creating new warehouses.
- Combining multiple datasets in ways that raise identifiability or sensitive inference.

### Sample Risk Table

| Proposal | Potential Impact | Mitigations |
|---|---|---|
| Record exact timestamps of every study session in warehouse | Reveals daily routines and enables cross-system event linking | Convert to day/month for reports; retain detailed timestamps only at necessary sources. |
| Statistics by very small location cells | Can identify learners in sparsely populated areas | Density-merge regions, suppress small groups, control queries. |
| Add age band + course + branch | Creates rare combinations | Check actual group sizes, complementary suppression, and linkable sources. |
| Increase behavioral precision for models | More detailed personal profiles, harder to explain and govern | Prove need per feature, limit sources, conduct suitable PIA, monitor outputs. |
| Send raw events to partner to "aggregate themselves" | Third party receives more data than output purpose | Aggregate at source, transmit only results, and assess recipient. |

A responsible assessment documents: purpose, categories of individuals and data, flows, lower-granularity alternatives, potential harms, safeguards, residual risks, decision-maker, and re-evaluation triggers.

## 15. End-to-End Scenario: From Learning Logs to Management Reports

**Context:** a learning platform has 100,000 accounts. The training team wants monthly course completion trend reports by operating region. Currently, the system logs every lesson open with millisecond timestamp, IP, and account ID.

### Inadequate Design

1. Copy all raw logs into the analytics warehouse.
2. Use an IP lookup service to infer exact locations per person.
3. Retain millisecond timestamps and `user_id` long-term "to make re-analysis easy."
4. Grant every manager permission to filter by day, lesson, small locality, and age.
5. Allow downloading detailed CSVs and sharing exports with partners.
6. Round data only in displayed charts.

Even with managed access permissions, this design holds finer data than reporting needs, heightening tracking and individual inference capabilities.

### Controlled Design

**Step 1:** clearly specify outputs: learner counts and completion rates by **month** and **sufficiently broad region**. Verify whether geography is needed or course groups suffice; do not add IP by default.

**Step 2:** compute results in a narrowly access-controlled zone, using only fields serving the purpose. Prefer learner-provided region selections for suitable needs rather than inferring detailed location from IP.

**Step 3:** publish grouped metric tables, limit breakdown dimensions, and check re-identification risk. Document region rules, time zones, and reporting thresholds.

**Step 4:** restrict queries and downloads: viewers cannot extract raw events simply because they have access to an aggregate dashboard.

**Step 5:** establish separate policies for security logs, operational data, intermediate sets, and reporting tables; inspect copies in caches, search, warehouses, backups, and vendors.

**Step 6:** determine legal bases, purposes, and related notices; design paths to fulfill data subject rights under applicable conditions.

**Step 7:** when requests arise to display by day, district, or individual, reopen assessment of necessity, impact, and less intrusive options before altering schemas.

### Before and After Comparison

| Aspect | Initial Design | Adjusted Design |
|---|---|---|
| Time | Milliseconds in analytics warehouse and reports | Month in outputs; detailed time only in genuinely needed flows |
| Location | IP inference creating precise locations | Use only needed regions; evaluate small groups |
| Identifiers | `user_id` present in exported CSV reports | Aggregate outputs omit IDs when purpose does not need them |
| Queries | Free filtering down to tiny groups | Restrict dimensions and test inference risks |
| Sharing | Transmit raw data for partner to compute | Prefer source-side computation; transfer only suitable results |
| Retention | No per-copy limits | Assigned owners, timelines/criteria, and deletion workflows |
| Data rights | Hard to locate copies on request | Data map and per-copy-type handling workflows |

**Scenario takeaway:** effective granularity reduction requires changing **data paths and output contracts**, not just altering chart presentation.

## 16. Pre-Deployment Checklist

### Purpose and Granularity Selection

- [ ] Processing purpose is specifically described with an owner and usage context.
- [ ] **Non-collection** of unneeded fields was assessed before considering coarsening.
- [ ] Minimum sufficient level for time, location, age, metrics, and behavior was defined.
- [ ] Boundaries, time zones, intervals, and exception handling are documented.
- [ ] Impact on accuracy, decision quality, and rare groups was measured.

### Architecture and Safeguards

- [ ] Transformation occurs before creating copies or sending to recipients not needing raw data.
- [ ] APIs, events, logs, queues, DLQs, caches, dashboards, and exports obey approved granularity.
- [ ] Detailed data still needed is stored separately with restricted access and retention.
- [ ] Small groups, cross-queries, differencing, and linkage with external sources were tested.
- [ ] Internal/external recipients and suitable sharing conditions were determined.
- [ ] Access control, encryption, monitoring, and protection in transit/at rest are in place.

### Lifecycle and Governance

- [ ] Retention and deletion/anonymization policies exist for raw, intermediate, reporting, and backup data.
- [ ] Subject rights workflows can trace copies still linked to individuals.
- [ ] Transformation logic, rule versions, approvers, and review dates are documented.
- [ ] Resolution changes, added filter dimensions, or new recipients trigger review.
- [ ] PIA/DPIA considered when new activities carry significant risk or require assessment under applicable rules.

## 17. Self-Check Exercise

**Scenario:** Management wants to see "Privacy course completion rates by locality and week." Source data includes date of birth, IP, mobile GPS, account ID, millisecond timestamps, and progress. The reporting team proposes simply replacing date of birth with age, rounding GPS to three decimal places, and truncating timestamps to day—then allowing free filtering by age, locality, week, and course.

**Questions:**

1. What fields and granularity does the reporting purpose genuinely need?
2. Are rounding GPS and replacing date of birth with age enough to reduce risk?
3. Why could filter combinations still identify an individual?
4. Where should raw data be kept and under what controls if another valid need exists?
5. What should be tested before publishing the dashboard and export permissions?
6. If a partner requests detailed CSVs "so they can aggregate them," how should this be evaluated and redesigned?

### Suggested Answers

- **Purpose:** start from course, eligible count, completed count, week, and necessary region; examine whether age or GPS is genuinely needed at all.
- **Data reduction:** prefer dropping GPS if unneeded; user-selected region or suitable aggregated data may be better than rounded coordinates.
- **Risk:** combining week + small locality + age + course can yield single-person groups; multiple queries and complementary groups can reveal values.
- **Raw data:** if a separate suitable purpose exists, store in a zone with separate permissions and retention; do not copy everything into reports.
- **Testing:** check statistical accuracy, small groups, cross-queries, export/reverse-lookup capability, copies, and ability to execute rights.
- **Sharing:** clarify partner role, purpose, basis, and transparency; reduce payload at source; send only appropriate outputs if permitted; evaluate recipient obligations and risks.

## Takeaways

**Reducing data granularity means choosing the level of information just sufficient for a specific purpose**: using month instead of second, region instead of coordinates, bucket instead of exact figure, and statistics instead of individual records. This control lowers the risk surface across the entire data lifecycle, yet **does not automatically create anonymization or replace purpose controls, individual rights, access control, or impact assessments**. Best outcomes come from specifying granularity at design time, transforming before sharing, testing re-identification likelihood, and governing all remaining copies.
