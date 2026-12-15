# Aggregate Instead of Raw Data – Minimizing Processing with Aggregated Data

**Aggregate instead of raw data** is the principle of designing processing flows to **produce, transmit, and store only aggregated results sufficient for the purpose**, instead of copying or supplying full raw records to components that do not need record-level detail. Aggregation can mean counting records, summing revenue, computing ratios, averages, group distributions, or building business metrics at an approved granularity.

For example, the operations team wants to know **how many late-delivery tickets occurred each week by region**. If the goal is tracking trends, this team generally does not need customer emails, phone numbers, full street addresses, chat transcripts, or file attachments. Running an aggregation query **inside a data zone with appropriate access controls**, and returning only week, region, issue type, and count can fulfill the purpose with far less shared data.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this topic belongs to the **Processing Minimization** chapter: connecting data inventory and classification to processing purposes, sharing boundaries, and field-level necessity—to design aggregate-first pipelines, shrink raw read privileges, protect logs and copies, and choose appropriate retention, masking, or deletion.

> **Core principle:** if a task only requires a **statistical result**, do not ship the entire **list of individual objects** to consuming people or systems just for them to compute it themselves. Yet aggregated data **is not automatically anonymous**: granularity, small groups, multiple queries, and linkability with external sources must still be evaluated.

## 1. Why Does Processing Raw Data Expand the Risk Surface?

Raw data consists of record- or event-level details, such as an order row, a support ticket, access history, device logs, or user-submitted files. A single record can hold direct identifiers (email, phone, name), indirect identifiers (order code, timestamp, region), and unexpected free-text content (ticket messages may contain tokens or document photos).

When a team needing only summary metrics is handed raw data:

| Unnecessary expansion | Example | Consequence |
| --- | --- | --- |
| **More people with detail access** | Analysts download the whole ticket table to count statuses | Raw access privileges expand beyond reporting purpose. |
| **More systems holding copies** | CSVs emailed and imported into BI workspaces | Difficult to govern labels, recipients, TTL, and deletion. |
| **More sensitive fields crossing pipelines** | ETL fetches `contactEmail` and `customerMessage` too | Higher risk across logs, errors, exports, debugging, and leaks. |
| **More out-of-purpose reuse** | Analytics datasets reused later for marketing | Can exceed the originally approved scope. |
| **More retention complexity** | Raw extracts kept indefinitely in notebooks/tests | Requires governing permissions, retention, and new copies. |
| **More linkage risk** | Customer IDs paired with locations and precise timestamps | Can identify individuals from data seemingly lacking names. |

A pipeline returning only statistical tables reduces these risks. However, **raw sources continue to exist** when serving valid business operations or obligations. Aggregate-first neither replaces source protection controls nor automatically deletes underlying records.

## 2. Distinguishing Aggregation, Projection, Filtering, and Anonymization

These techniques are commonly combined yet solve different problems.

| Technique | Nature | Example | Limitation |
| --- | --- | --- | --- |
| **Projection** | Selects only needed fields | Keep `issueType`, `resolvedAt`, `regionCode`; drop email and free text | Remains record-level data; identifiable via linkage. |
| **Row filtering** | Selects only records within scope | Only closed tickets in an approved quarter | Result set can still contain raw records. |
| **Aggregation** | Combines multiple records into group metrics | Count tickets by week and region | Small groups or overlapping queries can still disclose data. |
| **Generalization/bucketing** | Reduces attribute precision | Dates to weeks, coordinates to broad regions | Small groups remain inferable, especially across sources. |
| **Masking/redaction** | Obscures or strips content from views/derivatives | Masked email format; omit ticket body | Originals may remain; masking does not guarantee anonymity. |
| **Tokenization/pseudonymization** | Replaces identifiers with linkable codes | Replace `customerId` with a scoped token | A stable token reused across contexts still enables tracking. |
| **Differential privacy** | Randomized mechanism with quantitative guarantees under explicit assumptions | Publish statistics with managed privacy budget | Requires designing privacy unit, sensitivity, epsilon/delta, composition, and utility. |
| **Anonymization** | Processing to reduce identifiability per applicable criteria | Publish results after risk assessment | Cannot be concluded merely from running `GROUP BY`. |

**Aggregation reduces detail and raw access**, yet is not inherently anonymization. A table showing "1 person bought product X in region Y during hour Z" can still reveal facts about that individual if external activity is known.

## 3. Start from the Business Question, Not the Database Table

A common design mistake is granting `SELECT` on an entire table and letting analysts run ad-hoc aggregations. Instead, translate reporting requests into a **minimal output specification**.

### Six Questions to Answer

1. **What decision must be supported?** Staffing allocation, SLA tracking, quality review, or operational optimization?
2. **What is the exact metric?** Ticket `COUNT`, completed orders, error rate, average handling time?
3. **What is the unit of measurement?** Ticket, order, visit, unique customer, or transaction?
4. **Which grouping dimensions are needed?** Week, broad region, issue type; are exact hours, postal codes, or individual staff truly needed?
5. **How frequently must it update?** Monthly, daily, weekly, or near real-time; will periodic summaries suffice?
6. **Who receives and uses the output?** Operations teams, internal dashboards, third parties, or public reports?

### From Broad Request to Minimal Output

| Initial request | Purpose question | Alternative result |
| --- | --- | --- |
| "Give me all closed tickets." | Where do we need to assess error volume? | Ticket counts by week, region, and `issueType`. |
| "Export all transactions to compute revenue." | Do you need total revenue or per-transaction audits? | Revenue by period and product group; separate workflow for detailed reconciliation. |
| "Need full access history to monitor load." | Over what intervals is load needed? | Request counts and latency distributions by time bucket. |
| "Use customer list to check repeat rates." | Need overall rates or individual profiles? | Approved cohort aggregates with linkability review. |
| "Fetch `contactEmail` to count customers." | Need email or unique customer count? | `COUNT(DISTINCT trustedCustomerRef)` inside a trusted zone. |

Not every task can replace raw data with aggregates. Investigating a specific transaction, handling user requests, or justified audits may require record-level data. Apply **scoped detailed access** with clear purpose, scope, and expiration—never use exceptions to open raw data for all reports.

## 4. Designing Granularity – How Detailed Does Data Need to Be?

**Granularity** is the resolution of aggregation: per-minute vs. per-week, street address vs. region, per-customer vs. whole cohort. Choosing overly fine granularity leaves an "aggregate table" functioning almost like a raw table.

| Dimension | High granularity | Lower-granularity option when suitable |
| --- | --- | --- |
| **Time** | Timestamp to the second | Day, week, or month. |
| **Location** | Street address, exact coordinates | District, broad operational zone, or regional group. |
| **Subject** | `CustomerId`, email, `deviceId` | Customer group, approved segment, or drop identifier completely. |
| **Product** | Rare SKU, hyper-specific variant | Product category/group when sufficient for decisions. |
| **Event** | Every detailed action | Event type and count. |
| **Value** | Exact transaction amount | Sum, median, buckets, or appropriate statistics. |
| **Text** | Full complaint/ticket text | Reason code, topic, or evaluated indicator. |

**Fewer dimensions usually enlarge groups**, yet actual distributions still matter. Combining month + region + rare product + error status can yield a single-person group. Removing names is insufficient if remaining dimensions identify the subject.

### Granularity Should Follow the Recipient

The same source data can yield three distinct outputs:

- **Assigned support agent:** views specific authorized tickets to resolve them.
- **Operations lead:** views ticket counts by region and week without identities.
- **External public report:** metrics by wider intervals and regions, with publication risk review.

Never build one shared aggregate table for every recipient and allow arbitrary slicing down to individual records.

## 5. Aggregate-First Model Inside Trust Boundaries

A pipeline should **aggregate near the source** or inside an authorized processing zone, passing only controlled results into broader-access environments.

~~~mermaid
flowchart TD
    A["System of record: tickets / orders / events"] --> B["Trusted processing zone, limited raw access"]
    C["Purpose + schema + label + policy registry"] --> B
    B --> D["Filter records/fields by purpose"]
    D --> E["Aggregate by approved dimensions"]
    E --> F["Check small groups, linkage, and release rights"]
    F --> G{"Eligible to share?"}
    G -->|No| H["Coarsen groups / drop dimensions / suppress / review"]
    H --> F
    G -->|Yes| I["Aggregate dataset + metadata and version"]
    I --> J["Authorized dashboard / API"]
    I --> K["Approved partner with dedicated scope"]
    I --> L["Retention / version / delete propagation"]
    B --> M["Metadata audit without raw payload"]
~~~

**Never move raw data into a less trusted service merely to run `GROUP BY` there.** If the aggregation compute zone requires raw read privileges, it still requires commensurate runtime controls: service identity, authorized sources, row/column scope, temp memory, query history, logs, and operational access.

### Separating Three Data Layers

1. **Raw source:** system of record or detailed store with dedicated obligations.
2. **Restricted processing workspace:** time-bound computation with least privilege; avoid persistent raw extracts.
3. **Aggregate serving layer:** holds only approved metrics and dimensions; enforces filtering, export, retention, and recipient limits.

A materialized view can avoid sending raw data to BI, yet still requires reviewing base-table read rights, refresh permissions, SQL logs, and job temp tables.

## 6. SQL Example: Counting Tickets Instead of Exporting the Table

Suppose PostgreSQL stores tickets with `ticket_id`, `account_ref`, `contact_email`, `customer_message`, `issue_type`, `region_code`, `status`, and `resolved_at`. Operations needs **closed ticket counts by week, region, and issue type**.

### Approach to Avoid

~~~sql
-- Anti-pattern example: returns raw records beyond what is needed
SELECT
    ticket_id,
    account_ref,
    contact_email,
    customer_message,
    issue_type,
    region_code,
    resolved_at
FROM support_ticket
WHERE status = 'CLOSED';
~~~

Even if the dashboard later displays only counts, extracts and upstream pipeline stages already received emails and ticket contents. **Hiding columns in charts does not erase data transferred through those components.**

### Source-Side Aggregation Approach

~~~sql
-- Executed by an approved service role inside a raw-authorized zone
SELECT
    date_trunc('week', resolved_at)::date AS week_start,
    region_code,
    issue_type,
    COUNT(*) AS closed_ticket_count
FROM support_ticket
WHERE status = 'CLOSED'
  AND resolved_at >= :window_start
  AND resolved_at < :window_end
GROUP BY
    date_trunc('week', resolved_at)::date,
    region_code,
    issue_type
ORDER BY week_start, region_code, issue_type;
~~~

The query returns only dimensions and counts; `contact_email`, `customer_message`, and `account_ref` are absent from output. **This is exposure reduction**, not proof of anonymity, because groups may still contain one ticket or dimensions easily linkable to a person.

### Checking the Statistical Unit

`COUNT(*)` counts **ticket records**. If one customer submits multiple tickets, this is not the count of unique customers. If the purpose is "how many customers experienced issues," count by a trusted customer reference **inside the authorized zone**, while assessing whether distinguishing customers is truly needed for the report and anti-inference policies.

## 7. Reducing Small-Group Risks Before Publishing Results

For many reports, tiny group counts can expose individuals. A common control is a **minimum independent-unit threshold**, combined with coarsening or withholding publication.

Illustrative SQL requiring a minimum number of distinct customers per group:

~~~sql
-- Illustrative: :min_distinct_people comes from approved policy.
-- Meeting a threshold does not by itself guarantee non-inference of individuals.
SELECT
    date_trunc('week', resolved_at)::date AS week_start,
    region_code,
    issue_type,
    COUNT(*) AS closed_ticket_count
FROM support_ticket
WHERE status = 'CLOSED'
  AND resolved_at >= :window_start
  AND resolved_at < :window_end
GROUP BY
    date_trunc('week', resolved_at)::date,
    region_code,
    issue_type
HAVING COUNT(DISTINCT account_ref) >= :min_distinct_people;
~~~

**This is only one illustrative protection layer.** Minimum thresholds (sometimes associated with principles like k-anonymity) do not guarantee safety in every situation:

- A large group may still share the **same sensitive attribute**.
- Multiple overlapping queries or reports can use subtraction to infer hidden groups.
- One person holding multiple accounts or records distorts unit assumptions.
- Rare time/region combinations can identify someone even when counts are not small.
- Published totals alongside suppressed groups can expose hidden figures.
- External data like public announcements, social media, or incident notices can aid linkage.

Therefore, inspect the **entire publication surface**, not just a `HAVING` clause in one query. Thresholds must reflect data type, contributor count, recipient, and risk—never an arbitrary constant applied across all systems.

## 8. Suppression, Complementary Suppression, and Grouping

**Suppression** means withholding risky cells or groups. When a table still publishes row/column totals, hiding a single cell may fail.

### Inference by Subtraction Example

Suppose a public report shows:

~~~text
Total tickets in Region A:         42
Category DELIVERY_DELAY:           41
Category SPECIAL_COMPLAINT:      [hidden]
~~~

Readers can compute the hidden group count as **42 − 41 = 1**. Merely marking small cells `HIDDEN` fails to prevent leakage if the other two numbers appear.

**Complementary suppression** selectively hides additional linked cells or totals to prevent solving for suppressed cells via simple equations. **Grouping** can also help, such as publishing sums across multiple `issueType` values or widening time intervals.

### Trade-Offs

| Approach | Advantage | Limitation |
| --- | --- | --- |
| **Suppress small groups** | Easy to apply; cuts direct disclosure | Inferable from totals or other queries. |
| **Complementary suppression** | Reduces subtraction inference from totals | Reduces utility; requires checking linked tables. |
| **Coarsening/grouping** | Raises units per cell; reduces detail | May lack resolution for rare areas. |
| **Restrict dimensions/filters** | Stops recipients from isolating single-person groups | Reduces dashboard flexibility. |
| **Fixed-period updates** | Reduces hyper-granular time queries | Still inferable across consecutive periods. |
| **Formal privacy mechanism** | Quantifies certain risks under explicit models | Needs privacy-budget governance and accuracy trade-offs. |

Internal reports may apply different controls than public reports. Never call a table "anonymized" solely because small-count cells were suppressed.

## 9. Differencing Attacks and Overlapping Query Risks

A **differencing attack** infers information by comparing two or more aggregates with nearly identical scopes.

For example, a recipient views:

~~~text
Query A: product-defect tickets this month = 80
Query B: product-defect tickets this month
         "excluding account X"              = 79

Difference A - B = 1, revealing account X belongs to the group.
~~~

Even when each query returns a large group, **the difference between two queries** can isolate one individual. Similar risks arise when filtering narrow time windows, excluding one store, or comparing two snapshots of the same dashboard.

### Publication-Layer Controls

1. **Prohibit arbitrary filtering on every dimension** if users can craft queries excluding one subject.
2. Serve **approved dashboards and metric groups** instead of unrestricted SQL.
3. Evaluate **combinations of outputs**, including previously published reports.
4. Bound granularity by recipient, group size, and update cadence.
5. Monitor anomalous queries without writing raw payloads or detailed IDs into tracking logs.
6. Where high flexibility meets high risk, evaluate dedicated privacy-preserving techniques with assessed assumptions and accuracy.

**Rate limiting alone does not prevent differencing**: just a few carefully chosen queries can suffice for inference. Never confuse rate limits with privacy guarantees.

## 10. Aggregates Can Still Contain Sensitive Information

Several metrics can leak sensitive information even without direct identifiers:

| Metric/scenario | Risk | Mitigation |
| --- | --- | --- |
| Complaint count at a small branch | Infers specific staff or customer | Merge branches/periods, restrict recipients, review. |
| Total revenue of a single-transaction store | Exposes individual transaction value | Contributor thresholds and publication controls. |
| Average score of a tiny group | Individual scores become inferable | Coarsen groups and check distribution/contributor count. |
| Security incident count for a specific service | Leaks internal operational posture | Classify output by security risk, not PUBLIC by default. |
| Top-1 rare error of an individual | Re-identifies or exposes activity | Omit rare details if out of purpose. |
| Sum dominated by one contributor | One actor determines nearly the whole metric | Bound contributions, check skew, apply statistical controls. |

**Aggregate sensitivity must be evaluated by result, context, and recipient**—neither blindly inheriting full raw classification nor automatically dropping to PUBLIC. An operational metric free of PII can still be sensitive business data.

## 11. Differential Privacy: When Should It Be Considered?

**Differential privacy (DP)** provides a quantitative framework bounding how much an output distribution can shift with or without a defined unit's contribution, under explicit privacy models and parameters. For aggregation, DP helps mitigate multi-query comparison risks, yet **is not a universal "anonymize" switch**.

### Decisions Required Upfront

| Decision | Question to answer |
| --- | --- |
| **Privacy unit** | Is an individual, household, account, or device the unit of protection? |
| **Contribution bounding** | At most how many records/values can one unit contribute? |
| **Neighboring datasets** | How do two adjacent datasets differ? |
| **Mechanism** | Which mechanism fits the metric and sensitivity? |
| **Privacy budget** | How are epsilon/delta and cumulative budget across releases governed? |
| **Utility validation** | How does noise affect business decisions, especially small groups? |
| **Release governance** | Who approves query sets, recipients, cadence, and publication timing? |

Adding arbitrary random noise to counts **does not qualify as DP**. Repeatedly publishing the same metric with unmanaged independent noise lets recipients average out the noise. Furthermore, noisy results may be unsuitable where exactness is required, such as financial reconciliation or emergency response.

DP requires specialized expertise and testing; many internal dashboards instead combine **authorization, periodic snapshots, coarsened grouping, controlled suppression, and query restrictions** before considering DP.

## 12. Architecture and Access Contracts for Aggregates

Restricting raw access works best when **service contracts request only aggregated data**.

### APIs Should Not Supply Raw Data for Client Calculation

~~~json
{
  "endpoint": "/reports/support-volume",
  "purposeRef": "SUPPORT_OPERATIONAL_REPORTING",
  "interval": "WEEK",
  "groupBy": ["regionGroup", "issueType"],
  "periodRef": "2026-W46"
}
~~~

Illustrative parameters are limited to approved dimensions, never arbitrary SQL.

### Responses Carry Only Results and Needed Metadata

~~~json
{
  "reportId": "support-volume-weekly",
  "periodRef": "2026-W46",
  "grouping": ["regionGroup", "issueType"],
  "policyRef": "AGGREGATE_DISCLOSURE@2.1",
  "sourcePolicyRef": "SUPPORT_DATA_ACCESS",
  "classification": "INTERNAL",
  "reviewStatus": "APPROVED",
  "rows": [
    {
      "regionGroup": "REGION_NORTH",
      "issueType": "DELIVERY_DELAY",
      "closedTicketCount": 248
    },
    {
      "regionGroup": "REGION_SOUTH",
      "issueType": "DELIVERY_DELAY",
      "closedTicketCount": 302
    }
  ]
}
~~~

Numbers are synthetic examples. In real systems, **`reviewStatus=APPROVED` must never be client-supplied**, and `classification=INTERNAL` must derive from an approved assessment. If a report is cleared for external release, re-verify publication level and inference risk for that exact recipient.

### What the API Must Validate

- Allowed lists of dimensions, metrics, and periods; forbid grouping by unapproved IDs.
- Actor, organization/tenant, purpose, metric read permission, and export permission.
- Time boundaries, minimum granularity, request volume, and filters creating small groups.
- Output release policy (small groups, suppression, differencing, linkability).
- Report/version state, data latency, and file-download conditions.
- Prevent joining raw data from other endpoints to bypass minimization.

**Never trust client-asserted `purposeRef`** as authorization. The backend must verify authorized purposes in the actor and report context.

## 13. Access Control: Who May View Raw vs. Aggregate Data?

| Role/component | Typical need | Recommended access |
| --- | --- | --- |
| **Transactional system (SoR)** | Handle individual tickets/orders | Raw access scoped to transaction, authorized. |
| **Aggregation job** | Read data needed to compute metrics | Service identity restricted by field/row, time scope, and purpose. |
| **Operations dashboard** | Display approved metrics | Read aggregates only and filter by permission. |
| **Finance/reconciliation team** | May need raw for specific tasks | Scoped by role/case, never inferred from dashboard rights. |
| **Data scientist** | Research for approved purposes | Prefer aggregate/synthetic; raw only with separate review. |
| **External partner** | Receive contractual/purpose metrics | Recipient-scoped summaries; controlled sharing and retention. |
| **Public audience** | View official published indicators | Must pass separate publication risk assessment. |

Never give one BI/service account raw read access to every table "just to run aggregates." Separate **`READ_AGGREGATE`**, **`RUN_APPROVED_AGGREGATION`**, **`READ_RAW_SCOPED`**, **`EXPORT_AGGREGATE`**, **`EXPORT_RAW_SCOPED`**, and **`MANAGE_POLICY`**. Bind each permission to resource, action, purpose, and sometimes recipient.

**Metadata also requires authorization:** group names, business figures, periods, and KPIs can be commercially sensitive even without PII.

## 14. Pseudocode for a Safe Aggregate Endpoint

Pseudocode illustrating relationships between **query specification**, **policy**, **authorized sources**, and **release mechanisms**. Not a complete production implementation.

~~~text
function getApprovedAggregate(actor, request):
    assertAuthenticated(actor)

    spec = trustedReportRegistry.resolve(request.reportId)
    if spec is null or spec.status != "APPROVED":
        deny("UNKNOWN_REPORT_SPEC")

    if not spec.allowedDimensions.containsAll(request.groupBy):
        deny("DISALLOWED_DIMENSION")
    if not spec.allowedPeriods.contains(request.periodRef):
        deny("DISALLOWED_PERIOD")
    if not spec.allowedMetrics.containsAll(request.metrics):
        deny("DISALLOWED_METRIC")

    context = resolveAuthorizedContext(
        actor = actor,
        tenantRef = actor.trustedTenant,
        reportSpec = spec,
        requestedRecipient = request.recipientRef
    )
    if not trustedPolicy.canReadAggregate(context):
        deny("NOT_AUTHORIZED")

    aggregate = trustedAggregationService.computeWithinProtectedZone(
        sourceScopeRef = spec.sourceScopeRef,
        rowPolicyRef = spec.rowPolicyRef,
        fieldAllowlist = spec.sourceFieldAllowlist,
        groupBy = request.groupBy,
        metrics = request.metrics,
        period = request.periodRef
    )

    releaseDecision = trustedDisclosurePolicy.review(
        aggregate = aggregate,
        reportSpec = spec,
        recipient = context.recipient,
        previousReleasesRef = spec.releaseHistoryRef
    )

    if not releaseDecision.approved:
        return approvedFallbackOrDeny(releaseDecision)

    output = applyApprovedGroupingAndSuppression(
        aggregate, releaseDecision
    )
    safeAudit(
        actorRef = actor.reference,
        reportRef = spec.reference,
        policyRef = releaseDecision.policyRef,
        outcome = "AGGREGATE_DELIVERED",
        resultShape = output.metadataOnly
    )
    return output
~~~

**Key point:** `computeWithinProtectedZone` must not return raw records to the API before release policy runs. Scope predicates and metrics must be **bound and validated**, never concatenated from user strings. `releaseHistory` can support checking multiple overlapping publications; exact controls must match the threat model.

For continuously updating systems, aggregates can be maintained incrementally while still accounting for late events, record updates/deletions, and inference caused by changing numbers.

## 15. Data Minimization Across Distributed Pipelines

Aggregation does not mean every batch job must read raw data and write temp CSVs. Architectures must clarify where detail reads are authorized and where only aggregates should travel.

| Stage | Data-reduction choice | Risk if done wrong |
| --- | --- | --- |
| **Source extraction** | Use purpose-scoped projections/row filters | Extracting entire PII tables into staging. |
| **Transport** | Transmit aggregate results or metric-only events | Queues/events carry excess IDs and payloads. |
| **Compute** | Aggregate inside trusted zone; TTL-bound workspaces | Notebooks, worker temps hold long-lived raw copies. |
| **Materialization** | Persist only approved dimensions/metrics | Aggregate table still holds `customerId` or free text. |
| **Serving** | API/filters governed per recipient | Letting users filter rare attributes to reconstruct individuals. |
| **Export** | Export only scoped aggregates with expiry | Unlabeled CSV reports shared externally. |
| **Observability** | Log row totals, job status, `policyRef` | Logging SQL parameters or sample rows with sensitive data. |
| **Testing** | Synthetic data or reduced samples | Using full production dumps just to test a `COUNT`. |

### Protecting Serving Tables via Schema Design

~~~sql
-- Example reporting-layer structure excluding contact info or free text.
CREATE TABLE weekly_support_metrics (
    week_start          date NOT NULL,
    region_group        text NOT NULL,
    issue_type          text NOT NULL,
    closed_ticket_count bigint NOT NULL,
    report_version      integer NOT NULL,
    PRIMARY KEY (week_start, region_group, issue_type, report_version)
);
~~~

Serving tables need no `contact_email`, `customer_message`, or attachment columns. Yet **schema design alone does not prove safety**: compute privileges, query history, intermediate tables, exports, filter rights, and older versions must still be verified.

## 16. Changing Source Data: Late Events, Corrections, and Deletions

A weekly aggregate can change due to late tickets, edited records, canceled orders, or valid data-handling requests. Lifecycle design must stop report updates from becoming leakage channels.

### Practical Decisions

1. **Counting unit:** one ticket or one customer? Deduplicate against retries/duplicates.
2. **Event time vs. processing time:** which business timestamp governs the report?
3. **Late-arrival window:** may aggregates for already-published periods be revised?
4. **Correction policy:** overwrite figures silently or issue versioned revisions with reasons?
5. **Deletion propagation:** when raw data is validly deleted/edited, must aggregates recompute or restrict access?
6. **Release history:** can published versions be diffed against new versions to infer one contribution?
7. **Hold/obligation:** is data retained under obligation even if no longer serving reporting?
8. **Audit:** log revision, policy, and processed totals without logging raw fields.

### Update-Based Attack Example

Last month's report showed 10 transactions in a small group; after one person cancels, today's shows 9. If that cancellation is known, the new release reveals their contribution. Thus **updates over time are a disclosure dimension**, not merely a data-quality concern.

Never assume every aggregate must be deleted whenever one raw record is deleted: handling depends on purpose, computation scope, actual anonymity status, obligations, and specific decisions. Equally, never claim all aggregates sit completely outside data requests simply because `GROUP BY` ran.

## 17. Policy Metadata for Aggregate Reports

An aggregate report can be governed as its own data product with version, purpose, source, and release rules. The YAML example is an **illustrative design structure**, not a standard engine config.

~~~yaml
aggregateReport:
  reportId: SUPPORT_WEEKLY_VOLUME
  version: "2.1"
  ownerRole: support_operations
  technicalOwner: data_platform
  purposeRef: SUPPORT_OPERATIONAL_REPORTING
  reviewStatus: APPROVED

  source:
    assetRef: support-tickets
    sourceOfRecordRef: support-service
    sourcePolicyRef: SUPPORT_SCOPED_READ
    fieldAllowlist:
      - ticketRef
      - accountRef
      - issueType
      - regionCode
      - status
      - resolvedAt
    excludedFields:
      - contactEmail
      - customerMessage
      - phone
      - attachments

  aggregation:
    unit: CLOSED_TICKET
    timeBucket: WEEK
    dimensions: [regionGroup, issueType]
    metrics: [closedTicketCount]
    approvedFilterRefs: [CLOSED_TICKETS_IN_PERIOD]
    noArbitrarySql: true

  disclosure:
    policyRef: AGGREGATE_DISCLOSURE@2.1
    allowedRecipients: [operations_dashboard]
    groupRiskReviewRequired: true
    smallGroupPolicyRef: APPROVED_SMALL_GROUP_CONTROL
    crossReportInferenceReviewRef: AGGREGATE_RELEASE_HISTORY
    unknownPolicyAction: DENY_AND_REVIEW

  classification:
    sensitivity: INTERNAL
    vocabularyRef: DATA_LABELS@2.0
    assignmentDecisionRef: AGG_CLASSIFICATION_014

  lifecycle:
    aggregateRetentionPolicyRef: SUPPORT_METRICS_RETENTION
    rawWorkspacePolicyRef: AGGREGATION_TEMP_WORKSPACE
    materializationVersioning: true
    sourceCorrectionPolicyRef: METRICS_CORRECTION_RULES
    copyLineageRef: SUPPORT_METRIC_COPIES

  operationalControls:
    runAsScopedServiceIdentity: true
    prohibitRawPayloadLogging: true
    reviewOnNewDimension: true
    reviewOnNewRecipient: true
    auditMetadataOnly: true
~~~

**Decisions must be verified at runtime.** Values like `reviewStatus=APPROVED`, `sensitivity=INTERNAL`, and `policyRef` in this example do not grant permissions themselves. A new consumer or dimension alters risk and requires review, even if the source table and `COUNT` stay unchanged.

## 18. Retention of Raw Sources, Workspaces, and Aggregates

Aggregation typically spans at least three asset groups with distinct lifecycles:

| Asset | Purpose | Retention considerations |
| --- | --- | --- |
| **Raw source/SoR** | Transaction operations, handling requests, or separate obligations | Per record class, purpose, and authoritative retention trigger. |
| **Processing workspace** | Temporary storage while computing aggregates | Minimal retention; TTL/cleanup on success, failure, or retry. |
| **Aggregate materialization** | Serve periodic dashboards/reports | Per reporting need, recipients, and identifiability state. |
| **Report cache/CDN/export** | Fast distribution or file downloads | Expiry, ACLs, and copy controls matching disclosure level. |
| **Logs/job audits** | Pipeline monitoring and error investigation | Store minimal metadata; never log raw rows. |
| **Backups/snapshots** | Recover the assets above | Per backup policy, with restore reconciliation and deletion/edit handling. |
| **Test/training samples** | Quality testing or model development | Prefer synthetic; real samples require separate scope, permissions, and expiry. |

**Sensitivity labels do not dictate retention periods.** An `INTERNAL` aggregate may require deletion once the reporting purpose ends, while a `CONFIDENTIAL` source record must be kept under verified obligations. Conversely, an obligation to keep the source does not authorize keeping raw extracts outside the warehouse.

### Preventing Raw Data Persistence in Unexpected Copies

- Avoid writing `SELECT *` results to local disk or object staging.
- Clean up temp tables, temp files, checkpoints, and retries/DLQs holding raw data.
- Never put raw samples into logs, traces, notebook outputs, screenshots, or CI failure reports.
- When processing OCR documents, check extracted text, thumbnails, indexes, and cached previews.
- For backups, track which snapshots hold raw data and restore capabilities; never claim deletion everywhere without verification.
- For partners, distinguish deleting your own export file from the partner handling their received copy.

## 19. Do Not Share Aggregates Beyond Their Original Purpose

An aggregate table built for operational monitoring is not automatically permitted for:

- Broad publication outside the company.
- Transfer to AI tools or new analytics vendors.
- Combining with customer data to profile individuals.
- Scoring employees or making individual-impacting decisions under unreviewed purposes.
- Letting partners slice down to tiny groups.
- Retaining metrics indefinitely after the analytics program ends.

**Purpose limitation still applies to some aggregates**, especially when linkable or able to disclose information. Reusing them requires evaluating the new purpose, applicable basis/conditions, recipients, granularity, linkable auxiliary data, retention, and access policies. Never claim data is "anonymized" merely because `customerId` was removed.

An aggregate **evaluated as genuinely non-identifying** may fall under different processing scope depending on regulatory frameworks and context, yet that conclusion requires verification, not default assumption.

## 20. Testing Aggregate-First Controls and Quality

| Test case | Expected result |
| --- | --- |
| **Dashboard needs ticket count only** | Dashboard has no read access to `contactEmail`/`customerMessage`. |
| **API called with `groupBy=customerId`** | Denied because dimension is absent from approved allowlist. |
| **Single-person group** | Withheld from direct publication per policy; coarsened, hidden, or reviewed. |
| **Small cell hidden while totals/siblings stay** | Check differencing and complementary suppression. |
| **Two queries differing by one individual** | Block inference beyond approved scope. |
| **Ticket count vs. customer count** | Verify metric uses proper unit; avoid duplicate skew. |
| **Late-arriving or retried events** | Aggregate avoids double-counting and creates appropriate revisions. |
| **Raw record validly edited/deleted** | Evaluate impact on materializations and publication history. |
| **Source adds new PII column** | Aggregate job reads only allowlist; schema change triggers review. |
| **Service receives unsupported policy version** | Does not widen access or treat report as PUBLIC. |
| **User exports full results** | Honors permissions, recipient, and retention; emits no extra raw columns. |
| **BI gets direct connection** | Cannot bypass API to read raw records out of purpose. |
| **Pipeline fails mid-run** | Leaves no ownerless or TTL-less raw staging. |
| **Job logs in debug mode** | Writes no raw SQL values, PII, or sample rows. |
| **Dashboard backup/restore** | Does not restore mis-scoped versions or validly deleted data. |
| **Dataset copied for tests** | Prefer synthetic; never auto-downgrade raw data labels. |
| **Report shared with third party** | Includes recipient review, query restrictions, and combination checks. |

### Tracking Metrics

- **Raw-reader count:** users/services with raw read access before and after changes.
- **Raw field exposure:** sensitive fields accessed/passed into pipelines unnecessarily.
- **Raw extract inventory:** CSVs, staging tables, notebooks, or jobs still holding raw copies.
- **Approved aggregate adoption:** share of reports using aggregate endpoints/materializations instead of raw exports.
- **Small-group exposure:** reports containing rare groups or blocked for inference risk.
- **Disallowed queries:** filter/dimension requests outside contracts.
- **Aggregate correctness:** figures matching counting units and business periods after corrections/retries.
- **Report lineage coverage:** share of aggregates with owner, purpose, source, `policyRef`, and recipient.
- **Temporary cleanup status:** staging lifespan and expired artifact count.
- **Retention outcome:** aggregates, logs, exports, and backups expired or unreconciled.

Never measure "success" merely by counting aggregate tables. **Metrics must reflect actual reductions in raw readers, sensitive copies, and re-identifiability**, while still fulfilling business needs.

## 21. Practical Scenario: Delivery Quality Report

An organization operates the following setup:

~~~text
order-service:
  orderRef, customerRef, contactEmail, receiverPhone,
  deliveryAddress, regionCode, createdAt, deliveredAt, status

support-service:
  ticketRef, customerRef, orderRef, issueType,
  customerMessage, resolvedAt, resolutionCode

analytics-workspace:
  nightly raw CSV exports from both services
  allowing dashboard team to run arbitrary SQL and download files

dashboard-goal:
  1) successful deliveries by week and region
  2) weekly late-delivery ticket rate
  3) average ticket resolution time

extra-risk:
  some regions have very few orders
  dashboard filters down to individual day and rare product groups
  BI logs record query parameters and sample records
  CSV exports kept in a shared bucket with no expiration
~~~

Analytics proposes keeping raw exports because "all columns are encrypted at rest," then hiding email/phone in charts. Security wants **aggregate-first** without crippling operational decision-making.

### Tasks

1. Identify which raw data **need not move** to the workspace for the three metrics.
2. Select appropriate **units, dimensions, granularity, and metrics**; avoid confusing ticket counts with customer counts.
3. Design source-zone aggregation queries, minimal APIs, and serving tables.
4. Identify risks when the dashboard allows filtering by day, region, and rare products, even with small cells suppressed.
5. Design disclosure checks for small groups and multiple releases.
6. Define data maps, owners, purposes, classifications, retention, and cleanup plans for legacy raw exports.
7. Propose tests proving raw access dropped while statistical utility remained adequate.

### Reference Guidance

**Q1 – Drop raw fields.** For weekly order and ticket counts, `contactEmail`, `receiverPhone`, detailed `deliveryAddress`, and `customerMessage` do not belong in analytics. Encryption at rest neither reduces authorized services nor reduces file proliferation. Read only computation columns inside the trusted zone.

**Q2 – Metric definitions.** Count successful deliveries by unique `orderRef`; late-delivery ticket rate requires a sound **denominator** (e.g., total orders in the period or total tickets per reporting purpose) without silently shifting meaning. Resolution time must define start/end milestones, units, and reopened tickets. Choose weekly intervals and broad regions when driving resource allocation.

**Q3 – Architecture.** Aggregation jobs run in an authorized zone, filter fields and records by policy, and write aggregate tables holding only period, region group, issue type, and metrics. Dashboards read via an API enforcing `groupBy`/filter allowlists with no arbitrary raw connections.

**Q4 – Rare groups.** Filtering by exact day and rare product can isolate a single order even when querying `COUNT`. Comparing weekly totals against subsets or updated dashboard snapshots can likewise leak individual contributions.

**Q5 – Disclosure.** Enforce small-group checks per appropriate contributor unit, coarsen regions/periods, or suppress; inspect totals and linked tables to prevent subtraction, and cap dimensions/filters. For high-risk or flexible releases, assess formal privacy-preserving options.

**Q6 – Copies and lifecycle.** Inventory legacy CSVs, notebooks, indexes, caches, logs, dashboard exports, and backups. Assign owner, recipient, purpose, sensitivity, and `retentionPolicyRef`. Handle expired files and copies under approved decisions rather than merely renaming buckets.

**Q7 – Testing.** Verify BI can no longer read raw tables, serving schemas exclude contact fields, temp jobs save no raw CSVs, metrics stay accurate across retries/late events, small-group filters are restricted, logs emit no sample rows, and retention/deletion reconcile cleanly.

## 22. Common Mistakes

| Mistake | Why insufficient or risky | Remediation |
| --- | --- | --- |
| "`GROUP BY` equals anonymous" | Small groups, subtraction, and source linkage still identify | Assess disclosure by context/recipient. |
| "Just hide email column on dashboard" | Raw extracts still traverse ETL, BI, and logs | Aggregate at source; output only needed metrics. |
| "Raw data is encrypted, so grant broad access" | Decryption-authorized users still read raw data | Least privilege, purpose, and aggregate-first. |
| Share one report internally and publicly | Exposure levels and risks differ | Review separately per recipient and purpose. |
| Count rows and call it customer count | One person generates multiple rows | Define exact units and metrics. |
| Suppress small cells while publishing totals | Hidden cells remain solvable | Complementary suppression and multi-table checks. |
| Apply minimum threshold alone | Fails against differencing or external sources | Check query composition, linkability, update history. |
| Treat rate limits as privacy guarantees | Few queries still suffice for inference | Restrict filters; enforce release governance. |
| Add arbitrary noise and call it DP | Lacks unit/budget/composition definitions | Use evaluated DP designs or make no DP claim. |
| Ignore late-arriving events | Skewed dashboards; untraceable report versions | Correction/recompute and republication controls. |
| Keep raw CSVs "for later" | Multiplies copies and out-of-purpose reuse | Define purpose, retention, and cleanup. |
| Put stable customer IDs/tokens in aggregates | Enables cross-source linking | Drop IDs when unneeded; scope explicitly if needed. |
| Leave aggregates unclassified | Operational metrics can be commercially sensitive | Assess sensitivity of results. |
| Delete raw in one place and stop | Raw staging, exports, backups, logs persist | Lineage, propagation, and reconciliation. |
| Grant BI raw table access for convenience | Analysts can pull out-of-purpose details | Use scoped aggregation services and metric APIs. |

## 23. Self-Assessment Checklist

- Have I distinguished **raw records, projection, filtering, aggregation, masking, tokenization, and anonymization**?
- For each metric, are **purpose, unit of measure, grouping dimensions, granularity, period, and recipients** defined?
- Can aggregates be computed **inside the trusted zone** without exporting raw tables elsewhere?
- Do source queries restrict **columns and rows**, avoiding `SELECT *` followed by dashboard filtering?
- Do I understand **`COUNT(ticket)` vs. `COUNT(DISTINCT customer)`** and how to avoid double-counting?
- Have reports evaluated **small groups, rare dimension combinations, and external source linkability**?
- Have **suppression and other totals** been checked so hidden cells cannot be deduced?
- Are controls in place against **differencing across filters, versions, and repeated releases**?
- Do I understand why minimum group thresholds **do not automatically guarantee anonymization**?
- If using differential privacy, have **privacy unit, contribution bounds, mechanism, and budget** been evaluated?
- Do APIs enforce **metric/dimension/period allowlists**, checking actor, purpose, tenant, and recipient?
- Can dashboards and partners read **only approved aggregates**, with no raw bypass?
- Do aggregate materializations have their own **owner, policy/version, classification, and retention**?
- On corrections, late events, or valid deletions, is the **impact on metrics and prior releases** assessed?
- Are **temp workspaces, logs, caches, indexes, exports, backups, and test data** governed per the data map?
- Can we prove **plaintext/raw readers and sensitive copies genuinely decreased**?
- Are there tests for **rare groups, overlapping queries, export permissions, retries, restores, and expirations**?
- When detail is genuinely required, is it separated into a **purpose-, permission-, and time-bound raw access exception**?

**Expected learning outcome:** learners can transform raw data processing requests into minimal purpose-bound aggregated products, choose appropriate granularity and metrics, design aggregation pipelines inside trust boundaries, control small-group and overlapping-query disclosure, build aggregate APIs/policies, and protect raw sources, copies, logs, test environments, and retention/deletion lifecycles per classification and minimization principles.
