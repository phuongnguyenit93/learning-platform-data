# Publishing Support Commitments, Service Hours, and Incident Reporting Paths

An Internal Developer Platform (IDP) is an internal product that multiple teams depend on to create services, provision resources, deploy workloads, and operate environments. When the portal is unreachable, provisioning gets stuck, credentials fail to issue, or deployment pipelines halt, developers need to know where to report incidents, when someone will respond, and what updates will be communicated.

A clear operating model requires publishing **support commitments**, **service hours**, and **incident reporting paths** per capability. Support commitments specify which channels are monitored, who is responsible for intake, initial response times, classification, and escalation. Service hours specify when human support is available by timezone and business days. The incident reporting path describes how to open a ticket or page on-call, what information to supply, how to track progress, and how to reach someone during critical incidents.

In DEVOPS_INTERNAL_DEVELOPER_PLATFORM, this information should appear in the service catalog, portal, documentation, and places developers routinely use. Each capability should have a support owner, service hours, severity definitions, contact channels, response targets, an escalation route, and current status. Commitments must reflect real on-call capacity and real dependencies; do not publish 24x7 support if staffed coverage, escalation procedures, and after-hours remediation permissions are not in place.

## 1. Why Publish Support Commitments?

Developers usually see only the platform interface. They do not know which API, workflow engine, worker, cloud provider adapter, or identity service is failing. When an operation fails, they need quick answers to:
- Is this a known issue or do I need to report a new incident?
- Which channel is actively monitored right now?
- Will this incident be picked up outside business hours?
- When will the first response arrive?
- Who is coordinating and sharing updates?
- Is there a safe workaround?
- When should I escalate or move to an incident bridge?

Support commitments reduce time spent finding the right person, curb duplicate reports, and set consistent expectations. They also help the platform team measure support capacity rather than measuring API uptime alone.

### 1.1. Support Is Part of the Platform Product

An IDP capability is incomplete if developers only know how to use it when everything works normally. The product needs:
- Onboarding docs and common self-troubleshooting guides.
- Service status and maintenance notices.
- A channel for routine support questions.
- A prioritized channel for reporting incidents.
- On-call or escalation for critical outages.
- Guidance for security incidents and data exposure.
- A way to track tickets and receive updates.
- A process to close incidents and share post-incident reviews when appropriate.

### 1.2. Publish Within the Right Scope

An IDP has many capabilities with different criticality levels. The portal may require business-hours support; the production provisioning API may require after-hours on-call; sandbox environments may only have best-effort support. Do not lump everything under one blanket commitment.

For example:
- Portal and service catalog: usage support during business hours, widespread incidents have escalation.
- Production provisioning: 24x7 on-call for high-severity incidents if full coverage is established.
- Template catalog: business-hours support; template bugs have workarounds or rollbacks.
- Sandbox/preview environments: business-hours support, no after-hours restoration commitment.
- Security incidents: dedicated reporting path and immediate escalation per security response policy.

## 2. Distinguishing Types of Commitments

Related terms cannot be used interchangeably.

| Term | Meaning | Example |
|---|---|---|
| Service hours | Time window during which the capability is available or maintained | Portal available 24x7 |
| Support hours | Time window during which staff accept routine support requests | Mon–Fri, 09:00–17:00 ICT |
| On-call coverage | Time window during which assigned staff receive pages and handle incidents | 24x7 for severity 1 |
| Initial response target | Target from receiving a valid report until someone acknowledges and starts triage | P1: 15 minutes |
| Triage target | Target to determine scope, severity, owner, and next steps | P2: 30 minutes |
| Mitigation/restore target | Target to restore the capability or reduce impact | Per SLO/incident playbook |
| Resolution target | Target to resolve root cause and close the issue | May exceed restore time |
| SLA | Formal service agreement between parties with agreed scope and consequences | Availability commitment under internal agreement |
| SLO | Measurable operational objective for a service | 99.9% availability over measurement window |
| OLA | Operational agreement between internal teams supporting an SLA/SLO | Identity team responds to dependency incidents |
| UC | Contract with an external vendor or provider | Cloud provider support plan |

### 2.1. Service Hours Are Not Support Hours

An API may run 24x7 while the support team only staffs 08:00–18:00. If the API goes down at midnight, users need to know which incident severities trigger on-call. Conversely, a capability may operate on a schedule—such as test environments shutting down off-hours—even if a support desk accepts tickets.

### 2.2. Response Time Is Not Resolution Time

Initial response is the time for a human or support system to confirm receipt, assign an owner, and begin triage. It does not mean the bug will be fixed within that window.

Resolution depends on root cause, dependencies, providers, and complexity. Publish separately:
- Acknowledgement/initial response.
- Triage or first update.
- Mitigation/restore objective if grounded in reality.
- Update cadence while an incident remains open.
- Resolution expectation or next review status.

Do not promise "resolved in 1 hour" if the team does not control the provider, data recovery, or approval-gated changes.

### 2.3. Target, Commitment, and Guarantee

An internal target is an operational goal used to measure and improve. A commitment is what the organization publicly commits to deliver within a defined scope. A guarantee or SLA may carry formal consequences. Documentation must clearly state which type is being published.

For instance, a 15-minute P1 initial response target does not automatically mean every P1 is resolved in 15 minutes. If it is only an internal target, label it accurately as a target and specify how it is measured.

## 3. Support Model by Capability

The service catalog should publish a support profile for each capability or service. A minimum profile includes:
- Service/capability name and description.
- Business criticality and supported environments.
- Service owner and support owner.
- Support hours and timezone.
- On-call coverage by severity.
- Self-service, ticket, chat, and emergency page channels.
- Severity definitions.
- Initial response/triage targets.
- Update cadence.
- Escalation path.
- Dependencies and external support limitations.
- Maintenance windows and status page.
- Links to runbooks, known issues, and recovery guidance.

### 3.1. Example Support Profile Matrix

| Capability | Service hours | Routine support | After-hours incident |
|---|---|---|---|
| Developer portal | 24x7 if platform is designed for continuous operation | Business hours | P1/P2 per on-call policy |
| Service catalog | 24x7 read access | Business hours | Widespread incidents by severity |
| Provisioning API | 24x7 or per capability contract | Business hours | P1/P2 on-call if published |
| Template catalog | Per portal/repository availability | Business hours | Best-effort except widespread incident |
| Shared identity integration | Per dependency contract | Business hours | Escalate by security/availability severity |
| Sandbox/preview environments | May have active schedules/TTL | Business hours | No default after-hours restore |
| Production deployment path | Per deploy schedule and runtime service | Business hours | P1/P2 per service on-call |
| Documentation | Usually accessible 24x7 | Business-hours feedback channel | Incident if wrong info causes severe impact |

This table is a design example. Each organization must substitute its real schedules and coverage.

### 3.2. Service Owner and Support Owner

The service owner owns outcomes, roadmap, SLOs, and product decisions. The support owner organizes intake and coordinates requests. Both roles may sit in the same team, but responsibilities must be stated clearly.

For shared dependencies, the platform team can act as the intake front door, then coordinate with identity, network, cloud foundation, or security teams. Developers should not have to navigate an internal org chart to report a failure.

### 3.3. Support Boundaries

Clearly publish what the platform team supports and what consumers own:
- Platform manages APIs, workflows, standard templates, provider integrations, and shared runtimes.
- Service teams manage application code, application configuration, and business logic.
- Cloud foundation manages accounts/landing zones/foundational networking.
- Security team manages security incidents and policy authority.
- Vendors/providers handle defects in external services under their support plan.

Boundaries must never be used to bounce tickets back and forth. The front door accepts the report, retains coordination ownership, and brings in the right resolver group.

## 4. Defining Service Hours and On-Call Schedules

A support schedule must specify exact days, hours, timezone, holidays, and what happens when no staff are on duty.

### 4.1. Routine Support Hours

A clear statement can read:

> Routine support: Monday through Friday, 09:00–17:00 Vietnam Time (ICT, UTC+7), excluding company holidays. Tickets submitted outside these hours are picked up on the next business day.

Specify:
- Applicable days.
- Start/end times.
- Timezone and UTC offset.
- Holiday calendar.
- How response clocks are calculated for off-hours tickets.
- Which channels are monitored during these hours.
- Maintenance or support blackout windows if any.

Avoid vague terms like "office hours" because different countries and organizations interpret them differently.

### 4.2. On-Call Coverage

On-call assigns personnel responsible for receiving alerts/pages after hours. Publish:
- Which capabilities have on-call.
- Which severities trigger pages.
- Primary and secondary responders.
- Escalation if unacknowledged.
- Incident commander or duty manager.
- Shift handoff procedures.
- Emergency access permissions.
- Backup if primary does not respond.
- Procedure when the paging system fails.

Do not advertise "24x7 support" simply because 24x7 monitoring exists. Monitoring detects issues; on-call coverage ensures someone is woken up and able to act.

### 4.3. Schedules by Severity

A model can be used:
- P1: 24x7 page primary on-call; escalate to secondary/incident commander if unacknowledged.
- P2: 24x7 or service-specific coverage if impact is high and spreading.
- P3: handled in support hours via queue.
- P4: handled best-effort or via backlog.

The model must match staffing and service criticality. Do not use P1 for every blocked request; excessive paging causes on-call fatigue and degrades response to real incidents.

### 4.4. Follow-the-Sun and Multiple Timezones

If supporting across regions, define handoff times and regional owners. Avoid gaps between shifts or two teams both assuming the other is on-call. Record timestamps in UTC in incident records while displaying local timezones to reporters.

### 4.5. Maintenance Windows

Publish:
- Recurring maintenance schedules.
- Advance notice periods.
- Affected capabilities.
- Expected degradation.
- Workarounds.
- Point of contact if maintenance exceeds planned impact.
- How to distinguish announced maintenance from unplanned incidents.

A maintenance window does not automatically waive responsibility if a change causes an outage exceeding the announced scope.

## 5. Classifying Severity by Impact and Urgency

Severity reflects the degree of impact on users and services. Priority may also account for deadlines, business criticality, or coordination needs. Consistent definitions are needed so reporters and support teams do not assign severity arbitrarily.

### 5.1. Assessment Factors

- **Impact:** number of developers, teams, services, or environments affected.
- **Criticality:** whether production workloads, release deadlines, or business processes are impacted.
- **Scope:** one user, one team, one region, or the entire platform.
- **Availability:** whether the capability is unusable or merely degraded.
- **Data/security:** whether there is data loss, secret exposure, or isolation breach.
- **Workaround:** whether a safe alternative path exists.
- **Urgency:** time before impact becomes more severe.
- **Duration:** how long the issue has lasted and whether it is spreading.

### 5.2. Example Severity Matrix

| Level | Description | Example | Intake handling |
|---|---|---|---|
| P1 Critical | Multiple teams or production workloads severely impacted; no safe workaround; or severe security/data incident | Widespread production provisioning halt; credential compromise; cross-tenant exposure | 24x7 page, incident command, and frequent updates |
| P2 High | Critical capability degraded; multiple services/teams impacted; limited or risky workaround | Widespread production deployment failure; identity integration broken for a domain | On-call per published coverage or fast escalation |
| P3 Medium | Limited impact; workaround exists; no immediate risk of spreading | Single template bug; one team unable to create sandbox | Ticket queue during support hours |
| P4 Low | Questions, enhancement requests, or minor non-blocking bugs | Need extra field in catalog; unclear docs | Backlog or support queue |

Severity must be confirmed by the support/incident lead. Reporters may suggest a level, but the incident commander has authority to adjust it as evidence emerges.

### 5.3. P1 Is Not Just "Very Urgent"

P1 requires objective criteria. A developer hitting an error in a sandbox may feel urgency due to a personal deadline, but that does not make it a platform-wide critical incident. Conversely, a silent secret exposure bug can be P1 even with few tickets.

### 5.4. Security Incidents Have a Separate Path

Suspected credential compromise, secret exposure, cross-tenant access, malicious activity, or data exfiltration must use the security incident path. Never post secrets, tokens, personal data, or exploit details in public chat channels. Security channels must support confidential reporting and escalation under incident response policy.

### 5.5. Reclassifying Severity

Severity can be raised or lowered as new data arrives:
- Raise when scope expands, workarounds fail, or data/security impact emerges.
- Lower once impact is contained and service stabilizes.
- Record who decided, timestamp, and rationale.
- Notify the reporter and resolver groups of severity changes.

## 6. Designing the Incident Reporting Path

The incident reporting path must be simple enough for developers to find while systems are failing. A good path has a clear front door, capability-based routing, and severity-based escalation.

### 6.1. Intake Channels

| Channel | Used for | Limitations to publish |
|---|---|---|
| Service portal/support form | Questions, routine bugs, trackable requests | Do not use for P1 if form does not page |
| Ticketing system | P3/P4, requests needing history and SLA/targets | May only be processed during support hours |
| Support chat | Quick questions, confirming known issues, in-hours coordination | Chat does not replace tickets when long-term tracking is needed |
| Incident hotline/page | P1/P2 per coverage | Use only when impact meets criteria; needs backup path |
| Status page | Viewing status and updates on confirmed incidents | Usually read-only, does not replace reporting |
| Security reporting channel | Secret exposure, credential compromise, suspicious access, or data incidents | Requires confidentiality and restricted recipients |
| Email support | Questions or tickets if integrated into queue | Does not guarantee immediate paging unless engineered as an emergency channel |

State which channels are monitored by hour, which create tickets, which wake on-call, and how to make contact when the primary support tool itself is down.

### 6.2. One Front Door for Developers

Developers should have a single starting point such as a "Get help" button in the portal or a short support URL. The front door asks for capability, environment, and impact, then routes to the resolver group. Reporters should not have to know whether the bug is in the API, Kubernetes, IAM, or cloud network.

During widespread incidents, multiple tickets can link to one parent incident. Each reporter still needs an incident ID or tracking link so they do not have to resubmit information.

### 6.3. When the Portal or Ticketing System Is Down

Publish an independent fallback:
- Staffed emergency hotline or page channel.
- Status page hosted outside the failing system.
- Monitored backup email or form.
- Instructions to report via service owner/on-call when primary tools are unavailable.

Fallbacks must be tested periodically. Never host the only reporting instructions solely inside a portal that can go down.

### 6.4. Channel by Severity

- P1: use emergency page/hotline; after paging, create or link an incident record.
- P2: use escalated ticket or page per support profile.
- P3: create a ticket and supply evidence.
- P4: submit a request/feedback to the backlog.
- Security incident: use designated confidential channel; avoid sharing sensitive details in general chat.

## 7. Required Information in an Incident Report

A good report shortens triage time. Forms should not demand hard-to-find fields from developers, but must capture enough data to determine scope and reproduce the issue.

### 7.1. Core Fields

- **Summary:** one sentence describing the symptom.
- **Capability:** portal, catalog, provisioning, template, identity, runtime, deployment, or shared service.
- **Environment:** production, staging, development, sandbox, or preview.
- **Service/team:** service name and owner if known.
- **Impact:** who and how many workloads/teams are affected.
- **Started at:** start time with timezone.
- **Frequency:** continuous, intermittent, or one-time.
- **Expected behavior:** what the user expected.
- **Actual behavior:** what actually happened.
- **Error/correlation ID:** request ID, operation ID, trace ID, or job ID.
- **Recent changes:** deployment, policy, template, or configuration changes near failure time.
- **Workaround:** what was tried and its result.
- **Suggested severity:** severity proposed by the reporter.
- **Contact:** person able to provide further details.

### 7.2. Additional Information by Capability

| Capability | Useful evidence |
|---|---|
| Provisioning | Request ID, operation ID, resource type, provider account/region masked per policy |
| Deployment | Pipeline run ID, commit SHA, artifact digest, environment, and failing stage |
| Identity/access | Appropriate principal ID, tenant, role/binding, and timestamp; do not send tokens |
| Kubernetes/runtime | Cluster/namespace, workload name, events, pod conditions, and traces |
| Template/catalog | Template ID/version, generated repository, or catalog entity ID |
| Network | Source/destination, protocol, port, DNS result, and timestamp |
| Database/storage | Resource ID, operation status, non-sensitive endpoint metadata, and error code |
| Cost/quota | Resource/profile, quota scope, requested amount, and quota decision ID |

### 7.3. Do Not Send Secrets or Sensitive Data

Incident reports must not contain:
- Passwords, access tokens, refresh tokens, or private keys.
- Secret values or connection strings with credentials.
- Unnecessary customer data or production payloads.
- Excessive personal data.
- Full exploit code in routine support channels.

If evidence might contain secrets, use secure upload or the security channel. Support teams need redaction guidelines and procedures for handling credentials accidentally submitted by reporters.

### 7.4. Example Incident Report

An incident report might contain the following fields:

- Summary: Provisioning request remains in Pending.
- Capability: provisioning-api.
- Environment: production.
- Service: orders-api.
- Affected teams: 3.
- Affected services: 7.
- Production deployments blocked: yes.
- Workaround available: no.
- Started at: 2026-12-01 02:15 UTC.
- Frequency: continuous.
- Expected: database provisioning completes and returns resource ID.
- Actual: operation remains Pending for 25 minutes.
- References: request ID, operation ID, and trace ID.
- Recent changes: provisioning worker release at 01:55 UTC.
- Suggested severity: P1.

This is illustrative data. Real forms must validate schemas, mask account identifiers if policy requires, and automatically attach user/team identity from trusted sources.

## 8. Response and Update Commitments

Response targets must be measurable, understandable, and tied to intake channels. A target is meaningful only with clear start timestamps, end timestamps, and pause/resume rules.

### 8.1. Example Response Targets

The table below is an example for a platform with 24x7 P1 on-call and a business-hours support desk. It is not a default commitment for every organization.

| Severity | Initial response target | Triage/owner target | Update cadence while active |
|---|---:|---:|---|
| P1 | 15 minutes, 24x7 | 30 minutes | 30 minutes or upon major change |
| P2 | 30 minutes within published coverage | 1 hour | 60 minutes |
| P3 | 4 business hours | 1 business day | Every business day or upon progress |
| P4 | 1 business day | 3 business days to classify/backlog | By milestone or backlog review |

Replace numbers with targets the organization can actually meet. If P2 is only supported during business hours, state clearly that off-hours tickets start counting at the beginning of the next business day.

### 8.2. Defining the Response Clock

A measurement policy must define:
- Does the clock start when the ticket is created or when minimum info is supplied?
- Which channel holds the authoritative timestamp?
- How are tickets submitted outside support hours timed?
- Does an automated acknowledgement count as initial response?
- Does the clock pause while waiting on the reporter for extra data?
- Does the clock keep running when transferring resolver groups?
- How are duplicate tickets linked to the parent incident?

It is recommended to measure initial response when a responsible human confirms the ticket, gives a preliminary severity, and states next steps. Auto-replies confirming receipt are not substantive responses.

### 8.3. What the First Response Should Contain

A helpful first response should state:
- Incident/ticket ID.
- Person or team picking it up.
- Preliminary severity.
- Capability and scope under investigation.
- Any missing information.
- Next update time.
- Known workaround or temporary advice.

### 8.4. Update Cadence

During open incidents, users need to know when the next update arrives, even if root cause is still unknown. Each update should include:
- Current status: investigating, identified, mitigating, monitoring, or resolved.
- Current scope and impact.
- Changes since the previous update.
- Workaround or action developers need to take.
- ETA only if grounded; if unknown, say so.
- Next update time.
- Link to incident record/status page.

Do not leave users repeatedly asking "any update?" in chat.

### 8.5. When Targets Are Missed

If a response target is missed:
- Escalate to the support lead or duty manager.
- Record the reason: staffing, routing, paging failure, ticket volume, or missing owner.
- Notify the reporter of status and next update.
- Create an action item if it is a recurring issue.
- Do not alter timestamps or severities to make metrics look good.

## 9. Incident Lifecycle and Responsibilities

An incident process needs clear states, owners per stage, and transition criteria.

~~~mermaid
stateDiagram-v2
    [*] --> Reported
    Reported --> Acknowledged
    Acknowledged --> Triage
    Triage --> Investigating
    Triage --> Monitoring
    Investigating --> Identified
    Identified --> Mitigating
    Mitigating --> Monitoring
    Monitoring --> Resolved
    Resolved --> Closed
    Investigating --> Escalated
    Escalated --> Investigating
    Monitoring --> Investigating
    Closed --> [*]
~~~

### 9.1. Reported

The intake system generates a ticket/incident ID, timestamp, channel, and reporter identity. If an existing incident is detected, link it to the parent incident.

### 9.2. Acknowledged

A person or resolver group confirms ownership. For P1, acknowledgement must activate incident command and page required roles.

### 9.3. Triage

Determine capability, scope, severity, affected services, owner, and first investigation steps. Triage also checks whether the incident involves security, data integrity, or vendor dependencies.

### 9.4. Investigating

Gather logs, traces, metrics, deployment history, and provider status. Designate a technical lead and record hypotheses/evidence. Restrict production changes outside the incident plan.

### 9.5. Identified and Mitigating

Once a likely cause or containment measure is found, record evidence and risk. Mitigation may be a rollback, disabling a feature, pausing a workflow, failing over, or providing a workaround.

### 9.6. Monitoring

After mitigation, observe error rates, queue backlogs, operation success, latency, and user reports. Do not close an incident based on a single successful test request.

### 9.7. Resolved and Closed

Resolved means the capability has been restored per defined criteria. Closed occurs only after:
- The owner confirms acceptance criteria.
- Reporters or affected teams are notified.
- Evidence and timeline are saved.
- Follow-up/root-cause work has an owner.
- Incident record links relevant changes/PRs/problem records.

Root cause analysis can continue after an incident is resolved. Do not keep a service incident open indefinitely just because long-term improvement actions are not yet finished.

## 10. Escalation Paths and Incident Command

Escalation defines who gets called next when an incident exceeds the current resolver's capacity, goes unacknowledged, or requires decisions beyond technical authority.

### 10.1. Escalation Levels

| Level | Role | Trigger | Responsibility |
|---|---|---|---|
| L1 | Support/front-door responder | New ticket, routine questions | Acknowledge, gather info, classify, and route |
| L2 | Capability resolver/on-call | Technical error requiring investigation or action | Diagnose, mitigate, and post technical updates |
| L3 | Service owner/platform lead | Large impact, multiple dependencies, or priority decisions needed | Coordinate resolvers, approve changes within authority, allocate resources |
| Incident command | Incident commander/duty manager | P1 or prolonged, multi-team incident | Manage incident, update cadence, escalation decisions, and stakeholders |
| Executive/business escalation | Business owner/technology leadership | Severe or prolonged business impact | Decide trade-offs, business continuity, and org-level messaging |
| Specialist escalation | Security, network, identity, database, vendor | Signs pointing to a specific domain or dependency | Handle domain and supply evidence/ETA |

An incident can engage multiple resolver groups simultaneously. Do not wait for one team to prove fault belongs elsewhere before inviting specialists when evidence points to a relevant dependency.

### 10.2. Escalation Triggers

- No acknowledgement within target.
- Expanding scope or multiple teams affected.
- No safe workaround.
- Incident touches security, data integrity, or compliance.
- Resolver lacks permissions or expertise.
- Failover, rollback, or high-blast-radius change required.
- Dependency/vendor support contract needs activation.
- ETA exceeds target or incident stalls.
- Conflict over ownership or priority decisions.

### 10.3. Paging Policy

Paging requires:
- Severity and service profile.
- Primary responder.
- Retry/escalation timer.
- Secondary responder.
- Incident commander/duty manager.
- Acknowledgement condition.
- Backup channel when paging service is unavailable.
- Audit record for pages, acknowledgements, and escalations.

Do not page the entire team for every alert. Page someone able to act and escalate per policy. Alerts must include a runbook, service identity, severity hint, and evidence link.

### 10.4. Incident Commander

The incident commander coordinates; they are not necessarily the person fixing the bug. Duties:
- Confirm severity and scope.
- Appoint technical lead and communications lead.
- Open an incident bridge when needed.
- Set update cadence.
- Track decisions and action owners.
- Escalate to leadership/security/vendors.
- Decide transitions to monitoring and resolved.
- Ensure the incident record captures timeline and evidence.

### 10.5. Technical Lead

The technical lead organizes investigation and mitigation:
- Break down hypotheses.
- Assign specialists.
- Select safe diagnostic queries and actions.
- Document risks, preconditions, and rollbacks.
- Report technical status to the incident commander.
- Propose restore criteria.

### 10.6. Communications Lead

The communications lead keeps messaging to developers, service owners, and stakeholders consistent:
- Maintain the status page/incident channel.
- Write clear, accurately scoped updates.
- State next update time.
- Link related tickets to the parent incident.
- Avoid disclosing sensitive data.
- Record messages and timestamps.

For small incidents, one person can wear multiple hats. For P1, separate roles so the technical lead focuses on recovery.

## 11. Communication During Incidents

A good reporting path closes the loop with feedback. Reporters need to know their ticket was received, who is handling it, what the impact is, and when the next update arrives.

### 11.1. Communication Channels

- **Incident record:** source storing state, timeline, owners, actions, and evidence.
- **Status page:** broadly shareable information for developers.
- **Incident bridge/chat:** technical coordination and decisions within the response team.
- **Direct notification:** sent to affected service/team owners.
- **Leadership update:** summary of business impact, risk, workarounds, and decisions needed.
- **Security channel:** restricted updates when an incident involves sensitive data.

Do not rely on a chat room as the sole source of truth. Latecomers must be able to read the timeline and decisions from the incident record.

### 11.2. Initial Notification Template

An initial notice should state:
- Incident ID and start time.
- Affected capability.
- Confirmed impact and what remains unknown.
- Current severity.
- Workaround or interim guidance.
- Tracking channel.
- Next update time.

Do not speculate on root cause before evidence exists. State "investigating" when cause is not yet determined.

### 11.3. Progress Update Template

Each update should include:
- Current status.
- Latest scope/impact.
- Findings since the last update.
- Actions in progress.
- Workarounds.
- Risks or pending dependencies.
- ETA if sufficiently grounded.
- Next update time.

### 11.4. Restoration Notification Template

When a capability is restored, communicate:
- Time of mitigation/restoration.
- Verified capabilities and user groups.
- Remaining limitations.
- Actions developers need to take, if any.
- Continued monitoring duration.
- When a post-incident review or root-cause summary will follow.

### 11.5. Audience and Sensitive Information

Developer updates should focus on impact and actions. Resolver updates can contain technical logs/traces per permissions. Security investigations need restricted channels. Never place secrets, exploit details, or customer data on a broadly visible internal status page.

## 12. Coordinating with Dependencies and Vendors

An IDP depends on identity providers, cloud control planes, Kubernetes services, networks, DNS, source control, CI/CD, artifact registries, secret managers, and observability platforms. A support commitment is credible only with dependency coordination.

### 12.1. Dependency Map

The service catalog should record:
- Critical dependencies.
- Dependency owners and support channels.
- Dependency service hours/coverage.
- External support tier.
- Escalation contacts or contract references.
- Known limitations.
- Fallback/degraded modes.
- Dependency status page.

### 12.2. Identifying Resolver Groups

The front door retains incident ownership. Resolver groups are invited based on evidence:
- Identity token issuance failing: identity team.
- Provider API throttling: cloud foundation/provider support.
- Deployment webhook failing: source control/CI platform team.
- DNS resolution failing: network/DNS team.
- Secret fetch failing: secret manager/security platform.
- Worker queue backlog: IDP workflow/platform runtime team.

### 12.3. Vendor Escalation

When opening a vendor case, prepare:
- Shareable provider account/subscription reference.
- Region/service/resource ID.
- UTC timestamp.
- Request/correlation ID.
- Error code and sanitized evidence.
- Business impact and severity.
- Steps already attempted.
- Support plan and case priority.
- Recipient for updates.

Track the vendor case inside the incident record. Never treat an incident as "handed to vendor" without an internal owner.

### 12.4. Degraded Mode and Workarounds

If a dependency is unavailable, the service owner must publish:
- Which capabilities continue working.
- Which capabilities are read-only or paused.
- Which operations must not be retried.
- Which data may be delayed.
- Safe workarounds.
- Resume criteria.
- Who decides failover/failback.

Discourage developers from calling provider APIs directly or using personal credentials to bypass the IDP during an incident if doing so breaks audit, ownership, or policy.

## 13. End-to-End Incident Handling Process

Runbooks should be written as actionable steps with responsible owners and evidence.

### Phase A — Report and Acknowledge

1. Developer selects capability and suggested severity.
2. Support channel generates an incident/ticket ID.
3. Automatically attach reporter, service owner, timestamp, and correlation ID if available.
4. Route per support profile.
5. Responder acknowledges and states next update.
6. If P1/P2, trigger paging and incident command per policy.

### Phase B — Triage and Investigate

1. Determine scope, impact, and environment.
2. Confirm severity and affected teams.
3. Check status page/known incidents to link duplicate tickets.
4. Appoint technical lead and resolver groups.
5. Collect metrics, logs, traces, and recent changes.
6. Assess dependencies and security/data impact.
7. Record hypotheses, evidence, and action owners.

### Phase C — Mitigate and Restore

1. Select the lowest-blast-radius mitigation meeting the goal.
2. Assess preconditions, approvals, and rollback.
3. Announce actions that may affect developers.
4. Execute rollback, failover, pause, or workaround.
5. Verify via health checks and user journeys.
6. Transition to monitoring once restore criteria are met.
7. Update status and next update time.

### Phase D — Close and Learn

1. Confirm capability stability during the monitoring window.
2. Notify reporters and affected teams.
3. Close the incident or move remaining work to a problem record.
4. Save timeline, evidence, and decisions.
5. Conduct a blameless review per severity/policy.
6. Assign action items with owners, deadlines, and verification methods.
7. Update runbooks, support profiles, and known issues.

## 14. RACI for Support and Incidents

A RACI matrix prevents multiple teams from assuming someone else is responsible. The RACI below is an example; adapt it to your actual operating model.

| Activity | Reporter | Support/front door | Resolver/on-call | Incident commander | Service owner |
|---|---|---|---|---|---|
| Report incident | R | A | I | I | I |
| Create incident record | I | R/A | I | I | I |
| Confirm severity | C | R | C | A | C |
| Technical investigation | C | I | R | A | C |
| Select mitigation | I | I | R | A | C |
| Update status | I | R | C | A | I |
| Confirm restore | C | I | R | A | R/C |
| Post-incident review | C | C | R | A | R |
| Follow-up actions | I | I | R | C | A/R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Each activity should have one clear Accountable owner.

## 15. Publishing the Support Profile in the Service Catalog

Support commitments must be easy to find and attached to specific capabilities. The service catalog is the right place for developers to view owners, lifecycle, dependencies, and support contracts before using a service.

### 15.1. Content Displayed to Developers

An internal public support profile should include:
- Capability name and scope description.
- Current status and status page.
- Service owner and support owner or resolver group.
- Service hours, support hours, and timezone.
- Severity definitions and examples.
- Ticket, chat, emergency page, and security reporting channels.
- Initial response/triage targets by severity.
- On-call coverage and paging criteria.
- Update cadence.
- Escalation path.
- Maintenance windows.
- Known limitations and dependencies.
- Links to runbooks, troubleshooting guides, and shareable incident history.

Do not put personal phone numbers or raw credentials on broadly visible pages. Use managed aliases, rotation groups, or paging endpoints.

### 15.2. Effective Support Profile

Profiles need versioning and effective dates. When support hours, owners, or response targets change, the catalog must display the active version and necessary change history. An open incident should retain a snapshot of the support profile active at intake to prevent later disputes over targets.

### 15.3. Example Support Profile Structure

~~~yaml
apiVersion: platform.example.internal/v1
kind: SupportProfile
metadata:
  id: provisioning-api
  version: 2
  effectiveFrom: "2026-12-01"
spec:
  service:
    name: Provisioning API
    owner: platform-provisioning
    criticality: tier-1
  hours:
    service: "24x7"
    support:
      days: ["Mon", "Tue", "Wed", "Thu", "Fri"]
      start: "09:00"
      end: "17:00"
      timezone: "Asia/Ho_Chi_Minh"
      holidays: "company-calendar"
  coverage:
    onCall:
      severities: ["P1", "P2"]
      primary: "platform-provisioning-primary"
      secondary: "platform-provisioning-secondary"
  channels:
    ticket: "idp-support-queue"
    chat: "platform-support"
    emergency: "idp-incident-page"
    security: "security-incident-intake"
  responseTargets:
    P1:
      initialMinutes: 15
      triageMinutes: 30
      updateMinutes: 30
    P2:
      initialMinutes: 30
      triageMinutes: 60
      updateMinutes: 60
    P3:
      initialBusinessHours: 4
    P4:
      initialBusinessHours: 8
  escalation:
    incidentCommander: "platform-duty-manager"
    resolverGroup: "platform-provisioning"
  status:
    page: "internal-status-provisioning"
~~~

This is an illustrative schema, not a mandatory format. Organizations must define contracts, validate fields, manage read permissions, and sync profiles with ticketing/paging systems.

### 15.4. Automated Profile Readiness Checks

Before publishing, verify:
- Owner and resolver group are active.
- Ticket/chat/page aliases exist.
- On-call schedule has primary and secondary responders.
- Emergency channel has been tested.
- Response targets have defined clocks.
- Timezone and holiday calendar are valid.
- Status page is reachable when the portal is down.
- Runbooks and escalation contacts are not stale.

Never publish a support profile with unverified contacts.

## 16. Guiding Developers to the Right Channel

Support paths need short, memorable, and consistent instructions across the portal, CLI help, template READMEs, and service catalog.

### 16.1. Simple Decision Tree

~~~mermaid
flowchart TD
    START[Developer hits an issue] --> SECURITY{Suspected secret, data, or cross-tenant exposure?}
    SECURITY -->|Yes| SEC[Security incident channel immediately]
    SECURITY -->|No| IMPACT{Multiple teams or production severely impacted?}
    IMPACT -->|Yes| PAGE[Emergency page / hotline per profile]
    IMPACT -->|No| WORK{Safe workaround available?}
    WORK -->|No| SEV[Submit ticket and select severity for triage]
    WORK -->|Yes| HELP[Knowledge base or support form]
    SEV --> TRACK[Receive incident ID and follow updates]
    HELP --> TRACK
    PAGE --> TRACK
    SEC --> TRACK
~~~

The decision tree only guides initial channel selection. The support/incident lead still confirms severity and coordinates.

### 16.2. Short Guidance Content

- If a security/data incident is suspected: use the security reporting channel, do not post secrets in chat.
- If multiple teams or production are halted with no workaround: page on-call per support profile.
- If an error is limited to one team but blocks work: create a ticket stating service, environment, and impact.
- If a workaround exists without major impact: use the knowledge base or support queue.
- If it is only an enhancement request: submit product feedback or a backlog request.

### 16.3. After Submitting a Report

Developers should receive:
- Ticket/incident ID.
- Preliminary severity.
- Resolver group.
- Link to status or parent incident.
- Next update time.
- How to add evidence safely.
- Guidance to avoid opening duplicate tickets.

## 17. Metrics for Measuring Support Quality

Support metrics must reflect both speed and quality. Optimizing a single metric in isolation can drive undesired behavior, such as closing tickets quickly while incidents recur.

| Metric | Measurement | Meaning |
|---|---|---|
| Initial response compliance | Tickets responded within target / valid tickets | Ability to meet intake commitments |
| Time to acknowledge | Created-to-human-acknowledgement | Time until someone takes responsibility |
| Time to triage | Created-to-severity/owner assignment | Speed of determining scope and resolver |
| Time to mitigate | Incident start-to-impact reduced | Speed of reducing impact |
| Time to restore | Incident start-to-service capability restored | Speed of restoration |
| Time to resolve | Incident start-to-resolution accepted | Time to full completion |
| Update compliance | On-time updates / due updates | Communication quality |
| Reopen rate | Reopened tickets/incidents / closed | Verification and fix quality |
| Escalation rate | Tickets needing escalation / total | Routing accuracy and L1 capability |
| Misroute rate | Tickets sent to wrong resolver group / total | Catalog/support map quality |
| Duplicate rate | Duplicate tickets linked / total | Communication and incident correlation |
| On-call page volume | Pages by service/severity/shift | On-call load and alert quality |
| No-ack page rate | Pages unacknowledged within target | Coverage and paging risk |
| Customer/developer effort | Number of contacts, repeated info entry | Ease of using the support path |
| Support CSAT | Post-ticket feedback | Perceived support quality |

### 17.1. Segmenting Metrics

Analyze by:
- Capability and service tier.
- Severity.
- Support hours vs. after-hours.
- Resolver group.
- Environment.
- Incident source: monitoring, developer report, provider alert.
- Internal dependency/vendor.
- New services vs. established services.

An aggregate number can hide P1 meeting targets while the P3 backlog grows or a dependency team is consistently slow.

### 17.2. Avoid Metrics That Drive Wrong Behavior

- Do not count auto-replies as human acknowledgements.
- Do not downgrade severity to hit response targets.
- Do not close tickets before verifying restoration.
- Do not measure time-to-resolution while ignoring time-to-mitigate.
- Do not penalize teams for reporting incidents early and honestly.
- Do not optimize for low ticket counts by making reporting channels hard to find.

### 17.3. SLOs and Support Targets Are Related but Different

Availability SLOs measure capability usability. Support targets measure intake and coordination speed when issues arise. A service with a strong SLO can still have a poor support path; conversely, fast support cannot compensate for prolonged outages. Dashboards should place these metrics side by side for an end-to-end view.

## 18. End-to-End Example: Production Provisioning Stuck

Suppose multiple teams cannot create production databases through the provisioning API. Requests stay in Pending, new deployments are blocked, and monitoring detects a growing queue backlog.

### 18.1. Developer Reports the Incident

A developer opens the portal front door, selects Provisioning API and production. The form auto-fills service/team from identity/catalog and requests the request ID and operation ID. The developer reports three teams and seven services affected, no safe workaround, and suggests P1.

If the portal is unreachable, the developer uses the emergency page listed in the support profile. Do not send tokens or secrets in chat.

### 18.2. Support Acknowledges and Triages

Front-door responder:
- Creates an incident ID.
- Links tickets with matching symptoms.
- Confirms preliminary P1 based on impact.
- Pages primary provisioning on-call.
- Sends acknowledgement and next update time.
- Invites an incident commander since scope spans beyond one resolver group.

The technical lead checks queue backlog, worker health, provider error rates, and recent deployments. If signs indicate credential compromise or cross-tenant issues, trigger the security incident path in parallel.

### 18.3. Mitigate and Update

Resolvers identify that a recent worker release caused a subset of operations to stall. The team assesses whether rollback is safe, identifies operations with unknown side effects, and pauses jobs at risk of duplication. The incident commander approves the plan within authority.

The communications lead posts an update:
- Production provisioning is impacted.
- Submitted operations are paused to prevent duplicate resource creation.
- Developers should not resubmit the same requests.
- The team is rolling back the worker and reconciling operation states.
- The next update will follow in 30 minutes.

### 18.4. Verify Restoration

After rollback:
- Queue backlog drops.
- Old operations reconcile against provider request IDs.
- A sandbox test request completes.
- A production canary request completes with a valid resource ID.
- Error rate returns to baseline.
- The service owner confirms developers can resume submitting requests.

The incident moves to Monitoring. After the monitoring window, the status page announces restoration and lists operations users should check. Root-cause work moves to an owned problem record.

### 18.5. Learn from the Incident

The review reveals the support form did not auto-attach operation IDs, the paging route lacked a secondary responder, and the runbook lacked steps for unknown provider outcomes. Action items are assigned:
- Add operation ID to incident intake.
- Test paging fallback.
- Add reconcile-before-retry runbook steps.
- Update the support profile and onboarding guide.
- Re-measure no-ack page rate and time-to-mitigate next quarter.

This example shows how support commitments must connect from developer reporting through resolvers, incident command, status updates, restore verification, and post-incident improvements.

## 19. Publishing, Changing, and Maintaining Support Commitments

The support profile is part of the platform contract. Changing service hours, response targets, or reporting channels affects how developers operate and escalate.

### 19.1. Before Initial Publication

- Identify capability and criticality.
- Assign service owner, support owner, and resolver group.
- Define service hours and support hours.
- Verify on-call coverage.
- Define severities and paging criteria.
- Set initial response/triage targets.
- Define update cadence.
- Test emergency/fallback channels.
- Confirm dependency/vendor coverage.
- Write runbooks and reporter instructions.
- Test from the developer perspective.
- Add the support profile to the service catalog.

### 19.2. When Changing Support Hours or Targets

Record:
- Old and new values.
- Reason for change.
- Affected capabilities and consumers.
- Effective date and timezone.
- Which policy governs open tickets/incidents.
- Alternative channels during transition.
- Approving and notifying owner.
- How to measure whether the change met its goal.

Never update on-call hours in the service catalog while forgetting to update paging schedules or ticket routing.

### 19.3. Periodic Review

Review support profiles on an appropriate cadence, such as quarterly or after major incidents:
- Are contacts and aliases still active?
- Is primary/secondary coverage sufficient?
- Are targets realistically met?
- Is severity being overused?
- Have new dependencies been added without updating the profile?
- Are known issues/runbooks stale?
- Have fallback channels been tested?
- Are developers finding the right reporting path?
- Are misrouted or duplicate tickets increasing?

### 19.4. Ownership When Teams or Services Change

When a service transfers teams, changes owners, or merges capabilities:
- Update catalog owner.
- Transfer support queues and on-call schedules.
- Hand over open incidents.
- Transfer runbooks, alerts, and dependency maps.
- Verify access and break-glass roles.
- Notify consumers of contact changes.
- Retain support profile history.

Never leave a support commitment pointing to a disbanded team or an unmonitored alias.

## 20. Readiness Checklist for the Support Model

Before placing a capability into production or publishing it broadly, verify the following conditions.

### 20.1. Service Ownership

- [ ] Service owner and support owner exist.
- [ ] Resolver group and escalation owner exist.
- [ ] Business criticality and environment scope are defined.
- [ ] Dependency map and owners for critical dependencies exist.
- [ ] Service catalog entry and support profile version exist.

### 20.2. Hours and Coverage

- [ ] Service hours are distinguished from support hours.
- [ ] Business days, hours, timezone, and holiday calendar are stated.
- [ ] Which severities have on-call is clear.
- [ ] Primary and secondary responders have on-call schedules.
- [ ] Paging fallback is tested.
- [ ] Maintenance windows and notices are defined.

### 20.3. Intake and Incident Process

- [ ] Easy-to-find front door exists.
- [ ] Reporting path exists when portal/ticketing is unavailable.
- [ ] Security incidents have a separate channel.
- [ ] Form collects sufficient triage info without requesting secrets.
- [ ] Severity definitions include examples.
- [ ] Incident lifecycle and RACI are defined.
- [ ] Duplicate tickets can be linked to a parent incident.

### 20.4. Response and Communications

- [ ] Initial response targets are defined.
- [ ] Triage/owner targets are defined.
- [ ] Update cadence by severity is published.
- [ ] Response clock defines off-hours and pause/resume rules.
- [ ] Status page/incident record has an owner.
- [ ] Templates exist for initial, progress, and restore updates.
- [ ] Escalation exists when targets are missed.

### 20.5. Measurement and Improvement

- [ ] Dashboards exist for response, triage, mitigation, and restore.
- [ ] Misroutes, duplicates, and reopens are measured.
- [ ] Page volume and no-ack rate are measured.
- [ ] Developer feedback/CSAT is collected.
- [ ] Support profile is reviewed periodically.
- [ ] Post-incident findings have owners and deadlines.
- [ ] Runbooks and contacts are updated after changes.

## 21. Common Anti-Patterns

### 21.1. One Chat Room for All Severities

Chat works for quick questions, but messages scroll away, ownership is unclear, and there is no paging guarantee. Separate support chat, ticket queues, and emergency paging.

### 21.2. Advertising 24x7 Without On-Call

24x7 monitoring does not mean someone is on-call. Only advertise coverage once rotations, backups, paging, and action permissions are verified.

### 21.3. Using "Office Hours" Without a Timezone

Users in other regions do not know when target clocks start. State days, hours, timezone, holiday calendar, and off-hours ticket rules.

### 21.4. Conflating Initial Response with Resolution

A fast response does not prove a service is restored. Measure acknowledgement, triage, mitigation, restore, and resolution separately.

### 21.5. Leaving Developers to Guess the Resolver Team

Developers should not have to understand internal org charts to know whether an error belongs to identity or cloud foundation. The front door retains ownership and coordinates resolvers.

### 21.6. Paging Everything

Page noise causes on-call fatigue and masks real P1s. Use severity criteria, alert deduplication, and routing by service profile.

### 21.7. No Fallback When the Portal Fails

If reporting instructions live only inside the portal, a portal outage breaks the support path. Use an independent status page and emergency channel.

### 21.8. Going Silent Before Root Cause Is Found

Silence makes developers open duplicate tickets and erodes trust. Send updates on the promised cadence, stating what is known and next steps.

### 21.9. Closing Incidents as Soon as Health Checks Turn Green

Health checks may pass while queue backlogs, stale operations, or specific regions remain broken. Verify user journeys, scope, and monitoring windows before closing.

### 21.10. Handing an Incident to a Vendor and Dropping Ownership

A vendor case is one dependency action. The internal incident commander remains responsible for updates and coordination until impact is resolved.

### 21.11. Failing to Update Support Profiles After Org Changes

Stale aliases and schedules stop tickets from reaching resolvers. Review profiles after reorganizations, service transfers, and major incidents.

### 21.12. Gaming Response Metrics by Downgrading Severity

Severity adjustments must be grounded in impact/evidence and audited. Never adjust severity to make SLA/target reports look better.

## 22. Rollout Roadmap for the Support Model

You do not need to deploy every channel and metric at once. Follow these steps to operationalize support commitments and verify each piece.

1. **Inventory capabilities:** list portal, catalog, provisioning, templates, runtime, identity integration, and shared services.
2. **Classify criticality:** determine service tiers, environments, and business impact.
3. **Assign ownership:** appoint service owners, support owners, resolver groups, and escalation authorities.
4. **Define support hours:** document service hours, support hours, timezone, holiday calendar, and maintenance windows.
5. **Define severities:** agree on P1–P4 by impact, urgency, workaround, and security/data impact.
6. **Set response targets:** set acknowledgement, triage, and update targets matching real coverage.
7. **Build intake paths:** create front door, ticket routing, emergency page, and security channel.
8. **Prepare incident process:** align on lifecycle, RACI, incident command, communications, and close criteria.
9. **Publish support profiles:** display in the service catalog, portal, and documentation.
10. **Test fallbacks:** drill portal outages, paging failures, and shift handovers.
11. **Measure:** build dashboards for response, triage, restore, misroutes, duplicates, and page load.
12. **Improve:** review incidents, feedback, and profiles periodically.

Start with a critical capability such as the provisioning API. Dry-run from a developer's perspective, create a sample ticket, run an approved test page, and verify status page updates. Once the front door and escalation work, expand to shared identity, runtime, and other capabilities.

## 23. Example Published Support Commitment for Developers

A short statement can be placed in the service catalog or IDP support page. Values below are samples for organizations to replace with actual data.

> **Provisioning API — Support Profile**
>
> Service hours: 24x7.
>
> Routine support: Monday–Friday, 09:00–17:00 ICT (UTC+7), excluding company holidays.
>
> P1: page on-call 24x7 when multiple teams or production workloads are severely impacted, no safe workaround exists, or a security/data incident occurs.
>
> P2: use an escalated ticket or page per published coverage when a critical capability is degraded.
>
> P3/P4: submit a ticket via IDP Support; handled during support hours and by backlog priority.
>
> Initial response targets and update cadences are published in the service profile's severity table. Response time covers acknowledgement and starting triage; restoration time depends on the incident and dependencies.
>
> When reporting an error, provide capability, environment, service/team, impact, start time, and request/operation ID. Do not send passwords, tokens, secrets, or private keys.
>
> If the portal is unreachable, use the emergency page or backup status page linked in the service catalog. Security incidents must use the separate security reporting channel.
>
> Every incident receives an incident ID and tracking link. Resolvers will communicate severity, owner, and the next update time.

The short notice should link to details: severity matrix, escalation, maintenance calendar, support profile version, status page, and incident reporting guide. Do not leave sample numbers in production without verifying coverage.

## 24. Practical Principles

- Publish service hours, support hours, and on-call coverage separately.
- Explicitly state days, hours, timezone, holiday calendar, and maintenance windows.
- Distinguish initial response, triage, mitigation, restore, and resolution.
- Only advertise 24x7 when rotations, backups, paging, and action permissions are verified.
- Define severity by impact, urgency, workaround, and security/data risk.
- Provide an easy-to-find front door and an independent fallback when the portal fails.
- Retain coordination ownership even when incidents involve dependencies or vendors.
- Require incident reports to include correlation IDs and minimum evidence, never secrets.
- Acknowledge via a responsible human; do not count auto-replies as substantive responses.
- Send updates on the promised cadence, even when root cause is not yet known.
- Use incident command for major incidents and split technical lead/communications lead roles.
- Verify restoration via user journeys, scope, and monitoring windows.
- Attach support profiles to the service catalog and version changes.
- Measure response, triage, restore, routing, page load, and developer effort together.
- Review support profiles after major incidents, reorganizations, or dependency changes.

Publishing support commitments, service hours, and incident reporting paths lets developers know where to reach out, when someone will respond, and what updates to expect. For multi-team IDPs, capability-based support profiles, clear severities, a unified front door, verified on-call, and owned incident lifecycles cut time spent finding the right person, speed up dependency coordination, and preserve trust during platform outages.
