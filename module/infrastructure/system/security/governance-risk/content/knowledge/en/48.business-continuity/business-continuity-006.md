# Exercises and testing in business continuity governance

A Business Continuity Plan (BCP) and Disaster Recovery Plan (DRP) hold value only when the organization knows they can operate under actual disruptive conditions. A document may accurately describe roles, contacts, procedures, and fallback options, yet when an incident happens, staff may be unreachable, backups may fail to restore, suppliers may miss committed response times, or manual workarounds may lack adequate capacity.

**Exercises and tests** are planned activities designed to check, practice, and evaluate the capability to maintain or restore operations during disruption. They verify that people understand their roles, processes are executable, technology is recoverable, suppliers can coordinate, and recovery objectives are achievable. Outcomes must produce evidence, findings, corrective actions, and inputs for updating the BCP, DRP, continuity strategy, and risk records.

Within a business continuity governance program, exercises typically encompass discussions, drills, or simulations of a disruptive scenario; tests typically focus on verifying a specific capability, procedure, or component. Terminology may vary across organizations and standards. What matters is clearly defining the objective, scope, method, success criteria, and evidence for each activity.

An effective program does not merely conduct exercises to check off a calendar. It selects scenarios based on Business Impact Analysis (BIA), risk assessments, criticality, system changes, and incident lessons; validates critical assumptions; and tracks findings until weaknesses are resolved.

## Learning objectives

After this lesson, learners can:

- Explain the purpose of exercises and tests within a business continuity management system.
- Distinguish exercises, tests, drills, rehearsals, simulations, and routine inspections.
- Select practice formats suited to objectives and criticality.
- Build an exercise/test program grounded in BIA, risks, and recovery strategies.
- Design objectives, scenarios, scope, assumptions, roles, and evaluation criteria.
- Execute activities safely, under control, and with supporting evidence.
- Evaluate outcomes against RTO, RPO, MTPD, and relevant operational metrics.
- Compile post-exercise reports, track corrective actions, and conduct retests.
- Integrate outcomes into BCP, DRP, supplier management, and risk records.

## 1. What are exercises and tests?

An exercise is a structured activity in which individuals, teams, or the organization practice part or all of their response and continuity capabilities in a disruptive scenario. It may take place around a discussion table, in a simulated environment, or in a controlled operational setting.

A test is an activity verifying whether a specific component, procedure, technology, or capability meets defined requirements—for example, restoring a backup into a test environment to measure recovery duration and verify data integrity.

Exercises and tests complement each other. An exercise may reveal unclear decision-making authority, while a technical test verifies that standby systems can boot. An exercise can incorporate multiple tests; test results can also feed into broader exercises.

### Primary purposes

- Verify that plans and procedures are executable in practice.
- Check competence of personnel, coordination teams, and leadership.
- Measure recovery capability for systems, data, facilities, and services.
- Validate supplier and partner dependencies.
- Check capability to sustain priority activities.
- Assess appropriateness of RTO, RPO, MTPD, and BIA assumptions.
- Uncover gaps in resources, communications, decision authority, and coordination.
- Improve organizational awareness, skills, and readiness.
- Provide evidence for governance, audits, and continuous improvement.

### Exercises/tests are more than document reviews

Reviewing a BCP can catch outdated information, but does not prove assigned people can execute tasks. Likewise, confirming a backup file exists does not prove data is restorable and usable. Choose validation methods matched to what must be proven.

## 2. Distinguishing exercises, tests, and related activities

Terminology varies across standards and internal procedures. The table below offers practical distinctions for program design.

| Activity | Focus | Example |
|---|---|---|
| Exercise | Practicing coordination and response capability for a scenario | Command team discusses handling a data center outage |
| Test | Verifying a specific capability or component | Restoring a database from backup and measuring duration |
| Drill | Practicing a narrow action or procedure | On-call staff execute emergency notification procedures |
| Rehearsal | Practicing roles, scripts, or decision sequences prior to execution | Crisis management team practices decision sequencing |
| Walkthrough | Stepping through a plan line by line to check completeness and feasibility | Process owner and IT review steps to switch to manual operations |
| Tabletop | Discussing a hypothetical scenario, usually without touching live systems | Leadership handles a scenario where the payment provider fails |
| Simulation | Simulating selected conditions or events to practice response | Simulating surging support tickets when the primary channel fails |
| Full-scale exercise | Broad multi-team coordination practice across capabilities | Exercising relocation of operations to a standby site |
| Inspection/review | Checking status or evidence at a point in time | Checking contact directories, backup configs, and contract status |

### Choosing the right activity

If the question is "do people know who decides and what to do?", a tabletop or walkthrough fits well. If the question is "can backups restore within target time?", a recovery test is required. To test coordination across multiple teams and suppliers, organize a functional or full-scale exercise.

### Do not equate completion with effectiveness

An exercise completed on schedule without measurable objectives, documented findings, or action tracking yields little value. A controlled test failure can be highly valuable if it exposes genuine gaps and drives remediation.

## 3. Role of exercises/tests in the business continuity management system

Exercises and tests form part of the continuity governance lifecycle and must draw from inputs and decisions across other program activities.

### Connection to Business Impact Analysis

BIA defines priority activities, impact over time, dependencies, and recovery objectives. BIA results guide which processes to exercise, which systems to test, what outage levels to simulate, and what evaluation criteria apply.

### Connection to risk assessment

Risk assessment identifies threats, vulnerabilities, and scenarios capable of disrupting operations. The exercise/test program must prioritize scenarios with high impact, significant likelihood, or unverified controls.

### Connection to continuity strategy

Strategies may include remote work, alternate sites, backup suppliers, manual procedures, backups, system recovery, or platform migration. Exercises/tests must confirm these choices can activate and operate as intended.

### Connection to BCP and DRP

BCP covers sustaining priority operations; DRP covers restoring technology and data. Exercises/tests must test both business and technical aspects, while verifying handoff points between the two plans.

### Connection to incident and crisis management

Cybersecurity incidents, power outages, supplier failures, or disasters can activate incident response, crisis management, BCP, and DRP together. Exercises must examine event classification, escalation, information exchange, and transitions from incident containment to continuity sustainment.

### Improvement cycle

<pre>
BIA and risk assessment
          |
          v
Continuity strategy and plans
          |
          v
Exercise/test program
          |
          v
Execution and evidence collection
          |
          v
Evaluation, findings, and corrective actions
          |
          v
Update plans, controls, and risk records
          |
          +------> Next exercise/test cycle
</pre>

## 4. Program design principles

### Risk- and criticality-based

Prioritize critical activities, hard-to-replace dependencies, sensitive data, systems with tight recovery windows, and previously untested procedures.

### Clear and measurable objectives

Every activity must specify what capability is being verified, what evidence proves the result, and what threshold counts as passing.

### Progressive complexity

Start with walkthroughs or tabletops, follow with component tests, and progress to functional or full-scale exercises once organizational readiness matures.

### Cover people, processes, technology, and partners

Do not focus solely on IT. Business continuity depends equally on personnel, facilities, information, communications, finance, logistics, and suppliers.

### Realistic yet safe

Scenarios must be realistic enough to challenge assumptions, yet bounded so they do not trigger unintended real outages, data loss, or customer harm.

### Appropriately independent evaluators

Facilitators and evaluators must understand objectives and criteria. For critical activities, assign evaluators who do not directly own the process under test.

### Record both strengths and weaknesses

Reports must capture what worked well, what fell short, why, and what changes are needed. The purpose is improving capability, not blaming individuals.

### Track through verification

Findings close only when actions are completed with effectiveness evidence. For significant issues, perform a retest or re-verify in a subsequent activity.

## 5. Building an exercise/test program

A program is a periodic portfolio of planned activities with owners, scope, resources, and evaluation methods.

### Program inputs

- BIA results and priority activity inventory.
- Risk assessments and disruption scenarios.
- BCP, DRP, crisis management plan, and incident response plan.
- RTO, RPO, MTPD, and minimum service objectives.
- Critical system, data, facility, and supplier inventories.
- Previous exercise/test outcomes.
- Real incidents, organizational changes, and technology changes.
- Contractual obligations, regulatory requirements, and applicable standards.
- Resource capacity, budget, and operational calendars.

### Defining scope

The program may span the whole organization or focus on a unit, process, system, location, or supplier. Explicitly document what is out of scope and why.

### Defining frequency

No single schedule fits every organization. Frequency must reflect criticality, pace of change, risk, compliance obligations, and prior results. High-risk, frequently changing, or tight-RTO activities generally require more frequent validation.

### Program schedule catalog

| Field | Content |
|---|---|
| Activity ID | Exercise/test identifier |
| Objective | Capability or assumption to verify |
| Scenario | Type of disruption considered |
| Scope | Processes, systems, locations, units, and partners |
| Method | Tabletop, walkthrough, technical test, functional, or full-scale |
| Priority | Based on risk and criticality |
| Owner | Accountable organizer |
| Participants | Required roles |
| Timing | Planned date and duration |
| Success criteria | Thresholds and evidence |
| Evaluator | Person collecting and assessing outcomes |
| Follow-up | Reporting, remediation, and retest |

### Balancing scope

A sound program mixes formats: tabletops test decisions and communications; technical tests validate restoration; cross-functional exercises test inter-team handoffs; supplier tests validate commitments and support contacts.

## 6. Defining objectives and success criteria

Objectives must describe the capability to demonstrate rather than merely the event to run.

### Example of a vague objective

"Conduct BCP exercise for the payment system."

This fails to specify which capability is tested, who participates, what criteria apply, or what evidence must be gathered.

### Example of a stronger objective

"Verify that the coordination team can activate the BCP for the payment service, notify appropriate stakeholders, switch to fallback processing, and sustain the approved minimum transaction level within target time."

### Success criteria

Criteria may include:

- Time to detect and escalate.
- Time to convene the response team.
- Percentage of contact points reached.
- Time to decide BCP/DRP activation.
- Time to restore priority functions.
- Data loss or discrepancy relative to RPO.
- Workload volume processed under fallback mode.
- Completeness of records and evidence.
- Coordination effectiveness with suppliers.
- Adherence to safety bounds and approvals.

### Set thresholds beforehand

Do not wait until after an exercise to decide what counts as passing. Thresholds must be predefined from BIA, service requirements, resource capacity, and governance decisions. If missed, analyze root causes rather than relaxing criteria afterward to make results look better.

## 7. Scenario design

A scenario is a hypothetical situation or test condition used to trigger response and recovery steps.

### Scenario sources

- Threats identified in risk assessments.
- Critical dependencies in BIA.
- Incidents experienced internally or across the industry.
- Changes in suppliers, technology, or locations.
- Disruptions capable of affecting multiple units.
- Unverified weaknesses or assumptions.

### Scenario components

- Context and purpose.
- Triggering event.
- Progression over time.
- Impacts on people, processes, data, and technology.
- Affected dependencies.
- Initial briefing and supplemental updates.
- Required decisions.
- Termination conditions.
- Safety boundaries.

### Realistic and challenging scenarios

Overly simple scenarios fail to test coordination. Overly complex scenarios stuffed with unrelated events distract participants. Focus on key assumptions and introduce deliberate complexity progressively.

### Injects

An inject is information or an event introduced during an exercise to test participant reactions—for example, after activating fallback mode, the controller injects that the supplier contact has not responded or restored data shows discrepancies.

Injects must:

- Align with objectives.
- Have clear timing and delivery ownership.
- Avoid spoiling the entire progression beforehand when testing responsiveness.
- Avoid causing confusion with a real incident.
- Have stop triggers if execution breaches bounds.

### Assumptions and boundaries

Record which conditions are assumed—such as key staff availability, test system readiness, or supplier participation. Results prove only what was tested within those boundaries; avoid overgeneralizing.

## 8. Exercise formats

### Tabletop exercise

Participants discuss how to handle a scenario according to their roles and plans. A facilitator provides staged updates while participants state decisions, actions, and information exchanges.

Suited for testing:

- Roles and decision authority.
- BCP/DRP activation.
- Information flows and escalation.
- Coordination across business, IT, legal, communications, and leadership.
- Plan completeness.

Tabletops cause minimal disruption to live operations, yet do not prove technology can recover.

### Walkthrough

Participants step through each step of a plan and verify details, contacts, resources, forms, activation triggers, and action ordering.

Appropriate when:

- A plan is newly created.
- Roles or processes have changed.
- Contact lists and dependencies need checking.
- Inconsistencies or missing steps must be caught before major tests.

### Functional exercise

Teams execute response functions in a controlled environment or context. Activities may test command centers, recovery teams, business units, and suppliers.

Suited for testing:

- Coordination and decision flows.
- Team and procedure activation.
- Role-based task execution.
- Inter-departmental information sharing.

### Full-scale exercise

A broad-scope activity engaging multiple teams and potentially standby locations, hardware, or systems. Requires thorough preparation for safety, coordination, communications, and returning to normal state.

Appropriate once the organization has experience and needs to validate comprehensive coordination.

### Drill

A drill focuses on a narrow action or sequence—such as running a call tree, evacuating, shifting to remote work, or contacting on-call leads.

### Joint exercises with external parties

Suppliers, partners, building management, emergency responders, or external stakeholders may be invited. Agree on scope, shared data, roles, and abort criteria beforehand.

## 9. Common test types

### Data backup and recovery test

Verify backups are readable, decryptable, restorable, and usable. Check integrity, coverage, recovery duration, access rights, and dependencies on keys or platforms.

### System recovery test

Restore applications, servers, databases, or services into a standby environment. Verify dependency order, configurations, integrations, authentication, and business readiness.

### Failover test

Shift services to a standby component, region, or site. Verify switchover mechanics, data synchronization, routing, load balancing, and failback preconditions.

### Failback test

Verify shifting services from the standby environment back to primary once conditions stabilize. Control data synchronization to avoid losing or overwriting transactions created during standby operation.

### Communication and notification test

Verify call trees, contact lists, alternate channels, notification templates, and team reachability. Measure send times, confirmation rates, and invalid contacts.

### Alternate site and work arrangement test

Check access to standby facilities, equipment, networks, power, seating, building entry permissions, and capacity for required headcount.

### Manual procedure test

Verify forms, approval authorities, reconciliation, recordkeeping, and minimum throughput capacity when automated systems are unavailable.

### Supplier test

Verify contacts, response times, fallback plans, service continuity, and alignment with the organization's own plans.

### Personnel capability test

Verify ability to substitute key individuals, issue temporary privileges, follow job aids, and sustain tasks during absences.

## 10. Planning an exercise/test

Plans must describe how the activity is organized and how outcomes will be evaluated.

### General details

- Activity name and identifier.
- Objectives and rationale.
- Owner and approver.
- Scope, systems, and participating units.
- Format and methodology.
- Date, location, and duration.
- Controller, evaluator, and scribe.

### Technical/operational content

- Scenario and timeline.
- Assumptions and injects.
- Communication plan.
- Required documentation and tools.
- Success criteria.
- Evidence to collect.
- Stop conditions and handling of real incidents.
- Plan for returning to normal state.

### Operational risk management

Assess risks posed by the exercise/test itself—such as accidentally cutting live links, sending alarming notices, mixing test records with production data, or overloading suppliers. Designate approvers, limits, execution windows, and abort mechanisms.

### Approval

Activities capable of affecting production, customers, or suppliers require approval via change management and risk management processes. Never unilaterally run disruptive tests on live systems purely for testing purposes.

## 11. Roles and responsibilities

An activity may involve multiple roles. Clearly separate who decides, who executes, and who evaluates.

| Role | Responsibilities |
|---|---|
| Sponsor/Executive leadership | Sponsor program, provide resources, and review critical results |
| Business Continuity Manager | Manage program, methodology, and exercise/test schedule |
| Process owner | Define business objectives, scope, and recovery criteria |
| System owner/DR lead | Design and run technical, recovery, and failover tests |
| Incident/Crisis lead | Coordinate scenario, decisions, and escalation |
| Exercise controller | Manage progression, injects, timing, and boundaries |
| Facilitator | Guide discussions and ensure objectives are examined |
| Evaluator/observer | Observe, collect evidence, and grade against criteria |
| Scribe | Log decisions, timestamps, actions, and issues |
| Participants | Perform roles, state decisions, and provide feedback |
| Suppliers/partners | Participate within agreed scope and provide evidence |
| Risk/Compliance/Internal Audit | Advise or independently assess per mandate |

### Separating control from evaluation

The controller focuses on running the exercise; the evaluator observes outcomes. If one individual both delivers injects and evaluates all reactions, put safeguards in place to maintain objectivity and note the limitation.

### Illustrative RACI

| Activity | BC Manager | Process Owner | IT/DR | Controller | Evaluator |
|---|---|---|---|---|---|
| Program planning | A/R | C | C | I | C |
| Define objectives | R | A/R | C | C | C |
| Scenario design | A | R | R | R | C |
| Plan approval | R | C | C | I | I |
| Execution coordination | A | R | R | R | I |
| Evidence collection | C | R | R | C | A/R |
| Reporting and actions | A/R | R | R | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Actual matrices must be adapted to organizational structure.

## 12. Pre-execution preparation

### Readiness confirmation

- Objectives and scope are approved.
- Participants know their roles and schedule.
- Plans, contact lists, and tools are ready.
- Test environments are isolated or appropriately controlled.
- Test data is protected and cannot be mistaken for live data.
- Suppliers and partners confirmed participation where needed.
- Evaluators understand criteria and evidence logging.
- Dedicated communication channels exist for coordination and aborting.

### Briefing

Prior to starting, brief participants on objectives, scope, rules, roles, information handling, stop criteria, and how to distinguish exercise traffic from real incidents. Do not reveal injects intended to stay unannounced for responsiveness testing, yet share sufficient safety information.

### Safety rules

- Never run destructive actions on real data without approval and rollback plans.
- Never issue public alerts that could be mistaken for real incidents.
- Avoid using real personal or sensitive data if synthetic data suffices.
- Never modify production configurations outside approved scope.
- Empower someone to halt the activity if unintended impacts emerge.
- Maintain a plan to restore pre-test state.

### Baseline checks

Capture baseline states of systems, backups, permissions, configurations, data, and metrics for comparison. Without a baseline, it is difficult to tell whether changes stemmed from the test or other operations.

## 13. Coordinating and running an exercise

### Kickoff

The controller reiterates objectives, scope, roles, schedule, safety rules, and communication channels. The scribe starts logging timestamps and decisions.

### Scenario delivery

The controller presents the initial context and planned injects. Participants respond according to their roles, consult plans, and make decisions.

### Observing behavior

Evaluators record:

- Who received information and when.
- Who activated or proposed activating plans.
- Which data supported decisions.
- What information was missing.
- Whether correct channels and notification templates were used.
- Whether proper sequences and approval authorities were followed.
- Whether dependencies and cascading impacts were recognized.
- Whether target times or service levels were achieved.

### Time management

Real time or simulated time may be used. If compressing time, document it explicitly to avoid invalid comparisons against RTO or real operating durations.

### Closure

The controller ends the exercise when objectives are met, time expires, or safety requires stopping. Conduct a quick recap of observations, note missing data, and agree on next steps.

### Handling a real incident during an exercise

If a real incident occurs, the controller or designated lead must halt the exercise, announce the switch to live operations, and trigger appropriate incident procedures. Never allow participants to treat a real incident as simulated.

## 14. Executing technical tests

Technical tests must be managed like controlled changes, especially when touching production systems.

### Pre-test

- Identify affected systems, data, regions, and users.
- Define objectives, success conditions, and abort thresholds.
- Verify backups, rollback plans, and on-call staff.
- Obtain change approval and maintenance window.
- Notify operations teams and stakeholders.
- Prepare alternate or isolated environments where appropriate.

### During test

- Log start time and key milestones.
- Monitor health of systems, data, and dependent services.
- Record errors, alerts, and manual interventions.
- Abort if impact thresholds are exceeded or out-of-scope risks appear.

### Post-test

- Verify functionality and data.
- Check permissions, logs, connectivity, and configurations.
- Restore pre-test state or complete failback.
- Confirm service stability.
- Record actual timings and variances.
- Archive evidence and approve change closure.

### Backup recovery test

A test workflow may include:

1. Select dataset and recovery point per target.
2. Verify backup copy, encryption keys, and access rights.
3. Restore into a controlled environment.
4. Measure time from start until data is ready.
5. Check integrity, relationships, and usability.
6. Test applications or business processes consuming the data.
7. Log missing data, errors, and manual workarounds.
8. Wipe or secure test environments per policy.
9. Evaluate outcomes against RTO/RPO and business requirements.

### Failover/failback test

Tests must define trigger points, target systems, synchronization methods, routing, authentication, monitoring, and failback preconditions. Check data generated during standby operations to prevent losing or overwriting transactions.

## 15. Evaluating RTO, RPO, and recovery objectives

Exercises/tests must check whether recovery targets are feasible given actual capabilities.

### Recovery Time Objective (RTO)

RTO is the target period to restore an activity or system after disruption. During tests, define the start timestamp, end timestamp, and what functions count as recovered.

Do not measure merely when servers boot. A service is recovered only when needed functions operate, data is ready, and users or business workflows can resume.

### Recovery Point Objective (RPO)

RPO defines maximum acceptable data loss, typically expressed as a timespan of data. Tests must measure the latest recoverable data point and compare it with requirements.

### Maximum Tolerable Period of Disruption (MTPD)

MTPD is the maximum outage an organization can tolerate before impact becomes unacceptable. RTO must be designed to recover before exceeding this threshold, accounting for activation time and business steps.

### Minimum Business Continuity Objective (MBCO)

MBCO describes minimum operational levels to sustain during disruption. Testing manual procedures or degraded service must verify actual throughput against MBCO.

### Illustrative evaluation table

| Metric | Target | Test Result | Assessment |
|---|---:|---:|---|
| Service RTO | 4 hours | 5 hours 20 minutes | Failed |
| Data RPO | 30 minutes | 12 minutes | Passed |
| Transaction MBCO | 60% capacity | 45% capacity | Failed |
| Response team notification time | 20 minutes | 14 minutes | Passed |

Values above are illustrative. Organizations must pull targets from BIA and internal approvals.

### Root-cause analysis of variances

If RTO fails, pinpoint where time was lost: approval, detection, notification, access provisioning, restoration, data checks, or business sign-off. If RPO fails, check backup frequency, replication, recovery points, sync failures, and verification workflows.

## 16. Evaluating results and gathering evidence

Evaluation must rest on predefined criteria, direct observation, and traceable evidence.

### Evaluation methods

- Compare executed actions against plans.
- Compare actual timings against targets.
- Check decisions and approval authorities.
- Analyze quality of information used.
- Assess coordination and handoffs.
- Verify data, configurations, and service state.
- Record strengths, gaps, and unverified assumptions.

### Evidence sources

- System and application logs.
- Tickets, emails, and notifications.
- Meeting minutes and decision logs.
- Relevant status or configuration screenshots.
- Test outputs and recovery reports.
- Timestamps of sent/received messages.
- User or process owner sign-offs.
- Supplier confirmations.
- Controller logs and evaluator observations.

### Evidence quality

Evidence must record source, timestamp, collector, and scope. Protect sensitive data, avoid recording passwords or tokens in reports, and adhere to retention policies.

### Scope limitations on conclusions

If part of an operation was only discussed around a table, the report must not conclude technology recovered successfully. If a test checked only one dataset, do not extrapolate that all data types are recoverable. Explicitly state scope and limitations.

## 17. Post-exercise/test reporting

Reports are formal outputs enabling leadership to understand capability, risks, and needed actions.

### Report contents

1. General info: ID, date, scope, owner.
2. Objectives and success criteria.
3. Method, scenario, and assumptions.
4. Participants and roles.
5. Summary of progression.
6. Outcomes per objective.
7. Measured timings and metrics.
8. Evidence and limitations.
9. Strengths and good practices.
10. Findings, root causes, and impact severity.
11. Residual risks.
12. Corrective actions, owners, and deadlines.
13. Plan or strategy update needs.
14. Decisions and approvals.

### Hotwash

A hotwash is a brief debrief held immediately after the activity where participants share what went well, what was difficult, and what information was missing. Capture feedback before details fade.

### After Action Review (AAR)

AAR analyzes objectives, outcomes, causes, and lessons more deeply. Useful questions:

- What was expected to happen?
- What actually happened?
- Why was there a gap?
- What worked well?
- What must change, who is accountable, and by when?
- How will effectiveness of the change be verified?

### Classifying findings

| Severity | Meaning | Handling |
|---|---|---|
| Critical | Could prevent sustaining or recovering a critical activity | Immediate escalation, priority action, and risk acceptance if not immediately fixable |
| High | Significantly degrades ability to meet targets or creates uncontrolled dependency | Remediation plan with priority deadline |
| Medium | Causes delay or inconsistency, though workarounds exist | Remediate per schedule and track |
| Low | Improvements to documentation, coordination, or efficiency | Add to improvement backlog |

Organizations must apply an approved taxonomy and thresholds rather than relying on facilitator impressions.

## 18. Managing corrective actions and retesting

Every finding must translate into a manageable action.

### Action record fields

- Finding ID and exercise/test ID.
- Gap description.
- Root cause or causal hypothesis.
- Impact and priority.
- Corrective action or compensating control.
- Accountable owner.
- Supporting units.
- Deadline and interim milestones.
- Completion evidence.
- Verifier.
- Retest result.
- Residual risk and acceptance decision.

### Root causes

Do not stop at "staff did not know the procedure." Dig for causes: inadequate training, hard-to-find documentation, unprovisioned access, outdated contacts, complex approval chains, or insufficient resources.

### Retesting

Retests confirm actions resolved the issue. If a finding involved data restoration, run another restore test. If it involved a call tree, retest reachability. If it involved decision authority, run a brief tabletop to validate the revised workflow.

### Closing actions

Close only with evidence meeting criteria and owner confirmation. If an action misses its deadline, assess risk, interim controls, owner, and approval authority.

## 19. Testing human and organizational capabilities

People are central to business continuity. Plans often hinge on specific individuals or teams holding specialized knowledge.

### Call trees

Test reachability of response teams, leaders, on-call staff, and external contacts. Measure response times, contact success rates, and information accuracy.

### Alternate roles

Verify that when key individuals are absent, alternates know their tasks, hold required access, and have necessary documentation.

### Awareness and training

Exercises reveal whether employees know how to report disruptions, reach backup channels, and follow instructions.

### Decision-making capability

Assess whether authorized personnel receive adequate information, grasp impacts, weigh risks, and make timely decisions.

### Sustained work capability

Verify hardware, networks, authentication, collaboration tools, staff support, and capability to operate remotely or from alternate locations.

## 20. Testing suppliers and external dependencies

Critical activities often depend on cloud providers, telecoms, payments, logistics, outsourced staff, or specialist vendors.

### Testing goals

- Do emergency contacts work?
- Do suppliers understand continuity obligations and service levels?
- Do response times align with contracts and needs?
- Do fallback options exist when their service drops?
- Can data be retrieved or migrated?
- Are subprocessors included in recovery plans?
- Are incident updates and service statuses communicated promptly?

### Execution approaches

Require suppliers to join tabletops, provide independent test results, demonstrate restoration, or participate in joint exercises. Verify scope and currency of supplier-provided evidence.

### Reducing dependency

If testing reveals operations cannot continue when a single supplier fails, evaluate alternate options, backup data copies, contract clauses, or reduced dependency.

## 21. Combining continuity exercises with cyber incident exercises

Information security incidents can disrupt operations, forcing the organization simultaneously to investigate, isolate systems, protect data, and sustain services.

### Capabilities to test

- Classifying events and scoping impact.
- Escalating across SOC, incident response, IT, business, and leadership.
- Deciding whether system isolation impairs operations.
- Activating BCP/DRP when outages breach thresholds.
- Using verified standby data or systems.
- Communicating with customers, staff, partners, and authorities per requirements.
- Preserving forensic evidence during recovery.
- Confirming systems are clean and trustworthy before returning to production.

### Example scenario

An order processing system is suspected of compromise. Security proposes isolating a component for investigation, while business needs to keep processing orders. The exercise tests how to balance risk containment against service continuity, who holds decision authority, which data is safe to use, and when to trigger manual fallbacks.

### Distinguishing recovery from returning to service

Technical restoration does not mean a system is safe to serve business operations. Integrity criteria, eradication of compromise vectors, data checks, and sign-off are required before reconnection.

## 22. Program calendar and change management

Programs must update as the organization evolves.

### Events triggering new activities

- Major system or architecture changes.
- Supplier switches or subprocessor changes.
- Changes in locations, facilities, or operating models.
- Key personnel or command structure changes.
- Process, product, or service changes.
- Updates to BIA or risk assessments.
- Real incidents or failed prior tests.
- Changes in regulatory, contractual, or standard requirements.

### Scheduling

Balance activities across the year or cycle, avoiding clustering too many tests simultaneously. Coordinate around release freezes, maintenance windows, peak business seasons, and supplier availability.

### Tracking coverage

Maintain a coverage matrix across critical processes, scenarios, locations, systems, suppliers, and exercise/test formats. Matrices expose capabilities that have never been tested.

### Plan change management

When BCP or DRP undergo major revisions, identify which portions require retesting. Repeating an entire full-scale exercise is not always necessary, yet impacted assumptions and controls must be verified.

## 23. Metrics for measuring program effectiveness

Metrics should capture coverage, execution quality, and improvement outcomes.

| Metric | Meaning |
|---|---|
| Percentage of critical activities exercised/tested within cycle | Measures coverage breadth |
| Percentage of exercises/tests completed as planned | Measures program execution |
| Percentage of objectives met | Measures outcomes against criteria |
| Actual RTO versus target | Measures time recovery capability |
| Actual RPO versus target | Measures data recovery capability |
| Contact success rate | Measures call tree effectiveness |
| Findings by severity | Identifies capability gaps |
| On-time corrective action rate | Measures remediation progress |
| Percentage of actions retested and verified | Measures remediation effectiveness |
| Repeat findings count | Signals unaddressed root causes |
| Percentage of critical suppliers participating or providing evidence | Measures external dependency coverage |
| Plans updated post-exercise/test | Measures conversion of results into improvements |

### Interpreting metrics

A high target-pass rate does not automatically prove strong capability if targets are trivial or scope is narrow. Rising finding counts may simply reflect deeper testing. Analyze trends, scope, and rate of change rather than inspecting isolated numbers.

## 24. Practical example: tabletop for a cloud platform outage

An organization uses a cloud platform to run its customer portal, order processing, and payment synchronization. BIA identifies the customer portal and order processing as priority activities. The organization maintains a fallback interface and limited manual processing procedures.

### Objectives

- Verify who holds authority to activate BCP.
- Test reachability of the cloud provider and payment processor.
- Assess ability to sustain minimum transaction volumes.
- Identify which data requires reconciliation once service recovers.
- Test internal and customer communications.

### Scenario

The controller announces the primary cloud platform is unavailable. Later injects add: the provider has not given an ETA; the backup payment channel works at capped capacity; customer care sees surging inquiries; standby transaction data exhibits sync lag.

### Participants

On-call executive, business owners, IT, information security, customer care, communications, legal, finance, and supplier leads.

### Criteria

- Activation decision made within target time.
- Key contacts receive notifications and acknowledge.
- Minimum transaction continuity method is selected.
- Duplicate or missing data risks are identified.
- Customer messaging is agreed and approved.

### Potential findings

- Unclear who authorizes switching to manual procedures.
- Supplier contact list is outdated.
- No procedure exists to reconcile transactions post-sync.
- Customer care staff lack instructions when CRM is unreachable.

### Actions

Assign owners and deadlines to each issue; update BCP, contact directories, reconciliation procedures, and customer care guides; retest improved capabilities.

## 25. Practical example: data and service restore test

A case management system carries a 4-hour RTO target and a 30-minute RPO target. The organization wants to verify backups can restore into a standby environment.

### Preparation

The system owner selects representative datasets, specifies the recovery point, approves the test window, and prepares an isolated environment. Operations confirms encryption keys, access rights, storage space, and dependencies.

### Execution

The team initiates restoration and logs timestamps, errors, and manual interventions. Once data is available, the team verifies integrity, record counts, relational consistency, and application readability.

### Illustrative results

- Data restoration duration: 2 hours 40 minutes.
- Verification and application readiness duration: 1 hour 50 minutes.
- Total time until business usability: 4 hours 30 minutes.
- Latest restored data point: 18 minutes prior to disruption.

RPO passed, yet RTO failed because verification and app configuration took longer than projected. Reports must state measured milestones clearly rather than merely concluding "backup succeeded."

### Corrective actions

Standardize configuration scripts, automate data integrity checks, add verification guides, and schedule a retest. If RTO still misses, re-evaluate strategy or submit BIA-backed objective revision for approval.

## 26. Common mistakes

**Running tabletops without technical tests.** Discussions do not prove data or systems can recover.

**Testing backups without verifying usability.** Copies may exist yet lack keys, mismatch schemas, or fail integration.

**No measurable objectives.** Outcomes cannot be graded or compared across cycles.

**Choosing overly easy scenarios.** Scenarios fail to stress critical assumptions and dependencies.

**Lacking independent evaluators.** Executors may miss flaws or grade too leniently.

**Skipping safety precautions.** Tests can trigger live outages or affect production data.

**Confusing simulated time with real time.** RTO/RPO outcomes can be misinterpreted.

**Ignoring suppliers.** Organizations assume suppliers will assist without verifying contacts or capacity.

**Omitting limitations.** Results from partial tests get generalized to whole-system capability.

**Failing to convert findings into actions.** Identical weaknesses reappear across cycles.

**Closing actions on promises alone.** Require evidence and retesting where appropriate.

**Leaving plans un-updated.** BCP/DRP retain obsolete contacts or disproven assumptions.

## 27. Checklist for organizing exercises/tests

### Before execution

1. Are objectives linked to BIA, risk assessments, or major changes?
2. Are scope and limitations clear?
3. Does the method fit the capability requiring verification?
4. Are scenarios, assumptions, and injects designed?
5. Are success criteria and measurement milestones predefined?
6. Are controller, evaluator, scribe, and participant roles clear?
7. Have required suppliers and partners confirmed?
8. Are test environments, data, and tools ready?
9. Have risks of the test itself been assessed and approved?
10. Do stop criteria, rollback plans, and dedicated comms exist?

### During execution

11. Are timestamps and decisions logged?
12. Are participants executing within their roles and authorities?
13. Is evidence gathered against criteria?
14. Are unintended impacts and stop conditions monitored?
15. Are simulated conditions clearly separated from real incidents?

### After execution

16. Are results reconciled against each objective?
17. Are RTO, RPO, MBCO, and related thresholds evaluated?
18. Do findings include root causes, severities, and owners?
19. Do actions carry deadlines and completion evidence?
20. Are retests or independent verifications planned where needed?
21. Have needed updates to BCP, DRP, BIA, contracts, or risk records been identified?
22. Has an authorized person reviewed the report?

## Self-check

**Scenario:** An enterprise runs a recovery test for its sales system. The IT team boots the standby server in 90 minutes, beating the 3-hour RTO. However, sales staff cannot log in because authentication accounts were configured only in the primary environment; several recent transactions are missing due to replication lag. The initial report reads "test passed because server booted."

Identify:

- Does the initial conclusion reflect true business recovery capability?
- Which additional criteria should have been verified?
- Which findings relate to system and data dependencies?
- How must technical RTO be distinguished from actual business resumption?
- What should corrective actions and retesting cover?

**Suggested answer:** Server boot does not equal sales service recovery. Authentication, connectivity, data, business functionality, and users' ability to transact must be verified. RTO must measure through activity restoration as defined in BIA, not merely server power-on. Missing transactions must be evaluated against RPO; inspect replication lag, recovery points, and reconciliation workflows. Actions may include configuring standby authentication, checking dependencies, syncing data, updating switchover guides, and end-to-end user testing. Retesting must prove users can log in, data meets RPO, transactions process, and total recovery time meets target.

## Reference guidance

- ISO 22301 — Security and resilience — Business continuity management systems — Requirements.
- ISO 22398 — Societal security — Guidelines for exercises.
- NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems.

When applying standards, verify current editions alongside applicable legal, contractual, and internal requirements.

## Conclusion

Exercises and tests enable organizations to verify continuity and recovery capabilities by practicing people, processes, technology, and external dependencies under controlled conditions. Programs must rest on BIA and risk assessments, set measurable objectives, select appropriate methods, define roles and safety bounds, and collect evidence during execution. Outcomes must be analyzed against actual capability—including RTO, RPO, MBCO, and coordination; findings must turn into actions with owners, deadlines, and verification steps. When a test exposes a gap, it offers an opportunity to strengthen plans and controls before a real disruption hits. A program's value lies in proven capability and cycle-over-cycle improvement, not the sheer count of exercises held.
