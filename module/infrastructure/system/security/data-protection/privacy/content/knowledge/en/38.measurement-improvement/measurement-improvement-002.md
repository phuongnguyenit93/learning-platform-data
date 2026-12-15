# On-Time Request Fulfillment Rate

## 1. Why Measure Timeliness in Privacy Rights Execution?

One person requests a copy of the personal data an enterprise holds about them. Another wants to correct inaccurate details, withdraw consent for consent-based processing, or request deletion within the applicable scope. The responsible team may receive hundreds of requests across apps, email, forms, and customer support. Without measurement, an organization cannot tell whether users receive timely responses or whether some requests slip through the cracks.

**On-time request fulfillment rate** is an operational metric measuring the ability to complete tracked requests **on or before their applicable deadline**. It is often called *on-time request fulfillment rate* or *on-time completion rate*. In this lesson, the primary focus is **Data Subject Rights Requests (DSR/DSAR)** and related privacy requests.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, the **Measurement and Improvement** chapter uses this metric to verify data protection commitments across the lifecycle: transparent notice, receiving and executing user rights, data minimization, sharing governance, retention/deletion, Privacy by Design, and tracking actions from DPIA/PIA.

A high rate is a positive signal, but **it does not prove requests were handled substantively or lawfully**. A deletion request marked "Done" in two days might still leave data sitting in caches, vendors, or backups. Timeliness metrics must therefore be paired with completion evidence, handling quality, and impact management for individuals.

### Learning Objectives

After this lesson, learners can:

- Build a KPI definition with a clear numerator, denominator, scope, and measurement cutoff time.
- Distinguish metrics based on **requests due in period** from **requests closed in period**, and spot reporting that hides overdue requests.
- Establish receipt timestamps, deadlines, and extensions or clock pauses **only when permitted**, backed by decision evidence.
- Design request statuses, event schemas, reports, and safe SQL query examples for privacy request data.
- Analyze backlog, latency, quality rates, and metric-gaming risks.
- Propose improvement actions with clear owners and verify post-deployment effectiveness.

## 2. Which "Requests" Are Actually Being Measured?

Before computing a rate, an organization must build an **in-scope request catalog**. Common categories include:

| Request Category | Example | Timing Measurement Characteristics |
| --- | --- | --- |
| Data access | User wants to know or receive data about themselves | Requires appropriate identity verification; output must cover valid scope |
| Data rectification | User reports inaccurate contact or profile data | Must address source data and copies requiring synchronization |
| Data erasure | User requests deletion within the scope of the right | Must check retention grounds and reconcile relevant stores |
| Consent withdrawal | User stops a consent-based processing purpose | May require stopping ongoing processing promptly under applicable duties; distinct from ticket closure date |
| Restriction or objection | User requests limiting an activity | Must determine grounds and apply controls across relevant services |
| Other requests by jurisdiction | Data portability, automated-decision review, notice inquiries | Scope rules, deadlines, and response methods may differ |

For each category, document **applicable rules, grounds, responsible team, policy deadline, start trigger, and completion criteria**. Do not use a single imaginary deadline for all users or all countries.

One submission may contain multiple rights, such as "provide my data and delete my account." Choose a consistent model—either **one case with multiple tasks** or **two independent requests**—to avoid double counting or omissions. Maintain a case link ID and the list of corresponding rights.

### Do Not Measure Requests from Only One Channel

If a KPI pulls only from a web form while ignoring email, call centers, physical mail, partner-forwarded tickets, or branch submissions, reports can look great even when many real requests go unhandled. The intake process must consolidate all **valid channels** into a unified management system or perform verified reconciliation and deduplication.

## 3. Basic KPI Definition and Formula

Given a predefined **set of eligible requests** and a **reporting period**, the formula is:

\[
\text{On-Time Rate (\%)} =
\frac{\text{Eligible requests validly completed on or before deadline}}
{\text{Total eligible requests in the measurement cohort}} \times 100
\]

The most important part is not the division sign, but the **cohort definition**. For operational reporting that reflects open backlog, this lesson prioritizes the **due-date cohort** approach:

- **Denominator:** all in-scope KPI requests whose *effective due date* falls within the reporting period, including still-open and overdue requests.
- **Numerator:** requests in the denominator with valid completion evidence **on or before the effective due date**.
- **Reporting period:** e.g., from 00:00 on the first day of the month to before 00:00 on the first day of the next month, per defined timezone and transition rules.
- **Observation cutoff (as-of):** point at which data is sufficiently complete to evaluate the period—typically no earlier than period end, noting any late-arriving data.
- **Effective due date:** deadline calculated from policy, applicable grounds, valid start date, and **permitted, evidenced** extensions or pauses.

### Hypothetical Monthly Calculation Example

Suppose a month has **12 eligible requests with deadlines falling in the period**:

| Status at Period Cutoff | Count | Counted as On Time? |
| --- | ---: | --- |
| Validly completed on or before deadline | 9 | Yes |
| Completed after deadline | 1 | No |
| Incomplete and past deadline | 2 | No |
| **Total** | **12** | |

Then the on-time rate is **9 / 12 × 100 = 75%**.

Critical rule: the two open requests **stay in the denominator**. Dividing only by the ten closed requests yields 9/10 = 90%, masking unhandled requests. Both rates can be reported for different purposes, but they must carry distinct names—never call them the same KPI.

## 4. Three Cohort Selections and Their Differences

| Cohort Approach | Denominator | Pros | Limitations |
| --- | --- | --- | --- |
| **Due-date cohort (recommended for timeliness)** | Eligible requests due in period | Includes open and overdue requests; reflects due commitments | Requires effective deadlines and reliable historical snapshots |
| **Completion cohort** | Requests completed in period | Useful for analyzing handling quality of finished work | Ignores open backlog; easily produces artificially high rates |
| **Received cohort** | Requests received in period | Useful for tracking lifecycle of incoming batches | Cannot fully evaluate while many requests are not yet due; must wait for cohort maturity |

Never mix a "received in month" denominator with a "completed in month" numerator unless you ensure they belong to the same cohort. A request received late in the month and fulfilled early the next month may be completely on time yet look like a failure under a mismatched formula.

A useful complementary analysis is a **weekly/monthly received cohort tracked until every request in the batch reaches its deadline**. This auxiliary metric helps locate intake bottlenecks without replacing the due-date cohort timeliness KPI in standard operational reporting.

## 5. Rules for Starting the Clock and Calculating Deadlines

A trustworthy KPI requires **versioned deadline calculation rules**, not a free-text `dueDate` field typed manually by staff.

### 5.1. Timestamps to Distinguish

- **receivedAt:** when the organization receives the request via a valid channel per applicable definition.
- **registeredAt:** when the request is logged into the case management system.
- **identityVerificationRequestedAt / identityVerifiedAt:** when appropriate identity verification is requested/completed, where needed.
- **validityAssessedAt:** when request scope and processing grounds are determined.
- **baseDueAt:** initial deadline under approved policy.
- **effectiveDueAt:** active deadline after applying valid extensions or adjustments.
- **completedAt:** when the in-scope obligation is fulfilled per approved definition, backed by evidence.
- **closedAt:** when the administrative ticket is closed, which may differ from `completedAt`.

**Never assume by default** that the legal clock starts after "system registration" or after identity verification. Clock start, stop, extension, and response duration rules depend on law and request type; they must be defined by policy/legal teams and encoded into consistent rules.

### 5.2. Extensions and Clock Pauses

Certain regulations or request types may allow deadline extensions or specific handling when supplemental verification is required. That **does not mean** organizations can "pause SLA" arbitrarily or extend due to staffing shortages.

Every deadline adjustment must record:

1. **Specific basis:** which rule/policy permits it, for which request type and jurisdiction.
2. **Trigger event:** why the extension or adjustment was needed.
3. **Before and after timestamps:** `baseDueAt`, `effectiveDueAt`, adjustment date.
4. **Approval or check:** authorized person/role, policy version.
5. **Notification:** if required by rules, when and how the user was informed.
6. **Immutable history:** no silent overwrites erasing overdue signs.

Never allow the system to automatically reset deadlines on assignee transfer, ticket reopen, sending an information request email, or workflow changes unless policy permits it.

### 5.3. Timezones, Business Days, and Edge Cases

Define whether calculations use calendar days, business days, or intervals per applicable rules; define timezone, weekends, holidays, and daylight saving transitions. When storing technical timestamps, store **UTC with timezone awareness**, alongside the legal rule or timezone used to compute the due date.

For instance, a request received at 23:50 local time and one at 00:10 the next day may fall on different legal dates. Converting everything to UTC for storage does not by itself determine legal due dates. Test boundary cases explicitly.

## 6. "Completed" Must Have Business Criteria

A request must not count as on time merely because staff clicked **Close** before the deadline.

| Request Type | Illustrative Completion Criteria | Insufficient Criteria |
| --- | --- | --- |
| Access | Appropriately verified, scope determined, and response/data delivered per duties over a secure channel | Merely exporting a file internally without sending to the requester |
| Rectification | Scope verified, source data corrected, and necessary copies updated per policy | UI looks updated while downstream systems still use wrong data |
| Erasure | Deletion/restriction/exception steps completed per obligations with necessary reconciliation | Account merely hidden; caches or vendors still hold uncontrolled copies |
| Consent withdrawal | Related activities stopped within obligation scope; preference propagated across event paths | Merely swapping an icon or hiding a banner |
| Restriction/objection | Grounded decision made; relevant services receive and enforce the change | Ticket closed while a microservice still ignores the flag |
| Grounded refusal response | Assessment completed with a valid response meeting applicable requirements | Marking rejected without rationale or response workflow |

Not every "cannot fulfill in full" case is a failure: a **valid, procedurally sound, timely notified refusal** can fulfill the obligation for that specific case. Assign a distinct outcome code rather than lumping it with "unhandled" or "out of scope."

If a request was closed in error or actual deletion is found incomplete, provide a mechanism to **revise `completedAt` / completion status with an audit trail**, recalculate affected period KPIs, and label report versions—never delete history to preserve a high score.

## 7. Building a Request State Model

A privacy management system should separate operational workflow states from KPI measurement states.

~~~mermaid
flowchart TD
    A[Received via valid channel] --> B[Register and classify]
    B --> C{Verification / clarification needed?}
    C -->|Yes| D[Request appropriate verification]
    D --> E[Assess and execute rights]
    C -->|No| E
    E --> F{Cross-system execution needed?}
    F -->|Yes| G[DB / cache / vendor / services]
    G --> H[Reconcile outcomes]
    F -->|No| H
    H --> I{Completion criteria met?}
    I -->|No| E
    I -->|Yes| J[Send appropriate response and set completedAt]
    J --> K[Close administrative ticket]
    B -.-> L[Track deadline and alerts]
    E -.-> L
    L -.-> M[Near-due / overdue alerts]
~~~

This diagram illustrates **operational flow**, not legal clock start or stop points. Even while awaiting supplemental information from a requester, the system must manage deadlines per policy and escalate approaching due dates.

### Recommended Statuses

| Status | Meaning | Measurement Rule |
| --- | --- | --- |
| `RECEIVED` | Received, awaiting triage | Must not be hidden from dashboard due to unassigned state |
| `VERIFICATION_PENDING` | Supplemental verification deemed necessary | Keep tracking deadline; adjust only with valid basis |
| `IN_PROGRESS` | Gathering, updating, deleting, or responding | Assigned owner and deadline reminders |
| `WAITING_DEPENDENCY` | Waiting on internal team or processor | Do not pause clock by default |
| `COMPLETED` | Evidenced completion criteria satisfied | Use valid `completedAt` to compute timeliness |
| `REOPENED` | Prior outcome needs review, e.g., incomplete deletion | Re-evaluate completion criteria and restate metrics |
| `WITHDRAWN` | Requester validly withdraws request | Handle denominator per clear policy; do not erase trace by default |
| `NOT_IN_SCOPE` | Grounded assessment shows outside measurement set | Record reason and approver; never use to hide overdue items |

Never automatically exclude difficult or overdue requests by flipping them to `NOT_IN_SCOPE`. Any reclassification after due date must be auditable and evaluated for impact on published reports.

## 8. Example Measurement Data Schema

A minimal KPI dataset might contain:

~~~json
{
  "requestRef": "dsr-2026-042",
  "rightType": "erasure",
  "intakeChannel": "web_form",
  "policyVersion": "dsr-policy-v4",
  "jurisdictionCode": "policy-region-A",
  "receivedAt": "2026-11-01T09:00:00Z",
  "baseDueAt": "2026-11-20T17:00:00Z",
  "effectiveDueAt": "2026-11-24T17:00:00Z",
  "deadlineAdjustmentRef": "extension-017",
  "metricEligible": true,
  "completedAt": "2026-11-24T13:00:00Z",
  "completionOutcome": "fulfilled",
  "evidenceRef": "restricted-evidence-42",
  "ownerTeam": "privacy-operations",
  "metricAsOf": "2026-12-01T00:00:00Z"
}
~~~

All values and dates in this JSON are **illustrative**. Any shift from `baseDueAt` to `effectiveDueAt` must be explained by valid grounds and decisions; never infer from the example that any request automatically qualifies for an extension.

### Which Fields Are Truly Needed for the KPI?

| Field | Purpose | Privacy Note |
| --- | --- | --- |
| `requestRef` | Outcome reconciliation and case tracing | Linkable to an individual; do not expose unnecessarily |
| `rightType` / `policyVersion` | Grouping and explaining deadline rules | Use allowlisted values; avoid free-text descriptions |
| `receivedAt` / `effectiveDueAt` / `completedAt` | Compute SLA/KPI and investigate delays | Timestamps can reveal behavior; restrict access |
| `metricEligible` / `exclusionReasonCode` | Control denominator and prevent arbitrary exclusions | Maintain approval and review history |
| `completionOutcome` / `evidenceRef` | Verify valid completion | Do not copy actual request payloads into reports |
| `ownerTeam` / `dependencyCode` | Analyze process and escalations | Report only by sufficiently large teams; avoid out-of-context individual rankings |
| `requesterIdentity` / `requestBody` | Needed for execution workflow | **Does not belong in KPI summary tables**; separate from metric store |

Separate the **DSAR processing store** containing protected personal data from the **measurement store** holding minimal fields. Do not copy emails, dossiers, identity documents, request bodies, or user datasets into dashboards just to compute rates.

## 9. SQL: Computing On-Time Rate by Due-Date Cohort

Assume normalized data resides in PostgreSQL table `privacy_requests`:

- `request_id`: record key;
- `effective_due_at`: `timestamptz`, computed per approved policy;
- `completed_at`: valid business completion timestamp, or `NULL` if unfinished;
- `metric_eligible`: audited eligibility classification.

Illustrative query:

~~~sql
-- :period_start, :period_end, :as_of are passed as prepared parameters.
-- Half-open interval [period_start, period_end) prevents boundary double counting.
-- Precondition for period-close reporting: :as_of >= :period_end.
WITH due_cohort AS (
    SELECT
        request_id,
        effective_due_at,
        completed_at,
        CASE
            WHEN completed_at IS NOT NULL
             AND completed_at <= effective_due_at
             AND completed_at <= :as_of
            THEN 1 ELSE 0
        END AS on_time
    FROM privacy_requests
    WHERE metric_eligible = TRUE
      AND effective_due_at >= :period_start
      AND effective_due_at < :period_end
)
SELECT
    COUNT(*) AS eligible_due,
    COALESCE(SUM(on_time), 0) AS completed_on_time,
    COUNT(*) - COALESCE(SUM(on_time), 0) AS not_completed_on_time,
    ROUND(
        100.0 * COALESCE(SUM(on_time), 0)
        / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_rate_pct
FROM due_cohort;
~~~

**Technical interpretation:**

1. The query evaluates against **effective due date**, not ticket closure date.
2. Incomplete requests have `completed_at IS NULL`, remaining in the denominator and excluded from the numerator.
3. Requests completed after deadline remain in the denominator and count as **late**.
4. `NULLIF(COUNT(*), 0)` prevents division by zero; when a period has zero eligible requests, display **N/A** rather than defaulting to 100%.
5. Record `:as_of` and reporting period so results are reproducible.

**Key limitation:** this query reads current state and does not reconstruct history if records or deadlines are edited after cutoff. For accurate point-in-time reporting, use **versioned snapshots or historical event tables**, ensuring updates to `completedAt`, eligibility, and extensions are audited. The query also assumes `completed_at` is set only after true completion criteria are met; it does not itself prove third-party deletion.

### Periods with Zero Eligible Requests

When the denominator is 0, do not report "100% on time," because the system processed zero requests in that cohort. Display **N/A (0 due requests)** alongside received count and backlog so readers understand volume.

## 10. Essential Complementary Metrics

**A high on-time KPI alongside rising backlog or falling response quality** does not reflect healthy privacy operations. The metric suite should include:

| Metric | Short Definition | When to Alert |
| --- | --- | --- |
| Requests received | Valid requests across all channels in period | Sudden spike exceeding capacity |
| Requests due | Denominator of the due-date cohort | Sharp increase or shift by right/region |
| **On-time rate** | Validly completed on time / total due requests | Drop or wide gap across teams |
| **Open backlog** | Incomplete requests at observation time | Continuous growth across periods |
| **Overdue backlog** | Open requests past their deadline | Even if closed rate looks good, many cases are neglected |
| Max days overdue | Age past due of the oldest open case | Prolonged impact on an individual |
| P50/P90 resolution time | Median and high percentile of processing duration | Heavy tail; a subgroup of requests is stalled |
| Reopen rate | Completed requests reopened due to error or omission | Risk of premature closure to hit KPI |
| Deadline adjustment rate | Requests with valid extensions/adjustments | Unusual rise may mask understaffing |
| Exclusion rate | Requests classified out of scope | Spike near deadlines may signal denominator gaming |
| Evidenced completion rate | Completed requests meeting audit evidence checks | Timely closure that cannot be verified |
| Recipient completion rate | Requests needing third parties with confirmed in-scope completion | Vendor dependencies frequently delay rights fulfillment |

**P50/P90** describe latency distribution, not on-time percentage. P90 is the duration at or below which roughly 90% of observations fall (per the specific quantile method). For very small cohorts, display counts and avoid over-interpreting percentiles.

### Controlled Grouping

To locate root causes, break down by `rightType`, intake channel, handling team, policy region, and vendor dependency. However, **never expose detailed dashboards covering health data, minor status, request contents, or individual requesters**. Small groups can allow inference of identity or private circumstances; aggregate or restrict access.

## 11. KPI Gaming Behaviors to Prevent

| Problematic Behavior | Why It Distorts | Control |
| --- | --- | --- |
| Counting only closed requests | Omits overdue backlog | Use due-date cohort for primary KPI |
| Setting `receivedAt` to ticket entry date | Artificially shortens handling time | Capture original channel timestamp and reconcile |
| Changing deadlines due to staffing gaps | Reduces "late" counts on paper | Adjust only with grounded basis, approval, and audit |
| Closing ticket upon sending acknowledgment email | Marks "done" before fulfilling the right | Enforce per-right completion criteria |
| Moving hard requests to "invalid" | Removes from denominator without basis | Independent review, reason codes, and exclusion metric |
| Arbitrarily splitting or merging cases | Alters denominator to raise percentage | Versioned dedup/split rules and audit |
| Deleting/overwriting overdue records | Erases unfulfilled obligations | Append-only status events, restrict edit permissions |
| Reporting before cases reach due date | Immature denominator | Cut off after eligible period; state as-of clearly |
| Checking only primary database | Leaves data in caches, backups, vendors | End-to-end evidence and per-right closure criteria |
| Reporting only company-wide average | Hides severely delayed subgroups | Appropriate breakdown and long-overdue tracking |

Good measurement **incentivizes fast, accurate fulfillment of individual rights**, not status manipulation or skipping verification to boost percentages.

## 12. Source Data Reliability

No KPI is trustworthy when request intake and status data lack consistency.

### Data Quality Checks

1. **Intake completeness:** are email, forms, call center, and partner channels reconciled?
2. **Unique ID:** is a channel-transferred request counted twice, or are two distinct rights wrongly merged?
3. **Timestamps:** do timestamps carry timezones, trustworthy sources, and valid business ordering?
4. **Policy:** are `policyVersion` and applicable region recorded, or are deadlines typed manually?
5. **Extensions:** are grounds, authority, and before/after records present?
6. **CompletedAt:** is there response and execution evidence, or is it merely ticket closure time?
7. **Reopen handling:** does reopening update prior completion conclusions and historical reports?
8. **Sharing paths:** do downstream services and vendors emit accurate completion signals?
9. **Missing/late data:** how are late events, retries, or uneven syncs handled?
10. **Edit permissions on measurement fields:** who may edit deadlines and statuses, and is it audited?

### Invariant Check Rules

Examples of data invariants that should raise alerts when violated:

~~~text
requestRef != null
receivedAt != null
effectiveDueAt != null for metric-eligible requests
completedAt == null OR completedAt >= receivedAt (barring verified exceptions)
effectiveDueAt change -> MUST have approved adjustment event
metricEligible change -> MUST have reason + actor + timestamp
COMPLETED -> MUST have completion evidence and outcome
REOPENED -> MUST trigger completeness review / KPI correction assessment
~~~

These invariants form a technical check framework. Receipt timestamps and deadline calculations must follow lawful policy; never alter real data just to force invariants to pass when rules do not yet reflect valid scenarios.

## 13. Privacy-Preserving Measurement Architecture

Do not copy entire request bodies and personal data into a BI warehouse just to build an on-time chart.

~~~mermaid
flowchart LR
    A[Web/email/support intake] --> B[DSAR Case Management]
    B --> C[Policy Engine: versioned deadlines]
    B --> D[Rights execution systems]
    D --> E[DB/cache/vendor and data stores]
    E --> F[Evidence reconciliation]
    F --> B
    B --> G[Minimal metric event/outbox]
    C --> G
    G --> H[Field-restricted KPI store]
    H --> I[Role-scoped aggregate dashboard]
    H --> J[Near-due / overdue alerts]
~~~

### Separation of Responsibilities

- **DSAR Case Management:** protects request details and user identity; records operational state.
- **Policy Engine:** calculates and versions deadlines by right/region/regulation.
- **Rights execution systems:** execute access, rectification, deletion, restriction, or collection halt across relevant systems.
- **Evidence reconciliation:** confirms completion criteria via store and recipient states.
- **KPI store:** contains only reference IDs, right types, deadlines, outcomes, statuses, and owning teams; minimizes sensitive data.
- **Dashboard:** provides role-appropriate statistics; guards against small-group exposure and individual lookup.

When investigating an overdue request, authorized staff access the **source dossier** through controlled procedures rather than exposing bulk request bodies on an organization-wide dashboard.

## 14. Java: Classifying Timeliness Based on Approved Policy

The following Java example **does not compute legal deadlines**; it only classifies timeliness given a validly computed `effectiveDueAt` and confirmed `completedAt`. This keeps deadline interpretation in the dedicated policy layer.

~~~java
import java.time.Instant;
import java.util.Objects;

public record RequestMetric(
    String requestRef,
    Instant effectiveDueAt,
    Instant completedAt,
    boolean eligible
) {}

public final class OnTimeClassifier {
    private OnTimeClassifier() {}

    public static boolean isOnTime(RequestMetric metric, Instant asOf) {
        Objects.requireNonNull(metric, "metric");
        Objects.requireNonNull(asOf, "asOf");
        if (!metric.eligible()) {
            return false; // Excluded from numerator/denominator at aggregation layer.
        }
        Instant due = Objects.requireNonNull(
            metric.effectiveDueAt(), "effectiveDueAt");
        Instant completed = metric.completedAt();
        return completed != null
            && !completed.isAfter(due)
            && !completed.isAfter(asOf);
    }
}
~~~

### Java Boundary Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;

class OnTimeClassifierTest {
    private static final Instant DUE =
        Instant.parse("2026-11-30T00:00:00Z");
    private static final Instant AS_OF =
        Instant.parse("2026-12-01T00:00:00Z");

    @Test
    void completedExactlyAtDeadlineIsOnTime() {
        RequestMetric req = new RequestMetric(
            "test-001", DUE, DUE, true);
        assertTrue(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void completedOneSecondAfterDeadlineIsLate() {
        RequestMetric req = new RequestMetric(
            "test-002", DUE, DUE.plusSeconds(1), true);
        assertFalse(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void unresolvedRequestIsNotOnTime() {
        RequestMetric req = new RequestMetric(
            "test-003", DUE, null, true);
        assertFalse(OnTimeClassifier.isOnTime(req, AS_OF));
    }

    @Test
    void notYetObservedCompletionDoesNotCount() {
        RequestMetric req = new RequestMetric(
            "test-004", DUE, DUE.minusSeconds(1), true);
        assertFalse(OnTimeClassifier.isOnTime(req, DUE.minusSeconds(2)));
    }
}
~~~

**Limitations:** these snippets only illustrate classification; they do not verify extension grounds, completion criteria, historical snapshots, request withdrawals, or legal obligations. The aggregation layer must filter `eligible`, define the cohort, and handle zero denominators. Passing unit tests must not be interpreted as certification of legal compliance.

## 15. Designing Actionable Dashboards and Alerts

A useful dashboard shows more than a large percentage. For each period, present:

| Component | Recommended Display |
| --- | --- |
| On-time rate | % + numerator/denominator + due-cohort period + cutoff date |
| Volume | Due, received, completed, and still-open counts |
| Overdue | Currently overdue count, max days overdue, owning team |
| Distribution | P50/P90 processing duration and gap across right categories |
| Quality | Reopened count, completions lacking evidence, appeal/complaint feedback |
| Process | Rate needing supplemental verification, waiting on vendors, grounded extensions |
| Trend | Consecutive periods, definition changes, and policy versions |
| Reliability | Cases with incomplete data, sync status, and exceptions |

**Early-warning guidance:** for each open request, calculate remaining time until `effectiveDueAt` and emit alerts by priority tier or remaining-time ratio. Choose specific alert thresholds based on operational capacity and each group's deadlines; do not use a single "3 days before due" rule for all rights if some require faster action.

Alert channels must not post request contents, emails, health info, or names into broad team chat. Alerts only need **`caseRef`, appropriate right category, deadline, owner, and a link to an access-controlled screen**.

### Overdue Alerts Must Have an Action Path

A useful alert attaches to:

1. Direct owning person or team.
2. Internal resolution deadline and escalation tier.
3. Support resources when blocked by cross-team or vendor dependencies.
4. Mechanism to assess harm to the user and supplemental notice duties where needed.
5. Outcome logging after resolution to analyze delay root causes and improve.

## 16. Why Can On-Time Rates Be Low? Root Cause Analysis

Never assume the cause is "staff working slowly." Causes are usually systemic:

| Root Cause Group | Scenario | Improvement Action |
| --- | --- | --- |
| Fragmented intake | Emails are not converted to cases automatically; old requests enter system late | Centralize intake, reconcile channels, confirm receipt |
| Missing deadline rules | Teams set deadlines manually; wrong timezones | Versioned Policy Engine and boundary tests |
| Disproportionate verification | Excessive ID documents requested; hard for users to supply | Re-evaluate verification by risk; offer alternatives |
| Uninventoried data | Unknown which services store the information | Data inventory, per-store owners, data flow maps |
| Lack of safe query tools | Staff lack tools to retrieve scoped data | Dedicated workflow with field-level authorization |
| Slow vendor responses | No SLA/contact for fulfilling requests | Responsibility agreements, automation, dependency tracking |
| Failing deletion jobs | Infinite retries, lost queue events, unpurged caches | Idempotency, dead-letter handling, reconciliation, alerts |
| Seasonal spikes | Request volume exceeds planned capacity | Load forecasting and supplemental staffing/automation |
| Low quality | Early closures followed by frequent reopens | Completion criteria, sample reviews, end-to-end tests |
| Inaccurate reporting | Late data, exclusions, unaudited deadline changes | Data quality checks and versioned snapshots |

### Continuous Improvement Loop

~~~mermaid
flowchart LR
    A[Measure KPI with clear scope] --> B[Segment and find slow cases]
    B --> C[RCA: root cause and harm]
    C --> D[Select risk-reducing fix]
    D --> E[Implement: code / process / vendor]
    E --> F[Test, observe, compare]
    F --> A
~~~

A good fix reduces **actual fulfillment time and user harm**. For example, auto-creating tickets speeds up intake, yet if vendor data still goes unhandled, the core privacy problem remains unresolved.

## 17. Practical Scenario: Erasure Requests on a Learning Platform

**Context:** a learning platform runs on Java/Spring Boot, PostgreSQL, Redis, a search index, an email service, and an analytics platform. Users can submit deletion requests via account settings, email, or support. The organization has deadline policies suited to each request type and applicable region.

**Old report:** "Last month 20 DSAR tickets were closed, 19 before deadline → 95% on time." Operations was pleased with the high number.

**Findings upon inspection:**

- 7 requests due in the period remained open and were omitted from those 20 tickets.
- Parent email requests were forwarded manually and entered the system late.
- Some closed deletion tickets left data unpurged in caches and analytics.
- One request was extended while waiting on engineering without valid adjustment grounds.

### Remeasuring Properly

Suppose after reconciling **by due date within the month**, finalized figures are:

| Category | Count |
| --- | ---: |
| Eligible requests due in the period | 27 |
| Validly completed on or before deadline | 18 |
| Validly completed but late | 2 |
| Incomplete past deadline | 7 |

The due-date cohort on-time rate is **18/27 × 100 ≈ 66.67%**, not 95%. The two figures describe different cohorts, and the old 95% report may still be inflated if closed tickets failed actual completion criteria.

**Improvement plan:**

1. Standardize definitions of eligible requests, effective deadlines, and per-right completion criteria.
2. Centralize intake channels, preserve original receipt timestamps, and reconcile missing records.
3. Build deletion workflows collecting receipts from PostgreSQL, Redis, search, analytics, and vendors within scope; never count "hiding account" as complete.
4. Audit deadline change history; correct ungrounded extensions and restate reports where needed.
5. Route near-due and overdue requests to an owned queue prioritized by user harm.
6. Monitor on-time KPI **alongside** reopen rate, unpurged copy counts, and excluded request counts.
7. After changes, compare multiple periods matched for volume and request mix; never declare success from one favorable month.

### Self-Check Questions

1. If 6 requests finished on time while 4 overdue requests remain open, why cannot the denominator be 6?
2. A request arrived via email on day 01 but entered the system on day 05: which timestamp should anchor deadline calculation?
3. If staff change `dueAt` due to understaffing, does the KPI still accurately reflect obligations?
4. Is "sent intake confirmation email" a valid `completedAt` for a deletion request?
5. If a request is deleted in the DB but remains in the search index, should it count as completed on time?
6. When a team has 0 due requests this month, is the KPI 100%, 0%, or N/A? Why?
7. Why can an overall on-time rate hide delays on children's rights requests or sensitive cases?

## 18. KPI Operational Checklist

| Item | Pass Criteria |
| --- | --- |
| Purpose | KPI measures execution of individual rights, not merely ticket-closing throughput |
| Scope | Approved catalog of rights, intake channels, applicable regions, and eligibility criteria |
| Deadlines | Policy covers start trigger, units, timezone, holidays, and versioning |
| Extensions/pauses | Applied only when permitted, with grounds, approval, history, and notice if required |
| Completion | Per-right completion verified with evidence; never rely on Close button alone |
| Cohort | Primary KPI uses requests due in period, with clear `as-of` cutoff |
| Numerator/denominator | Open overdue requests stay in denominator; never divide only by closed tickets |
| Source data | Channels reconciled, reliable timestamps, rule-based dedup/split |
| Data quality | Alerts on missing deadlines, eligibility edits, unverified completions, late events |
| Snapshots | Reports store timestamp, version, and explanations for restatements |
| Dashboard | Displays numerator/denominator, backlog, reopens, extensions, controlled breakdowns |
| Access control | Only minimal metadata in KPI store; no request bodies on broad dashboards |
| Alerts | Clear owners, reminders, escalations, and overdue handling |
| Third parties | Vendor processing paths and evidence reconciled in completion criteria |
| Improvement | KPI links to RCA, remediation plans, tests, and effectiveness reviews |
| Legal | All thresholds/deadlines and exceptions follow applicable rules, not lesson examples |

## 19. Takeaways

- **On-time rate needs an exact definition.** Tracking requests **due in the period** prevents hiding open overdue backlog.
- **Deadlines are not one fixed day count for everyone.** Receipt, verification, extensions, pauses, and completion must follow policy and applicable regulations, with auditable history.
- **On-time must mean valid completion.** Closing a ticket, hiding UI data, or sending an acknowledgment email does not prove rights were fulfilled across all relevant systems.
- **Never rely on a single percentage.** Pair with backlog, overdue counts, processing-time quantiles, reopen rate, extensions, and evidence quality.
- **Measurement itself must respect privacy.** Send only minimal metadata to the KPI store, restrict dashboard access, limit retention, and avoid exposing sensitive requests.
- **Metrics serve continuous improvement.** Find root causes, fix processes and systems, test outcomes, and re-measure—never tweak statuses or deadlines to polish numbers.
