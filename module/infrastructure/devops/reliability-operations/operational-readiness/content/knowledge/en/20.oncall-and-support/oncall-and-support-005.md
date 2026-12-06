# Defining Response Times and Handling Unacknowledged Pages

A production alert is only valuable when someone takes responsibility and begins investigating within an appropriate timeframe. If a page goes out and no one acknowledges it, an incident can drag on while the system continues degrading. If a schedule has coverage gaps, an on-call engineer is out without a replacement, or the paging system malfunctions, alerts can be dropped even when alerting rules worked properly.

Within **DevOps Reliability Operations – Operational Readiness**, teams must establish response times by impact level, organize schedules with clear accountability, and design escalation mechanisms when no one responds. Procedures must clearly define when the timer starts, what acknowledgement means, when to escalate, who receives the next call, how to handle total communication failure, and what evidence verifies readiness. The goal is ensuring every actionable alert has a reliable path to someone capable of acting.

## Distinguishing Notification, Acknowledgement, and Response

These three terms are often conflated but mark distinct milestones:

- **Notification:** the system sent or attempted to send an alert to a channel such as a paging app, SMS, phone call, email, or chat.
- **Acknowledgement (ACK):** an accountable person confirmed receipt of the incident/page and accepted initial response ownership.
- **Response:** the recipient began appropriate action—such as opening dashboards, assessing impact, engaging additional owners, or executing authorized mitigations.

Notification delivery does not prove a human saw the alert. ACK does not prove the incident is fixed. Nor does response automatically mean root cause or resolution has been achieved.

On-call processes should track each milestone separately:

| Milestone | Meaning | Evidence |
|---|---|---|
| Alert fired | Alert condition began matching | Alert event and timestamp |
| Page created | Incident/page was created | Incident ID |
| Notification attempted | System initiated delivery to channel | Delivery attempt |
| Notification delivered | Provider/channel confirmed receipt | Delivery receipt if available |
| Acknowledged | On-call responder accepted ownership | User ID and ACK timestamp |
| First response | First meaningful action taken | Incident timeline, note, or action log |
| Mitigated | Impact reduced or spread stopped | Partial recovery of SLI/business metric |
| Resolved | Incident condition verified clear | Resolve event and validation |

Never use email dispatch time as ACK time. If a tool cannot prove delivery or ACK, document the limitation and pair it with a verifiable fallback channel.

## Setting Response Times by Impact Level

Response targets must align with impact to users, data, business obligations, and recovery needs. Avoid applying a single SLA to every alert.

A reference model:

| Severity | Illustrative scenario | Target ACK | Initial action |
|---|---|---:|---|
| SEV-1 / Critical | Core service down broadly, active data loss, severe security risk | 5 minutes | Page immediately, open incident bridge, engage incident commander and relevant owners |
| SEV-2 / High | Critical function severely degraded, rapid SLO burn, no adequate workaround | 15 minutes | ACK, bound impact, engage owners, start mitigation |
| SEV-3 / Medium | Partial degradation, workaround exists, limited impact | 30 minutes within published shift hours | ACK, assess, and schedule remediation |
| SEV-4 / Low | Minor bugs, early capacity warnings, or monitoring items | Within business shift or per ticket policy | Create/claim ticket, assign, and track |

These numbers are examples for drafting policy. Organizations must align targets with business owners, SRE, support, and on-call teams, while clarifying whether each target measures ACK, first response, or mitigation. For SEV-1, a 5-minute ACK does not mean full restoration within 5 minutes.

### Defining When the Timer Starts

Policy must pick an explicit starting milestone—typically when the page is created or the alert converts into an actionable incident. If the paging pipeline queues alerts, measure both alert-fired-to-page-created and page-created-to-ACK.

Example:

~~~text
T0: Alert condition fired
T1: Alert routed and incident created
T2: Primary notification attempted
T3: Primary acknowledged
T4: First response action recorded
T5: Incident mitigated
T6: Incident resolved and validated
~~~

To measure ACK time, use `T3 - T1` if page creation is the policy start. To measure detection-to-acknowledgement, use `T3 - T0`. Never mix the two metrics in the same report.

### Response Targets vs Recovery Targets

ACK targets, response targets, and restoration targets are separate commitments:

- ACK target: maximum time for a human to claim responsibility.
- First-response target: time to start appropriate investigation or mitigation.
- Mitigation target: time to reduce impact or restore core functionality.
- Resolution target: time to fix root cause and verify completion; often much longer.

An incident may be mitigated quickly via rollback or traffic shifting while root cause investigation continues later. Dashboards and reports must keep these milestones separate so on-call effectiveness metrics are not distorted.

## Designing Severity and Paging Rules

Severity must tie to impact and urgency—never base severity purely on how far a metric crossed a threshold.

Assessment factors:

- Number of affected users, tenants, or transactions.
- Criticality of the impacted business journey.
- Availability, latency, correctness, and freshness relative to SLOs.
- Error budget burn rate.
- Existence and safety of workarounds.
- Risk of data loss, corruption, or compliance breaches.
- Scope across regions, clusters, dependencies, and duration.
- Likelihood of cascading impact if left untouched.

A CPU alert may merely be a warning if SLIs are unaffected. Conversely, a spike in failed payments warrants a page even if infrastructure metrics look normal.

### Page vs Ticket

Pages are for conditions needing prompt human action. Tickets are for work that can wait for scheduled execution or business hours. If every alert pages, responders burn out and react slower to real emergencies.

An alert should page when:

- Current or imminent impact threatens users or data.
- Specific human action is needed.
- Delay significantly increases harm.
- An owner and runbook or escalation path exist.

If an alert is purely informational or lacks clear action, route it to a dashboard, ticket, or periodic digest instead.

## Organizing Schedules for Continuous Coverage

On-call schedules must specify who is primary, who is secondary, and which team owns each time window. Beyond names, include time zones, shift start/end times, contact channels, and backups.

A schedule needs at minimum:

- Primary on-call per service/team or support scope.
- Secondary on-call able to take over when primary fails to ACK or needs help.
- Escalation contacts/managers or incident commanders by severity.
- Backup coverage for leave, holidays, training, and staffing changes.
- Explicit time zones with gapless shift transitions.
- Handover between shifts covering open incidents, maintenance, and known risks.
- An owner accountable for keeping schedules updated and verifying coverage.

Never leave a single individual as a single point of failure for a critical service. If both primary and secondary become unavailable, policy needs a higher escalation tier and an independent operational channel.

### Primary and Secondary Hold Different Duties

Primary receives initial pages, confirms the incident, and begins runbook triage. Secondary serves as backup or extra capacity when primary fails to ACK, becomes overloaded, or needs specialist help. Secondary must never be just a name on a calendar lacking active contact channels.

In major incidents, primary may invoke an incident commander to coordinate while secondary assists with technical investigation or workload splitting. Clarify who is authorized to reassign roles so two people do not assume the other is acting.

### Shift Handover

At shift transition, hand over:

- Open incidents, severities, and current status.
- User impact and degraded SLIs.
- Actions executed, decisions, and rationale.
- Pending work, deadlines, and stop conditions.
- Active silences/maintenance windows.
- Risky dependencies or recent releases.
- Contacts and escalations already triggered.

The incoming responder must ACK the handover. Never treat posting a chat message as a finished handover without recipient confirmation.

## Procedure When Primary Fails to Acknowledge

Escalation must be automated or explicitly guided whenever primary fails to ACK on time. Never depend on someone manually remembering to call next.

Sample flow:

~~~mermaid
flowchart TD
    A[Actionable page alert] --> B[Page primary on-call]
    B --> C{Primary ACK within T1?}
    C -- Yes --> D[Primary triages and responds]
    C -- No --> E[Page secondary on-call]
    E --> F{Secondary ACK within T2?}
    F -- Yes --> G[Secondary takes over or assists]
    F -- No --> H[Call escalation contact / manager]
    H --> I{Recipient reached?}
    I -- Yes --> J[Appoint incident lead]
    I -- No --> K[Activate fallback contact and incident command]
    K --> L[Continue paging via backup channels]
    J --> M[Monitor, mitigate, and update incident]
    D --> M
    G --> M
~~~

Timing example:

| Milestone | Action |
|---|---|
| T+0 | Page primary via app and push notification |
| T+2 min | If unacknowledged, send SMS/voice call to primary and page secondary |
| T+5 min | If still unacknowledged, call escalation contact/manager |
| T+8 min | If no recipient, activate fallback roster/incident commander |
| T+10 min | For critical incidents, open emergency coordination channel and notify service owner per policy |

Timings are examples only. SEV-1 milestones may be tighter; low-severity tickets do not need phone escalation. All timings must be configured by schedule and severity.

### Valid ACK Conditions

ACK must bind to a specific person and a specific incident. If anyone can click ACK, someone lacking permissions might acknowledge a page without resolving it. Policy must define:

- Must the ACKer belong to an authorized roster or escalation group?
- Does ACK assign ownership or merely mark seen?
- Must an ETA or intake status be recorded?
- When may ownership transfer to someone else?
- If the ACKer lacks capability to fix it, whom must they call?

ACK must never close or resolve an alert. Resolve only after alert conditions clear and service health is verified.

## When No One Responds Across Any Tier

This is the most critical edge case to design beforehand. If primary, secondary, and manager all fail to ACK, procedures need a fallback independent of the main roster.

Options:

- Call the service owner or engineering manager from an emergency contact list.
- Call the incident commander or operations duty manager.
- Route to a centralized NOC/operations center if available.
- Use an emergency contact tree stored somewhere reachable when primary tools fail.
- Trigger business continuity or major incident procedures.
- For customer-impacting outages, engage customer support/communications leads per policy.

Never assume a backup phone number always works. Lists must be audited periodically, owned, and available via an offline copy or independent system.

### Unresponsive Responder vs Unstaffed Shift

Handle these two situations separately:

- **Scheduled responder fails to ACK:** the system retries, escalates, and records a response-target breach.
- **No one scheduled:** this is a coverage gap; detect it before the shift starts and escalate to the owner/manager to assign coverage.

Never let a critical shift begin without a confirmed primary and fallback. If the organization approves a temporary exception, document covered scope, duration, risk, approver, and compensating controls.

### When the Paging System Fails

Paging platforms, push services, SMS gateways, or identity providers can fail. Maintain out-of-band backups:

- A hotline/bridge independent of the paging platform.
- Accessible copies of emergency contact lists.
- Tested backup chat/voice channels.
- Heartbeat alerts monitoring notification delivery and integration health.
- Procedures to switch to a backup provider/channel per policy.
- Reconciliation steps for alerts queued or dropped during the outage.

Never put both primary and backup channels on the same single dependency. For instance, if all notifications depend on a single chat workspace currently down, the fallback is not truly independent.

## Escalation by Specialty and Incident Scope

Escalation is not just calling management; it is engaging whoever holds the needed technical skill or execution authority.

Example support paths:

| Incident type | Primary | Secondary/specialist | Escalation |
|---|---|---|---|
| API availability/latency | Service on-call | SRE/platform | Engineering manager/incident commander |
| Database availability/replication | Database on-call | DBA/platform | Data/platform owner |
| Network/DNS/TLS | Network on-call | Cloud/platform | Infrastructure duty manager |
| Security incident/credential exposure | Security on-call | IAM/security engineering | Security incident commander |
| Payment provider degradation | Payments/service on-call | Vendor management | Business owner and incident commander |
| Data correctness/consistency | Data service owner | DBA/application owner | Data incident lead |

Runbooks must define specialist engagement criteria. For instance, when replication split-brain or data corruption is suspected, halt standard write runbooks and call the database owner and incident commander.

## Required Information in a Page

Pages need enough context for fast triage without hunting for the raw alert:

- Service, environment, region, and severity.
- Alert/incident title describing the anomalous condition.
- Start time and elapsed duration.
- Potential business journey or customer impact.
- Relevant SLI/SLO, current value, and threshold.
- Dashboard link pre-filtered to the right scope and time range.
- Runbook link and first triage step.
- Relevant dependencies or recent releases.
- Incident ID and how to ACK/escalate.
- Accountable owner/team.

Never put secrets, tokens, personal data, or sensitive payloads in notifications. For detailed evidence, link to access-controlled systems.

A vague page like “CPU high” gives no actionable direction. Instead write: “orders-api p95 exceeded 1.2s for 10m in production ap-southeast-1; checkout completion down 8%; see dashboard and runbook checkout-degraded.” Specific context cuts triage time.

## Defining ACK, Ownership, and Escalation Workflows

Every incident needs one active owner. If primary ACKs and hands off to secondary or a specialist, tooling must log the timestamp and new owner.

Handover workflow:

1. Current holder states reason for transfer and current status.
2. Recipient confirms readiness to take over.
3. Ownership updates in the incident tool.
4. Timeline logs actor, timestamp, and handover details.
5. Outgoing owner verifies takeover; never close the page before transfer succeeds.

If no one accepts, the current owner stays accountable until an incident commander reassigns or policy fallback triggers. Avoid the limbo of “assigned to another team” with zero human confirmation.

## Sample Escalation Policy Configuration

A policy can specify steps, wait intervals, and recipient groups as follows:

~~~yaml
escalation_policy:
  service: orders-api
  timezone: Asia/Ho_Chi_Minh
  severity:
    SEV1:
      ack_target: 5m
      steps:
        - after: 0m
          notify: primary_oncall
          channels: [push, voice]
        - after: 2m
          notify: secondary_oncall
          channels: [push, sms, voice]
        - after: 5m
          notify: incident_commander
          channels: [voice]
        - after: 8m
          notify: operations_duty_manager
          channels: [voice, fallback_hotline]
    SEV2:
      ack_target: 15m
      steps:
        - after: 0m
          notify: primary_oncall
          channels: [push, voice]
        - after: 5m
          notify: secondary_oncall
          channels: [push, sms]
        - after: 10m
          notify: engineering_manager
          channels: [voice]
  no_recipient_action:
    - open_major_incident
    - call_fallback_roster
    - notify_service_owner
~~~

This structure is illustrative and cannot be pasted blindly into any paging platform. Clarify whether step offsets count from page creation or from the previous notification. Avoid miscalculating cumulative delays when configuring steps. Test behaviors when someone ACKs, is busy, delivery fails, or an escalation group is empty.

## Managing Coverage Gaps and Schedule Changes

Coverage gaps arise when no one is assigned to a window or the scheduled responder cannot answer. Common causes:

- Leave, illness, holidays, or time zone transitions.
- Late or unsynced schedule updates.
- Responder changed teams while the roster stayed outdated.
- Unassigned secondary coverage.
- One person booked onto two overlapping rotas.
- On-call overload from too many services or simultaneous pages.
- Lack of specialist skills for a critical dependency.

Controls:

- Automatically detect schedule gaps and alert before shifts begin.
- Require primary/secondary schedule confirmation or audited swap workflows.
- Maintain owner-approved backup rosters.
- Cap simultaneous services/shifts per responder.
- Track page counts, after-hours load, and workload to prevent burnout.
- Enforce handover policies and rest after severe incidents.
- Audit coverage ahead of holidays and staffing changes.

Having a name on a calendar is not enough. Verify the person holds access, tools, devices, MFA, VPN, and runbook familiarity to execute duties.

## Tracking Response Time Effectiveness

Metrics reveal whether the policy works:

- **Time to acknowledge (TTA):** elapsed time from designated start milestone to ACK.
- **Time to first response:** time until first meaningful action.
- **Time to mitigate:** time until impact drops.
- **Time to restore:** time until service meets recovery target.
- **Escalation rate:** percentage of pages needing escalation.
- **No-ack rate:** percentage of pages missing ACK targets.
- **Coverage gap duration:** total unstaffed or unqualified window time.
- **Notification delivery failure rate:** percentage of failed alert deliveries.
- **False/no-action page rate:** percentage of pages yielding no required action.
- **After-hours page load:** off-hours page count and handling time by person/team.

Do not inspect averages alone. Percentiles like p50, p90, and p95 expose the slowest pages. A team with a good average TTA but awful p95 may still drop critical incidents.

Slice data by severity, service, time zone, weekday/holiday, channel, and team. Never use individual metrics punitively; look for systemic root causes like context-poor alerts, missing schedule coverage, flaky paging providers, or unsustainable workload.

### Distinguishing Fast ACK from Quality Response

Low TTA does not guarantee good incident handling. Someone may ACK fast yet lack permissions, miss runbooks, or fail to call specialists. Pair timing metrics with:

- Rate of pages routed to the right owner.
- Rate of incidents with a first-response note.
- Rate of accurate specialist escalation.
- Count of ownership transfers lacking ACK.
- Time to bound impact and apply mitigation.
- Drill results and responder feedback.

## Runbook for Unacknowledged Pages

### Step 1: Check Incident and Delivery Channels

- Confirm page/incident ID, severity, and timestamp.
- Inspect notification attempts, delivery receipts, and integration health.
- Verify primary is on the roster at that timestamp.
- Determine whether the page is pending, failed, or delivered but unacknowledged.

### Step 2: Escalate Per Policy

- Trigger secondary after the configured wait window.
- Switch to SMS/voice if push or chat went unacknowledged.
- Call incident commander/manager per severity.
- Log every attempt, target, and outcome.

### Step 3: Activate Fallback If Unanswered

- Call the fallback roster or operations duty manager.
- Declare a major incident if severity and impact dictate.
- Switch to an independent hotline/bridge if the paging platform is down.
- Notify service owner and relevant teams per policy.
- Keep testing backup channels until someone claims ownership.

### Step 4: Ensure Incident Ownership

The first person accepting ownership must record ACK, confirm their role, and update the incident timeline. Even if they lack the exact specialty, they hold initial coordination until a specialist accepts handover.

### Step 5: Post-Incident Review

Afterward, identify why the page went unacknowledged:

- Missing or wrong schedule entry.
- Responder failed to receive notification.
- Notification channel malfunctioned.
- Misrouted alert or missing severity.
- Responder lacked access or hardware.
- Page lacked context or actionability.
- Unsustainable on-call workload.

Create action items with owners and deadlines. If no-acks recur, fix policies, coverage, or paging infrastructure rather than simply reprimanding individuals.

## Drilling No-Ack and Paging Outage Scenarios

Before production handover, test these scenarios:

| Scenario | Expected outcome |
|---|---|
| Primary ACKs on time | Incident assigned to owner and escalation halts |
| Primary fails to ACK | Secondary paged at configured timeout |
| Primary ACKs after secondary took over | No conflicting dual owners; ownership explicitly confirmed |
| Secondary also fails to ACK | Manager/incident commander paged |
| Roster lacks primary | Coverage gap flagged pre-shift or fallback triggers |
| Push notifications fail | SMS/voice fallback engages per policy |
| Paging provider outage | Out-of-band channel works |
| ACKer lacks permissions/expertise | Specialist engaged and handover confirmed |
| Responder leaves mid-incident | Handover completes with ACK and timeline |
| Simultaneous SEV-1s across services | Incident command allocates responders and prevents overload |
| Duplicate pages | Deduplication preserves original incident and escalation |
| Incident resolved while alert stays firing | Responder checks health and fixes alert rule rather than blindly closing |

Drills must measure actual elapsed time from page to ACK and first response while inspecting logs, routes, fallback contacts, and recipients. Reading docs or configs does not prove communication lines work.

## Evidence Required in Operational Readiness Review

Reviewers should verify:

- Severity model ties to business impact and page/ticket rules.
- ACK, first response, mitigation, and resolution are defined separately.
- Response targets by severity have owners and alignment.
- On-call rosters specify primary, secondary, time zones, and continuous coverage.
- Schedules cover leave, holidays, and coverage gaps.
- Escalation policies define explicit timers, order, channels, and recipients.
- Procedures exist when every tier goes unanswered.
- Fallback contacts/bridges operate independently of the primary paging platform.
- Paging integrations have heartbeats, delivery monitoring, and failure alerts.
- Pages contain impact, SLIs/SLOs, dashboards, runbooks, owners, and incident IDs.
- ACK does not auto-resolve incidents; ownership transfers require confirmation.
- Shift handovers are drilled with audit trails.
- Responder access, devices, MFA, VPN, and tools are verified.
- Drill records cover primary no-ack, secondary no-ack, and paging outage.
- Dashboards track TTA, first response, mitigation, no-ack, escalation, and coverage gaps.
- On-call load is monitored for overload and fatigue risks.
- Coverage exceptions have approvers, expiries, and compensating controls.

If a critical page can stall in an inbox or push queue without escalation, or if primary lacks backup when unresponsive, on-call readiness is insufficient for handover. ORR must document gaps, impacted service scope, and go-live blockers.

## Common Mistakes

- **Treating notification as ACK:** the system sent it, yet no human claimed responsibility.
- **Treating ACK as resolution:** the responder clicked ACK while the service stays broken.
- **One SLA for all severities:** low-priority noise competes with critical incidents.
- **Undefined clock start:** response metrics become incomparable across teams.
- **Primary-only rosters:** if they are away or unreachable, pages drop.
- **Untested secondary:** listed on calendar but never receives pages.
- **Email-only escalation:** unsuitable for urgent incident response.
- **No out-of-band fallback:** paging outage kills all coordination.
- **Schedules with gaps:** nobody is accountable during specific windows.
- **Unacknowledged handovers:** incidents get dropped between shifts.
- **ACK without owner:** multiple people assume someone else has it.
- **Measuring average TTA only:** hides extreme tail delays.
- **Ignoring fatigue:** heavy paging degrades accuracy and speed.
- **Dead-end escalations:** escalation terminates at an unmonitored group.

## Sustaining Schedules and Response Policies Post-Go-Live

The service owner owns coverage and response targets; the on-call coordinator maintains rosters, swaps, and handovers; SRE/operations maintains paging integrations, escalations, and dashboards; the incident commander coordinates major incidents; the engineering manager secures staffing and fallbacks; and business/support owners confirm priorities and customer communication channels.

Review schedules whenever staff, teams, time zones, holidays, or service architectures change. Re-test escalations when adding dependencies, altering severities, or swapping paging providers/channels. After any no-ack or paging outage, audit delivery, rosters, permissions, and fallbacks—do not just close the ticket once someone picks up.

Run periodic controlled test pages verifying primary, secondary, escalation contacts, and fallback channels. Record recipients, ACK times, and outcomes. Store contact details in access-controlled systems with proper backups; never copy personal phone numbers carelessly into public docs.

Defining response times alongside unacknowledged-page handling ensures actionable alerts never stall at notification dispatch. When severity maps to impact, ACK and response are tracked separately, rosters have unbroken coverage, escalations fire automatically, and fallbacks are drilled, the organization holds clear ORR evidence of production support readiness.
