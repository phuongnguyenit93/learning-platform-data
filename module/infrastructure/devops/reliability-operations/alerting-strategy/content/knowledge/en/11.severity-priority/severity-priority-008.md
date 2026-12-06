# Aligning Severity Definitions Across Teams

When an incident affects multiple services, each team may interpret severity differently. The application team calls an endpoint error P1 because transactions fail; the platform team calls it P3 because the server cluster stays up; customer support rates it critical because users have no workaround. Without a shared severity scale, handoffs and coordination slow down, and recipients struggle to tell whether to react immediately or schedule work.

In the operational alerting strategy DEVOPS_ALERTING_STRATEGY, teams must align severity meanings around impact on users, services, and business operations. Each team can still use its own metrics, thresholds, and runbooks, provided assessments map onto the same severity language. A shared scale enables consistent routing, resource prioritization, escalation, and incident status communication.

After this lesson, you can:

- Distinguish severity, priority, alert urgency, and a component's technical condition.
- Build a shared severity scale with observable criteria.
- Assess impact by user reach, critical journeys, duration, workarounds, and data risk.
- Map team-specific signals into a unified taxonomy.
- Identify who has authority to assign, change, and confirm severity.
- Use cross-service examples to calibrate shared understanding across teams.
- Communicate severity alongside evidence and required actions in alert notifications.

## 1. Why Do Teams Need a Shared Severity Language?

Incidents frequently cross ownership boundaries. A payment API may depend on databases, gateways, networking, authentication, and the deployment platform. Each team sees one slice of the problem and may use separate alert scales.

When teams lack aligned severity definitions, several breakdowns occur:

- The application-owning team pages immediately, while a dependency team only files a ticket.
- A spreading outage fragments into multiple low-level alerts with nobody taking coordination ownership.
- On-call responders do not know when to summon an incident commander or expand responders.
- Aggregate dashboards and reports cannot be compared across services.
- One incident gets reported as "critical" by one team and "minor" by another without clear justification.
- Shift handoffs lose context on actual user impact.

A shared taxonomy does not force every team to track identical metrics. The database team can monitor connection saturation, networking can watch packet loss, and applications can track error ratios and latency. Each team evaluates impact from its own signals and maps it to the shared severity definitions.

The core principle is: **severity describes the level of incident impact, not the magnitude of an isolated metric or the technical difficulty of the fix.**

98% CPU is not automatically a critical incident if the service still meets SLOs and retains headroom. Conversely, an auth bug affecting only one key journey can cause huge impact even when CPU and memory look normal.

## 2. Distinguishing Severity, Priority, and Urgency

These terms are often used interchangeably, yet they answer different questions.

| Concept | Meaning | Question |
|---|---|---|
| Severity | Level of impact or risk caused by the incident | How severely are users, services, or data affected? |
| Priority | Order in which work needs handling relative to other tasks | Which item should the team allocate resources to first? |
| Urgency | How fast a response is needed | If we wait longer, will impact grow or the remediation window close? |
| Technical condition | Technical state of a component | What state are CPU, queues, databases, or networks in? |

Severity is usually a major input to priority, though priority also depends on deadlines, resources, obligations, and competing work. Urgency can rise as an incident drags on or the error budget nears exhaustion, even if reach has not changed.

Examples:

- A minor bug in staging has low severity yet can carry high priority if it blocks a release starting in one hour.
- A production incident affecting few users can have moderate severity yet high urgency if it is about to breach a data limit or recovery deadline.
- High CPU on a node without user impact is a technical signal to monitor, not high incident severity.

Do not use severity to express repair difficulty, number of responders engaged, or count of alerts fired.

## 3. Building a Shared Severity Scale

An organization may choose names like SEV-1 through SEV-4, Critical/High/Medium/Low, or another convention. What matters is that definitions are consistent, verifiable, and used across all teams. The table below is a reference example; organizations must calibrate it to real services, obligations, and response times.

| Shared Level | Meaning | Impact Example | Suggested Response |
|---|---|---|---|
| SEV-1 — Critical | Core journey down across wide scope, risk of severe data loss, or urgent safety/security risk | Most payment transactions cannot complete; data corrupted; active security incident | Immediate page, trigger major incident workflow, appoint incident commander, and coordinate cross-team |
| SEV-2 — High | Critical feature significantly degraded, many users impacted, or SLO at severe risk of breach | High error rate in a major region; latency prevents most requests from meeting expectations; limited workarounds | Page owning team and needed dependency teams; monitor continuously and send periodic updates |
| SEV-3 — Moderate | Limited impact, part of a feature or user cohort affected, workaround exists or impact contained | Secondary route failing; some jobs delayed but backlog remains controlled | Create ticket or notify owning team; resolve within agreed deadline, escalate if impact grows |
| SEV-4 — Low | Minor degradation, latent risk, or diagnostic signal without significant impact | Single instance experiencing retry errors while traffic serves normally; early capacity alert with ample headroom | Monitor dashboard, file maintenance task, or handle in planning |

Levels must carry clear definitions of impact, response times, update expectations, and escalation authority. Never publish tier names without explaining the accompanying actions.

### Do Not Assume Higher SEV Numbers Mean Higher Severity

In this example, SEV-1 is most severe and SEV-4 is lowest. Some organizations use P1 as highest priority. Explicitly document scale direction in documentation and UIs to avoid confusion.

Do not mix two naming schemes in the same system without a mapping table. If Team A uses P1 as highest and Team B uses SEV-1 as highest, establish one shared taxonomy as the source of truth.

## 4. Evaluating Severity Across Multiple Impact Dimensions

Do not assign severity from a single metric threshold. Evaluate these dimensions:

1. **User scope:** how many users, tenants, transactions, or regions are impacted?
2. **Journey criticality:** login, checkout, data persistence, or a secondary feature?
3. **Degradation degree:** completely unusable, partial errors, slow, or merely reduced redundancy?
4. **Duration:** how long has the incident lasted and is it spreading?
5. **Workarounds:** do users or operations have a safe alternative?
6. **Data integrity:** is data lost, corrupted, duplicated, or delayed in writing?
7. **Security and safety risk:** is there unauthorized access, data exposure, or harm potential?
8. **Recoverability:** can we rollback, failover, or restore quickly?
9. **Reliability targets:** how badly are SLIs/SLOs or error budgets affected?
10. **Cross-service reach:** is the issue isolated to one component or disrupting multiple dependent journeys?

Not every dimension requires numerical weighting. A grave data or security risk can demand a high level even if direct impacted users are still few. Conversely, a wide metric spike that does not degrade service quality may not merit raising severity.

### Use Evidence Instead of Gut Feel

When assessing severity, record:

- Which SLIs are impacted and their current values.
- Number of affected requests, transactions, or users when reliable data exists.
- Involved regions, routes, or components.
- Start time and trend.
- Existing workarounds and their limits.
- Residual risk if waiting continues.

If data is incomplete, assign a temporary level matching reasonable risk and note what remains unverified. Do not delay paging responders simply because exact affected user counts are not yet calculated.

## 5. Separating Incident Severity from Alert Severity

Alerts and incidents are related, yet they are not the same entity.

- **Alert severity or urgency:** instructs the routing system how to respond to a specific condition, e.g., page or ticket.
- **Incident severity:** overall evaluation of an incident's impact, potentially spanning multiple alerts, services, and teams.

For example, an alert `DatabaseConnectionPoolExhausted` might be configured as `severity=page` to wake the database team. Upon investigation, the incident commander confirms only a test workload was affected, with zero production users impacted. The incident can be classified as SEV-3 or merely an operational event per internal taxonomy.

Conversely, several separate `warning` alerts from gateway, database, and worker teams can collectively point to a widespread payment outage. The overall incident may be SEV-1 even though none of the initial alerts carried a `critical` label.

Therefore:

- Alert rules should describe technical conditions and required actions.
- Incident severity should reflect the overall evaluated impact.
- Incident management should link multiple alerts under a single incident ID.
- When incident severity changes, updates must state the reason and changed scope.

Never assume an alert's severity value is automatically the final severity of the incident.

## 6. Mapping Team-Specific Signals to the Shared Scale

Each team may have its own technical thresholds and observability practices. To align, build a mapping table from local signals to shared impact and severity.

| Team | Local Signals | Impact Questions | Illustrative Severity Mapping |
|---|---|---|---|
| Application | Error ratio, p95/p99 latency, request rate | Which user journeys fail, and what share of transactions are impacted? | SEV-1 if core journey stops across wide scope; SEV-2 if significantly degraded |
| Database | Connection saturation, query latency, replication lag | Are business writes/reads failing, or is data delayed/corrupted? | SEV-1 if core data writes are lost or corrupted; SEV-2 if multiple workloads are blocked |
| Platform | Node pressure, pods unavailable, scheduling failures | Which production services lost capacity or redundancy? | SEV-2 if multiple services degrade; SEV-3 if one workload retains a workaround |
| Network | Packet loss, routing failure, latency | Which regions or links cannot serve users? | SEV-1 if widespread loss of connectivity to core journeys; SEV-2 if one major region is affected |
| Queue / worker | Backlog, oldest message age, processing errors | Are business tasks missing deadlines or getting dropped? | SEV-1 if transactions cannot finish or data is lost; SEV-2 if backlog threatens deadlines |
| Security | Unauthorized access, credential exposure, suspicious activity | Is data or an account compromised, and is risk ongoing? | Follow security incident workflow; can be SEV-1 even before user reach is fully known |

This table is illustrative only. Each team must define local metrics and thresholds, yet map them using shared impact criteria. One technical signal can map to different levels depending on environment, workload, and real impact.

### Do Not Map One Metric to One Fixed Severity

Consider CPU over 90%:

- A staging node running batch jobs might only need a ticket.
- A production node with ample spare capacity might warrant a monitoring alert.
- Every node serving the payment API throttling and spiking p95 and error ratios could be SEV-2 or SEV-1 depending on reach.

The same metric can mean different things. Severity must reflect service context and impact, not raw threshold values alone.

## 7. Process for Assigning and Updating Severity

A shared workflow prevents prolonged debate while an incident unfolds:

1. **Detection:** alert or user report produces the initial signal.
2. **Rapid assessment:** on-call team identifies affected service, scope, SLIs, and journeys.
3. **Temporary assignment:** pick a level based on current evidence and note uncertainties.
4. **Assign owner:** service-owning team leads investigation; incident commander coordinates when multiple teams are needed.
5. **Expand investigation:** check dependencies and verify cross-service impact.
6. **Calibrate severity:** raise or lower the level as new evidence arrives, recording reason and timestamp.
7. **Update recipients:** notify relevant teams according to the routing matrix.
8. **Confirm recovery:** verify SLIs, fresh data, and scope stability.
9. **Close incident:** close per process once required follow-up tasks are finalized.

Initial severity is an accountable estimate, not an unchangeable promise. Allow rapid escalation when greater impact appears and downgrades when evidence confirms reduced risk.

### Who Holds Decision Authority?

A reference responsibility model:

| Role | Responsibility |
|---|---|
| Primary on-call | Initial response, signal verification, and temporary level assignment per playbook |
| Service owner | Provide SLO, journey, and service-impact context |
| Incident commander | Coordinate across teams, confirm incident severity, and decide escalation |
| Subject matter expert | Evaluate technical signals and risks for their component |
| Communications lead | Keep external/internal notices aligned with incident severity and status |
| Incident review owner | Post-incident review; propose criteria refinements if disagreements occurred |

Organizations must specify who holds tie-breaking authority when teams disagree. During an active incident, one coordinator must hold authority to make a provisional call; never let teams stall debating terminology while impact keeps growing.

## 8. Cross-Team Escalation

Escalation is not simply adding another notification recipient. It must clarify ownership and next actions.

Situations warranting escalation:

- Impact spreads across multiple regions or services.
- Core journeys begin failing.
- Error budget drains fast or SLO faces imminent breach.
- Workarounds stop working.
- Risk of data loss or corruption emerges.
- No owner takes responsibility within the deadline.
- A dependency team cannot restore its component within the allowable window.

Examples:

| Condition | Action | Recipient |
|---|---|---|
| SEV-3 affecting only a secondary feature | Create ticket; service team handles | Service owner |
| SEV-2 affecting a critical journey | Page on-call team and notify dependency owner | Primary on-call and dependency team |
| SEV-1 with wide impact or severe data risk | Trigger incident process, open bridge, and appoint commander | Incident commander, service owners, required roles |
| Level rises due to regional spread | Update severity and widen coordination scope | Involved region/platform/network teams |
| No acknowledgement received | Escalate per on-call rotation | Secondary on-call or on-call manager |

Acknowledgement and escalation timeframes must be defined in organizational policy. Do not copy timeframes from elsewhere without accounting for on-call staffing, timezones, and urgency.

## 9. Aligning Notification Content and Labels

The shared taxonomy should appear in alerts, incident records, dashboards, and notifications. However, not every system needs the exact same label set.

Fields can be standardized such as:

- severity: alert level or incident level per explicit definition.
- priority: processing order if the system maintains a separate concept.
- service: affected service.
- team: owning or on-call receiving team.
- environment: production, staging, or other environment.
- region: geographic scope or deployment region.
- incident_id: stable identifier managed by the incident system.

Example alert rule with routing labels:

    labels:
      severity: page
      service: checkout
      team: checkout-oncall
      environment: production

In this example `severity=page` describes the alert's routing action. It is not necessarily an incident's SEV-1. If a system reuses one label for both concepts, define it explicitly so alert urgency and overall impact are never confused.

Incident notifications should include:

- Current severity and prior level if changed.
- Evidence of impact and scope.
- Affected service and accountable team.
- Next actions.
- Coordinator or incident ID.
- Update timestamp and dashboard/runbook links.

Do not attach a `critical` label just because a metric crossed a high threshold. Let metrics describe conditions; let the severity taxonomy describe impact and response.

## 10. Cross-Team Calibration Example: Payment Incident

A payment API begins returning elevated 5xx errors. The application team sees a 4% error ratio in one region and assigns provisional SEV-2 because the payment journey is degraded. The database team sees the connection pool near capacity without write errors yet; the platform team sees plenty of node capacity. If each team used only local scales, database might rate its alert medium, platform low, and application high.

Applying the shared rubric:

1. **User impact:** 4% of payment requests fail in one region.
2. **Journey:** payment is a critical function.
3. **Scope:** one region, not yet spreading.
4. **Workaround:** users can retry, though post-retry success rate is unconfirmed.
5. **Data:** no evidence of lost or mis-recorded transactions.
6. **Trend:** connection pool continues climbing and error budget burns quickly.

The teams agree on provisional SEV-2. Application acts as service owner, database investigates the pool, platform verifies capacity, and the incident commander coordinates. When failures spread to a second region and retries fail, the incident commander upgrades to SEV-1, states the new evidence, and expands recipients.

After rollback and database recovery, error ratio, latency, and synthetic transactions stabilize over the confirmation window. Severity steps down per policy; the incident remains in monitoring until backlogs drain and business checks finish.

What matters is that every team uses the same impact criteria, even while observing different technical signals.

## 11. Periodic Cross-Team Severity Calibration

A taxonomy only holds value when teams interpret and apply it consistently. Hold periodic calibration exercises using real incidents or simulated scenarios.

Calibration process:

1. Select representative incidents spanning different severity levels.
2. Hide the final severity and ask team representatives to classify independently from evidence.
3. Compare ratings and record criteria causing disagreement.
4. Identify definitions that are ambiguous or lack examples.
5. Update mapping matrices and playbooks.
6. Audit alert rules, notifications, and dashboards using the taxonomy.
7. Train new on-call responders and re-check after organizational or service changes.

Operational metrics to track:

- Ratio of incidents upgraded or downgraded after additional evidence arrives.
- Disagreement rate between detecting team and incident commander.
- Time from initial alert to agreed severity.
- Acknowledgement time and time to engage the right dependency teams.
- Count of unnecessary or missed escalations.
- Ratio of notifications missing impact, owner, or next action.

Use these metrics to improve processes—never turn them into targets that make teams hesitant to escalate severity when risk genuinely grows.

## 12. Testing the Taxonomy and Coordination Workflow

Before adopting the shared scale, test with these scenarios:

| Scenario | Question to Align | Expected Outcome |
|---|---|---|
| High CPU while SLIs look normal | Is this high incident severity? | Never auto-escalate severity solely on high metrics |
| Secondary route fails, workaround exists | Level and response mode? | Evaluate by scope, journey, and workaround |
| Payments fail in multiple regions | When to upgrade? | Shared criteria on reach and transaction rate |
| Database lag without user errors yet | Early warning or incident? | Separate early risk from active impact |
| Data loss risk exists | Are current user metrics enough to decide? | Evaluate data risk via dedicated workflow |
| Alerts from multiple teams share one cause | Who owns the incident? | Correlate alerts into one incident and appoint commander |
| Severity changes | Who decides and who gets notified? | Clear update workflow, rationale, and recipients |
| Teams disagree | Who makes the provisional call? | Incident commander or designated role |
| Partial incident recovery | Can the incident close? | Downgrade only per verified scope; keep monitoring remaining failures |

After drills, every team should be able to explain why a scenario landed at its level and what action followed. If two teams review the same evidence and assign wildly different levels, the shared definitions are not yet clear enough.

## 13. Common Mistakes

- **Same word, different definitions.** One team's "Critical" means a high metric, while another reserves it for widespread outages.
- **Confusing severity with priority.** Work that must happen first does not necessarily have the greatest impact.
- **Assigning severity by single metric.** CPU, memory, or alert counts do not directly measure user experience.
- **Equating alert severity with incident severity.** A local alert does not represent the entire incident.
- **No tie-breaker on disagreements.** Teams debate while response stalls.
- **Forbidding level changes.** Initial severity is treated as permanent even when impact shifts.
- **Downgrading because one metric improved.** Regions, queues, or business journeys may still be broken.
- **Omitting evidence.** Severity becomes subjective opinion and hard to audit afterward.
- **Never calibrating across teams.** Documented taxonomy diverges from day-to-day on-call reality.
- **Treating escalation as CC'ing more people.** Escalation needs clear ownership and actions, not extra noise.

## 14. Self-Check

1. How does severity differ from priority and urgency?
2. Why can teams use different local metrics while still needing a shared severity taxonomy?
3. Which impact dimensions must be evaluated when assigning severity?
4. How does alert severity differ from incident severity?
5. Is a node at 98% CPU with healthy SLIs automatically SEV-1? Why or why not?
6. Who should hold decision authority when teams disagree on severity?
7. When should severity be upgraded and what evidence belongs in the notification?
8. Why must the taxonomy be calibrated periodically using real incidents?

**Suggested Answers:** Severity describes impact level, priority is handling order, and urgency is how fast action is needed. Teams can watch separate technical signals yet need shared criteria for user and service impact to coordinate. Evaluate reach, journey, degradation degree, duration, workarounds, data, security, and SLOs. Alert severity guides reaction to a technical condition; incident severity assesses overall impact. High CPU is not automatically SEV-1 without severe impact or risk. Appoint an incident commander or provisional decision role. Upgrade when reach, impact, or risk climbs and state concrete evidence. Periodic calibration exposes ambiguous definitions and narrows differences across teams.

A shared severity scale shifts teams from siloed metric views to unified impact assessment. When criteria, decision authority, signal mappings, and escalation paths are clearly documented, teams coordinate faster, communicate severity accurately, and focus resources on the incidents causing the greatest harm.
