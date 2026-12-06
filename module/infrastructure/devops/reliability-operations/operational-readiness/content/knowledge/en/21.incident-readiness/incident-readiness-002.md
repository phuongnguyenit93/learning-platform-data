# Identifying the Incident Commander, Responders, and Communications Lead

When a production incident occurs, many people often jump in at once: the responder who noticed the alert, engineers familiar with the system, the platform team, the service owner, customer support, and managers who need situational awareness. If everyone investigates simultaneously without clarity on who is coordinating, who is authorized to change the system, and who is responsible for status updates, the response team can easily take duplicate or conflicting actions. One engineer may be rolling back while another continues deploying; multiple people may send conflicting updates; or no one records key decisions.

An incident command structure solves this by clearly establishing roles and decision authority as soon as an incident is declared. At minimum, it separates the **Incident Commander**, the **Technical Lead** (or Operations Lead) coordinating technical/operational work, and the **Communications Lead** managing status updates. For prolonged or complex incidents, a **Scribe**, specialist groups, liaisons, and customer support leads can be added.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, identifying the commander, responders, and communications lead is part of incident readiness before placing a service into production. This learning module evaluates operational readiness from ownership, SLI/SLO, and system capacity through alerting, runbooks, and incident response; therefore, roles must tie directly to service ownership, severity, escalation, and operational evidence. An Operational Readiness Review (ORR) must confirm that when a serious alert fires, everyone knows who commands, who investigates and executes actions, who communicates updates, and how roles hand off across shifts.

## 1. Why role separation matters during an incident

### 1.1. Incidents create multiple parallel workstreams

An incident typically involves at least four parallel workstreams:

- **Coordination:** determining severity, response objectives, priorities, resources, and next decisions.
- **Investigation and remediation:** gathering evidence, testing hypotheses, mitigating impact, and restoring service.
- **Communications:** updating internal teams, leadership, customer support, affected customers, and third parties per policy.
- **Documentation and review:** maintaining the timeline, decisions, actions, evidence, and follow-up items.

One person can cover multiple roles in a small incident, but each responsibility must still be explicitly named. As participation grows, separating roles reduces interruptions for investigators and prevents everyone from issuing directives simultaneously.

### 1.2. Separating the commander from technical responders

The Incident Commander is responsible for coordinating the entire incident: setting objectives, assigning work, managing priorities, resolving conflicts, and deciding escalations. The Technical Lead is responsible for guiding technical investigation, proposing mitigations, and coordinating execution teams.

These two roles collaborate closely but should not default to the same person. The strongest database expert is not necessarily the best person to coordinate the whole incident, update stakeholders, and track resources. Separating roles lets the Technical Lead focus on the system while the Incident Commander maintains the overall picture.

### 1.3. Separating responders from the communications lead

Technical responders need to focus on telemetry, runbooks, hypothesis testing, and controlled changes. The Communications Lead translates technical status into messages suited to recipients: what is affected, what the team is doing, when the next update will arrive, and what actions users should take.

Do not ask an engineer actively performing a rollback to simultaneously draft customer notifications. When there is no dedicated Communications Lead, the Incident Commander must designate a substitute and verify content before publication per policy.

### 1.4. Reducing conflicts and duplicate work

Every participant needs to know:

- Who holds the Incident Commander role.
- Who has authority to assign tasks and change priorities.
- Who owns each workstream or technical component.
- Who approves high-risk actions under the runbook/change policy.
- Who sends updates and which source is the canonical status record.
- Who takes over the incident during a shift change or commander handoff.

A single incident channel, a single timeline, and one designated communications owner keep groups working in sync.

## 2. Core roles

### 2.1. Incident Commander (IC)

The Incident Commander is responsible for the response process, not necessarily for personally finding the technical root cause. Core duties:

- Confirm the incident is declared and validate initial severity.
- Set response objectives based on user impact and risk.
- Assign Technical Lead, Communications Lead, Scribe, and workstream owners.
- Maintain overall situational awareness of scope, status, risks, and resources.
- Prioritize impact mitigation, service restoration, and data protection.
- Coordinate decisions, resolve disagreements, and request approvals when needed.
- Decide or recommend escalation, expanding the response team, and engaging leadership.
- Ensure updates follow cadence and someone records the timeline.
- Confirm closure criteria and transition to follow-up/post-incident review.

The IC must assign tasks with an owner and expected outcome. For example: "Database lead check connection saturation in region-a and report back in 5 minutes with evidence and a load-reduction proposal." That is far clearer than "everyone please look at the database."

The IC should not personally speculate on technical causes or micromanage every command when a capable Technical Lead is in place. Nor should the IC become a bottleneck where every minor question awaits approval; delegate workstreams and define decision boundaries for each owner.

### 2.2. Technical Lead / Operations Lead

The Technical Lead organizes technical and operational work to restore the service. Typical duties include:

- Confirm symptoms and evidence from metrics, logs, traces, and events.
- Break the problem down into workstreams by component or dependency.
- Assign tasks to service, database, network, platform, or security specialists.
- Synthesize hypotheses, verification results, and remediation status.
- Propose rollback, failover, traffic shifting, scaling, or other mitigations.
- Assess technical risk, blast radius, and stop conditions.
- Coordinate with the IC to obtain approval for high-risk actions.
- Verify recovery using SLIs/SLOs and business invariants.

The Technical Lead must distinguish verified evidence from unverified hypotheses. When multiple specialist teams are involved, each group should report in a consistent format: scope checked, evidence, provisional conclusion, actions, and blockers.

### 2.3. Communications Lead

The Communications Lead manages delivering incident information to the right audiences at the right times with the right level of detail. Duties include:

- Maintain clear and consistent incident status.
- Draft internal updates for staff, management, and stakeholders.
- Coordinate with Customer Support/Customer Success to update support guidance.
- Prepare customer notifications or status page updates per policy and approval rules.
- Clearly state known impact, unknowns, ongoing actions, and next update time.
- Avoid publishing unverified root causes or making unsupported recovery time promises.
- Track stakeholder questions and route technical inquiries to the appropriate owner.

The Communications Lead does not infer technical state independently. Content must be confirmed with the IC/Technical Lead and follow legal, security, privacy, or regulatory processes when applicable.

### 2.4. Scribe

The Scribe maintains the timeline and decision log so the response team does not rely on memory. Entries can include:

- Timestamps of alerts, incident declaration, and severity changes.
- Participants, roles, and role handoff times.
- Key evidence with links/source queries.
- Hypotheses tested and outcomes.
- Decisions, decision makers, rationales, and approvals.
- Actions executed, outcomes, and rollback/verification results.
- Stakeholder update milestones and next update times.
- Follow-up items, owners, and deadlines.

The Scribe should write concisely with timestamps and separate facts from interpretations. Never copy secrets, credentials, or sensitive payloads into the timeline. In small incidents, the IC or Communications Lead may maintain the decision log, provided accountability is explicit.

### 2.5. Subject Matter Experts (SMEs) and workstream owners

An SME understands a specific component or business domain: database, networking, Kubernetes, identity, payment provider, data pipeline, or application logic. A workstream owner is responsible for investigating a defined scope and reporting results to the Technical Lead.

An SME can execute actions, but must understand authority limits and approval rules. Never allow multiple SMEs to modify the same component without coordination. For systems with many dependencies, the Technical Lead should divide teams by failure domain and require structured reporting.

### 2.6. Liaisons and stakeholder representatives

For major incidents, liaisons can be designated as points of contact with vendors, cloud providers, the security team, or business groups. They gather updates and relay them to the IC/Technical Lead, preventing multiple people from contacting the same external party with conflicting messages.

Stakeholder representatives help evaluate business impact, customer priorities, or workaround decisions. They should not direct engineers directly unless delegated by the IC.

## 3. Command models by incident scale

### 3.1. Small incidents

For narrow-scope incidents with few participants and low-risk actions, one person may combine IC and Technical Lead; Communications Lead/Scribe may be handled by another person or combined if communications are simple. Even when combining roles, explicitly record who holds each responsibility.

### 3.2. Medium incidents

When multiple specialists are needed or several user groups are affected, separate the IC from the Technical Lead. The Communications Lead can handle internal updates and Support coordination; the Scribe maintains the timeline. The Technical Lead splits workstreams and reports progress periodically.

### 3.3. Large or prolonged incidents

For severe incidents spanning multiple regions, dependencies, or security/data risks, use a clearer structure:

```text
Incident Commander
├── Technical / Operations Lead
│   ├── Application workstream
│   ├── Platform / Infrastructure workstream
│   ├── Database / Data workstream
│   └── Network / Dependency workstream
├── Communications Lead
│   ├── Internal stakeholder updates
│   └── Customer Support coordination
├── Scribe / Timeline owner
└── Liaison / Security / Business representatives
```

This diagram is illustrative. Organizations may merge or rename roles, provided coordination, technical execution, communications, and documentation responsibilities remain covered.

### 3.4. Scaling the structure up and down

As an incident expands, the IC adds roles as needed and designates backups. As the situation stabilizes, workstreams can be reduced and remaining tasks moved to problem management or follow-up. Do not impose a heavy command structure on a minor incident, and do not leave one person carrying everything in a major incident.

### 3.5. Controlled role stacking

One person may hold multiple roles when:

- Incident scale is small with few stakeholders.
- Responsibilities do not conflict in time.
- The person is capable and can maintain the decision log.
- A backup is available if workload increases.

Avoid having the IC simultaneously serve as the sole person executing high-risk technical changes and the sole person publishing customer updates in a major incident. When temporary role stacking is unavoidable, document its limits and triggers for splitting roles.

## 4. Decision authority and responsibility boundaries

### 4.1. IC coordinates; owners make domain decisions within scope

The IC has authority to coordinate work and priorities during the incident. The Technical Lead proposes technical options; the service owner or domain owner confirms impact and business validity; approvers authorize controlled actions per policy. Each organization must define concrete boundaries to avoid mid-incident disputes.

For example, the IC may request an immediate rollback evaluation, but executing a production rollback must still follow change/incident policy, access permissions, and defined safety preconditions. If a runbook pre-authorizes an action at a specific severity, that authority must be pre-approved during readiness.

### 4.2. Sample responsibility matrix

| Activity | Incident Commander | Technical Lead | Communications Lead | Scribe | SME/Owner |
|---|---|---|---|---|---|
| Declaration and severity | Accountable | Provides evidence | Informed | Records timeline | Provides impact |
| Response objectives | Decides/coordinates | Proposes technically | Communicates | Records | Advises on domain |
| Technical investigation | Monitors | Coordinates | Not directly involved | Logs evidence refs | Executes |
| Mitigation | Coordinates/approves per policy | Proposes and oversees | Prepares messaging | Logs decisions | Executes within authority |
| Stakeholder updates | Confirms status | Provides facts | Drafts and publishes | Logs timestamps | Verifies domain accuracy |
| Escalation | Decides | Recommends need | Notifies | Records | Raises blockers |
| Incident closure | Decides | Verifies technically | Sends final notice | Finalizes timeline | Confirms component health |
| Post-incident review | Assigns owner | Technical analysis | Summarizes comms impact | Prepares timeline | Executes follow-up |

The matrix must be tailored to organizational policy. It does not override change approval rules, production access controls, or legal responsibilities.

### 4.3. Handling disagreements

When multiple mitigation options exist, the Technical Lead presents benefits, risks, blast radius, timing, and rollback plans. The IC decides priority within their authority; domain/security owners participate when decisions affect data, safety, or external obligations.

If evidence is still insufficient, select low-risk diagnostic steps or reversible mitigations. Record major disagreements and the rationale behind the chosen option. Do not allow prolonged debate to waste time while impact risks growing; use the defined escalation path.

### 4.4. Authority to halt actions

Any participant who detects an action that could cause data loss, expand an outage, destroy evidence, or violate security policy must alert the IC/Technical Lead immediately. The IC can pause a workstream to reassess. Runbooks should state stop conditions for high-risk actions.

## 5. Triggering an incident and assigning roles

### 5.1. Triggers from alerts or reports

Incidents can be triggered by paging alerts, user error reports, service desk tickets, security detections, provider notices, or internal discoveries. Not every alert corresponds to an incident; confirmation rules should rely on impact, severity, and risk.

### 5.2. Identifying the initial IC

Typically, the primary on-call or scheduled incident lead assumes initial coordination. If that person does not respond within the defined window, escalation moves to the secondary or manager/on-call lead. This roster must be kept current and tested before production.

### 5.3. Calling in roles as needed

When an incident is declared:

1. Confirm incident ID, provisional severity, and affected service.
2. Assign the IC and open the incident channel/bridge.
3. Assign the Technical Lead or technical owner.
4. Assign Communications Lead and Scribe when scale requires.
5. Page SMEs/owners by dependency and failure domain.
6. Identify stakeholders requiring updates.
7. State short-term objectives and next update time.

Do not wait for every role to be staffed before starting impact mitigation. The IC can cover roles temporarily and hand them off as responders join.

### 5.4. Recording roles in one canonical place

The incident record or channel header should display each person's name, role, assignment time, and contact method. When roles change, update immediately so no one takes direction from someone who has handed off.

## 6. Coordinating workstreams and status updates

### 6.1. Assigning tasks with concrete outputs

An incident task should specify:

- A single owner accountable for reporting results.
- Scope and specific question to answer.
- Priority and deadline/checkpoint.
- Permitted actions and safety boundaries.
- Evidence to return.
- Recipient of the findings.

Example: "Network SME check connection errors from gateway to order-api in region-a over the last 10 minutes; return probes, flow logs, and confirm whether packet loss exists; do not alter routes without consulting Technical Lead."

### 6.2. Internal update cadence

The IC can set checkpoints based on severity and pace of change—for instance, every few minutes in a severe incident or at task milestones in a minor one. Do not send filler updates when nothing has changed, but always state the next update time.

The Technical Lead reports concisely: status, new evidence, hypotheses under test, next actions, and blockers. The Communications Lead turns this into stakeholder-appropriate updates.

### 6.3. A single canonical source of status

The incident record is the source of truth for severity, impact, owners, timeline, decisions, and action items. Chat/bridges support real-time coordination, but should not be the sole place holding key decisions. The Communications Lead and Scribe must ensure vital details are captured in the record.

### 6.4. Distinguishing component health from service status

A component may have recovered while the service still has backlogs or unreconciled data. Updates must distinguish:

- Mitigation applied.
- Traffic or functionality partially/fully restored.
- SLIs/SLOs returned to threshold.
- Queues/backlogs and downstream data processed.
- Remaining risks, workarounds, or follow-ups.

Do not declare "fully resolved" simply because a pod turned healthy or an alert resolved.

## 7. Communications Lead role and update templates

### 7.1. Communication principles

Incident communications must:

- Be accurate and grounded in confirmed facts.
- State impact, scope, and affected services.
- Distinguish what is known, under investigation, and undetermined.
- Avoid speculating on root cause or making unsubstantiated recovery promises.
- Include approved workarounds/user guidance if available.
- Specify the next update time or update trigger.
- Use language suited to the audience without exposing security-sensitive details.

### 7.2. Internal updates

Internal updates may include incident ID, severity, service, impact, investigation state, responding teams, decisions needing support, and next update time. Detailed technical specifics should only be shared with appropriately authorized groups.

### 7.3. Customer updates

Customer notifications should focus on affected functions, affected groups/regions if confirmed, estimated start time, temporary measures, and next update time. Exclude internal hostnames, admin IPs, security configs, raw logs, or personal data.

Publishing to a status page or notifying customers must follow organizational approval policy. The Communications Lead drafts and coordinates; the IC/Service Owner verifies facts; legal/security/privacy or customer communications owners engage when the incident falls under special review scope.

### 7.4. Incident update template

```text
Incident: <incident-id>
Status: Investigating | Identified | Mitigating | Monitoring | Resolved
Severity: <severity>
Service/feature: <affected-service-or-feature>
Impact: <what-users-observe-and-who-is-affected>
Started: <time-with-timezone-or-estimate>
Current update: <confirmed-facts-and-actions-underway>
Workaround: <approved-user-guidance-or-none>
Next update: <time-or-condition>
Owner/contact: <approved-contact-channel>
```

This template is a reference structure. Do not fill in a cause unless verified; state "investigating" when evidence is insufficient.

### 7.5. Communicating during security or data incidents

When an incident may involve unauthorized access, secret exposure, or personal data, the Communications Lead must coordinate with security/privacy/legal owners. Restrict details to authorized channels; do not share indicators, user data, or containment measures that could increase risk. Comply with applicable organizational notification workflows and deadlines.

## 8. Documentation, decision logs, and incident timelines

### 8.1. Timeline

A timeline is a timestamped sequence of events—such as alert fired, incident declared, IC assigned, deployment paused, mitigation started, SLI recovered, and incident resolved. Use a consistent timezone and cite sources for key milestones.

### 8.2. Decision log

Every significant decision should capture:

- Timestamp and decision maker.
- Context/evidence at the time of decision.
- Options considered.
- Rationale for the choice and accepted risks.
- Required approvals and approver.
- Re-evaluation or rollback conditions.
- Observed outcome after execution.

Example:

| Time (UTC) | Decision | Owner | Rationale/evidence | Review condition |
|---|---|---|---|---|
| 10:12 | Pause rollout in region-a | IC after consulting Technical Lead | 5xx concentrated on new revision after rollout | Reassess once error rate stabilizes |
| 10:18 | Shift traffic per approved runbook | Service owner/approver | Dependency in region-a has not recovered | Monitor SLIs and data consistency |

These rows only illustrate logging format. Real incidents must record exact actors, timestamps, and evidence.

### 8.3. Separating facts, hypotheses, and decisions

Writing "DB connection acquisition p95 rose to 2 seconds" is an observation when backed by a measurement source. Writing "connection leak may be the cause" is a hypothesis. Writing "pause rollout" is a decision. Mixing these three makes it difficult for post-incident readers to know what was actually confirmed.

### 8.4. Protecting data in incident records

Do not place passwords, tokens, private keys, cookies, personal payloads, or payment data into timelines or chat. Use access-controlled evidence references and redaction. Restrict incident record visibility based on severity and data classification; audit exports/sharing if required by policy.

## 9. Escalation and contacting dependent teams

### 9.1. When escalation is needed

Escalate when:

- Severity or impact exceeds the on-call team's authority or capacity.
- There is risk of data loss, erroneous transactions, or invariant violations.
- Security/privacy indicators appear or forensic evidence preservation is needed.
- Emergency privileges or out-of-runbook changes are required.
- A dependency/provider requires external support.
- The incident drags on, lacks resources, or misses recovery milestones.
- Business/customer decisions require higher authority.

### 9.2. Escalation paths

Contact lists must include primary/secondary, timezones, communication channels, target response times, and escalation conditions. Verify lists before production and after organizational changes. Never rely solely on a group chat with no individual accountable for acknowledging escalation.

### 9.3. Vendor liaisons

Designate a single point of contact to work with each provider so multiple people do not open duplicate cases. Prepare service/account references, timestamps, regions, error codes, and sanitized evidence. Never send secrets, customer data, or raw logs over unapproved channels.

### 9.4. Changing severity

The IC reviews severity whenever scope, duration, SLO burn, or risk shifts. The Communications Lead updates stakeholders under the new severity; the Scribe records the timestamp and rationale. Do not downgrade severity just because alerts temporarily stop firing if backlogs or data risks persist.

## 10. Role handoffs and maintaining command

### 10.1. When the IC rotates off shift or cannot continue

The incoming IC must receive a direct briefing covering:

- Current severity, impact, and status.
- Response objectives and active decisions.
- Evidence, tested hypotheses, and unknowns.
- Workstream owners and active tasks.
- Pending permissions/approvals and risks of upcoming actions.
- Stakeholder update schedule and next checkpoint.

The incoming IC confirms takeover; then update the incident record and channel header. Never leave two people thinking they are in command simultaneously.

### 10.2. Technical Lead handoff

The incoming Technical Lead must receive the list of workstreams, each group's status, actions underway, applied production changes, and verification/rollback steps. Any running commands or active deployments must have clear owners.

### 10.3. Communications Lead handoff

The incoming Communications Lead must know which updates have been sent, which facts are confirmed, which stakeholders are waiting, when the next update is due, and who approves content. Do not re-send stale information as a new update if nothing has changed.

### 10.4. Managing fatigue and shift duration

Prolonged incidents require rotating commanders, engineers, and scribes. The IC monitors workload and requests relief before decision quality degrades. Short, structured handoffs maintain continuity without keeping any individual on duty too long.

## 11. Closing the incident and transitioning to post-incident work

### 11.1. Closure criteria

The IC closes an incident only when defined criteria are met, for example:

- User-facing service has recovered and SLIs are stable over an appropriate observation window.
- Mitigations no longer introduce new risk.
- Queues/backlogs and delayed jobs are cleared or have clear owner plans.
- Critical data is reconciled or tracked in a dedicated follow-up incident.
- Stakeholders received final status updates per policy.
- Workstreams handed off remaining items to owners.

It is not necessary to wait for every long-term action item to finish before closing an incident, but those items must transfer to problem/post-incident tracking with owners and deadlines.

### 11.2. Post-incident review

After the incident, the IC or service owner organizes a review scaled to severity. Use the timeline, decision log, metrics, logs, traces, and change history to understand what happened, what amplified impact, and which controls need improvement. Focus on systems and processes, not blaming individuals.

### 11.3. Action items

Each action item needs a problem description, expected outcome, owner, priority, due date, and verification method. Examples: add an alert for oldest queue age, improve failover runbooks, add backup approvers, or rehearse handoffs. Track to closure and verify effectiveness after implementation.

## 12. Example: Order API error spike in one region

Suppose Order API in region-a experiences rising HTTP 5xx rates and p95 latency breaching its SLO. Region-b remains healthy. An alert pages the primary on-call.

**Activation:** The primary on-call confirms impact, creates the incident record, and assumes the IC role. The IC assigns an application engineer as Technical Lead, an observability/database engineer as workstream owner, and a Communications Lead to update Support and internal stakeholders. A Scribe records the timeline.

**Investigation:** The Technical Lead assigns checks on deployment revisions, database connection pools, and gateway health. Teams post evidence to the single incident channel; the IC maintains focus on restoring the region-a write path and protecting order state. Nobody unilaterally rolls back or shifts traffic outside approved runbook/approval bounds.

**Decision:** After evidence shows errors concentrate in the new revision and the service owner confirms rollback safety, the IC coordinates the rollback per procedure. The Scribe logs the approver, evidence, and timestamp. The Technical Lead monitors error rates, latency, queues, and downstream events.

**Communication:** The Communications Lead sends an internal update: Order API write flow in region-a is affected, region-b shows no similar symptoms, mitigation is underway, and the next update will arrive at the scheduled checkpoint. Customer notifications are sent through approved channels only after facts and scope are confirmed.

**Verification:** SLIs return within thresholds, but the IC requires checking queue backlogs and order state before closure. After the service owner confirms invariants and remaining tasks have owners, the IC transitions the incident to monitoring and then resolved per criteria.

**Post-incident review:** The timeline and decision log feed the post-incident review. Action items include rollback testing, early alerting on connection acquisition, and runbook updates. This example shows each role carrying distinct duties while sharing a single source of truth.

## 13. Sample incident structure and role assignment

Use the following template to standardize an incident record or incident channel header:

```yaml
incident:
  id: <incident-id>
  service: <service-name>
  severity: <severity>
  status: investigating
  impact: <user-and-business-impact>
  declared_at: <timestamp-with-timezone>
  roles:
    incident_commander:
      name: <person>
      assigned_at: <timestamp>
    technical_lead:
      name: <person>
      assigned_at: <timestamp>
    communications_lead:
      name: <person>
      assigned_at: <timestamp>
    scribe:
      name: <person>
      assigned_at: <timestamp>
  workstreams:
    - name: <component-or-domain>
      owner: <person-or-team>
      objective: <question-or-outcome>
      status: active
      next_update: <timestamp>
  communications:
    audience: <internal-or-customer>
    last_update_at: <timestamp>
    next_update_at: <timestamp>
  decisions:
    - id: D1
      owner: <decision-maker>
      evidence: <evidence-reference>
      decision: <decision-summary>
      review_condition: <condition>
```

This is a conceptual template; adapt it to the incident management platform. Do not record unnecessary personal data or secrets in free-text fields.

## 14. Evidence for Operational Readiness Review

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Role definition | Descriptions of IC, Technical Lead, Communications Lead, Scribe, and SMEs | Tabletop participants can explain their responsibilities |
| Ownership/coverage | On-call schedule, primary/secondary, and escalation contacts | Off-hours alert drill verifying acknowledgement |
| Authority | Decision rights, approval boundaries, and stop conditions | Tabletop scenario involving risky rollback/traffic shift |
| Incident record | Template, channel, timeline, and decision log | Create a test incident and verify mandatory fields |
| Communications | Internal/customer update templates, approvers, and cadence | Draft updates from simulated facts and review content |
| Workstream model | Workstream splitting, owners, and checkpoints | Drill involving multiple dependencies simultaneously |
| Handoff | Procedures for transferring IC/Technical/Comms Lead | Simulate shift handoff during an open incident |
| Evidence handling | Redaction, access controls, retention, and evidence references | Inspect records to ensure no secrets/sensitive payloads appear |
| Closure | Resolved criteria, monitoring, and post-incident actions | Drill verifying SLIs and handing off follow-ups |
| Training | Training records, tabletops, and drill schedule | New on-call executes role without author assistance |

### 14.1. Readiness criteria

The incident command structure can be considered ready when:

- IC, Technical Lead, Communications Lead, and Scribe roles are clearly defined.
- Primary/secondary responders and escalation paths exist on the on-call schedule.
- The commander has coordination authority and understands approval boundaries.
- The Technical Lead can assign workstreams and synthesize evidence.
- The Communications Lead has channels, templates, and fact-verification procedures.
- The incident record maintains a unified timeline, decision log, owners, and status.
- Guidelines exist for stacking roles in small incidents and splitting them in major ones.
- Handoff procedures exist for shift changes or commander unavailability.
- Closure criteria, post-incident review, and action tracking exist.
- At least one multi-group scenario has been rehearsed with evidence retained.

If the team knows the role titles but does not know who has decision authority, who sends updates, or who is accountable for documentation, readiness is not met.

## 15. Pre-production readiness checklist

### Roles and ownership

- [ ] Role description exists for Incident Commander.
- [ ] Technical/Operations Lead and SMEs are mapped for critical dependencies.
- [ ] Communications Lead and Scribe (or designated role-stacking owners) are defined.
- [ ] Primary/secondary coverage, on-call schedules, and escalation contacts are in place.
- [ ] Rules exist for role stacking and conditions for splitting roles.

### Decision authority and coordination

- [ ] Severity model and incident declaration triggers exist.
- [ ] Authority/approval boundaries exist for rollback, failover, and risky actions.
- [ ] Stop conditions and escalation paths are defined.
- [ ] Workstreams have clear owners, objectives, checkpoints, and outputs.
- [ ] A single incident record serves as the canonical source of status.

### Communications and documentation

- [ ] Templates exist for internal and customer updates.
- [ ] Approvers are designated for status pages/customer communications.
- [ ] Update cadence or next-update time requirements are established.
- [ ] Timeline, decision log, and evidence logging practices are defined.
- [ ] Redaction rules and incident record access controls exist.

### Handoff and post-incident review

- [ ] Handoff procedures exist for IC/Technical/Communications Lead.
- [ ] Monitoring/resolved criteria and SLI/SLO verification steps exist.
- [ ] Post-incident review and action item tracking exist.
- [ ] Multi-workstream, multi-stakeholder incidents have been rehearsed.
- [ ] Responders know how to contact owners and providers.

## 16. Common mistakes

**Failing to assign an IC.** Everyone works, yet no one holds the big picture. Assign an IC as soon as an incident is declared and record it clearly.

**The IC investigates everything personally.** Coordination stalls and decisions slow down. Delegate to a Technical Lead and workstream owners when staffing allows.

**Engineers send customer updates ad hoc.** Messages may lack confirmed facts or violate policy. Use the Communications Lead and approval workflow.

**No Scribe or decision log.** Timeline and decision rationales are lost. Assign a Scribe or designate who covers the duty.

**Multiple people issuing conflicting directives.** Executors do not know whom to follow. The IC is the central coordination point; workstream owners operate within assigned scope.

**Assigning tasks without concrete deliverables.** Teams report "checking" without driving decisions. Specify questions, evidence, deadlines, and recipients.

**Updates that only say "working on it."** Stakeholders cannot understand impact or next steps. State facts, impact, actions, and next update time.

**Closing the incident as soon as alerts turn green.** Queues, data, or dependencies may still be degraded. Verify SLIs, backlogs, and invariants before closing.

**No formal role handoff.** Two people may think they are in command, or nobody takes ownership. Execute confirmed handoffs and update the record.

**Rehearsing only technical steps.** Teams can fix bugs yet fail to coordinate or communicate. Tabletops must test roles, authority, communications, and scribing too.

## 17. Sustaining incident command and coordination capability

Roles and contacts shift as organizations, architectures, and schedules evolve. Service owners must review primary/secondary coverage, SMEs, approvers, communications owners, and backups. When adding new regions, dependencies, or customer channels, update workstream maps, escalation paths, and communication templates.

Periodically rehearse scenarios with differing impacts: single-region outage, database degradation, queue backlog, data inconsistency, and security incident. Tabletops should feed timed evidence so participants must determine severity, assign roles, delegate work, communicate updates, and execute handoffs. Afterward, measure time to assign IC, time to open bridge, update latency, timeline quality, and number of ownerless decisions.

After real incidents, evaluate whether roles matched incident scale, workstreams were clear, communications stayed consistent, and handoffs were thorough. If one person had to stack too many roles or approvals slowed mitigation, adjust coverage models and policies. Every action item must have an owner, deadline, and verification method.

Service owners own service ownership and impact assessment; Incident Commanders coordinate incidents; Technical Leads guide investigation and remediation; Communications Leads manage messaging; Scribes maintain timelines and decision logs; platform, security, data, and business SMEs provide domain expertise. Incoming handoff recipients must know current role holders and where to view canonical status.

Well-coordinated incident response does not depend on everyone being online simultaneously or having fixed the exact failure before. It relies on clear roles, understood decision authority, owned tasks, accountable communications, and recorded evidence. When these conditions are defined and rehearsed before production, teams coordinate faster, reduce conflicting actions, and preserve stakeholder trust throughout response.
