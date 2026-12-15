# Audit Criteria: Building Verifiable Security Audit Criteria

## Learning Objectives

After this lesson, learners can:

1. Explain **audit criteria** and distinguish them from audit objectives, scope, control conditions, assessment procedures, evidence, and findings.
2. Translate security objectives, risks, internal requirements, and external obligations into criteria that are **specific, sourced, scoped, and evaluable**.
3. Design an **audit criteria register** linking each criterion to subject, owner, requirement, inspection method, test sample, evidence, decision rule, and reassessment schedule.
4. Select and combine **examine – interview – test** methods to evaluate design, implementation, and operating effectiveness of security controls.
5. Distinguish **conformity, nonconformity, not applicable, insufficient evidence, and risk acceptance**, avoiding passing conclusions when data is insufficient.
6. Write audit findings with basis, actual condition, cause, impact, corrective action, owner, and re-verification method.
7. Structure auditing and continuous security assurance from **risk → requirement → audit criterion → control → test → evidence → decision → remediation**.

## 1. What Are Audit Criteria and Why Do They Matter?

**Audit criteria** are the set of requirements, policies, procedures, standards, or expectations used as **a benchmark against which audit evidence is compared**. Simply put, audit criteria answer the question: **"What must the inspected subject satisfy?"**

In security, failing to define criteria before gathering data pushes auditors into three traps:

- Collecting thousands of logs and configuration screenshots yet failing to prove passing conditions.
- Having different assessors reach conflicting conclusions on the same state because expectations are vague.
- Being persuaded by a seemingly thorough document set while overlooking material risks or actual deployment scope.

Within the **SECURITY_SECURITY_ASSURANCE** module, audit criteria bridge **risk analysis, security objectives, security controls, testing, audits, findings, and remediation**. A continuous security assurance program must define *exactly what must be achieved*, *how to verify it*, *what evidence is required*, and *the confidence level of conclusions*.

Unclear example:

> "Production access must be secure."

Auditable example:

> "Within the scope of human identities holding production administrative permissions as identified from the IAM inventory at assessment time, interactive sign-ins must be protected by MFA per approved policy SEC-IAM-04 version 3.2; any exceptions must have active approval, defined scope, and expiration. Conformity is verified via authentication configuration, effective permissions, test logs, and the exception register."

The second example defines **subject, requirement, policy source, method, and exceptions**. Actual thresholds, technologies, or frequencies must be approved by the organization based on risk; this lesson does not assume a single template policy fits all systems.

### 1.1. Distinguishing Related Concepts

| Element | Question Answered | Example |
|---|---|---|
| **Audit objective** | What does the audit aim to determine? | Assess conformity with production access control requirements. |
| **Audit scope** | Which systems, period, legal entities, tenants, and regions are examined? | Three production cloud accounts during Q4. |
| **Audit criteria** | Which requirement determines pass or fail? | SEC-IAM-04 v3.2: privileged users must use MFA. |
| **Control** | Which mechanism or activity helps fulfill the requirement? | IdP conditional access, PAM, access review, break-glass governance. |
| **Test procedure** | What does the auditor do to evaluate the criterion? | Inspect IdP configuration, reconcile IAM inventory, run authorized negative auth test. |
| **Audit evidence** | What data actually supports the result? | IAM export, policy, IdP config, test sign-in result, event logs. |
| **Observation / finding** | How does reality differ from the requirement, and where? | Two privileged accounts fall outside the required MFA policy. |
| **Audit conclusion** | What is the outcome across the entire audit scope? | Two criteria non-conforming; remaining criteria assessed within stated scope and limits. |

**A security control is not by itself an audit criterion.** For example, "use SIEM" is a mechanism. The criterion must state which events must be collected, detected, and routed as alerts under what conditions.

### 1.2. Audit Criteria Are Not Arbitrary Auditor Preferences

Audit criteria must rest on **authoritative or stakeholder-accepted bases**: applicable legal requirements, contracts, selected in-scope standards, internal policies, control baselines, security requirements, or approved business objectives.

An auditor may propose criteria or test questions, but must not quietly turn **personal best practices** into mandatory obligations and log nonconformities when the organization has not adopted them. If a risk is discovered outside existing criteria, report it as an **observation, recommendation, or risk finding** per audit governance, separate from violating an established requirement.

## 2. Sources of Audit Criteria

Audit criteria typically originate from multiple sources, though not every source binds every organization.

| Source | Example | Must Clarify |
|---|---|---|
| **Laws/regulations** | Sector or jurisdictional data protection or retention duties. | Legal entity, data type, effective date, applicability scope, and approved interpretation. |
| **Contracts/service terms** | Incident notification commitments, audit rights, data protection, SLAs. | Parties, services, exceptions, contract term, triggers, and measurement rules. |
| **Selected standards/schemes** | ISO/IEC 27001, SOC 2 Trust Services Criteria, or other baselines. | Version, scope, assessment type, responsibilities, and review period. |
| **Internal security policies** | Privileged access, encryption, secure change, logging policies. | Owner, active version, target subjects, and exceptions. |
| **Architecture and security requirements** | Prohibit public workloads from accessing PII DBs; enforce least privilege. | Threat model, trust boundaries, systems, and verification method. |
| **Risk treatment/control objectives** | Improve detection of cloud admin privilege abuse. | Risk scenario, risk appetite, controls, and approver. |
| **Approved operational procedures** | Quarterly access reviews; deployment verification rollbacks. | Frequency, records, operators, remediation timeline, and evidence. |

Verify the **version and scope** of every source. A policy taking effect on November 1 cannot automatically be used to rule September actions non-compliant unless another obligation applied at that earlier time.

### 2.1. Using Frameworks and Reference Standards Properly

- **ISO 19011** provides guidance on auditing management systems, including principles, program management, and audit methods. Referencing it does not by itself create technical security requirements.
- **ISO/IEC 27001** specifies requirements for an information security management system. Assessing against it requires identifying exact clauses, ISMS scope, Statement of Applicability (SoA), control requirements, and actual status.
- **ISO/IEC 27002** provides guidance on information security controls; do not assume all guidance content carries identical legal force or certification criteria.
- **NIST SP 800-53A** describes assessment procedures and objectives for relevant systems, helpful when structuring examine, interview, and test steps; use the version and scope selected by the organization.
- **SOC 2** is a type of assurance report with defined criteria, scope, period, and audit opinion; do not treat a vendor's SOC 2 report as confirming that all customer controls pass.

These sources assist in **designing an audit program** but do not replace identifying applicable regulations, contractual terms, methods, and active versions.

### 2.2. Resolving Potentially Conflicting Sources

Suppose policy A requires 90-day log retention, contract B requires 180-day retention for a specific log scope, and regulation C sets another rule for personal data. Do not pick a number arbitrarily.

Resolution steps:

1. Identify the data, systems, legal entities, and recipients tied to each requirement.
2. Record source, effective date, scope, and interpretation authority.
3. Escalate conflicts to legal/compliance/risk owners to agree on valid execution.
4. Document the final criterion, applicability rationale, and any exceptions/compensating controls.
5. Verify actual configuration and retention against the exact dataset, not just a single config variable.

**Auditors do not resolve legal conflicts unilaterally** by arbitrarily choosing an easier or stricter criterion.

## 3. Good Criteria Must Be Verifiable

A useful criterion does not have to be long, but must be precise enough that **two independent reviewers using the same evidence and decision rules reach consistent conclusions**.

### 3.1. Components of a Criterion

| Field | Purpose | Verification Question |
|---|---|---|
| **Criterion ID** | Stable traceability across assessment cycles and findings. | What is the unique identifier? |
| **Source/version** | Basis and effective status. | Which policy/standard/contract, and which version? |
| **Control objective / risk** | Security rationale of the criterion. | Which risk scenario does it mitigate? |
| **Population / scope** | Denominator and subjects required to comply. | All admin users, workloads, or an approved subset? |
| **Condition / requirement** | Required state or behavior. | What must be enabled, who approves, what is prohibited? |
| **Time / frequency** | When and over what period? | Point-in-time, continuous, per-change, or quarterly? |
| **Method / evidence** | How to observe and what data proves it. | Examine, interview, test; which logs or configs? |
| **Decision rule** | When is it Pass/Fail/Unknown/Not applicable? | Are exceptions allowed? How is missing data handled? |
| **Owner / reviewer** | Accountable operator and assessor. | Who maintains the control, and who approves the conclusion? |

**Vague example:** "Systems are backed up regularly and securely."

**Verifiable example:** "For production databases classified as Critical in the assessment-date inventory, backup jobs per policy DR-DATA-05 v2 must be configured and run on schedule; each database has at least one successful restore test within the defined assessment period; restored copies pass read and consistency tests; failures have tickets handled per policy SLA."

This criterion distinguishes **backup exists** from **recoverability tested**. If policy has not yet specified restore frequency, record a **requirement gap needing definition** rather than inventing an unsupported violation.

### 3.2. Turning Vague Statements into Criteria

~~~mermaid
flowchart TD
    A["Objective / risk"] --> B["Select effective requirement source"]
    B --> C["Define population and period"]
    C --> D["Write verifiable condition"]
    D --> E["Choose method and evidence"]
    E --> F["Define Pass/Fail/Unknown rules"]
    F --> G["Approve and schedule assessment"]
    G --> H["Execute, detect, remediate"]
    H --> G
~~~

Starting with "ensure privileged access is controlled":

1. **Risk:** admin credentials are used unauthorizedly.
2. **Requirement:** privileged access is approved, appropriately authenticated, and revoked when unneeded.
3. **Population:** human admins, service principals, and break-glass accounts have different scopes; do not force identical tests when privilege nature differs.
4. **Criterion A:** all newly granted admin permissions must have valid approval and a provisioning trail.
5. **Criterion B:** all in-scope human interactive privileged logins must satisfy MFA policy.
6. **Criterion C:** admin accounts whose duties ended must be revoked within the defined deadline.
7. **Criterion D:** all admin permission changes must generate audit events and detection/notification per approved objectives.

These criteria address the same risk yet demand **different controls and evidence**. Do not lump them into a single "IAM passes" criterion that hides which part failed.

### 3.3. Continuous State vs. In-Period Events

Some requirements demand a continuous state (e.g., no unapproved public storage). Others govern each event occurrence (every permission change requires approval). Others have periodic cadence (quarterly access reviews).

Specify:

- **Point-in-time:** configuration snapshot at time T proves state at T, not the entire quarter.
- **Period of operation:** evaluating the whole quarter requires change history, logs, periodic snapshots, or testing control operation over the period.
- **Event-driven:** evaluate across the population of all in-period events or a selected sample.
- **Frequency-based:** check scheduled occurrences, deadlines, and completion evidence.

An IAM snapshot taken at quarter-end does not prove no unapproved admin privilege was granted and later revoked mid-quarter.

## 4. Audit Criteria Register: The Central Record

Do not leave criteria scattered across emails or individual auditor spreadsheets. An **Audit Criteria Register** links requirements to tests, evidence, and owners by version.

### 4.1. Illustrative YAML Template

~~~yaml
criterion_id: AC-IAM-001
title: "Approval for production administrative permission changes"
source:
  document: "SEC-IAM-04"
  version: "3.2"
  effective_from: "2026-10-01"
objective: "Prevent unauthorized granting of production privileges"
scope:
  environments: ["production"]
  assets: "IAM inventory at period start and end, plus change records"
  event_population: "all admin privilege grants or elevations during period"
assessment_period:
  start_utc: "2026-11-01T00:00:00Z"
  end_utc_exclusive: "2026-12-01T00:00:00Z"
criterion:
  requirement: "Each change must have valid approval prior to taking effect"
  exception_policy: "SEC-EXC-02"
assessment:
  methods: ["examine", "test", "interview"]
  evidence:
    - "IAM raw change audit"
    - "role binding history"
    - "approved change records"
    - "exception approvals"
  decision_rule:
    pass: "All inspected items have approvals matching scope and timing"
    fail: "Any valid item in the test sample lacks required approval"
    inconclusive: "Sources insufficient or completeness cannot be verified"
owner: "IAM platform team"
reviewer: "Independent assurance reviewer"
~~~

This is an **illustrative schema**, not a directly executable config for any specific audit tool. The PASS condition here applies **to the tested population/sample**; do not infer that checking a small sample proves 100% of all changes across the entire period.

### 4.2. Traceability Matrix

| Risk ID | Requirement | Criterion ID | Control | Method | Evidence ID |
|---|---|---|---|---|---|
| R-IAM-01 | No unauthorized admin grants. | AC-IAM-001 | Approval workflow + IAM audit. | Examine approvals, test reconciling role history. | EV-001, EV-002. |
| R-LOG-02 | Detect changes weakening auditing. | AC-LOG-003 | Audit logging + tamper alert. | Sandbox test and examine pipeline logs. | EV-010, EV-011. |
| R-DR-03 | Recover Critical data within RPO. | AC-DR-002 | Backup + replication + restore. | Observe restore and verify recovery point. | EV-020, EV-021. |
| R-APP-04 | Prevent out-of-scope API access. | AC-APP-004 | Server-side authorization. | Negative authorization test, examine code/config. | EV-030, EV-031. |
| R-TPR-05 | Data sent to vendors stays within permitted scope. | AC-TPR-005 | Data minimization + scoped tokens. | Review data flow, test payloads and access denials. | EV-040, EV-041. |

One criterion may support multiple risks, and one risk may require multiple criteria. **Register coverage** must be evaluated against risk: having more criteria does not automatically mean better coverage.

## 5. Assessment Methods: Examine, Interview, Test

Three complementary method groups:

| Method | Execution | Evidence Type | Limitations |
|---|---|---|---|
| **Examine** | Inspect policies, configurations, raw logs, architecture diagrams, tickets, and records. | Documents, exports, config snapshots, event history. | May be outdated, altered, or fail to reflect runtime operation. |
| **Interview** | Question owners, operators, approvers, and on-call staff on processes and practice. | Explanations, role confirmations, context, and walkthroughs. | Verbal statements alone cannot prove a control is operating. |
| **Test** | Observe/supply controlled input to verify behavior or query source datasets. | Test results, logs, states, latency, alerts, and deny responses. | Constrained by scope, environment, data, timing, and safety. |

**Triangulation:** combine multiple source types to boost reliability. For instance, to evaluate account offboarding:

1. Examine HR/identity termination records and revocation policies.
2. Examine IAM audit/access inventory at relevant timestamps.
3. Interview owners regarding exception handling.
4. Test access using an authorized test account or verify denial via appropriate evidence.

If policy states automatic revocation within 24 hours yet audit records show an account remained active for 5 days, configuration evidence showing "automation enabled" is insufficient for a passing conclusion.

### 5.1. Designing Standard Test Procedures

Each test procedure should document:

- **Purpose:** which criterion and claim are being checked.
- **Preconditions:** access rights, environment, population, assessment period, version.
- **Steps:** data selection, queries, observed actions, expected outputs.
- **Evidence:** provenance, format, raw/normalized links, timestamp, and executor.
- **Acceptance:** conditions for Pass, Fail, Unknown/Inconclusive.
- **Safety:** authorized actions only; limit production changes; cleanup.
- **Limitations:** untested control aspects, source reliability, generalizability.

A well-written audit procedure enables another assessor to **repeat the check within an equivalent scope**, while clarifying when dynamic data prevents exact reproduction.

## 6. Selecting Population and Sampling Properly

### 6.1. What Is Population?

**Population** is the complete set of subjects or events meeting a criterion's conditions within the assessment period—for example, all production admin permission grant events from Nov 1 to before Dec 1 UTC, or all storage buckets holding Confidential data existing on Nov 28.

If the population is incomplete, a random sample drawn from a filtered table can yield false conclusions even if every sampled item is accurately tested.

Common errors:

- Exporting audits from only one cloud region, omitting others.
- Excluding service accounts, break-glass accounts, and indirect group permissions.
- Checking permissions only at period-end, missing mid-period grants later revoked.
- Paginated APIs where the client fetches only the first page.
- Sampled logs missing events due to retention/ingestion failures.
- Multiple tables using incompatible IDs causing faulty deduplication or omissions.

### 6.2. Full Population or Sampling?

| Testing Approach | Appropriate When | Limitations to Document |
|---|---|---|
| **100% population automated test** | Complete dataset exists, clear verifiable rules, low cost. | Result quality depends on source and test logic; complete rows do not guarantee field accuracy. |
| **Statistical sampling** | Need to infer a population property at a defined confidence and margin of error, using valid sample design. | Requires statistical method, sampling frame, assumptions, and pre-determined sample size. |
| **Risk-based / judgmental sampling** | Focus on Critical assets, high privileges, exceptions, sensitive changes, or incident windows. | Uncovers issues, but cannot extrapolate population error rates like probability sampling. |
| **Targeted negative testing** | Need to verify a prohibited condition, e.g., user cannot read secrets. | A single pass/fail case does not represent all access paths. |

Never conclude "95% of accounts are secure" from 20 manually picked accounts. If statistical confidence rates are required, design an appropriate sampling and reporting methodology; **never invent a generic sample size for every audit**.

### 6.3. Example: Testing 300 Privilege Escalations

The population contains 300 privilege escalation events in the period. The auditor selects 40 risk-based cases—including all cluster-level privilege changes and off-hours events—and finds 3 cases lacking approval.

Valid conclusions:

- **3 cases in the sample failed to meet the criterion** once source and approval status are verified.
- Impact, root cause, and potential scope expansion must be evaluated.
- Do not claim "the period-wide missing-approval rate = 3/40 = 7.5%" as a statistically representative figure, because selection was risk-based.
- If the 300 events are not verified as the complete population, record a separate **scope/telemetry gap**.

### 6.4. Verifying Source Completeness

Before testing, verify:

1. Are asset/identity inventories and in-period events present?
2. Do API exports suffer pagination tokens, timeouts, rate limits, or hidden filters?
3. Are record counts reconciled against sources or sequence/heartbeat markers?
4. Were there parser errors, dropped events, storage lags, or expired retention?
5. Are there unjoinable actors/targets due to missing identifiers?
6. Was evidence modified post-acquisition? How are provenance and hashes managed?

**No events in logs** may mean **the behavior did not occur** or **the behavior was not observed**. Audits must never treat the two possibilities as identical.

## 7. Evidence Quality for Decision-Making

Evidence must be **appropriate** and **sufficient** for the criterion. Large file volume does not substitute for relevance or trustworthy sources.

### 7.1. Six Questions About Evidence

| Attribute | Question | Red Flag |
|---|---|---|
| **Relevance** | Does it directly prove the criterion's condition? | CPU dashboard screenshot for an MFA criterion. |
| **Reliability** | Are source, permissions, integrity, and collection trustworthy? | Manually edited CSV lacking source cross-checks. |
| **Completeness** | Does it cover the right population, period, tenant, region, and fields? | Logs from one cluster out of five. |
| **Recency** | Does it match the evaluated timestamp/period? | New policy applied to prior period, or stale scan. |
| **Corroboration** | Do independent sources or tests support the claim? | Verbal promise "we always review." |
| **Traceability** | Can a reviewer trace from finding to raw event/test/version? | Screenshot lacking ID, timestamp, and environment. |

### 7.2. Design Effectiveness, Implementation, and Operating Effectiveness

A security control can exist in three very different states:

- **Design effectiveness:** policy, logic, and permissions are structured so that, if executed properly, they fulfill the criterion.
- **Implementation:** tools, configurations, and workflows actually exist in in-scope systems.
- **Operating effectiveness:** the control operated properly, across the required duration, achieving intended outcomes when needed.

Examples:

| Claim | Usable Evidence | Cannot Conclude Solely From |
|---|---|---|
| Access policy is approved. | Policy with owner/version/approval. | Verbal claim "we have a policy." |
| MFA is configured for prod admins. | IAM inventory and IdP policy snapshot, effective assignments. | PDF file describing MFA rules. |
| MFA is actually enforced at sign-in. | Authorized test, authentication logs, conditional-access evaluation. | Seeing an "enabled" checkbox. |
| Privilege changes were reviewed in Q4. | Population change events, approval timestamps, exceptions. | One sample ticket or calendar invite. |
| Audit log tampering is detected. | Source audits, detection rule, test run, and alert timeline. | Rule existing in SIEM that has never triggered. |

**A control can pass at one level yet lack evidence at another.** Audit programs must therefore explicitly state whether they evaluate **design**, **implementation**, **operation**, or **effectiveness**; never collapse all evaluations into "control passed."

### 7.3. Derived Evidence and Sensitive Data

When using normalized event tables, summary reports, or screenshots:

- Retain raw/source references, queries, parser versions, timestamps, and collector identity.
- Document transformations that could alter conclusions: timezone conversion, filtering, deduplication, aggregation.
- Use evidence IDs and access-controlled repositories; avoid placing tokens, PII, or secrets into public tickets.
- Where privacy requires redaction, use derived copies and record the method.
- Never alter original evidence and present it as raw.

Hashes or immutable storage support post-acquisition integrity, but **do not prove the original source was accurate or complete**.

## 8. Evaluation Rules and Exception Handling

### 8.1. Verdict per Criterion

An illustrative status set:

| Outcome | Meaning | Action |
|---|---|---|
| **Conform / PASS** | Sufficient, appropriate evidence satisfies the criterion within tested scope. | Preserve evidence, conclusion, and next review date. |
| **Nonconform / FAIL** | Valid evidence shows the subject failed an applicable requirement. | Log finding, impact, owner, action, and retest. |
| **Inconclusive / Insufficient evidence** | Insufficient evidence or unverified source/population to decide. | Collect additional data, record gap, never mark PASS. |
| **Not applicable** | Sound basis shows the criterion does not apply to subject/period. | Document rationale, approver, and scope evidence. |
| **Not assessed / Not run** | Applicable, but assessment procedure has not yet run. | Document omitted scope and testing plan. |
| **Accepted risk / Exception** | Requirement unmet, but risk is managed by authorized exception mechanism. | Record approval, compensating controls, scope, expiry; do not turn into PASS. |

If regulations or audit schemes mandate specific terminology, map clearly into equivalent statuses. **Risk acceptance** is a governance decision and does not alter the factual reality that a control failed or is failing to meet a criterion.

### 8.2. Rules for Evaluating an Exception

Suppose policy requires MFA for administrators, while emergency access accounts use specialized protection and monitoring.

The auditor must determine:

1. Does the policy permit that exception mechanism?
2. Which accounts are covered, for what purpose, and with what effective permissions?
3. Who approved it, what are effective/expiration dates, and what monitoring applies?
4. Are compensating controls operating and tested?
5. Are exceptions reviewed and revoked when no longer needed?

If the policy does **not** permit exceptions, an internal risk acceptance may be a temporary management decision, yet the auditor must still report nonconformity against applicable requirements. If the policy defines a valid alternative compliance path, evaluate strictly against the conditions of that path.

### 8.3. Severity Does Not Replace Verdict

A nonconformity may carry **low or high impact**; conversely, missing data can create a **critical assurance gap** when the scope covers Critical systems. Separate:

- **Criterion verdict:** Pass/Fail/Inconclusive/Not applicable.
- **Risk severity:** impact, likelihood/exploitability, exposure scope, urgency.
- **Evidence confidence:** reliability and sufficiency of data supporting the conclusion.

Never automatically mark all FAILs as Critical or all Inconclusives as Low.

## 9. Complete Example: Auditing IAM Privileges and Logging in Cloud Production

### 9.1. Context

An organization operates three production cloud accounts and Kubernetes workloads. Risk assessment identifies two priority scenarios:

- **R1:** an identity holds unauthorized admin privilege grants contrary to policy.
- **R2:** a configuration change disables audit logging, leaving activity undetected.

The organization has approved policies:

- **SEC-IAM-04 v3.2:** production administrative privilege grant changes must have valid approval and an audit trail.
- **SEC-LOG-07 v1.4:** critical audit sources must be enabled, and disabling them must alert within approved target times.

The audit purpose is **evaluating criteria during November**, not certifying that all IAM/cloud risks are eliminated.

### 9.2. Criteria Matrix

| Criterion ID | Passing Condition | Population/Scope | Method | Evidence |
|---|---|---|---|---|
| AC-IAM-01 | Admin privilege changes have approval matching actor, resource, and timing prior to effective time. | All IAM/RBAC privilege grants across 3 prod accounts and clusters in period. | Examine IAM audit + approved changes; test joining effective permissions. | EV-01 audit export, EV-02 approval records. |
| AC-IAM-02 | Human admin interactive sign-ins are governed by approved MFA policy, unless a valid alternative compliance path exists. | Effective privileged human accounts in scope. | Examine IdP policy + test access per granted permissions. | EV-03 IAM inventory, EV-04 IdP config, EV-05 test result. |
| AC-LOG-01 | All designated Critical audit sources are enabled and delivering complete events per baseline in period. | In-scope cloud audit, IdP audit, Kubernetes API audit. | Examine inventory/config; source heartbeat, completeness checks. | EV-06 source coverage, EV-07 pipeline health. |
| AC-LOG-02 | An action weakening auditing is detected and alerts routed within approved targets. | Authorized test actions on audit policy/collector. | Positive/negative testing and measure event → alert → delivered. | EV-08 raw event, EV-09 rule version, EV-10 alert/case timeline. |
| AC-GOV-01 | IAM/logging exceptions have owner, approval, expiry, and reviews. | All active exceptions in period. | Examine exception register, review approvals and expiry. | EV-11 exceptions, EV-12 reviews. |

Note that **AC-IAM-01 and AC-LOG-01 require evaluating different populations and health metrics**. A complete IAM export does not guarantee Kubernetes API auditing is enabled, and a successful SIEM test does not prove on-call staff handle alerts properly.

### 9.3. Test Procedure for AC-IAM-01

**Step A — Scope:** identify the three accounts, clusters, namespaces, service principals, and subjects authorized to grant admin roles. Lock epoch/assessment period in UTC.

**Step B — Population:** export IAM change audits, including create/update/bind/unbind, admin-equivalent roles, and indirect group privilege changes if within requirements.

**Step C — Completeness:** verify account/region coverage, pagination, filters, ingestion lag, duplicates, and missing actors/targets; reconcile against inventory and configuration history.

**Step D — Matching:** join events to approval records by actor, target, action, scope, and timestamp; do not merely check that a ticket exists.

**Step E — Test:** perform a controlled change in sandbox to verify logs carry sufficient fields for the criterion; reuse the query against the authorized production dataset.

**Step F — Verdict:** for events lacking approval, verify applicability and absence of valid exceptions; log a finding. For events lacking raw audit fields, mark inconclusive or source data gap—do not mark pass.

### 9.4. Scenario Results

Suppose the inspected export reveals:

- 134 permission-change events identified in the population.
- Reconciliation matches 130 events with valid approvals.
- 2 events lack policy-required approvals.
- 2 events have audit records yet lack sufficient actor IDs to verify approval.
- The AC-LOG-02 test generates an event at 10:00:00, alert at 10:01:15, and delivery at 10:01:30; illustrative target is delivery within 2 minutes.

**Accurate Conclusions:**

- **AC-IAM-01: FAIL** for verified unapproved changes; simultaneously open a data-quality finding for the two events lacking actor attribution rather than quietly passing them.
- **AC-LOG-02:** the test met the timing target *for the described test scenario*, provided log/alert provenance is clear and the tested path is the target path. This does not prove every logging-bypass technique is detected.
- Without verifying completeness across all sources, do not claim "134 represents 100% of events in the period" as a verified fact.

### 9.5. Sample Result Sheet per Criterion

~~~text
ASSESSMENT_ID: AUD-2026-11-CLOUD
CRITERION_ID: AC-IAM-01
SOURCE: SEC-IAM-04 v3.2
SCOPE: 3 production accounts + defined Kubernetes clusters
PERIOD: [2026-11-01T00:00:00Z, 2026-12-01T00:00:00Z)
POPULATION: 134 identified events; completeness checks attached
METHODS: examine + join test + authorized sandbox behavior test
RESULT: FAIL
OBSERVATION: 2 changes without valid prior approval; 2 events
             missing actor identifier, treated as data quality gap
EVIDENCE: EV-01, EV-02, EV-03
LIMITATIONS: indirect permissions mapping needs periodic refresh
OWNER: IAM platform lead
REVIEWER: assurance reviewer
REMEDIATION: enforce approval gate, repair actor attribution,
             add regression detection tests
RETEST: pending
~~~

This template illustrates presentation format only. In practice, separate **nonconformity due to missing approval** from **evidence/data gap due to missing actor** when processes track distinct finding types.

## 10. Writing Audit Findings from Criteria and Evidence

A useful finding typically presents:

1. **Criterion:** exact requirement, source, version, and scope.
2. **Condition:** observed state, count of instances, where, when.
3. **Evidence:** raw/source IDs, test results, reconciliation data, and limitations.
4. **Cause:** verified root cause or hypothesis under investigation; do not guess.
5. **Effect/risk:** reasonable impact or risk, without exaggerating into an actual incident absent evidence.
6. **Recommendation/action:** needed remediation controls, owner, deadline, verification method.
7. **Management response:** response, plan, or authorized risk acceptance.
8. **Retest result:** post-remediation verification conclusion via testing, not merely a closed ticket.

### 10.1. Finding Example

**Criterion:** SEC-IAM-04 v3.2 requires approval before granting production privileges.

**Condition:** among inspected events, two successful admin privilege escalations lacked matching valid approvals by actor, target, and timestamp.

**Evidence:** IAM audit events EV-0012, EV-0013; approval list EV-0021 and versioned reconciliation query.

**Risk:** unreviewed privilege escalations increase likelihood of misuse and weaken accountability. Current evidence **does not establish** that those accounts were compromised or used maliciously.

**Root cause:** undetermined; requires investigating API/automation provisioning paths outside workflow.

**Action:** restrict permission-change paths, add approval gates and detection, review current privileges, inspect in-period activity; assign owner, deadline, and regression tests.

**Closure:** close only after fixes are deployed and verified with unauthorized-change test cases, alongside a review of active privileges. If unfixable by deadline, execute an explicit exception/risk decision; do not flip finding status to "resolved" merely because a plan was approved.

### 10.2. Avoid Confusing Findings with Recommendations

| Case | Appropriate Presentation |
|---|---|
| Clear requirement exists and reality fails to meet it. | Nonconformity/finding per audit policy. |
| Evidence missing; control cannot be verified. | Evidence gap or inconclusive with follow-up action. |
| Control meets requirement, yet protection could improve. | Improvement opportunity/recommendation; do not mislabel as violation. |
| Risk falls outside current scope/criteria. | Risk observation proposing risk assessment; do not arbitrarily assign nonconformity. |
| Validly approved exception creates residual risk. | Record risk/exception, verify conditions and expiration date. |

## 11. Audit Boundaries, Independence, and Ethics

### 11.1. Independence Does Not Mean Detachment from Systems

Assessors need sufficient independence to inspect evidence and report findings objectively. Control owners may supply documents and explanations, but must not unilaterally delete fail results they caused.

In small organizations where role separation is hard, apply compensating measures such as another reviewer approving conclusions, tamper-resistant raw evidence storage, or periodic independent reviews based on risk.

### 11.2. Authorized Testing and Impact Limits

Technical audit tests require:

- Scope and permissions confirmed prior to execution.
- Appropriate test data/accounts and environments.
- No arbitrary log deletion, disabling production MFA, granting cluster-admin, or service disruption to prove weaknesses.
- Recording change-inducing actions, timestamps, executors, and cleanup.
- Contingency plans if testing inadvertently triggers incident response.

Live exploitation testing is not always the best way to prove a criterion if negative access tests, sandboxes, policy simulations, or controlled event replays suffice.

### 11.3. Protecting Audit Evidence

IAM evidence, audit logs, architecture diagrams, or vendor reports may contain personal data, secrets, and sensitive security details. Apply:

- RBAC, data classification, encrypted storage, and access auditing.
- Redaction on derived copies; retain raw sources per authority.
- Retention aligned with purpose, audit cycles, and applicable obligations.
- Referencing raw evidence by ID; never copy secrets into reports.
- Integrity/hashing/versioning where needed, with chain-of-custody commensurate with risk.

**Audit criteria must adapt to lawful and safe data collection**, without omitting material risks simply because data is hard to access. Where untestable, document the limitation and seek alternative evaluation methods.

## 12. Audit Criteria for Third Parties and Cloud Shared Responsibility

When auditing a SaaS or cloud provider, separate:

- **Vendor criterion:** what must the provider meet per contract/report scope?
- **Customer criterion:** what must the organization configure or operate in its tenant/integration?
- **Shared criterion:** activities requiring coordination such as incident notification, access revocation, or data deletion.

Examples:

| Criterion | Responsible Party | Evaluation Approach |
|---|---|---|
| Vendor protects data in the data plane per agreed scope. | Vendor. | Independent report scope, contract, appropriate technical evidence. |
| Production tenant enforces MFA and restricts API token permissions. | Customer. | Tenant config, IAM export, negative tests. |
| Data-impacting incidents are notified via agreed channels and timelines. | Vendor and customer. | Contract, contact lists, exercises, or incident samples. |
| Offboarding revokes tokens and halts data flows. | Customer. | Revocation tests, network/API logs, integration inventory. |
| Vendor deletes data per agreement and applicable obligations. | Vendor. | Deletion procedure, confirmations, scope/retention limits. |

Reading a vendor's SOC 2/ISO report requires checking **legal entity, systems, period, testing type, exceptions, subservice scope, and customer responsibilities**. A third-party report does not prove the customer tenant's IAM/API configurations conform.

If a vendor cannot share raw events for security reasons, use assurance reports, controlled walkthroughs, or customer-side tests, documenting the lack of direct evidence and remaining confidence level.

## 13. Audit Criteria for Cloud-Native Systems and Continuous Operations

### 13.1. Representative Technical Criteria

| Domain | Measurable Criterion Example | Typical Evidence |
|---|---|---|
| **IAM** | Privilege escalations in period have valid approval; admin users governed by MFA policy. | IAM inventory/history, IdP policy, approval audits, access tests. |
| **Kubernetes workloads** | In-scope workloads do not run privileged/hostPath outside approved exceptions. | Admission policies, actual PodSpecs, runtime snapshots, exception register. |
| **Network segregation** | Sensitive access paths permit only defined sources/destinations. | Network policies, effective rules, authorized reachability tests, flow logs. |
| **Encryption & keys** | In-scope datastores use policy-compliant encryption and key ownership. | Storage/IAM/KMS configs, key access tests, rotation/audits. |
| **Security logging** | Critical sources emit events and stream interruptions trigger alerts. | Source inventory, pipeline health, canaries, alert evidence. |
| **Detection & response** | Defined threat use cases generate alerts in target channels within time goals. | Rule versions, positive/negative tests, event-alert-case timelines. |
| **Change management** | Production changes have review/approval and artifact traceability. | Git commits, CI/CD records, deployed digests, approvals. |
| **Vulnerability remediation** | In-scope findings are remediated per SLA/risk policy or carry valid exceptions. | Scanner scope, tickets, patch status, retests/exceptions. |
| **Backup/DR** | Critical services recover within approved RTO/RPO targets in test scenarios. | Exercises, recovery point markers, timestamps, data validation. |
| **Third parties** | Critical integrations hold only approved permissions/data and active reviews. | OAuth/IAM snapshots, data-flow tests, vendor evidence reviews. |

These are **illustrative criterion types**, not mandatory audit standards. Each row must be translated into concrete requirements with organizational thresholds, scope, period, and decision rules.

### 13.2. Relating IaC, Policy as Code, and Continuous Control Monitoring

Some criteria suit automated checks:

- No public storage buckets created within designated data classification scopes.
- No cloud IAM wildcard permissions outside approved allowlists.
- Kubernetes workloads conform to baseline `securityContext`/Pod Security.
- Backup retention and logging sources are configured per policy.
- Deployed artifacts match approved digests.

**Policy as Code** can check configurations pre-deploy and observe post-deploy posture. However, distinguish:

1. **Pre-deployment test:** verifies manifests/IaC about to deploy do not violate criteria.
2. **Runtime drift test:** verifies actual post-deployment posture.
3. **Operating effectiveness:** verifies controls actively block, log, or handle behavior over time.

A green CI pipeline does not prove runtime was not modified via console/API post-deploy. Continuous monitoring likewise does not fully replace human judgment when criteria require evaluating context, approvals, and effectiveness.

### 13.3. Pseudo-Policy and Decision Rule Example

~~~text
CRITERION: AC-K8S-SEC-005
SOURCE: K8S-BASELINE v2.4
POPULATION: all production pods within approved cluster inventory
CONDITION:
  privileged == false
  AND hostPID == false
  AND hostNetwork == false
  UNLESS approved exception applies with correct scope and validity

CHECK:
  compare workload templates + actual PodSpec
  review admission policy and denial events
  inspect exceptions by namespace / workload / expiry

PASS:
  checked population meets policy or documented valid path
FAIL:
  observed workload violates applicable policy
INCONCLUSIVE:
  cluster/pod inventory or runtime state not reliably available
EVIDENCE:
  cluster scope, scan/query version, timestamp,
  effective PodSpec, approval record and reviewer
~~~

**Caution:** where policy permits exceptions, interpret strictly per active text. Never skip workloads lacking telemetry and count them as compliant.

## 14. From Audit Criteria to a Continuous Assurance Program

~~~mermaid
flowchart TD
    A["Risk & security objectives"] --> B["Requirements & scope"]
    B --> C["Audit criteria register"]
    C --> D["Controls & owners"]
    D --> E["Examine / Interview / Test"]
    E --> F["Evidence quality review"]
    F --> G{"Verdict"}
    G -->|Conform| H["Retain evidence, monitor, and reassess"]
    G -->|Nonconform| I["Finding + remediation + retest"]
    G -->|Inconclusive| J["Clarify data gap + re-check"]
    I --> E
    J --> E
    H --> A
~~~

### 14.1. When Must Criteria Be Updated?

- Changes in laws, contracts, policies, or framework/versions.
- Changes in architecture, cloud accounts, clusters, data classification, or trust boundaries.
- New risks, security incidents, or shifted impact levels.
- Discovering a criterion is unmeasurable or evidence is too weak.
- Audit workpapers show inconsistent criterion interpretation across reviewers.
- Changes in control owners, processes, vendors, or telemetry collection.
- Prolonged exceptions, repeat findings, or drift risks.

Changing criteria after seeing a FAIL result solely to legitimize current posture must not be used to close findings. If a requirement genuinely needs adjustment, record the decision, authority, effective date, risk, and **results under the prior criterion**, then apply the new criterion at the appropriate effective time.

### 14.2. Criterion Version Management

Recommended controls:

- Give each criterion a stable ID, semantic/version number, or revision history.
- Record source version, effective date, approval date, and scope changes.
- When thresholds or assessment methods change, document impact on cross-period comparisons.
- Test procedures and evidence results reference the **criterion version** used.
- Do not overwrite historical evaluation records when policies update.
- Maintain reviewer sign-off and store artifacts in access-controlled repositories.

### 14.3. KPIs Supporting Program Management

| Metric | How to Read | Note |
|---|---|---|
| **Criteria coverage** | Share of in-scope risk/control objectives with clear criteria and owners. | Criterion existence does not guarantee effective testing. |
| **Assessment execution coverage** | Share of due criteria fully assessed per defined method. | Do not count Not run as Pass. |
| **Evidence sufficiency rate** | Share of assessments having appropriate and sufficient evidence for a verdict. | Denominator, definitions, and reliability must be disclosed. |
| **Nonconformity trend** | Finding counts by type, severity, period, risk, and recurrence rate. | Low finding counts may reflect weak testing. |
| **Remediation retest rate** | Re-verified findings / findings reported as remediated. | Ticket closure alone does not count as successful retest. |
| **Exception aging** | Overdue exceptions, expiring exceptions, and residual risk. | Requires owner, scope, and review conditions. |
| **Data-quality gap** | Share of criteria inconclusive due to missing sources/population. | Especially critical in cloud and distributed logging environments. |
| **Assessment consistency** | Reviewer disagreements per criterion/decision rule. | Use to refine ambiguous criteria. |

Metrics must drive **prioritized action**, not incentivize auditors to lower quality to boost Pass rates.

## 15. Case Exercise: Imprecise Criteria

**Context:** Company policy states "All critical systems must have strong recoverability and security monitoring." An auditor checks three systems and concludes all pass because backups and dashboards exist. Following an incident, operations cannot decrypt system A's backup, SIEM receives no logs from cluster B, and system C's alerts have no active on-call recipient.

### 15.1. Problem Analysis

1. **Ambiguous requirement source:** fails to define which systems are critical; lacks definitions for recoverability and good monitoring.
2. **Missing measurable criteria:** RTO/RPO, restore test cadence, logging source coverage, detection, routing, and SLAs are undefined.
3. **Insufficient evidence:** backup jobs and dashboards only show partial configs, failing to prove actual recovery or response.
4. **Incomplete population:** failed to reconcile all Critical systems and mandatory telemetry sources.
5. **Overreaching audit conclusion:** "pass" issued without testing decryption, restoration, and alert delivery.
6. **Findings needed at two levels:** actual operational gaps and design gaps in audit criteria/assessment procedures.

### 15.2. Rewriting Three Criteria

**AC-DR-01:** "For all Critical systems per BIA and assessment scope, a restoration exercise must occur within the policy cycle; success is defined by restoring business functionality, verifying data integrity, decryption access, and approved RTO/RPO targets. Untested items cannot be marked passing."

**AC-LOG-01:** "For all Critical audit sources per logging inventory, systems must generate and transmit events to the pipeline per baseline; telemetry health/coverage checks are executed and data gaps recorded."

**AC-DET-01:** "For priority detection use cases, controlled tests must generate alerts with adequate context reaching the designated person/channel within approved time targets; positive, negative, and routing test results are retained."

Cycles and thresholds must draw from active policy, BIA, and risk appetite. If the organization lacks them, report a **control design gap** and require owner approval rather than inventing standards and failing everything.

### 15.3. Post-Fix Verification Matrix

| Test ID | Test Condition | Expected | Evidence |
|---|---|---|---|
| DR-T01 | Restore backup A in an authorized environment using recovery-path keys and permissions. | Decrypt, restore, and verify functional/data integrity per contract; record achieved RTO/RPO. | Restore job, key-access test, app validation, timeline. |
| LOG-T01 | Reconcile inventory with cloud/K8s sources and inspect heartbeats. | All required in-scope sources show valid telemetry or documented gaps. | Asset inventory, source health, and audit records. |
| DET-T01 | Generate controlled detection event within approved scope. | Alert includes actor/target, delivered to right channel within SLA. | Raw event, detection rule version, alert/case timeline. |
| DET-T02 | Benign activity resembling the rule without violating policy. | No false alert per negative test contract. | Fixture/authorized test, test result. |
| GOV-T01 | Inspect sample exceptions by authority and period. | Scope, approval, expiry, compensating controls, and reviews are complete. | Exception register, approvals, test evidence. |

Initial checks may yield **FAIL or INCONCLUSIVE**—a valuable result showing where fixes and missing evidence lie.

## 16. Checklist Before Finalizing an Audit Criterion

- [ ] Criterion has ID, source, version, effective date, and owner.
- [ ] Audit objective and risk/control objective are clearly articulated.
- [ ] Scope includes systems, data, accounts, tenants, environments, and assessment period.
- [ ] Population has a denominator or criteria for building the subject list.
- [ ] Passing conditions describe observable states/behaviors without vague wording.
- [ ] Thresholds, deadlines, frequencies, and measurement methods are locked where needed.
- [ ] Explicit rules handle exceptions, valid variants, and not-applicable cases.
- [ ] Evaluation distinguishes design, implementation, and operating effectiveness.
- [ ] Examine/interview/test methods are chosen based on risk and feasibility.
- [ ] Required evidence list specifies sources, timestamps, versions, and protection.
- [ ] Source completeness is verified before trusting data-derived conclusions.
- [ ] Sampling defines methodology and explicit conclusion limits.
- [ ] Pass/Fail/Inconclusive/Not assessed/Not applicable verdicts are defined.
- [ ] Risk acceptance is recorded separately without converting nonconformity into Pass.
- [ ] Findings connect criteria, condition, evidence, and impact without over-extrapolation.
- [ ] Remediation has owner, deadline, acceptance test, and retest.
- [ ] Evidence is stored with proper access control, provenance preserved, PII/secrets protected.
- [ ] Sufficiently independent reviewer exists and conclusions are reproducible/verifiable.
- [ ] Changes in policy, architecture, threats, or log sources trigger criterion review.
- [ ] Report conclusions apply strictly to the **verified scope, period, method, and data**.

## 17. Self-Assessment Questions

1. How do audit objective, audit criteria, and audit evidence differ? Give an example for cloud access permissions.
2. Why is "SIEM is enabled" insufficient as a criterion for detecting actions that disable audit logging?
3. Can a policy version effective from November directly rule all September events non-compliant? What must be checked?
4. When an auditor finds an unapproved permission change in a risk-based sample, can the error rate be extrapolated to the full population?
5. How do you distinguish a control that is properly designed, implemented, and operating effectively?
6. When raw IAM logs lack actor IDs, why should the event not be assumed compliant or risk-free?
7. Does risk acceptance automatically turn a nonconformity into Pass?
8. Does a SaaS provider's SOC 2 report prove the customer tenant has MFA enabled and permissions properly configured?
9. If two reviewers reach different conclusions using the same evidence, which elements of the criterion and test procedure should be revisited?
10. Draft a criterion with ID, source/version, population, period, condition, evidence, method, and verdict for a backup recovery or detection engineering objective of your choice.

**Core takeaway:** **Audit criteria are established, verifiable benchmarks**, not tool names or assessor impressions. In security assurance, a criterion delivers value when it connects **risks and requirements to real controls, appropriate tests, trustworthy evidence, transparent decision rules, and remediation loops**. Only then do audits support continuous security improvement rather than producing a checked-off box list.
