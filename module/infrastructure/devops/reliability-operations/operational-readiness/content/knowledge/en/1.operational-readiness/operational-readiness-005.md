# The role of an Operational Readiness Review (ORR)

An Operational Readiness Review (ORR) is a structured evaluation activity to determine whether a service is sufficiently capable of entering production and being supported by operations teams. ORR examines evidence regarding ownership, reliability, system capacity, observability, operational procedures, and incident response. Its outcome helps teams make grounded deployment decisions while clarifying remaining risks and accountable remediation owners.

Within **DevOps Reliability Operations – Operational Readiness**, ORR bridges development work with long-term operational accountability. A service is truly ready only when the team understands what it depends on, recognizes when it degrades, responds promptly, and recovers the service according to agreed targets. Running the application successfully in a test environment is a necessary condition, yet insufficient to prove those capabilities.

## What is ORR and what role does it play?

ORR is a review conducted before bringing a service into production, or ahead of a major change that significantly alters operational risk. The development team and stakeholders jointly verify whether the support model, reliability targets, monitoring systems, handling procedures, and recovery capabilities have been prepared.

ORR serves three primary roles:

1. **Verify operability:** check whether an accountable team exists, signals detect issues, instructions guide remediation, and recovery plans exist.
2. **Surface risks before they impact users:** uncover gaps such as untested data recovery, alerts not reaching the right people, external dependencies lacking fallback plans, or unidentified load limits.
3. **Provide a basis for deployment decisions:** record evidence, impact severity, mitigations, and risk accepters. As a result, Go, Conditional Go, or No-Go decisions can be explained and traced.

ORR is not a rubber-stamp sign-off or a checkbox list to finish for form's sake. Marking an item "present" is meaningful only when the team provides appropriate evidence reflecting the service's current state. Nor does ORR replace software testing, security assessments, change approvals, or deep performance testing. It checks whether the outputs of those activities have established the necessary operational capability.

## Questions ORR needs to answer

Specific scope depends on each service's criticality, architecture, and risk. Still, a useful ORR typically answers the following groups of questions.

| Area | Questions to answer | Examples of evidence |
|---|---|---|
| Ownership and support | Which team owns the service? Who is on call, who receives alerts, and who holds decision authority during incidents? | Verified service catalog, owner, on-call schedule, contact list, and escalation path |
| SLIs, SLOs, and user impact | What shows the service is working well? What level of quality is committed? | Measurable SLIs, SLOs with clear scope and time windows, user-journey dashboards, error budget policy |
| Observability and alerting | Can the team detect errors, latency, degradation, and resource exhaustion before impact spreads? | Metrics, logs, traces, dashboards, alert definitions, alert routing test results |
| Capacity and fault tolerance | How does the service handle expected load and cope with dependency or infrastructure failures? | Load test results, resource limits, dependency diagrams, failover tests, capacity plans |
| Backup and recovery | Can data and the service be restored within an acceptable timeframe? | Backup policy, restore test results, agreed RTO and RPO, disaster recovery procedures |
| Deployment and changes | Can releases be deployed safely, post-release errors detected, and rollbacks executed when needed? | Release plan, canary or progressive delivery, feature flags, rollback/roll-forward procedures, drill results |
| Runbooks and routine tasks | Can on-call responders perform routine operations without relying on the system author's memory? | Runbooks, maintenance guides, failed-job handling, capacity management, and risky operation procedures |
| Incident response | When an incident occurs, who coordinates, who handles technical work, and who communicates status? | Incident response plan, severity definitions, escalation paths, notification templates, tabletop exercise results |
| Security and data | Are access permissions, secrets, sensitive data, and audit requirements controlled in operations? | Access reviews, secret management, audit logs, retention policies, and data handling procedures |
| External dependencies | Which systems, providers, or teams does the service depend on? What happens when they go down? | Dependency map, SLAs or support commitments, quota limits, contact info, and degraded-mode plans |

Not every service requires the same level of control. A low-criticality internal service may have simpler recovery requirements than a core transaction-processing service. Teams should tailor scope to impact level, data obligations, architecture, and user expectations; severe risks must still be addressed regardless of how small the service is.

## Evidence determines the quality of an ORR

ORR must rely on evidence that is verifiable, traceable to a source, and still valid. Design documents show how the system is intended to work; test results, dashboards, and drills show how the system and team actually work.

For example, answering "alerts are configured" does not prove on-call engineers will receive notifications when the service breaks. Better evidence includes alert definitions, trigger conditions, routing targets, accountable owners, and the result of a test alert delivery. Similarly, having a backup schedule does not prove data can be restored; teams need restore test results and actual durations to compare against RTO/RPO.

Useful evidence typically has these characteristics:

- **Directly relevant:** proves a specific operational requirement rather than merely showing the team created a document.
- **Verifiable:** reviewers can open dashboards, inspect test results, verify configurations, or observe a drill.
- **Current:** reflects the version, environment, and configuration about to be deployed. Stale evidence must be re-evaluated when the system has changed.
- **Contextualized:** states scope, test conditions, outcomes, and limits. A load test lacking load levels or configuration details is insufficient to draw capacity conclusions.
- **Owned:** identifies who maintains the evidence and who is accountable when it becomes inaccurate.

When evidence is missing, the appropriate status is "unverified" or "incomplete," rather than defaulting to passed. Teams may accept a residual risk in certain cases, but must document impact, mitigations, expiration date, and the authorized accepter.

## When to hold an ORR

Operability should be considered from the design phase, rather than waiting until right before release day only to discover missing runbooks or no on-call team. Requirements for SLIs/SLOs, logging, authorization, backups, and rollback frequently affect architecture; addressing them early is far less costly.

A formal review usually takes place before the first production deployment. Teams should also re-evaluate when changes significantly increase or alter risk, such as:

- Migrating platforms, changing architecture, or replacing a critical dependency.
- Sharply increasing traffic, expanding user scope, or introducing a critical business flow.
- Changing how data is stored, processed, or recovered.
- Changing on-call models, ownership, support paths, or operational vendors.
- Following a severe incident that reveals assumptions about detection, response, or recovery no longer hold.

An ORR does not have to be a large meeting for every release. For minor changes, teams can use a lighter review process if risk is low and existing evidence remains valid. What matters is having a clear rationale for the chosen depth of review.

## Process for running an ORR

### 1. Define scope and criticality

Clarify which service is being evaluated, which version or change is about to deploy, which users and data are affected, and critical dependencies. Agree on service criticality and related operational targets. If service boundaries or owners are unclear, that is already a finding to resolve.

### 2. Collect evidence prior to the review

The service owner coordinates with development, platform, SRE/operations, and security teams to gather relevant documentation and verification results. Direct links to dashboards, runbooks, test results, and configurations should be provided. Participants need time to review beforehand so the ORR session focuses on questions, gaps, and risks rather than reading documents for the first time.

### 3. Evaluate against operational scenarios

Do not only ask "does it exist"; ask "what happens if...". For example:

- If error rates spike after release, who receives alerts and which dashboard helps isolate the cause?
- If the database exhausts connections, how does the service degrade and how can the team mitigate impact?
- If an external dependency goes down, are appropriate timeouts, retries, circuit breakers, or degraded modes in place?
- If a version rollback is needed, are data schema changes compatible with the old version?
- If the primary deployment region fails, does the recovery process meet agreed RTO/RPO?

For critical scenarios, teams should drill or test in an appropriate environment. Tabletop exercises verify roles and coordination flows; technical tests verify actual system behavior. A discussion cannot substitute for necessary testing.

### 4. Record findings and remediation plans

Each finding should describe the observed condition, risk to users or operations, severity level, remediation action, accountable owner, and due date. Distinguish release-blocking issues from temporarily acceptable ones. If a mitigation exists, specify how to verify that mitigation works.

A concise finding record can follow this template:

| Field | Content to record |
|---|---|
| Finding | What is unmet or unverified? |
| Evidence | Links, test results, or observations supporting the assessment |
| Impact | Which users, data, or operations could be affected? |
| Severity | Critical, High, Medium, or Low per organizational scale |
| Action | Concrete remediation or mitigation |
| Owner and due date | A single accountable person/team and completion deadline |
| Decision status | Release blocker, conditionally accepted, or closed |

### 5. Make a decision and track post-decision actions

Authorized decision-makers and the service owner review evidence and residual risks to reach a decision. The decision must be recorded alongside scope, version, participants, conditions, and accepted exceptions. Accepted conditions require a tracking mechanism so they are not forgotten after release.

## Roles of participants

ORR is a shared responsibility. One person or team may coordinate the review, yet cannot confirm capabilities belonging to other parties on their behalf.

| Role | Responsibility in ORR |
|---|---|
| Service owner | Holds overall accountability for readiness, service scope, residual risks, and remediation plans |
| Development team | Supplies knowledge of design, dependencies, failure behavior, testing, release, and rollback |
| SRE / Platform / Operations | Reviews SLIs/SLOs, observability, capacity, resilience, alerts, runbooks, and supportability |
| On-call / Incident responder | Verifies alert routing, access permissions, escalation procedures, and ability to execute instructions during incidents |
| Security / Privacy | Reviews security controls, access permissions, secrets, and applicable data protection requirements |
| Product / Business owner | Clarifies user impact, business priorities, and acceptable risk levels |
| Deployment approver | Makes decisions within authority and confirms risk acceptance if applicable |

In small teams, one person may hold multiple roles. Even so, responsibilities must be stated clearly so no gap emerges between "builders" and "operators" during an incident.

## Three common decision outcomes

| Decision | Meaning | Accompanying conditions |
|---|---|---|
| **Go** | Evidence shows critical operational requirements are met; deployment can proceed within reviewed scope. | Critical findings are closed or handled through the organization's risk acceptance process. |
| **Conditional Go** | Can deploy once specific conditions and mitigations are satisfied. | Each condition has an owner, deadline, verification method, mitigation plan, and risk accepter. Clearly specify which conditions must finish pre-deploy and which are tracked post-deploy. |
| **No-Go** | Current risk exceeds acceptable levels or essential capabilities for safe operations are missing. | Halt deployment until blocking issues are resolved and evidence is re-evaluated. |

Signs typically leading to No-Go include unidentified owners or on-call paths, inability to detect incidents severely impacting users, inability to roll back a risky change, unproven recovery capability for critical data, or unaddressed severe security risks. Specific decision thresholds must follow organizational policy and criticality levels.

Conditional Go must not become a way to legitimize every omission. Use it only when risk is clearly understood, practical mitigations exist, and an authorized person accepts it. If a condition lacks an owner, deadline, or verification method, that decision establishes no meaningful control.

Do not collapse all criteria into a single score and treat a high score as sufficient for deployment. Certain omissions can be absolute blockers even if everything else scores well. Consider the nature and impact of each finding, particularly regarding data, security, detectability, and recoverability.

## Example: reviewing an order-processing service

Suppose a team is preparing to put an order-processing service into production. Not only must they confirm the API returns accurate results in functional tests, they must also prove how the service is supported when traffic rises or dependencies fail.

During the ORR, the team can present the following evidence:

- **Ownership:** the service catalog identifies the owning team; on-call schedules and escalation paths have been tested.
- **Reliability:** SLIs track order-creation success rate and processing flow latency; SLOs are agreed with the product owner.
- **Observability:** dashboards display request rate, error rate, latency, saturation, and errors from critical dependencies.
- **Alerting:** the team triggers a test alert condition to verify notifications reach the right channel and on-call responders can acknowledge.
- **Capacity:** load test results demonstrate behavior at expected load; database connection limits and resources have been reviewed.
- **Recovery:** the team runs a restore test and records duration; failover or recovery procedures are tested against agreed targets.
- **Changes:** the team tests the rollback procedure, including compatibility between application versions and data schemas.
- **Incident response:** runbooks explain how to handle the database rejecting connections and how to escalate when errors persist.

Suppose the review discovers that an order-creation error alert exists yet has never been tested end-to-end. The team must verify trigger conditions, routing paths, and whether on-call engineers can recognize impact severity. If this is an essential signal for detecting business-flow disruption, this finding may block deployment until verified. Once the team completes testing and updates evidence, the approver can reconsider the decision.

This example shows ORR assesses the practical operability of the entire service and its support team. It does not assess merely a single isolated component or the existence of documentation.

## Common mistakes

- **Turning ORR into a checkbox exercise:** items are marked complete without inspecting results or evidence validity.
- **Holding it too late:** architectural issues such as missing telemetry, lack of rollback capability, or un-designed backups surface right before release day.
- **Lacking accountable owners:** findings are logged without an owner or deadline, causing them to vanish after the meeting.
- **Confusing documentation with capability:** runbooks never executed, backups never restored, alerts never tested.
- **Ignoring dependencies:** evaluating only the core application while overlooking databases, queues, identity services, providers, or quotas.
- **Using an aggregate score to hide severe risk:** many passing criteria cannot offset an omission that causes data loss or unrecoverability.
- **Failing to re-review after changes:** evidence was once valid, yet architecture, traffic, ownership, or support procedures have changed.

## Sustaining ORR value after deployment

A Go decision only confirms readiness for the reviewed scope and point in time. After deployment, teams must still monitor SLIs/SLOs, check alerts, watch errors, and verify Conditional Go conditions are closed. Major releases, dependency changes, and real incidents can alter prior conclusions.

Organizations can evaluate ORR effectiveness using signals such as the percentage of critical services with clear owners and on-call paths, percentage of severe findings closed on time, percentage of essential alerts tested, restore/rollback exercise outcomes, and post-deployment incidents caused by lack of operational preparation. These metrics help improve the process, yet should not become hollow targets chasing review counts.

A minimal ORR record should retain the evaluated service name and version, scope, review date, participants, evidence links, findings, decision, risk accepter, and remediation deadlines. Records should be updated when conditions change so operations teams can rely on them during subsequent releases and incident investigations.

An ORR is valuable when it helps the organization prove with evidence that a service has an accountable owner, clear reliability targets, the ability to detect and respond to issues, and a recovery plan aligned with user impact. When those capabilities are verified and residual risks are managed transparently, the decision to put a service into production rests on a far firmer foundation.
