# Scenario testing

Resilience reflects an organization's ability to prepare, maintain essential operations, respond, and recover when disruptions occur. Business continuity plans, technology recovery plans, incident response procedures, and supplier contracts may describe how the organization intends to act. However, a thorough written plan does not prove that people, processes, technology, and partners can coordinate effectively in a real situation.

Scenario testing is a structured testing activity that uses a simulated or controlled disruption situation to evaluate the ability to achieve recovery objectives. The organization defines a context, progression, and information released over time; participants must make decisions, activate procedures, coordinate resources, and demonstrate outcomes. Tests may take the form of tabletop discussions, process walkthroughs, technical simulations, component recovery tests, or cross-unit integrated exercises.

Scenario testing helps answer practical questions: who has authority to declare a major incident; how the organization knows which services are affected; whether recovery can occur within target time; whether restored data meets the required recovery point; whether suppliers coordinate as committed; and who decides priorities when multiple services fail simultaneously. Test results must lead to evidence, findings, remediation actions, and accountable risk acceptance decisions.

## 1. What is scenario testing?

Scenario testing is a way to evaluate resilience capabilities through a scenario with predefined objectives, scope, conditions, progression, and evaluation criteria. The scenario describes one or more events capable of disrupting operations, along with impacts and decisions the organization must manage.

A test typically includes:

- **Objective:** Which capability or assumption needs verification.
- **Scope:** Units, processes, systems, locations, suppliers, and participant groups.
- **Scenario:** Triggering event, progression, impacts, and relevant conditions.
- **Injects:** Information, events, or changes introduced during the exercise to test responses.
- **Participants:** Decision-makers, execution teams, observers, and facilitators.
- **Success criteria:** Observable outcomes and evidence used for evaluation.
- **Outcomes:** Decisions, gaps, timings, actions, and lessons learned.

Test scenarios do not need to predict the exact next incident. The goal is to challenge critical assumptions with a plausible situation of sufficient impact to test capability. Scenarios must be realistic enough for participants to make decisions, yet bounded so the test stays safe and measurable.

### 1.1. Distinguishing scenario, exercise, and test

| Term | Meaning | Example |
|---|---|---|
| Scenario | Description of a hypothetical or controlled situation | Primary cloud region becomes unavailable while transaction data is being written |
| Exercise | Organized activity for participants to practice response | Operations, business, and supplier teams participate together in a drill |
| Test | Activity verifying a specific capability or outcome | Restoring a backup and measuring recovery time and data point |
| Inject | Information introduced sequentially as the scenario unfolds | Support center receives a surge of calls; supplier reports unknown recovery time |
| Observation | Something recorded by an observer | Commander has not yet identified who has authority to prioritize transactions |
| Finding | Gap analyzed from observations against criteria | Emergency contact list lacks designated backups |

In practice, organizations may use these terms differently. What matters is that internal procedures clearly distinguish activities that test only awareness and decision-making from those that genuinely verify technical or operational capabilities.

### 1.2. Scenario testing in risk management

Scenario testing links risk assessment with operational evidence. Risk assessment identifies what could happen and its impact; recovery plans specify what the organization intends to do; scenario testing checks whether that approach works under simulated conditions.

Results may alter assessments of likelihood, impact, control effectiveness, or residual risk. For example, an organization might assume a service recovers in four hours, yet testing reveals that granting emergency access and recovering encryption keys takes longer. Recovery time assumptions must then be adjusted.

## 2. Objectives and value of scenario-based testing

A scenario testing program should set specific objectives tied to services, risks, and capabilities requiring verification:

- **Verify operational continuity:** assess workarounds, manual capacity, minimum service levels, and prioritization.
- **Test decision-making and command:** verify authority to declare incidents, activate plans, allocate resources, and escalate.
- **Test coordination:** evaluate communication among business, IT, information security, legal, communications, suppliers, and leadership.
- **Test technology recovery:** verify backups, data restoration, region failover, redundancy, configurations, and dependencies.
- **Evaluate suppliers:** test contact points, service commitments, information sharing, and alternative options.
- **Verify information and communications:** check contact lists, backup channels, messaging, and notification workflows.
- **Uncover hidden dependencies:** identify services, staff, equipment, data, or third parties omitted from plans.
- **Improve plans:** convert findings into actions with owners, deadlines, and closure evidence.

A single test can have multiple objectives, though it is better to select a few primary ones to focus observation. Attempting to test every capability in one session easily overwhelms participants and makes results hard to analyze.

## 3. Resilience concepts used in scenario design

Scenarios must tie to the recovery objectives of the activity or service. The following concepts help establish criteria:

### 3.1. Business Impact Analysis

Business Impact Analysis (BIA) identifies critical activities, how impact escalates during disruption, and under what conditions recovery must occur. BIA typically records:

- Business activities and supporting services.
- Criticality and time-based impact.
- Dependencies on people, locations, technology, data, and suppliers.
- Minimum acceptable service levels during disruption.
- Maximum tolerable period of disruption.
- Recovery needs and sequence.

Scenario testing must use BIA results to select services, scope, and criteria. A service whose impact escalates rapidly over time must be tested with matching progression and duration.

### 3.2. MTPD, RTO, and RPO

| Term | Meaning | Use in testing |
|---|---|---|
| MTPD / MAO | Maximum tolerable duration before consequences become intolerable | Defines the hard upper limit to avoid breaching |
| RTO | Target time to recover a service or activity to a defined level | Measure duration from defined activation trigger to restored service level |
| RPO | Recovery point objective reflecting maximum time-based data loss | Compare restored data timestamp against disruption timestamp |
| Minimum service level | Minimum capacity to sustain during recovery | Determine whether essential functions work or servers merely booted |

RTO should generally be shorter than MTPD to leave a buffer for verification, stabilization, and restoring operations. RTO is not just server restart time; define the level at which the service is ready for business use. Nor is RPO system recovery time—it describes acceptable data loss expressed as a point in time.

For example, a four-hour RTO and fifteen-minute RPO mean the organization aims to restore the service to its defined operating level within four hours while keeping recovered data no older than fifteen minutes prior to the agreed disruption point. Tests must define measurement rules, start triggers, time sources, and completion criteria.

### 3.3. Minimum service levels and recovery sequence

During wide-area incidents, not every function can recover simultaneously. Organizations must define:

- Essential functions that must operate first.
- Minimum acceptable capacity.
- Prioritized user groups or transactions.
- Technical services that must recover earlier due to dependencies.
- Criteria for transitioning from manual or standby mode back to normal operations.

Scenario testing must examine both prioritization decisions and the ability to execute that sequence.

## 4. Types of scenario testing

Test depth can scale progressively from discussion to live recovery testing. Select formats based on objectives, risk level, maturity, cost, and operational impact.

| Format | Execution | Capabilities assessed | Key limitations |
|---|---|---|---|
| Tabletop exercise | Participants discuss responses to injects | Awareness, decisions, roles, communications, coordination | Does not prove technical systems actually recover |
| Walkthrough | Step-by-step review of plans, contact lists, and procedures | Completeness, consistency, and plan comprehension | Low time pressure and limited realistic interaction |
| Functional exercise | Teams perform roles and tasks in a coordinated environment | Coordination, workflows, escalation, handoffs | May not test real technical capacity |
| Simulation | Models or simulated environments reproduce states and progression | Decisions under changing conditions, dependencies, and resource limits | Accuracy depends on model fidelity |
| Component recovery test | Recover a single component such as database, backup, or identity service | Technical recoverability and component RTO/RPO | Does not prove the full end-to-end service works |
| Integrated recovery test | Test multiple dependent components and processes together | End-to-end service recovery | Requires higher coordination, preparation, and risk control |
| Failover / failback test | Switch to standby environment and return to primary | Region switchover, synchronization, and return to normal | Can impact users or data if uncontrolled |
| Full-scale exercise | Simulate live operations across multiple units and partners | Overall capability and coordination | Resource-intensive, operational risk, hard to run frequently |

Never label a tabletop meeting as "tested recovery" if no technical recovery was performed. Reports must accurately describe the format, scope, and limitations of the test.

### 4.1. Selecting test depth by risk

- Lower-criticality systems can start with walkthroughs or tabletops.
- Important services need functional exercises and testing of key technical capabilities.
- Critical services require integrated tests, backup/restore, region switchover, or failover per approved plans.
- Critical supplier dependencies require joint exercises or appropriate supplier test evidence.

Organizations should increase complexity gradually as plans, teams, and environments mature. An unprepared full-scale drill can cause an actual outage or destroy needed evidence.

## 5. Selecting and building scenarios

Scenarios should stem from risk assessments, BIA, past incidents, environmental changes, and service dependencies. Avoid picking only easy drills or repeating the same scenario every year.

### 5.1. Scenario selection criteria

Evaluate each scenario against:

- Impact on objectives and critical operations.
- Likelihood and exposure.
- Duration the organization can tolerate disruption.
- Degree of reliance on suppliers or shared services.
- Difficulty of detection, decision-making, and recovery.
- Whether it has not been tested previously.
- Ability to generate useful evidence.
- Risk and cost of executing the test.

Prioritize scenarios that test multiple key assumptions while keeping clear objectives. For example, losing centralized identity can affect logins, admin access, deployment pipelines, and recovery—testing many dependencies that a single server outage does not expose.

### 5.2. Components of a scenario

A scenario document should contain:

1. **Scenario name and ID:** Unique identifier linking to the risk register and plans.
2. **Test objectives:** Capabilities or assumptions to verify.
3. **Context:** Activities, systems, sites, and timeframe.
4. **Triggering event:** What initiates the disruption.
5. **Progression:** Changes over time, scope, and severity.
6. **Impacts:** Affected data, customers, transactions, services, people, and obligations.
7. **Dependencies:** Identity, network, DNS, suppliers, staff, sites, keys, and data.
8. **Assumptions and bounds:** Conditions held true and items out of scope.
9. **Injects:** Information introduced to prompt decisions or alter progression.
10. **Expected actions:** Decisions, procedures, or controls to execute.
11. **Success criteria:** Outcomes, timings, quality, and evidence.
12. **Abort conditions:** When the test must stop to protect live operations.

### 5.3. Writing realistic scenarios

A good scenario reveals what participants know at each point in time without giving away the full solution upfront. Injects should supply enough detail to act while withholding certain facts to test how teams investigate and verify.

For example, instead of stating "cloud region failed, fail over to backup region," provide unfolding cues:

- Users report being unable to log in.
- Monitoring shows rising errors without an identified root cause yet.
- The provider reports degraded service in one region.
- Operations discovers a dependent service is still running in the affected region.
- Data replication between regions exhibits lag.
- Business requests prioritizing a specific transaction group.

These cues compel participants to assess impact, verify authority, check data, and decide when to fail over.

## 6. Designing injects and exercise tempo

An inject is a fact, request, or event introduced sequentially by the facilitator. Injects can be messages, simulated calls, dashboards, vendor notices, customer requests, or technical state changes in a test environment.

### 6.1. What should an inject contain?

- Scheduled injection time.
- Content received by participants.
- Sender or delivery channel.
- Receiving team.
- Decision or action to observe.
- Evidence observers must capture.
- Subsequent branch depending on participant response.

### 6.2. Open vs. conditional injects

Open injects are delivered on a fixed schedule regardless of participant actions. Conditional injects trigger only when teams reach or miss a certain milestone. The latter lets the exercise adapt to unfolding events and sharpens decision evaluation.

### 6.3. Escalating complexity

Start with a single event and layer pressure:

- Incident lasts longer than expected.
- Restored data misses RPO.
- Primary decision-maker is unreachable.
- Normal communication channels fail.
- Supplier cannot confirm recovery ETA.
- Signs of unauthorized data access emerge.
- Resources must be split across two critical services.

Do not pile on injects just to make the drill harder. Each inject should test a specific capability or assumption stated in the objectives.

## 7. Preparing and safeguarding test safety

Before exercising, assess the risks of the testing activity itself. An uncontrolled test can cause data loss, service disruption, real alerts, or confusion for customers and external authorities.

### 7.1. Approvals and scope

The test plan must document:

- Sponsor and approvers.
- In-scope systems, environments, accounts, and units.
- Permitted and prohibited actions.
- Timing, test window, and on-call staff.
- Suppliers or third parties involved.
- Live communication channels vs. simulation-only channels.
- Abort criteria, who holds stop authority, and rollback procedures.

Tests affecting production environments require separate assessment and approval. Never execute destructive actions, delete data, encrypt live data, or sever critical connections without explicit approval, safeguards, and verified recovery plans.

### 7.2. Environments and data

Prefer simulation environments or controlled replicas. Use synthetic or properly sanitized data; avoid copying real personal data unnecessarily. Separate exercise communications from live notification channels to avoid panic.

If testing restores from real backups, specify which backup is used, access permissions, restore target, integrity checks, and safeguards preventing restored data from overwriting production.

### 7.3. Abort and rollback conditions

A test must stop when:

- Signs indicate impact to services or customers beyond approved scope.
- Live data risks loss, modification, or disclosure.
- Alerts indicate a real incident is occurring.
- Suppliers or operations request a halt for safety reasons.
- The test window expires or authorized supervision is no longer present.
- Rollback capability can no longer be assured.

Facilitators need emergency contacts and stop authority. After stopping, confirm system, data, and operational state before concluding.

## 8. Evaluation criteria and outcome measurement

Criteria must be set beforehand so results do not rely on post-exercise impressions. They can be grouped into:

### 8.1. Time criteria

- Time to detect and confirm the incident.
- Time to declare severity and activate the plan.
- Time to reach authorized decision-makers.
- Time to restore essential functions.
- Time to restore data and verify consistency.
- Time to transition to manual procedures or standby environments.

Start and end timestamps must be clearly defined. For example, RTO may start at incident confirmation or plan activation per internal definition. Without consistency, metrics cannot be compared across tests.

### 8.2. Quality criteria

- Decisions follow proper authority and are logged.
- Procedures activate under the right conditions.
- Roles and responsibilities are clearly understood.
- Communication channels and contact lists work.
- Restored data meets integrity and RPO requirements.
- Service recovers to minimum functional level.
- Dependencies recover in the correct sequence.
- Suppliers deliver information and support per commitments.
- Evidence and logs suffice to reconstruct events.
- Transition from standby back to normal operations is controlled.

### 8.3. Pass, conditional pass, and fail

| Result | Interpretation | Action |
|---|---|---|
| Pass | Meets mandatory criteria with proper evidence | Record outcome and continue scheduled testing |
| Conditional pass | Meets most objectives with controlled gaps | Assign actions, owners, deadlines, and tracking conditions |
| Fail | Fails one or more critical criteria | Assess risk, create remediation plan, and retest |
| Inconclusive | Insufficient data or aborted test prevents conclusion | Gather missing evidence or rerun the test |

Never upgrade an under-evidenced test to "pass" just because no incident happened during the drill. Observing no errors does not mean capability was verified.

## 9. Executing the test

A scenario test can proceed in sequence:

1. **Briefing:** reiterate objectives, scope, safety rules, roles, and communication methods.
2. **Initiation:** facilitator delivers initial event and records timestamp.
3. **Intake:** participants confirm information, classify, and assess impact.
4. **Decision:** team activates plans, assigns tasks, escalates, and chooses options.
5. **Subsequent injects:** facilitator updates progression per plan.
6. **Execution:** participants perform approved simulated or technical actions.
7. **Observation:** observers record decisions, timings, evidence, and deviations.
8. **Termination:** facilitator calls end of test and confirms safety.
9. **Debrief:** participants share what happened, difficulties, and flawed assumptions.
10. **Reporting:** team consolidates results, findings, root causes, and actions.

~~~mermaid
flowchart TD
    A["Define objectives and risks"] --> B["Design scenario and injects"]
    B --> C["Approve scope, safety, and criteria"]
    C --> D["Briefing and preparation"]
    D --> E["Initiate scenario"]
    E --> F["Participants decide and act"]
    F --> G["Observe, log timings, and capture evidence"]
    G --> H{"More injects needed?"}
    H -->|Yes| I["Deliver next progression"]
    I --> F
    H -->|No| J["Safe wrap-up and debrief"]
    J --> K["Report findings and actions"]
    K --> L["Remediate, verify, and retest"]
~~~

### 9.1. Exercise roles

- **Exercise sponsor:** approves test objectives, resources, and risk level.
- **Exercise director/controller:** manages scenario, injects, timing, and stop decisions.
- **Participants:** perform roles and decisions as in the simulated situation.
- **Evaluator/observer:** records behavior, timings, evidence, and evaluates against criteria.
- **Technical lead:** manages authorized technical actions and safety posture.
- **Safety officer:** monitors risk of impacting live operations and calls stops when needed.
- **Scribe:** logs timeline, decisions, owners, and open questions.

One person may cover multiple roles in small drills, though the facilitator should not create injects and evaluate outcomes solely without independent logging.

## 10. Observations, evidence, and logging findings

Observers should record what actually occurred rather than broad remarks like "team coordinated well." A useful observation includes:

- Timestamp and associated inject.
- Responding person or role.
- Action or decision taken.
- Procedure, document, or system used.
- Time taken to complete.
- Observed outcome.
- Linked criterion and supporting evidence.
- Unresolved issues, assumptions, or dependencies.

### 10.1. Distinguishing observation, finding, and action

| Element | Content | Example |
|---|---|---|
| Observation | What was observed | Team took 18 minutes to locate the supplier contact list |
| Finding | Gap against criteria | Emergency contact list lacks a standard storage location and backup contacts |
| Root cause | Root cause or contributing factor | Contract renewal workflow does not trigger contact list review |
| Action | Work required to address | Link contact updates to vendor management workflow and review periodically |
| Retest evidence | Evidence verifying action effectiveness | Re-exercise and reach the right contact within target time |

### 10.2. Evidence

Evidence may include timelines, decisions, minutes, authorized screenshots, recovery outputs, logs, test records, vendor communications, and owner sign-offs. Record source, timestamp, collector, scope, and storage location.

Do not collect more personal data or confidential information than needed for evaluation. If live data is used in a test environment, enforce appropriate access controls and retention limits.

## 11. Evaluating outcomes and root cause analysis

After the test, compare evidence against objectives and criteria. Do not merely tally errors or minutes; determine why capability fell short and what risks remain.

### 11.1. Categorizing findings

Findings may relate to:

- **People:** skill gaps, unclear roles, missing backups, or individual dependency.
- **Process:** unclear plans, missing approvals, vague activation criteria.
- **Technology:** unusable backups, insufficient access, misconfiguration, or missing monitoring.
- **Data:** incomplete copies, missing integrity checks, or unclear authoritative data sources.
- **Suppliers:** unreachable contacts, unclear commitments, or missing recovery evidence.
- **Governance:** unclear authority, unprioritized resources, or unapproved exceptions.

### 11.2. Root cause analysis

Use 5 Whys, cause-and-effect diagrams, or control failure analysis. Distinguish symptoms from causes. For instance, "slow recovery" is an outcome; root causes might be lacking backup access, unavailable encryption keys, wrong dependency sequence, or absent data verification procedures.

A finding may have multiple contributing factors. Do not blame individuals when the issue actually stems from process, permissions, or system design.

### 11.3. Prioritizing findings

Priority should consider:

- Affected recovery objective or critical operation.
- Degree of RTO, RPO, or MTPD breach.
- Service scope and count of dependent parties.
- Recurrence likelihood and exposure.
- Legal, contractual obligations, and risk appetite.
- Effectiveness of existing compensating controls.

Findings affecting critical services or impairing data recoverability must escalate rapidly per risk management processes.

## 12. Remediation actions and retesting

Each finding must convert into a trackable action. An action record should contain:

- Finding ID and source test.
- Description of gap and linked risk.
- Identified root cause or hypothesis to test.
- Remediation action or compensating control.
- Owner, collaborators, and approver.
- Due date and priority.
- Completion evidence.
- Verification criteria and retest requirement.
- Status and closure date.

Do not close a finding merely because documentation was updated or a ticket resolved. Verify the change actually resolves the gap. Where findings concern recovery capability, retesting should verify real outcomes such as timing, integrity, and operability.

### 12.1. Handling risks that cannot be fixed immediately

If remediation requires substantial time or cost, the risk owner must:

- Assess residual risk and consequences if an incident occurs.
- Define interim compensating controls.
- Set deadlines and review checkpoints.
- Submit to authorized approvers if beyond team authority.
- Specify conditions requiring service suspension or alternative plans.

Risk acceptance must carry an expiration date or review condition. Do not let a finding repeat across multiple test cycles without a governance decision.

## 13. Common resilience scenario categories

Scenarios should reflect the organization's risks and actual dependencies. A scenario library may cover:

| Category | Example situation | Capabilities to test |
|---|---|---|
| Ransomware / data destruction | File systems and some backups impacted | Isolation, preservation, clean recovery, data checks, recovery order |
| Loss of central identity | SSO or directory service unavailable | Emergency access, backup identity, session revocation, auth recovery |
| Cloud outage | Primary cloud region or service degraded | Region failover, dependencies, data sync, vendor coordination |
| Data corruption or discrepancy | Accidental deletion or widespread bad updates | Detection, identifying good recovery point, restore, reconciliation |
| Connectivity loss | Circuits or DNS unavailable | Redundant links, manual procedures, out-of-band comms |
| Site loss | Office or operations center unusable | Remote work, alternate site, equipment, staffing |
| Key personnel shortage | Sole holder of access or knowledge unavailable | Deputies, documentation, delegation, handover |
| Critical supplier outage | SaaS or payment provider stops operating | Alternatives, SLA, data export, communications |
| Deployment failure | Release causes outage or data discrepancy | Rollback, feature flags, data recovery, change approval |
| Compound incident | Cloud outage concurrent with primary comms degradation | Command, prioritization, multi-unit coordination, backup channels |

Do not construct scenarios around a single threat if real impact comes from dependency chains. For instance, losing a cloud region can cascade into DNS errors, inaccessible identity systems, slow vendor confirmation, and inability to send customer notices.

## 14. Practical example: Cloud CRM platform outage

An enterprise uses a SaaS CRM to manage customers and support tickets. The service integrates with enterprise identity, email delivery, an analytics data warehouse, and support vendors. CRM is classified as important because support and sales depend on its data.

### 14.1. Objectives and criteria

The team aims to test:

- Incident detection and confirmation capability.
- Authority to activate the business continuity plan.
- Ability to sustain minimum customer support levels.
- Ability to retrieve required data from approved exports or replicas.
- Supplier and customer communication workflows.
- Service recovery and post-disruption data reconciliation.

Assume BIA sets a six-hour RTO, one-hour RPO, and minimum service level of intaking, triaging, and responding to priority requests. These targets are illustrative for the example; actual organizations must use approved targets.

### 14.2. Scenario progression

| Simulated time | Inject | Actions to observe |
|---|---|---|
| T+0 | Users cannot log into CRM; dashboard shows rising errors | Confirm incident, scope impact, open incident record |
| T+15 min | Supplier confirms regional service degradation with no ETA | Contact vendor point, assess impact, evaluate plan activation |
| T+30 min | Enterprise SSO also suffers sync errors | Check backup identity plan and emergency access rights |
| T+60 min | Support receives heavy inquiry volume; priority customers need answers | Activate manual workflow and prioritize service |
| T+120 min | Supplier states data can restore from backup but recovery point unconfirmed | Assess RPO, request evidence, plan reconciliation |
| T+240 min | Some functions restore but email integration remains down | Verify minimum service level, dependencies, communications |
| T+360 min | CRM comes back online; manually handled tickets and data need verification | Reconcile, verify integrity, decide on exiting standby mode |

### 14.3. Evaluation criteria

- Incident is confirmed and escalated within target time.
- Authorized decision-maker is reached and activation decision logged.
- Support team intakes requests via alternative process.
- Data used for minimum operations comes from controlled sources and access.
- Supplier delivers updates via agreed contacts.
- RTO and RPO are measured per approved definitions.
- Manual data is reconciled when CRM recovers.
- No sensitive data is stored in unauthorized channels.

### 14.4. Illustrative findings

During the drill, the team could not locate the supplier's emergency contact for ten minutes; the service manager's deputy was unassigned; manual forms lacked unique identifiers, risking duplicate re-entry.

Actions may include updating contact directories and backups, adding communication workflows, designing unique reference IDs for manual requests, reviewing access permissions, and re-exercising reconciliation. Close findings only after testing shows new workflows operate effectively.

## 15. Integrating scenario testing with other governance processes

Scenario testing does not operate in isolation. It draws data and decisions from other processes:

| Process | Connection to scenario testing |
|---|---|
| Business Impact Analysis | Provides priority activities, time-based impact, MTPD, RTO, and RPO |
| Risk assessment | Provides risk scenarios, assumptions, priorities, and residual risk |
| Business Continuity Management | Provides operational continuity approaches and continuity plans |
| Disaster Recovery | Provides recovery approaches for infrastructure, apps, and data |
| Incident Response | Provides detection, triage, command, and incident response workflows |
| Crisis Management | Provides executive authority, coordination, and crisis communications |
| Vendor Risk | Provides dependencies, commitments, contacts, and supplier alternatives |
| IAM Governance | Provides emergency access, backup identities, and revocation workflows |
| Data Governance | Provides data classification, owners, sources, and integrity needs |
| Change Management | Controls changes for test execution and post-finding remediation |

Following a test, findings can generate change requests, new risks, plan updates, contract revisions, or investment requests. Log these links so they are not lost once the drill concludes.

## 16. Governance roles and responsibilities

| Role | Responsibilities |
|---|---|
| Executive leadership / sponsor | Approve objectives, scope, resources, and risk tolerance |
| Business continuity manager | Maintain testing program, drill schedule, and BIA linkage |
| Service owner | Define recovery criteria, dependencies, and minimum service levels |
| Incident / crisis commander | Practice command, escalation, and decision coordination |
| IT / DR team | Execute and verify technical recovery |
| Information security | Evaluate cyber scenarios, preserve evidence, assess data risk |
| Data owner | Confirm integrity, access rights, and restored data levels |
| Vendor manager | Coordinate suppliers and verify commitments |
| Exercise director | Design, manage injects, control scope, and terminate test |
| Evaluator / observer | Record evidence, timings, actions, and deviations |
| Risk / compliance | Link findings to risk appetite, obligations, and escalation workflows |

The service owner remains accountable for service recoverability even when some components are vendor-operated. Technical teams execute recovery, yet decisions accepting service levels or residual risks require proper authority.

## 17. Testing cadence and triggers

No single frequency fits every service. Testing schedules should reflect criticality, rate of change, dependency depth, and external requirements.

Factors to consider:

- Activity criticality and speed of impact escalation during disruption.
- BIA findings and RTO/RPO targets.
- Risk levels, incident history, and prior findings.
- Changes in architecture, suppliers, storage regions, or operating models.
- Changes in key staff, processes, or contacts.
- Prior test outcomes and overdue actions.
- Contractual, audit, legal, or applicable standard requirements.

Beyond scheduled drills, retest when:

- Major architectural or platform changes occur.
- Suppliers change or critical services shift.
- RTO/RPO targets or priority orders change.
- Real incidents or near misses occur.
- Significant changes happen in recovery, backup, or identity workflows.
- Findings reveal old plans are no longer viable.

## 18. Program tracking metrics

Metrics should capture coverage, outcomes, and improvement capability:

| Metric | Interpretation |
|---|---|
| % of critical services with tested scenarios | Program coverage |
| % of tests completed per plan | Execution against approved schedule |
| RTO attainment rate | Recovery tests meeting time target divided by total RTO-measured tests |
| RPO attainment rate | Recovery tests meeting data point divided by total RPO-measured tests |
| Minimum service level attainment rate | Ability to sustain essential functions |
| Count of open high-severity findings | Unresolved recovery risks |
| On-time action closure rate | Effectiveness of remediation |
| % of findings verified via retest | Evidence-backed remediation rate |
| Time to reach key contacts | Coordination speed during disruption |
| % of critical dependencies tested | Coverage of suppliers and supporting services |
| Repeat findings count | Indicator that prior actions missed root causes |

When calculating RTO or RPO attainment, state measurement units, test scope, and completion criteria. A tabletop without technical recovery should not enter the denominator of "RTO attainment rate."

## 19. Common mistakes

- **Running tabletops only:** fails to test technical recovery or data quality.
- **Choosing overly easy scenarios:** fails to challenge key assumptions or real dependencies.
- **Not setting criteria upfront:** results become subjective impressions.
- **Not defining RTO/RPO start/end clocks:** numbers become incomparable or misleading.
- **Testing only a single system:** omits identity, network, DNS, keys, suppliers, and people.
- **Not testing workarounds:** plans exist yet participants do not know how to run manual procedures.
- **Using live data without controls:** creates privacy and security risks during the test itself.
- **Lacking abort criteria:** tests risk disrupting out-of-scope operations.
- **Omitting necessary suppliers:** critical dependencies remain unverified.
- **Closing findings after updating documents:** fails to prove the gap was closed.
- **Repeating tests unchanged:** fails to verify new assumptions or prior actions.
- **Reporting "pass" despite missing evidence:** creates false confidence and hides residual risk.

## 20. Self-check

Before and after a scenario test, ask:

1. Are test objectives tied to specific activities, risks, and recovery capabilities?
2. Does the scenario reflect people, data, technology, site, and supplier dependencies?
3. Are RTO, RPO, MTPD, and minimum service levels defined and approved?
4. Is the test format sufficient to verify the objective?
5. Do injects prompt observable decisions and actions?
6. Are scope, permissions, environments, data, and abort conditions approved?
7. Are participants, facilitators, and observers clearly assigned?
8. Are success criteria and measurement methods established upfront?
9. Is evidence traceable to actions, timestamps, and decisions?
10. Do findings have root causes, owners, deadlines, and retest plans?

**Applied exercise:** An organization operates an online payment gateway depending on a cloud provider, identity service, DNS, partner banks, and a notification platform. Design a scenario test for a simultaneous outage of the primary cloud region and an identity service failure. Define objectives, scope, assumptions, referenced MTPD/RTO/RPO, participants, test format, at least six sequential injects, success criteria, abort conditions, evidence to collect, and how findings are evaluated. Post-test, define three remediation actions with owners, deadlines, and retest criteria. Specify which parts can be verified via tabletop and which require separate technical testing.

Scenario testing delivers value when it verifies execution capability under pressure, dependencies, and uncertainty. When organizations select scenarios by risk, define criteria upfront, protect live operations, capture evidence, and retest remediation actions, exercise outcomes become reliable inputs for investment, risk acceptance, and resilience improvement decisions.
