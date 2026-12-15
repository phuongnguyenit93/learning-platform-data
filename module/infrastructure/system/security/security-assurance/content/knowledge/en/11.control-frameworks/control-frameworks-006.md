# Control Frequency – Execution and Verification Cadence of Security Controls

## Learning Objectives

After this lesson, you will be able to:

- Explain what **control frequency** is and distinguish the frequencies of **control execution**, **monitoring**, **effectiveness testing**, **evidence collection**, and **review/approval**.
- Recognize frequency models: **continuous**, **per-transaction/event**, **per-change**, **periodic**, **hybrid**, and **risk-triggered**.
- Design control schedules based on security objectives, risk levels, rate of change, likelihood of deviation, consequences, and organizational obligations.
- Define **verifiable evaluation criteria**: scope, cycle, completion deadlines, evidence, PASS/FAIL/INCONCLUSIVE conditions, missed-run handling, accountable roles, and reassessment triggers.
- Link frequencies within a **control framework** to security requirements, testing, audits, findings, remediation, and continuous security assurance.
- Apply practical examples to Java/Spring Boot applications, IAM, logging, CI/CD, backup/restore, and evidence freshness checks.

## 1. What Is Control Frequency?

Within a **control framework**, control frequency describes **when and at what cadence a control activity is required to occur**. Some controls must execute on **every request**; some bind to **every production change**; some assessment activities repeat **daily, monthly, quarterly, or annually**; and some checks must run immediately when specific events arise.

An accurate description must specify both **target and action**. Saying “security review: quarterly” leaves unclear:

- What is reviewed: privileged account permissions, firewall configs, or overall service risks?
- Reviewed on a **calendar schedule** or after **every critical change**?
- Who performs it, who approves it, and what are the start/end windows?
- Based on which data and asset inventory? Does it cover new accounts created mid-period?
- How is completion verified and with what evidence? If missing or overdue, what is the status?

**Control frequency is not evidence that the control operated.** A policy line stating “review quarterly” states only a **requirement**; proving actual operation requires the population, review artifacts, outcomes, performer, timestamps, findings, and remediation actions.

In the **SECURITY_SECURITY_ASSURANCE** module, frequency coordinates an evidence-backed evaluation program: from **risk analysis → requirements → security controls → testing → audits → findings → remediation/retests**. Poorly matched frequency can leave a well-designed control **not operating often enough to prevent or detect harmful events**.

### Opening Example

A payment API must check permission to view transactions.

- Object-level permission checks must run on **every protected request**.
- Negative tests confirming tenant isolation can run on **every pull request/release** and whenever authorization policy changes.
- Actual IAM and role-mapping inspections can occur **periodically** and **immediately after impactful changes**.
- Monitoring of denied access behavior can run **continuously**, while detection and response drills run on schedule or after detection-pipeline changes.

You cannot pick one universal number, such as “monthly,” and replace four distinct activities with one checkbox.

## 2. Five Frequencies to Keep Separate

| Concept | What Does It Ask? | Example | How Does the Evidence Differ? |
|---|---|---|---|
| **Execution frequency** | When must the control intervene? | Authorization runs on **every resource request** | Runtime behavior, negative tests, per-transaction traces |
| **Monitoring frequency** | When does the system observe control errors or shifts? | Near real-time tracking of log collector health and alerts | Telemetry, health signals, events reaching collector, alerts |
| **Assessment/test frequency** | How often must we verify the control works right? | Verify denial rights after each IAM change and on schedule | Test runs, population, expected/observed, reviewer |
| **Evidence collection frequency** | When are artifacts captured and scoped? | Periodic permission snapshots; storing test results per build | Artifact IDs, source, timestamp, version, integrity |
| **Governance/review frequency** | When do authorities review adequacy, deviations, and risks? | System owner reviews privileged access quarterly if policy requires | Approvals, keep/revoke decisions, findings, due dates |

**Do not confuse continuous monitoring with continuous testing.** An agent running 24/7 can still be misconfigured, miss events, or fail to detect its own outage. Periodic or change-triggered end-to-end tests are needed to prove monitoring actually covers the risk path.

Likewise, **sending a daily report** does not mean the control was **executed daily**. A report may aggregate old results, or even repeat the same expired evidence.

### Three Questions to Avoid “False Compliance”

1. **Does the control run when it needs to run?** For instance, authorization cannot be “checked only at month-end.”
2. **Is there a way to detect when the control stops running or degrades?** For example, detecting disabled alert rules or bypassed CI security gates.
3. **Is there independent evidence fresh enough for an assessor to conclude?** Evidence must bind to the exact environment, version, population, and assessment period.

## 3. Frequency Patterns in Practice

### 3.1. Continuous

The control sustains a capability or state throughout system operation.

Examples:
- Encryption in transit whenever TLS connections are established.
- Firewalls/network policies enforcing path controls.
- EDR or detection systems collecting and analyzing events at runtime.
- Resource-level authorization enforcing checks on each protected action.

Distinguish **designed to be always on** from **verified always effective**. A control showing “enabled” in a console is insufficient to prove no bypass paths, observation gaps, or drift exist.

### 3.2. Per Transaction/Request

The control is required to execute **every time a risky action occurs**:

- Checking permissions when reading/editing/deleting data.
- Verifying signatures or message validity during processing.
- Checking schemas, size limits, or idempotency per task.
- Recording audit events for each privileged action under policy.

**Per-request** frequency is an attribute of operational execution, while assessors typically **test via representative sample cases**, code/config inspection, monitoring, and reviews to argue the control operates on live paths. Never claim “every single historical request was tested” without basis.

### 3.3. Per Event/Change

Certain controls must trigger when a condition occurs:

| Event | Control Activity |
|---|---|
| Personnel offboarding or role change | Revoke/adjust access within approved deadline |
| Privileged access grant | Approval, scope verification, and grant logging |
| IAM, ingress, firewall, or secret config change | Impact review, allow/block checks, and retain evidence |
| Release or major dependency update | Security regression, policy/scans, and deploy reconciliation |
| Incident or exploitation discovery | Risk reassessment, containment, evidence preservation, remediation |
| Backup restore or DR failover | Verify permissions, integrity, retention, and detection capability |

**Do not replace an event-driven control with a periodic schedule** if immediate action is required. Revoking access after an employee leaves cannot wait for the quarterly review cycle.

### 3.4. Periodic

A control or assurance activity executes on a predefined time interval: daily, weekly, monthly, quarterly, or annually. Intervals must clearly specify:
- Which **anchor** starts the cycle: calendar month/quarter, prior completion date, or asset creation time?
- **Timezone** and cutoff dates, especially for cross-region operations.
- Allowed execution window and completion deadline.
- Holiday/weekend rules and backup owners.
- Handling of newly added assets/findings or missed periods.
- Completion criteria, approvals, and next review date.

Do not assume “quarterly” always means **90 days**. Calendar quarters, three months after assessment date, and 90×24 hours can yield different deadlines; write exact policy intent and code the corresponding rule type.

### 3.5. Hybrid and Risk-Triggered

For critical controls, a stronger model is usually:

> **Assess periodically at a minimum cadence, and perform supplemental assessments whenever changes/events invalidate prior evidence.**

For example, review IAM roles on an approved internal schedule, yet **check immediately** when a role's permissions expand, trust policy changes, or a finding arises. Waiting solely for the scheduled cycle leaves risks exposed for weeks undetected.

## 4. How Much Frequency Does a Framework Prescribe?

A **control framework** provides objectives, structure, requirements, or control questions; depending on the framework and obligations, some controls carry **concrete frequencies/conditions**, while many require the organization to **define execution methods and assessment cadences** based on risk.

Never assert “all ISO/IEC 27001 controls must be tested quarterly” or “all NIST controls must run daily.” Organizations must check the **exact version and clauses** of the standard/framework, applicable obligations, internal policies, risk targets, and approved audit/assurance decisions.

### Reading Frameworks Properly

| Reference Source | Contribution to Organization | Questions to Make Concrete |
|---|---|---|
| **ISO/IEC 27001 and ISO/IEC 27002 reference controls** | ISMS governance structure and control topics to select/apply by risk | Which controls apply, how are they implemented, and what effectiveness evidence satisfies ISMS requirements? |
| **NIST CSF** | Organizes cybersecurity risk management outcomes across functions/outcomes | Which outcomes require continuous maintenance, and which assessments run periodically or by trigger? |
| **NIST SP 800-53 / 800-53A** | Control catalog and assessment methods aiding categorization, planning, selection, and testing | Which parameters/frequencies are organization-defined or mandated by specific obligations, and what is assessed? |
| **CIS Controls and Safeguards** | Prioritized security practices mappable into a control program | Which assets apply, and what exact frequencies match the adopted version and profile? |
| **Policies, contracts, or sector obligations** | Mandatory requirements in the applicable context | Are there explicit deadlines for reviews/assessments, evidence retention, or remediation? |

This table **does not replace licensed standard texts or official clauses**. During audits, assessors must use the exact version, scope, and clauses declared by the organization. Frequencies set by internal policy should be tagged **organization-defined**, avoiding misattribution to an external framework.

### Control Mapping and One Control Serving Multiple Requirements

An activity like `IAM-ACCESS-REVIEW` may supply evidence for multiple access-management requirements. Yet each requirement may carry different **applicability conditions**. One test snapshot can be reused across claims **only when scope, period, population, and evaluation criteria match**; do not double-count how many times a control operated on a dashboard.

## 5. Selecting Frequency by Risk and Control Characteristics

Do not start by asking “should we pick weekly or monthly?” Ask instead: **how long can a deviation persist before causing significant harm, and what can render the control ineffective?**

### Key Factors

| Factor | Practical Question | Impact on Frequency |
|---|---|---|
| **Risk level** | What are the consequences and likelihood if the control fails? | Higher risk typically requires faster checks/monitoring or more continuous controls |
| **Criticality** | Is this control a primary barrier for a severe scenario? | Critical controls need failure detection, recovery paths, and credible effectiveness checks |
| **Rate of change** | How fast do IAM, code, network, and data shift? | Rapid change demands event-driven reassessment, not distant schedules |
| **Exposure** | Internet-facing, internal network, multi-tenant, privileged access, real data? | Higher exposure increases monitoring and verification needs |
| **Failure detectability** | If the control turns off, who knows and how soon? | Low visibility demands synthetic tests, alert health checks, or extra reviews |
| **Time to harm** | From deviation to impact: seconds, hours, or months? | Monthly reactions fail scenarios that cause harm in minutes |
| **Population size** | How many users, services, resources, events, or records? | Balance automation, full-population checks, and sampling |
| **Control independence** | Does it share the same IdP/secrets/monitoring with other controls? | Detecting common failures and testing failovers matter more than checklist counts |
| **Evidence and cost** | Is collecting evidence resource-heavy or automatable? | Optimize testing methods without lowering requirements unapproved |
| **External obligations** | Are there mandatory deadlines from regulations/contracts/frameworks? | Never lower frequencies below valid required floors |

For example, a rule blocking public storage access **must hold at all times**. Weekly config scans may catch some drift, yet if storage holds sensitive customer data and policies can change anytime, the organization may need **preventive policy-as-code or event-driven change detection** rather than weekend scans alone.

### Defensible Frequency Selection Process

1. **Define the control objective**: what behavior must be prevented, detected, or recovered?
2. **Describe the failure risk scenario**: actor, asset, conditions, time-to-harm, and impact.
3. **Determine when the control must execute**: every request, every release, every permission change, continuously, or on schedule.
4. **Identify signals of control degradation**: drift, agent errors, lost log sources, topology shifts, incidents, or bypasses.
5. **Select verification and evidence-collection frequency**: fresh enough to support risk decisions and satisfy obligations.
6. **Define SLAs, grace windows, owners, and escalations**: what counts as due, overdue, failed, or missing evidence.
7. **Check resources, automation, and production impact**: choose safe tests without breaking services.
8. **Approve and version** per process; revisit frequency after incidents, major changes, or new evidence.

Any frequency change requires a **rationale**. Saying “move IAM reviews from quarterly to annual to save time” is insufficient; you need a risk assessment, compensating automated controls, and approval from authorized owners.

## 6. Example Frequency Matrix for a Java/Spring Boot Platform

**Note:** the cadences below are **training examples only**, and do not automatically satisfy external standards. Organizations must design them around framework versions, obligations, risk levels, and operational capacity.

| Control / Activity | Control Execution Cadence | Illustrative Verification / Evidence Cadence | Additional Triggers |
|---|---|---|---|
| Resource/tenant-scoped authorization | **Every request** requiring authorization | Negative/positive integration tests in CI on relevant changes; planned runtime checks | New route, new role/tenant mapping, findings |
| JWT issuer/audience & signature verification | Every protected request | Security tests on every config/implementation change | Key rotation, IdP change, token policy change |
| Secret scanning in CI | Every commit/PR or per pipeline policy | Per-build result logs; periodic coverage checks | Secret leak, scan rule update, new repository |
| SAST/SCA for source/dependencies | Per build/policy | CI results, finding triage; additional approved-schedule checks | New advisory, new dependency, known exploit |
| Privileged IAM account review | Per organization-defined cadence | Review minutes, complete population list, and decisions | New privileges, personnel role shifts, incidents |
| User provisioning/deprovisioning | **Every** joiner/mover/leaver event | Per-case event/outcome audits; scheduled verification samples | Provisioning failures, lingering permissions |
| Network exposure verification | Policy continuously enforced | Snapshots/drift detection and tests from representative network zones | Ingress/IaC/cloud policy changes |
| Security log collection | For every in-scope event | Continuous ingestion monitoring; periodic synthetic event tests | Collector/agent/schema change, outage |
| Security alert review | Event-driven, triaged per approved SLA | Alert tickets/timelines, delivery tests, and on-call checks | New detection rule, undetected incident |
| Critical data backups | Per RPO/backup policy | Per-job outcomes; scheduled restore tests | Backup failures, data/storage shifts, DR failover |
| DR recovery testing | Per approved schedule and scenarios | Rehearsals / RTO-RPO measurements + reviews | Topology changes, incidents, real failovers |
| Retention rule review | Per policy | Job outcomes, expired-data reconciliation, periodic reviews | New data stores, legal holds, purge failures |
| Security exception review | Per expiry and risk | Decisions, control status, review/expiry dates | Incidents, control failures, shifting exception conditions |
| Pentest or manual threat assessment | Per risk plan or obligations | Scope, reports, findings, and retests | Trust boundary changes, high-risk features |

**One control may require multiple separate cadences.** For instance, a log collector ingests events **continuously**, health monitoring runs **continuously**, alerts are handled **per event**, yet end-to-end synthetic event tests follow a **periodic and change-driven** schedule. Do not collapse all of them into “monthly logging control.”

## 7. Defining Schedules, Deadlines, and “Overdue” Clearly

### Fields to Lock Down Upfront

An assurance schedule must state:

- **Frequency type:** continuous, per-request, per-event, per-change, periodic, or hybrid.
- **Cadence/calendar:** interval or calendar rule; timezone, business days/holidays if applicable.
- **Start anchor:** period start date, triggering event, prior verified completion, or fixed calendar date.
- **Due date/time:** completion deadline computed by a versioned rule.
- **Grace/window:** approved extra time allowance; grace **does not mean the control passed** if execution requirements were missed.
- **Owner, backup owner, reviewer:** who executes, who handles alerts, and who signs off.
- **Evidence cutoff:** up to what timestamp and from which sources must evidence cover?
- **Escalation:** if unrun, failed, unreviewed, or showing major gaps, who is notified and at what tier?
- **State transitions:** PASS/FAIL/INCONCLUSIVE/NOT_RUN/OVERDUE/EXCEPTION must have consistent definitions.

### Periodic Inspection Example

Suppose internal policy requires IAM reviews **every calendar quarter**, ending on each quarter's last day, with reports completable within an **approved audit window**. Then:

- The population must reflect accounts/permissions for the **assessed period**, not a re-uploaded old file.
- Reviewers record **retain/revoke/investigate** decisions, rationales, and accountable owners.
- If an account appears after snapshot cutoff, define **delta handling** or scope limits; do not claim all accounts at all times were reviewed.
- Privileged permission changes mid-period still require **event-driven controls**, without waiting three months.
- Mark “review completed” only when policy-compliant inspection and sign-off have clear **timestamps/outputs**, not when an automated reminder email fires.

### Missing One Check Differs From Failing Every Time

A delayed restore drill is an **assessment cadence breach** and can lower confidence in the recovery control. It **does not prove every backup is corrupted**. Conversely, a backup job failing last night is an **operational failure** even if this year's restore drill schedule passed. Separate both for proper triage.

## 8. What Evidence Quality Does a “Continuous Control” Need?

A statement like “authorization applies continuously” should be made concrete:

- **Design:** threat model, API contract, per-resource permission requirements, policies, and architecture.
- **Implementation:** service code, security filters, infrastructure/IAM policies, reviews, builds, and tests.
- **Operational:** running build, effective config, positive/negative tests within approved scope, telemetry, and drift detection.
- **Coverage:** endpoints, roles, tenants, service identities, protocols, and edge cases.
- **Reassessment:** every change capable of altering permissions or access paths.

**Not every production request is tested manually by pentesting.** Combine design arguments, real-path testing, runtime verification, and change tracking to establish **reasonable assurance within a clearly stated scope**.

### Detecting Controls That Go “Silent”

Especially for logging and monitoring:

1. Generate a **safe synthetic event** with a distinct ID and recorded timestamp.
2. Verify the event reaches the collector in the right environment and source.
3. Verify rules, routing, and alerting to the accountable recipient.
4. Record latency, outcome, and untested components.
5. Configure alerts when log sources stop emitting or pipelines drop data.

Simply counting logs or alerts **does not prove** every required event source is covered. When a source stops emitting, dashboards may display “0 errors” while **blindness has set in**.

## 9. Frequency, Assessment Scope, and Sampling Methods

A control assessed “monthly” may examine:

- **Full population:** all currently active admin privileges.
- **A sample:** transactions or users selected via a defined method.
- **Stratified:** separate samples by risk tier, privileged accounts, data regions, and changes.
- **Full automated checks + manual sample review:** automation screens everything, humans verify exceptions.

Keep clear **which sample represents what**. Random selection of 10 standard accounts cannot prove **all super-admins** hold valid rights. High-risk tiers often require 100% inspection.

### Population, Numerator, and Denominator

Suppose a period has **20 production changes requiring security approval**. Eighteen changes have full prior approval. The record compliance rate is:

\[
\text{Coverage}=\frac{18}{20}\times100\%=90\%
\]

The 90% figure **does not mean the system is 90% secure** or carries 10% residual risk. The two unapproved changes must be triaged by **impact and circumstances**; one core IAM privilege change can outweigh many non-security changes.

### What Conclusions Does Evidence Support?

| Result | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|
| 100% sampled records valid | Inspected records met criteria in the period | Entire population is compliant if sample lacked full coverage |
| Automation passes on desired config | Desired state passed policy check at scan time | Runtime has zero drift or zero out-of-band changes |
| One synthetic alert succeeds | Tested event path worked at that moment | Every detector and incident type is detectable |
| Signed quarterly review | An accountable person concluded on the reviewed scope | Approver inspected full population if docs lack proof |
| Zero new findings | No additional violations observed within monitored scope | Risk is low or zero undetected deviations exist |

**Evidence freshness** must match the decision being made. An IAM snapshot from six months ago may inform a historical audit, yet cannot assert **current** permissions after three rounds of changes.

## 10. Designing a Governable Control Register With Frequency

Controls must be governed using **stable identifiers and policy versions**, not ad-hoc schedule names.

| Field | Meaning |
|---|---|
| Control ID / name | Measure/activity to execute |
| Risk/requirement/framework refs | Objectives and applicability basis |
| Scope | Service, asset, data, environment, actor, population |
| Frequency type | Per-request, per-event, periodic, continuous, hybrid |
| Schedule rule | Anchor, timezone, interval, deadline, grace |
| Trigger list | Which changes/incidents force out-of-band assessment |
| Owner/reviewer | Who operates, reviews, and manages exceptions |
| Evidence plan | Artifact sources, format, protection, and retention |
| Acceptance criteria | When PASS/FAIL/INCONCLUSIVE; minimum coverage |
| Last execution / verification | Two separate timestamps when needed |
| Finding/exception links | Deviations, risks, deadlines, and decisions |
| Next due / last assessed | Dates computed by active rule version |
| Reassessment conditions | Events that invalidate prior evidence |

### Control Frequency YAML Template

All `<...>` values are illustrative placeholders. Schedules and IDs below are not mandates from an external framework.

~~~yaml
control_id: CTRL-IAM-ACCESS-REVIEW
control_title: "Scoped privileged access review"
framework_reference: "<APPLICABLE_FRAMEWORK_CONTROL_ID_AND_VERSION>"
requirement_id: REQ-IAM-PRIVILEGED-ACCESS
risk_ids:
  - RISK-IAM-OVERPRIVILEGE
scope:
  environment: production
  asset_groups: ["cloud-iam", "kubernetes", "secret-store"]
  population_source: "<EFFECTIVE_PRIVILEGED_IDENTITIES>"
owner: "<IAM_CONTROL_OWNER>"
reviewer: "<INDEPENDENT_OR_AUTHORIZED_REVIEWER>"
frequency:
  type: hybrid
  periodic:
    rule: "calendar-quarter"
    timezone: "UTC"
    window_definition: "<APPROVED_QUARTERLY_WINDOW>"
    due_policy: "<APPROVED_DUE_DATE_AND_GRACE_RULE>"
  event_triggers:
    - "new privileged role or permission"
    - "identity ownership change"
    - "incident or finding affecting access"
    - "new high-risk trust relationship"
operation:
  execution: "Access grant/revoke checks on each relevant event"
  assessment: "Review privileges and removal decisions"
  monitoring: "IAM change events and unusual privilege behavior"
  acceptance_criteria:
    - "Full in-scope population enumerated"
    - "Owner decisions and exceptions documented"
    - "Revocations tracked to actual effective permissions"
evidence:
  source_refs:
    - "<EFFECTIVE_IAM_SNAPSHOT>"
    - "<REVIEW_SIGN_OFF>"
    - "<ACCESS_REMOVAL_RETEST>"
  storage_policy: "<EVIDENCE_RETENTION_AND_ACCESS_RULE>"
  data_redaction: "<SENSITIVE_DATA_HANDLING>"
status:
  control_operational_result: "<PASS_FAIL_INCONCLUSIVE>"
  last_completed_at: "<ISO_8601_UTC>"
  last_verified_at: "<ISO_8601_UTC>"
  last_evidence_id: "<EVIDENCE_ID>"
  next_due_at: "<APPROVED_SCHEDULE_CALCULATION>"
  overdue: "<TRUE_OR_FALSE>"
change_review: "<STANDARD_OR_RISK_TRIGGERED_REASSESSMENT>"
~~~

In real projects, decide upfront **what creates a new period** and **what counts as completion**. Letting a scheduler auto-generate `next_due_at` neither proves the schedule executed nor resolves exceptions if reviewers have not confirmed results.

## 11. Recording Evidence for Each Control Cycle

A good evidence record ties **one execution or assessment run** to the right schedule and scope. Use meaningful statuses:

- **PASS:** sufficient evidence shows the control meets requirements in the assessed scope/period.
- **FAIL:** evidence shows the control or activity failed requirements.
- **INCONCLUSIVE:** cannot conclude due to missing data, incomplete scope, or uncertain results.
- **NOT_RUN:** scheduled or required activity has not occurred.
- **OVERDUE:** passed defined completion deadline; may coexist with NOT_RUN or unfinished review.
- **EXCEPTION_APPROVED:** governance decision accepting deviation/risk under permitted conditions; **does not replace PASS**.

### Period Evidence Record Sample

~~~yaml
evidence_id: EV-IAM-Q4-EXAMPLE
control_id: CTRL-IAM-ACCESS-REVIEW
control_rule_version: 3
assessment_period:
  starts_at: "<START_UTC>"
  ends_at: "<END_UTC>"
frequency_rule: "calendar-quarter-plus-change-triggers"
schedule_due_at: "<DUE_UTC>"
actual_execution_at: "<EXECUTION_UTC>"
verification_at: "<REVIEW_UTC>"
environment: production
population:
  source: "<EFFECTIVE_IAM_SOURCE>"
  total_in_scope: "<COUNT>"
  tested_or_reviewed: "<COUNT>"
  exclusions: "<EXCLUSIONS_WITH_APPROVAL>"
method: "Enumeration, owner review and effective permission validation"
acceptance_criteria: "<VERSIONED_CONTROL_CRITERIA>"
result: "<PASS_FAIL_INCONCLUSIVE_NOT_RUN>"
operational_issue_ref: "<FAILED_OR_DELAYED_CONTROL_TICKET>"
finding_refs: ["<FINDING_IF_ANY>"]
exception_ref: "<APPROVED_EXCEPTION_IF_ANY>"
artifact_refs:
  - "<SANITIZED_IAM_SNAPSHOT>"
  - "<REVIEWER_DECISION_RECORD>"
  - "<REVOCATION_VERIFICATION>"
owner: "<CONTROL_OWNER>"
assessor: "<ASSESSOR>"
limitations: "<COVERAGE_OR_TIMING_GAPS>"
next_due: "<CALCULATED_FROM_APPROVED_SCHEDULE>"
reassessment_triggers:
  - "IAM changes affecting privileged access"
  - "Audit finding, security incident or scope change"
~~~

Assessors must be able to verify **original artifacts**, sources, timestamps, versions, methods, performers, and reviewers. Never paste raw secrets, tokens, or customer data into evidence merely to prove a control ran.

## 12. Java 17 Example: Detecting Overdue Verification Schedules

A service managing security controls may need to compute next-cycle status. The code below illustrates a **fixed-interval schedule** using `Duration` and `Clock`; it **does not implement calendar quarters**, business-day calendars, events, or change triggers. For calendar rules, use approved `Calendar`/`ZoneId` definitions and policy versions.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ControlVerificationSchedule {
    public enum State {
        NO_VERIFIED_EVIDENCE,
        CURRENT,
        DUE,
        OVERDUE
    }

    public record Rule(Duration interval, Duration grace) {
        public Rule {
            Objects.requireNonNull(interval, "interval");
            Objects.requireNonNull(grace, "grace");
            if (interval.isNegative() || interval.isZero()) {
                throw new IllegalArgumentException("interval must be positive");
            }
            if (grace.isNegative()) {
                throw new IllegalArgumentException("grace must not be negative");
            }
        }
    }

    public static State evaluate(
            Rule rule, Instant lastVerifiedAt, Clock clock) {
        Objects.requireNonNull(rule, "rule");
        Objects.requireNonNull(clock, "clock");

        if (lastVerifiedAt == null) {
            // Absent verified evidence cannot be treated as PASS.
            return State.NO_VERIFIED_EVIDENCE;
        }

        Instant now = clock.instant();
        Instant dueAt = lastVerifiedAt.plus(rule.interval());
        Instant overdueAt = dueAt.plus(rule.grace());

        if (now.isBefore(dueAt)) {
            return State.CURRENT;
        }
        if (now.isBefore(overdueAt)) {
            return State.DUE;
        }
        return State.OVERDUE;
    }
}
~~~

Some JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ControlVerificationScheduleTest {
    private final Clock clock = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);
    private final ControlVerificationSchedule.Rule rule =
            new ControlVerificationSchedule.Rule(
                    Duration.ofDays(30), Duration.ofDays(3));

    @Test
    void noVerifiedEvidenceMustNotBecomeCurrent() {
        assertEquals(
                ControlVerificationSchedule.State.NO_VERIFIED_EVIDENCE,
                ControlVerificationSchedule.evaluate(rule, null, clock));
    }

    @Test
    void dueExactlyAtBoundary() {
        Instant last = Instant.parse("2026-10-29T00:00:00Z");
        assertEquals(
                ControlVerificationSchedule.State.DUE,
                ControlVerificationSchedule.evaluate(rule, last, clock));
    }

    @Test
    void overdueAfterGraceWindow() {
        Instant last = Instant.parse("2026-10-25T00:00:00Z");
        assertEquals(
                ControlVerificationSchedule.State.OVERDUE,
                ControlVerificationSchedule.evaluate(rule, last, clock));
    }

    @Test
    void stillCurrentBeforeDue() {
        Instant last = Instant.parse("2026-11-20T00:00:00Z");
        assertEquals(
                ControlVerificationSchedule.State.CURRENT,
                ControlVerificationSchedule.evaluate(rule, last, clock));
    }
}
~~~

**This checks only freshness of a verification timestamp, not proof of control effectiveness.** If the latest test result is FAIL, `lastVerifiedAt` may be very recent yet **the control still FAILS**. In real applications, separate **assessment outcome** from **verified timestamp**, and track missing runs, approvals, control scope, period completion, exceptions, and event triggers.

Additionally, `lastVerifiedAt + interval` can cause “schedule drift” if a control runs late. For fixed monthly/quarterly calendars, **due dates must derive from the approved calendar**, not slide later every time execution is delayed.

## 13. Case Study: Control Frequency for Multi-Tenant Financial Reporting

### Context

A Java/Spring Boot platform lets users download transaction reports. Main flow:

~~~mermaid
flowchart LR
    U["User tenant A/B"] --> GW["API Gateway"]
    GW --> API["Spring Boot report-api"]
    API --> IAM["Authorization / tenant policy"]
    API --> Q["Export Queue"]
    Q --> W["Report Worker"]
    W --> DB[("Financial Data")]
    W --> STORE[("Object Storage")]
    API --> LOG["Audit Events"]
    W --> LOG
    LOG --> SOC["Collector + SOC Alert"]
~~~

An audit discovers the control sheet lists only “Access review – quarterly,” “SAST – weekly,” and “Logging – monthly.” The auditor asks: **do those schedules ensure tenant A cannot read tenant B's data or that abnormal export activity is detected?**

### Objective-Based Analysis

| Risk Scenario | Control Objective | Required Execution Frequency | Effectiveness Assessment Approach |
|---|---|---|---|
| **RISK-01:** user A reads/exports B's reports | Prevent unauthorized object-level read/export | Authorization on **every protected request and job** | Cross-tenant negative tests on route/policy changes and per review program |
| **RISK-02:** workload uses overly broad IAM | Restrict access to required datasets/buckets | IAM continuously enforced; grant/edit/revoke per event | Effective permissions review, denial tests after IAM shifts and periodically |
| **RISK-03:** bulk export jobs exhaust workers | Limit requests/jobs per actor and resource | Quota/concurrency enforced per task | Load/abuse tests on gateway/worker changes and per risk plan |
| **RISK-04:** missing logs erase download trail | Maintain telemetry for detection/tracing | Audit events per action; collector monitored continuously | Synthetic events, ingestion/alert delivery tests per change + schedule |
| **RISK-05:** storage links outlive expiry | Limit access duration and file lifecycle | Access/expiry enforced on download; purge per lifecycle | Expiry tests, object reconciliation, backlog monitoring |

**Key point:** a quarterly IAM review may spot wrong privileges eventually, yet **cannot replace** authorization checked **on every operation**. Likewise, monthly logging reviews do not ensure the system captured events on the day an incident occurred.

### Designing Schedules Anchored to Releases and Operations

1. **On API/controller/policy changes:** run integration/negative tests across two tenants, under-privileged actors, and export paths.
2. **On gateway/IAM/storage changes:** verify effective permissions, direct-access bypasses, and link expiration rules.
3. **On production deploy:** reconcile running image digest, identity, policy, and routes; retain evidence for that release.
4. **On every report export action:** enforce authorization and emit audit events per business criteria.
5. **Continuously:** monitor ingestion health, critical drift, and defined alerts.
6. **On approved schedule:** review privileged access, run end-to-end detection tests, verify data retention and recovery capability.
7. **On incidents/findings:** reassess controls, prior evidence, frequencies, scope, and residual risk.
8. **When a control FAILS:** triage by risk level, remediate, retest, and document the unprotected or unmonitored time window.

### Illustrating a Frequency Finding

**FIND-FREQ-01:** after a schema change, `export-worker` logs stopped arriving for 11 days. The periodic review dashboard still showed “completed” because it reused last month's report.

Proper assessment separates:
- **Control execution:** did the worker actually emit events?
- **Transport:** did events reach the collector during those 11 days?
- **Detection:** did rules accept the matching event format?
- **Assurance:** were end-to-end tests and log-source checks performed in that period?
- **Impact:** which operations might lack traceability, are alternate evidence sources available, and is further investigation needed?

The remediation plan covers fixing schema/pipeline, testing synthetic events, bounding the blind window, investigating via remaining evidence, updating log-loss alerts, and tuning inspection frequency. Do not close the finding merely because the dashboard turned green after the fix.

## 14. Control Frequency and Audit Workflows

An auditor may test two distinct questions:

1. **Design effectiveness:** are the schedule and assessment methods sufficient to meet security objectives? Who decided them and based on what risks?
2. **Operating effectiveness:** during the audit period, did controls run on schedule, across the right population, with reliable outcomes and evidence?

A control designed as “review quarterly” yet lacking **execution timestamps, population, and sign-off** from last quarter cannot conclude effective operation. A control with many PASS reports whose **frequency mismatches time-to-harm** may also need design improvement.

### Auditing a Control End-to-End

~~~text
Risk: Lingering admin privileges after role change
  -> Requirement: Privileges granted, retained, revoked per policy
  -> Control: IAM Access Review + Event-driven Deprovisioning
  -> Frequency: Event-driven + approved periodic review
  -> Population: Effective privileged identities in period
  -> Execution: Review/revocation outcomes and timestamps
  -> Evidence: Snapshots, decisions, IAM changes, retests
  -> Finding: Unowned account or skipped review
  -> Remediation: Revoke/restrict rights, add detection
  -> Reassessment: Retest results and schedule tuning if needed
~~~

Evidence must show **which period** was inspected, which accounts/paths were examined, whether approvers had authority, and whether exceptions remain valid.

### Missing Evidence Is Not Always a Control Failure

If logs are missing due to an evidence-collection outage, the assessor may conclude **INCONCLUSIVE** regarding effectiveness in that period. Yet **no evidence** never auto-converts to PASS, and missing evidence may itself be a finding to fix. Where evidence shows the control actually failed to run, status must be **FAIL** in the affected scope.

## 15. Exceptions and Changing Control Frequency

### When Can Frequency Be Changed?

A change must be evaluated if:
- Architecture or assets lower/raise risk levels.
- The organization introduces automated monitoring or event-driven detection replacing most manual checks.
- A control proves stable over a suitable evaluation span and the risk owner approves the adjustment.
- Frameworks, contracts, or obligations introduce new rules.
- Incidents/findings show the old schedule **failed to catch deviations in time**.
- Resource limits require optimizing test methods while still meeting security objectives.

Required elements: **rationale, risk-comparison method, approval, effective date, updated schedule, triggers, owners, and evidence plan**. Changes must never leave an unmonitored “gap.”

### If a Scheduled Check Is Missed

1. Record the **original due date**, period, and delay duration without erasing history.
2. Classify the cause: unrun, job error, unfinished review, missing population, missing evidence, or unreachable system.
3. Assess **gap risk**: is the control failing or merely missing evidence; could harm occur before the next check?
4. Apply temporary/corrective measures, increase monitoring, or escalate to authorities if risk is high.
5. Perform make-up assessment and determine what it can/cannot prove about the **past period**; many past events cannot be reconstructed once logs are lost.
6. Review frequency/automation and close the finding only after results arrive, not after one catch-up run.

**Grace periods are scheduling/operational buffers**, not permission to skip controls. If a control must run on **every transaction**, a 3-day reporting grace window cannot justify three days without authorization.

### Accepted Exceptions

An exception requires scope, context, impact, compensating controls, expiration date, and **authorized approver**. `EXCEPTION_APPROVED` reflects a governance decision and **does not turn operating effectiveness FAIL into PASS**. Evidence and risk scores must be reported honestly.

## 16. Responsibilities and Operational Workflow

| Role | Responsibility Regarding Frequency | Typical Artifacts Provided |
|---|---|---|
| **Control Owner** | Proposes and maintains execution/verification cadence, SLAs, owners, and remediation | Control register, run logs, test plans and results |
| **Service Owner / Risk Owner** | Determines impact, priority, and schedule/exception decisions within authority | Risk assessments, approvals, treatment plans |
| **Developer / Tech Lead** | Ensures app controls run at the right moments, adds regression tests and change hooks | Source/PRs, CI results, test reports, release refs |
| **Ops / SRE / Platform** | Operates schedulers, IAM, monitoring, alerts, backups, and config drift checks | Runtime configs, job outcomes, monitoring, deployments |
| **Security / AppSec / SOC** | Analyzes risk/time-to-harm, inspects coverage, runs detection reviews | Threat scenarios, alert/test evidence, findings |
| **GRC / Security Governance** | Maintains framework criteria, control schedules, compliance status definitions | Versioned control framework, policies, exceptions |
| **Assessor / Audit** | Evaluates design and operating effectiveness from evidence | Assessments, sampling methods, review trails, gaps |

Roles may overlap depending on org size, yet **who implements, who reviews, and who accepts residual risk** must be clear. Never let a schedule owner edit `next_due_at` and mark PASS without change control or review history.

### Handover and Owner Changes

When a Control Owner leaves or a service transfers teams:
- Hand over control IDs, schedules, and open evidence items.
- Confirm backup owners and alert recipients.
- Inspect which schedules are DUE/OVERDUE or need change-driven review.
- Never assume schedules keep executing properly just because a cron job still exists.

## 17. Dashboards and Metrics to Interpret Carefully

A useful dashboard shows **last and next due dates**, control status, evidence freshness, findings/exceptions, owners, scope, and blind spots.

| Metric | Helps Answer | Limitations |
|---|---|---|
| **On-time completion rate** | How many periodic activities finished on time? | Does not say whether the control design fits the risk |
| **Coverage by population** | Which assets/users/request classes sit in check scope? | High coverage may still miss highest-risk groups |
| **Evidence freshness** | How old is evidence, and does it still reflect runtime? | Fresh evidence can still be a FAIL result |
| **Overdue controls by criticality** | Which critical assets/controls missed schedules? | Must separate missed reviews from non-executing controls |
| **Change-triggered review rate** | Were major changes assessed off-schedule? | Must verify the change list is complete |
| **Detection pipeline health** | Are logs/alerts operating and tested periodically? | One test does not prove all sources are covered |
| **Remediation-to-retest time** | How quickly are findings fixed and re-verified? | Closed tickets do not equal resolved findings |

Never use **“100% checklist done”** as proof of security assurance program success. Controls checked off strictly on schedule can still miss severe risks arising between periods or across environments.

## 18. Practical Exercise

**Scenario:** an organization runs a Java/Spring Boot system for customer data across development, staging, and production. Known facts:

- CI runs security tests every Friday, while Developers merge multiple pull requests daily.
- The security gateway enforces authorization from JWTs, while IAM role mappings change daily.
- The IAM team reviews privileged accounts every six months and lacks alerts when roles gain new permissions.
- The log collector receives events continuously, yet no test proves alerts actually reach on-call staff.
- Backups run nightly; last month a restore test failed, yet the check schedule was still marked completed.
- An exception for a legacy service expired, yet the dashboard stays green.

### Tasks

1. List **at least six controls** and specify **execution**, **monitoring**, **testing**, **evidence collection**, and **review** frequencies for each.
2. Explain why running security tests only on Fridays creates gaps for mid-week merges, especially for authorization.
3. Design a **hybrid** IAM control combining permission-change triggers and approved periodic schedules. Specify full population, owners, due dates, and expected evidence.
4. Distinguish **backup job completed** from **restore control effectiveness**. How must restore failures appear?
5. Describe two safe tests proving the log collector and alert pipeline work.
6. Propose a dashboard displaying PASS/FAIL/INCONCLUSIVE/OVERDUE statuses and handling expired exceptions.
7. Build a remediation plan with findings, deadlines, retests, approvers, and reassessment triggers.

### Solution Hints

| Issue | Evaluation Direction |
|---|---|
| **Friday-only CI security tests** | If security-critical code merges mid-week, tests must gate PRs/builds or enforce change-blocking rules; weekly schedules cannot protect per change. |
| **JWT/IAM** | Token validation and authorization per request; test mapping shifts per change; periodic IAM reviews need risk rationale, full population, and effective policies. |
| **No alerts on role changes** | Add event-driven checks/alerts for permission changes and verify recipients; do not rely solely on six-month reviews. |
| **Collector lacks end-to-end test** | Emit synthetic events with correlation IDs, trace through collector/detection to on-call; monitor dropped log sources or silent rules. |
| **Backup/restore** | Nightly backups have separate evidence; restore FAIL must open a recovery finding regardless of test-schedule execution. |
| **Expired exception** | Do not keep dashboard green; flag overdue, review residual risk, get authorized decision or fix control. |
| **Audit evidence** | Retain rule version, scope, source, actual timestamps, test outcomes, reviewers, gaps, and runtime versions; never reuse old files for new controls. |

### Advanced Question

An automated IAM check runs **every 5 minutes** and displays compliance PASS. After a deploy, the scanner loses permission to list privileged accounts and returns an empty list; the dashboard still shows PASS.

Identify what the control lacks: **population completeness**, **permission/data-source health checks**, **status when observation fails**, and **alerts on lost verifiability**. Would increasing frequency to every minute solve this?

**Guidance:** higher frequency helps nothing if the observation source is broken or incomplete. The system must verify source health and completeness, mark **INCONCLUSIVE/FAIL per criteria**, alert owners, and never interpret “0 bad accounts found” as “all accounts valid.”

## 19. Common Pitfalls

| Misconception | Why It Is Dangerous | Fix |
|---|---|---|
| “Having a schedule means the control works.” | Schedules are intent; cron jobs or reviews can fail or stall | Verify execution, results, evidence, and reviewers |
| “Continuous = no testing needed.” | Agents or rules can drift or fail silently | Test per change and periodically; monitor health and bypasses |
| “Monthly IAM review covers every situation.” | Dangerous new privileges can be granted post-review | Trigger per change/joiner-mover-leaver alongside periodic reviews |
| “Running SAST once a year equals SAST every build.” | New code risks arise between cycles | Match execution frequency to CI and risk |
| “Today's PASS report guarantees current production passes.” | Report may use stale snapshots, missing coverage, or another version | Bind to runtime, sources, timestamps, and scope |
| “Same check date means same scope checked.” | Period population/users/assets may differ | Record population, exclusions, and sampling method |
| “Control test FAILED, yet schedule completed so status PASS.” | Schedule completion differs from effectiveness | Separate completion status and assessment result |
| “No alerts means no incidents.” | Pipeline may drop events or be muted | Synthetic tests and missing-source checks |
| “Cron alone suffices; no event triggers needed.” | Changes/incidents invalidate older evidence | Design hybrid cadences and reassessment |
| “With an exception, no more checks are needed.” | Exceptions have expiry, conditions, and changing residual risk | Review per schedule and trigger; always report technical status |
| “Ran late, so push the next due date forward.” | Masks missed periods and creates unapproved schedule drift | Keep fixed due dates and history; handle overdue and rule versions |
| “More checks mean less risk.” | Performative checks or bad data fail to detect real issues | Base frequencies on time-to-harm, coverage, and evidence quality |

## Key Takeaways

- **Control frequency** describes **when a control must operate and when it must be tested**; never collapse execution, monitoring, evidence collection, and reviews into one field.
- Cadences include **continuous, per-request, per-event, per-change, periodic, and hybrid**; critical controls usually need **continuous monitoring + periodic assessment + change-driven triggers**.
- **No single frequency fits every framework and control.** Consider actual obligations, risk level, time-to-harm, rate of change, scope, and observation reliability.
- Schedules require **anchors, timezones, due dates, owners, population, test criteria, evidence, escalations, and missed-run handling**.
- **A recent PASS result with the wrong population or environment does not prove effectiveness**; missing data must be reported honestly rather than defaulted to pass.
- Frequency links into **risk → security requirement → control → execution/test → evidence → audit/finding → remediation/retest**, and all changes require versioning, approval, and re-verification.
- **Security assurance is continuous**: controls can drift, drop log sources, shift permissions, or expire exceptions even when the latest scheduled review completed.
