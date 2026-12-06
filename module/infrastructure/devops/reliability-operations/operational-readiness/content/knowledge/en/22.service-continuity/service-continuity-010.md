# Maintaining Exercise Schedules and Plan Update Responsibilities

A service continuity plan can be fully approved yet still fail when needed if contact lists are outdated, assigned owners have changed teams, dependencies have shifted, or recovery steps have never been practiced. A plan only reflects the state at the time it was written. Architecture, providers, data, personnel, recovery objectives, and operational procedures continue to change; therefore, exercise schedules and update responsibilities must be managed as regular operational activities.

Within the scope of **DevOps Reliability Operations – Operational Readiness**, teams need to establish a service continuity exercise program with clear schedules, objectives, accountable individuals, and evidence. Every plan must have an owner, a review cadence, update triggers, an approval workflow, and version history. Every exercise must test a specific capability, record results, generate action items, and verify that necessary changes are incorporated back into the plan.

## Distinguishing Continuity, Disaster Recovery, and Incident Response Plans

These plans are related but address different questions:

| Plan Type | Primary Question | Example Contents |
|---|---|---|
| Business Continuity Plan (BCP) | How do essential business operations continue during a disruption? | Workaround processes, service prioritization, backup staffing, alternate locations or working channels |
| Disaster Recovery Plan (DRP) | How are infrastructure, data, and systems restored after a disaster? | Failover, restore, rebuild, replication, RTO/RPO, recovery sequence |
| Incident Response Plan | How are incidents detected, triaged, coordinated, and mitigated? | Incident roles, severity, triage, escalation, containment, communication |
| Crisis Communication Plan | Who communicates what, to whom, and when? | Stakeholders, customers, providers, regulators, approved messaging |
| Service Recovery Runbook | What steps restore a specific service or component? | Commands, preconditions, permissions, validation, rollback, and evidence |

A BCP may define temporary business procedures when systems are unavailable; a DRP guides platform and data recovery; an incident plan coordinates people and decisions while an incident unfolds. Documents must be linked and align on terminology, owners, activation thresholds, and communication channels.

Not every service requires a separate document for each plan type. An integrated document set can be used if boundaries, owners, and processes are clearly defined. What matters is that operators know which plan to open, who has activation authority, and when to transition from routine incident handling to continuity or disaster recovery.

## Establishing a Service Continuity Exercise Program

An exercise program is a recurring schedule of activities to prove the capability to sustain or recover a service. The program must tie to criticality, business impact, dependencies, RTO/RPO, threat models, and known risks.

### Defining Exercise Objectives

Each exercise should test one or more observable objectives, for example:

- On-call can recognize DR activation conditions and page the right incident commander.
- The team can restore the database within approved RTO/RPO.
- Traffic can shift to the standby region without data loss exceeding RPO.
- The business team can continue processing orders using prepared manual procedures.
- Vendor contacts and support cases are opened at the correct priority level.
- Stakeholders receive consistent updates through backup channels.
- A new team can execute the runbook following an ownership transfer.
- Backup restores are verified for both integrity and the application's ability to read the data.

A generic objective like “test the DR plan” is not specific enough. Write success conditions and required evidence before the exercise begins.

### Selecting Scope by Risk

Not every service needs to exercise at the same frequency. Rank based on:

- Criticality and business impact of disruption.
- RTO/RPO and tolerance for downtime/data loss.
- Concentration of dependencies or shared platforms.
- Recovery complexity and number of teams requiring coordination.
- Frequency of changes to architecture, data, providers, and personnel.
- Incidents, near misses, audit findings, and open action items.
- Contractual, regulatory, or internal policy requirements.

Services with short RTOs, critical data, many dependencies, or complex recovery require more frequent and deeper exercises. A less critical application may use walkthroughs or tabletops on a longer cadence if risk-justified and accepted by the owner.

### Exercise Formats

| Format | Execution Method | Capabilities Tested |
|---|---|---|
| Plan review / walkthrough | Owners and executors read and inspect each section of the plan | Completeness, links, contacts, triggers, owners, and consistency |
| Tabletop exercise | Participants discuss a scenario through sequential injects | Decisions, roles, escalation, communication, and trade-offs |
| Simulation | Simulate system states or events without affecting production | Situation analysis, coordination, and option selection |
| Technical recovery test | Execute restore, failover, rebuild, or traffic shift in a controlled environment | Command feasibility and recovery duration |
| Integrated exercise | Multiple teams, business functions, and vendors participate together | End-to-end coordination, dependencies, and handoffs |
| Live failover / resilience test | Shift load or disable a component within an approved scope | Fault tolerance and recovery under near-production conditions |

A tabletop does not prove actual restore time. A technical restore test alone does not prove that business owners, support, and communications can coordinate. The program must combine multiple formats to test people, processes, technology, and providers.

## Defining Periodic and Event-Driven Exercise Schedules

The schedule must show which exercise will take place, participants, scope, objectives, organizer, estimated duration, and safety conditions. Use fixed cycles to ensure nothing is forgotten; use event-driven triggers to re-exercise when risks change.

### Reference Schedule by Criticality

The examples below are starting points only. Final frequency must be tuned to criticality, RTO/RPO, rate of change, and organizational requirements.

| Activity | Critical Service | Important Service | Standard Service |
|---|---|---|---|
| Verify owners, contacts, links, and versions | Monthly | Quarterly | Every 6–12 months |
| Incident/continuity tabletop | Quarterly | Every 6 months | Annually |
| Backup restore test | Per data policy, typically at least quarterly | Per risk and data policy | Per risk and data policy |
| Technical failover or recovery test | Every 6–12 months or after major changes | Annually or per change | Per risk |
| Integrated exercise with business/vendors | Annually | Per dependencies and contracts | As required |
| Review action items and update plans | After every exercise; track monthly | After every exercise; track quarterly | After every exercise; track per risk |

Do not interpret reference intervals as mandatory standards for every industry. An organization may need more frequent exercises due to regulatory, contractual, or impact levels. Conversely, continuous automated checks can replace repetitive manual exercises for certain items.

### Off-Cycle Triggers

Re-evaluate the plan and decide whether an off-cycle exercise is needed when the following occur:

- Changes to architecture, topology, regions, clusters, or cloud platforms.
- Adding, removing, or replacing critical providers.
- Changes to database engines, schemas, replication modes, or backup mechanisms.
- Changes to RTO/RPO, SLOs, business processes, or criticality tiers.
- Ownership transfers, team reorganizations, or on-call roster changes.
- Changes to contacts, escalation paths, support contracts, or emergency channels.
- Major incidents, failed restores, near misses, or failed exercises.
- Changes to security, IAM, encryption, key management, or network boundaries.
- Changes to data, retention, compliance, or geographic requirements.
- Changes to deployment, rollback, or failover procedures.

A trigger does not necessarily require a full-scale exercise. The owner evaluates the scope of change, identifies affected plan sections, and selects an appropriate walkthrough, targeted test, or integrated exercise.

## Building an Exercise Calendar with Owners and Status

A good calendar contains more than dates. Each entry needs at minimum:

- Exercise ID and name.
- In-scope services/business processes.
- Criticality and test objectives.
- Exercise format.
- Scenario or failure mode.
- Planned date, duration, and timezone.
- Exercise owner and facilitator.
- Teams, vendors, and business participants.
- Prerequisites, change windows, and safety constraints.
- Evidence to collect.
- Status: planned, ready, in progress, completed, rescheduled, or cancelled.
- Results, action owners, and re-review date.

### Example Annual Schedule

| Timing | Exercise | Scope | Primary Owner | Required Output |
|---|---|---|---|---|
| January | Review contacts, escalation, and plan versions | All critical services | Service continuity coordinator | Contacts verified, links and owners accurate |
| March | Region-loss tabletop | Orders, identity, platform, business | Incident commander | Failover decisions, stakeholder comms, and business workarounds |
| May | Database restore | Orders data platform | Database owner | Restore evidence, integrity validation, actual RTO/RPO |
| July | Vendor outage tabletop | Payment, support, procurement | Payment service owner | Vendor escalation and fallback business process |
| September | Technical failover | One critical service | Platform/SRE owner | Failover, traffic, data consistency, and rollback evidence |
| November | Integrated continuity exercise | Service, business, support, communications | Continuity coordinator | End-to-end handoffs and action plan |

This is an illustrative schedule. Do not run live failovers or production changes simply because a date on the calendar arrived; they must pass separate risk assessments, change approvals, readiness checks, and safety gates.

## Assigning Program Maintenance and Plan Update Responsibilities

An exercise schedule is only sustainable with clear accountable roles. Do not assign all responsibility to a single coordinator if that coordinator lacks authority to require service owners to update content.

### Key Roles

| Role | Responsibility |
|---|---|
| Service owner | Accountable for the accuracy and operability of the service's plan |
| Business continuity owner | Aligns business operating requirements, process priorities, and workarounds |
| DR/technical recovery owner | Maintains technical restore, failover, rebuild, and validation procedures |
| Exercise coordinator | Maintains the calendar, organizes exercises, tracks participants and evidence |
| Exercise facilitator | Delivers injects, maintains scope, and prevents participants from skipping objectives |
| Evaluator/observer | Observes and records timings, decisions, strengths, and gaps |
| Incident commander | Validates incident command, escalation, and decision-making during exercises |
| Business process owner | Validates alternate processes, data reconciliation, and resumption criteria |
| Security/IAM owner | Verifies emergency permissions, credentials, logging, and security constraints |
| Vendor/service provider owner | Maintains contacts, contracts, support tiers, and participation |
| Document owner/reviewer | Controls versioning, reviews, approvals, and archival |

One person may hold multiple roles in smaller organizations, but conflicts must be avoided: the plan author should not independently evaluate the entire exercise of their own plan when risk requires independent verification.

### Reference RACI Matrix

| Activity | Service Owner | Continuity Coordinator | Recovery/Platform | Business Owner | Security/Vendor |
|---|---|---|---|---|---|
| Define criticality and objectives | A/R | C | C | C | I |
| Build overall exercise schedule | C | A/R | C | C | C |
| Maintain service recovery plan | A | C | R | C | C |
| Maintain business workarounds | C | C | I | A/R | C |
| Organize tabletops | R | A | C | R | C |
| Execute technical recovery tests | A | C | R | I | C |
| Approve production changes for exercises | A (per service) | C | R/C | I | C |
| Record and track actions | A (for service actions) | R (program tracking) | R (per action) | R (per action) | R (per action) |
| Approve plan updates | A (per document) | C | R/C | A (business parts) | A (domain parts) |

The RACI must be tailored to the operating model. For each document, designate one document owner accountable for maintaining the approved version. Domain content may require multiple approvers, but reviews must not stall because everyone assumes someone else is responsible.

## Defining Content That Must Be Maintained in Plans

A continuity plan must contain enough information for executors to act under pressure and incomplete data. The following sections must be reviewed by owners:

### Activation and Decisions

- Event scope and activation conditions.
- Who has authority to declare a major incident, continuity event, or disaster.
- Criteria for transitioning from incident response to DR/BCP.
- Approval levels and fallback handling when decision-makers are unreachable.
- Conditions to halt, roll back, or switch to an alternate plan.

### Recovery Objectives and Priorities

- Business criticality and prioritized processes.
- RTO and RPO approved by business/data owners.
- Maximum tolerable downtime or equivalent disruption threshold if used by the organization.
- Service and dependency recovery order.
- Acceptable degraded mode levels.
- Criteria to confirm data and service recovery.

RTO is the target recovery time; RPO is the maximum acceptable data loss expressed in time. Start and end measurement markers must be defined—for example, RTO measured from when business continuity/disaster is declared until the service meets defined recovery criteria. Do not declare RTO met simply because servers have booted.

### Dependencies and Resources

- Service maps, data flows, network, DNS, identity, and third-party dependencies.
- Regions, zones, accounts, clusters, storage, and recovery environments.
- Backup locations, replication topologies, and key management.
- Resource quotas, capacity, licenses, and access dependencies.
- Shared platforms or components that could become single points of failure.

### Roles, Contacts, and Communication

- Primary/secondary on-call and incident commanders.
- Business owners, support, security, legal, communications, and vendor contacts.
- Primary channels, backup channels, and out-of-band communication methods.
- Messaging for employees, customers, partners, and relevant authorities when applicable.
- Handover procedures between shifts and across teams.

### Execution and Recovery Verification

- Preconditions, permissions, and target contexts.
- Supported commands/tools or workflows.
- Restore/failover sequence and dependency gates.
- Data integrity, reconciliation, and validation.
- Post-recovery security checks.
- Procedures to shift traffic back to primary or exit degraded mode.
- Evidence, logs, and decisions to record.

Do not put secrets, private keys, or tokens in plans. Only reference the secrets manager, principal, owner, and how to obtain valid access.

## Controlled Plan Update Workflow

Plans must be updated via an auditable workflow rather than editing approved versions directly without history.

~~~mermaid
flowchart TD
    A[Trigger: review schedule, change, incident, or exercise] --> B[Assess affected plan sections]
    B --> C[Assign owner and reviewer]
    C --> D[Update content, dependencies, and contacts]
    D --> E[Technical and business review]
    E --> F{Meets requirements?}
    F -- No --> D
    F -- Yes --> G[Approve and version]
    G --> H[Publish and notify plan users]
    H --> I[Exercise changed parts if needed]
    I --> J[Store evidence and next review date]
~~~

### Update Steps

1. **Record trigger:** state the change, incident, exercise finding, audit finding, or periodic review date.
2. **Assess impact:** identify affected services, dependencies, recovery objectives, roles, and document sections.
3. **Assign editor:** the document owner assigns subject matter experts and reviewers.
4. **Update content:** edit the right sections, remove stale details, and verify links, contacts, commands, and resource identifiers.
5. **Cross-review:** service owner, business owner, recovery owner, security, or vendor owner review relevant parts.
6. **Approve:** authorized individuals confirm the content and any remaining exceptions.
7. **Publish:** increment version, record effective date, notify users, and archive the previous version.
8. **Verify:** run a walkthrough or targeted exercise if changes affect recovery steps, contacts, or permissions.
9. **Schedule next cycle:** update the review date and exercise calendar.

### Versioning and Active-Copy Control

Each plan should include:

- Document ID, service, owner, and scope.
- Version and status (draft/approved/retired).
- Creation date, review date, approval date, and effective date.
- Author, reviewers, and approvers.
- Reason for change and change/incident/exercise reference.
- Summary of changes.
- Storage location of the official copy and backup copy accessible when primary systems fail.

On-call engineers must easily identify which version is active. Printed or offline copies may be needed for continuity, but they must carry a snapshot date and a way to verify the latest version when possible. When publishing a new version, revoke or mark old copies to prevent accidental use.

## Linking Exercise Results to Plan Updates

An exercise does not end when the facilitator reads the closing summary. Every finding must be evaluated to determine whether changes are needed in plans, architecture, tooling, training, or the exercise schedule.

Classify findings:

- **Plan defect:** incorrect, missing, unclear content, or broken links.
- **Process gap:** unclear roles, approvals, escalation, or handovers.
- **Technical gap:** restore/failover missed targets, automation failed, or insufficient capacity.
- **People/knowledge gap:** participants unaware of procedures or lacking permissions.
- **Dependency/vendor gap:** provider, platform, or another team did not respond or meet needs.
- **Measurement gap:** missing logs, timestamps, or metrics to determine success.
- **Risk accepted:** issue cannot be resolved immediately but has an owner, compensating controls, and a review deadline.

### Tracking Action Items

Each action needs:

- Finding ID and evidence description.
- Impact/risk severity.
- Concrete remediation action.
- Accountable owner.
- Approver or risk acceptor if applicable.
- Due date and status.
- Dependencies/blockers.
- Completion evidence.
- Post-fix effectiveness verification method.

Do not close an action merely because documentation was edited. If a finding was a failed restore, re-run the restore test and verify data. If a finding was an incorrect contact, run a test page or confirm the contact through the designated channel. If a finding was missing permissions, verify effective permissions using an actual principal.

### Prioritizing Actions by Risk

| Level | Example | Handling |
|---|---|---|
| Critical | Unable to recover data within RPO/RTO, missing owner, or no incident paging channel | Escalate immediately; remediate before accepting readiness if critical impact |
| High | Failover broken, missing recovery permissions, vendor contact unresponsive | Assign owner and short deadline; evaluate go-live conditions |
| Medium | Unclear runbook step or dashboard missing supporting metrics | Schedule action with deadline and verify in the next exercise |
| Low | Formatting errors or minor improvements not affecting execution | Add to backlog with owner |

Classification levels must follow the organization's risk framework. Do not downgrade severity just to achieve better action-closure metrics. If a risk is temporarily accepted, record who accepted it, until when, and what mitigations apply.

## Designing Useful Exercise Scenarios

A good scenario reflects realistic failure modes and forces the team to test decisions rather than merely reading lines from a document.

### Scenario Components

- **Purpose:** capability to test.
- **Scope:** relevant services, regions, business processes, and dependencies.
- **Assumptions:** assumed conditions and exercise boundaries.
- **Scenario narrative:** initiating event and initial impact.
- **Injects:** new information introduced over time.
- **Expected decisions/actions:** decisions or actions to observe.
- **Success criteria:** quantitative/qualitative criteria.
- **Safety boundaries:** actions prohibited during the exercise.
- **Evidence plan:** scribe, timestamps, logs, and artifacts to collect.

### Example Injects for a Region-Loss Tabletop

1. Alerts show the primary region cannot serve requests.
2. Dashboards show part of the queue in an unconfirmed state.
3. A vendor reports a shared dependency is degraded.
4. The primary on-call is unreachable; secondary just took over the shift.
5. The business owner asks whether new orders can still be accepted.
6. During failover, replication lag exceeds the approved RPO.
7. After shifting traffic, some transactions have ambiguous states.

The facilitator observes whether the team halts failover when RPO is unmet, who holds decision authority, how business workarounds are activated, and who owns reconciliation. The goal is not to predict every inject, but to test how the plan supports decisions as conditions evolve.

### Safety in Technical Exercises

Live tests can impact production. Before executing:

- Define blast radius and failure domain.
- Obtain a change record, approvers, and a coordinator.
- Choose timing suited to traffic and dependencies.
- Have preconditions, stop conditions, and rollback/recovery paths.
- Verify backups, replicas, capacity, and permissions.
- Notify relevant teams and identify real incident channels.
- Distinguish exercise signals from real incidents.
- Maintain authority to halt the exercise anytime unexpected impact occurs.
- Verify system state after completion.

Do not deliberately induce destructive failures or real data loss without commensurate safeguards and approvals. Use bounded fault injection, sandboxes, or simulations when live testing is unsafe.

## Measuring Program Effectiveness

Counting the number of exercises held is insufficient. Measure whether the organization can meet recovery objectives and update plans after discovering gaps.

Useful metrics:

- Percentage of critical services with owners and plans reviewed on time.
- Percentage of exercises completed against the approved schedule.
- Scenario coverage across services, dependencies, and failure modes.
- Attendance rate of key participants/owners or designated alternates.
- Percentage of contacts verified as still active.
- Percentage of restore/failover tests meeting RTO/RPO targets.
- Actual RTO/RPO compared against targets and variance.
- Time from trigger to plan update/approval.
- Percentage of critical/high action items completed on time.
- Percentage of closed actions verified for effectiveness.
- Number of repeat findings across multiple exercises.
- Percentage of dependencies/vendors included in scenarios.
- Number of services with coverage gaps or overdue plans.

Do not use a high schedule completion rate to mask exercises that lack objectives or fail to verify recovery. Evaluate coverage, outcome quality, and gap closure together.

## Example: Service Continuity Program for an Order Platform

Assume an order platform consists of `orders-api`, workers, PostgreSQL, a message broker, and a payment provider. The business requires continuing to accept orders during a region outage while limiting data loss and preventing duplicate payment recording.

### Role Assignments

- Orders service owner is accountable for the service plan and SLOs.
- Business process owner defines alternate order-intake processes and processing priorities.
- Database owner maintains backups, replication, and restore procedures.
- Platform/SRE owner maintains failover, networking, and runtime.
- Payment owner coordinates the provider and reconciliation procedures.
- Continuity coordinator maintains the calendar, facilitators, and action register.

### Sample Schedule

| Cadence | Exercise | Objective |
|---|---|---|
| Monthly | Verify contacts, rosters, dashboards, and plan links | Detect stale information |
| Quarterly | Region-loss or payment provider outage tabletop | Test decisions, escalation, and business workarounds |
| Every 6 months | PostgreSQL restore in recovery environment | Measure RTO/RPO and verify data |
| Annually | Integrated failover exercise with business and vendor | Test end-to-end continuity |
| After major change | Targeted exercise for changed component | Verify the plan remains accurate |

### A Finding and How the Plan Was Updated

During a tabletop, the team discovered the payment vendor contact list used an outdated hotline number. The coordinator logged a finding, the payment owner confirmed it, updated support contacts in the plan and vendor register, reviewers verified it, and a contact test was performed via the official channel. The next exercise added a vendor outage inject to test the updated escalation path.

During a restore test, the database recovered in 70 minutes against an RTO target of 60 minutes. The team did not simply edit the number in the plan. The database owner analyzed provisioning time, restore throughput, and validation; the platform team optimized the recovery environment; and then the test was re-run. Only when evidence confirmed the target was met was the action status updated to verified.

## Sample Exercise Schedule and Results Record

A calendar can be managed using YAML or a governance tool. Example:

~~~yaml
continuity_program:
  service: orders-platform
  program_owner: service-continuity-coordinator
  review_cycle: quarterly
  plan:
    document_id: DRP-ORDERS-001
    owner: orders-service-owner
    version: 3.2
    last_reviewed: "2026-11-15"
    next_review_due: "2027-02-15"
  exercises:
    - id: EX-ORDERS-2027-01
      name: Region loss tabletop
      type: tabletop
      planned_date: "2027-03-10"
      owner: orders-service-owner
      facilitator: continuity-coordinator
      participants:
        - orders-oncall
        - platform-sre
        - database-owner
        - business-owner
      objectives:
        - validate_activation_decision
        - validate_business_workaround
        - validate_stakeholder_communications
      status: planned
      evidence_location: continuity/evidence/EX-ORDERS-2027-01
    - id: EX-ORDERS-2027-02
      name: Database restore test
      type: technical_recovery
      planned_date: "2027-05-12"
      owner: database-owner
      status: planned
      success_criteria:
        rto_minutes_max: 60
        rpo_minutes_max: 5
        data_integrity_check: passed
  action_tracking:
    system_of_record: operations-risk-register
    review_owner: continuity-coordinator
~~~

Post-exercise records can be stored as:

~~~yaml
exercise_result:
  exercise_id: EX-ORDERS-2027-02
  executed_at: "2027-05-12T09:00:00+07:00"
  facilitator: continuity-coordinator
  outcome: needs_improvement
  measured:
    actual_rto_minutes: 70
    actual_rpo_minutes: 3
    data_integrity_check: passed
  findings:
    - id: FIND-104
      severity: high
      description: "Restore exceeded approved RTO by 10 minutes"
      action: "Optimize recovery provisioning and repeat restore test"
      owner: database-owner
      due_date: "2027-06-15"
      status: open
  plan_update_required: true
  next_validation: "2027-06-20"
~~~

This is an illustrative structure, not a universal schema for all tools. Field names, statuses, and dates must be standardized in the actual management system. Records must link to source evidence and the action register; do not store sensitive data or credentials in YAML.

## Managing Plan Changes and Exceptions

Some items cannot be updated immediately—for instance, a vendor has not provided a new support channel or a recovery environment awaits budget approval. In those cases:

- Document the unmet item and its impact.
- Assign an owner authorized to resolve it.
- Set a deadline and review milestone.
- Define a workaround or compensating control.
- Record who has authority to accept the risk.
- Time-bound the exception's validity.
- Enter the exception into the ORR and risk register.

Do not change RTO/RPO merely to make exercise results look compliant. Recovery objectives must be approved by business/data owners based on impact. If objectives are infeasible, adjust technical capabilities or formally accept a different risk level with supporting evidence and proper sign-off.

When changing one part of a plan, check the impact on related documents. For example, changing the primary region can affect network runbooks, DNS, certificates, data residency, vendor endpoints, and business communications. Updating one page without reviewing dependencies can create conflicting plans.

## Evidence Required in Operational Readiness Review

Reviewers should verify:

- The catalog of BCP/DRP/incident/recovery plans has clear owners and scopes.
- Each plan has a version, status, last review date, and next review date.
- The exercise schedule is based on criticality, RTO/RPO, dependencies, and risk.
- The schedule includes exercise owners, facilitators, participants, objectives, scenarios, and evidence locations.
- Off-cycle triggers exist when architecture, vendors, ownership, RTO/RPO, or personnel change.
- Service owner, business owner, recovery owner, coordinator, and document approver roles are assigned.
- RACI identifies who is accountable for content and exercise activities.
- Contacts, rosters, vendor channels, and emergency communications have been tested.
- Tabletop, restore, failover, or integrated exercise results have timestamps and evidence.
- Actual RTO/RPO are compared against approved targets.
- Findings have severity, actions, owners, due dates, and verification evidence.
- Plan changes have reviews, approvals, version history, and user notifications.
- The active plan and backup copies are accessible when primary systems fail.
- Critical/high action items have clear escalation and risk acceptance mechanisms.
- Live exercises have change approvals, safety boundaries, stop conditions, and rollback/recovery paths.
- Metrics track coverage, overdue reviews, test success, action closure, and repeat findings.

If an exercise schedule has no owner, a plan lacks a review date, or findings do not lead to updates and re-verification, the organization has not proven its capability to sustain continuity. The ORR must clearly record gaps, affected services, responsible individuals, and conditions that must be completed before handover.

## Common Mistakes

- **Scheduling just for volume:** exercises lack objectives or fail to collect evidence.
- **Using one cadence for all services:** failing to reflect criticality and recovery complexity.
- **Running only tabletop exercises:** not knowing whether restore/failover actually works.
- **Running only technical tests:** overlooking business workarounds, communications, and decision authority.
- **No off-cycle triggers:** plans go stale after major changes.
- **No assigned document owner:** everyone assumes someone else will update it.
- **Owners without reviewers:** errors in the plan go undetected.
- **Not testing contacts:** phone numbers, rosters, or vendor escalations are no longer valid.
- **Closing findings upon editing docs:** failing to prove actual capability improved.
- **Changing RTO/RPO to validate results:** masking the gap between business requirements and recovery capability.
- **Live exercises without safety gates:** a test turns into a real incident.
- **No offline or backup copies:** plans are inaccessible when primary systems fail.
- **Not tracking overdue actions:** the same finding recurs across multiple cycles.
- **Not announcing new versions:** on-call continues using outdated runbooks.

## Sustaining the Service Continuity Program After Go-Live

The service owner is accountable for the service's recoverability; the business owner maintains continuity requirements and workarounds; the recovery/technical owner maintains restore/failover steps; the continuity coordinator manages the calendar, exercise records, and action register; the document owner controls versioning and approvals; SRE/operations organizes technical exercises; security, vendor, and communications owners maintain their respective domain responsibilities.

After each exercise, incident, or major change, explicitly decide which plans need updating, who executes the update, who reviews it, and when it must be re-verified. Periodically review the overall calendar, new services, shared dependencies, contacts, RTO/RPO, and open actions. When owners or teams change, transfer both the responsibility to update plans and to organize upcoming exercises—do not just hand over document files.

Maintaining exercise schedules and plan update responsibilities ensures service continuity plans always reflect current architecture, people, and dependencies. When schedules are risk-based, each exercise has objectives and evidence, each plan has an owner and review cycle, and findings turn into verified actions, the organization has a solid basis to demonstrate service continuity and recovery capabilities in an Operational Readiness Review.
