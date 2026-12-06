# Linking Every Criterion to Evidence and Accountable Owners

An Operational Readiness Review (ORR) can have dozens of criteria: ownership, SLIs/SLOs, capacity, alerts, runbooks, backup/restore, security, incident response, and release readiness. If each criterion only has a "completed" checkbox, reviewers cannot tell what data the conclusion relies on, whether the data belongs to the production service, who verified it, and who is accountable when evidence is missing or stale. Even a folder full of dashboards, screenshots, and tickets does not form an auditable record without clear links between requirements, results, and owners.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, documentation and evidence form the basis for deciding whether a service is capable of safe operation. This lesson shows how to translate requirements into verifiable criteria, link criteria to risks and verification methods, build an evidence register, assign producer/owner/reviewer/approver roles, evaluate evidence quality and freshness, protect integrity and access, handle gaps/exceptions, and compile the ORR package. The goal is for every conclusion to trace back to specific evidence and an accountable person while remaining maintainable as the service evolves.

## 1. Why Link Criteria, Evidence, and Owners?

A criterion states what condition must be met. Evidence shows how that condition was checked and what the result was. The owner is accountable for ensuring the criterion and evidence remain accurate for the service within their scope. These three elements must be linked directly.

For example, the criterion "database can be restored within the committed RTO" is not proven solely by a policy stating backups run daily. It requires appropriate backup evidence, a restore exercise in a representative environment, actual duration, integrity check results, and confirmation from an accountable person. If the evidence only covers staging or predates the current production architecture, the criterion remains unproven.

Clear linkage helps:

- Reviewers know exactly what to inspect to evaluate a criterion.
- Owners know which evidence must be maintained and when it needs updating.
- Teams detect early when a criterion lacks testing or sufficient evidence.
- Avoid using one generic artifact to mark pass across different conditions.
- Track service changes and know which conclusions need re-evaluation.
- Reduce search time during ORR, audits, incident reviews, and handovers.
- Separate verified results from assumptions, plans, or promises.

### 1.1. Three Questions to Answer for Each Criterion

1. **What condition must be true?** Write a specific criterion, including scope and thresholds where needed.
2. **What evidence proves it?** Specify the source, verification method, timestamp, and expected outcome.
3. **Who is accountable?** Designate the owner, collector, reviewer, and approver per the authority matrix.

If any of these three answers is missing, the criterion is not ready for an ORR conclusion.

### 1.2. Distinguishing Documentation, Evidence, and Assertions

| Element | Role | Example |
|---|---|---|
| Requirement | What the organization or service must satisfy. | Database must be recoverable within the approved RTO. |
| Criterion | Testable condition to confirm the requirement. | Restore test finishes within RTO and data integrity checks pass. |
| Method/test | How results are collected and evaluated. | Execute restore from a production-equivalent backup into an isolated environment. |
| Evidence | Artifact or record documenting actual results. | Restore report, timestamps, integrity result, and run ID. |
| Assertion | Statement or claim by a person or team. | "The database team confirms restore works." |
| Decision | Authorized conclusion based on evidence and risk. | Criterion passes; accepted by service owner and ORR approver. |

An assertion can be part of evidence if recorded with source and confirmer, but it should not replace test results when direct verification is possible. A test plan or runbook describes how to perform work; it does not prove the test ran successfully.

## 2. Building a Traceability Chain from Requirement to Decision

Every criterion should sit in a traceable chain. This chain exposes requirements without criteria, criteria without tests, tests that produce no evidence, or evidence without a reviewer.

```mermaid
flowchart TD
    A[Requirement / Policy] --> B[Risk and service scope]
    B --> C[Acceptance criterion with ID]
    C --> D[Verification method / Test]
    D --> E[Evidence artifact / Record]
    E --> F[Owner and reviewer confirmation]
    F --> G[ORR decision]
    G --> H[Gap / Exception / Action]
    H --> I[Retest and update evidence]
    I --> E
```

### 2.1. Requirement

Requirements can come from:

- Business impact analysis and critical user journeys.
- Service policies, security baselines, and architecture standards.
- SLIs/SLOs, RTO/RPO, and capacity objectives.
- Contracts, regulatory obligations, or vendor requirements.
- Incidents/postmortems and risk registers.
- Change/release policies and support models.
- Operational Readiness Review checklists.

Record the source, version, applicable scope, and owner of the requirement. Do not copy requirements into a checklist while stripping their links to the originating policy or decision.

### 2.2. Risk and Scope

Explain why the requirement matters for the service. Specify the affected components, regions, tenants, data flows, user journeys, or operations. Scope tells reviewers what the evidence must cover.

### 2.3. Acceptance Criterion

Write conditions that can be observed, measured, or tested. Avoid vague phrases like "good monitoring", "sufficient backup", "security is fine", or "has runbook". A good criterion states the target state, subject, conditions, and acceptable evidence.

Example:

- Unclear: "Alerts exist for important APIs."
- Clearer: "Critical journeys have alerts aligned with approved SLIs; alerts route to primary on-call, include runbook links, and notification delivery has been tested in an approved environment."

### 2.4. Verification Method

Specify how to check: inspection, demonstration, test, query, sampling, review, or confirmation from an authorized owner. Note the environment, dataset, timing, expected result, and pass/fail conditions.

### 2.5. Evidence and Decision

Evidence must point to specific artifacts and record results. Reviewers evaluate evidence against criteria; approvers make decisions per the authority matrix. If gaps exist, the decision must record status, risk, owner, deadline, and retest conditions.

## 3. Writing Verifiable Criteria

Good criteria must be specific enough for two independent reviewers to interpret and evaluate them nearly identically.

### 3.1. Criterion Structure

A practical structure:

> For **subject/scope**, under **test conditions**, the system must **reach state/threshold**; the result is proven by **evidence type** and confirmed by **authorized role**.

Examples:

| Topic | Vague Criterion | Verifiable Criterion |
|---|---|---|
| Ownership | Has owner. | Each critical component has a service/technical owner, backup contact, and escalation path confirmed in the service catalog. |
| SLO | Has SLO. | Critical user journeys have SLI definitions, SLO targets, measurement windows, dashboards, and owner review. |
| Alert | Alerts work. | Critical alerts have been tested end-to-end, reach the active rotation, and open the linked runbook. |
| Capacity | Enough capacity. | Load test at the approved profile meets throughput/latency targets with headroom per capacity policy. |
| Backup | Has backup. | Backups are within retention scope and the latest restore exercise meets RTO/RPO with integrity checks. |
| Security | Security reviewed. | Threat/risk findings have dispositions; critical findings are closed or have valid exceptions. |
| Runbook | Has runbook. | An on-call engineer other than the author executes the procedure in a rehearsal and achieves expected results. |

### 3.2. Assigning Unique IDs

Each criterion needs a stable ID to link tickets, evidence, and decisions. For example:

- `OWN-01`: ownership and escalation.
- `SLO-02`: SLI/SLO definition.
- `OBS-03`: alert routing and runbooks.
- `CAP-04`: capacity testing.
- `REC-05`: backup/restore validation.
- `SEC-06`: security findings.

Do not reuse an ID for a different criterion after it has evidence or audit history. If content changes significantly, create a new version or ID according to document management rules.

### 3.3. Classifying Criticality

You can use levels such as:

- **Blocking/Critical:** if unmet, go-live or the corresponding operation cannot proceed.
- **High:** must be completed by a defined milestone or have a clearly approved exception.
- **Medium:** can be tracked with an action plan if it does not push risk beyond tolerance.
- **Informational:** recorded for reference or improvement.

Classification must follow organizational policy and risk appetite. Do not arbitrarily downgrade critical items just to satisfy go-live conditions.

### 3.4. Quantitative and Qualitative Criteria

Quantitative criteria should state units, sources, measurement windows, percentiles/aggregations, thresholds, and conditions for sufficient sample reliability. Qualitative criteria need a rubric or review questions to avoid subjective judgment.

For instance, a capacity criterion must specify request profile, concurrency, data size, duration, environment, latency percentile, and saturation limits. A throughput number without a test profile is insufficient for comparison.

### 3.5. Avoiding Unverifiable Criteria

Words like "adequate", "good", "strong", "ready", and "appropriate" must be clarified with concrete conditions. If a requirement cannot be measured directly, specify the review method, a qualified reviewer, and evidence showing that mandatory questions have been addressed.

## 4. Choosing Appropriate Evidence Types

Evidence must fit the condition being proven. A screenshot can prove a dashboard UI exists, but not necessarily that an alert is delivered to the on-call responder. A policy can prove a process is defined, but not that responders have practiced it.

| Evidence Type | Used to Prove | Examples |
|---|---|---|
| Configuration/state | Configuration or state has been applied. | Alert rules, IAM policies, retention configs, replica counts. |
| Test result | Actual behavior under test conditions. | Load tests, restore tests, synthetic journeys, failover exercises. |
| Operational record | An operational activity occurred. | Incident timelines, maintenance logs, on-call handovers. |
| Monitoring data | Measured state over a time period. | SLI dashboards, capacity trends, queue age. |
| Document/runbook | Process, design, or responsibilities are described. | Service overview, runbook, escalation matrix. |
| Approval/decision | Decision was made under proper authority. | Change approval, risk acceptance, ORR sign-off. |
| Inventory/manifest | Objects and versions in scope. | Asset inventory, deployment manifest, SBOM. |
| External/vendor record | Confirmation from a third party. | Vendor case, support policy, maintenance notice. |
| Interview/walkthrough | Practitioners understand and can explain the process. | On-call walkthrough with reviewer and recorded outcome. |

### 4.1. Using Multiple Evidence Items When One Artifact Is Insufficient

One criterion may require multiple evidence types. For example, backup readiness may need a backup policy, job history, restore test, integrity results, and RTO measurements. Each artifact proves one part; reviewers must check the linkage across them.

### 4.2. Distinguishing Direct and Indirect Evidence

Direct evidence records the result of testing the criterion. Indirect evidence provides context or supports the conclusion. For example, a runbook is indirect evidence of on-call handling capability; a rehearsal record is more direct evidence that responders can execute it.

### 4.3. Do Not Substitute Commitments for Evidence

"Will complete before go-live", "vendor promised", "team checked", or "no issues" are assertions that require clarification. If no artifact exists yet, record the status as `pending` or `not_verified`; do not mark `pass`.

## 5. Evaluating Evidence Quality

An existing artifact can still be unreliable. Reviewers must check whether evidence is relevant, complete, authentic, intact, fresh, and traceable.

### 5.1. Quality Attributes

| Attribute | Verification Question |
|---|---|
| Relevance | Does the artifact directly support the criterion being assessed? |
| Scope | Does it match the right service, environment, region, tenant, version, and component? |
| Completeness | Are all steps, results, samples, exceptions, and limitations included? |
| Authenticity | Is the source trustworthy and can the creating person/system be identified? |
| Integrity | Has the artifact been modified or lost content after creation? |
| Timeliness | Is the evidence fresh relative to current state and requirements? |
| Reproducibility | Can the method or query be repeated to verify results? |
| Traceability | Does it have an ID, timestamp, source, and link to the criterion/decision? |
| Readability | Can reviewers understand the artifact and result without private explanation from the creator? |
| Independence | Is the reviewer sufficiently independent from the executor to spot errors? |

### 5.2. Verifying Source and Provenance

Record the evidence provenance: generating system, query/report, actor or workload identity, workflow/test version, timestamp/timezone, environment, and collection method. If evidence is exported or screenshotted, retain a reference to the original source wherever possible.

### 5.3. Integrity

For critical artifacts, use storage with access control, version history, and auditing. Checksums/hashes can be stored to detect modifications after collection. A hash only proves content has not changed since the digest was stored; it does not prove the original data was accurate or the source trustworthy.

### 5.4. Freshness and Validity Periods

Evidence needs `captured_at` and, where appropriate, `valid_until` or a freshness policy. There is no single expiration period for all evidence types.

| Evidence Type | Factors Determining Freshness |
|---|---|
| Ownership/contact | Staffing changes, rotation changes, team changes, or escalation path updates. |
| SLI/SLO/dashboard | Changes to metric definitions, traffic profiles, instrumentation, or targets. |
| Capacity/load test | Changes to code, topology, instance sizes, data volumes, or traffic forecasts. |
| Backup/restore | Changes to databases, retention, encryption keys, backup pipelines, or RPO/RTO. |
| Security review | Changes to attack surface, dependencies, privileges, threats, or policies. |
| Vendor support | Changes to contracts, product editions, versions, or lifecycle notices. |
| Runbook/rehearsal | Changes to procedures, tools, permissions, or architecture. |

Evidence that is stale relative to recent changes must be re-evaluated. Do not rely solely on dates; a newly created artifact can still have the wrong scope or use an unrepresentative test profile.

### 5.5. Deficient Evidence

Classify the reason:

- `missing`: no artifact yet.
- `stale`: past expiration or no longer reflects current configuration.
- `wrong_scope`: wrong service/environment/region/version.
- `incomplete`: missing results, samples, or key sections.
- `unverified_source`: cannot verify origin.
- `integrity_failed`: hash/version/audit indicates content is untrustworthy.
- `ambiguous`: unable to determine status or conclusion.

Each state requires an action, owner, and due date. Do not automatically mark `pass` just because a file link exists.

## 6. Assigning Accountable Owners

One criterion can involve multiple roles. Distinguish ultimate accountability from artifact creation and artifact evaluation.

### 6.1. Roles

| Role | Responsibility |
|---|---|
| Criterion owner | Ensures the criterion is clear, properly scoped, and maintained. |
| Evidence producer | Executes tests/inspections and creates artifacts. |
| Evidence custodian | Manages storage location, access rights, versioning, and retention. |
| Reviewer | Evaluates relevance, scope, completeness, freshness, and results. |
| Approver/decision owner | Accepts results, risks, or exceptions within authority. |
| Service owner | Accountable for overall service readiness. |
| ORR coordinator | Tracks coverage, gaps, deadlines, and compiles the review package. |

One person may hold multiple roles on low-risk criteria if policy permits. For critical criteria or risk acceptance decisions, separate producer and approver to reduce conflicts of interest.

### 6.2. Owners Must Be Specific

Avoid listing the owner as "DevOps", "Platform", or "Team" without an accountable group and contact path. Records should include:

- Accountable role/team.
- Primary contact or actionable queue.
- Backup/escalation contact.
- Service/component scope.
- Responsibility for maintaining evidence.
- Response or review SLA if defined by policy.

It is unnecessary to put sensitive personal data into ORR records. Use team aliases, service catalog references, or managed contact groups.

### 6.3. RACI for the Evidence Lifecycle

| Activity | Criterion Owner | Producer | Reviewer | Approver | ORR Coordinator |
|---|---|---|---|---|---|
| Write criterion | A/R | C | C | I | C |
| Design test | A | R | C | I | I |
| Collect evidence | A | R | I | I | I |
| Store and protect artifact | A | R | C | I | I |
| Review quality | C | C | A/R | I | I |
| Accept exception | C | I | C | A/R | I |
| Compile ORR | C | I | C | A | R |
| Track gaps | A/R | C | C | I | R |

RACI must be adapted to actual governance. Do not assign A to multiple roles if policy requires a single accountable owner.

### 6.4. Post-ORR Maintenance Ownership

Evidence does not serve only the review day. Every criterion needs an owner to maintain it when releases, dependencies, staffing, SLOs, or security postures change. Explicitly document which events require refreshing the evidence.

## 7. Designing the Evidence Register

An evidence register is a catalog linking criteria to artifacts and responsibilities. It can be implemented in a ticketing system, controlled spreadsheet, service catalog, or evidence management platform. The tool matters less than a consistent schema and operating discipline.

### 7.1. Minimum Fields

| Field | Content |
|---|---|
| Criterion ID | Stable ID of the criterion. |
| Requirement/risk reference | Source requirement and related risk. |
| Criterion statement | Condition to be met. |
| Criticality | Blocking, high, medium, or informational per policy. |
| Verification method | Test, inspection, demonstration, query, or review. |
| Evidence ID | ID of the artifact/record. |
| Evidence link/location | Access-controlled storage location. |
| Evidence type/source | Artifact type and generating system. |
| Scope | Service, environment, region, tenant, version/component. |
| Captured at / valid until | Collection timestamp and expiration if applicable. |
| Producer | Person/team creating the evidence. |
| Criterion owner | Person/team maintaining the criterion. |
| Reviewer | Person evaluating quality and results. |
| Result/status | Pass, fail, partial, pending, not applicable, or exception. |
| Finding/action | Gap, owner, due date, and retest. |
| Decision reference | Related ORR decision or risk acceptance. |

### 7.2. One Criterion Can Require Multiple Evidence Items

Allow linking multiple evidence IDs to one criterion, and one evidence item can support multiple criteria if scope and content genuinely apply. When shared, specify which part of the artifact supports each criterion. Do not mark multiple items pass simply because they all point to one general dashboard.

### 7.3. An Evidence Item Does Not Decide Status on Its Own

The evidence register must distinguish:

- Artifact has been collected.
- Artifact has been inspected by a reviewer.
- Criterion is met.
- Exception has been approved.
- ORR has issued an overall decision.

These statuses cannot substitute for each other. An existing link does not mean valid evidence; valid evidence does not necessarily prove the entire criterion; a met criterion does not automatically mean ORR is a go.

### 7.4. Example Traceability Matrix

| Criterion | Verification | Evidence | Owner | Reviewer | Example Status |
|---|---|---|---|---|---|
| OWN-01: ownership | Check service catalog and escalation test. | Owner record + test notification. | Service owner | Operations lead | Pass |
| SLO-02: SLO | Review definition and query dashboard. | SLI/SLO spec + dashboard query. | SRE owner | SLO reviewer | Pass |
| OBS-03: alert | Trigger test alert in approved scope. | Alert event + page acknowledgement. | Observability owner | On-call lead | Pending |
| CAP-04: capacity | Load test per approved profile. | Test report + resource metrics. | Platform owner | Performance reviewer | Pass |
| REC-05: restore | Restore exercise and integrity check. | Restore report + timing. | Data owner | Recovery reviewer | Fail |

Statuses in the table are examples. In real records, specific evidence IDs and records must be linked.

## 8. Managing Storage Location, Access Control, and Integrity

Evidence often contains architecture details, logs, configurations, operational data, or security findings. Protect artifacts throughout their lifecycle, from creation to archiving or end of retention.

### 8.1. Choosing an Evidence Repository

The repository should support:

- Role/team- and service-scoped access control.
- Version history or immutable records for auditable evidence.
- Audit logs for read/write/share/delete.
- Search by criterion ID, evidence ID, service, and date.
- Stable links or references accessible during ORR.
- Backup and retention policies.
- Controlled export for audits or reviews.
- Data classification and sharing restrictions.

Do not leave critical evidence solely on personal machines, private chats, or unbacked temporary folders.

### 8.2. Least Privilege

- Producers can write to the evidence area within their assigned scope.
- Reviewers have read access to artifacts needing review.
- Approvers have permission to view the decision package and related evidence.
- Only custodians/administrators may change retention or sharing permissions per policy.
- External vendors receive only approved and masked evidence portions.

### 8.3. Protecting Sensitive Data

Before placing logs, traces, screenshots, or exports into an ORR:

- Mask tokens, passwords, secrets, private keys, and session identifiers.
- Remove unnecessary personal data or customer payloads.
- Restrict account, tenant, IP, or topology details per classification.
- Use secure references instead of attaching secrets.
- Check screenshots to ensure tabs, notifications, or other data are not inadvertently exposed.
- Clearly note if evidence was redacted and who performed it.

Redaction must not strip information needed to verify the criterion. If a critical field must be masked, provide a way for authorized reviewers to inspect the original.

### 8.4. Versioning and Immutable Evidence

For evidence requiring history, create a new version instead of silently overwriting. Store hashes or immutable timestamps where appropriate. If an artifact must be updated due to a retest, keep both old and new versions along with the reason for change.

### 8.5. Retention and Disposal

Retention must comply with policy, contracts, legal rules, and audit requirements. Upon expiration, disposal must be controlled and logged; do not delete evidence linked to open incidents, legal holds, or active audits.

## 9. Managing Freshness and Evidence Update Triggers

Evidence proves state only within its recorded scope and point in time. One change can invalidate multiple criteria simultaneously.

### 9.1. Refresh Triggers

- New release or production configuration change.
- Changes to topology, region, network, or dependencies.
- Changes to SLIs/SLOs, traffic profiles, or capacity assumptions.
- Changes to database schema, retention, backup, or encryption keys.
- Changes to owners, on-call rotations, or support contracts.
- Changes to security policy, identity, privileges, or threat models.
- Major incidents or postmortems with related findings.
- Vendor maintenance, deprecation, EOL/EOS, or API version changes.
- Runbook/alert/automation changes.
- Evidence exceeding its defined freshness window.

### 9.2. Impact Analysis When Evidence Goes Stale

Not all evidence needs refreshing after every release. Identify which assumptions, scopes, or test results are affected by a change. Record the mapping between changes and criteria/evidence needing re-review.

### 9.3. Freshness Policy

A freshness policy should specify:

- Evidence type and criticality.
- Maximum age or refresh triggers.
- Person/team determining whether evidence remains valid.
- Handling when overdue.
- Whether a retest is required or only a change review.
- How history is stored and linked to new versions.

Do not arbitrarily impose a single cycle like 30 or 90 days across all artifact types. Cadence must follow volatility, risk, and policy.

## 10. Reviewing Evidence and Concluding Criteria

Reviewers need to conduct a structured evaluation rather than glancing at a link and clicking approve.

### 10.1. Review Checklist

1. Is the criterion clear, on the right version, and properly scoped?
2. Does the evidence match the service/environment/region/tenant/component?
3. Are the source and creator identifiable?
4. Is the collection method appropriate for the criterion?
5. Are samples, results, timestamps, and limitations complete?
6. Is the evidence fresh and reflective of current configuration?
7. Do results meet thresholds/expected behavior?
8. Are there hidden exceptions, skipped steps, or failures?
9. Is an independent review or retest needed?
10. Are the conclusion, reviewer, and timestamp recorded?

### 10.2. Criterion Statuses

| Status | Meaning |
|---|---|
| `not_started` | Verification not yet started. |
| `in_progress` | Collecting or running tests. |
| `pending_review` | Evidence available, awaiting reviewer. |
| `pass` | Evidence is suitable and criterion is met. |
| `fail` | Test/evidence shows criterion is not met. |
| `partial` | Part of scope passes; another part fails or is untested. |
| `not_applicable` | Justified basis shows criterion does not apply, accepted by reviewer. |
| `exception` | Unmet or unproven, but risk is accepted for a limited time under proper authority. |
| `stale` | Evidence is no longer fresh enough to support a conclusion. |

Do not use `not_applicable` to hide missing evidence. N/A rationale must state scope, basis, and reviewer. `exception` is not equivalent to `pass`.

### 10.3. Reviewer Comments

Comments should state:

- Evidence IDs inspected.
- Verified scope and timestamp.
- Conditions met/unmet.
- Limitations or assumptions.
- Findings/actions to resolve.
- Reviewer role/team and timestamp.

### 10.4. Retest and Closure

When a criterion fails, create an action with an owner and due date. After fixing, collect new evidence, link it to the prior finding, and request a retest. Do not overwrite the old result to pass and erase history.

## 11. Handling Gaps, Exceptions, and Risk Acceptance

Not every gap can be resolved before the same milestone, but every gap must be visible and decided under proper authority.

### 11.1. Finding Record

Record:

- Finding ID and related criterion.
- Description of the gap, existing evidence, and missing parts.
- Risk/impact if unaddressed.
- Criticality and priority.
- Owner, due date, and milestones.
- Temporary controls or mitigations.
- Retest method and required evidence.
- Status, escalation, and decision reference.

### 11.2. Risk Acceptance

Risk acceptance must describe residual risk, justification for acceptance, scope, duration, compensating controls, and approver. The approver must hold authority per policy. Acceptance does not make a technical criterion pass; it records that the organization accepts the risk within defined bounds.

### 11.3. Exception Conditions

- Specific justification, not merely "ran out of time".
- Does not violate legal prohibitions or non-waivable policies.
- Accountable owner and properly authorized approver.
- Expiry, review date, and revocation triggers.
- Verified compensating controls.
- Remediation plan and evidence needed to close the exception.

### 11.4. Blockers and No-Go

Issues involving data integrity, security exposure, control permissions, critical recovery, or incident response capability may be blockers per policy. Without sufficiently reliable evidence, do not assume a criterion passes. The ORR decision owner must record a clear go/no-go or explicit conditions.

## 12. Compiling the Package for Operational Readiness Review

The ORR package should allow reviewers to assess quickly while still accessing details. It should provide a summary and links to the underlying registers/evidence.

### 12.1. Components of an ORR Package

- Service overview, architecture, and critical user journeys.
- Reviewed scope, release/version, and environment.
- Criteria register and requirement/risk traceability.
- Evidence register with owner, producer, reviewer, and status.
- SLIs/SLOs, dashboards, alert routing, and on-call readiness.
- Capacity/performance, backup/restore, and continuity evidence.
- Security, access, vendor dependencies, and change readiness.
- Incident response, runbooks, escalation, and communication.
- Open findings, exceptions, residual risks, and action plans.
- Decision log, approver, and go-live/hold conditions.

### 12.2. Coverage Summary

Summarize criterion counts by status, criticality, and owner. Call out separately:

- Unmet blocking criteria.
- Missing/stale/wrong-scope evidence.
- Expiring exceptions.
- Overdue findings.
- Criteria lacking a reviewer.
- Criteria requiring retest after changes.

Do not report only "95% complete" if the remaining 5% contains critical blockers. Coverage must be read alongside criticality and risk.

### 12.3. Decision Record

Clearly state:

- Decision: go, no-go, conditional go, or defer per policy.
- Service/release/environment and effective timing.
- Passing, failing, partial, and excepted criteria.
- Accepted risks and authority.
- Conditions required before go-live or post go-live.
- Owners, due dates, monitoring, and rollback/stop conditions.
- Attendees, approvers, and timestamps.

### 12.4. Conditional Go

Conditional go is appropriate only when policy allows and remaining conditions are not non-waivable blockers. Conditions must be specific, with owners, deadlines, guardrails, and consequences if incomplete. Do not use conditional go to defer making risk decisions.

## 13. End-to-End Example: Evidence for Backup and Restore Readiness

An order-processing service must prove it can recover data within approved RTO/RPO targets.

### 13.1. Requirement and Criterion

- Requirement: order data can be recovered after a database outage.
- Risk: data loss or downtime exceeding tolerance.
- Criterion `REC-05`: restore from production-equivalent backup completes within RTO, meets RPO, and passes defined integrity checks.
- Method: restore exercise in an isolated environment, timing measurement, and invariant reconciliation.

### 13.2. Evidence to Link

| Evidence ID | Artifact | Role in Conclusion |
|---|---|---|
| `EV-REC-001` | Backup policy and retention configuration. | Proves policy and scope are defined. |
| `EV-REC-002` | Backup catalog/job record. | Proves a specific backup was created. |
| `EV-REC-003` | Restore exercise log and timestamps. | Proves the actual restore procedure ran. |
| `EV-REC-004` | Integrity/reconciliation report. | Proves restored data satisfies invariants. |
| `EV-REC-005` | Reviewer sign-off. | Records conclusion and limitations. |

### 13.3. Owner and Reviewer

The data platform team produces backup/restore evidence; the database owner owns the criterion; the recovery reviewer evaluates results and scope; the service owner confirms business impact; the ORR approver makes the overall decision.

### 13.4. When a Test Fails

If restore exceeds RTO or integrity checks fail, the criterion is `fail`. The team creates a finding, identifies root cause, owner, and retest date. Do not use backup job success as a substitute for a restore test. If policy permits an exception, record residual risk and compensating controls; an exception does not turn the criterion into pass.

## 14. Example Evidence Matrix for Operational Readiness

| Domain | Criterion | Sample Evidence | Primary Owner |
|---|---|---|---|
| Ownership | Has owner and escalation path. | Service catalog, RACI, contact test. | Service owner |
| SLI/SLO | Critical journeys have measurable SLIs/SLOs. | SLO spec, queries, dashboards. | SRE/service owner |
| Observability | Alerts reach the right people and have runbooks. | Alert test, routing record, runbook. | Observability owner |
| Capacity | Sufficient capacity and headroom. | Load tests, capacity model, forecast. | Platform owner |
| Resilience | Dependency failures are handled cleanly. | Failover/game day reports. | Reliability owner |
| Backup/restore | Restore meets RTO/RPO and integrity. | Backup records, restore reports. | Data owner |
| Security | Access and findings are addressed. | IAM reviews, scans, threat/risk dispositions. | Security owner |
| Change/release | Has rollout and recovery plan. | Change approvals, canary metrics. | Release owner |
| Incident response | On-call practiced and knows escalation. | Training records, simulation reports. | Operations/on-call lead |
| Continuity | Degraded modes/manual workarounds are safe. | Mode specs, rehearsals, reconciliation. | Service/business owner |
| Vendor | Dependencies remain supported and notices tracked. | Vendor inventory, lifecycle register. | Vendor relationship owner |
| Documentation | Docs have owners, versions, and freshness. | Document register, review history. | Documentation owner |

This is a starting matrix. Service owners must select criteria based on actual architecture, business impact, and policy; not every service has the same scope or the same evidence.

## 15. Data Models and How to Organize Records

### 15.1. Sample Criterion Record

```yaml
criterion:
  id: REC-05
  title: Restore meets approved RTO/RPO and integrity objective
  requirement_ref: POLICY-DATA-RECOVERY-02
  risk_ref: RISK-DATA-LOSS-01
  scope:
    service: order-service
    environment: production-equivalent
    component: orders-database
  criticality: blocking
  statement: >-
    A restore exercise using an approved recovery point completes within
    the approved RTO/RPO and passes the defined integrity checks.
  verification:
    method: restore_exercise
    expected_result: pass
  ownership:
    criterion_owner: data-platform-owner
    producer: database-operations
    reviewer: recovery-reviewer
    approver: service-owner
  evidence_ids:
    - EV-REC-001
    - EV-REC-002
    - EV-REC-003
    - EV-REC-004
  status: pending_review
```

### 15.2. Sample Evidence Record

```yaml
evidence:
  id: EV-REC-003
  title: Order database restore exercise
  type: test_result
  source:
    system: recovery-test-platform
    run_id: RESTORE-2026-1201-014
    workflow_version: "3.2.1"
  scope:
    service: order-service
    environment: recovery-test
    database_version: "approved-version"
    recovery_point: "2026-12-01T08:00:00Z"
  captured_at: "2026-12-01T10:30:00Z"
  valid_until: null
  producer: database-operations
  artifact_ref: evidence-store/EV-REC-003
  integrity:
    checksum: "sha256:<digest-reference>"
    versioned: true
  result:
    status: pass
    measured_rto: "42m"
    measured_rpo: "5m"
    integrity_check: pass
  reviewer:
    role: recovery-reviewer
    status: approved
    reviewed_at: "2026-12-01T11:00:00Z"
```

This is an illustrative structure. Timestamps, versions, thresholds, checksums, and results must come from actual tests. Do not use placeholders or sample data as production evidence.

### 15.3. Sample Finding/Action Record

```yaml
finding:
  id: FIND-REC-012
  criterion_id: REC-05
  severity: high
  description: Restore exercise exceeded the approved RTO.
  evidence_refs:
    - EV-REC-003
  risk: Recovery may exceed business downtime tolerance.
  owner: database-operations
  due_date: "2026-12-15"
  mitigation: retain an approved alternate recovery path
  retest:
    method: repeat_restore_exercise
    required_evidence:
      - restore_timing
      - integrity_report
  status: open
```

### 15.4. Folder or Repository Organization

A reference layout:

```text
service-readiness/
  service-overview/
  criteria/
    criteria-register.yml
  evidence/
    ownership/
    slo-observability/
    capacity/
    recovery/
    security/
    incident-response/
  findings/
  exceptions/
  decisions/
  orr-summary/
```

Actual paths should follow organizational repositories and access policies. Use stable IDs for linking rather than relying on mutable file names.

## 16. Change Management and Decision History

An ORR is a point-in-time conclusion for a specific release/scope. When the service changes, you must know which parts of the record remain valid and which require re-review.

### 16.1. Versioning Criteria and Evidence

- Record the version or revision of the criterion set.
- Keep change history and approvers.
- Do not overwrite old artifacts to reflect new results.
- Link new evidence to test runs and change references.
- Record which criteria are affected by a change.

### 16.2. Decision Log

The decision log should retain:

- Decision ID, date/time, and scope.
- Question or options considered.
- Related evidence and findings.
- Alternatives and trade-offs.
- Risk/residual risk.
- Proposer, reviewer, and approver.
- Outcome and attached conditions.
- Re-review date or expiry.

### 16.3. Re-Review Triggers

Re-review on major releases, changes to architecture, region, dependencies, data flows, SLOs, security controls, ownership, major incidents, or expiration of critical evidence. You can re-review only affected criteria if traceability is strong enough.

## 17. Conducting Evidence-Based ORR Sessions

### 17.1. Before the Review

- Lock scope, release, environment, and decision deadline.
- Send the criteria register and coverage summary in advance.
- Ensure reviewers have access to evidence.
- Flag missing/stale/failed/exception items.
- Assign domain presenters and a decision scribe.
- Prepare questions for blockers and risk acceptances.

### 17.2. During the Review

1. Confirm scope and changes since the prior review.
2. Review blocking/critical criteria first.
3. Inspect representative evidence and check source/scope/freshness.
4. Ask owners to explain limitations, assumptions, and exceptions.
5. Record findings, actions, approvers, and deadlines.
6. Issue a policy-compliant decision; avoid vague conclusions.

### 17.3. After the Review

- Publish the decision record and action register.
- Assign owners and due dates for findings.
- Update criterion/evidence statuses.
- Track pre-go-live or post-go-live conditions.
- Schedule retests/reviews as needed.
- Archive the package per retention policy.

### 17.4. Evidence Sampling

Reviewers may sample evidence to verify process reliability, but sampling does not replace inspecting all critical items if policy requires it. Document the sample method, sample size, population, and limitations. Do not extrapolate from a few samples to an entire scope without justification.

## 18. Common Mistakes

**Tick-box checklists only.** No artifacts or owners, leaving reviewers unable to trace. Link each criterion to an evidence ID and responsibility.

**Using one generic link for multiple criteria.** Unclear which part proves what. Specify exact sections, queries, run IDs, or results.

**Using plans instead of results.** A test plan does not prove a test ran. Record `pending` until results exist.

**Evidence from the wrong environment or version.** Old staging data does not prove current production. Record full scope and reconcile deployments.

**Stale evidence.** Architecture or ownership changed while records retain old conclusions. Set freshness policies and re-review triggers.

**Owner listed only as a generic team name.** Nobody picks up actions or maintains artifacts. Assign specific roles/teams and contact paths.

**Producers self-approving everything.** Lacks an independent perspective on critical criteria. Separate reviewers/approvers according to risk.

**Screenshots without provenance.** Impossible to determine timestamp, environment, or query. Keep source references and metadata.

**Treating a hash as proof of data accuracy.** Hashes only support post-creation integrity checks. Source and content must still be verified.

**Recording exceptions as pass.** Residual risk gets hidden. Keep exception status and record authority/expiry.

**Coverage percentages masking blockers.** High percentages do not reflect criticality. Report by criticality and status.

**Not updating after changes.** The ORR package becomes invalid when the service changes. Link changes to criteria needing re-review.

## 19. Acceptance Criteria for Evidence Traceability

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| DOC-TRACE-01 | Requirements and risks have sources, owners, and scopes. | Requirement/risk register. |
| DOC-CRIT-02 | Each criterion has a stable ID, statement, and criticality. | Criteria register/version. |
| DOC-METHOD-03 | Criteria have verification methods and expected results. | Test/inspection plan. |
| DOC-LINK-04 | Each criterion links to evidence IDs or clearly records a gap. | Evidence traceability matrix. |
| DOC-SCOPE-05 | Evidence has appropriate service/environment/region/version scope. | Evidence metadata and source. |
| DOC-QUAL-06 | Evidence is reviewed for relevance, completeness, authenticity, integrity, and freshness. | Reviewer checklist/approval. |
| DOC-OWNER-07 | Criterion owner, producer, reviewer, and approver are assigned. | Ownership/RACI record. |
| DOC-ACCESS-08 | Repository has access controls, auditing, and retention. | Repository policy/access review. |
| DOC-PRIV-09 | Secrets and sensitive data are protected/masked. | Redaction review/security check. |
| DOC-GAP-10 | Findings/exceptions have risks, owners, due dates, and expiries. | Finding/exception register. |
| DOC-DEC-11 | ORR decision has evidence references and authority. | Decision log/sign-off. |
| DOC-CHANGE-12 | Change/review triggers update related evidence. | Change-to-criterion mapping. |
| DOC-ORR-13 | ORR package contains coverage, blockers, and residual risk summary. | ORR summary/package. |

Mark as passed only when reviewers can verify actual links and required metadata. A broken link, wrong scope, or missing owner does not meet traceability criteria.

## 20. Pre-ORR Checklist

- [ ] Requirements, policies, and risks have clear reference sources.
- [ ] Each criterion has an ID, statement, scope, and criticality.
- [ ] Criteria are testable, with expected results and thresholds where needed.
- [ ] Verification methods fit the conditions being proven.
- [ ] Evidence IDs link directly to criteria.
- [ ] Artifacts include source, timestamp/timezone, environment, and version.
- [ ] Evidence is assessed for relevance, completeness, authenticity, and integrity.
- [ ] Freshness policies and update triggers are defined.
- [ ] Criterion owner, producer, custodian, reviewer, and approver are clear.
- [ ] Repository has access control, versioning/auditing, and retention.
- [ ] Secrets and personal/customer data are masked or protected.
- [ ] Findings and exceptions have risks, owners, due dates, expiries, and approvals.
- [ ] `not_applicable` criteria have justifications and reviewer acceptance.
- [ ] Coverage summary separates blockers, fails, partials, stale items, and exceptions.
- [ ] Decision records link evidence and proper authority.
- [ ] Change triggers identify which criteria need re-review.
- [ ] ORR package specifies service/release/environment scope and timestamp.
- [ ] Reviewers have access to evidence before the review session.
- [ ] Retest and post-ORR action tracking plans are in place.

A trustworthy ORR package is not measured by file count or the percentage of checked boxes. Every criterion needs clear verification conditions, properly scoped and current evidence, and people accountable for creating, maintaining, and reviewing it. When the requirement–risk–criterion–test–evidence–decision chain is linked and versioned, reviewers can trace conclusions, owners can update records after changes, and service owners have a transparent basis for readiness decisions.
