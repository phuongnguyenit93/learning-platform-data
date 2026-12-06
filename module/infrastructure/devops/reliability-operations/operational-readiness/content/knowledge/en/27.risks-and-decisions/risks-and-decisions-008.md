# Recording Decisions, Evidence, and Follow-Up Accountability

An Operational Readiness Review can end with a consensus meeting, yet without clearly recording the decision, rationale, and accountable individuals, teams easily diverge in understanding what was approved. Development may believe the service is cleared for go-live; operations may think items remain to finish; the business owner may assume risks were already accepted. Weeks later, nobody remembers why an exception was granted, who approved it, or what conditions trigger re-evaluating the decision.

Within **DevOps Reliability Operations – Operational Readiness**, every critical decision on readiness, risk, and operations requires a traceable record. Records must state the decision question, considered options, rationale and assumptions, authorized decision maker, outcome, accompanying conditions, supporting evidence, and follow-up accountability. Documentation must be clear enough that someone absent from the meeting understands within what scope the decision holds and what must happen next.

## Distinguishing Decisions, Risks, Evidence, and Action Items

These artifacts relate closely yet play distinct roles:

- **Decision record:** captures the chosen option, authorized decision maker, rationale, scope, effective timing, and re-evaluation conditions.
- **Risk record:** captures uncertainty that could affect objectives, including cause, likelihood, impact, risk level, treatment, and risk owner.
- **Evidence record:** captures data, test results, approvals, logs, configurations, or observations supporting a claim or decision.
- **Action item:** concrete work needed after a decision or finding, with an owner, due date, closure criteria, and verification evidence.
- **Assumption:** something temporarily treated as true for decision making without complete verification.
- **Exception:** bounded authorization for an unmet requirement or control, normally paired with risk acceptance, compensating controls, and an expiration date.

For example, a restore test result is evidence; restore taking 90 minutes against a 60-minute RTO creates a risk; deciding to delay go-live until optimized and retested is a decision; optimizing the recovery workflow is an action item. Writing a single line saying "restore failed" cannot substitute for these four records.

### Why Separate Them?

One decision may rest on multiple pieces of evidence and address multiple risks. One risk may require multiple action items. One action item may generate fresh evidence leading to the next decision. Lumping everything into meeting notes makes it very difficult to tell which work is finished and which risks remain open.

Each record should carry a stable ID and bidirectional links where appropriate:

| Record | Recommended Links |
|---|---|
| Decision | Risks, evidence, approvals, action items, and service |
| Risk | Accepting/treating decisions, evidence, treatment actions, and owner |
| Evidence | Source, timestamp, scope, test/change/incident, and supported claim |
| Action item | Originating finding/risk/decision, owner, due date, verification evidence |
| Exception | Unmet control, risk, approver, compensating controls, and expiry |

Do not use a generic ticket as evidence for everything. Tickets coordinate work, whereas decisions, risks, and evidence must store their proper information types for independent lookup.

## Identifying Decisions That Must Be Recorded

Not every daily exchange needs a formal decision record. Record decisions when they affect readiness, risk, accountability, or future operability.

Common decisions:

- Go-live, no-go, postponing deployment, or approving conditional go-live.
- Accepting residual risk or granting exceptions for unmet controls.
- Changing RTO/RPO, SLI/SLOs, error budget policies, or criticality tiers.
- Selecting architecture, dependencies, regions, or recovery strategies.
- Changing support models, on-call coverage, escalation, and ownership.
- Authorizing high-impact maintenance, migrations, failovers, or resource replacements.
- Deciding rollback, roll-forward, failback, or continuing degraded operation.
- Deferring remediation due to compatibility, vendor constraints, or business timing.
- Accepting time-bound limits on capacity, redundancy, or observability.
- Transitioning a service to a new owning team or ending transition support.
- Closing a risk after verifying controls operate.

### Formality Tiers by Impact

Three tiers may be applied:

| Tier | Decision Type | Recording Method |
|---|---|---|
| Operational | Routine decisions within defined authority | Logged in tickets/run logs or change records per policy |
| Significant | Affects service readiness, support, reliability, or multiple teams | Decision record with rationale, approver, evidence, and actions |
| Critical / risk acceptance | Potentially major impact on customers, data, security, compliance, or business continuity | Formal record, proper-tier approval, risk owner, expiry/review, and ORR/change links |

Classification thresholds must follow organizational governance. Never downgrade a decision tier merely to bypass approval workflows.

## Minimum Contents of a Decision Record

A good decision record answers: what needed deciding, who held decision authority, which options were weighed, why this option was chosen, what basis supports it, and what would force revisiting the decision.

### Identification

- Unique Decision ID.
- Short title describing the outcome.
- Related service, component, environment, and release.
- Related ORR, change, incident, or risk review.
- Proposer and creation date.
- Status: proposed, in_review, approved, rejected, deferred, superseded, or withdrawn.

### Question and Scope

- Problem or question to decide.
- In-scope items and explicit exclusions.
- Decision deadline and reason for urgency.
- Consequences of missing the decision deadline.
- Technical, business, legal, or contractual constraints.

### Options and Rationale

- Options considered.
- Benefits, costs, risks, and trade-offs of each option.
- Selected option.
- Rationale for selection and reasons alternatives were rejected.
- Assumptions, uncertainties, and evidence limitations.
- Reversibility and cost of changing the decision later.

### Approval and Validity

- Decision owner or final authority.
- Consulted reviewers and informed stakeholders.
- Approval outcome and timestamp.
- Effective date/time, timezone, and expiration if applicable.
- Prerequisites, compensating controls, and exceptions.
- Re-review triggers or review date.

### Follow-Up

- Related risks and residual risk levels.
- Action items, owners, due dates, and statuses.
- Referenced evidence.
- How condition completion is verified.
- Person accountable for updating the record when status changes.

A decision record need not be long if the decision is simple. However, meaningful fields must be stated explicitly; if inapplicable, mark N/A with a reason rather than leaving blanks that leave readers guessing whether the factor was considered.

## Distinguishing Decision Roles

Decisions involve many participants, yet final accountability must never be ambiguous.

- **Decision owner:** accountable for driving the issue to a decision and ensuring the record is complete.
- **Approver/decision authority:** person or role authorized by policy to approve the outcome.
- **Risk owner:** accountable for managing the risk across its lifecycle, including monitoring and reporting residual risk.
- **Action owner:** directly executes a specific task.
- **Evidence owner:** supplies or validates evidence sources and their integrity.
- **Reviewer/advisor:** provides domain review, input, or challenges assumptions.
- **Informed stakeholder:** party needing awareness of the decision and its impacts.

The risk owner is not necessarily the action owner. For instance, the service owner may own the risk of missed RTO; the database team executes restore optimization; SRE provides timing evidence; the business owner or risk authority approves residual risk if policy permits.

### Reference Responsibility Matrix

| Activity | Service owner | Risk owner | Action owner | ORR chair/authority | Evidence owner |
|---|---|---|---|---|---|
| Propose readiness decision | R | C | I | A | C |
| Assess residual risk | C | A/R | C | C or A per policy | C |
| Complete remediation | C | C | A/R | I | C |
| Verify test results | C | C | R | I | A/R |
| Approve go/no-go | R/C | C | I | A | C |
| Track post-go-live conditions | A | R for assigned risks | R per action | I | C |

RACI is illustrative only. Organizations may use DACI or other models, provided the final decision maker is clear and multiple individuals are not shown as accountable when governance demands a single authority.

## Recording Traceable Evidence

Evidence must substantiate a specific claim. For example, the claim "restore meets RTO" requires test records, start/end timestamps per agreed definitions, environment, test dataset, integrity check results, and log sources. A dashboard screenshot lacking timestamps or service identifiers is insufficient to prove that claim.

### Evidence Attributes

Each evidence record should include:

- Evidence ID and title.
- Claim, control, or decision it supports.
- Service/component/environment and resource scope.
- Provenance: source system, test tool, repository, or verifier.
- Timestamp, timezone, and observation window.
- Version, revision, build ID, image digest, or test run ID.
- Creator, reviewer, and verification status.
- Link to original artifact or access-controlled storage location.
- Checksum/immutable reference if integrity assurance is required.
- Limitations, assumptions, or conditions that would make evidence non-representative.

### Distinguishing Direct Evidence from Assertions

| Content | Type |
|---|---|
| Deployment log recording rolled-out image digest | Direct evidence of deployed artifact |
| Operator saying "I think all nodes updated" | Assertion requiring verification |
| Restore test with start/end timestamps and integrity report | Evidence of a specific recovery run |
| Runbook describing restore steps | Procedural document; does not prove successful execution |
| Alert test page with delivery and ACK timestamps | Evidence of routing in that test run |
| Roster displaying on-call names | Evidence of roster configuration; does not prove they receive pages |

A procedure document can serve as evidence that a process is defined, not of execution capability. Pair it with corresponding exercises, tests, or operational records.

### Evaluating Evidence Quality

Before using evidence for a decision, verify:

1. **Relevance:** directly relates to the claim and service under review?
2. **Freshness:** still reflects current state or outdated by subsequent changes?
3. **Completeness:** includes sufficient scope, timestamps, targets, and results?
4. **Authenticity:** source is identifiable and trustworthy?
5. **Integrity:** modifications or missing data would be detectable?
6. **Independence:** verified by an appropriate source or person?
7. **Reproducibility:** tests can be repeated or records retrieved for inspection?

Not every screenshot needs digital signatures or checksums. Controls must match impact, audit needs, and decision sensitivity. Yet evidence backing go-live decisions or major risk acceptances must ensure clear source, timestamps, and accountable owners.

## Managing Risk and Residual Risk

A risk statement should clearly articulate cause, unwanted event, and consequence:

> Because of [cause/condition], [event] may occur, leading to [impact on users, data, service, or organization].

Example:

> Because the restore procedure has not been tested at projected production data volumes, recovery may exceed RTO during a database region outage, leading to prolonged order-processing disruption.

Avoid describing risks solely with labels like "database risk" or "monitoring issue"; those phrases fail to specify what might happen and what consequences require control.

### Assessing Likelihood and Impact

Organizations may use qualitative, quantitative, or hybrid scales. Example qualitative scale:

| Level | Likelihood | Impact |
|---|---|---|
| 1 - Rare/Low | Unlikely under current conditions | Minor impact; fast workaround available |
| 2 - Unlikely/Moderate | Possible but infrequent | One function or user group affected |
| 3 - Possible/Major | Realistic basis or prior precedent | Critical service degraded or noticeably disrupted |
| 4 - Likely/Severe | Probable near-term or showing signs | Many users, data, or business processes heavily impacted |
| 5 - Almost certain/Critical | Happening or near certain under current conditions | Data loss, widespread outage, or severe consequences |

Do not arbitrarily multiply levels and treat the product as exact probability. When using a risk matrix, clearly define how likelihood and impact combine, escalation thresholds, and approvers. Risks involving safety, security, privacy, compliance, or data integrity may require standalone criteria instead of blending into an overall score.

### Inherent Risk and Residual Risk

- **Inherent risk:** risk level prior to accounting for controls or mitigations.
- **Residual risk:** risk remaining after controls are implemented with evidence of effectiveness.

Do not lower residual risk merely because an action was assigned or a plan approved. Re-evaluate only once evidence demonstrates controls work. While actions remain incomplete, risk usually stays at current levels unless truly effective compensating controls exist.

### Risk Treatment Options

- **Avoid:** alter or halt activities to eliminate the risk-creating condition.
- **Mitigate/reduce:** implement controls lowering likelihood or impact.
- **Transfer/share:** shift part of responsibility/impact via contracts, insurance, or vendors; the organization may still retain accountability.
- **Accept:** authorized acceptance of residual risk within defined scope and term.

Option selection must align with risk appetite, obligations, and controllability. Using a managed service does not automatically remove the service owner's risk.

## Risk Acceptance Must Be Bounded and Time-Limited

Risk acceptance is an intentional decision, not a default state when actions go overdue. Acceptance records require:

- Risk ID, description, and affected resource/service scope.
- Inherent and residual risk with assessment basis.
- Acceptance rationale and alternatives considered.
- Authorized acceptor per risk policy.
- Business impact and affected stakeholder groups.
- Active compensating controls.
- Acceptance term, review date, and expiry.
- Triggers invalidating acceptance or forcing reassessment.
- Tracking owner and long-term actions, if any.

Triggers can include new exploits, increased exposure, data changes, SLO burn, incidents, vendor changes, expired compensating controls, or missed review dates.

Do not accept risk with "business agrees" unless an authorized representative and exact scope of agreement are identified. Acceptors must understand residual risk and consequences if the event materializes.

## Decision Workflow in Operational Readiness Review

An ORR should yield actionable conclusions. Never end with vague remarks like "mostly ready" without specifying conditions and accountable people.

### Common Decision Outcomes

- **Go:** mandatory requirements met, evidence sufficient, and residual risk within accepted thresholds.
- **Go with conditions:** authorized to proceed within bounded scope with clear conditions, owners, deadlines, guardrails, and authority.
- **No-go:** critical gaps remain or risk exceeds thresholds; deployment not yet authorized.
- **Defer:** insufficient information or awaiting dependencies/approvals; define timing and evidence required.
- **Re-review required:** post-review changes invalidated prior conclusions; reassessment needed.

Go with conditions is not a way to ignore every gap. Conditions are valid only when residual risk is assessed, viable controls exist, and proper authority approves. Missing on-call owners, lack of critical data recovery, or uncontrolled production access may be blockers unsuitable for conditional acceptance.

### Decision Sequence

~~~mermaid
flowchart TD
    A[Collect readiness evidence] --> B[Verify claims and sources]
    B --> C[Assess gaps and risks]
    C --> D[Propose options and conditions]
    D --> E[Review by owners and experts]
    E --> F[Decision authority approves]
    F --> G{Outcome}
    G -->|Go| H[Publish decision and monitor]
    G -->|Go with conditions| I[Assign owners, deadlines, and guardrails]
    G -->|No-go/Defer| J[Record blockers and remediation plan]
    I --> K[Collect condition completion evidence]
    J --> K
    K --> L[Re-review or verify condition closure]
    H --> M[Monitor triggers and review dates]
    L --> M
~~~

### Pre-Meeting Preparation

Facilitators should circulate ahead of time:

- Service, release, and environment scope.
- Readiness criteria and non-waivable requirements.
- Evidence index, freshness status, and limitations.
- Risk register, residual risks, and open exceptions.
- Decision required and available options.
- Decision authorities and mandatory reviewers.
- Open action items and their impacts.

Meetings should focus on unproven claims, above-threshold risks, trade-offs, and decisions requiring authority—not reading pre-read documents aloud.

### Recording Outcomes at Decision Time

Immediately upon deciding, record:

- Outcome and permitted scope.
- Effective date/time and expiration.
- Decision maker and approval reference.
- Conditions, guardrails, and stop conditions.
- Accepted risks, unaccepted risks, and blockers.
- Action owners, due dates, and verification methods.
- Used evidence and snapshot/references.
- Re-review triggers or date.

If consensus is not reached, document points of disagreement, resolution authority, and missing data. Never write "agreed" when only part of the group concurred.

## Recording Assumptions, Uncertainty, and Evidence Limitations

Readiness decisions are frequently made without complete certainty. What matters is explicitly stating what is verified, what is assumed, and what lacks data.

An assumption record requires:

- Content of the assumption.
- Reason the assumption is necessary.
- Decisions/risks depending on it.
- Verification method and expected evidence.
- Verification owner and deadline.
- Consequences if the assumption is wrong.
- Triggers forcing decision reassessment.

For example, the team assumes a vendor can respond within 30 minutes based on the current contract. Without test contact or real SLA response evidence, log this as an assumption; create an action to verify support channels before relying on them for a critical service.

When evidence is incomplete, clearly mark confidence or evidence quality. Never convert "unknown" into "passed." Decision authority may require extra tests, limit go-live scope, or defer the decision.

## Tracking Action Items and Post-Decision Conditions

Decisions hold real value only when conditions are tracked through completion or expiration.

Each action item requires:

- Action ID and link to originating decision/risk/finding.
- Description of the target outcome, not merely a generic activity.
- Owner with capability and required permissions.
- Due date and priority.
- Dependencies and blockers.
- Acceptance/verification criteria.
- Required closure evidence.
- Closure verifier.
- Status: open, in_progress, blocked, ready_for_verification, verified, cancelled, or superseded.

For example, "update runbook" is too vague. Write "update orders-api failover steps for the new region topology, review by platform owner, and verify via tabletop before date X." Closure criteria must prove the outcome rather than merely editing a file.

### Tracking Go-Live Conditions

For Go with conditions, records must specify:

- Which conditions must finish pre-deployment.
- Which conditions are permitted post-go-live.
- Guardrails while conditions remain open.
- Who monitors guardrails and at what cadence.
- Who holds authority to stop rollout or disable features.
- Hard deadlines and consequences if missed.
- Evidence required to confirm conditions.

Never let post-go-live actions become open-ended obligations. Once deadlines pass, escalate per policy and revisit the decision if the condition affects readiness.

### Reviewing and Closing Actions

Owners update status and evidence; reviewers verify; decision owners or risk owners confirm impact on the original decision. If an action is no longer needed, document rationale and cancellation approval. Never delete actions just to tidy up dashboards.

## When Must Decisions Be Re-Evaluated?

An approved decision is not valid forever. Define invalidation or review triggers:

- Architecture, topology, dependencies, or data flows change.
- Release/artifact differs from what ORR evaluated.
- SLOs, RTO/RPO, or criticality change.
- Incidents or near misses reveal new failure modes.
- Evidence expires or discrepancies emerge.
- Risk exceeds thresholds or compensating controls lose effectiveness.
- Owners, support models, rosters, or vendors change.
- Security advisories or new exploits raise risk.
- Actions/conditions go overdue or fail verification.
- Environments, regions, traffic profiles, or data volumes shift significantly.

When triggers occur, determine which parts of the decision remain valid and which need re-review. Minor changes may need only targeted review; changes affecting core assumptions or critical controls can invalidate the entire go-live conclusion.

## Example: Go-Live Decision for orders-api with an Open Risk

An orders-api service prepares for go-live. ORR confirms service owner, on-call, dashboards, alert routing, release, and rollback have evidence. However, restore tests at projected data size took 75 minutes against the business-approved 60-minute RTO.

### Risk Record

- **Risk:** database restore may exceed RTO if primary region fails.
- **Cause:** recovery environment provisioning and restore throughput do not yet meet required speeds.
- **Impact:** order processing disrupted longer than business tolerance.
- **Inherent risk:** High.
- **Current controls:** scheduled backups, replication, and manual recovery runbook.
- **Residual risk:** High until restore tests pass or a verified alternative exists.
- **Risk owner:** orders service owner coordinating with database owner.

### Options

1. Go-live immediately and accept missing RTO: inappropriate if business owner has not accepted impact and no compensating controls exist.
2. Defer go-live, optimize recovery, and re-run tests: lowers risk at the cost of schedule impact.
3. Limited-traffic go-live with degraded scope and verified business workarounds: consider only if scope, impact, and authority permit.

### Decision Record

The decision authority selects deferring go-live because direct evidence shows recovery misses the approved objective. The database owner is assigned to optimize provisioning/restore; SRE assists with automation; the service owner coordinates re-review. The decision takes effect immediately and is revisited after a restore test meets RTO, integrity checks pass, and reviewers verify evidence.

### Closure Conditions

- New restore test finishes within 60 minutes per agreed measurement rules.
- Data integrity and application-level validation pass.
- Runbooks are updated to match real topology.
- Evidence records timestamps, environment, dataset profile, executors, and results.
- ORR authority re-evaluates and issues a new decision.

Do not change RTO to 75 minutes just to make current results pass. If business wishes to revise targets, that is a separate business decision requiring impact assessment and proper approval.

## Example: Time-Bound Acceptance of a Dashboard Exception

A service already has metrics and alerts for availability, latency, and error rates. A per-tenant capacity dashboard is incomplete, yet the service owner demonstrates platform-level alerts, quota limits, and manual checks during the initial phase.

Decision authority may grant conditional go-live if:

- The risk and gap scope are clearly documented.
- Business/service owners accept residual risk within limits.
- Active, tested compensating controls exist.
- Traffic or tenant scope is bounded if needed.
- Accountable monitors, inspection schedules, and stop thresholds exist.
- The dashboard-completion action has an owner, deadline, and verification evidence.
- The exception carries an expiry and review triggers if traffic surges or capacity alerts fire.

If compensating controls cannot detect capacity exhaustion before affecting users, the exception lacks sufficient basis. "Dashboard will be done later" without alternative controls is not quality risk acceptance.

## Example Decision Record

A decision record can be managed in YAML or a governance tool:

~~~yaml
decision:
  id: DEC-ORDERS-ORR-2026-021
  title: Defer orders-api production launch
  service: orders-api
  release: orders-api-2.8.0
  environment: production
  review: ORR-ORDERS-2026-006
  status: approved
  question: "Does the service meet the approved recovery objective?"
  scope:
    included:
      - orders-api
      - orders-postgres
    excluded:
      - shared-kubernetes-platform
  options:
    - id: A
      description: Launch and accept current recovery gap
    - id: B
      description: Defer launch and improve restore performance
    - id: C
      description: Limited launch with approved business workaround
  selected_option: B
  rationale: >
    The witnessed restore test took 75 minutes against an approved
    60-minute RTO. No equivalent compensating recovery control is proven.
  assumptions:
    - id: ASM-021
      statement: "The production dataset profile is represented by the test dataset"
      owner: database-owner
      verification_due: "2026-12-10"
  risks:
    - RSK-ORDERS-014
  evidence:
    - EVD-RESTORE-2026-031
    - EVD-DATA-INTEGRITY-2026-019
  authority:
    decision_owner: orders-service-owner
    approver: production-readiness-authority
    approved_at: "2026-12-01T14:30:00+07:00"
  effective_at: "2026-12-01T14:30:00+07:00"
  review_trigger:
    - verified_restore_test
    - change_to_recovery_architecture
  actions:
    - ACT-ORDERS-2026-088
  next_review_due: "2026-12-12"
~~~

This structure is illustrative, not a mandatory schema. Field names and statuses must align with organizational management tools. Never put secrets or personal data in decision records; use access-controlled IDs and links.

## Example Risk and Action Register

~~~yaml
risks:
  - id: RSK-ORDERS-014
    service: orders-api
    statement: >
      Because recovery provisioning and database restore are not yet
      within the approved objective, a region outage may interrupt
      order processing longer than the business tolerance.
    category: availability
    inherent_level: high
    current_controls:
      - scheduled_backup
      - database_replication
      - recovery_runbook
    residual_level: high
    owner: orders-service-owner
    treatment: mitigate
    linked_decision: DEC-ORDERS-ORR-2026-021
    status: open
    review_due: "2026-12-12"

actions:
  - id: ACT-ORDERS-2026-088
    related_risk: RSK-ORDERS-014
    description: "Optimize recovery provisioning and repeat restore validation"
    owner: database-owner
    due_date: "2026-12-10"
    acceptance_criteria:
      - restore_duration_minutes_max_60
      - data_integrity_check_passed
      - runbook_reviewed
    evidence_required:
      - restore_test_record
      - integrity_report
      - approved_runbook_revision
    status: in_progress
    verifier: orders-service-owner
~~~

Risk registers and action registers may live in the same tool or two separate tools. Wherever stored, IDs and links must remain stable; closing an action does not automatically close a risk unless residual risk is re-evaluated.

## Storing and Protecting Decision/Evidence Records

Decision records may contain sensitive information regarding vulnerabilities, architecture, data, customers, or operational weaknesses. Apply:

- Role-based access control and least privilege.
- Segregation between create, edit, approve, and admin rights.
- Audit logs for status, rationale, and approval changes.
- Version history or immutable events for critical decisions.
- Retention matching policies, contracts, and audit mandates.
- Backups and accessibility during outages of the primary documentation system.
- Classification aligned with content and sharing scope.
- Redaction of confidential details prior to broad distribution.

Never silently edit an approved decision. If typos or metadata need fixing, maintain audit trails; if rationale, scope, or outcome changes, create a new revision or new decision linked to the prior one.

### Preserving Historical Evidence

Evidence reflects state at collection time. After a service changes, old evidence must still be retained to explain past decisions, yet never presented as current state. Record timestamps, versions, scopes, and superseded status where relevant.

Links to evidence must grant reviewers proper read access. Prior to ORR, verify links have not expired, do not rely on personal accounts, and do not point to deleted temporary files.

## Monitoring Decision Quality and Risk Governance

Organizations can measure process quality using:

- Percentage of decisions with complete rationale, approver, and evidence.
- Percentage of risks with owners and review dates.
- Count of overdue risk acceptances or those missing compensating controls.
- Percentage of actions completed on time and verified.
- Count of recurring findings/risks across ORRs.
- Time from gap discovery to decision and remediation.
- Number of decisions reversed due to faulty assumptions or inaccurate evidence.
- Percentage of evidence links remaining accessible and version-accurate.
- Percentage of go-live conditions closed on time.
- Count of decisions with unclear scope or authority.

Do not game metrics by closing actions early, lowering risk ratings, or avoiding recording hard decisions. The goal is helping the organization understand risk, decide with proper authority, and close open obligations.

### Periodic Reviews

Review decision/risk records when:

- Review dates or expiries arrive.
- Recorded triggers fire.
- Service owner, risk owner, or decision authority changes.
- Incidents, near misses, audit findings, or new evidence emerge.
- Architecture, dependencies, SLOs, RTO/RPO, or business impact change.
- Compensating controls lose effectiveness.
- Actions go overdue or fail verification.

During reviews, preserve prior assessment history and record current risk/decision state. Never overwrite old residual risk values, which erases visibility into why initial decisions were made.

## Common Mistakes

- **Recording only meeting conclusions:** missing rationale, scope, or authority.
- **Omitting considered options:** readers cannot see what trade-offs were weighed.
- **Merging risks, decisions, and actions:** impossible to know if risk remains or work finished.
- **Using procedural docs as execution evidence:** a runbook exists without proving it works.
- **Accepting risks without expiry:** exceptions linger indefinitely.
- **Unclear risk owner vs. action owner:** tasks stall or risks go unmonitored.
- **Lowering residual risk when actions are merely assigned:** confusing plans with effective controls.
- **Go with conditions lacking guardrails:** deploying with no trigger for when to halt.
- **Omitting timezones and effective dates:** teams disagree on when decisions took effect.
- **Failing to store evidence snapshots:** impossible to reconstruct ORR-time state later.
- **Editing approved decisions without history:** destroys integrity and auditability.
- **Closing actions without verification:** identical failures recur.
- **Not revisiting decisions when triggers occur:** stale readiness conclusions remain in force despite changed conditions.

## Required Evidence in Operational Readiness Review

Reviewers should verify:

- Key decisions carry IDs, questions, scopes, options, rationale, and statuses.
- Decision makers and approvers hold proper authority with effective timestamps.
- Risk records clearly articulate cause-event-impact, likelihood, impact, and residual risk.
- Risk acceptances state owners, authority, compensating controls, expiries, and review triggers.
- Evidence includes sources, timestamps, scopes, versions, and accessible links.
- Critical claims are backed by direct evidence, or evidence limitations are explicitly stated.
- Assumptions and uncertainties have owners, verification methods, and consequences if wrong.
- Action items carry owners, due dates, acceptance criteria, and verification evidence.
- Go/no-go or go-with-conditions clearly specifies scope, guardrails, stop conditions, and open obligations.
- Risks, decisions, evidence, and actions link via stable IDs.
- Review workflows exist when incidents, changes, or triggers invalidate decisions.
- Records reside where access controls, version history, audits, and retention fit.
- Overdue actions/conditions are escalated and reassessed.

If it is impossible to tell who accepted a risk, which evidence backs go-live, or who owns completing conditions, the decision lacks sufficient traceability. ORR must highlight the gaps and require supplementation before relying on that conclusion.

## Maintaining Decision and Risk Records Post-Go-Live

Service owners maintain decisions tied to service readiness and operations; risk owners track residual risks and triggers; action owners execute remediation; evidence owners ensure results carry sources and timestamps; decision authorities approve authorized exceptions or changes; ORR coordinators maintain links and review schedules.

After go-live, update records when actions finish, risks shift, exceptions expire, or new evidence arrives. When owners change, transfer both tracking obligations and review schedules—not just files. When incidents or changes alter original assumptions, evaluate whether decisions still hold and issue new decisions if needed.

Recording decisions, evidence, and follow-up accountability enables the organization to explain why an option was chosen, who approved residual risk, and what must happen next. When decisions, risks, evidence, and actions are linked, owned, and trigger-reviewed, Operational Readiness Review becomes a verifiable decision-making process that sustains accountability after a service enters production.
