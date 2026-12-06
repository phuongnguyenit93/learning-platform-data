# Setting Up Primary, Backup, and Shift Handover Schedules

An on-call schedule is the mechanism that ensures someone is always accountable for receiving and coordinating a response when a production service encounters an incident. A good schedule clearly specifies who is primary, who is backup, which services are covered, how to contact them, shift start and end times, and how open work is handed over. A schedule is only valuable when assigned responders are qualified, have necessary access, know the runbooks, and can respond via tested channels.

Setting up an on-call schedule is not simply dividing days of the week equally. The team must account for service criticality, number of qualified staff, time zones, holidays, incident load, rest after night shifts, specialist support roles, and fallback mechanisms when a responder cannot reply. If only one person knows how to recover the system, the schedule might list that person every week, yet the service still carries high operational risk.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, the on-call schedule connects ownership, alerting, incident response, and production handover. A service must demonstrate that alerts route to the person currently on shift, a backup exists if primary does not respond, escalation reaches the right owner, and incoming shifts receive full context on open incidents and actions. An Operational Readiness Review (ORR) must inspect the schedule, staff capability, contact tooling, and drill evidence.

## Objectives of an On-Call Schedule

An on-call schedule must ensure four outcomes:

1. **Coverage:** a person or group is always accountable throughout the required support window.
2. **Reachability:** pages reach assigned responders via tested channels, even when primary fails to respond.
3. **Capability:** the on-call engineer has sufficient knowledge, access, and runbooks to verify, mitigate impact, or engage the right specialist.
4. **Continuity:** information about incidents, changes, risks, and open work transfers between shifts without dropping accountability.

Coverage does not mean one person must solve every incident alone. Primary on-call typically handles intake, impact assessment, initial response, and coordination. Secondary on-call or domain specialists assist when needed. An Incident Commander coordinates major incidents under a dedicated process. Boundaries between roles must be documented so people do not assume someone else is handling the issue.

## Roles in the On-Call Model

Role names may vary across organizations, but responsibilities must be clearly separated.

| Role | Primary responsibilities | What should not be assumed |
|---|---|---|
| Primary on-call | Receive first page, acknowledge, assess impact, open incident if needed, execute safe runbook steps, coordinate escalation | Not expected to handle every domain alone or unilaterally approve high-risk changes |
| Secondary on-call | Backup when primary does not respond, is overloaded, or needs extra hands; support investigation and continuity | Not merely a second name on the schedule without ability to receive pages |
| Service owner | Accountable ultimately for readiness, ownership, risks, SLOs, and operational improvements | Does not necessarily take every on-call shift |
| Domain specialist | Support database, network, security, platform, storage, or specific dependencies | Does not replace primary in maintaining incident coordination unless assigned |
| Incident commander (IC) | Coordinate major incidents, assign roles, keep update cadence, and decide escalations within authority | Not assumed to execute technical commands directly |
| Communications lead | Prepare updates for customers, internal teams, or stakeholders per process | Does not independently interpret legal/contractual notification obligations without authority |
| Scribe / incident recorder | Record timeline, decisions, actions, owners, and evidence | Does not delay urgent actions merely to take notes |
| Duty manager / operations lead | Coordinate resources, approve or engage management per policy | Does not replace technical owners in specialist diagnosis |

For small services, one person may wear multiple hats during an incident. As severity rises, split roles so primary is not simultaneously running technical commands, coordinating teams, and updating stakeholders to the point of overload.

### Primary and Secondary Must Both Be Actionable

A secondary responder only matters if they know they are on backup, receive pages or escalations, and hold necessary access. The schedule must specify whether secondary is paged simultaneously, only when primary fails to acknowledge, or on-demand. Paging configuration must match that rule.

Do not notify secondary solely through a channel they do not monitor during shifts. Test scenarios where primary misses a page, loses connectivity, is busy with another incident, or needs a domain specialist. If no secondary exists for a critical service, document the risk, compensating controls, and authorized risk acceptor.

## Defining Coverage Scope Before Scheduling

Before assigning shifts, clarify what level of support the service needs and when. Some systems only need business-hours support; core services may need 24/7; certain components may use follow-the-sun or contractual vendor support.

### Support Coverage Classification

| Model | Scope | Common organization |
|---|---|---|
| Business-hours support | Intake and handling during published business hours | Schedule in local time, ticket queue, and after-hours escalation if applicable |
| Extended-hours coverage | After-hours coverage during defined windows | Morning/evening shifts, primary and backup by time window |
| 24/7 on-call | Someone available to receive pages at all times | Weekly or shift-based rota, primary/secondary, cross-time-zone escalation |
| Follow-the-sun | Teams across multiple time zones pass coverage sequentially | Clear regional handovers, overlap windows, continuous ownership |
| Vendor-supported coverage | Specific components supported by a vendor per contract tier | Document support hours, severities, contact channels, response targets, internal duties |
| Hybrid | Combination of internal on-call, automation, and vendor | Responsibility matrix by service/component and time |

Do not pick 24/7 simply out of habit. Coverage level must be based on criticality, SLOs, impact of unstaffed downtime, contracts, and team capacity. If a service lacks 24/7 coverage, explicitly document after-hours paging conditions and risk management.

### Identifying Covered Services and Dependencies

A schedule may cover a single service or a domain. Define which components primary owns: APIs, workers, databases, queues, schedulers, storage, networks, deployment pipelines, and external dependencies. For dependencies owned by other teams, document routing/escalation instead of assuming primary can fix them directly.

Create a service-to-owner map to answer:

- Which services have dedicated primary on-call rotations?
- Which components are covered by platform/database/network/security on-call?
- If multiple services are affected simultaneously, who coordinates the cross-service incident?
- Which vendors need contacting, via what channels, and during what hours?
- Which alerts go to the service owner, domain owner, or incident commander?
- Are there any single-point dependencies without clear page ownership?

A service may share a rota with a platform team if criticality and skills align, but avoid overloading one team with pages from unrelated services. When multiple services share a primary, calculate total load and concurrent incident capacity.

## Designing the Rota: People, Shifts, and Duration

A rota is the chronological order of on-call assignments. The goal is continuous, fair coverage while maintaining required skills. Choose shift duration based on load, time zones, team size, and recovery time.

### Choosing Shift Length

Common patterns:

- **Weekly:** one primary per week; suitable for small teams with manageable workload; watch for fatigue if night pages are frequent.
- **Daily or 8/12-hour shifts:** suitable for high-volume operations and larger teams; requires more frequent handovers.
- **Follow-the-sun:** each regional team covers its business hours, reducing prolonged night shifts but requiring tight overlap and handoffs.
- **Primary by service, secondary by domain:** service primary takes first response, specialists engage as needed; manage load if multiple services fail at once.

There is no single optimal shift length for every organization. Weekly rotas reduce handover frequency but risk fatigue; shorter rotas limit individual exposure but increase handoffs and coordination overhead. Use page volume, handling time, after-hours incident counts, and responder feedback to adjust.

### Calculating Required Headcount

Rota headcount is not just the number of calendar slots. You need enough qualified people for rotation, leave, training, and unexpected absences. Too small a pool causes high on-call frequency and lack of real backup.

Assess:

- Number of weeks/shifts needing coverage per cycle.
- Number of people who completed onboarding and are certified qualified.
- Shift frequency per person and rest intervals between shifts.
- Vacations, time off, public holidays, and local work calendars.
- Secondary coverage and domain specialist availability.
- Expected page load, concurrent incidents, and ability to pull in extra help.
- Training, shadowing, and ramp-up time before new members can go solo.

Never put un-onboarded staff on primary just to fill a calendar slot. They may shadow an experienced responder, provided primary accountability and page routing remain crystal clear.

### Fairness and Responder Health

Shift distribution must be transparent and account for actual load, not just day counts. A week with heavy night pages is far more taxing than several quiet weeks. Track pages per person/shift, sleep interruption time, compensatory time off, post-major-incident recovery, and readiness to resume normal work.

Sustainable operating principles:

- Provide adequate rest between shifts and after prolonged incidents.
- Do not assume someone coming off a night incident resumes normal daytime work without considering fatigue and policy.
- Maintain backup coverage when primary is sick, unreachable, or must step off shift.
- Avoid stacking multiple heavy rotas onto the same person.
- Require confirmed shift swaps rather than informal verbal agreements.
- Review alert fatigue and on-call load as operational health indicators.
- Empower rota owners to escalate when staffing or load exceeds sustainable limits.

On-call schedules must comply with local labor laws, agreements, and HR policies. Rota owners coordinate with HR/People or management on shift design, comp time, and stipends; engineers should not invent HR rules from technical schedule templates.

## Primary, Secondary, and Escalation Coverage

A basic setup has primary and secondary, while critical systems may require additional specialist or management tiers.

### Reference Escalation Hierarchy

| Tier | Recipient | When triggered | Purpose |
|---|---|---|---|
| Primary | Service primary on-call | Initial page | Acknowledge, triage, start runbook, initial coordination |
| Secondary | Same service/domain backup | Primary fails to acknowledge, needs help, or requests backup | Prevent missed pages and add capacity |
| Domain escalation | DBA, platform, network, security, or specialist | Issue exceeds scope or needs specialized access/expertise | Resolve dependency or specialized risk |
| Incident commander | On-call IC or paged IC | Incident severity warrants coordination | Maintain big picture, delegate, decide escalations |
| Management escalation | Duty manager / service owner / engineering lead | Major or prolonged impact, resource or business decisions needed | Organizational coordination and authorized approvals |
| Vendor escalation | Provider support | External dependency/vendor outage requiring support | Invoke support contract and coordinate remediation |

### Acknowledgement Timers and Escalation Rules

The paging policy must define how quickly primary must acknowledge by severity, when secondary is paged, and when an incident escalates. Exact durations must come from internal incident policy/SLOs—do not copy arbitrary numbers across every system.

Example logic flow:

1. Page goes to primary via paging app and backup channel.
2. If primary acknowledges within policy window, primary owns status updates.
3. If unacknowledged, system pages secondary and/or calls escalation target.
4. If primary acknowledges but cannot resolve, primary engages specialist or IC per severity.
5. If incident escalates in severity, IC coordinates additional roles and stakeholder updates.
6. When another responder takes over, explicitly confirm the new accountable owner.

Acknowledgement only confirms receipt of the page; it does not prove the incident is being handled. The paging system should distinguish delivered, acknowledged, assigned, escalated, and resolved states. Test these states, including cases where a notification was sent but the device failed to receive it or the user could not log in.

### How Does Secondary Receive Pages?

Two common approaches:

- **Simultaneous notification:** primary and secondary both receive the page; secondary knows they are backup and intervenes only if primary does not respond or requests assistance.
- **Escalation-only:** secondary is paged only if primary fails to acknowledge or explicitly requests help.

The choice depends on criticality and interruption cost. Simultaneous notification improves detection speed but wakes more people; escalation-only reduces noise but relies strictly on working timers and fallbacks. Different severities may use different modes.

## Building Schedules and Managing Changes

Schedules must be published in an authoritative source synced with the paging system. Never keep a personal spreadsheet or chat note as the sole source of truth that alerting tools cannot read.

### Fields for Each Schedule Slot

Each slot should include:

- Covered service/domain and environment.
- Role: primary, secondary, specialist, or incident commander.
- Responder and identity in the paging system.
- Start/end timestamps with explicit time zone.
- Paging channels, voice/SMS/app, and fallback method.
- Backup or swap rules.
- Handover owner and handover status.
- Exception notes: holidays, maintenance, or capacity limits.

Store machine timestamps in UTC and display local time zones clearly to users. Avoid entering times without time zones, especially across multi-region rotas or Daylight Saving Time (DST) transitions.

### Process for Creating and Publishing Schedules

1. Confirm coverage windows and service ownership.
2. List qualified primary/secondary responders and domain escalation contacts.
3. Check time off, holidays, training, and overlapping rotas.
4. Assign shifts following fairness rules and rest intervals.
5. Verify no gaps, unintended overlaps, or conflicting multi-slot assignments.
6. Sync the schedule with the paging provider and official calendar.
7. Notify participants and relevant service owners.
8. Require shift acceptance or automated verification per policy.
9. Run test pages to primary, secondary, and escalation targets.
10. Record schedule version, approver, and next review date.

### Shift Swaps and Overrides

Shift swaps require a clear replacement and an update in the authoritative schedule. The current responder remains accountable until the replacement confirms takeover per process. Never rely on private chat messages without updating the paging system.

A swap record should capture:

- Original slot and replacement slot.
- Requester and replacement responder.
- Effective period and time zone.
- Whether associated roles (primary/secondary) also transfer.
- Who approved/confirmed the change.
- Paging/calendar updated and route tested if needed.
- Current handover state and open incidents.

If an on-call responder suddenly becomes unavailable, use the backup/escalation path immediately. Never leave a slot empty while waiting for a manager to edit a spreadsheet.

### Holidays and Special Events

Plan schedules ahead for public holidays, vacations, training, conferences, major maintenance, and risky releases. For follow-the-sun, inspect regional holiday calendars and overlap windows. If one team cannot provide coverage, transfer responsibility to another team via confirmed handover.

Do not assume a vendor or another team will take ownership simply because they have staff working during that window. Support scope, severity, response targets, and access rights must be explicitly confirmed.

## Designing Follow-the-Sun and Cross-Time-Zone Handovers

Follow-the-sun distributes coverage across teams in different time zones to minimize after-hours work while maintaining continuous response. This model only works when handoffs are structured and responsibility never drops into a gap.

### Overlap Windows

Create an overlap window where both outgoing and incoming teams are online to hand over incidents, work, and ongoing changes. The overlap should be long enough to cover critical context without eroding the model’s benefit. If no live overlap exists, use a standardized asynchronous handover template and require explicit acknowledgement from the receiving team.

### Time Zones and DST

Store schedules using named IANA time zones (e.g., `Asia/Ho_Chi_Minh`, `Europe/London`) rather than fixed offsets like `UTC+7` or ambiguous abbreviations. During DST transitions, shift start/end times may shift relative to other regions. Scheduling tools should leverage a time zone database; owners should review transition weeks and verify page routing.

In incident timelines, use UTC to order events across regions; in communications, local times with explicit time zones may be displayed. Never assume a local time maps to the same UTC offset year-round.

### Cross-Region Handoffs

The outgoing team must communicate service health, incidents, decisions, risks, and action owners. Incoming responders must confirm understanding and verify access to continue. For severe active incidents, hold a live overlap or takeover call instead of leaving a static note.

## Shift Handover

Shift handover transfers operational accountability from the outgoing responder to the incoming responder. A good handover ensures the incoming engineer understands current status, what has been tried, remaining unknowns, and next steps. It is a confirmed activity, not merely posting a summary message.

### Minimum Information to Hand Over

| Information category | Content |
|---|---|
| Service health | Availability, latency, error rate, SLO/error budget, and notable dependency status |
| Active incidents | Incident ID, severity, impact, IC/owner, current status, and coordination channel |
| Open alerts | Firing alerts, acknowledged alerts, active silences, or pending investigations |
| Actions in progress | Steps taken, results, next actions, owners, and deadlines |
| Recent changes | Recent deployments, configs, migrations, maintenance, feature flags, and rollbacks |
| Risks/watch items | Capacity trends, queues, certificates, backups, vendors, or data requiring observation |
| Customer/stakeholder | Updates sent, next committed update, and communications owner |
| Access/constraints | Temporary grants, break-glass usage, change freezes, or active restrictions |
| Escalation | Who has been paged, who has not responded, and triggers for next-tier escalation |
| Next checkpoint | Time of next check and completion criteria |

Do not copy raw logs into handovers. Link to incident records, dashboards, timelines, and runbooks with proper access controls. Never include passwords, tokens, secrets, or unnecessary personal data.

### Handover Note Structure

A note may follow this sequence:

1. **Overall status:** service healthy/degraded, SLO status, and affected user scope.
2. **Open incidents:** ID, severity, coordinator, impact, and latest status.
3. **Actions taken:** changes made, results, evidence, and residual risk.
4. **Work to continue:** actions, owners, deadlines, and stop conditions.
5. **Watch items:** non-paging signals requiring monitoring in the new shift.
6. **Recent changes:** relevant releases, configs, or dependencies.
7. **Escalation/contacts:** people contacted and next steps if unresponsive.
8. **Takeover confirmation:** recipient, timestamp, and open questions.

### Synchronous vs Asynchronous Handover

Synchronous handover via a call or live meeting suits active incidents, high-risk changes, or complex states. Asynchronous handover via the incident/ticketing platform suits routine shifts, provided the recipient acknowledges and has a way to ask follow-up questions.

Do not end a shift just because a note was sent. The incoming responder must acknowledge responsibility and the paging system must reflect the active on-call person. If the incoming responder does not appear or fails to acknowledge, the current primary must invoke the escalation path to find a replacement.

### Handing Over Active Incidents

For ongoing incidents, the outgoing responder must summarize:

- Key timestamps and developments since the last update.
- Current impact and unverified scope.
- Hypotheses tested, outcomes, and untested hypotheses.
- Actions executed, impactful commands/operations, and current state.
- IC/service owner decisions and constraints.
- In-flight actions, owners, and deadlines.
- Triggers for next escalation or rollback.
- Next stakeholder update time.

The incoming responder should read back or confirm critical items, especially action owners and stop conditions. For major incidents, the IC should proactively announce the on-call shift change in the incident channel so everyone knows who is coordinating.

## Controlling On-Call Load and Team Resilience

Schedules must be adjusted based on operational data. If primary receives concurrent pages across multiple services, having a secondary on paper is insufficient if secondary is not routed or lacks capability.

### Metrics to Monitor

- Page and incident counts per person, shift, service, and severity.
- After-hours page rate and wake-up count.
- Acknowledgement time, investigation duration, and time needing backup.
- Escalation count to secondary/domain specialists.
- Concurrent incidents and primary overload events.
- Shift swaps, empty slots, or emergency substitutions.
- Handover acknowledgement rate and dropped post-handover actions.
- Responder feedback on runbook clarity and access readiness.
- Rest/comp time taken after prolonged incidents per policy.
- Non-actionable page rate and alert fatigue.

Use these metrics to improve systems and balance load—never use them in isolation to evaluate individual performance. High page volume may stem from an unstable service or noisy alerts; investigate systemic causes before blaming responders.

### When Load Exceeds Capacity

If primary is handling an incident and receives additional pages, apply priority rules and engage secondary. If multiple services share a rota, the IC or duty manager may allocate extra staff. Authorized decision-makers may temporarily route non-urgent pages to tickets or narrow scope briefly.

Never solve overload by muting pages broadly. Identify which alerts require action, group related incidents, and assign owners. Post-incident, review page counts, concurrency, and rota capacity to rebalance.

## On-Call Scheduling Tools and Paging Integration

On-call schedules must sync directly with the paging system. The authoritative schedule may live in a paging provider, incident platform, or integrated scheduling system. Personal calendars help with reminders but should never be the sole source governing production routing.

Verify tool capabilities:

- Does it support primary/secondary and overrides by service/severity?
- Does it handle time zones, holidays, rotations, swaps, and exceptions?
- Can you audit who was on call at any historical timestamp?
- Do page routes update immediately after swaps or overrides?
- Are there unacknowledged escalation timers and provider failure fallbacks?
- Can you run test notifications without waking the whole team?
- Is there an audit log of schedule edits, editors, and effective times?
- Is there an export or API so incident tools can look up current on-call?

### Testing Contact Paths

Tests must confirm:

1. Test page reaches the exact primary on shift.
2. Secondary receives alerts per simultaneous or escalation-only policy.
3. When primary does not acknowledge, escalation reaches the next person within target time.
4. Shift swaps update both routing and calendar.
5. Backup channels work when the primary app is unavailable.
6. Recipients can acknowledge and the system logs state.
7. Holidays and time zone transitions leave no gaps.
8. Outgoing responders stop receiving pages after takeover completes, unless explicitly retained in a support role.

Test pages must target designated test receivers/schedules with advance notice. Never fire unannounced test pages into production rotas without coordinating with on-call staff.

## Responder Access and Capability

Responders need least-privilege access sufficient to perform their duties. Missing access delays incidents; standing overly broad access increases risk. Verify access before placing someone into a primary rotation.

On-call readiness may include:

- Working SSO/MFA and policy-compliant devices.
- Read access to dashboards, logs, traces, and the incident system.
- Access to runbooks, service catalog, and dependency maps.
- Ability to execute approved actions or request JIT access.
- Contact paths for secondary, IC, Security, DBA, platform, and vendors.
- Understanding of severities, SLOs, alert semantics, and escalation policies.
- Completed shadowing or relevant drills.
- Ability to open incidents, maintain timelines, and hand over.

Do not grant permanent admin privileges just because someone is on an on-call schedule. Default to read-only roles and use JIT elevation by action/resource when needed. Runbooks must explain how to request emergency and break-glass access per policy.

### Onboarding New Members into a Rota

A reference onboarding path:

1. Read service overview, architecture, dependency map, SLIs/SLOs, and ownership.
2. Learn the alert inventory, paging routes, severities, and escalation paths.
3. Review runbooks for common scenarios and high-risk operations.
4. Verify access and practice read-only checks in a safe environment.
5. Shadow one or more shifts alongside an experienced responder.
6. Run drills: receive page, acknowledge, open incident, gather evidence, and hand off.
7. Obtain owner sign-off on capability before solo primary shifts.
8. Pair with a mentor/secondary during initial shifts if needed.

Qualification criteria must be service-specific. A generally experienced engineer does not automatically know a specific service’s database recovery procedure or business domain nuances.

## Runbooks and Handovers Must Align with the Rota

A schedule only works when responders can execute the runbook. Runbooks must list the service owner, primary/secondary routes, escalation paths, required permissions, dashboards, verification steps, and recovery criteria. If a runbook references someone who left the team, the rota lacks real coverage.

Synchronization checks:

- Service and team names in alerts match the service catalog.
- Primary/secondary routes match current schedules.
- Runbooks include backup contacts and domain escalation paths.
- Incident templates contain handover, owner, and checkpoint fields.
- Dashboards/traces/logs are accessible to on-call engineers.
- Vendor support details are current and backed by active contracts.
- Break-glass and JIT access workflows function when needed.
- Handover notes link to incident and action records rather than relying on private chats.

After changing a rota, team ownership, or paging provider, test alert routes and update runbooks. After incidents or drills, update guides based on lessons learned.

## Example: Primary/Secondary Rota for a Transaction API Service

Suppose `orders-api` has 24/7 coverage, a pool of onboarded engineers, and domain specialists for database/platform. The weekly rota has one primary and one secondary; database and platform maintain separate rotas. Acknowledgement and escalation timings follow organizational incident policy.

During a normal shift:

1. A high-severity page arrives at `orders-api` primary.
2. Primary acknowledges, checks SLO dashboards, recent releases, and runbooks.
3. If the issue is database-related, primary pages DBA on-call via the defined route while retaining service incident coordination ownership.
4. If primary fails to acknowledge, the paging system pages secondary; if neither responds, escalation routes to the duty manager/IC per policy.
5. If multi-team coordination is needed, an IC is activated and assigns investigators, a scribe, and a communications lead.
6. Before shift end, primary updates the incident record, open actions, and watch items.
7. The incoming primary confirms takeover; schedule/paging routes transition at the effective timestamp.

If a weekend shift has an incident running past shift change, the outgoing engineer does not stay on indefinitely by default. They hand over to the incoming primary via a confirmed call; the IC announces the new coordinator and action items transfer owners. The outgoing engineer may remain to assist if requested, with a clearly defined role.

## Sample On-Call Schedule and Handover Record

The YAML below illustrates rota structure and handover records. It is not a mandatory schema for any specific paging provider.

```yaml
on_call_schedule:
  service: orders-api
  timezone: Asia/Ho_Chi_Minh
  coverage: "24x7"
  rotation_period: "weekly"
  escalation_policy: "orders-api-escalation-v1"
  slots:
    - starts_at: "2026-12-07T00:00:00+07:00"
      ends_at: "2026-12-14T00:00:00+07:00"
      primary: "engineer-a"
      secondary: "engineer-b"
      status: confirmed
    - starts_at: "2026-12-14T00:00:00+07:00"
      ends_at: "2026-12-21T00:00:00+07:00"
      primary: "engineer-c"
      secondary: "engineer-d"
      status: confirmed
  contacts:
    incident_commander_route: "ic-oncall"
    database_route: "database-oncall"
    platform_route: "platform-oncall"
  review:
    owner: "service-owner"
    next_review: "2027-01-01"
```

Person names, timestamps, and routes in this example are placeholder data. Real schedules must use valid time zones, qualified personnel, non-overlapping unintended slots, and synced paging providers. Do not use this sample as a production schedule source without integrating it with live tooling.

Handover sample:

```yaml
handover:
  service: orders-api
  from: "engineer-a"
  to: "engineer-c"
  shift_ends_at: "2026-12-14T00:00:00+07:00"
  accepted_at: "2026-12-14T00:05:00+07:00"
  service_health: "degraded"
  active_incidents:
    - id: "INC-2048"
      severity: "SEV-2"
      owner: "incident-commander"
      impact: "Checkout latency elevated in region-a"
      next_checkpoint: "2026-12-14T00:30:00+07:00"
  open_actions:
    - id: "ACT-17"
      description: "Verify database connection saturation after traffic shift"
      owner: "database-oncall"
      due_at: "2026-12-14T00:20:00+07:00"
  watch_items:
    - "Queue oldest-message-age is elevated but within processing objective"
  recent_changes:
    - "Release 2026.12.3 rolled back; schema remains expanded"
  confirmation:
    receiver_acknowledged: true
    paging_schedule_updated: true
```

Do not put secrets or customer data in handovers. `accepted_at` must reflect when the recipient actually confirmed takeover. Until confirmed, handover remains pending and requires escalation.

## Rehearsing On-Call Schedules and Handovers

Before putting a service into production, rehearse at least scenarios covering paging, backup activation, and ownership transfer. Drills need not cause real outages; use test receivers or tabletop exercises per policy.

| Scenario | What to verify | Evidence |
|---|---|---|
| Page to primary | Right person receives it in the active slot | Test notification, timestamp, and acknowledgement |
| Primary unresponsive | Secondary/escalation paged on schedule | Paging event and escalation log |
| Primary busy on another incident | Ability to pull in extra help and split duties | Incident exercise record |
| Mid-incident shift change | Incoming responder cleanly takes over incident and actions | Handover note and takeover confirmation |
| Ad-hoc shift swap | Calendar and paging route update consistently | Change audit and test page |
| Holiday or time zone transition | Zero coverage gaps | Schedule validation and route test |
| Paging app unavailable | Backup contact channel works | Fallback exercise |
| New responder joins rota | Sufficient access, knowledge, and runbook familiarity | Onboarding/shadowing sign-off |
| Vendor escalation needed | Correct contacts, contract route, and support scope | Vendor contact test or tabletop |
| Multiple services paging together | Coordination and staffing allocation mechanism works | Multi-incident exercise |

Post-drill, log findings on delivery latency, routing errors, missing handover context, insufficient access, or unclear next steps. Each finding needs an owner, deadline, and retest after remediation.

## Integrating into Operational Readiness Review

ORR must verify that the on-call schedule provides real coverage, working routes, and clear ownership transfer. Reviewers should verify:

1. Does the service require business-hours, extended-hours, 24/7, or follow-the-sun coverage? What is the rationale?
2. Are primary, secondary, domain specialists, and incident commanders clearly defined?
3. Does the rota have enough onboarded staff, rest intervals, and holiday/leave coverage?
4. Is the paging system synced with the authoritative schedule and time zones?
5. Are acknowledgement timers, secondary escalation, and paging-provider fallbacks configured?
6. Do shift swaps/overrides have approval, audit, and route updates?
7. Do responders have required access, devices, MFA, dashboards, runbooks, and contacts?
8. Do handovers have a template, incident owner, action owners, and receiver confirmation?
9. Do active incidents have a takeover process and announcement of the new coordinator?
10. Have paging, no-ack escalation, swaps, holidays, and fallback channels been tested?
11. Are on-call load, after-hours pages, concurrent incidents, and alert fatigue tracked?
12. Do staffing, skill coverage, or vendor support gaps have owners and formal risk acceptance?

Evidence may include approved rotas, service ownership maps, escalation policies, test pages, acknowledgement/escalation logs, access readiness records, onboarding sign-offs, handover templates, incident takeover records, and drill results. Evidence must tie to actual services, timestamps, time zones, and paging configurations.

If a schedule lists names but the paging system does not route to them, or if primary lacks secondary/escalation on a service requiring continuous coverage, readiness is not proven. If responders cannot access dashboards or runbooks, resolve this before handover. A neat calendar does not replace paging and handover verification.

## Checklist for On-Call Schedule and Handover Setup

- [ ] Coverage tier and support hours are defined by criticality, SLOs, and service commitments.
- [ ] Services/components under each rota and dependency escalations are documented.
- [ ] Primary, secondary, specialist, IC, and management escalation roles are clear.
- [ ] Enough onboarded staff exist; new members shadow before solo shifts.
- [ ] Shift duration and frequency match load, time zones, and rest capacity.
- [ ] Time off, leave, holidays, DST, and overlap windows are accounted for.
- [ ] Authoritative schedule syncs with paging provider and calendar.
- [ ] Each slot specifies start/end with time zone, primary, secondary, and confirmation status.
- [ ] Swaps/overrides include recipient, approval, audit, and route updates.
- [ ] Acknowledgement timers, secondary escalation, and fallback channels are tested.
- [ ] Responders have personal identity, MFA, least-privilege access, dashboards, logs, traces, and runbooks.
- [ ] Runbooks and service catalog reflect current owners, rotas, and contacts.
- [ ] Handover notes cover health, incidents, actions, watch items, changes, risks, and checkpoints.
- [ ] Recipient confirms takeover; paging route switches at the right time.
- [ ] Open incidents transfer clearly to a new owner and actions are handed over.
- [ ] Page, no-ack, swap, handover, multi-incident, and vendor escalation drills are conducted.
- [ ] Metrics track on-call load, after-hours pages, handover quality, and empty slots.
- [ ] Staffing/skill/vendor gaps have owners, deadlines, and risk decisions.

Non-applicable items require justification. Passing items require evidence from schedules, paging events, or live drills. Do not mark coverage as ready simply because someone is assigned on a rota; confirm they receive pages, can act, and have someone taking over when the shift ends.

## Common Mistakes

- **Listing only primary with no backup:** pages are missed when primary loses connectivity or handles another incident. Design tested secondary and escalation paths.
- **Secondary exists on paper only:** never receives pages or does not know backup duties. Sync paging routes and confirm backup expectations.
- **Putting untrained staff into the rota:** they are listed by name but cannot respond. Use onboarding, shadowing, and sign-off.
- **Splitting shifts purely by day count:** ignores page load and night interruptions. Measure real load and balance recovery time.
- **Using personal calendars as the sole source:** paging providers may route incorrectly. Maintain one authoritative source with automated sync.
- **Omitting time zones:** creates gaps or overlaps across regions and DST changes. Store named time zones and test transitions.
- **Swapping shifts via chat without updating routes:** incoming responder misses pages. Require confirmed swaps synced to the schedule.
- **Ending a shift before takeover:** incidents or actions are dropped. Recipients must acknowledge responsibility.
- **Handover notes that just say “monitoring”:** incoming shift lacks signals, thresholds, and next steps. Record evidence, owners, checkpoints, and escalation triggers.
- **Forcing primary to handle every domain:** increases recovery time and burnout. Define domain specialists and ICs.
- **Stacking multiple rotas onto one person:** responder cannot handle simultaneous pages. Track concurrency and cap assignments.
- **Never testing holidays or fallbacks:** coverage only works during normal weeks. Rehearse holiday schedules and fallback channels.
- **Treating vendor support as a substitute for internal ownership:** leaves coordination and customer accountability unclear. Document RACI, contracts, and internal escalation.
- **Ignoring responder health:** sustained load increases errors and attrition. Review alert fatigue, after-hours pages, and recovery time.
- **Failing to update rotas/runbooks after team changes:** pages go to former team members or outdated docs. Sync service catalog, schedules, and contacts after every org change.

Primary, backup, and shift handover schedules are integral to continuous operational capability. When coverage matches service needs, primary/secondary hold proper duties and access, paging routes are tested, schedules handle swaps, and handovers are confirmed, the team maintains uninterrupted ownership round the clock. This provides tangible evidence for ORR that the service has accountable incident responders and retains context across production handovers.
