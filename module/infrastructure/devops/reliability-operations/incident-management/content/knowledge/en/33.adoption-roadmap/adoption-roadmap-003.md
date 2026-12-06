# Minimum Setup for Ownership, On-Call Schedules, Severity, and Coordination Channels

> **Chapter:** Adoption Roadmap  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Goal:** Build a minimum viable incident management capability: every service has a clear owner and backup; on-call schedules and escalation paths exist; a severity model classifies impact; and coordination channels, bridges, and incident records are standardized. This hands-on lesson guides organizations to roll out incrementally, run pilots, measure results, and scale without creating processes heavier than teams can sustain.

The exercises use the hypothetical organization **Northstar Tickets** with the services Booking API, Payment Adapter, Identity, and Notification. All roles, timeframes, thresholds, and data are illustrative examples. In real implementations, replace them with the organization's approved service catalog, business impact, SLOs, on-call policy, security requirements, and authority matrix.

## 1. Expected Outcomes

After this hands-on lesson, you will be able to:

1. Build a service inventory and assign service owners, technical owners, and primary/backup contacts.
2. Identify criticality, customer journeys, dependencies, and support windows for each service.
3. Design an on-call schedule with primary, secondary, escalation, and coverage gap handling.
4. Define severity levels based on impact, urgency, scope, and data/security risk.
5. Establish rules to declare, reassess, downgrade, and close incidents.
6. Define the Incident Commander pool, interim command, and domain decision authority.
7. Standardize incident channels, bridges, canonical records, and status updates.
8. Build minimal service-specific runbooks and escalation paths.
9. Execute phased adoption with owners, deliverables, and exit criteria.
10. Run pilot tabletops and on-call exercises before scaling.
11. Measure coverage, response, ownership, and handoff quality.
12. Maintain governance so on-call schedules, service ownership, and policies stay current.

## 2. What Is Minimum Viable Operability?

A minimal incident management program does not need to start with a complex platform. It must ensure that when an incident happens, responders know:

- Which service is affected?
- Who is accountable for the service?
- Who is on-call and who is the backup?
- When to declare an incident and what severity applies?
- Who holds the coordination role?
- Which channel is used to coordinate and where is the canonical source of truth?
- Who has authority to decide mitigation or rollback?
- When the on-call responder does not respond, who is called next?
- What criteria confirm recovery and who is permitted to close?

If any question lacks an answer that can be found quickly, that is an adoption gap to address.

### 2.1. Required Capabilities

| Capability | Minimum Requirement | Evidence |
| --- | --- | --- |
| Service ownership | Every critical service has an owner and backup | Service catalog |
| On-call coverage | Primary, secondary, or documented fallback | Published rota and test evidence |
| Severity | Impact definitions and escalation | Severity matrix |
| Command | IC pool and interim authority | Role roster and policy |
| Coordination | Chat/channel, bridge, and incident record | Workspace template |
| Decision authority | Who may approve which actions | Authority matrix |
| Runbook | Triage, escalation, stop, and recovery gates | Service runbook |
| Communications | Update cadence and audience | Message template |
| Learning | Review and action ownership | Post-incident review process |

## 3. Phased Adoption Roadmap

A reference 90-day roadmap is proposed. Small organizations can merge phases; large organizations should pilot by service group. Timeframes are not fixed SLAs.

```mermaid
flowchart TD
    A[Days 0-15: Discover and assign owners] --> B[Days 16-30: Define rota, severity and channels]
    B --> C[Days 31-45: Build runbooks and train roles]
    C --> D[Days 46-60: Pilot and measure]
    D --> E{Pilot exit criteria met?}
    E -- No --> F[Fix gaps and repeat pilot]
    F --> D
    E -- Yes --> G[Days 61-90: Expand by service tier]
    G --> H[Quarterly governance and improvement]
```

| Phase | Focus | Output |
| --- | --- | --- |
| Days 0–15 | Discover services, criticality, owners | Service inventory and ownership map |
| Days 16–30 | On-call, severity, escalation, channels | Incident operating model v1 |
| Days 31–45 | Runbooks, role training, templates | Responder-ready service pack |
| Days 46–60 | Pilot, tabletop, measure gaps | Pilot report and action register |
| Days 61–90 | Expand by tier and improve | Rollout plan, dashboard, and governance cadence |

## 4. Step 1 — Build a Service Inventory

Start from business journeys rather than merely pulling a list of repositories or deployments. A journey may span multiple services; the inventory must show which services support the journey and which dependencies are critical.

### 4.1. Minimum Fields

| Field | Content |
| --- | --- |
| Service ID/name | Stable name used in alerts, records, and catalog |
| Business capability | Supported journey/capability |
| Criticality/tier | Criticality level by business impact |
| Service owner | Accountable role for the service |
| Technical owner | Role/team knowledgeable about operations and technical changes |
| Primary/secondary rota | On-call schedule reference |
| Support hours | 24x7, extended hours, or business hours |
| Dependencies | Upstream/downstream and vendors |
| SLO/SLI | Health and user outcome indicators |
| Runbook | Link and version |
| Escalation path | Backup, IC pool, duty manager |
| Data/security notes | Domain owners and access restrictions |
| Last reviewed | Date ownership and content were verified |

Do not store personal contact information in open documents. Use role aliases and link to a protected directory.

### 4.2. Suggested Service Tiers

| Tier | Characteristics | Operational Expectation |
| --- | --- | --- |
| **Tier 0 / Critical** | Disruption causes severe risk to core business, safety, financial/data integrity, or legal obligations | 24x7 coverage, primary+secondary, tested escalation |
| **Tier 1 / High** | Important journey, impacts revenue or large customer share | 24x7 or coverage approved per business risk |
| **Tier 2 / Standard** | Workaround available, limited impact, or hours-based support | Published support window and backup/escalation |
| **Tier 3 / Supporting** | Internal/low criticality, indirect dependency | Business-hours ownership, escalation to platform owner |

Tier does not automatically dictate severity. An incident on Tier 0 can be SEV-3 if there is no user impact; a Tier 2 service can cause SEV-1 if it exposes data or impacts multiple services.

## 5. Inventory Exercise for Northstar Tickets

| Service | Business journey | Sample tier | Owner role | Key dependencies |
| --- | --- | --- | --- | --- |
| Booking API | Hold/confirm booking | Tier 0 | booking-service-owner | Identity, Payment Adapter, database |
| Payment Adapter | Authorize/capture payment | Tier 0 | payment-service-owner | External provider, secrets, network |
| Identity | Login/session | Tier 1 | identity-service-owner | IdP, key store, database |
| Notification | Email/SMS confirmation | Tier 2 | notification-service-owner | Queue, vendor delivery |
| Incident Orchestration | Alert, paging, incident record | Tier 0 support capability | orchestration-platform-owner | IdP, paging vendor, chat, database |

In the submission, learners must identify owner and backup roles for each service, explicitly noting if on-call staff are missing or dependencies lack escalation paths.

## 6. Step 2 — Assign Clear Ownership

The service owner is not necessarily the person on-call every shift. The owner is accountable for ensuring the service has appropriate operations, SLOs, runbooks, capacity, dependencies, and rotas. On-call responders handle alerts during shifts.

### 6.1. Minimum Roles

| Role | Responsibilities |
| --- | --- |
| **Service Owner** | Accountable for health, SLOs, support model, runbooks, and owner coverage |
| **Technical Lead** | Architecture, failure modes, mitigation, and technical recovery |
| **Primary On-call** | Receives initial alert, triages, and engages |
| **Secondary On-call** | Backup when primary does not ACK/is UNABLE or needs assistance |
| **Incident Commander pool** | Coordinates incidents when declared/thresholds are reached |
| **Duty Manager** | Resolves coverage/authority gaps and senior escalation |
| **Scribe** | Timeline, decisions, actions, and handoff |
| **Communications Lead** | Audience, cadence, and approved updates |
| **Domain Owner** | Specialist decisions on payment, data, security, identity, or vendor |

One person may cover multiple roles in a small organization, but you must define when roles must be split due to workload or risk.

### 6.2. Unambiguous Ownership

Avoid generic fields like "Platform team." Record:

- Accountable role/team.
- Primary delegate.
- Backup delegate.
- Authority boundary.
- Escalation if the owner does not respond.
- Review date.

If multiple teams contribute, designate one accountable owner and list contributors. Never create two co-equal service owners without a tie-breaking mechanism.

## 7. Sample Ownership Matrix

```yaml
services:
  - service_id: "booking-api"
    tier: "0"
    business_journey: "booking-and-checkout"
    service_owner_role: "booking-service-owner"
    technical_lead_role: "booking-technical-lead"
    primary_oncall_schedule: "rota/booking-primary"
    secondary_oncall_schedule: "rota/booking-secondary"
    incident_commander_pool: "rota/incident-commanders"
    runbook_ref: "runbooks/booking-api/current"
    support_model: "24x7"
    dependencies:
      - "identity"
      - "payment-adapter"
      - "booking-database"
    escalation:
      no_ack: "booking-secondary-oncall"
      unresolved: "incident-duty-manager"
    last_reviewed: "2026-12-01"
```

This is an illustrative sample. In real environments, schedule references must point to a protected on-call system; never hard-code individuals or phone numbers.

## 8. Step 3 — Design Sustainable On-Call Schedules

An on-call schedule is an operational commitment. Never publish a rota without backups, escalation, and absence handling.

### 8.1. Schedule Components

- Primary: receives initial alerts within service scope.
- Secondary: receives escalations when primary does not ACK, is UNABLE, or needs additional capacity.
- Service owner/technical lead: specialist escalation.
- IC pool: coordinates incidents when thresholds are met.
- Duty manager: handles coverage gaps and authority issues.
- Domain specialist: payment/data/security/identity/vendor per triggers.

### 8.2. Design Principles

1. Match coverage to criticality and business risk, not just service count.
2. Require primary and secondary for critical services.
3. Provide backup for vacation, sick leave, time zones, and concurrent incidents.
4. Set response/ACK windows per policy and applicable labor laws.
5. Define UNABLE and no-ACK branches.
6. Test schedule boundaries, time zones, holidays, and daylight saving time where applicable.
7. Never make one person primary simultaneously for too many critical services.
8. Account for fatigue, workload, compensation, and consent under HR policy.
9. Establish shift-swap and handoff confirmation procedures.
10. Review the rota after every incident involving a coverage gap.

Do not set unrealistic ACK targets or require 24x7 coverage without adequate staffing, compensation, and policy.

## 9. Sample Role-Based Rota

| Service/role | Coverage | Backup | Escalation |
| --- | --- | --- | --- |
| Booking primary | 24x7 schedule | Booking secondary | IC pool |
| Payment primary | 24x7 schedule | Payment secondary | Payment owner + IC |
| Identity primary | Approved support window | Identity secondary | Duty manager |
| Notification primary | Business hours | Platform on-call | Service owner |
| Orchestration primary | 24x7 schedule | Platform secondary | Duty manager |

The table lists only role/schedule aliases. Contact details are resolved through the protected on-call directory.

### 9.1. No-ACK and UNABLE

- **No-ACK:** response window expires without acknowledgement.
- **UNABLE:** responder acknowledges receipt but cannot take ownership.
- **ACK:** confirms receipt of the page.
- **ENGAGED:** has started triage/first actions.
- **OWNED:** has explicitly accepted accountability.

When primary is no-ACK or UNABLE, the system/coordinator pages secondary per policy. If secondary also fails to respond, page the duty manager/next escalation tier. Never treat a delivery receipt as ACK or ACK as engaged.

## 10. Step 4 — Establish the Severity Model

Severity must reflect actual impact and risk, not merely alert names or service tiers.

### 10.1. Evaluation Dimensions

- **Customer impact:** count, percentage, cohort, journey, and workaround availability.
- **Business impact:** revenue, bookings, operational continuity, and contractual obligations.
- **Duration/urgency:** whether impact is growing or stable; time remaining before consequences escalate.
- **Scope/blast radius:** single instance, service, region, multiple services, or entire platform.
- **Data/financial integrity:** unknown transactions, duplicates, data corruption, or loss.
- **Security/privacy:** suspected compromise, unauthorized access, or exposure.
- **Recovery options:** workarounds, failover, rollback, and dependency availability.

### 10.2. Illustrative Severity Matrix

| Severity | Impact Description | Response Model |
| --- | --- | --- |
| **SEV-1 Critical** | Core journey widely unavailable; severe data/financial integrity issue; severe security/privacy event; multiple services/regions affected | Declare immediately, active IC, bridge, and cross-functional response |
| **SEV-2 High** | Key journey significantly degraded; large cohort or multiple dependencies; limited workaround; rapidly increasing risk | IC per policy, primary/secondary, frequent update cadence |
| **SEV-3 Moderate** | Limited impact, workaround available, single service/small cohort | Service owner coordinates; escalate if impact grows |
| **SEV-4 Low** | Minor or internal impact, no critical journey affected | Ticket/service workflow and owner tracking |

Severity definitions must be calibrated via business impact analysis. Never use sample percentages in this document as production thresholds.

### 10.3. Severity Overrides

An incident may require a higher severity even with a small user count if:

- There are signs of unauthorized access.
- Payment/financial outcomes are unknown at risky scale.
- Data integrity is compromised.
- Legal obligations or safety are affected.
- A critical tenant/customer suffers an outage per policy.
- No safe recovery path exists.

Document the override rationale and approving role.

## 11. Severity Declaration and Reassessment

Initial severity may be provisional when evidence is still incomplete. Process:

1. Responder records facts, sources, cohorts, time window, and unknowns.
2. Select initial severity per the impact matrix.
3. Declare/escalate when thresholds are met; do not wait for root cause.
4. IC/service owner reassesses as new impact emerges.
5. Record old/new severity, timestamp, rationale, and approver.
6. Downgrade only when impact drops sustainably and recovery evidence suffices.
7. Close per closure criteria, not merely because alerts resolved.

### 11.1. Reassessment Example

- 09:00: checkout degraded in region-a, provisional severity SEV-2.
- 09:05: region-b also affected, IC reassesses.
- 09:08: payment outcome unknown, Payment/Data Owner opens workstream.
- 09:20: traffic is throttled, user impact drops, but reconciliation remains open.
- 09:40: service SLI stabilizes; incident moves to monitoring per policy.
- Later: data/security residuals have owners and closure review.

## 12. Step 5 — Define Escalation Policy

Escalations require triggers, recipient roles, response windows, fallbacks, and evidence.

| Trigger | Recipient | Expected Outcome |
| --- | --- | --- |
| Primary no-ACK | Secondary on-call | Secondary ACKs and engages |
| Primary UNABLE | Secondary on-call | Ownership transfer |
| Secondary no-ACK | Duty manager/next tier | Coverage assigned |
| Impact hits SEV-1/SEV-2 threshold | IC pool | IC assumes command and opens coordination |
| Payment outcome unknown | Payment + Data Owner | Reconciliation path |
| Security signal | Security Incident Lead | Security workstream and evidence handling |
| Cross-service/region impact | IC + affected service owners | Workstream coordination |
| Vendor dependency failure | Dependency/Vendor Owner | Partner escalation and status |
| Tooling/paging failure | Orchestration Platform Owner | Manual fallback and tooling incident |

Escalation is not broadcasting everywhere. Page only roles with duties, keeping information scoped to audience and access rules.

## 13. Interim Command and Command Continuity

If the primary IC does not ACK or is not yet present:

- Apply interim authority defined by policy.
- Designate an interim lead and scribe.
- Record authority boundaries and start time.
- Page the IC pool/duty manager.
- Maintain bounded coordination.
- Do not self-approve payment, security, data, or destructive actions beyond authority.
- Conduct a read-back handoff when the primary IC joins.

If the organization lacks interim authority, that is a policy gap for the duty manager/leadership to resolve; do not infer authority from seniority.

## 14. Step 6 — Establish Standard Coordination Channels

Minimum required:

| Channel | Used For | Canonical Source? |
| --- | --- | --- |
| Incident chat channel | Fast coordination, alerts, questions, owner/ETA, links | Not the sole decision store |
| Incident bridge | Roll call, situation brief, decisions, and read-backs | Not the sole long-term record |
| Canonical incident record | Severity, impact, facts, timeline, decisions, actions, handoff, closure | Yes |
| Approved stakeholder channel | Status for business/support/customer-facing roles | Per communications approval |
| Restricted security/data channel | Sensitive content, restricted evidence access | Per domain policy |

Every channel uses the same incident ID. Chat and bridge point to the canonical record.

### 14.1. Naming Convention

Example:

- Incident ID: INC-2026-041
- Chat: inc-2026-041-checkout
- Bridge: INC-2026-041 — Checkout degradation
- Record: INC-2026-041 — Incident record

Never include PII, customer names, secrets, or sensitive threat indicators in channel names.

### 14.2. Minimum Status Update

```text
[INC-2026-041] 09:20 UTC
Severity/state: SEV-2 / mitigating
Service: checkout, region-a and region-b
Impact: checkout completion below target; affected cohort under review
Verified: Payment Adapter timeout elevated
Unknown: final outcome for pending payment attempts
Actions: Booking Owner checks route; Payment/Data Owners reconcile
Incident owner: incident-commander
Next update: 09:30 UTC
Record: incident-record/INC-2026-041
```

## 15. Step 7 — Minimum Incident Record and Runbook

An incident record requires:

- Incident ID, service, environment, severity, and state.
- IC/interim lead, scribe, and workstream owners.
- Impact, facts, hypotheses, and unknowns.
- Timeline and evidence references.
- Decision log and action register.
- Communications and next update.
- Handoff, residual risk, and closure.

A minimal service runbook requires:

1. Service purpose/criticality and dependencies.
2. Dashboard/alert links.
3. Triage checks and source validity.
4. PASS/FAIL/UNKNOWN/STALE handling.
5. Severity/escalation triggers.
6. Safe mitigations and authority.
7. Stop conditions and rollback.
8. Recovery gates.
9. Domain contacts via the role directory.
10. Last reviewed/version/owner.

## 16. Step 8 — Clarify Responsibilities With RACI

Minimal RACI example:

| Activity | Service Owner | On-call | IC | Domain Owner | Scribe/Comms |
| --- | --- | --- | --- | --- | --- |
| Maintain service catalog | A/R | I | I | C | I |
| Triage alert | C | R | I | C | I |
| Declare/reassess incident | C | R (initial) | A/R | C | I |
| Coordinate bridge/workstreams | I | C | A/R | C | C |
| Domain mitigation | C | R/C | C | A/R | I |
| Timeline/decision record | I | C | A | C | R |
| Stakeholder update | C | I | A | C | R |
| Recovery verification | A/R | R | C | R/C | I |
| Incident closure | C | I | A/R | C | R |

A = Accountable, R = Responsible, C = Consulted, I = Informed. Tailor to size and policy; each activity has only one accountable role.

## 17. Step 9 — Run a Pilot

Do not scale org-wide before proving the model works on a representative group of services.

Select a pilot with:

- One critical service and at least one dependency.
- Real owners and primary/secondary rotas.
- Measurable dashboards/SLOs.
- Runbooks containing escalation and recovery gates.
- A confirmed IC pool/duty manager.
- Standardized chat/bridge/record templates.
- Observers and dedicated debrief time.

### 17.1. Pilot Exit Criteria

- [ ] Service owner and backup verified.
- [ ] Primary/secondary schedule tested.
- [ ] No-ACK and UNABLE escalations work.
- [ ] Severity matrix understood and consistently applied by responders.
- [ ] IC/interim command properly assigned.
- [ ] Chat, bridge, and record share the same incident ID.
- [ ] Decision/action owners and next updates exist.
- [ ] Runbooks include stop conditions and recovery gates.
- [ ] Tabletop completed without safety violations.
- [ ] Gaps have owners and due dates.
- [ ] Pilot team agrees the operating model is sustainable.

If a critical criterion fails, fix it and re-run the pilot before scaling to a similar tier.

## 18. Detailed Roadmap Days 0–15: Discover and Assign

### Objectives

Know which services need response capability first, who is accountable, and where ownership gaps lie.

### Tasks

1. Select critical business journeys.
2. Inventory services and dependencies.
3. Assign tiers by business impact.
4. Assign service owners and technical leads.
5. Resolve primary/secondary role references.
6. Record support windows and coverage gaps.
7. Identify data/security/domain owners.
8. Record existing runbooks/dashboards.
9. Flag services lacking owners or backups.
10. Report gaps to engineering/operations leadership.

### Deliverables

- Service inventory.
- Ownership matrix.
- Dependency map.
- Coverage gap list.
- Critical service shortlist.

### Exit Criteria

No critical service remains without an assigned accountable owner or escalation contact; gaps that cannot be fixed immediately have owners and due dates.

## 19. Detailed Roadmap Days 16–30: Operating Model v1

### Objectives

Standardize how incidents are declared, classified, paged, and coordinated.

### Tasks

- Approve severity matrix and overrides.
- Finalize primary/secondary/IC/duty rotas.
- Document no-ACK, UNABLE, and no-owner escalations.
- Designate interim command authority.
- Select canonical incident record.
- Create chat/bridge naming and templates.
- Define update cadence by severity.
- Clarify domain authority and approvals.
- Define closure/recovery criteria.
- Review policy with security/privacy/legal/people operations as needed.

### Deliverables

- Incident policy v1.
- On-call rota references.
- Severity/escalation matrix.
- Authority/RACI matrix.
- Channel/record templates.

### Exit Criteria

Responders can answer who pages whom, when to declare, who commands, where to log, and who approves mitigations.

## 20. Detailed Roadmap Days 31–45: Runbooks and Readiness

### Objectives

Enable responders to execute triage, escalation, and recovery without figuring out the system from scratch during an incident.

### Tasks

1. Write service-specific runbooks for critical services.
2. Link alerts to runbooks and owners.
3. Add source freshness and unknown handling.
4. Document stop conditions and rollback readiness.
5. Define recovery gates by user journey.
6. Create templates for incident records, updates, and handoffs.
7. Train primary/secondary responders, ICs, scribes, and communications leads.
8. Verify contact directories and access.
9. Test paging sandbox/no-ACK routes.
10. Prepare tabletop scenarios.

### Deliverables

- Runbook v1 per service.
- Responder quick reference.
- Incident record template.
- Training attendance/role readiness.
- Test evidence.

### Exit Criteria

On-call staff can navigate from an alert to the owner/IC, choose severity, and open the right runbook during a drill.

## 21. Detailed Roadmap Days 46–60: Pilot and Measure

### Objectives

Validate the model on a subset of services and fix bottlenecks before rollout.

### Pilot Drills

- Primary ACK/engage.
- Primary no-ACK → secondary.
- Primary UNABLE → secondary.
- IC unavailable → interim lead/duty manager.
- Cross-service ownership dispute.
- Severity increase and domain escalation.
- Chat/bridge/record coordination.
- Recovery/handoff/closure.

### Measurements

- Route accuracy and page delivery.
- ACK and time-to-engage.
- No-owner duration.
- Time to IC engagement.
- Severity agreement.
- Handoff completeness.
- Runbook usability.
- Safety/authority violations.
- Action closure and effectiveness.

### Deliverables

- Pilot scorecard.
- Findings and risk register.
- Prioritized action plan.
- Go/no-go recommendation.

## 22. Detailed Roadmap Days 61–90: Rollout and Stabilization

Expand by service tier and dependency group:

1. Tier 0 services first.
2. Critical dependencies alongside the rollout.
3. Tier 1 after Tier 0 exit criteria pass.
4. Tier 2/3 using risk-appropriate support models.
5. Each wave has owners, training, rotas, runbooks, and drills.
6. Never mark a service adopted merely because a policy link exists.
7. Confirm adoption only when owner, coverage, severity, channels, and exercise evidence exist.

### 22.1. Rollout Waves

| Wave | Scope | Gate Before Next Wave |
| --- | --- | --- |
| Wave 0 | Platform, Incident Command, shared tooling | Rota/record/channels operational |
| Wave 1 | Tier 0 business services | No-ACK, IC, and domain escalation drills pass |
| Wave 2 | Tier 1 services/dependencies | Ownership and recovery gates pass |
| Wave 3 | Tier 2/3 services | Support hours and escalation clear |
| Wave 4 | Vendor/shared services | Contract escalation and fallback tested |

## 23. Post-Rollout Governance and Ownership

Incident management is an ongoing operating capability, not a one-off deployment project.

### 23.1. Suggested Governance Cadence

| Cadence | Review |
| --- | --- |
| Weekly | Coverage gaps, overdue actions, and open critical incidents |
| Monthly | On-call schedules, alert quality, service ownership changes |
| Quarterly | Severity calibration, IC readiness, tabletops, and runbook reviews |
| After severe incidents | Learning reviews and action effectiveness |
| After major changes | Service/dependency/authority/rota updates |

### 23.2. Accountable Governance Roles

- Incident Program Owner: policy, maturity, and cross-team adoption.
- Service Owners: service catalog, runbooks, SLOs, and rotas.
- Operations Manager: schedules, fatigue, coverage, and escalation.
- IC Program Lead: IC pool, training, and command readiness.
- Tooling Owner: paging, chat-ops, records, and canaries.
- Security/Privacy/Legal: domain-specific requirements.
- People/HR/Legal: on-call policies, compensation, and labor requirements by jurisdiction.

## 24. Adoption Scorecard

| Capability | Not Started | Partial | Operational | Verified |
| --- | --- | --- | --- | --- |
| Service ownership | No owner | Owner but no backup | Owner/backup and dependency map | Reviewed and escalation tested |
| On-call | No rota | Primary only, missing secondary | Primary/secondary/no-ACK | Sandbox drill proves coverage |
| Severity | No matrix | Matrix exists but inconsistent | Responders apply consistently | Calibration/tabletop passed |
| Command | No IC pool | Pool exists but lacks interim policy | IC/interim/duty path | Command handoff drill passed |
| Channels | Fragmented channels | Chat exists without record | Standard chat/bridge/record | Tabletop sync/handoff passed |
| Runbooks | None | Exists but outdated | Owner, stop/recovery gates present | New responders execute successfully |
| Learning | No reviews | Reviews lack actions | Findings/action owners | Effectiveness verified |

Do not use the scorecard to rank teams mechanically. Use it to decide support allocation, prioritize investments, and pinpoint adoption gaps.

## 25. Metrics to Track Adoption

| Metric | Definition | Purpose |
| --- | --- | --- |
| Critical service ownership coverage | Critical services with owner+backup / total critical services | Find unowned services |
| On-call coverage completeness | Scheduled windows with primary+fallback / total windows | Detect coverage gaps |
| Schedule validation rate | Rotas tested in period / rotas requiring test | Validate schedules |
| No-ACK escalation success | No-ACK tests escalating properly / total tests | Escalation reliability |
| Time to IC engagement | Declaration/threshold to IC engaged | Command readiness |
| Severity calibration agreement | Evaluators choosing the same level per case | Severity clarity |
| Handoff completeness | Handoffs with facts/unknowns/decisions/actions/ACK | Continuity |
| Runbook usability | Non-author completes drill successfully | Usability |
| Incident record completeness | Required fields populated / total required fields | Record quality |
| Action effectiveness | Actions meeting acceptance criteria and reducing gaps | Real improvement |
| Repeat ownership gap | Incidents repeating the same ownership failure | Governance effectiveness |

Measure by service tier and over time. Never use MTTR or ACK latency alone to gauge overall incident management quality.

## 26. Sample Minimum Incident Operating Model

```yaml
incident_operating_model:
  version: "1.0"
  program_owner_role: "incident-program-owner"
  default_record: "incident-management-system"
  coordination:
    chat_template: "incident-channel-template"
    bridge_template: "incident-bridge-template"
    canonical_record_required: true
  command:
    ic_pool: "rota/incident-commanders"
    interim_authority_ref: "policy/interim-command"
    duty_manager: "rota/incident-duty-manager"
  severity:
    matrix_ref: "policy/incident-severity"
    reassessment_required_on_impact_change: true
  oncall:
    primary_required_for_tier_0: true
    secondary_required_for_tier_0: true
    no_ack_path: "primary-to-secondary-to-duty-manager"
    unable_path: "secondary-oncall"
  communications:
    status_template: "templates/incident-status"
    next_update_required: true
  governance:
    ownership_review: "monthly"
    rota_review: "monthly"
    severity_calibration: "quarterly"
    tabletop: "quarterly"
```

## 27. Adoption Risk Register

| Risk | Indicator | Mitigation |
| --- | --- | --- |
| Unowned service | Alerts have nowhere to route | Assign portfolio owner and deadline |
| Unsustainable on-call | Fatigue, unstaffed shifts, repeat no-ACK | Review staffing, compensation, and workload |
| Inconsistent severity | Same impact declared differently | Calibrate with business owners and cases |
| IC pool too small | Same few people constantly commanding | Expand pool, train, and add backups |
| Ambiguous authority | Responders wait for approvals or exceed authority | RACI/authority matrix and drills |
| Channel fragmentation | Multiple chats/records without canonical source | Workspace templates and incident IDs |
| Unusable runbooks | Responders must ask authors | Usability tests and owner reviews |
| Domain owners unavailable | Delayed payment/security/data decisions | Specialist rotas and escalation |
| Checkbox adoption | Policies exist but remain untested | Evidence-based exit criteria |
| Metrics drive wrong behavior | Optimizing ACK/MTTR by sacrificing quality | Balanced scorecard and learning reviews |

## 28. Practice Exercise A — Create a Minimum Service Ownership Map

Select at least three services in one business journey.

For each service:

1. Identify the business capability and criticality.
2. Record service owner and technical lead roles.
3. Assign primary/secondary rotas.
4. Record support hours.
5. List dependencies and domain owners.
6. Attach runbook, SLO, and escalation path.
7. Flag gaps and the accountable owner to resolve them.

Outputs: service inventory, ownership matrix, and dependency map.

## 29. Practice Exercise B — Design Rota and Severity

1. Identify Tier 0/Tier 1 services.
2. Design primary/secondary and duty escalation.
3. Check coverage boundaries, absences, and concurrent incidents.
4. Document no-ACK/UNABLE branches.
5. Build an impact-based severity matrix.
6. Add security/data/financial overrides.
7. Run calibration on three hypothetical cases.
8. Record disagreements and policies needing clarification.

Outputs: rota model, severity matrix, and escalation tree.

## 30. Practice Exercise C — Run a 60-Minute Pilot

Scenario:

- T+0: Booking API SEV-2 alert.
- T+3: Primary ACKs.
- T+5: Primary is UNABLE.
- T+7: Secondary takes ownership.
- T+10: Payment outcome unknown.
- T+15: IC is paged and assumes command.
- T+20: Impact spreads to region-b.
- T+30: Payment/Data workstream gets an owner.
- T+40: Service recovers, but reconciliation remains open.
- T+50: Handoff and closure criteria review.

Observers verify service ownership, rota, severity, channels, command, domain authority, records, and handoffs.

Outputs: scorecard, findings, action register, and go/no-go decision.

## 31. Practice Exercise D — Build an Adoption Backlog

Create a three-tier backlog:

- **Must have before pilot:** owners, rotas, severity, IC/duty paths, records/channels, critical runbooks.
- **Must have before rollout:** domain escalation, tested no-ACK, handoffs, recovery gates, training.
- **Improve continuously:** automation, dashboards, advanced metrics, cross-region drills, post-incident analytics.

Each item needs a problem, target capability, owner, due date, dependencies, acceptance criteria, and evidence.

## 32. Deliverables and Rubric

### 32.1. Required Artifacts

1. Service inventory and criticality.
2. Ownership matrix.
3. Primary/secondary/on-call rota model.
4. Severity matrix and overrides.
5. Escalation/authority matrix.
6. IC/interim command roster reference.
7. Channel/bridge/incident record standard.
8. Runbook readiness checklist.
9. 90-day adoption roadmap.
10. Pilot charter, injects, and scorecard.
11. Adoption dashboard/metrics.
12. Risk register and backlog.

### 32.2. Rubric

| Capability | Weight | Passing Standard |
| --- | ---: | --- |
| Service ownership | 20% | Critical services have owners, backups, and dependencies |
| On-call coverage | 20% | Primary/secondary/no-ACK/UNABLE paths are clear |
| Severity/escalation | 20% | Impact-based severity and overrides are applicable |
| Coordination/authority | 15% | IC, interim command, channels, and records are clear |
| Rollout/pilot | 15% | Phases, exit criteria, and evidence exist |
| Governance/metrics | 10% | Owners, cadence, and effectiveness reviews exist |

Mandatory condition: do not consider a service adopted solely because documentation exists; ownership, rotas, escalation, channels, and drill evidence must exist. Never publish a rota lacking backup/coverage approval.

## 33. Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Nobody knows the service owner | Catalog missing or stale | Portfolio owner assigns and updates |
| Primary does not ACK, no secondary | Rota incomplete | Do not roll out critical service; fix coverage |
| Prolonged severity debates | Vague impact definitions | Calibrate with business owners and real cases |
| IC is not paged | Unclear triggers/escalation | Add thresholds and test |
| Multiple channels showing different statuses | No canonical record | Standardize incident IDs and records |
| Teams refuse ownership | Unclear boundaries/dependencies | Separate incident owner and domain owner |
| Rota causes fatigue | Unsustainable staffing/rotation | Review workload and policy |
| Runbooks lack recovery gates | Cover triage only | Add business/data/security verification |
| Pilot succeeds but rollout fails | Other services lack readiness | Roll out by tier and exit criteria |
| Nice metrics yet responders unready | Measuring tooling instead of capability | Add tabletop/usability evidence |
| Overdue actions | No accountable owner | Assign owners and escalate dependencies |
| Adoption fades | No governance cadence | Embed reviews into operating rhythm |

## 34. Key Takeaways

Incident management capability starts with fundamentals that have clear accountability: every critical service has an owner and backup; every shift has a primary, secondary, and escalation path; severity reflects customer, business, data, and security impact; incidents have an IC or interim authority; and everyone knows how to use chat, bridges, and the canonical record. Roll out in phases: inventory and ownership, operating model, runbooks/training, pilot, and then tier-based rollout. Expand only once exit criteria are proven through drills and evidence. Sustain rotas, the service catalog, authority, channels, and runbooks through a governance cadence. Adoption is confirmed not by how many documents are written, but by responders reliably finding the right people, selecting the right severity, coordinating in the right channels, and transferring accountability seamlessly when incidents occur.
