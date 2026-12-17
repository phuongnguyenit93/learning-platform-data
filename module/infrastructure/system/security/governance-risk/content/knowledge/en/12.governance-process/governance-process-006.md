# Escalation Process

In information security risk governance, not every issue can be resolved at the level directly handling it. A critical vulnerability, a risk exceeding appetite, an incident affecting multiple services, overdue remediation actions, or disagreement over risk acceptance may require decisions from higher management or another specialized function. The **escalation process** defines when an issue must be brought to an authorized level, what information must be handed over, who receives it, and within what timeframe decisions must be made.

Escalation helps the organization address issues at the right severity and authority level. It supports timely decisions, resource mobilization, conflict resolution over priorities, impact containment, and ensures risks are not left sitting at a level lacking decision authority. Escalation also creates a governance trail demonstrating that issues were identified, reported, reviewed, and handled.

In the **SECURITY_GOVERNANCE_RISK** module, this process links to risk assessment, risk appetite, response decisions, residual risk tracking, management accountability, and audit evidence. An effective process must specify trigger criteria, reporting lines, response timeframes, decision rights, emergency mechanisms, and tracking until the issue is resolved or accepted under proper authority.

## 1. What is escalation and why is it needed?

**Escalation** is the act of bringing an unresolved issue, risk, incident, or decision to a management level or function with more appropriate authority, expertise, or resources. Escalation can move upward along management lines from operations teams to department heads and executives; horizontally across functions to information security, legal, privacy, HR, or risk management; or upward to governing bodies when an issue exceeds executive authority.

Escalation does not mean transferring all responsibility to the recipient. The unit that identified or owns the issue must still provide information, execute measures within its authority, and track assigned tasks. The receiving authority is responsible for reviewing, deciding, or coordinating appropriately. The risk owner remains accountable for managing risk within assigned scope unless accountability is formally transferred.

An organization needs to escalate when one or more of the following conditions appear:

- Risk level exceeds approved risk appetite or tolerance thresholds.
- Potential impact exceeds the authority or resources of the handling team.
- An incident has wide blast radius, spans multiple units, or threatens essential services.
- Decisions are needed regarding legal, contractual, notification, privacy, or communications matters.
- Handling cannot meet deadlines, remediation actions stall, or issues recur.
- Disagreements arise over risk severity, ownership, treatments, or acceptance authority.
- Conflicts of interest, suspected fraud, serious policy breaches, or conduct requiring independent investigation emerge.
- Resources, budget, access rights, or decisions lie outside the current handler's scope.

Without a clear escalation process, issues risk being delayed, downplayed, bounced across teams without ownership, or accepted by someone lacking authority.

## 2. Distinguishing escalation from notification and incident response

These activities are related but serve different purposes:

| Activity | Purpose | Example |
|---|---|---|
| Notification | Share information so stakeholders are aware and can coordinate | Inform a system owner that a vulnerability was detected |
| Escalation | Elevate an issue to someone with higher authority or capability to decide or coordinate | Report a vulnerability exceeding operational handling thresholds to InfoSec leadership and the risk owner |
| Incident response | Detect, triage, contain, investigate, eradicate root causes, and recover from incidents | Isolate an infected server, preserve evidence, and restore services |
| Risk management | Identify, assess, treat, track, and review risks | Assess residual risk after implementing controls |

An incident can simultaneously trigger incident response and escalation. The response team executes technical steps per plan; the incident commander or management receives information to decide resource mobilization, isolation scope, service prioritization, notifications, and crisis management. Escalation does not replace emergency actions already authorized in the response plan.

Not every notification requires escalation. An issue can be resolved at the current level if it falls within authority, within risk thresholds, and can be completed on time. However, if defined trigger conditions occur, the discoverer must escalate even if they believe they can handle it themselves; authority and impact assessment must follow the process.

## 3. Escalation process design principles

The process must be easy to understand, easy to trigger, and workable under high pressure. The following principles prevent late or misrouted escalations:

- **Clear trigger conditions:** describe thresholds, events, and situations requiring escalation using recognizable criteria.
- **Right people, right authority:** define recipients by issue type, severity, and decision authority.
- **Timely:** set timeframes for notification, acknowledgment, decision, and progress updates by severity.
- **Actionable information:** supply facts, impact, scope, actions taken, unknowns, and the exact decision required.
- **Continuity of accountability:** maintain clear issue ownership, coordinator, and action performers post-escalation.
- **Multi-tier escalation:** if a recipient does not respond or lacks authority, provide a next tier and designated backup.
- **Evidenced:** log timestamps, sender, recipient, decisions, rationale, and actions.
- **Risk-proportionate:** urgent issues require rapid channels and immediate decision-makers; minor issues can follow normal workflows.
- **No disincentive to report:** encourage early reporting, fair handling, and distinguish honest errors from willful violations.

Escalation should not depend entirely on one individual's intuition. Combine quantitative criteria, qualitative criteria, and professional judgement while encouraging cautious escalation when data is incomplete yet potential consequences are severe.

## 4. Types of escalation

A single issue may require multiple forms of escalation concurrently.

### Hierarchical (management) escalation

Issues move from operators to team leads, department managers, executive leadership, and governing bodies per authority thresholds. This form applies when decisions require prioritization, budget, risk acceptance, or resolving cross-unit conflicts.

For example, operations cannot patch a critical system within the required deadline because immediate patching would disrupt service. The system owner must escalate to the service manager and risk owner to decide temporary mitigations, maintenance windows, and residual risk. If risk exceeds thresholds, the decision must go to a higher authority.

### Functional escalation

Issues are routed to units with specialized expertise or mandates, such as information security, risk management, legal, privacy, compliance, HR, procurement, or communications.

For example, suspected unauthorized access to personal data must be escalated to the incident response team, privacy function, and legal to assess scope, notification obligations, and evidence preservation. Functional escalation may run in parallel with management lines.

### Severity-based escalation

Higher severity broadens recipient scope, speeds response expectations, and raises decision levels. Critical issues may require direct reporting to the incident commander, executive leadership, or governing body without waiting through all intermediate tiers.

### Time-based escalation

If a recipient fails to acknowledge, fails to decide, or actions fail to complete within deadlines, the issue automatically escalates to the next tier. This mechanism prevents requests from stalling indefinitely in an inbox or backlog without action.

### Event-based escalation

Certain events must trigger immediate escalation regardless of initial score. Examples include signs of compromise on critical systems, suspected sensitive data leakage, loss of admin account control, sabotage, threats to human safety, or urgent demands from regulators.

## 5. Defining triggers and escalation thresholds

Trigger conditions must reflect the organization's risk appetite, impact profile, and decision delegation. No single numerical score or timeframe fits every organization. Each organization must define criteria by asset type, service, obligation, and response capacity.

### Criteria categories

Criteria can be organized into the following groups:

| Criteria group | Applicable trigger indicators |
|---|---|
| Risk level | Residual risk exceeds threshold; risk rating rises rapidly; multiple medium risks combine for major impact |
| Business impact | Essential services disrupted; projected recovery time exceeds target; multiple units or customers impacted |
| Data and privacy | Sensitive data potentially exposed, altered, lost, or accessed without authorization; blast radius undetermined |
| Information security | Signs of intrusion, spreading malware, privileged account compromise, or disabled critical controls |
| Legal and contractual | Potential notification obligations, contract breaches, evidence preservation demands, or regulatory reporting |
| Controls and compliance | Critical control failure; repeat severe findings; expired exceptions or overdue remediation actions |
| Resources and authority | Budget, access rights, staffing, or decisions needed beyond handler's scope |
| Ethics and conflicts | Suspected fraud, willful violation, conflict of interest, or risk of investigation interference |

### Example severity scale

Organizations can build a four-tier scale to define speed and reporting levels. The table below is illustrative only; tailor it to actual risk appetite and operating model.

| Level | Reference description | Escalation path |
|---|---|---|
| Level 1 – Low | Narrow scope, minor impact, resolvable via routine workflow within team authority | Team lead or control owner tracks |
| Level 2 – Medium | Limited impact on one unit or important asset; requires coordination or risks missing deadline | Department management and relevant specialist functions |
| Level 3 – High | Potential impact on critical services, sensitive data, obligations, or threshold breach; needs cross-unit decision | Responsible executive, risk owner, InfoSec, and necessary functions |
| Level 4 – Critical / Emergency | Ongoing incident or potential major, widespread, legal, or human safety impact | Incident commander, executive leadership, and governing body per emergency plan |

Do not rely solely on a composite score. An event with severe impact on sensitive data or human safety may demand high-level escalation even when probability is unclear. When data is incomplete, document uncertainty and apply caution commensurate with potential consequences.

## 6. Response timeframes and further escalation mechanisms

Each severity level needs clear timeframes for: sending notification, acknowledgment, initial assessment, decision, updates, and action completion. Timeframes must reflect risk velocity. An active incident may require immediate contact via emergency channels; a low-urgency policy exception can follow defined business-hour SLAs.

A sample timeframe table can be structured as follows:

| Severity | Acknowledgment | Initial assessment / coordination | Updates |
|---|---|---|---|
| Low | Within routine work processing deadlines | Within agreed management cycle | Scheduled or upon change |
| Medium | Within defined internal response SLA | Within business day or process SLA | Upon material change and at agreed milestones |
| High | Immediate priority within shift or stricter SLA | As soon as possible; may require urgent coordination call | Short intervals set by coordinator |
| Critical / Emergency | Immediately via emergency channel | Activate command and emergency response mechanism | Continuous or at incident commander cadence |

These descriptions are not universal time commitments. Organizations must fill in specific minutes, hours, or days, define timezones and business days, on-call staff, backup communication channels, and cases requiring immediate reporting without waiting for written confirmation.

### When recipients do not respond

The process must specify:

1. Sender verifies the correct channel and contact details were used.
2. If acknowledgment deadline passes, send a reminder via secondary channel and contact the designated backup.
3. If still unresponsive, escalate to the next tier in the escalation directory.
4. Log contact attempts, timestamps, recipients, and impact of delayed response.
5. In emergencies, continue protective actions within authority and activate on-call or incident command lines rather than waiting through standard reminder steps.

If a recipient lacks decision authority, they must forward it to the right level and notify the sender. Forwarding does not erase accountability trails or reset overall clocks if the process defines end-to-end timeframes.

## 7. Reporting lines and decision authority

An escalation directory must specify roles, responsibilities, alternates, and decision rights. Exact structures vary by organization, though the following assignment serves as reference:

| Role | Responsibility upon receiving escalation |
|---|---|
| Team lead / operator | Validates issue, applies initial controls, gathers facts, and escalates when exceeding authority |
| Asset / service owner | Assesses impact on assets and operations, decides within assigned scope, coordinates handling |
| Risk owner | Confirms scenario, assesses risk, proposes treatment, and monitors residual risk |
| Information security function | Assesses technical impact, guides controls, coordinates or supports response per assignment |
| Risk management function | Verifies criteria, tracks thresholds, aggregates and reports above-appetite issues |
| Legal / compliance / privacy | Evaluates obligations, contracts, privacy, and notification requirements |
| Executive leadership | Decides cross-unit priorities, mobilizes resources, and accepts risk within authority |
| Governing body / risk or audit committee | Oversees material risks, reviews issues exceeding executive authority, and requires accountability |
| Incident commander / crisis management team | Coordinates emergency response, sets update cadence, and makes decisions per approved plan |

Decision rights must be clearly separated:

- Who can activate response procedures or declare an emergency?
- Who can isolate systems, lock accounts, or shut down services?
- Who approves emergency budgets and mobilizes staff?
- Who holds authority to accept residual risk at each level?
- Who decides customer, partner, media, or regulatory notifications after legal consultation?
- Who can request independent review or investigation when conflicts of interest exist?

Internal audit can independently evaluate process adequacy and evidence, but does not handle incidents or accept risks on behalf of executive management. Governing bodies exercise oversight within their mandate; routine operational decisions should not be pushed up to the board when executives hold clear authority.

## 8. Required information in an escalation request

Escalation communications must be concise enough for recipients to grasp quickly yet clear enough to make decisions. Do not wait for a full investigation before reporting serious signs; send an initial assessment and update as new facts emerge.

An escalation notice should include:

1. **ID and timestamps:** issue/incident/risk ID, detection time, and submission time.
2. **Reporter and focal point:** role name, unit, contact details, and current coordinator.
3. **Summary:** what happened or could happen, current status, and preliminary severity.
4. **Scope:** affected or exposed assets, systems, data, services, locations, and stakeholders.
5. **Impact:** confirmed effects, potential consequences, and possible obligations triggered.
6. **Evidence:** log sources, alerts, records, observations, assumptions, and information gaps.
7. **Actions taken:** protective measures, containment, interim fixes, and results.
8. **Unknowns:** facts requiring verification, uncertainty level, and risk of waiting.
9. **Decision needed:** specific request such as approving service shutdown, mobilizing resources, accepting risk, or appointing an incident commander.
10. **Deadline:** when a decision is needed and reason for urgency.

Sensitive details must be transmitted over approved channels, limited to necessary recipients, and protected per data classification. Do not send passwords, secret keys, or excessive personal data over unsecured channels.

## 9. Escalation process from detection to closure

The process can be organized into the following steps:

### Step 1: Detect and log

Users, monitoring systems, audits, vendors, or operations detect signs of risk, incident, violation, or overdue action. The discoverer logs timestamp, source, related assets, and initial status.

### Step 2: Preliminary assessment and immediate safeguards

Evaluate scope, potential impact, urgency, and trigger conditions. Execute protective actions within authority, such as isolating devices, locking accounts, preserving logs, or pausing changes. Never delay emergency safeguards just to finish paperwork.

### Step 3: Determine path and receiving tier

Compare against escalation criteria, identify primary recipient, backup, required functions, and communication channel. If the issue spans domains, escalate concurrently to appropriate functions.

### Step 4: Submit and confirm receipt

Transmit structured details, confirm recipient acknowledgment, and designate a coordinator. If no response arrives on time, trigger next-tier escalation.

### Step 5: Assess and decide

The receiving authority verifies information, evaluates risk, and weighs options. Decisions must document approver, rationale, conditions, scope, duration, and required actions. If data is insufficient, set interim actions and a re-evaluation point.

### Step 6: Execute and update

Action owners implement measures, update progress, and provide evidence. The coordinator tracks dependencies, emerging issues, and severity shifts. If impact grows or deadlines fail, escalate further.

### Step 7: Verify and close

Verify actions completed, residual risk assessed, and acceptance or treatment decisions made under proper authority. Close only with clear closure criteria and evidence. If the risk persists under acceptance, records must show accepted status, duration, and monitoring conditions rather than marking the risk as eliminated.

```mermaid
flowchart TD
    A[Detect issue or risk] --> B[Log and perform preliminary assessment]
    B --> C[Apply immediate safeguards if needed]
    C --> D{Escalation trigger met?}
    D -->|No| E[Handle within authority and track]
    E --> F{Resolved per criteria?}
    F -->|Yes| G[Close and archive evidence]
    F -->|No| H[Re-evaluate thresholds and escalate]
    D -->|Yes| I[Identify recipients and reporting path]
    I --> J[Send info and confirm receipt]
    J --> K{Timely response?}
    K -->|No| L[Escalate to next tier or backup]
    L --> J
    K -->|Yes| M[Assess and decide]
    M --> N[Assign actions and deadlines]
    N --> O[Execute, update, and verify]
    O --> P{Risk treated or accepted with proper authority?}
    P -->|No| H
    P -->|Yes| G
```

## 10. Escalating risks, incidents, and audit findings

Escalated issue types differ in objectives and handling.

### Risks exceeding appetite

When assessment shows residual risk breaches thresholds, the risk owner must report to the decision-making authority. Records must state scenario, risk level, current controls, treatment options, deadline, and decision needed. Submitting a report does not equate to risk acceptance; explicit decision from the right authority is required.

### Information security incidents

Incidents must escalate by severity, scope, and impact. For critical incidents, activate emergency channels, incident command, and relevant functions. Distinguish confirmed facts from hypotheses; update as scope or consequences evolve. External notification obligations must be determined by authorized roles after consulting legal and relevant functions.

### Audit findings or control breaches

Critical, recurring, unremediated findings, or signs of improper management must escalate to oversight levels. The audited unit remains accountable for executing actions. Internal audit monitors, verifies, and reports status rather than taking over remediation.

### Exceptions and risk acceptance decisions

Exceptions must escalate to the authority matched to risk level, duration, and scope. If an exception expires, conditions no longer hold, or compensating controls fail, re-escalate. Advisors or control operators do not implicitly hold authority to accept risk on behalf of owners and approvers.

## 11. Escalation in emergencies and after-hours situations

Emergency processes must function when key personnel are unavailable, primary communications fail, or events occur outside working hours. Organizations must maintain on-call rosters, alternates, backup channels, and pre-approved activation authorities.

Items to prepare:

- Emergency contact numbers and channels for incident command, InfoSec, IT, legal, privacy, and leadership.
- Designated alternates when primary recipients are unreachable.
- After-hours activation criteria and caller identity verification mechanisms.
- Pre-authorized emergency powers such as isolating systems, locking accounts, or pausing services.
- Alternate communication channels when email, chat, or internal networks fail.
- Procedures for logging verbal decisions and completing formal records once stabilized.
- Shift handoff mechanisms and continuous event timeline retention.

In imminent threats, authorized staff may execute pre-approved protective actions, then notify and obtain retrospective approval if rules allow. Emergency privileges must be narrowly scoped and reviewed post-use to avoid becoming permanent rights.

If human safety is threatened, prioritize life safety and follow corresponding emergency plans. Necessary actions must not wait for routine administrative workflows.

## 12. Stakeholder communication and coordination

Escalations often involve multiple units, requiring one coordination focal point to align messaging and avoid conflicting directives. The coordinator may be the incident commander, issue owner, or role assigned by severity.

A communication plan must define:

- Internal groups needing updates based on role and impact.
- Authorized spokespersons and content approvers.
- Which information can be shared and which must be restricted.
- Update cadence and communication channels.
- Handling inquiries from customers, partners, media, and regulators.
- Archiving sent notices, approvers, timestamps, and recipient lists.

Unverified details should not be sent as final conclusions. Initial updates can state known facts, ongoing investigation areas, measures taken, and next update time. If legal or contractual notification obligations arise, legal and privacy functions must determine requirements, deadlines, and content per applicable regulations.

## 13. Practical example: Critical vulnerability on a payment processing system

Suppose operations detects a critical vulnerability on a payment processing server. The server connects to transaction systems and holds some sensitive data. A patch is available, but immediate deployment could disrupt service during peak hours.

### Detection and initial assessment

Operations documents asset, version, alert source, exploitability, network connectivity, related data, and current safeguards. The team checks whether the vulnerability affects the active configuration and inspects for signs of exploitation. Given system criticality and high potential impact, the issue triggers escalation.

### Functional and hierarchical escalation

The team notifies the service owner, risk owner, information security, and operations management concurrently. If exploitation indicators exist, incident response is activated and the incident commander notified. Legal or compliance is consulted if obligations or customer data could be affected.

### Decision and action

Stakeholders weigh immediate patching, partial isolation, access restriction, temporary mitigations, or shifting traffic to a standby environment. The decision evaluates risks of both choices: operating unpatched versus deploying a potentially disruptive change. Authorized leadership approves the option, timing, abort criteria, and rollback plan.

### Tracking and closure

The technical team implements the measure, re-tests exploitability, monitors for anomalies, and verifies service stability. The risk owner updates residual risk. If patching cannot happen immediately, an exception requires duration, compensating controls, approver, and review date. The issue closes only with remediation evidence or valid acceptance plus monitoring.

This example shows escalation balances information security and service continuity. The decision cannot rest solely with technical teams because it impacts customers, revenue, obligations, and organizational risk appetite.

## 14. Practical example: Overdue audit remediation action

Suppose internal audit finds multiple privileged accounts were not reviewed on schedule. Management agreed to remediate within 60 days, but at the deadline the responsible unit has not completed the work due to missing account inventories and staffing gaps.

The action owner must update the root cause, remaining scope, interim risk, and proposed new deadline. If the issue affects critical systems or breaches overdue criteria, the coordinator escalates to unit management, the risk owner, and the risk management function. Management decides whether to allocate resources, phase scope by priority, or apply compensating controls.

If the action remains overdue or risk breaches thresholds, the issue is reported to executive leadership or the authorized committee. Internal audit tracks and reports status and verifies evidence once completion is reported. Extensions require rationale, approver, interim measures, and re-evaluation date; findings must not automatically close merely because a new target date was set.

## 15. Escalation evidence and records

Escalation records must reconstruct the timeline and establish who knew what, who decided, on what basis, and what actions were performed. Depending on issue type, records may include:

- Approved policy, criteria, severity matrix, and escalation directory.
- Finding, risk ID, or incident ID and detection timestamp.
- Notices, receipt confirmations, call logs, and shift handoffs.
- Preliminary assessment, impact scope, technical evidence, and assumptions.
- Decisions, approvers, rationale, conditions, and deadlines.
- Action lists, owners, statuses, and update histories.
- Legal, privacy, compliance, or vendor consultation records as appropriate.
- Remediation evidence, effectiveness verification, residual risk evaluation, and closure decision.
- Exception, extension, risk acceptance, and review schedule records.

Records must be stored in an approved incident, risk, or workflow management system. Entries require timestamps, creators, edit histories, and appropriate access controls. For investigable incidents, original evidence must be preserved per handling and chain-of-custody procedures; never alter original logs to polish reports.

## 16. Metrics for evaluating escalation effectiveness

Metrics assess whether the process routes issues to the right people at the right time. Trackable metrics include:

| Metric | Meaning | Interpretation |
|---|---|---|
| Time from detection to escalation | Speed of reporting after discovery | Analyze segmented by severity and issue type |
| Time to acknowledgment | Responsiveness of recipients | Distinguish business hours, after-hours, and emergency channels |
| First-time right routing rate | Clarity of criteria and directory | Low rates may indicate unclear routing or missing intake info |
| Overdue issues not yet escalated further | Gaps in time-based escalation mechanisms | Identify root causes and accountable owners |
| Rate of decisions with proper authority sign-off | Governance quality and accountability | Audit records, not just system status fields |
| On-time completion rate of post-escalation actions | Execution effectiveness of decisions | Analyze by owner and risk severity |
| Recurring or multi-escalated issues count | Signs root causes remain unaddressed | Examine control design and resourcing |
| Rate of records with complete evidence and timeline | Traceability and auditability | Sample records for completeness and reliability |

Each metric needs a definition, data source, scope, frequency, owner, and action threshold. Never use low escalation counts as a standalone target, which incentivizes underreporting. An increase in a period may reflect healthier reporting culture or a worsening risk environment; evaluate alongside severity, turnaround time, and outcomes.

## 17. Common mistakes

- **Waiting for full investigation before escalating:** wastes critical response time. For serious issues, send initial assessment and update later.
- **Escalating everything identically:** overloads leadership and buries critical items. Classify using criteria and severity.
- **Missing backup recipients:** issues stall when primary contacts are absent. Directories need alternates and next tiers.
- **Undefined response timeframes:** senders do not know when to follow up or escalate further.
- **Escalating without stating the needed decision:** recipients must guess the ask and may act off-target.
- **Assuming escalation transfers ownership:** issue owners must still execute their share and track until clear decisions and actions exist.
- **Closing issues on promises alone:** requires remediation evidence or properly authorized risk acceptance.
- **Unrecorded emergency communications:** verbal decisions made by phone or backup channels must be documented afterward.
- **Failing to update criteria post-incident:** thresholds and reporting lines need adjustment when lessons show gaps.

## 18. Reviewing and improving the escalation process

The process must be reviewed periodically and after major events such as critical incidents, misrouted escalations, slow responses, reorganizations, critical service changes, or audit findings. Reviews should examine:

- Are trigger criteria clear and aligned with risk appetite?
- Are directories and backups still accurate?
- Do recipients hold sufficient authority and resources to decide?
- Do response timeframes match issue velocity?
- Do emergency channels work when primary communications fail?
- Does escalation information support decisions and evidence protection?
- Are issues tracked until resolved or accepted under proper authority?
- Is there over-escalation, under-escalation, or repetition due to unaddressed root causes?

Organizations should run tabletop exercises across scenarios such as after-hours incidents, unreachable primary contacts, risk appetite breaches, vendor outages, or overdue audit findings. Exercise outputs must log actual timings, bottlenecks, delayed decisions, and assigned improvement actions.

## 19. Building an escalation process in the organization

A process can be built in the following sequence:

1. **Define scope:** specify which risks, incidents, exceptions, audit findings, and compliance issues are covered.
2. **Establish triggers:** link severity, impact, risk appetite, deadlines, and emergency events.
3. **Design reporting lines:** define primary recipients, backups, involved functions, and next tiers.
4. **Assign decision authority:** specify who can activate response, halt services, mobilize resources, accept risk, and approve communications.
5. **Set timeframes:** establish submission, acknowledgment, assessment, decision, update, and next-tier escalation SLAs.
6. **Standardize information:** build concise report templates, required fields, secure channels, and evidence logging methods.
7. **Establish emergency mechanisms:** maintain on-call schedules, backup directories, alternate comms, and immediate action authorities.
8. **Track to closure:** assign owners, actions, deadlines, verification criteria, and residual risk decisions.
9. **Measure and exercise:** track turnaround times, routing quality, decisions, and outcomes; update from lessons learned.

An escalation process is effective when discoverers know when to report, recipients know what they must decide, and the organization can trace the entire flow. When criteria, reporting lines, authority, and timeframes are clear, issues exceeding local handling capacity reach the right level, reducing delays and helping leadership govern information security risks accountably.
