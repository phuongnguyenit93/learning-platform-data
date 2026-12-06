# Standardizing Severity Classification and Communication

When a service experiences an incident, different teams may observe the same symptom yet assess it differently. The application team sees some failing requests; the support team receives numerous complaints; the data team detects a backlog; the business team worries that transactions are affected. If each group uses a different severity scale, coordinating resources and notifying stakeholders will be slow, inconsistent, or cause confusion.

**Severity classification** is the process of assessing the impact and urgency of an incident according to shared criteria. **Communicating severity** is delivering the determined level along with affected scope, status, actions, and next update time to the right audience. These two activities require a unified process so that the reporter, incident commander, engineering teams, support, and communications owners share the same understanding of severity.

In the DevOps Reliability Operations module, severity helps determine how responders are mobilized, handling priority, update cadence, and leadership or partner involvement. It is also an input for incident response, escalation, status communication, and Operational Readiness Review (ORR). Severity levels must be based on observed impact and substantiated risk, and reassessed as new information arrives. Communications must be accurate, clear, include timestamps and next actions, and avoid speculating on root causes or promising recovery times without evidence.

## 1. Distinguishing incident, severity, and priority

Before classifying, the concepts used in the process must be standardized.

- **Incident:** an event or series of events that disrupts, degrades, or threatens service quality, data, security, or business operations.
- **Severity:** the level representing the degree of impact and urgency of an incident on users, data, services, and the organization.
- **Priority:** the order in which a task is handled relative to other work, based on severity, deadlines, resources, and management decisions.
- **Impact:** the actual or reasonably expected consequence of the incident.
- **Urgency:** the speed of action required to prevent impact from growing further or to meet obligations.
- **Status:** progression state such as investigating, identified, mitigating, monitoring, or resolved.
- **Escalation:** transferring or expanding handling responsibility to the appropriate specialist, management, or partner level.

Severity and priority are related but not synonymous. A SEV-1 incident usually has high priority, but a maintenance task with an imminent regulatory deadline can also have high priority even though it is not an incident. Conversely, a low-severity incident still needs to be handled according to commitments and on-call schedules.

Ticket priority should not replace incident severity. The incident record needs its own severity field, while individual action items can have separate priorities and owners.

## 2. Defining impact criteria

A severity scale is meaningful when teams evaluate the same impact dimensions. It should not rely solely on ticket counts, CPU usage, failed request counts, or the reporter's perception.

### Impact dimensions to consider

| Impact dimension | Assessment questions | Examples |
|---|---|---|
| Users | How many users or tenants are affected? Are any critical groups affected? | All users cannot log in; a major tenant cannot create orders |
| Business journeys | Which core functions are disrupted? Is there a workaround? | Unable to complete payment; reporting is slow but can still be rerun |
| Availability and latency | What are the error rate, response time, and duration of degradation? | Checkout failure rate spikes sharply; p99 breaches SLO |
| Data | Is any data lost, corrupted, duplicated, exposed, or inconsistent? | Transactions recorded twice; customer data accessed without authorization |
| Security and privacy | Are there signs of intrusion, credential exposure, or unauthorized access? | Tokens exposed; tenant data potentially viewable across boundaries |
| System scope | Is one service, multiple services, a region, or the entire platform affected? | One zone loses connectivity; shared identity provider is disrupted |
| Time | How long has the impact lasted, and is it growing rapidly? | Queue age increases continuously and is about to breach a deadline |
| Recoverability | Can we safely roll back, fail over, or use a workaround? | No data backup available that can restore within RTO |
| Obligations | Does it affect contracts, regulations, or reporting obligations? | Unable to process transactions within the committed window |
| Cascading impact | Can the incident spread to other dependencies or services? | A shared queue slows down multiple consumers |

### Measuring user scope

When possible, use metrics with a known source and timestamp:

- Number of affected users/tenants.
- Percentage of failed requests or transactions.
- Number of affected regions/zones or customer segments.
- Number of transactions pending, failed, or in an unknown state.
- Percentage of core functions that are unusable.

Absolute numbers must be placed in context. 500 users in an internal system may represent the entire operational staff; 500 users in a service with tens of millions of users may be a small fraction. A single tenant accounting for a large share of revenue or operating a critical workflow can also elevate impact even when the tenant count is low.

### Workarounds and degraded mode

Assess whether users can safely continue their work:

- Is a workaround available and verified?
- Does the workaround increase the risk of data loss or corruption?
- Do users have to perform manual steps?
- Are there limits on volume or duration for using the workaround?
- Who is responsible for user guidance and subsequent reconciliation?

Do not treat a high-risk or purely theoretical workaround as a reason to reduce severity. If users have to retry transactions and risk double charging, that workaround cannot be considered safe.

## 3. Evaluating impact and urgency separately

An incident with high impact that is already contained may require a different response than an incident with small impact that is spreading rapidly. Separating impact and urgency helps teams understand why an incident is assigned a specific level.

### Impact

Impact describes the extent of damage or degradation:

- Criticality of the affected journey.
- Number of users, tenants, or transactions.
- Lost, corrupted, or exposed data.
- System and dependency scope.
- Legal, contractual, and financial obligations.
- Impact on safety or critical operations.

### Urgency

Urgency describes the remaining time to act:

- Is the impact growing or stable?
- Is there a risk of breaching SLOs, RTO, RPO, or business deadlines?
- Could data be lost without early intervention?
- Are credentials or vulnerabilities being actively exploited?
- Is there a temporary workaround and how long will it remain effective?
- Is there a limited recovery window or maintenance window?

### Example impact/urgency matrix

| Impact | Urgency | Response approach |
|---|---|---|
| High | High | Trigger emergency incident response, assign incident commander, and mobilize relevant teams |
| High | Lower | Maintain high-level coordination, reduce risk, and plan time-bound remediation |
| Lower | High | Assign the appropriate team to act quickly before impact expands |
| Low | Low | Monitor, handle through standard workflows, or create a problem/change record |

This matrix supports discussion; final severity must follow the organization's unified rubric. A security or data incident may require triggering a specialized workflow even if the number of affected users has not yet been determined.

## 4. Designing a shared severity scale

An organization needs a simple scale with clear enough criteria for all teams to apply. Level names can be SEV-0 through SEV-3, Critical/High/Medium/Low, or P1 through P4. There is no single mandatory naming scheme across all organizations. What matters is that definitions, scope, and corresponding actions are published and used consistently.

The table below is an illustrative four-level rubric. Organizations should calibrate thresholds based on criticality, scale, SLOs, obligations, and on-call capacity.

| Level | Impact description | Typical examples | Coordination |
|---|---|---|---|
| **SEV-1 Critical** | Core service or journey unavailable broadly; severe data loss/corruption/exposure; or urgent safety/obligation risk | Unable to log in or pay across multiple regions; suspected unauthorized access to sensitive data; loss of transaction data | Immediate incident commander; mobilize specialist teams; frequent internal updates and external communications per policy |
| **SEV-2 High** | Important functionality significantly degraded, many users/tenants affected or limited workaround; high risk of breaching SLO/deadline | Checkout failing in a major region; order processing queue exceeding deadline; a critical dependency unavailable with only limited fallback | Incident lead/owner coordinates; escalate specialists; update at the severity cadence |
| **SEV-3 Moderate** | Limited impact, a subset of users or secondary functionality affected; safe workaround exists; no signs of spreading | A periodic report is delayed; a secondary integration fails with successful retries; a small group hits an error with a workaround | Service team handles via incident workflow; update stakeholders at milestones |
| **SEV-4 Low** | Minor impact or negligible degradation; no core journeys affected; large-scale incident coordination not needed | A single self-recovering alert; non-blocking UI glitch; issue affecting only non-production environments | Monitor or handle via standard support/problem workflow |

### Automatic or mandatory escalation criteria

Certain conditions should immediately trigger a SEV-1 assessment or a specialized workflow, regardless of user count:

- Evidence or credible suspicion of sensitive data exposure.
- Unauthorized access, compromised credentials, or sabotage.
- Loss or corruption of transaction data that cannot be safely reconciled.
- Outage of a service supporting safety or critical obligations.
- Risk of rapid spread through a shared dependency.
- Ability to recover within RTO/RPO is no longer assured.

For security incidents, privacy incidents, or safety events, security/privacy/legal escalation must be triggered per policy. Operational severity does not replace security incident classification or legal reporting obligations.

### Criteria that should not be used alone

Severity should not be decided solely based on:

- CPU or memory crossing a threshold.
- Number of alerts.
- Number of created tickets.
- Job title of the reporter.
- Duration an engineer has already spent working.
- A single failed request without broader impact.
- A dashboard showing no data without checking telemetry health.

These signals can serve as supporting evidence, but they must be tied to actual impact or risk.

## 5. Initial classification when information is incomplete

At the start of an incident, teams rarely know the full user count, cause, or scope. Do not wait until every detail is confirmed before assigning severity.

### Initial classification principles

1. Base it on available evidence and explainable assumptions.
2. Choose a level sufficient to mobilize responders and protect users.
3. Explicitly record what is known, what is unknown, and how it will be verified.
4. Set a reassessment time.
5. Upgrade or downgrade the level when new data changes the assessment.
6. Do not downgrade severity just because the root cause has not yet been found.

If there are signs of severe risk but scope is unclear, temporarily classify higher during verification. Temporary elevation must state a rationale and review time so the temporary level does not remain unreviewed.

### Confidence level

Assessment confidence can be recorded as:

- **Confirmed:** impact verified by telemetry, logs, transaction records, or validated reports.
- **Likely:** multiple consistent signals exist, though part remains unverified.
- **Suspected:** indicators warrant investigation, but evidence is insufficient to conclude.
- **Unknown:** insufficient data to assess.

Confidence is not severity. An incident with high severity and low confidence may still require emergency coordination if potential risk is large.

### Recording assumptions

The incident record should clearly state:

- Evidence source.
- Observation timestamp.
- Confirmed scope.
- Scope under investigation.
- Assumptions used for classification.
- Person making the assessment.
- Next review time.

This helps incoming shift responders understand why the severity level was chosen and which data needs updating.

## 6. Who has authority to set and change severity?

A process needs someone ultimately accountable for the severity decision. Otherwise, teams may debate at length or change the level without notifying others.

### Roles

| Role | Responsibility |
|---|---|
| Reporter / first responder | Record symptoms, timestamp, detection source, and initial impact |
| Incident commander (IC) | Coordinate the incident, confirm severity, assign work, and set update cadence |
| Technical lead | Assess technical scope, hypotheses, mitigation, and recovery |
| Service owner | Provide service criticality, business impact, and service-level decisions |
| Communications lead | Prepare information for users, customers, and stakeholders per policy |
| Security/privacy lead | Assess security/privacy impact and escalation obligations |
| Business owner | Assess business impact, workarounds, and risk acceptance |
| Executive sponsor | Engage when impact crosses organizational thresholds or requires executive decisions |

In small incidents, one person may hold multiple roles. In large incidents, separate coordination, technical investigation, and communications so the IC is not overwhelmed doing everything.

### Decision authority

- The first responder can assign a preliminary severity to trigger response.
- The IC confirms and maintains severity throughout the incident.
- The service/business owner provides data and challenges the assessment when evidence supports it.
- The security/privacy lead has authority to invoke specialized workflows per policy.
- Severity changes must be recorded in the incident timeline.
- If disagreement arises, the IC logs the views, applies the user-protection principle, and escalates to the incident management authority within defined time limits.

Absolute consensus should not be required before mobilizing responders for a serious incident. The process should allow protective action first and decision review afterward.

## 7. Linking severity to actions and mobilization levels

Severity is only useful when it leads to clear actions. Each level must define minimum requirements for response, coordination, escalation, and communication.

### Illustrative action matrix

| Action | SEV-1 | SEV-2 | SEV-3 | SEV-4 |
|---|---|---|---|---|
| IC | Assign immediately | Assign incident lead/IC per policy | Can be coordinated by service owner | Not required |
| Engineering | Mobilize relevant teams in parallel | Mobilize owner and needed specialists | Handled by service team | Standard support queue |
| Business owner | Engage early | Engage when important journeys are affected | Consult as needed | On request |
| Security/privacy | Mandatory if related indicators appear | By trigger | By trigger | By trigger |
| Executive | Per organization threshold | Based on impact and duration | Usually no | No |
| Status update | Short cadence, clearly published | Periodic cadence | At material state changes | On resolution/outcome |
| Post-incident review | Mandatory | Per policy | Conditional | Optional |

This is a reference framework. Each action must be tied to specific roles, channels, and timelines in the incident policy.

### Severity does not replace specialist escalation

A SEV-3 incident may still require paging a database specialist immediately if the cause lies in the database. A SEV-1 incident may require mobilizing application, network, platform, security, and business teams simultaneously. Severity determines the coordination level; routing determines who has the expertise to handle it.

## 8. Communicating severity to different audiences

Not every audience needs the same level of detail. Content for engineers needs enough data to investigate; content for customers needs impact descriptions and workarounds; content for leadership needs status, risks, and decisions requiring support.

### Audience groups

- On-call and engineering teams.
- Incident commander and service owner.
- Support/customer success.
- Business owner and leadership.
- Customers or users.
- Security, privacy, legal, and compliance.
- Vendors or managed service providers.
- Dependent teams or downstream consumers.

### Minimum information in an update

A severity communication should include:

1. Incident ID and an understandable title.
2. Current severity and assessment timestamp.
3. Status: investigating, identified, mitigating, monitoring, or resolved.
4. Affected services, functions, regions, or user groups.
5. Observed symptoms and start time if known.
6. Confirmed impact and what is still under investigation.
7. Workaround or user guidance if available.
8. Actions currently underway.
9. Coordinating team or role.
10. Next update time or condition for issuing the next notice.

Do not include full raw logs, internal hostnames, individual names, IP addresses, exploit details, or customer data in public communications.

### Separating internal updates and external updates

Internal updates may include technical hypotheses, dependencies, commands being run, and mitigation risks. External updates should use plain language, focusing on affected functionality, how users can respond, and when the next update will arrive.

If the cause is unconfirmed, state clearly that it is under investigation. Do not publish a hypothesis as fact merely because it is being tested.

## 9. Setting update cadence and communication triggers

Too few updates leave stakeholders unaware of incident progress. Too many updates with no new information erode trust and add load to responders.

### Illustrative cadence

| Level | Internal coordination | External/status update |
|---|---|---|
| SEV-1 | Brief updates every 15 minutes or on significant change | Per policy, e.g., every 30 minutes or when impact/status changes |
| SEV-2 | E.g., every 30 minutes or at milestones | E.g., every 60 minutes or per customer commitments |
| SEV-3 | On significant change or agreed schedule | When user impact warrants notification |
| SEV-4 | Per ticket/work item | Usually no status page needed |

Intervals are examples only. Organizations must set cadence based on severity, SLAs, customer tiers, regulations, and communications capacity. Once a next update time is announced, send the update on time even if no major change has occurred; state clearly that there is no new information and note ongoing steps.

### Events requiring immediate updates

- Severity is upgraded or downgraded.
- Affected scope changes significantly.
- A new workaround or mitigation is available.
- Data or security risk is discovered.
- Service transitions from outage to degraded or vice versa.
- Decision is made to roll back, fail over, or disable a feature.
- Incident transitions to monitoring or resolved.
- Expected recovery time changes significantly.
- Requested by a regulator or customer under policy.

### Timestamps and timezones

Use clear timestamps, ideally stored internally in UTC and displayed in a timezone appropriate for the audience. Avoid vague phrases like "this morning," "just now," or "almost done" in the incident timeline. Record start, detection, classification, notification, mitigation, and recovery times so the sequence can be reconstructed.

## 10. Status pages and customer notifications

A status page lets users know whether a service is operational, degraded, or disrupted. It must align with the incident record without necessarily exposing every internal detail.

### Component statuses

Statuses that can be used:

- **Operational:** functioning normally.
- **Degraded Performance:** usable, but slow or with reduced quality.
- **Partial Outage:** a subset of functionality or user groups is affected.
- **Major Outage:** core functionality or a broad scope is unusable.
- **Maintenance:** undergoing planned maintenance.

Names and statuses must be consistent across the status page, support, and incident management. Do not show "Operational" just because a health check succeeds while business journeys are still failing.

### Status update content

A good status update should answer:

- Which function is affected?
- What symptoms might users experience?
- Since when?
- Is there a safe workaround?
- What is the team doing?
- When will the next update be provided?

Do not disclose sensitive data, security details, or unconfirmed causes. For security incidents, coordinate with security/privacy/legal to determine content and timing of disclosure.

### Targeted customer notifications

If only one region, tenant, or feature is affected, state the exact scope. Do not notify all customers when only one group is affected unless policy requires it. Conversely, do not narrow the stated scope without sufficient evidence that other groups are unaffected.

## 11. Communicating severity changes

When severity changes, communicate both the new level and the reason. Do not simply change a label in a ticket.

### Upgrading severity

Upgrade when:

- The number of affected users or tenants increases.
- A core journey becomes disrupted.
- A workaround is no longer safe or available.
- Error rate/latency crosses severe thresholds.
- Data loss, corruption, or exposure is detected.
- The incident spreads to another region or dependency.
- RTO/RPO or obligations are at risk of breach.
- Current mitigation fails to contain impact.

An upgrade announcement should clearly state the trigger and coordination changes, such as adding an IC, mobilizing security, or increasing cadence.

### Downgrading severity

Downgrade only when evidence shows impact has decreased and short-term recurrence risk is controlled. This may require:

- Error rates returning within thresholds over an observation window.
- User journeys confirmed working.
- Backlogs or replication lag decreasing.
- Workarounds verified.
- No remaining signs of spread.
- Security/privacy lead confirming containment status if relevant.
- Owner agreeing to transition to monitoring.

Do not downgrade severity merely because the team found the root cause, deployed a patch, or alert volume dropped. A known root cause does not mean impact has ended.

### Preserving history

The incident timeline must record:

- Previous and new severity.
- Timestamp of change.
- Decision maker.
- Evidence or rationale.
- Coordination actions that changed.
- People or groups notified.

Do not overwrite old severity values in a way that loses history. Keep current severity in a primary field and log every transition in the timeline.

## 12. Managing disagreements about severity

In large incidents, groups may assess impact differently. For example, the application team sees 99% of requests succeeding, while a major customer segment cannot complete payments.

### Resolution process

1. Record each group's perspective and evidence.
2. Clarify which metric is being measured and which user group is being masked.
3. Determine business criticality and practical workarounds.
4. The IC makes a provisional decision using the rubric.
5. If a security/privacy or legal trigger exists, invoke the specialized authority.
6. Set a review time for when new data arrives.
7. Record the rationale and accountable decision maker.

### Principles when data is lacking

- Prioritize protecting users and data.
- Do not delay mobilization just because exact counts are not yet available.
- Do not substitute one group's intuition for evidence.
- Do not downgrade to avoid escalation or KPI impact.
- Do not upgrade solely to attract attention when criteria are not met.
- Keep a decision log for post-incident review.

The goal is a decision that is fast enough and revisitable, not debating to find a perfect number up front.

## 13. Severity classification and communication workflow

An applicable workflow:

1. **Log the incident.** Create an incident ID, timestamp, reporter, service, and symptoms.
2. **Verify initial scope.** Check user impact, business journeys, telemetry, and dependencies.
3. **Assess impact/urgency.** Use the rubric and specialized triggers.
4. **Assign provisional severity.** Choose a level sufficient to activate response.
5. **Assign IC and owners.** Clarify coordinator, technical lead, and communications lead.
6. **Communicate internally.** Share severity, status, scope, actions, and update cadence.
7. **Communicate externally if needed.** Follow policy for customers, status page, vendors, and regulatory paths.
8. **Reassess at checkpoints.** Upgrade/downgrade as evidence changes.
9. **Update status.** State impact, mitigation, workaround, and next update.
10. **Transition to monitoring/resolved.** Verify journeys and data before closing.
11. **Preserve timeline and evidence.** Record decisions, notices, and recipients.
12. **Conduct post-incident review.** Evaluate classification, cadence, and communication quality.

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Log incident ID and symptoms"]
    B --> C["Assess impact and urgency"]
    C --> D["Apply severity rubric and special triggers"]
    D --> E["Assign initial severity and IC"]
    E --> F["Notify internally and mobilize teams"]
    F --> G{"External notice needed?"}
    G -->|Yes| H["Status page / customer / vendor / regulatory path"]
    G -->|No| I["Continue investigation and mitigation"]
    H --> I
    I --> J["Reassess against evidence"]
    J --> K{"Impact controlled?"}
    K -->|No| L["Adjust severity, actions, and cadence"]
    L --> I
    K -->|Yes| M["Monitoring and recovery verification"]
    M --> N["Resolved, timeline, and post-incident review"]
~~~

## 14. Internal update template

The template below helps teams communicate using a consistent structure. Replace placeholders with verified data.

~~~text
[INCIDENT UPDATE] INC-YYYY-NNNN
Severity: SEV-2 (High)
Status: Investigating
Service: order-api
Environment/Region: Production / region-a
First observed: YYYY-MM-DD HH:mm UTC
Last updated: YYYY-MM-DD HH:mm UTC

Impact:
- A portion of order creation requests in region-a are failing or responding slowly.
- Affected tenant scope and transaction count are being verified.
- No confirmed evidence of data loss as of this update.

Current actions:
- Commerce team is checking database connection saturation.
- Platform team is correlating infrastructure changes near the start time.
- Support team is collecting reports from affected customers.

Workaround:
- If verified, describe how users can proceed safely.
- If no workaround exists, state clearly that no workaround is confirmed.

Incident command:
- Incident commander: [role/team]
- Technical lead: [role/team]
- Communications owner: [role/team]

Next update: YYYY-MM-DD HH:mm UTC
Incident record: [canonical incident link]
Runbook: [approved runbook link]
~~~

This template does not require listing individual names in broad channels. Use roles or teams where appropriate, while detailed contact information resides in access-controlled systems.

## 15. Customer status update template

Customer notifications should be concise, clear, and free of internal jargon.

~~~text
Subject: Order Service Incident Update

We are investigating an issue where some users are experiencing errors or slow response times when creating orders in [confirmed scope].

The issue has been observed since [time and timezone]. Our engineering team is investigating and implementing mitigation measures.

Current status:
- Affected scope: [confirmed functions/regions/customer groups].
- Impact: [symptoms users may encounter].
- Workaround: [verified workaround or "no confirmed workaround yet"].

We will provide the next update by [time]. If significant changes occur, information will be updated sooner at [status page].

We apologize for the disruption and thank you for your patience.
~~~

Do not include unverified causes, sensitive internal details, or unsupported recovery commitments. If legal requirements or a security incident are involved, content must be reviewed by authorized personnel before publication.

## 16. Coordinating communications in major incidents

Major incidents often require multiple people working in parallel. A communications lead prevents the IC from having to write every update while coordinating technical work.

### Division of responsibilities

- IC approves severity, status, and primary coordination content.
- Technical lead provides verified technical facts.
- Communications lead translates information into messages tailored to each audience.
- Support lead aggregates user reports and user guidance.
- Business owner confirms business impact and workarounds.
- Security/privacy/legal review content when data or regulatory obligations are involved.

### Message consistency

Use a single incident record as the source of truth. Status pages, support macros, emails, and internal updates must draw from the same timeline and status. If each channel writes independently, scope or timing details may conflict.

### When there is no new information

Send a brief update covering:

- What remains affected.
- Which checks have been completed.
- What is currently being verified.
- Why an ETA cannot be given yet.
- When the next update will occur.

Do not go silent just because there is no root cause yet. Recipients need to know the incident is still actively tracked and who is coordinating it.

## 17. Communicating security, data, and special-obligation incidents

An incident involving security or data requires coordination with security, privacy, legal, and compliance. Operational severity may be high, but legal notification decisions also depend on data type, scope, jurisdiction, contracts, and statutory deadlines.

### Principles

- Preserve evidence and restrict unnecessary access.
- Do not publish details that could help an attacker continue exploitation.
- Do not confirm a breach without proper authority and evidence.
- Do not delay invoking specialized workflows just because full scope is unknown.
- Use approved channels for restricted information.
- Document who decides content and timing of disclosure.
- Track notification deadlines separately from operational status updates.

### Separating decisions

Multiple parallel decisions may be needed:

- Operational severity of the service.
- Security incident level.
- Privacy/data incident classification.
- Customer impact level.
- Obligations to notify regulators or partners.

A SEV-1 rating does not automatically dictate legal disclosure content; a security incident may require reporting even before a user-facing outage occurs.

## 18. Transitioning severity to monitoring and resolved

When the service recovers, do not close the incident as soon as one dashboard turns green. Verify user journeys, backlogs, data, and recurrence risk.

### Monitoring

Transition to monitoring when:

- Mitigation has reduced impact.
- Critical journeys are working again.
- Relevant metrics remain stable over an appropriate observation window.
- Queues/backlogs/replication lag are returning to normal levels.
- No new errors exceed thresholds.
- Someone is accountable for ongoing monitoring.

Updates must clearly state the service is being monitored, which functions have recovered, and what limitations remain.

### Resolved

Mark as resolved only when:

- User impact has ended, or remaining issues have been spun off into separate owned items.
- Data and transactions have been reconciled as required.
- No emergency actions remain underway.
- Service owner/IC confirms recovery.
- Stakeholders have been updated.
- Timeline and evidence are saved.

Resolved does not mean the root cause is permanently fixed. If a permanent fix is needed, create a problem record or follow-up action with an owner and deadline.

### Closing communications

The status page should update its state and record recovery time. A summary of the cause may be provided once confirmed and approved for disclosure. If investigation continues, clarify what has recovered and what follow-up remains.

## 19. Measuring classification and communication quality

The severity process should be evaluated using post-incident data to detect misassigned levels, late updates, or missed stakeholders.

### Suggested metrics

- Time to initial severity assignment.
- Time from detection to IC assignment.
- Time to first internal update.
- Time to first external update when required.
- Update cadence adherence.
- Percentage of incidents reclassified.
- Severity changes with documented rationale.
- Percentage of incidents with impact evidence.
- Percentage of critical incidents with complete audience coverage.
- Number of conflicting status messages.
- Time to correct inaccurate communication.
- Post-incident stakeholder feedback.

Do not set a goal of "never changing severity." Reclassification is normal as new data emerges. More useful metrics measure whether decisions were timely, well-founded, and clearly communicated.

### Reviewing misclassifications

After an incident, examine:

- Was initial impact underestimated?
- Was severity upgraded too late?
- Did aggregate metrics mask an affected user segment?
- Was severity downgraded before verifying recovery?
- Was severity confused with priority or ticket status?
- Were any stakeholders missed in notifications?
- Did any update contain speculation or false commitments?
- Did the rubric lack triggers or clear criteria?

Review findings should drive updates to rubrics, dashboards, training, or contact matrices where appropriate.

## 20. Testing the process before production

Severity policies must be rehearsed. Reading a severity table does not prove on-call staff can classify and communicate accurately under pressure.

### Drill scenarios

- Main API completely unavailable.
- One region fails while another remains operational.
- Only one large tenant cannot complete transactions.
- Error rate is low, but data shows signs of duplicate writes.
- Queue age is climbing and about to miss a business deadline.
- Security alert indicates credentials may be exposed.
- Telemetry backend loses data while the service degrades.
- A workaround exists but carries business risk.
- Scope starts small and spreads across multiple services.
- Mitigation succeeds, but recurrence risk requires monitoring.

### Drill evaluation criteria

- Reporter creates an incident record with complete information.
- Initial severity matches the rubric.
- IC is assigned and holds decision authority.
- Specialist teams are mobilized appropriately.
- Internal audiences receive updates within cadence.
- External updates are approved and accurate.
- Severity upgrades/downgrades include rationale.
- Status page accurately reflects impact.
- Shift handoffs preserve timeline and next update time.
- Incident transitions to monitoring/resolved based on evidence.

Drills should have an observer recording timings and friction points. Afterward, update policies and runbooks accordingly.

## 21. Incorporating results into Operational Readiness Review

ORR must confirm the service has clear severity criteria, decision makers, audiences, and communication channels before entering production.

Questions to answer:

- Does the severity rubric define impact, urgency, and examples?
- Are security, data, and special-obligation triggers described?
- Are severity, priority, and incident status distinguished?
- Do first responders know how to assign an initial level when data is incomplete?
- Is an IC or incident lead designated with authority to change severity?
- Are action, mobilization, and escalation matrices aligned by severity?
- Is there an audience matrix for internal staff, customers, vendors, and leadership?
- Is there an approved status page or notification channel?
- Are update cadence and next-update commitments clear?
- Do internal and customer templates exist?
- Is there a review workflow for security/privacy/legal content?
- Are severity transitions and rationales recorded in the timeline?
- Are conditions defined for transitioning to monitoring and resolved?
- Have drill scenarios been executed and evidence retained?
- Are metrics tracked for classification time, notification time, and cadence?

Three readiness statuses can be used:

| Status | Conditions related to severity and communication |
|---|---|
| **Ready** | Rubric, authority, action matrix, audiences, cadence, and templates are clear; drills confirm the team can apply them |
| **Ready with actions** | Controlled gaps exist with owners, deadlines, fallback communications, and formal acceptance |
| **Not ready** | Severity levels are unaligned, no decision maker exists, or stakeholders cannot be notified during an incident |

ORR should store the policy version, approver, contact matrix, status page reference, exercise records, and action items. For critical services, also verify fallback channels when chat, ticketing, or status platforms are unavailable.

## 22. Sample severity policy

The sample below illustrates a policy structure manageable under version control. Thresholds and timings are examples and must be calibrated for the organization.

~~~yaml
incident_severity_policy:
  version: "1.0"
  owner: reliability-operations
  incident_commander_role: incident-commander

  levels:
    SEV-1:
      label: Critical
      criteria:
        - core_journey_unavailable_widespread
        - confirmed_or_credible_sensitive_data_exposure
        - material_data_loss_or_corruption
        - safety_or_critical_obligation_at_risk
      coordination:
        incident_commander: immediate
        specialist_mobilization: parallel
        internal_update_minutes: 15
        external_update_minutes: 30

    SEV-2:
      label: High
      criteria:
        - significant_degradation_of_important_function
        - major_customer_segment_affected
        - workaround_limited_or_unreliable
        - high_risk_of_slo_or_business_deadline_breach
      coordination:
        incident_lead: required
        specialist_mobilization: as_needed
        internal_update_minutes: 30
        external_update_minutes: 60

    SEV-3:
      label: Moderate
      criteria:
        - limited_scope_or_secondary_function
        - safe_workaround_available
        - no_evidence_of_widespread_propagation
      coordination:
        service_owner: responsible
        update: on_material_change

    SEV-4:
      label: Low
      criteria:
        - minor_or_non_user_facing_impact
        - no_core_journey_degradation
      coordination:
        workflow: standard_support

  special_triggers:
    security_or_privacy: invoke_specialist_policy
    data_integrity: assess_immediately
    safety_or_regulatory: notify_authorized_roles

  reassessment:
    on_scope_change: required
    on_new_data_evidence: required
    downgrade_requires:
      - impact_reduced
      - recovery_observed
      - owner_or_ic_confirmation

  communications:
    source_of_truth: canonical_incident_record
    timestamp_timezone: UTC
    next_update_required: true
    external_message_approval: communications_policy

  audit:
    record_every_severity_transition: true
    retain_decision_rationale: true
~~~

This sample is not a universal standard. Levels, triggers, cadences, and roles must match actual incident policies, contracts, obligations, and on-call capacity. Do not use sample values as default commitments.

## 23. Example: classifying and communicating a checkout incident

An e-commerce platform detects rising checkout failure rates in one region. The overall dashboard shows 96% request success, but payment completion drops sharply in that region. A major customer segment cannot complete orders.

### Initial classification

The first responder logs the incident and assesses:

- The checkout journey is a core function.
- Initial scope is concentrated in one region.
- Many transactions are pending or unknown.
- No workaround has been verified.
- There is risk to revenue and reconciliation.

The IC provisionally classifies it as SEV-2, assigning a technical lead and a communications lead. If duplicate transactions or payment data exposure are discovered, the incident will trigger a SEV-1/security policy assessment.

### Communication

The internal update states the affected region, journey, failure rate by measurement source, unknown transactions, and investigating teams. The status page announces that users in the affected region may experience errors during payment and states the next update time.

The team does not publish a hypothesis blaming the payment provider until verified. Support uses the same canonical wording to answer customers and avoids instructing users to resubmit transactions if double-charging is possible.

### Reassessment

Telemetry shows the failing dependency has been isolated and a safe workaround is verified. Checkout success rate recovers, and pending transactions are reconciled. The IC transitions the incident to monitoring, and after an appropriate observation window confirms resolved and steps down coordination. The timeline records the rationale, timestamps, decision makers, and sent communications.

The post-incident review evaluates whether the rubric properly captured major-tenant impact and unknown transactions, updating dashboards and support guidance if needed.

## 24. Common mistakes

**Each team uses a different severity scale.** Teams cannot coordinate or compare incidents. A shared rubric and clear mapping are required if tools use different labels.

**Confusing severity with priority.** Incident impact gets mixed up with ticket handling order. Separate fields and rules are needed.

**Relying solely on user counts.** A single critical tenant or transaction can create major impact despite low counts. Include criticality and business impact.

**Waiting for complete information before classifying.** This delays mobilization. Use a provisional level, confidence, and review time.

**Not recording the reason for level changes.** Incoming shift responders cannot tell why severity increased or decreased. Record in the timeline with evidence.

**Downgrading when alerts drop.** Alerts may clear while backlogs, data, or user journeys have not recovered. Verify outcomes.

**Using one message for all audiences.** Engineers, customers, and executives need different levels of detail. Tailor messaging per audience from the same canonical source.

**Publishing unconfirmed root causes.** Hypotheses may be taken as official conclusions. Distinguish confirmed, likely, and investigating.

**Omitting the next update time.** Stakeholders do not know when new information will arrive. Provide a next-update time and honor the cadence.

**Putting sensitive data on the status page.** This can leak customer data or security details. Require security/privacy review.

**Having no communications owner.** The IC gets pulled into both technical work and messaging. Assign a communications lead in major incidents.

**Not rehearsing.** Policies may look sound on paper yet fail in practice. Run tabletop exercises and incident simulations.

## Conclusion

Standardizing severity and communication allows teams to evaluate incidents against shared criteria, mobilize the right resources, and keep stakeholders informed. Severity must reflect impact and urgency across multiple dimensions: users, business journeys, data, security, scope, time, and recoverability. It must stay distinct from priority and status, have an accountable decision maker, and be reassessed as evidence evolves.

Communicating severity must clearly state confirmed scope, what remains under investigation, status, actions, workarounds, and the next update time. Internal and external messaging should be tailored to their audiences while drawing from a single incident record. When the rubric, authority, cadence, templates, escalation, and drills are verified, ORR can confirm that operations teams are ready to coordinate and communicate consistently when incidents occur.
