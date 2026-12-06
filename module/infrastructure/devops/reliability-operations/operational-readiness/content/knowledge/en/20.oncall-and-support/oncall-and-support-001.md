# Defining Support Hours Aligned with Service Commitments

A service may run continuously 24 hours a day, yet the support team does not necessarily need staff working live around the clock. Conversely, a service with high user volume only during business hours may still require after-hours on-call coverage if an error could cause data loss, disrupt transactions, or breach customer commitments.

Support hours must be designed based on service criticality, contractual commitments, SLOs, customer usage patterns, incident impact, and the ability to staff shifts. You should not choose 24x7 merely because it is common, nor should you choose business hours merely because the team works in a single time zone.

In an Operational Readiness Review (ORR), the team needs to demonstrate that intake hours, human response hours, critical incident on-call coverage, and escalation paths align with service commitments. Support hours must have clear owners, on-call schedules, backup coverage, holiday handling, and handover mechanisms.

## 1. Distinguishing Service Hours from Support Hours

Two concepts are frequently confused:

- **Service hours:** the time window during which the service is expected to operate and serve users.
- **Support hours:** the time window during which customers can receive support from a specific channel or team.

A payment API may operate 24x7 while the general request support team operates 8x5. However, a critical incident that takes payments offline may require 24x7 on-call coverage.

Therefore, describe separately:

1. During what hours is the service expected to operate?
2. During what hours can customers submit support requests?
3. When are requests picked up by a human?
4. When is someone responsible for responding to critical incidents?
5. Which types of requests are only handled during business hours?
6. What happens outside support hours?

Do not advertise a service as “24x7 support” if in reality there is only an automated ticketing system after hours and staff begin handling tickets on the next business day. Similarly, 24x7 support does not mean every request is resolved immediately.

## 2. Distinguishing Acknowledgement, Response, Restoration, and Resolution

Support commitments often include multiple distinct time milestones. Define them clearly so customers and operations teams share the same understanding.

| Milestone | Meaning | Example |
|---|---|---|
| Acknowledge | Confirm receipt of a request or alert | The system sends a ticket ID or the on-call engineer acknowledges a page |
| First response | Provide an initial meaningful response from support | Confirm impact, request necessary details, and state next steps |
| Triage | Classify severity, scope, and handling group | Determine this is a P1 affecting all transactions |
| Mitigation | Reduce or stop ongoing impact | Shift traffic, disable a faulty feature, or restore a dependency |
| Service restoration | Restore service functionality to an acceptable level | Transactions succeed again |
| Resolution | Fully resolve the request or cause per agreed criteria | The fix is deployed and the ticket is closed |

First response does not equal resolution. For complex incidents, finding the root cause may take hours or days, even if the on-call team responded and restored the service much faster.

When publishing an SLA, clearly state when the clock starts, when it stops, the applicable time zone, how tickets waiting on the customer are handled, and exclusion conditions. Do not use the phrase “response time” without defining whether it refers to an automated acknowledgement or an engineer’s response.

## 3. Gathering Data Before Choosing Support Hours

Support hours should be based on evidence of demand and risk. Before deciding, collect:

- Distribution of requests, transactions, and users by hour of day.
- Distribution by weekday, weekend, and public holiday.
- Customer time zones and regions.
- Execution schedules for batch jobs, settlements, imports/exports, and background jobs.
- Release, maintenance, and dependency change windows.
- Incident history by time of occurrence, severity, and time to detect.
- Customer expectations for response times.
- SLAs/SLOs, contractual clauses, and regulatory requirements.
- Detection and self-healing capabilities when no one is on shift.
- Capacity, headcount, and skill levels of the support team.

Do not look solely at request volume. A low-volume flow with high transaction value or impact on critical data may still require continuous support. Conversely, many routine lookup requests can be accepted via a portal and handled during business hours.

Analyze data across multiple business cycles to avoid choosing support hours based on an anomalous week. If a new service has no history yet, use the business model, customer commitments, dependency profile, and expected load scenarios, then review again once real data is available.

## 4. Assessing Service Criticality

Criticality reflects the consequences when a service is unavailable and how long the organization can tolerate the outage before impact becomes severe.

Assessment questions:

- Is the service in a core business transaction flow?
- When it fails, can users continue their work using another method?
- Is there a risk of data loss, duplicate transactions, or financial discrepancy?
- Does an outage affect multiple customers or dependent services?
- Are there contractual, regulatory, or safety obligations?
- What is the maximum tolerable downtime?
- Can failures be detected and mitigated automatically?
- Can incidents occur on weekends, overnight, or on holidays?

A reference matrix:

| Tier | Characteristics | Support model typically considered |
|---|---|---|
| Critical | Core business flow, major impact, or data/safety risk | 24x7 incident on-call; dedicated support by severity |
| High | Important service, limited workarounds, downtime causes significant harm | Extended support hours or 24x7 for P1/P2 |
| Medium | Limited impact, workarounds exist, and partial wait is tolerable | 8x5 or 12x5, conditional after-hours escalation |
| Low | No direct impact on core flows, can be handled on schedule | 8x5 or business hours |

This grouping is a reference. Tier names and support models must be approved by the organization based on contracts and actual risk.

## 5. Connecting Support Hours to SLAs and SLOs

An SLA is a service commitment to customers; an SLO is an internal or published reliability target; an SLI is the metric measuring actual outcomes. Support hours must reflect the importance of these commitments.

Examples:

- A 99.9% monthly availability SLA may apply to the entire calendar month, not just business hours.
- A P1 response-time SLO may require a response within 15 minutes regardless of day or night.
- A P3 support request may be handled within 8 business hours.
- RTO specifies the target time to restore the service; it is not the ticket response time.

Do not assume that 24x7 availability automatically requires 24x7 human support for every ticket. However, if the service can suffer a critical outage at any time and has a short RTO, there must be a way to detect it, page someone, and restore it to meet the target.

### Do Not Conflate Response SLAs with Availability SLOs

A service can meet its availability SLO while missing ticket response commitments if the support team has no after-hours staffing. Conversely, a team may respond quickly while the service remains disrupted for a long time.

Manage these targets separately:

- Availability/latency/error SLOs.
- Incident acknowledgement target.
- First human response target.
- Mitigation/restoration target if committed.
- Resolution target or update cadence.
- Support channel availability.

Each target needs a measurement method, data source, and owner.

## 6. Choosing 8x5, 12x5, 24x7, or Follow-the-Sun

Common models:

| Model | Meaning | Suitable when |
|---|---|---|
| 8x5 | 8 hours per day, 5 business days | Demand is mainly during business hours, low after-hours risk |
| 12x5 | 12 hours per day, 5 days | Customers span multiple time zones, low weekend demand |
| 16x5 | 16 hours per day, 5 days | Need extended weekday hours without weekend coverage yet |
| 24x5 | 24 hours per day, weekdays | Continuous weekday operations, different weekend demand |
| 24x7 | Continuous all day including weekends/holidays | Critical flows or continuous support obligations |
| Follow-the-Sun | Teams across multiple time zones hand off sequentially | Geographically distributed teams and standardized handovers |
| Business-hours + on-call | Routine requests in business hours; critical incidents covered after hours | Need to control cost while still protecting critical services |

Do not choose a model based on its name alone. You must define start/end hours, applicable days, holidays, time zones, and the types of requests covered.

### Example of Time-Zone-Based Hours

A service serving customers in Vietnam and Singapore might choose support hours of 08:00–20:00 ICT/SGT for routine requests while maintaining 24x7 incident on-call for P1s. Vietnam uses UTC+7 and Singapore uses UTC+8, so local time or UTC must be explicitly specified to avoid a one-hour offset error.

When serving multiple countries, store support hours using IANA time zones such as `Asia/Ho_Chi_Minh` or `Asia/Singapore` rather than writing only “GMT+7” if DST rules could apply in other regions.

## 7. Business-Hours Support Combined with After-Hours On-Call

This model is commonly used when most requests are non-urgent, yet critical incidents still require continuous response.

During support hours:

- The service desk handles tickets, questions, and change requests.
- Support engineers handle P2/P3/P4 according to SLA.
- Service owners and dependency owners participate as needed.

After hours:

- The portal continues accepting tickets and sends automated acknowledgements.
- P1/P2 incidents are routed to on-call via paging per policy.
- P3/P4 requests wait until the next support window.
- Security or data-loss requests have a dedicated escalation path.

This model only works if severities are clearly defined, paging works, and someone is genuinely accountable for receiving pages. An email sent to a shared mailbox is not on-call coverage.

## 8. Defining Severity and Response Times

Severity must be based on impact, scope, and urgency—not on the job title or impatience of the reporter.

Illustrative example:

| Severity | Impact | Target response | Coverage |
|---|---|---:|---|
| P1 / Critical | Core service down, data loss, or widespread impact | 15 minutes | 24x7 on-call |
| P2 / High | Key functionality degraded, many users affected, limited workaround | 30 minutes | By tier; may be 24x7 |
| P3 / Medium | Limited impact, workaround available | 4 business hours | Business hours |
| P4 / Low | Questions, routine requests, or minor low-impact bugs | 1 business day | Business hours |

These times are examples only, not default commitments. Contracts, SLOs, organizational capacity, and service criticality determine actual values.

Severity needs escalation and de-escalation rules. If a P3 spreads or the workaround ceases to work, the ticket must be upgraded in severity and routed accordingly. If a P1 has been mitigated, the level may change, but the incident still needs monitoring until closure criteria are met.

## 9. Defining When the SLA Clock Runs

A response SLA must define start triggers and stop/pause conditions:

- Does it start when the ticket is successfully created or when it is triaged?
- Do after-hours requests start the clock immediately or at the next support window?
- Does an automated acknowledgement count as first response?
- Does time spent waiting on the customer pause the clock?
- Is time spent waiting on a vendor or dependency excluded?
- How are holidays and maintenance windows counted?
- Does a reopened ticket start a new clock?

For example, a P3 request created at 22:00 Friday in an 8x5 model might start its business-hours SLA clock at 09:00 Monday if the contract defines it that way. A P1 must still follow the 24x7 on-call path if committed.

Do not arbitrarily stop the clock simply because a ticket was reassigned to another group. Internal responsibility may shift, but the customer commitment must still be managed continuously.

## 10. Time Zones, Holidays, and Daylight Saving Time

Support hours must specify:

- Official contractual time zone.
- Time zone displayed on the portal.
- Applicable business days and holidays.
- Holiday calendars per country or region.
- Handling of observed/compensatory holidays.
- Daylight Saving Time (DST) if applicable in the region.
- Time zone used in logs, tickets, and audit records.

Store technical timestamps in UTC and display them in the customer’s or support team’s time zone. Shift schedules should use a time zone database/IANA identifiers to handle DST rather than manually adding or subtracting fixed offsets.

If customers and the support team are in different time zones, the contract must state which time zone governs support hours. Avoid phrases like “local business hours” without specifying whose locality applies.

## 11. Designing Follow-the-Sun

Follow-the-Sun transfers responsibility across teams in multiple time zones to maintain extended or 24x7 coverage without forcing one team onto continuous night shifts.

A model might include:

- APAC team handles coverage during Asian business hours.
- EMEA team takes over when APAC finishes.
- Americas team takes over during Americas business hours.
- The incoming team receives open incident states, tickets, and active actions.

This model only works when handover is standardized. Each shift handover must record:

- Incident/ticket ID and severity.
- Current impact and timeline.
- Hypotheses tested and evidence.
- Active mitigations.
- Risks and next actions.
- Current owner and incoming recipient.
- Next scheduled update time.

Do not hand over via a verbal call alone or a chat link lacking context. The incoming recipient must confirm acceptance of responsibility and know how to escalate if the incident exceeds their capability.

## 12. Calculating Capacity and Shift Sustainability

24x7 coverage is not just a line in a document. The organization needs enough people, skills, backups, and rest periods to sustain the schedule.

When planning, consider:

- Coverage hours required per week.
- Number of qualified people in each rotation.
- After-hours page frequency and average handling duration.
- Potential number of concurrent incidents.
- Compensatory rest time and labor regulations.
- Vacations, sick leave, and backup personnel.
- Specialist needs for database, network, security, and dependencies.
- Remote response capability and production access permissions.
- On-call stipends, vendor costs, and follow-the-sun costs.

For example, a single role must be covered 168 hours per week. You cannot assume a small team will simply divide all these hours among themselves while still getting rest, training, and handling prolonged incidents. Include backups and realistic workload.

Do not rely on a single individual as permanent primary on-call for a critical service. A rotation needs enough qualified participants, backup coverage, and escalation paths to specialists or vendors when issues exceed scope.

### Tracking Rotation Health

Useful metrics:

- Page count per person/shift and by severity.
- After-hours page count and handling time.
- Rate of pages not acknowledged on time.
- Number of escalations to specialists.
- Consecutive on-call shifts or overtime hours.
- Rest time after prolonged incidents.
- Number of weeks without qualified backup coverage.
- Percentage of incidents requiring someone outside the rotation.

If page load is too high, improve alert quality, automation, or staffing. Do not treat sustained overtime as a viable coverage model.

## 13. Distinguishing Service Desk, On-Call, and Specialist Escalation

Support tiers have distinct responsibilities:

| Tier | Role | Example |
|---|---|---|
| L1 / Service Desk | Intake, verify details, triage, and handle standard guides | Check account, usage guidance, create ticket |
| L2 / Service Operations | Operational investigation, runbooks, and authorized mitigations | Restart worker, check queue lag |
| L3 / Engineering/Specialist | Fix code, database, network, or architectural issues | Hotfix, query plan, schema change |
| Incident Commander | Coordinate major incidents, priorities, and communications | Manage bridge, timeline, and incident decisions |
| Vendor/Provider | Support external dependencies | Cloud provider, payment gateway, or SaaS |

Not every P1 requires every tier to join immediately. Procedures should define conditions for engaging specialists and how to keep a single incident owner so multiple groups do not work in uncoordinated silos.

## 14. Support Channels by Window

Each channel must describe its operating hours and after-hours handling:

- Portal/ticket: may accept requests 24x7 while humans process them on schedule.
- Email: unsuitable as the sole channel for P1 because it does not guarantee paging.
- Phone/pager: for urgent incidents based on severity and rotation.
- Chat/bridge: for incident coordination; requires an owner and retention policy.
- Status page: provides status updates to customers.
- Self-service/knowledge base: assists with common requests after hours.

If a portal accepts requests after hours, clearly display when a human response is expected. If P1 requires calling a hotline, publish usage conditions and reporter verification methods to prevent abuse.

Emergency channels must be tested periodically. Outdated phone numbers, unreceived pages, or time-zone routing errors can reduce a 24x7 commitment to paper only.

## 15. Coverage for Dependencies and Vendors

A service may have internal on-call engineers, yet a critical dependency is only supported by its vendor during business hours. This is a gap that must be documented in the service profile.

For each dependency, record:

- Criticality and failure modes.
- Provider support hours.
- Provider severity levels and response SLAs.
- Emergency contact channels.
- Information required when opening a case.
- Self-mitigation or failover capabilities.
- Workarounds when the provider has not responded after hours.
- Support contract tier and expiration date.

Do not promise customers recovery times that depend on a provider the organization does not control. Distinguish internal response targets, vendor escalation times, and final restoration times.

If a dependency is a single point of failure, the ORR must record the risk and the decision to accept, mitigate, or re-architect it.

## 16. Aligning Support Hours with Maintenance and Releases

Support hours must cover risky production changes. Do not deploy major changes when no one with the necessary permissions and skills is available to monitor them.

A release/change plan must specify:

- Deployment window and observation window.
- Release Owner and Release Observer.
- Primary/backup on-call.
- Dependency owner and vendor contact.
- End of regular support hours.
- Conditions for extending observation or handing over.
- Who has authority to pause, rollback, or roll forward.

If a release starts before the end of business hours but its observation window extends into the night, ensure a clear handover to on-call or schedule the release when enough staff are available to monitor it.

## 17. After-Hours Escalation

Escalation must be driven by severity, acknowledgement time, and handling capability.

A reference flow:

1. Monitoring or a customer reports an incident.
2. The system determines severity and routes to primary on-call.
3. Primary acknowledges within the target time.
4. If unacknowledged, the paging system calls the backup.
5. If beyond capability, engage the service owner or specialist.
6. If impact is widespread, assign an Incident Commander and open an incident bridge.
7. If an external dependency is involved, open a case via the provider’s emergency channel.
8. Update customers per the communication cadence.
9. Once restored, continue monitoring and hand over action items.

Escalation timers must be configured and rehearsed. Sending a single page and waiting indefinitely is not an escalation mechanism.

## 18. Examples of Support Hour Design for Three Service Types

### Internal Reporting Service

- Service hours: 06:00–22:00 business days.
- Support hours: 08:00–17:00, Monday to Friday.
- P1: escalate to platform on-call if an outage blocks critical executive reporting.
- P3/P4: handled during support hours.
- After hours: portal and knowledge base remain available.

This model fits if data can be reprocessed, there are no real-time transactions, and users have workarounds.

### Payment API

- Service hours: 24x7.
- Incident coverage: 24x7 primary/backup on-call.
- P1: page immediately, acknowledgement target per commitment.
- P2: 24x7 if transaction rate or reconciliation is impacted.
- Integration requests and general questions: business hours.
- Payment gateway provider: contractual hotline and tested fallback.

This is a business-hours support model combined with 24x7 incident response.

### Multi-Time-Zone SaaS Platform

- Service hours: 24x7.
- Support hours: follow-the-sun across regions with support teams.
- P1/P2: continuous incident on-call, independent of routine ticket schedules.
- P3/P4: handled per customer region business hours or contract.
- Handover: uses incident records and confirmed ownership transfer between regions.

This model requires unified schedules, a shared knowledge base, and a verifiable handover process.

## 19. Communicating Support Hours to Customers

Support hour information should appear consistently across contracts, the service catalog, the portal, and the status page.

Information to publish:

- Support days and hours.
- Time zone.
- Holidays or exceptions.
- Contact channels for each severity.
- How severity is classified.
- Acknowledgement/first-response targets.
- Scope of 24x7 support if it applies only to urgent incidents.
- How to submit requests after hours.
- Maintenance notification schedule.

Avoid terms like “always available” or “24/7 support” without appropriate live staffing. If multiple service tiers exist, state clearly which tier receives which coverage and how to upgrade.

## 20. Reviewing and Adjusting Support Hours Using Data

Support hours are not an immutable decision. Review periodically and whenever changes occur:

- Expansion into new countries or time zones.
- Contract or support tier changes.
- Changes to SLOs/RTOs.
- Increase in after-hours incidents.
- Page load exceeding rotation capacity.
- Launch of new features or dependencies.
- Changes in business operating hours.
- Provider changes to support policies.

Metrics to track:

- Ticket volume by hour/day/time zone.
- After-hours P1/P2 count and acknowledgement time.
- First response and resolution by severity.
- Service restoration time.
- SLA breaches and root causes.
- Rotation page load and overtime.
- Rate of incomplete handovers.
- Incidents delayed due to missing specialists or vendors.

If data shows many P3/P4 requests occurring after hours without major impact, improve self-service or expand the portal rather than creating an engineering night shift. If P1s occur frequently at night and affect customers, evaluate 24x7 coverage or improve self-healing.

## 21. Common Mistakes

- **Equating service hours with support hours:** customers expect 24x7 human response when only the service runs continuously.
- **Counting auto-replies as first human response:** SLA metrics look good on paper but do not reflect real support.
- **Omitting time zones:** customers and support teams interpret start/end times differently.
- **Ignoring holidays:** SLAs are breached during predictable holiday periods.
- **Running 24x7 without backup:** a single person cannot sustain a rotation long-term.
- **Unclear severity definitions:** routine requests trigger pages or critical incidents are not prioritized.
- **Never testing paging:** outdated phone numbers, escalation policies, or schedules fail silently.
- **Missing handovers:** incidents lose context across regions or shift changes.
- **Overlooking provider coverage:** internal staff are 24x7 on-call while a key dependency lacks support.
- **Over-promising rigid resolution times:** timelines dependent on third parties or complexity cannot be guaranteed.
- **Failing to review with data:** hours no longer match actual customer demand and load.
- **Relying on overtime as an operating model:** increases fatigue and missed alerts.

## 22. Incorporating Support Hours into Operational Readiness Review

ORR must confirm that support hours align with service criticality, contracts, SLOs, and staffing capacity.

| Review area | Question to answer | Suitable evidence |
|---|---|---|
| Service criticality | What is the impact if the service fails after hours? | Service tier, impact assessment, and dependency map |
| Service vs support hours | When does the service run and when is human support available? | Service catalog and support policy |
| SLA/SLO | Are response, mitigation, restoration, and availability defined separately? | SLA, SLO, SLI, and clock calculation rules |
| Coverage model | 8x5, 24x7, follow-the-sun, or business-hours + on-call? | Support schedule and decision record |
| Time zone/calendar | How are time zones, holidays, and DST handled? | Configured support schedule and holiday calendar |
| Severity/routing | Are P1–P4 routed and escalated to the right people? | Severity matrix, paging policy, and routing test |
| Staffing | Are there enough primary, backup, and specialist staff? | On-call roster, skill matrix, and capacity review |
| Handover | How are incidents transferred across shifts/regions? | Handover template and exercise results |
| Dependencies | Do providers have corresponding coverage? | Vendor support contracts and escalation contacts |
| Customer communication | Do customers know support hours and channels? | Portal, contract, service catalog, and status page |
| Continuous review | Is there data to adjust support hours? | Ticket/page metrics, SLA reports, and rotation health |

Before the review, the Service Owner should prepare the support schedule, severity matrix, on-call roster, escalation test results, holiday calendar, provider contacts, and a sample incident handover. For critical services, rehearse after-hours paging and verify backup acknowledgement.

If the organization does not yet have staffing for 24x7, clearly document covered scope, after-hours gaps, mitigations, and who accepts the risk. Do not list 24x7 in the service profile if only automated ticket intake exists.

## 23. Checklist for Defining Support Hours

1. Service hours and support hours are defined separately.
2. Criticality, business impact, and customer usage windows have been assessed.
3. SLAs, SLOs, RTOs, and severities clearly map to coverage.
4. Acknowledge, first human response, mitigation, restoration, and resolution are distinguished.
5. An 8x5/12x5/16x5/24x5/24x7/follow-the-sun model is chosen based on data and risk.
6. Time zones, business days, holidays, and DST are explicitly documented.
7. P1/P2 incidents have after-hours paging and escalation per commitments.
8. P3/P4 requests have intake and handling rules during support hours.
9. Primary, backup, specialist, and Incident Commander roles are defined.
10. Rotations have sufficient skill, compensatory rest, and backup plans.
11. Paging, hotlines, portals, and notifications are tested periodically.
12. Dependency/vendor support hours and escalation paths are recorded.
13. Release/change observation windows have monitoring coverage and handover.
14. Handovers between shifts or regions have records and confirmed acceptance.
15. Customers are accurately informed of hours, channels, and response targets.
16. Ticket volume, page load, SLA breaches, and rotation health are reviewed periodically.
17. Coverage gaps have mitigations, owners, and formal risk acceptance.

Appropriate support hours meet actual impact and customer commitments through sustainable operational capacity. By clearly distinguishing service hours, support hours, and each response milestone; choosing coverage by criticality; and governing time zones, schedules, escalation, and handovers, the team ensures incidents are picked up on time and support accountability never falls through the cracks.
