# Assessing On-Call Workload, Substitutability, and Schedule Sustainability

A service may have complete dashboards, alerts, and runbooks yet still fail operational readiness if the schedule depends on one expert, responders are flooded with pages, or no backup exists when someone is away. During prolonged incidents, concurrent alerts, or sudden absences, a fragile schedule slows response and burns out the team.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, operational readiness spans ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response. Evaluating on-call workload, substitutability, and schedule sustainability proves the service has adequate human capacity to detect, handle, and recover from incidents continuously—even when key individuals are unavailable.

This lesson explains how to measure actual workload, separate coverage from capacity, assess single-person dependencies, design primary/secondary rotations, escalations, and handoffs, reduce alert noise, forecast support demand, protect post-shift recovery time, and prepare evidence for Operational Readiness Reviews (ORR). The goal is building an equitable, redundant, and long-term sustainable on-call model.

## 1. Understanding True On-Call Workload

On-call workload is more than how often a phone or pager rings. One shift may have few pages yet involve a multi-hour incident; another may face constant self-healing alerts that shatter focus. Assessments must capture volume, severity, duration, complexity, and disruption to regular work.

### Workload Components

- **Pages/interrupts:** alerts demanding immediate attention or action.
- **Incident handling:** time spent triaging, investigating, mitigating, and restoring incidents.
- **Escalation/support:** time spent assisting other teams or handing off to specialists.
- **Tickets/requests:** non-urgent support requests, operational questions, and follow-up work.
- **Operational toil:** repetitive tasks like restarts, replays, clearing backlogs, granting access, or running reports.
- **Planned operational work:** release support, maintenance, capacity reviews, and drills.
- **Handoff/context switching:** time spent receiving handovers, updating status, and juggling multiple issues.
- **Recovery time:** time needed for responders to recover focus and hand off tasks after stressful shifts.

### Coverage Does Not Equal Capacity

Coverage asks: “Is someone accountable during every required window?” Capacity asks: “Does that person have enough time, skill, and bandwidth to handle the real workload?”

A schedule might cover 24/7 on paper yet remain unsustainable if one engineer juggles concurrent incidents, carries full project deliverables simultaneously, or lacks backup during escalations.

### Separating On-Call from General Support

On-call typically handles urgent events threatening availability, security, or data. Support handles tickets, access requests, customer inquiries, and usage help. Both streams may share a team, yet need separate priorities, SLAs, channels, and dedicated capacity.

Never let routine tickets compete with critical incidents in the same unprioritized queue.

## 2. Gathering Workload Data Before Designing Schedules

Schedules should rely on representative operational data. One quiet week or one freak outage cannot define long-term staffing needs.

### Data Sources

- Pager/on-call platform: pages, acknowledgements, escalations, schedules, and overrides.
- Incident management: severities, timelines, responder counts, recovery durations, and follow-ups.
- Alerting platform: firing, resolved, suppressed, deduplicated, and flapping alerts.
- Ticket/support system: volume, priority, age, handling duration, and backlog.
- Deployment/change system: releases, maintenance, and change-induced incidents.
- Time tracking or operational logs: effort spent on repetitive work if tracked by org process.
- Service telemetry: SLIs/SLOs, error budgets, traffic, queue lag, and dependency failures.
- Handoff records: open items, owners, next actions, and handover duration.

Cross-reference multiple sources so one incident is not double-counted as multiple pages and non-paged work is not overlooked.

### Observation Window

Pick a timeframe spanning:

- Weekdays and weekends.
- Peak and off-peak hours.
- Billing, reporting, or batch cycles.
- Major releases, maintenance, and seasonal traffic.
- Rare high-impact incidents if historical data exists.

Use several weeks to several months depending on volatility and service maturity. Explicitly note missing or unrepresentative data—especially for newly launched services lacking incident history.

### Standardizing Definitions

Before crunching numbers, align on:

- Is a page one notification attempt or one deduplicated alert?
- How is an incident with multiple pages/escalations counted?
- Does handling time start at page dispatch, acknowledgement, or incident confirmation?
- Does end time mark mitigation, service recovery, or incident closure?
- Is post-incident follow-up counted inside on-call workload?
- When does someone count as primary, secondary, or incident commander?

Never compare teams whose definitions and collection methods differ without normalizing first.

## 3. Measuring Workload Across Multiple Dimensions

No single metric captures on-call burden completely. Build a scorecard reflecting both raw volume and impact on time and focus.

### Frequency Metrics

- Pages per shift.
- After-hours pages.
- Incidents by severity.
- Escalation count.
- Tickets/requests routed to on-call.
- Repeated or flapping alerts.
- Concurrent incidents.

### Time Metrics

- Acknowledgement time.
- Time to engage/triage.
- Time to mitigate and time to restore.
- Total person-hours per incident.
- Post-incident follow-up time.
- Interrupted time during shifts.
- Handover time and time spent waiting on specialists.

### Quality and Complexity Metrics

- Actionable page rate.
- False-positive or auto-resolved-before-action rate.
- Rate of incidents needing escalation.
- Manual steps per runbook.
- Repeat incident rate from the same root cause.
- Reliance on a single specialist.
- Ticket deflection rate via self-service/runbooks.

### Distribution Metrics

Slice workload by:

- Person/team and primary/secondary role.
- Hour of day, day of week, and holidays.
- Service, dependency, and alert type.
- Severity and impact category.
- Region, tenant, or customer group where appropriate.
- Release/version and post-change periods.

Team averages hide one engineer absorbing most pages or night shifts getting hammered repeatedly. Inspect medians, p90/p95, distributions, and outliers while respecting individual privacy.

## 4. Estimating Staffing Needs and Capacity

Capacity planning separates calendar coverage hours from actual execution effort.

### Coverage Hours

For continuous coverage, one round-the-clock seat requires 168 hours per week. If both primary and secondary must be ready, that represents two distinct coverage seats. This math only shows hours to cover—not whether the team can absorb the workload.

When scheduling, also factor in:

- Vacations, holidays, and unplanned absences.
- Training, onboarding, and shadowing hours.
- Rest intervals between shifts and recovery after night incidents.
- Project commitments and other operational duties.
- Availability of specialized domain skills.
- Time zones and applicable labor regulations.

Never treat 100% of nominal working hours as available on-call capacity. Someone leading a critical project or lacking production permissions cannot instantly substitute for primary.

### Estimating Effort

A simple estimate for handling effort:

**Effort per period ≈ actionable incidents/pages × average handling time**

If 18 actionable pages arrive per week averaging 35 minutes each, direct handling takes roughly 10.5 hours. That excludes context switching, concurrent incidents, handovers, follow-ups, support tickets, and recovery time.

For multi-responder incidents, measure person-hours rather than wall-clock duration. A 2-hour incident involving 3 responders consumes roughly 6 person-hours even though the clock ran 2 hours.

### Buffering for Spikes

Capacity needs headroom for bursts, prolonged incidents, and rare events. Never schedule teams at 100% utilization. Without buffer, a second concurrent incident or one sick day breaks support capability.

Test capacity against scenarios:

- Two critical incidents erupting simultaneously.
- Primary fails to respond and secondary takes over.
- A key specialist is tied up in another incident.
- A shift overlaps a major release or maintenance window.
- One engineer calls out unexpectedly during a heavy week.
- An incident spans across shift handover.

## 5. Assessing Substitutability and Bus Factor

Substitutability is the ability of another qualified person to step into a critical role or operation when the primary holder is unavailable.

### Bus Factor

Bus factor measures the minimum number of people holding essential knowledge to sustain a task or component. If only one person understands the restore procedure, holds specific access, or knows how to clear queue poison messages, the service carries severe single-person risk.

Never count names on a roster blindly. Someone is genuinely substitutable only if they:

- Understand the architecture and relevant failure modes.
- Hold required access permissions per process.
- Know where dashboards, alerts, and runbooks live.
- Have practiced the procedure or participated in drills.
- Can make decisions within role boundaries.
- Know when to escalate and whom to call next.

### Skills Matrix

Build a matrix by service or operational task:

| Competency | Primary owner | Practiced backup | Backup in training |
|---|---|---|---|
| Alert triage and SLI check | Yes | Yes | Yes |
| Deploy/rollback | Yes | Yes | Shadowing |
| Database recovery | Yes | No | In training |
| Queue and worker recovery | Yes | Yes | No |
| Security escalation | Yes | Yes | No |
| Dependency failover | Yes | No | In training |

Statuses must reflect evidence: practiced recently, shadowed, read docs only, or untrained. Never mark someone “backup ready” just because their name sits on a calendar.

### Verifying Backup Permissions

Backups need sufficient access for real incidents while adhering to least privilege. Where break-glass is required, verify request workflows, MFA, approvals, expiration, and audit trails. Never share accounts or tokens to paper over missing permissions.

### Plan to Reduce Single-Person Dependency

- Shift pairing and shadowing.
- Cross-service/domain rotations.
- Authoring and testing runbooks.
- Knowledge sharing via incident reviews and game days.
- Standardizing access roles and tooling.
- Training backups skill-by-skill.
- Designating a second owner for critical operations.

## 6. Designing Primary/Secondary Rotations and Escalations

Schedules must specify first responder, backup, and escalation triggers. A basic setup pairs primary and secondary, while tier depth scales with service criticality and team size.

### Primary

Primary receives initial pages, triages, mitigates per runbook, and coordinates early response. Primary needs:

- Required permissions and tools.
- Knowledge of service scope, SLIs/SLOs, and alert policies.
- Ability to page secondary or incident command.
- Bandwidth and reachability throughout the shift.

### Secondary

Secondary assists when:

- Primary fails to acknowledge within target time.
- The incident exceeds primary’s skills or permissions.
- Multiple incidents occur concurrently.
- Another specialty or second-pair-of-eyes check is needed for risky actions.
- Primary needs relief during an extended incident.

Secondary must never be a decorative name on a roster; they must know how to ingest context, engage, and take over.

### Escalation Path

Escalations should specify:

- Activation triggers by severity, time, or error type.
- Next recipients and contact channels.
- Acknowledgement wait windows.
- Command transfer rules and decision logging.
- Triggers for security, database, network, or vendor support.
- How to invoke incident command and stakeholder communications.

Never use escalation to dump every hard problem onto one hero engineer. Route to proper domain owners while keeping one overall coordinator when multiple teams engage.

### Shift Transitions

Schedules must clearly publish:

- Shift start/end timestamps and time zones.
- Primary, secondary, and escalation contacts.
- Paging channels and backup communication paths.
- Overrides, holidays, and swap approvers.
- Handover workflows when incidents remain open.

## 7. Evaluating Schedule Sustainability

A sustainable schedule maintains response quality over time without grinding down a small group of responders.

### Factors to Evaluate

- Frequency of primary and secondary shifts per person.
- Consecutive night or weekend shifts.
- Sleep/rest interruption levels.
- Availability of comp time or post-night-incident recovery.
- Gap between shifts for clean handover and rest.
- Consecutive weeks on call caused by understaffing.
- Balance between noisy critical services and quieter ones.
- Resilience when staff take leave, attend training, or fall ill.

### Warning Signs of an Unsustainable Schedule

- One engineer repeatedly called even when off rotation.
- Primary and secondary both lack qualified replacements.
- One member handles most pages or marathon incidents.
- Responders finish night outages and immediately work normal daytime meeting loads without recovery.
- Incidents routinely hand over lacking context.
- Responders have zero bandwidth for follow-ups and toil reduction.
- The schedule only survives when nobody takes time off.

### Design Principles

- Distribute rotations fairly by load and capability, not mere week count.
- Maintain genuine backup for every critical role.
- Avoid overly long or back-to-back shifts that starve rest.
- Provide relief and clean handovers for prolonged incidents.
- Enforce comp time or workload adjustments after heavy disruptions.
- Never place untrained staff on solo primary duty.
- Respect time zones and applicable labor rules.

No single team size or cadence fits everyone. Base choices on coverage requirements, workload, skills, internal policy, and verified substitutability.

## 8. Alert Quality and Its Impact on Workload

Alert noise directly destroys schedule sustainability. Every unnecessary page drains attention, fragments focus, and dulls urgency toward real emergencies.

### Alert Classification

- Actionable: requires immediate human action.
- Ticket/non-urgent: investigate or handle during business hours.
- Informational: observe on dashboards; never page.
- Auto-remediated: system self-heals; track trends only.
- Duplicate/flapping: multiple signals for one cause or rapid state oscillation.

### Assessing Alert Quality

Measure:

- Rate of pages yielding useful action.
- Rate of pages needing zero action after triage.
- Rate of alerts auto-resolving before human response.
- Duplicate pages per incident.
- Rate of alerts missing runbooks or owners.
- Rate of alerts untethered to SLIs/SLOs or concrete risks.

Never lower page volume by blinding critical alerts. Reclassify severities, tune thresholds, add deduplication, grouping, or inhibition, or convert non-urgent signals into tickets.

### Alerting Goal

Pages should reflect user impact, SLO burn rate, security risk, or imminent data loss requiring immediate intervention. Internal metrics without user impact belong on dashboards or tickets. Every alert must state symptom, scope, owner, and runbook.

## 9. Managing Support Workload Alongside Incident On-Call

Many on-call teams simultaneously field tickets, cross-team questions, and access requests. Without triage separation, routine requests crowd out incident readiness.

### Request Classification

- P0/P1 or critical incidents: immediate response per incident policy.
- Operational degradation: handle per severity and SLOs.
- Service requests: handle per support SLA.
- Access/change requests: route through approval workflows.
- How-to/questions: direct to knowledge base or office hours.
- Defects/automation requests: track in prioritized backlog with owners.

### Designing Channels and Response Windows

Document:

- Paging channels reserved for urgent incidents.
- Ticket queues for queueable work.
- Q&A channels and office hours.
- SLAs/OLAs by request category.
- Escalation triggers when a ticket turns into an incident.
- After-hours intake ownership.

Never promise 24/7 support on every ticket type when staffing and budget only fund critical incident response. Publish exact support boundaries to dependent teams and stakeholders.

### Deflecting Repeat Tickets

- Maintain an owned knowledge base with verification dates.
- Improve self-service and request portals.
- Automate safe, frequent tasks.
- Standardize intake forms and prerequisites.
- Eliminate root causes generating repeat tickets.
- Track top request categories and resolution times.

## 10. Handover and Preserving Context Across Shifts

Handovers are high-risk moments when incidents, changes, or tasks span multiple shifts. Saying “still looking into it” leaves the next responder flying blind.

### Handover Content

- Incident/ticket/change IDs and severities.
- Current impact and confirmed scope.
- Timeline and actions already taken.
- Service health, SLIs/SLOs, and relevant metrics.
- Hypotheses tested and outcomes.
- Running or risky in-flight operations.
- Next actions, owners, and deadlines.
- Triggers for escalation or rollback.
- Links to dashboards, traces, logs, and runbooks.
- Incoming responder acknowledgement.

### Handover During Active Incidents

Outgoing leads must cleanly hand over the incident commander or coordinator role. Recipients must confirm understanding of state, decision authority, and next steps. During active critical incidents, avoid swapping command mid-way through a risky operation unless reaching a safe transition pause.

### Handover Across Time Zones

In follow-the-sun models, standardize timestamps in UTC while labeling displayed local time zones. Records must be self-contained enough for incoming teams to operate without waking outgoing engineers to explain basics.

## 11. Contingencies When Responders Are Unavailable

Schedules must survive unresponsive assignees, dropped connectivity, or broken paging tools.

### Contingency Scenarios

- Primary fails to acknowledge within target window.
- Primary is tied up in another incident.
- Primary loses connectivity or cannot reach tools.
- Secondary is unavailable.
- Multiple team members are out concurrently.
- Pager/provider or primary chat suffers an outage.
- Incident crosses beyond service-team scope.

### Backup Mechanisms

- Automatic escalation to secondary and service owner.
- Tested alternate contact channels.
- Standby incident commander or duty manager for major incidents.
- Verified specialist and vendor support directories.
- Audited, approved break-glass access.
- Authority to override schedules during emergencies.
- Out-of-band communication plans when primary identity/paging fails.

Protect and maintain contact lists. Never publish personal phone numbers or sensitive details in open docs; store them inside access-controlled on-call platforms.

## 12. Periodic Sustainability Reviews and Improvements

Never treat an on-call schedule as set-and-forget. Workload shifts as traffic, architecture, alerts, service count, and staffing evolve.

### Periodic Review

At appropriate intervals, review:

- Pages and incidents by shift, person, and severity.
- Actionable, duplicate, and alert noise ratios.
- After-hours interruptions and incident durations.
- Coverage gaps and schedule overrides.
- Skill coverage and bus factor.
- Ticket backlogs and support SLAs.
- Repetitive toil and automation candidates.
- Comp time, relief usage, and team feedback.

### Signals Calling for Adjustment

- Steady rise in page counts or person-hours.
- Accelerated SLO burn and recurring incidents.
- One person or subteam absorbing disproportionate load.
- Coverage relying on staff outside the team.
- Skills matrix showing critical tasks known by only one person.
- Alert noise spiking after releases.
- Chronic support ticket backlog growth.
- Missed acknowledgement or escalation targets.

### Remediation Actions

- Tune alert thresholds and grouping.
- Automate repetitive toil.
- Expand cross-training and shadowing.
- Rebalance rotations or add backup layers.
- Separate support queues from incident paging.
- Update runbooks and clarify service ownership.
- Reduce fragile dependencies or boost resilience to cut incident rates.
- Add headcount or narrow support scope when demand persistently exceeds capacity.

Never use personal page counts as crude performance metrics or blame tools. Workload signals exist to fix systems and allocate resources—interpret them alongside service criticality, severity, and actionability.

## 13. Example: Evaluating the Order Service On-Call Schedule

Suppose Order Service requires 24/7 production support. Over the past 8 weeks, the team logged 42 pages: 25 actionable, 9 duplicate/flapping, and 8 auto-resolved before intervention. Six incidents consumed 31 person-hours; two struck after hours and crossed shift handover.

Findings:

1. Most actionable pages stemmed from queue backlogs and the payment dependency.
2. One engineer handled nearly half the incidents because only they understood reconciliation.
3. Secondary appeared on the schedule yet had never practiced rollbacks or database recovery.
4. Shift handovers frequently omitted retrying message states and reconciled operation IDs.
5. Routine support tickets routed into the paging channel, worsening interruptions.

Improvements implemented:

- Removed informational queue depth from paging; paged on oldest-message-age and SLO deadlines.
- Added deduplication and payment dependency runbook guidance.
- Ran shadow/drill sessions so two additional engineers practiced reconciliation and rollbacks.
- Updated runbooks, introduced a handover template, and enforced recipient acknowledgement.
- Routed how-to questions and access requests to a dedicated ticket workflow.
- Established relief handoffs for marathon incidents and recovery time after night shifts.
- Scheduled a follow-up workload review after a full cycle and audited upcoming holiday coverage.

The goal is not merely fewer pages. The team must prove primary and secondary can handle critical failures interchangeably, support queues no longer disrupt incident response, and workload sits at a sustainable level.

## 14. Evidence Required in Operational Readiness Review

ORR must confirm the service has a realistic support model, verified backups, and enough capacity to handle both steady state and peaks.

| Evidence | What to confirm |
|---|---|
| Support/on-call model | Support scope, coverage hours, severities, intake channels |
| Published rotation | Primary, secondary, escalation, time zones, holiday plan |
| Workload report | Pages, incidents, person-hours, after-hours load, ticket demand |
| Alert quality report | Actionable rate, duplicates, flapping, runbook coverage |
| Capacity assessment | Demand, staffing, buffers, multi-incident scenarios |
| Skills matrix | Critical competencies, practiced backups, training gaps |
| Access readiness | Production permissions, break-glass, MFA, audit |
| Handoff procedure | Template, acknowledgement, incident ownership transfer |
| Sustainability review | On-call frequency, relief, recovery, load distribution |
| Escalation contacts | Specialists, service owners, incident commanders, vendors |
| Exercise evidence | Shadowing, game days, failover/rollback, handover drills |
| Improvement backlog | Alert/toil/skill gaps, owners, due dates |

### ORR Questions

- Is someone accountable for every required coverage window?
- Do primary and secondary both hold sufficient permissions, skills, and tools?
- If primary fails to respond or two incidents fire simultaneously, who takes over?
- Has actual workload been measured in hours and impact severity?
- Are alerts actionable and linked to runbooks?
- Does any critical operation depend on a single person?
- Does the schedule buffer for leave, holidays, and sudden absences?
- Are relief and handover policies defined for prolonged incidents and night shifts?
- Are support tickets triaged separately so they do not impede critical incidents?
- Is there drill evidence and a tracked plan closing remaining gaps?

If a schedule only survives when one specific expert is available, or if secondary has never practiced critical procedures, ORR must flag the risk and require dependency reduction before handover.

## 15. Pre-Handover Checklist

Before signing off on on-call and support readiness:

- [ ] Support scope, service tier, severities, and coverage hours are published.
- [ ] Workload data sources and page/incident/person-hour definitions are standardized.
- [ ] Workload is analyzed by shift, time, severity, service, and person/team.
- [ ] Capacity assessment factors in leave, training, concurrent incidents, and buffers.
- [ ] Primary, secondary, escalation, and incident commander roles are defined.
- [ ] Backups have practiced critical operations rather than just appearing on rosters.
- [ ] Skills matrix and bus factor have owners and training plans.
- [ ] Production and break-glass permissions follow least privilege and are verified.
- [ ] Alert noise, duplicates, flapping, and actionable rates are reviewed.
- [ ] Support tickets are separated from urgent incident paging.
- [ ] Handovers include templates, next actions, owners, and acknowledgements.
- [ ] Relief, comp time, or workload adjustments exist after severe shift disruptions.
- [ ] Fallbacks exist when primary/secondary or paging channels fail.
- [ ] Schedules are reviewed against workload, skill coverage, and team feedback.
- [ ] Escalation, handover, and at least one critical scenario have been drilled.
- [ ] Gaps have owners, deadlines, and ORR evidence.

## Conclusion

A ready on-call schedule requires coverage, capacity, substitutable skills, and sustainable execution together. Counting pages alone is insufficient; teams must track person-hours, interruption duration, complexity, alert quality, support demand, and load distribution across members.

When primary and secondary can swap seamlessly through practice, escalations and handoffs are explicit, alerts drive concrete actions, support tickets are decoupled, and schedules preserve recovery buffers, teams sustain reliable response over the long haul. ORR should rely on workload reports, skills matrices, schedules, drill evidence, and gap-closure plans to judge production handover readiness.
