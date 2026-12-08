# Defining Responsibilities of Development, Testing, Business, and Operations

Product quality is created by multiple roles throughout the development and operations lifecycle. The development team understands source code and technical design; the testing team focuses on verification strategy and evidence; business understands objectives, rules, and user value; operations is responsible for system stability, observability, and recovery. If roles do not align on responsibilities, work is easily dropped or duplicated: requirements go unclarified, defects get bounced back and forth, testing lacks suitable data, incidents lack a coordinator, or release decisions lack an accountable owner.

Defining responsibilities means clarifying who executes, who decides, who needs to be consulted, and who needs to be informed for each quality activity. The goal is not to build rigid boundaries between teams. The goal is for everyone to know their part, understand collaboration points, and hand off work without losing information.

In an effective way of working, quality is a shared responsibility, yet each decision and deliverable still needs a clear owner. Development is responsible for the technical quality of changes; testing is responsible for designing verification and providing evidence; business is responsible for the correctness of objectives and rules; operations is responsible for deployability, monitoring, and recovery. These responsibilities intersect across many activities and must be agreed upon according to the product context.

## 1. Why Define Responsibilities Clearly?

When responsibilities are unclear, problems typically emerge at team boundaries:

- Requirements lack exception conditions, yet no one is responsible for clarifying them.
- Developers assume QA will find every defect, while QA lacks sufficient information about design decisions.
- Testing uncovers a defect, yet no one decides priority or risk acceptance.
- Business confirms a feature using happy-path examples without considering real operational workflows.
- Pipelines fail due to environment issues, yet development and operations have not agreed on who investigates.
- A change is released without guidance for monitoring, rollback, or user support.
- A defect is fixed in code, yet affected data has not been reconciled.
- Post-release follow-up work is not fed back into development and testing backlogs.

These issues do not necessarily stem from individual capability. They are often consequences of processes lacking owners, unclear decision authority, or incomplete handoff information.

### Benefits of Clear Assignment

- Reduces wait time because people know who can make decisions.
- Surfaces ambiguous requirements and unverified risks early.
- Prevents testing from becoming the sole quality gate at the end of the process.
- Improves defect reproducibility and resolution.
- Ensures changes have deployment, observability, and recovery plans.
- Clarifies who accepts risks and release exceptions.
- Helps teams assess capacity, budget, and responsibility gaps.

## 2. Distinguishing Shared Responsibility and Ownership

The saying "quality is everyone's responsibility" emphasizes collaboration, yet it is insufficient for operating the work. If everyone shares responsibility without an owner, a critical task may go undone.

Distinguish among:

- **Shared responsibility:** Every role cares about quality and flags risks they recognize.
- **Execution responsibility:** The person or group directly performing a specific task.
- **Ownership:** The person or group ensuring a deliverable has an owner, is completed, and is maintained.
- **Decision authority:** The role authorized to choose or approve an option.
- **Consultation responsibility:** The role providing expertise or information prior to a decision.
- **Notification responsibility:** The role that needs to know the outcome to coordinate related work.

An activity can have multiple executors but should have one ultimately accountable contact. For example, many people may participate in acceptance testing, yet the product owner or designated business representative is accountable for confirming acceptance criteria and making business decisions.

## 3. Role of the Development Team

The development team is responsible for building and maintaining software in accordance with requirements, architecture, and technical standards. The team's quality responsibility begins during solution clarification and continues through implementation, testing, release, and post-release issue handling.

### Solution Clarification and Design

Developers need to:

- Participate in refinement to clarify requirements and undefined conditions.
- Analyze the impact of changes on components, APIs, data, and dependencies.
- State technical assumptions, limitations, and risks.
- Propose designs that are testable, observable, and recoverable.
- Identify error cases, abnormal states, and behavior when dependencies are unavailable.
- Communicate early with business and testing when rules are unclear.

Do not wait until QA discovers that a requirement cannot be implemented or a design has no way to be verified.

### Building Quality into Source Code

Developers are responsible for:

- Writing readable, structured code that follows conventions.
- Writing and maintaining unit, component, or appropriate tests for the code they own.
- Performing code reviews and examining test assertions.
- Resolving static analysis, security, and code quality issues per team standards.
- Designing appropriate error handling, logging, metrics, and tracing.
- Ensuring changes do not break published contracts.
- Updating technical documentation and migrations when needed.

Having tests does not automatically prove code is correct. Developers must ensure tests verify meaningful behavior, are repeatable, and detect defects that matter.

### Supporting Testing and Defect Investigation

Developers must provide:

- Reproducible builds and configurations.
- Information about changes and areas at risk of regression.
- Data or tools supporting setup of required states.
- Logs, traces, and ways to observe failures.
- Root-cause analysis and verifiable fixes.
- Support for QA in reproducing difficult conditions or dependency failures.

When QA reports a defect, developers must jointly verify conditions and evidence. Do not dismiss a defect merely because it cannot be reproduced on a local machine; examine differences in environment, data, timing, and configuration.

### Post-Release Responsibilities

Developers participate in handling code-related incidents, evaluating fix impact, adding regression tests, and eliminating root causes. When fixing a defect, consider potentially affected flows and components rather than patching only the initial reproduction case.

## 4. Role of the Testing Team

The testing team helps the organization understand current quality by designing appropriate verification activities, exploring risks, and supplying evidence. This responsibility includes questioning requirements, not merely executing test cases.

### Building the Testing Strategy

The testing team needs to:

- Analyze requirements, journeys, architecture, and risks.
- Define scope, objectives, and coverage criteria.
- Select appropriate test levels and techniques.
- Identify data, environments, and dependencies.
- Plan manual, exploratory, and automated testing.
- Define entry, exit, and reporting conditions.
- Clearly state evidence limitations and parts that could not be verified.

The testing strategy must be agreed upon with development, business, and operations. QA cannot unilaterally decide all risks or make business commitments on behalf of the product owner.

### Designing and Executing Tests

The testing team is responsible for:

- Designing risk-based test cases and exploratory charters.
- Preparing or coordinating data preparation.
- Testing functional, integration, system, and relevant quality attributes.
- Verifying happy paths, exceptions, states, and recovery.
- Executing regression testing upon changes.
- Recording results, evidence, conditions, and versions.
- Distinguishing product defects, test bugs, data issues, and environment issues.

The testing team should avoid chasing test counts or pass rates. The goal is to provide strong enough evidence to evaluate risk and make decisions.

### Defect Management and Quality Reporting

QA needs to:

- Report defects clearly with reproduction steps and expected results.
- Attach relevant logs, screenshots, requests, responses, or data.
- Distinguish severity from priority.
- Coordinate fix verification and regression runs.
- Track open defects, blocked tests, and exceptions.
- Report what was tested, what was not tested, and environment limitations.
- Warn when evidence is insufficient for a release decision.

QA can issue quality recommendations and point out risks. Business risk acceptance decisions must belong to an authorized role.

### Maintaining Test Assets

Depending on the organizational model, the testing team may co-own with development:

- Automated test suites and frameworks.
- Fixtures, test data, and documentation.
- Charters, test plans, and coverage matrices.
- Reports, dashboards, and triage workflows.
- Conventions for managing flaky and disabled tests.

Clarify what QA owns versus what belongs to development or platform teams to avoid overlapping responsibilities.

## 5. Role of Business and Product Owners

Business supplies the goals and rules determining what the software must do, why it is needed, and what outcomes deliver user value. The product owner or business representative bridges needs, priorities, and scope decisions.

### Defining Objectives and Requirements

Business needs to:

- Describe the problem, objectives, and expected outcomes.
- Identify target users, roles, and critical journeys.
- Clarify rules, conditions, exceptions, and limits.
- Provide appropriately protected real-world data examples.
- Define priorities and acceptance criteria.
- Participate in answering questions during development and testing.
- Communicate process or policy changes affecting the product.

Requirements must describe verifiable behavior. Phrases such as "fast", "easy to use", "reasonable", or "secure" must be made concrete with suitable criteria, examples, or thresholds.

### Confirming Business Value and Correctness

Business needs to participate in:

- Reviewing prototypes and workflows.
- Confirming calculation and decision rules.
- Evaluating exception cases.
- Performing or coordinating user acceptance testing (UAT).
- Confirming data and reports for business meaning.
- Assessing defect impact on users and operations.
- Proposing bug-fix priorities based on value and risk.

QA can verify that software matches agreed criteria, yet business must confirm whether those criteria reflect real needs and rules.

### Scope Decisions and Risk Acceptance

The product owner is usually responsible for backlog prioritization and confirming feature value. For release decisions, follow the organization's approval mechanism. Business can accept certain experience or workflow limitations, yet cannot unilaterally substitute for specialist approvals on security, privacy, safety, or compliance.

## 6. Role of Operations and SRE

Operations ensures the system can be deployed, monitored, supported, and recovered under real-world conditions. Operations or SRE brings the perspective of reliability, capacity, incidents, and operational cost.

### Preparing Deployability

Operations needs to:

- Maintain pipelines, infrastructure, and deployment configurations.
- Define environment conditions and dependencies.
- Manage secrets, certificates, permissions, and configurations per policy.
- Coordinate migrations and data changes.
- Prepare rollout, rollback, or roll-forward plans.
- Check resources, quotas, and capacity limits.
- Ensure repeatable and controllable deployment processes exist.

### Monitoring and Incident Response

Operations is responsible for or coordinates:

- Defining appropriate SLIs/SLOs and alerts.
- Tracking logs, metrics, traces, and dependency health.
- Triaging incidents and coordinating responses.
- Preserving evidence and information for investigation.
- Executing or coordinating recovery.
- Communicating status and impact to stakeholders.
- Tracking post-incident actions.

Development must support application root-cause analysis; business evaluates user and process impact; testing helps reproduce, verify fixes, and add regression coverage.

### Feeding Operational Feedback into Development

Operations must bring real-world data back into the development loop:

- Recurring errors or alerts.
- Performance bottlenecks.
- User behavior causing abnormal load.
- Error-prone manual procedures.
- Missing metrics or logs.
- Difficulties in deployment, rollback, or recovery.
- Testing gaps that only surface in production environments.

Operations does not merely receive software after development finishes. Operational perspectives must engage early when designing changes affecting reliability.

## 7. Responsibilities Across the Development Lifecycle

Assigning by individual role is only part of the picture. Teams need to know how roles collaborate at each stage.

| Stage | Development | Testing | Business | Operations |
|---|---|---|---|---|
| Discovery | Assess feasibility and technical impact | Raise risks and verification questions | Define objectives, users, and rules | Raise operational and reliability constraints |
| Refinement | Analyze solutions and dependencies | Define scope, data, and test criteria | Clarify requirements and acceptance criteria | Define environment, monitoring, and deployment |
| Design | Design architecture, APIs, and data | Review testability and risks | Confirm workflows and exceptions | Review operability and recoverability |
| Development | Write code, unit tests, and reviews | Prepare tests and early exploration | Answer rule questions | Prepare pipelines and environments |
| Integration | Fix defects and verify contracts | Integration, system, and regression testing | Confirm business results | Support infrastructure, configuration, and observability |
| Acceptance | Fix remaining defects | Coordinate testing and report evidence | Execute UAT and confirm business sign-off | Confirm operational readiness |
| Release | Provide builds and support rollout | Verify test conditions and residual risks | Confirm scope and business decisions | Deploy, monitor, and prepare rollback |
| Post-release | Investigate and fix defects | Retest, run regression, and update tests | Assess impact and user feedback | Monitor, handle incidents, and recover |

This table is a reference framework. A small team may cover multiple columns; a large organization may add security, data, architecture, customer support, or release management.

## 8. Using RACI to Clarify Who Executes and Who Decides

RACI is one way to represent responsibilities:

- **R – Responsible:** Directly performs the work.
- **A – Accountable:** Ultimately accountable for the outcome and decision.
- **C – Consulted:** Consulted before or during execution.
- **I – Informed:** Notified of progress or outcomes.

Every task should have one clear A. There may be multiple Rs, Cs, or Is depending on the activity. Do not assign A to every group or leave a task with no one ultimately accountable.

### Illustrative RACI Matrix

| Activity | Development | Testing | Business | Operations |
|---|---|---|---|---|
| Define business goals and rules | C | C | A/R | I |
| Assess technical feasibility | A/R | C | C | C |
| Define testing strategy | R | A/R | C | C |
| Design and write unit tests | A/R | C | I | I |
| Design system tests | R | A/R | C | C |
| Prepare business data | R | R | A/C depending on data | C |
| Build test environments | C | C | I | A/R |
| Confirm acceptance criteria | C | R | A | I |
| Triage product defects | A/R | R | C | C |
| Assess business impact | C | C | A/R | C |
| Assess operational readiness | R | C | C | A/R |
| Release decision | R | C | A per authority | R/C |
| Coordinate production incidents | R | C | C | A/R |
| Verify fixes and regression | R | A/R | C | C |
| Post-incident improvements | R | R | C | A/R depending on root cause |

In the matrix above, the A role may change according to actual governance mechanisms. For instance, release decisions might belong to a release manager or release board instead of the product owner. Record the organization's actual decision authority accurately.

### When Should RACI Be Used?

RACI is useful when:

- Multiple teams participate in a process.
- Tasks frequently fall through the cracks at boundaries.
- Approval authority needs clarification.
- A process involves multiple handoffs.
- Teams grow or reorganize.

Do not create a matrix for every minor action. Focus on activities carrying risk or cross-team dependencies.

## 9. Clarifying Decision Authority and Boundaries

A common issue is that the person doing the work is not the person authorized to decide. For example, QA may detect a risk yet lack authority to accept business risk; operations may confirm environment readiness yet cannot unilaterally decide that a feature meets user needs.

Distinguish:

- Who has authority to confirm business requirements?
- Who decides technical solutions?
- Who confirms test evidence is sufficient for stated goals?
- Who classifies defect severity?
- Who prioritizes bug fixes?
- Who approves exceptions?
- Who decides to deploy, halt rollout, or roll back?
- Who coordinates incidents and notifies affected users?

### Principles of Authority Assignment

- Business decisions belong to the business owner or an authorized delegate.
- Technical decisions belong to the architecture or component owner within scope.
- Conclusions on test evidence are provided by the testing team, with limitations clearly stated.
- Operational decisions belong to the service owner or designated operations role.
- Security, privacy, safety, and compliance risks require people with corresponding expertise and authority.
- Release decisions follow the agreed release governance process.

Do not use vague consensus to replace an owned decision. If disagreement remains, state clearly who holds final decision authority and the escalation mechanism.

## 10. Collaborating to Clarify Requirements and Acceptance Criteria

Quality begins before code is written. Clear requirements reduce debate and establish a basis for testing.

### Business Provides Context

Business must explain goals, users, rules, and examples. Include exception cases, rejection conditions, permissions, and desired outcomes.

### Development Assesses Feasibility

Developers examine architecture, dependencies, data, security, and impact of the requirement. If a rule admits multiple interpretations, raise questions and outline the consequences of each option.

### Testing Translates Requirements into Evidence

QA identifies test conditions, data, branches, boundary values, and observable criteria. If a requirement cannot be verified, request clarification.

### Operations Assesses Supportability

Operations reviews logs, metrics, permissions, configuration, backups, recovery, load, and support procedures. A requirement may be functionally correct yet hard to operate if there is no way to detect failures or restore state.

### Acceptance Criteria Example

The requirement "users can cancel an order" still lacks key details. The team needs to agree on:

- Which roles are permitted to cancel?
- In which statuses can an order be canceled?
- Is there a time limit?
- If already paid, which refund rules apply?
- When is inventory released?
- If the payment service is unavailable, what status is recorded?
- What notification does the user receive?
- How does the system record history and the actor?

Once answered, developers can design states, QA can build tests, and operations can prepare observability and handling procedures.

## 11. Collaborating in Code Reviews and Technical Changes

Code review does not check only syntax or style. It is a coordination point to evaluate behavior, testability, and operational impact.

### Responsibilities of Developer Reviewers

- Review correctness and clarity of code.
- Check error handling, security, and performance.
- Verify relevant tests are added or updated.
- Assess impact on APIs, schemas, and dependencies.
- Check logging, metrics, and recoverability when needed.

### Responsibilities of QA During Review

QA can examine:

- Is the behavior verifiable?
- Do tests cover critical conditions and branches?
- Is data stable and independent?
- Is there regression risk in related flows?
- Does the change require integration or E2E testing?
- Are there evidence limitations to record?

Not every pull request requires QA approval. Define which high-risk or broad-impact changes require QA participation.

### Responsibilities of Business

Business is consulted when changes affect rules, user experience, or agreed scope. Do not ask business to review every technical detail.

### Responsibilities of Operations

Operations engages when changes affect configuration, infrastructure, permissions, logging, metrics, migrations, rollout, or recoverability. The goal is to spot risks before changes reach target environments.

## 12. Collaborating in Defect Management

A defect must move through a workflow from discovery to verification and closure. Each role contributes different information.

### Discoverer

QA, developers, business, customer support, or operations can all find defects. The discoverer must record evidence and conditions and does not need to determine root cause before reporting.

### Triage

During triage:

- QA describes reproducibility, test scope, and evidence.
- Developers analyze code, dependencies, and technical root cause.
- Business assesses impact on users and rules.
- Operations assesses incident scope, metrics, and environmental impact.
- The product owner or designated role prioritizes and decides the handling direction.

### Fixing and Verification

Developers fix the defect and supply a build or change. QA verifies the defect case, runs regression testing, and evaluates related impacts. Business reconfirms rules if the fix alters behavior. Operations checks deployment or recovery conditions if the defect affects environments or data.

Do not close a defect merely because code was modified. Verification evidence and confirmation that affected data or impacts were handled are required when necessary.

## 13. Collaborating on Test Data and Environment Management

Data and environments often have multiple owners. Without clear assignment, the testing team may wait unnecessarily or modify configurations without knowing side effects.

### Development

- Provides migrations, seeds, or data generation tools.
- Maintains schemas and contracts.
- Ensures the application handles test data according to rules.
- Assists in reproducing special states.

### Testing

- Defines data needed for scenarios.
- Manages fixtures and initial states.
- Checks independence, cleanup, and reproducibility.
- Records data versions and limitations.
- Avoids unauthorized use of sensitive data.

### Business

- Confirms data rules and meaning.
- Supplies appropriately protected business examples.
- Identifies special cases and exceptions.
- Confirms data outputs carry valid business meaning.

### Operations

- Provisions environments, permissions, and configurations.
- Manages secrets, certificates, backups, and recovery.
- Monitors capacity, performance, and dependency health.
- Supports resetting or restoring environments per procedure.

A shared dataset or environment needs a primary owner. Just because any team can use it does not mean any team may modify it arbitrarily.

## 14. Collaborating in Test Automation

Automation requires involvement across multiple roles:

- Business identifies valuable rules and journeys to protect.
- QA designs strategy, scope, data, and assertions.
- Developers build tests at appropriate layers and support testability in code.
- Operations maintains runners, environments, permissions, secrets, and pipeline observability.

### Assignment by Layer

| Layer | Common primary role | Collaboration |
|---|---|---|
| Unit | Developer | QA advises on strategy and risks |
| Component | Developer | QA and component-owning team |
| Contract | Provider/consumer developer | QA, architecture, or integration team |
| Integration | Flow- or component-owning team | QA, operations |
| E2E | QA or product team per org model | Developers, business, operations |
| Performance | Specialist team or SRE | Developers, business |
| Security | Specialist security team | Developers, QA, operations |
| Acceptance | Business/product owner | QA, developers |

This table is a suggestion. Organizations may assign differently, provided tests have owners, data and environments are managed, and results are monitored.

### Responsibilities for Flaky Tests

- QA or test owner records and classifies flaky tests.
- Developers investigate bugs in code, concurrency, timing, or state.
- Operations investigates runners, resources, networking, and environments.
- Business is informed if tests relate to risks or acceptance criteria.
- The test suite owner tracks deadlines for fixing or quarantining.

Do not leave flaky tests disabled indefinitely without an accountable owner.

## 15. Collaborating in Release Decisions

Release decisions must synthesize technical, testing, business, and operational evidence.

### Development Provides

- Change status and open defects.
- Technical impact and dependencies.
- Review, test, and code analysis results.
- Migrations, configurations, and rollback plans.
- Known limitations or risks.

### Testing Provides

- Test scope and results.
- Coverage of functions, flows, and states.
- Open defects by severity.
- Blocked, skipped, or flaky tests.
- Environments and data used.
- Evidence limitations and recommendations.

### Business Provides

- Confirmation of acceptance criteria.
- UAT results.
- Business impact and priorities.
- Permitted user or feature rollout scope.
- Business risks accepted within authority.

### Operations Provides

- Environment and dependency status.
- Deployment and rollback plans.
- Metrics, logs, alerts, and dashboards.
- Capacity, backups, and recovery plans.
- On-call rotation, support contacts, and rollout stop conditions.

### Who Decides?

The organization must designate one role ultimately accountable for the release decision. That role reviews evidence and required specialist approvals. Do not treat QA as the sole party holding the authority or obligation to "permit" a release unless governance explicitly defines it that way.

## 16. Collaborating Post-Release and During Incidents

After deployment, responsibilities shift to monitoring live behavior and responding to issues. This stage tests assumptions under operational conditions.

### During Normal System Operation

- Operations monitors SLIs/SLOs, alerts, and trends.
- Developers handle application errors and improve observability.
- QA reviews feedback and escaped defects, and adds tests.
- Business evaluates user impact and business outcomes.

### During an Incident

- Operations or the incident commander coordinates response per procedure.
- Developers analyze technical root cause and prepare fixes.
- QA assists with reproduction, fix verification, and regression assessment.
- Business determines impact level and user communications.
- The service owner or authorized role decides on feature degradation, halting rollout, or recovery.

Incident coordination roles must be defined beforehand. Do not assume whoever discovered the defect is responsible for coordinating the entire incident.

### Post-Incident

Teams jointly participate in a blameless review:

- Identify root causes and contributing conditions.
- Evaluate why testing or monitoring did not detect it earlier.
- Identify affected data and users.
- Add regression tests and alerts.
- Improve deployment or recovery procedures.
- Assign owners and deadlines for each action item.

## 17. Handoff Workflows Between Roles

Handoffs are more than sending a notification. Recipients need sufficient information to continue work and know which conditions have already been verified.

### Business to Development and Testing

Must include goals, rules, acceptance criteria, examples, exceptions, priorities, and contacts for clarification. Unclear points must be documented rather than assumed.

### Development to Testing

Must include version, change scope, deployment instructions, migrations, configurations, data, dependencies, known risks, and observability methods. Builds must be identifiable and reproducible.

### Testing to Release Decision

Must include results, evidence, open defects, unexecuted tests, environment limitations, recommendations, and unverified risks.

### Development to Operations

Must include deployment instructions, configurations, secrets, resources, migrations, dashboards, alerts, runbooks, rollback procedures, and support contacts.

### Operations Back to Development and Testing

Must include timestamps, impact scope, logs, traces, metrics, versions, actions taken, potentially affected data, and reproduction conditions.

Every handoff should record sender, recipient, timestamp, content, and receipt confirmation when risk is sufficiently high.

## 18. Comprehensive Example: Developing an Order Cancellation Feature

Suppose a product adds the ability to cancel an order after payment but before handover to shipping.

### Business

- Defines who may cancel and within what time window.
- Specifies full or partial refund rules.
- Defines handling of promo codes and reward points.
- Specifies notifications and transaction history.
- Confirms acceptance criteria and exception cases.

### Development

- Designs state transitions and concurrency controls.
- Ensures cancellation requests are not processed twice.
- Integrates with payment and inventory services.
- Writes unit tests for cancellation and refund rules.
- Adds logs, metrics, and dependency error handling.
- Provides migrations or configurations if needed.

### Testing

- Tests orders in various states.
- Tests permissions and time limits.
- Tests duplicate or delayed refund webhooks.
- Tests two concurrent cancellation requests.
- Checks data and transaction history.
- Executes E2E and UAT per agreed criteria.
- Reports defects and evidence gaps.

### Operations

- Prepares environments and payment sandboxes.
- Verifies secrets, quotas, and webhook endpoints.
- Sets up metrics for cancellation rate, failed refunds, and pending transactions.
- Prepares alerts, runbooks, and reconciliation procedures.
- Confirms rollback or kill switch in case of failure.

### Release Decision

The competent authority reviews test results, UAT, defect status, reconciliation capability, and recovery plans. If duplicate refund webhooks are not yet controlled, the team may decide not to enable the feature or to limit scope under the approval process. QA does not accept financial risk on behalf of business.

## 19. Example: Handling a Post-Release Defect

Suppose after deployment, operations detects a spike in failed order-creation requests.

1. Operations confirms the alert, identifies start time, and determines blast radius.
2. Developers check logs, traces, and recent changes to find root cause.
3. QA reproduces in an equivalent environment and verifies the order-creation flow and error branches.
4. Business assesses affected users and transactions, determining needed communications.
5. The authorized role decides to roll back, disable a feature flag, or switch to a safe fallback.
6. Developers fix the defect; QA verifies the fix and runs regression.
7. Operations deploys, monitors metrics, and confirms system stability.
8. Teams jointly review the incident and assign preventive actions.

This example shows an incident does not belong to a single team. Each team has distinct responsibilities and must coordinate through one coordinating contact.

## 20. Resolving Disagreements and Escalating Decisions

Disagreements can occur when roles assess impact differently. QA may consider evidence insufficient; business wants to release on schedule; development believes the defect is unlikely to occur; operations worries about recoverability.

How to handle:

1. Describe the decision to be made and the deadline.
2. Gather evidence, assumptions, and unknowns.
3. Separate facts from opinions.
4. Identify impact and residual risks.
5. State options, costs, and consequences.
6. Identify who holds decision authority.
7. Record the decision, rationale, and conditions for re-evaluation.

Do not prolong debates without clarifying who holds decision authority. If the risk falls under security, safety, or compliance, escalate to the corresponding specialist role rather than settling by an informal vote.

## 21. Establishing Working Agreements Between Teams

A working agreement is a shared operational agreement on how teams collaborate. It should be short, clear, and revisable when teams change.

Items to agree upon:

- Who owns requirements and acceptance criteria.
- Who reviews technical changes and tests.
- Who prepares data and environments.
- How builds are handed off to QA.
- How defects are reported and expected response times.
- Who classifies severity and who prioritizes.
- Who decides exceptions and releases.
- How environment changes are communicated.
- Who coordinates incidents.
- How fixes are verified and defects closed.
- How documentation, tests, and runbooks are updated.
- How absences of owners are handled.

Agreements should fit team size and cadence. Do not create heavyweight procedures for a small team if direct conversation and ticket details suffice.

## 22. Tracking Collaboration Effectiveness and Responsibility Gaps

Several metrics can help surface collaboration issues:

- Time from defect discovery to assigned handling owner.
- Number of defects bounced between teams.
- Number of requirements needing clarification after development begins.
- Percentage of tests blocked by missing data or environments.
- Wait time for business responses.
- Number of released changes lacking operational guidance.
- Number of incidents lacking a clear coordinating contact.
- Percentage of post-incident actions completed on time.
- Number of release exceptions lacking an expiration date or owner.

Do not use these metrics to evaluate individuals mechanically. They are useful for locating bottlenecks in processes, capability, and role assignment.

### Periodic Review

In retrospectives or quality reviews, ask:

- Was any work dropped because ownership was unclear?
- Did any decision wait on the wrong person?
- Did any handoff lack required information?
- Is any team carrying too much work outside its responsibilities?
- Are any responsibilities duplicated without adding value?
- Does any decision authority need clarification?
- Do RACI matrices or working agreements need updating?

## 23. Common Mistakes

- **Assuming quality is QA's responsibility:** Developers, business, and operations may neglect their own contributions.
- **Assuming shared responsibility means no owner is needed:** Work easily falls through the cracks.
- **Giving QA business decision authority:** QA provides evidence but does not replace the product owner.
- **Handing all automated tests to a dedicated team:** The development team loses ownership of its code quality.
- **Letting developers decide all risks unilaterally:** User, business, and operational perspectives may be missed.
- **Bringing operations in only at project end:** Monitoring, configuration, and recovery needs are discovered too late.
- **Making RACI overly detailed:** The matrix becomes a burden and goes stale quickly.
- **Having multiple As for one task:** Unclear who holds ultimate accountability.
- **Having no backups:** Work stalls when an owner is absent.
- **Verbal-only handoffs:** Information and decisions leave no trace.
- **Not updating responsibilities after org changes:** Documentation ceases to reflect reality.
- **Judging collaboration by ticket counts:** Quantity does not reflect communication quality or evidence value.

## 24. Responsibility Definition Template for an Activity

~~~text
ACTIVITY NAME:
OBJECTIVE:
SCOPE:
REQUIRED DELIVERABLE:

EXECUTOR / TEAM (R):
ACCOUNTABLE PARTY (A):
CONSULTED PARTIES (C):
INFORMED PARTIES (I):

DECISION AUTHORITY:
ENTRY CRITERIA:
EXIT CRITERIA:
HANDOFF INFORMATION:
DEPENDENCIES:
BACKUP:
ESCALATION MECHANISM:
EVIDENCE LOCATION:
REVIEW DATE:
~~~

## 25. Working Agreement Template Across Development, Testing, Business, and Operations

~~~text
COLLABORATION OBJECTIVE:
PRODUCT / TEAM SCOPE:

1. REQUIREMENTS AND BUSINESS
- Requirement owner:
- Rule confirmer:
- Handling unclear points:

2. DEVELOPMENT
- Code owner:
- Review rules:
- Code-level testing:
- Handoff information:

3. TESTING
- Strategy owner:
- Scope and criteria:
- Defect reporting process:
- Reporting and evidence limitations:

4. OPERATIONS
- Environment owner:
- Deployment and rollback:
- Monitoring and alerting:
- Incident coordination:

5. DECISIONS
- Defect prioritizer:
- Risk acceptor:
- Release decision maker:
- Specialist roles requiring approval:

6. HANDOFFS
- Builds and versions:
- Data and environments:
- Evidence:
- Documentation and runbooks:

7. REVIEW
- Review cadence:
- Tracked metrics:
- How the agreement is updated:
~~~

Templates should be adapted to actual practice. A good agreement is clear enough for newcomers to know whom to contact and flexible enough for teams to collaborate when situations fall outside standard procedures.

## Conclusion

Development, testing, business, and operations hold distinct responsibilities linked toward a shared quality goal. Development builds and maintains software; testing designs verification and provides evidence; business defines value, rules, and acceptance criteria; operations ensures deployment, monitoring, and recovery. Each team must own its part while engaging at agreed collaboration and handoff points.

RACI, clear decision authority, working agreements, and handoff evidence reduce responsibility gaps. When roles participate together from requirement clarification through post-release, defects are caught and resolved earlier, risk decisions are better grounded, and the product can be sustained under real operational conditions.
