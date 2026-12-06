# Designing Primary, Backup, and Support Scope Schedules

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of the **primary on-call**, **secondary/backup on-call**, subject matter experts, and **Incident Commander (IC)**.
- Define support boundaries by service, environment, incident severity, time window, and owning team.
- Design an on-call schedule with clear accountability, backup when the primary does not respond, and a safe handover mechanism.
- Establish policies for alerting, acknowledgment (acknowledge), escalation, shift swaps, and exception handling.
- Evaluate the feasibility, fairness, and sustainability of an on-call schedule using operational metrics.

This lesson belongs to the **service incident management (DEVOPS_INCIDENT_MANAGEMENT)** track: detection, impact classification, response command, mitigation, recovery verification, and post-incident improvement. A well-designed on-call schedule ensures the right person receives urgent signals at the right time; it does not by itself replace Incident Command procedures, runbooks, communications, or blameless postmortems.

## 1. Why Must an On-Call Schedule Be Designed as a Response System?

A service with monitoring and alerting can still experience prolonged outages if alerts are sent to an unmonitored mailbox, the recipient is on leave, or both people paged lack the permissions to remediate. Operational on-call design must simultaneously answer five questions:

1. **What is supported?** Which services, dependencies, environments, and incident types?
2. **When is it supported?** 24 hours a day, 7 days a week (24×7), during business hours, or during another committed window?
3. **Who receives the alert first?** An assigned primary on-call engineer who has access and sufficient skills.
4. **What if that person does not respond?** The backup on-call, next escalation tier, and alternative contact channel must be predefined.
5. **Once the alert is received, what happens next?** Assess impact, open or join the incident process, investigate via runbook, summon additional resources, and post status updates.

Distinguish three types of time:

| Concept | Meaning | Common mistake |
| --- | --- | --- |
| **Time to detect** | From when the issue occurs until the monitoring signal recognizes it | Treating fast detection as synonymous with fast response |
| **Time to acknowledge (TTA)** | From when the alert is sent until the responsible person acknowledges it | Treating the "ACK" button as synonymous with fixed |
| **Time to mitigate/recover** | From when the incident starts until impact is reduced or service recovers per criteria | Closing the incident as soon as a graph drops without verifying user experience |

On-call schedules and escalation have the most direct impact on the **acknowledgment and response mobilization** phase. Remediation outcomes also depend on investigation capability, architecture, access permissions, and cross-team coordination.

## 2. Roles During an On-Call Shift and During an Incident

| Role | Primary responsibility | Should not be assumed by default |
| --- | --- | --- |
| **Primary on-call** | Monitor the pager channel for the assigned scope, acknowledge alerts, assess impact, start the runbook, declare/propose incident severity, and summon support | Handle every incident alone or always serve as commander |
| **Backup/secondary on-call** | Ready to take over when primary does not respond/cannot work; assist in parallel during major incidents or concurrent incidents | Merely a name on the schedule, needing no skills or access |
| **Domain Subject Matter Expert (SME)** | Analyze specialized components such as database, network, security, vendor, or platform | Always required to join for every minor alert |
| **Incident Commander (IC)** | Coordinate response objectives, assign roles, maintain update cadence, and decide when escalation is needed | Defaulting to the primary on-call; in Sev1, separate the role when staffing allows |
| **Communications lead** | Update stakeholders on the defined cadence and channels, manage message content | Authorized to publicly announce unverified root causes |
| **On-duty manager / final escalation contact** | Mobilize additional capacity when both primary and backup fail to respond or lack remediation permissions | A "second backup" needing no schedule or testing |

One person may wear multiple hats in a small incident, but **responsibilities must be explicitly announced** in the incident channel. When impact is high, the IC should focus on command; the primary and backup should focus on technical remediation. Authority to approve high-risk changes still follows organizational deployment/response policy.

**Minimum capability of an on-call responder:** knows how to receive alerts, look up system diagrams and runbooks, access dashboards/logs/traces, execute permitted mitigations, assess impact, page the right supporting teams, and record the timeline. Only add members to the rotation after they have completed drills or evaluated shadow shifts.

## 3. Gathering Inputs Before Building a Schedule

On-call schedule design must be grounded in service requirements and the team's real capacity.

| Input group | What needs clarification | Artifact/output |
| --- | --- | --- |
| Service inventory | API, database, queue, job, external components, owning team, criticality | Service catalog and dependency map |
| Business impact | Critical user journeys, SLI/SLO, peak hours, transaction and data risks | Criteria for Sev1–Sev3 per organizational policy |
| Committed scope | Production or also staging; 24×7 or business hours; holiday coverage included? | Support scope and service hours table |
| Historical data | Pager count, incident count, resolution duration, noisy alerts, after-hours incidents | Forecast of on-call load and bottlenecks |
| Staffing | Skills, access permissions, time zones, leave, working-hour limits, time-off-in-lieu rules | List of eligible on-call personnel |
| Tooling | Monitoring/paging system, chat/bridge channels, emergency contacts, fallback if paging fails | Testable routing/escalation policy |

Do not decide on "24×7" just because the system runs continuously. If the product requires round-the-clock response, the organization must staff adequate execution capacity. Someone listed on the schedule who regularly cannot answer calls or lacks remediation permissions creates an **actual coverage gap**.

## 4. Defining Support Scope via an Operational Contract

"Team A is on call for the system" is far too vague. A good scope states the **target, trigger signal, time window, accountable owner, permitted actions, and handoff point**.

### 4.1. Example Scope Matrix

Suppose the Core Service team owns **Payment API** for production, while the Data Platform team owns the shared database platform.

| Target / situation | Support level | Intake point | Action or routing path |
| --- | --- | --- | --- |
| Widespread Payment API production errors, payment transactions failing | 24×7 paging by severity | Primary Core Service | Mitigate, trigger incident, and call IC/backup if needed |
| Shared database degradation causing Payment API errors | Core Service receives service symptom; Data Platform receives dependency | Primary Core Service and Data Platform on-call route | Confirm impact scope, investigate jointly; explicitly announce who handles which component |
| A staging job fails with no production impact | Ticket / business hours | Core Service team queue | Handle per published priority |
| Feature change requests, long-term performance optimization | Planning process | Product/engineering backlog | Do not use incident pager |
| Signs of exposed access keys or intrusion | Emergency route per security policy | Security on-call and service-owning team | Preserve evidence, coordinate isolation within granted authority |

This matrix is only an **example**, not a default policy for every system. When a symptom's owning team is unclear, the initial recipient retains coordination responsibility until the receiving team **confirms acceptance**. Avoid bouncing tickets/pagers around until nobody owns them.

### 4.2. Combining Scope with Impact Severity

| Illustrative level | Impact criteria | Suggested intake path |
| --- | --- | --- |
| **Sev1 – Critical** | Loss or severe degradation of essential functionality for many users; high risk to data/transactions | Page primary immediately 24×7; mobilize backup/IC per policy; continuous updates |
| **Sev2 – Major** | Significant degradation with a workaround remaining, or impact concentrated on key users | Page primary within committed scope; summon specialists if beyond handling capacity |
| **Sev3 – Limited** | Minor impact, workaround exists, does not require waking someone after hours | Create ticket, queue for published support hours |

**Severity reflects user/business impact**, not merely a red panel on a dashboard. Organizational policy may use Sev0–Sev4 or P0–P3 scales; map them consistently and avoid using the same label for both incident severity and ticket priority.

### 4.3. Required "Support Contract" Template

A sufficient scope description for each service should contain:

- **Service name and owner:** end-to-end accountable team, catalog/architecture links.
- **Covered environments and functions:** production, deployment regions, critical transaction journeys; explicitly document exceptions.
- **Support hours and time zone:** for example 24×7 in UTC or business hours 08:00–17:00 Asia/Ho_Chi_Minh, specifying Saturdays, Sundays, and holidays.
- **Paging conditions:** signals tied to customer impact, SLO-linked alert thresholds, security incidents, and critical dependencies.
- **Primary/backup schedules and escalation policy:** accountable person/group rotating by shift, ACK deadlines, alternative contact paths.
- **Remediation permissions and limits:** permitted actions, changes requiring approval, how to summon specialists/vendors.
- **Operational channels:** pager, incident bridge/chat, status page, ticketing, runbook and log locations.
- **Handover and loop-closure criteria:** who confirms ownership, recovery verification, and handling of remaining follow-up work.

## 5. Designing Primary and Backup Schedules

### 5.1. Choosing the Right Shift Model

| Model | When suitable | Risks to control |
| --- | --- | --- |
| **Weekly rotation** (e.g., Monday 09:00 → next Monday 09:00) | Low after-hours page frequency, team has enough members and time-off-in-lieu policy | Long shifts cause fatigue if pages are dense or overnight incidents occur |
| **8–12 hour shifts** | High alert load, fast response required, and large on-call pool | Frequent handovers; must control shift transitions, rest time, and gaps |
| **Follow-the-sun** across time zones | Teams in multiple regions, aiming to reduce night shifts | Must specify UTC boundaries, overlapping handovers, and cross-region ownership |
| **Business hours + after-hours hybrid** | Service only needs 24×7 for Sev1/Sev2, lower-severity tickets handled during business hours | Must configure severity routing properly so routine alerts do not wake responders |

A team **should not conclude a model is adequately staffed merely from the headcount listed**. On-call sustainability depends on page frequency, remediation duration, leave, holidays, working-hour limits, and backup capacity. The backup on-call must also be genuinely available, so a backup schedule consumes human capacity rather than being "free".

### 5.2. Four-Week Schedule Example

Suppose four engineers—An, Binh, Chi, and Dung—are **qualified for on-call** within the same service scope. Shifts run from **09:00 Monday to 09:00 the following Monday, Asia/Ho_Chi_Minh time zone**.

| Week | Primary on-call | Backup on-call | Notes |
| --- | --- | --- | --- |
| 1 | An | Chi | Two distinct people, both familiar with runbooks |
| 2 | Binh | Dung | Confirmed shift handover |
| 3 | Chi | An | Week 1 backup becomes Week 3 primary |
| 4 | Dung | Binh | Completes one cycle, review before repeating |

In this illustrative cycle, each person has one primary week and one backup week. Balance **in shift count** does not prove balance **in workload**: weeks with holidays, major releases, or many pages can be much heavier. Track after-hours calls, total hours spent on incidents, and nights with interrupted sleep.

This is an example to illustrate pairing two independent schedules, **not a default recommendation to use four people for a 24×7 service**. If on-call intensity is high, shorten shifts, expand the pool, or eliminate unnecessary pages.

### 5.3. Invariants When Publishing a Schedule

A schedule is acceptable when:

1. Every moment in the committed scope has **exactly one active primary** and **a distinct backup**, or an approved equivalent mechanism.
2. Both people have sufficient skills, access permissions, contact information, and ability to respond.
3. Shifts do not overlap with leave, uninterrupted training, recovery rest time, or another shift that prevents response.
4. Shifts have no gaps or ambiguous overlaps in accountability; times are recorded with time zones.
5. An escalation path exists when **neither primary nor backup** receives the alert.
6. Shift swaps are recorded in the actual paging system, communicated to stakeholders, and verified before taking effect.
7. Each shift has accessible runbooks, dashboards, system permissions, specialist escalation channels, and incident-opening workflows.

In multi-region setups, store canonical times in UTC and display in each member's local time zone. Check Daylight Saving Time (DST) transitions where applicable; do not use an ambiguous local time string to represent an international shift.

### 5.4. Calculating Capacity and On-Call Load

A service committed to 24×7 requires covering **168 hours per week**. With 8-hour shifts, that equals **21 primary shifts/week**, excluding backup shifts and handover time. This formula only counts hours needing coverage; it does not tell you how many people are enough to operate sustainably.

When selecting pool size, also examine:

- **Response load:** pages/person/week, nighttime wake-up pages, investigation/remediation hours, and concurrent incidents.
- **Effective availability:** leave, compensatory rest, training, project commitments, and skill differences.
- **Backup depth:** can the backup handle 100% of minimum remediation permissions, or is a third specialist always required?
- **Fairness:** distribution of night shifts, weekends, holidays, spacing between shifts, and recovery rest time.

If ACK deadlines are repeatedly missed or responders lose sleep across multiple nights, that is a signal to **adjust the system**: clean up alerts, reduce manual toil, shorten shifts, add staffing, or change the support commitment—not merely tell individuals to "respond faster."

## 6. Paging and Escalation Policies

### 6.1. Two Types of Escalation to Distinguish

- **Notification escalation (no-response):** primary does not acknowledge within the deadline; the system automatically pages backup, then the next tier.
- **Functional/technical escalation:** someone has ACKed, but lacks permissions, expertise, handling capacity, or impact increases; the owner proactively summons the IC, SME, or dependent team.

**ACK only confirms someone has accepted initial intake responsibility**; it does not mean impact has dropped or the incident is closed. Conversely, someone who ACKs and then becomes unreachable does not constitute effective response; policy must detect and hand over that situation.

### 6.2. Sample Escalation Rules

Example for a critical alert within 24×7 scope; timings are **illustrative for drills** and must be calibrated to real capacity and service requirements:

| Elapsed time from first page | Condition | Action |
| --- | --- | --- |
| **T+0 min** | Alert meets paging criteria | Page primary via urgent channel; open alert record |
| **T+5 min** | No ACK from an eligible responder | Automatically page backup; continue tracking acknowledgment |
| **T+10 min** | Still no valid ACK | Page final escalation contact / defined shared on-call team using alternative channel |
| **Immediately upon ACK** | A responder accepts initial coordination | Assess impact, run runbook, declare incident if criteria met; summon IC/SME by severity |
| **During incident** | Impact grows, exceeds capacity, or multiple incidents occur concurrently | Proactively mobilize backup and related teams, assign clear roles |

~~~mermaid
flowchart TD
    A["Alert meets paging criteria"] --> B["Page primary: T+0"]
    B --> C{"Primary ACK within 5 minutes?"}
    C -- "Yes" --> F["Assess impact, execute runbook"]
    C -- "No" --> D["Page backup: T+5"]
    D --> E{"Valid ACK before T+10?"}
    E -- "Yes" --> F
    E -- "No" --> G["Trigger final escalation path and alternative channel"]
    G --> F
    F --> H{"Meets incident criteria?"}
    H -- "Yes" --> I["Mobilize IC, responders/SMEs, and communications"]
    H -- "No" --> J["Handle alert, log, and monitor"]
    I --> K["Mitigate, verify recovery, post-incident handover"]
    J --> K
~~~

The paging system must log **who was paged, when, via which channel, who ACKed, and how escalation progressed**. Do not let repeated alerts create pure noise; group by shared cause/incident, deduplicate, and rate-limit spam while ensuring Sev1 signals always reach a real human.

### 6.3. Illustrative Routing Configuration

The snippet below illustrates **configuration concepts**, not runnable syntax for a specific paging product:

~~~yaml
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh
coverage:
  critical: "24x7"
  routine: "business-hours"
  holidays: "included-for-critical"
schedules:
  primary: core-service-primary
  backup: core-service-backup
routing:
  sev1:
    first_notify: primary
    no_ack_after_5m: backup
    no_ack_after_10m: incident-escalation-lead
    start_incident_command: on_declaration
  sev2:
    first_notify: primary
    no_ack_after_5m: backup
  sev3:
    create_ticket: core-service-backlog
    page_outside_business_hours: false
fallback:
  paging_unavailable: documented-emergency-contact-tree
~~~

For a Sev1 with **confirmed widespread impact**, an organization may specify paging primary and backup simultaneously upon incident declaration, even after ACK. That is a resource mobilization rule, distinct from escalating because primary did not respond. Define it explicitly so two people do not independently execute conflicting actions.

### 6.4. Fallback Mechanism When Paging Channels Fail

Also test scenarios where the alerting/paging system itself fails: monitoring can detect failures via an independent path, contacts can be reached by phone or a backup emergency channel, and contact directories are access-controlled. The fallback plan must state who initiates it, how receipt is verified, and how events are logged once the primary system recovers.

Do not put personal phone numbers, tokens, or passwords into public runbooks. Link to access-controlled directories/secrets and review them periodically.

## 7. Shift Handover and Handling Exceptions

A shift does not end merely by changing a name on a calendar. **Handover is a confirmed transfer of accountability.**

### 7.1. Handover Checklist

| Item | Outgoing person must communicate | Incoming person must confirm |
| --- | --- | --- |
| Open incidents | Severity, IC, timeline, current impact, next steps, and owners | Joined the right channels and understands tasks |
| Ongoing changes | Deployments, migrations, feature flags, high-risk windows, rollback | Knows stop or rollback conditions |
| Special signals | Silenced alerts, tuned thresholds, anomalous dashboards | Knows expiration and owner of every exception |
| Follow-up items | Tickets, vendor cases in progress, workarounds, uncertainties | Someone is tracking and knows next check-in time |
| Tools and access | Pager routing, dashboards, access rights, bridge connection | Can receive alerts and use essential tools |

Have a **short handover overlap** for critical services, e.g., 10–15 minutes depending on conditions. If a Sev1 is still active, prioritize continuity: the IC designates who holds accountability, clarifies the transition time, and requires the incoming person to confirm takeover before the outgoing person steps away. Never let two people both assume "the other person is handling it."

### 7.2. Exceptions That Must Have Policies

| Situation | Controlled handling |
| --- | --- |
| **Primary is suddenly unavailable or unreachable** | Backup temporarily takes over; schedule manager assigns new primary/backup and updates system immediately |
| **Shift swap for leave or holidays** | Both parties agree, approver checks capability and conflicts, update official schedule source, test routing |
| **Neither primary nor backup responds** | Trigger final escalation path and rehearsed emergency channel |
| **Two incidents occur concurrently** | Split responders by severity/impact; backup handles second stream, IC coordinates resources or mobilizes another team |
| **Incident spans multiple shifts** | Proactive handover of system state, hypotheses, attempted actions, risks, update cadence, and open tasks |
| **On-call lacks production permissions** | Transfer to an authorized operator, fix access gaps in system improvements; never use shared accounts against policy |
| **Dependency belongs to another team** | Incident owner maintains coordination until the specialist team confirms acceptance of the specific item |

Perform swaps through the official scheduling system. Private chat agreements without updating routing are a very common failure source: the name on the calendar and the person actually paged will not match.

## 8. From On-Call Schedule to Incident Command

For an isolated alert, the primary can resolve it using the runbook. When impact meets major incident criteria, a different workflow must start:

1. **Identify and announce impact:** which service, which users, since when, still ongoing; clearly state uncertainties.
2. **Designate an IC:** coordinates objectives and response cadence; primary holds initial technical accountability until clearer assignment.
3. **Separate remediation and communication streams:** responders mitigate; IC maintains decisions, log, and action items; communications lead updates per policy.
4. **Summon the right resources:** backup, database, network, security, vendor, or operations leadership depending on impact and authority.
5. **Verify recovery:** check SLIs, end-to-end transactions, backlogs, data, and user feedback; observe long enough per runbook.
6. **Post-incident:** write a blameless postmortem, analyze the detection–ACK–escalation–remediation chain; refine schedules, routing, runbooks, and drills.

For example, update cadence might be every 15–30 minutes during a Sev1, but follow policy and actual needs. Avoid turning the engineer actively fixing the issue into someone constantly writing multiple reports; the IC and communications lead should shoulder coordination.

## 9. Practice Scenario: After-Hours Payment API Outage

Suppose it is **Week 1** of the schedule: **An is primary, Chi is backup**. Production Payment API sees a sharp spike in failed transactions, visibly impacting payments; the system classifies the incident per approved Sev1 criteria.

| Example time | What happens | What the system/process must ensure |
| --- | --- | --- |
| **21:07** | Monitoring fires alert, pager calls An | Alert links the right service and runbook; logs start timestamp |
| **21:12** | An has not ACKed after 5 minutes | Routing automatically calls Chi; does not wait for someone to "remember" to message manually |
| **21:13** | Chi ACKs, confirms An is unreachable, and assesses impact | Chi becomes initial responder; has required access |
| **21:15** | Sev1 incident is declared; Binh is assigned IC, Data Platform is paged due to signs of DB connection bottleneck | IC coordinates, responders seek mitigation, ownership of each stream is explicitly stated |
| **21:24** | Chi applies approved mitigation per runbook; data team investigates connection limits | Log records actions, hypotheses, outcomes, and rollback conditions |
| **21:39** | Error rate drops, new transactions succeed; backlog remains to clear | Do not close incident until end-to-end flow, backlog, and data consistency are verified |
| **22:05** | IC confirms recovery criteria met, assigns monitoring and post-incident investigation tasks | Open items have owners, stakeholder update plan, and postmortem scheduled |

All times and events are **illustrative**. The decisive point is that the process still works when the primary is absent. If Chi also fails to respond before **21:17** (T+10), the defined final escalation tier must trigger. If An appears after Chi has taken ownership, the two must sync and the IC decides on new assignments to avoid stepping on each other's toes.

The lesson from this scenario is not merely "backup must pick up the phone." Analyze whether the alert reflected customer impact, whether escalation worked properly, whether the responder had sufficient permissions, whether the runbook enabled mitigation, whether communications were updated, and whether recovery criteria were strict enough.

## 10. Measuring and Improving On-Call Schedules

The metrics below should be viewed by **trend and distribution across shifts/people/services** to drive system improvement rather than individually assigning blame.

| Metric | How to understand/measure | What to investigate when degrading |
| --- | --- | --- |
| **Effective schedule coverage** | Percentage of minutes in committed window with valid, distinct, reachable primary and backup | Understaffing, empty shifts, leave, routing out of sync with schedule |
| **Median and P95 TTA** | Time from page to ACK by accountable responder, split by Sev and time window | Poor paging channel, overly tight deadline, on-call overload, alert noise |
| **No-ACK escalation rate** | Alerts escalating to backup/final tier divided by page-worthy alerts | Broken routing, outdated contacts, unfeasible schedule |
| **Pager load/person/shift** | Page count, nighttime wake-ups, direct after-hours handling hours | Monitoring quality, lack of automation, unfair shift distribution |
| **Actionable alert rate** | Percentage of pages leading to useful decisions/actions | Noisy alerts, wrong thresholds, duplicates, lack of SLO orientation |
| **Handover and drill pass rate** | Shifts with confirmed handover; successful paging and fallback tests | Outdated runbooks/contacts, missing permissions, hard-to-execute procedures |

Example coverage formula:

~~~text
Schedule coverage (%) =
    Minutes with valid primary and backup in committed window
    -------------------------------------------------------- × 100
             Total minutes in committed support window
~~~

An illustrative target might be **zero minutes without on-call coverage in committed windows** and tracking **P95 Sev1 ACK time** below an organization-defined threshold. Do not mechanically apply one universal threshold to every team. Metrics must reflect both response quality and responder well-being; an ACK target so low it forces everyone to stay awake is unsustainable.

Concrete improvements after an incident or drill:

- Find where time was lost: detection, routing, ACK, diagnosis, permissions, summoning SMEs, or handover.
- Remove non-actionable alerts, merge duplicate alerts, and tune thresholds around user impact.
- Add verification commands, rollback steps, dashboard links, and dependency details to runbooks.
- Drill backup routes, final escalation paths, and paging failures; update directories, permissions, and schedules.
- Review total on-call load, weekend/holiday distribution, and recovery rest capacity; increase staffing or change shift models when needed.

## 11. Checklist for Launching a New On-Call Schedule

Before putting a schedule into operation, the owner can use this verification checklist:

- [ ] Service inventory, environments, severities, and committed hours confirmed by owners.
- [ ] Every shift has a **distinct** primary and backup with adequate permissions and capability.
- [ ] Shifts are created in a **single source of truth**; time zones, holidays, leave, and swaps leave no gaps.
- [ ] Routing from alert → primary → backup → final escalation is configured by severity and support hours.
- [ ] Routine alerts and non-urgent tickets do not wake responders after hours.
- [ ] Criteria exist to mobilize IC, specialists, and communications lead upon incident declaration.
- [ ] Runbooks, dashboards, log systems, access permissions, emergency contacts, and rollbacks are verified.
- [ ] Test alert sent to the **actual on-call person**, primary no-ACK simulated, and backup/final tier verified.
- [ ] Procedures exist for shift handover, prolonged incidents, shift swaps, and loss of contact.
- [ ] Agreed measurement for coverage, on-call load, TTA, and improvement review cadence.

## Conclusion

Designing an on-call schedule means designing **verifiable response capability**. The primary creates a clear first point of accountability; the backup ensures continuity when that point is unavailable; support scope defines which systems and severities are genuinely committed; escalation, handover, and Incident Command policies connect the links into a complete response workflow.

An on-call schedule is only trustworthy once **tested with real alerts or controlled drills**, proving someone receives the page and can act. After every incident, use data from detection, severity classification, coordination, mitigation, communications, recovery verification, and postmortems to pinpoint what needs improvement in the schedule, escalation path, and runbooks.
