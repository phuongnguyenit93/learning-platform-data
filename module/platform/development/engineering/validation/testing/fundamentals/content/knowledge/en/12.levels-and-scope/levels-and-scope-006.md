# Acceptance Testing from Stakeholders' Perspectives

> **Chapter:** Levels and Scope  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating coverage by risk.

## 1. What Questions Does Acceptance Testing Answer?

A company deploys a new cinema ticket booking system. Developers completed unit tests; QA ran integration and system tests; APIs return per contract. However, when box-office staff try the real workflow, they uncover an issue: customers can hold seats without realizing the tickets are unpaid; when payment is interrupted, staff do not know which orders need reconciliation; operations has no way to look up stuck transactions.

A system can satisfy many technical requirements yet still not be ready for use. The questions to answer now are not just "did the tests pass?" but:

- Can intended users complete their tasks?
- Are business workflows properly supported under real operating conditions?
- Do customers or product owners receive the committed outcomes?
- Can operations monitor, support, and recover when incidents occur?
- Are applicable contractual, policy, or regulatory obligations met?
- Is existing evidence sufficient for authorized parties to accept the product or decide on deployment?

**Acceptance testing** is the activity of evaluating a system/solution against acceptance criteria, needs, intended use, and relevant conditions to support an acceptance decision. It is typically performed from the perspective of customers, users, business, operations, or other authorized parties.

Acceptance testing is a test level in many classification models, though its scope and participants vary by project. It does not necessarily happen only once at the end of a project; evaluating prototypes, increments, or pilots can also yield early acceptance evidence.

### Learning Objectives

After this lesson, learners can:

- Explain the purpose and scope of acceptance testing.
- Distinguish acceptance testing from system testing, verification, and validation.
- Identify different stakeholders and acceptance perspectives.
- Translate each party's needs into evaluable criteria, scenarios, and evidence.
- Prepare participants, data, environments, and execution procedures for UAT/acceptance.
- Record findings, defects, exceptions, and residual risks.
- Synthesize evidence to recommend acceptance, conditional acceptance, fixes, or rejection.

## 2. Acceptance Testing Is a Test Level, Not Just a Demo

A demo shows the product can run through a prepared flow. A structured UAT session must verify agreed tasks and criteria, involve suitable participants, representative data, evidence, and defect/finding handling.

| Activity | Primary Objective | Question |
|---|---|---|
| Demo | Showcase product capabilities or progress. | "Can you see the feature working?" |
| System testing | Evaluate the integrated system against system requirements. | "Does the system meet specifications within test scope?" |
| Acceptance testing | Evaluate the solution against acceptance criteria and intended use. | "Does the solution meet users' needs and acceptance conditions?" |
| Operational acceptance | Evaluate operability, support, monitoring, and recovery. | "Can operations deploy, monitor, and handle incidents?" |
| Validation | Confirm the product fits real needs and usage context. | "Are we building the right solution?" |

An acceptance test can reuse automated system test cases if the criteria and accepting authorities match. However, simply relabeling a system test suite as UAT does not make it reflect the user perspective.

### 2.1. When Can Acceptance Testing Begin?

It can begin at multiple stages:

- **Early:** reviewing needs, prototypes, workflows, and criteria before code is complete.
- **By increment:** accepting a subset of features or a workflow slice after each iteration.
- **Pre-release:** running UAT, business process checks, and operational acceptance on representative builds.
- **Limited pilot/rollout:** evaluating the solution in a near-real environment under controlled scope and conditions.
- **Post-deployment:** confirming operational criteria, usage outcomes, and support obligations under live conditions.

Not all forms of acceptance replace one another. Prototypes can validate flow understanding without proving real transactions record accurately; UAT on staging can evaluate business flows without proving production operational readiness.

## 3. Stakeholders View the Product Through Different Criteria

A product typically has multiple user or impacted groups. Each group holds distinct goals, authority, risks, and evidence needs.

### 3.1. Typical Perspectives

| Stakeholder | What They Care About | Example Acceptance Questions |
|---|---|---|
| **Customer / Product Owner** | Deliverables, scope, value, and commitments. | Does the system deliver ordered features and satisfy acceptance criteria? |
| **End Users** | Task completion, clarity, efficiency, and accessibility. | Can I find a seat, pay, and receive a ticket without assistance? |
| **Business** | Processes, policies, exceptions, and business accuracy. | Do refunds, ticket exchanges, and reconciliation follow policy? |
| **Operations / SRE / IT** | Deployment, monitoring, backups, recovery, operational security. | Are alerts triggered for stuck payments and are recovery steps documented? |
| **Customer Support** | Lookup, explanation, and request resolution. | Can staff find orders by transaction ID and explain status to customers? |
| **Security / Data Protection** | Access rights, personal data, logs, and incident response. | Can users see others' data? Do logs expose sensitive details? |
| **Finance / Reconciliation** | Collections, refunds, fees, invoices, and consistency. | Do order totals match payment transactions and reconciliation reports? |
| **Legal / Compliance** | Contractual obligations, regulations, and record retention. | Is there sufficient evidence of consent, notices, and retention per applicable rules? |
| **Integration Partners** | API contracts, events, data, and coordination procedures. | Does the system send right messages, handle retries, and report errors as agreed? |

Not every project requires all roles. The team must identify who actually uses the system, owns processes, bears risks, or holds approval authority.

### 3.2. Participants and Decision-Makers Are Not Always the Same

- End users can execute tasks and give feedback.
- Product owners can manage criteria and priorities.
- Business representatives can validate processes.
- QA can design tests, facilitate, and assess evidence.
- Authorized sign-off or risk-acceptance signatories may be customers, product owners, or delegates.

Do not assume a tester has authority to accept business risk. Roles, decision rights, and sign-off processes must be agreed upfront.

## 4. Common Forms of Acceptance Testing

Naming depends on industry, contracts, and organization. Common forms include:

| Form | Perspective | Focus | Example |
|---|---|---|---|
| **User Acceptance Testing (UAT)** | Users/business | Usage tasks and workflows. | Cinema staff perform booking, exchanging, and canceling tickets. |
| **Business Acceptance Testing (BAT)** | Process owners/business units | Business rules, outcomes, and policies. | Revenue reconciliation, applying promos, refunds. |
| **Operational Acceptance Testing (OAT)** | Operations/IT/SRE | Deployability, monitoring, support, and recovery. | Testing alerts, backup/restore, rollbacks, and runbooks. |
| **Contractual Acceptance** | Customer/vendor | Committed clauses and deliverables. | Checking scope, SLAs, or handover documentation. |
| **Regulatory/Compliance Acceptance** | Compliance/authorities | Applicable regulatory obligations. | Checking audit trails, access controls, and records per policy. |
| **Alpha testing** | Internal users/teams in controlled environments | Early feedback before external rollout. | Internal staff trial a near-complete build. |
| **Beta testing** | Selected external user groups | Behavior in real-world context and usage feedback. | Invited customers trial the app before general release. |

Alpha/beta are usually pre-release testing arrangements; they do not replace contractual, security, or operational checks. Nor is UAT by default the sole usability evaluation.

### 4.1. Distinguishing UAT, BAT, and OAT on the Same Feature

Feature: customers book tickets, pay, receive tickets, and staff can assist when transactions are interrupted.

- **UAT:** customers or staff execute ticket-buying tasks; verify status clarity and workflow completion.
- **BAT:** business validates pricing rules, seat holds, cancellations, refunds, and reconciliation.
- **OAT:** operations validates logs, alerts, access control, backups, runbooks, and recoverability.
- **Contractual acceptance:** customer verifies deliverables and signed acceptance terms.
- **Compliance acceptance:** compliance officers review evidence and procedures against applicable requirements.

One test may supply evidence for multiple forms, but criteria and acceptors for each conclusion must be clearly noted.

## 5. From Stakeholder Needs to Acceptance Criteria

Do not start with a generic list of test cases. Determine **who needs what, in what context, what counts as passing, and who confirms**.

### 5.1. Conversion Pattern

1. Identify stakeholders and their tasks/workflows.
2. Record desired needs or outcomes.
3. Identify risks if needs go unmet.
4. Write observable acceptance criteria.
5. Select normal, exception, and boundary scenarios.
6. Specify test data, environment, and oracles.
7. Designate participants, observers, and decision-makers.

### 5.2. Example Criteria for a Ticketing System

| Stakeholder | Need | Illustrative Acceptance Criteria | Evidence |
|---|---|---|---|
| Ticket buyer | Know whether seat is held or purchased. | Hold status and payment status display distinctly, with next step. | Task observation, feedback, and UI tests. |
| Box-office staff | Find and assist stuck orders. | Authorized staff can look up by order/transaction ID and view role-appropriate status. | Support scenario, API/UI, audit log. |
| Business | Prevent double-selling seats. | One seat never has two valid holds or two issued tickets violating policy. | Integration/system tests and data reconciliation. |
| Finance | Reconcile funds. | Order amounts, payment references, and transaction reports match approved rules. | Reconciliation report and sandbox/representative data. |
| Operations | Detect stuck transactions. | Alert triggers when status exceeds defined time threshold; runbook specifies check steps. | Incident drill, metrics, alerts, and runbook. |
| Security | Protect customer data. | Staff view only role-permitted fields; lookup actions have audit trails. | Role matrix, negative tests, and audit logs. |

Criteria in the table are examples. Time thresholds, data fields, permissions, and financial rules must be approved by business owners.

### 5.3. Criteria Must Be Evaluable

Avoid vague statements:
- "User-friendly interface."
- "Fast payment."
- "Stable system."
- "Staff can provide good support."

Clarify into:
- Which tasks do users perform, on which devices, without assistance?
- At which endpoints, load levels, and percentiles is response time measured?
- Which incidents must be detected, within how long, and via which alerts?
- Which support steps can staff execute with which roles and audit evidence?

Do not invent thresholds on behalf of requirement owners. If undecided, log open questions and who must clarify them.

## 6. How Acceptance Testing Differs from System Testing and Validation

These activities can overlap yet answer distinct questions.

| Aspect | System Testing | Acceptance Testing | Validation |
|---|---|---|---|
| Question | Does the system meet system requirements? | Does the solution meet user/customer acceptance criteria? | Does the product fit real needs and intended use? |
| Focus | Integrated behavior and quality attributes. | Acceptance conditions, workflows, and stakeholder outcomes. | Value, suitability, and effectiveness in context. |
| Participants | QA, engineers, test specialists. | Users, business, customers, operations, or authorized parties. | Users/customers, product, business, and research teams. |
| Evidence | Test results, logs, metrics, traces, defects. | UAT/BAT/OAT results, sign-off records, checklists, exceptions. | Observations, interviews, task outcomes, usage data. |
| Conclusion | Meets/fails system requirements within test scope. | Accepted, conditionally accepted, or rejected per process. | Solution fits/does not fit researched needs within evidence scope. |

**Verification** can occur in both system and acceptance testing: parties compare behavior against approved criteria. **Validation** is often a key goal of acceptance testing, yet a UAT session merely ticking off a contractual checklist without observing real user context may lack sufficient validation evidence.

## 7. Preparing a UAT/Acceptance Plan

An acceptance test plan should be concise while answering who, what is checked, where, when, how, and who decides.

### 7.1. Plan Components

| Component | Content |
|---|---|
| Objectives | Which acceptance decision needs support? |
| Scope | Features, workflows, roles, versions, and exclusions. |
| Stakeholders | Representative users, business, customers, operations, compliance. |
| Criteria | Acceptance criteria, clauses, rules, and thresholds. |
| Scenarios | Tasks, main flows, exceptions, permissions, and risk scenarios. |
| Environment | UAT/staging/pilot, dependencies, configs, and differences from production. |
| Data | Accounts, roles, fixtures, states, simulated data, and reset methods. |
| Schedule & resources | Test sessions, facilitators, observers, technical support. |
| Evidence | Test results, notes, protected screenshots/logs, records, and defects. |
| Decision | Decision authority, pass conditions, exceptions, and sign-off process. |

### 7.2. Entry Criteria

Example UAT entry conditions:
- Clearly versioned build having passed mandatory technical checks.
- Required test environment and dependencies ready.
- Acceptance criteria agreed by business/owners.
- Accounts and representative data prepared.
- Scenarios and tasks understood by participants.
- Mechanisms in place to log findings, defects, and decisions.

Not every project must wait for all system tests to finish before starting acceptance. Representative flows can be trialed early, provided remaining technical limits are explicitly noted.

### 7.3. Exit Criteria

Example:
- Key acceptance criteria have results or approved exceptions.
- Zero blocking defects without handling decisions.
- Findings triaged with owners and deadlines.
- Authorized decision-makers reviewed evidence and residual risks.
- Necessary handover, support, and operational docs ready.
- UAT/OAT/BAT results recorded and signed off per process.

Exit criteria do not mean "100% tests must pass." Exceptions may be accepted, provided impacts and conditions are transparent.

## 8. Selecting Participants and Organizing Acceptance Sessions

### 8.1. Choosing Representative Participants

Participants should represent:
- Actual user roles.
- Key workflows and tasks.
- Varying experience levels where relevant.
- Suitable devices, environments, and accessibility requirements.
- Business and operational owners.

Do not pick only development team members because they already know the UI, terminology, and how the system behaves. For usability, small test groups can uncover qualitative issues; do not generalize success rates to the entire user base if the sample is unrepresentative.

### 8.2. Session Roles

- **Facilitator:** explains tasks, manages time, avoids hinting answers.
- **Participant:** executes tasks in their realistic role.
- **Observer:** records behaviors, timings, difficulties, and evidence.
- **Subject matter expert:** explains business rules when needed without biasing outcomes.
- **Recorder:** compiles findings, defects, and decisions.
- **Decision owner:** reviews evidence and makes decisions per authority.

One person can hold multiple roles, yet observers must avoid leading participants toward desired answers.

### 8.3. Facilitating a UAT Session

1. Introduce objectives, scope, data, and safety rules.
2. Confirm roles and initial state.
3. Assign tasks in natural language without reading step-by-step clicks if evaluating usability.
4. Observe execution, record evidence and emerging questions.
5. Check outcomes against acceptance criteria and expected results.
6. Log findings, classify severity, link defects where applicable.
7. Ask participants about confusing points after task completion.
8. Summarize outcomes, limitations, and action items.
9. Let authorized owners decide on acceptance or further work.

### 8.4. Avoid Leading Participants

Do not ask: "Do you see the payment button on the right?" when the goal is to check button discoverability.

Instead instruct: "Please complete buying a ticket for this showtime." Then observe:
- Which button do they look for?
- How do they interpret the status?
- Do they independently know the next step?
- Do they need assistance?
- Do they explain the final outcome accurately?

Record both behaviors and context. Never blame users when UI, workflows, or information are unclear.

## 9. Designing Acceptance Test Scenarios

An acceptance test scenario typically describes:
- Participant role.
- Goal/task.
- Preconditions and data.
- Situations to try.
- Outcomes or evaluation criteria.
- Evidence to collect.
- Stopping conditions and error handling.

### 9.1. Ticket Purchase UAT Scenario Example

~~~gherkin
Feature: Customer purchases ticket and receives confirmation

  Scenario: Customer holds seat and completes payment
    Given customer H1 is logged in
    And the showtime has seat A12 available
    When the customer selects seat A12 and holds it
    Then the system clearly shows the seat is held and the hold deadline

    When the customer completes a valid payment
    Then the order has a payment succeeded status
    And the ticket is issued per rules
    And the customer can look up the ticket in their account

  Scenario: Payment is interrupted
    Given customer H1 has a valid hold
    When the connection drops after submitting payment
    Then the customer can check the transaction status
    And the UI discourages actions that risk duplicate charges
~~~

This is an illustrative example. Error codes, deadlines, statuses, and payment rules must follow approved specifications.

### 9.2. Scenarios by Stakeholder

| Stakeholder | Task | Evaluation Criteria |
|---|---|---|
| Ticket buyer | Select seat, hold, pay, and find ticket. | Understands status, completes task, no transaction confusion. |
| Box-office staff | Look up orders, assist customers when payment hangs. | Finds right transaction, views only allowed data, follows support workflow. |
| Finance | Reconcile orders against payment references and refunds. | Amounts, statuses, and reports match rules. |
| Operations | Deploy new build, monitor alerts, and recover. | Runbook is clear, alerts fire, rollback/restore tested. |
| Security | Verify permissions and logs. | No unauthorized access; audit trail suffices for investigation. |

Do not force every stakeholder to run the same scenario. A ticket buyer cannot replace a finance specialist verifying reconciliation; an operations engineer cannot represent all users on clarity.

## 10. Preparing Acceptance Data and Environments

### 10.1. Data

Prepare data suited to roles and scenarios:
- Accounts for customers, box-office staff, managers, finance, and operations.
- Showtimes with available, held, sold, and expired seats.
- Orders with succeeded, failed, pending, and reconciliation-needed payments.
- Valid, expired, and ineligible promo codes.
- Historical data and representative transactions for reporting.
- Simulated data for timeouts, retries, and duplicate callbacks.

Prefer synthetic data or data protected per policy. Do not use real personal/card data in UAT without documented basis and approved controls.

### 10.2. Environment

Specify:
- Build/version, configs, and feature flags.
- Database/schema version and migration status.
- Payment sandbox, email/SMS providers, queues, and external services.
- Accounts/roles and access permissions.
- Differences from production in load, data, network, security, and configs.
- Data reset and environment recovery procedures.

A UAT environment need not match production completely, yet differences that could affect conclusions must be stated. For instance, a sandbox may simulate successful payments without fully simulating real-partner reconciliation or latency.

### 10.3. Pre-Session Smoke Test

Before inviting stakeholders:
- Login works with test accounts.
- Initial data states are accurate.
- Core flows run at a minimum viable level.
- Necessary integrations are ready or have agreed simulations.
- Logging and evidence-capture tools work.
- Support staff are available if the session hits blockers.

If the environment is broken, pause or reschedule the session rather than recording environment outages as product failures.

## 11. Evaluating Results: Pass, Fail, Blocked, and Findings

Acceptance testing also requires clear result statuses.

| Status | Meaning | Example |
|---|---|---|
| **Pass** | Criterion tested and evidence meets expected result. | Customer completes task; order and ticket match. |
| **Fail** | Actual fails to meet criterion. | Order paid yet no ticket issued. |
| **Blocked** | Cannot conclude due to environment, data, or dependency. | Payment sandbox is down. |
| **Not run** | Not yet executed. | Refund scenario hasn't run yet. |
| **Finding/Observation** | Discovery or feedback needing analysis; may not be a defect yet. | User misunderstands "Seat Held" label. |
| **Accepted exception** | Exception/risk accepted by authorized party under defined conditions. | Rarely used report unfinished yet has approved workaround. |

A usability finding is not always a technical defect. However, it may indicate flawed criteria or requirements needing adjustment. Conversely, a failing technical test can block acceptance even if participants didn't notice it in a demo.

### 11.1. Distinguishing Severity and Priority

- **Severity:** consequence if the issue occurs.
- **Priority:** urgency to fix in project context.
- **Acceptance impact:** which criteria/obligations are affected and who must decide.

For example, inability to look up a transaction after timeout may carry high severity due to double-charge or wrong-support risk, and high priority pre-release. A minor layout flaw on a rare screen may have low severity yet higher priority if it impairs accessibility or violates a contract term.

### 11.2. Recording Findings Actionably

A finding should include:
- ID, timestamp, build, and environment.
- Stakeholder/role and task.
- Related criterion or objective.
- Preconditions and reproduction steps (if applicable).
- Expected and actual or observed behavior.
- Evidence: sanitized logs, screenshots, traces, notes, or metrics.
- Impact and severity.
- Classification: defect, unclear requirement, usability finding, change request, environment, or exception.
- Owner, action, and re-evaluation date.

## 12. From UAT Results to Acceptance Decisions

Finishing a test session does not automatically mean the product is accepted. Compile results and present them to authorized decision-makers.

### 12.1. Common Decision Types

| Decision | When Appropriate | Conditions to Record |
|---|---|---|
| **Accepted** | Key criteria passed and evidence suffices within scope. | Scope, build, criteria, and approver. |
| **Accepted with conditions** | Controlled exceptions/risks are accepted. | Exceptions, impact, mitigations, owners, and due dates. |
| **Rejected / Not accepted** | Key criteria failed or risk is unacceptable. | Findings/defects, evidence, conditions to re-evaluate. |
| **Deferred / Pending** | Insufficient evidence due to blockers, missing stakeholders, or environment. | Needed items, owner, re-evaluation time. |
| **Limited rollout / Pilot** | Only a bounded subset of users/features can deploy safely. | Scope, limits, metrics, stop conditions, and rollback. |

Never interpret "accepted with conditions" as "all criteria passed." Conditions and exceptions must remain documented in the record.

### 12.2. Decisions Must Rest on Evidence and Authority

Decision-makers need to know:
- Which criteria passed/failed.
- Which tests passed/failed/blocked/not run.
- Open defects and their impacts.
- Tested scope of users, environments, and data.
- Residual risks and mitigations.
- Relevant contractual/regulatory obligations.
- Monitoring, support, and rollback plans.

QA provides assessments and recommendations. Product owners, customers, or authorized individuals bear responsibility for accepting risk per organizational governance. Test executors should not self-approve exceptions beyond their authority.

## 13. Acceptance Testing Record Template

Use the short template below and adapt it to organizational workflows.

~~~text
ACCEPTANCE TEST RECORD

1. INFORMATION
- Product/feature:
- Build/version:
- Environment:
- Date/session:
- Scope and exclusions:

2. STAKEHOLDERS
- Participating users/business:
- Roles:
- Observer/facilitator:
- Authorized decision-maker:

3. BASIS AND CRITERIA
- Requirements/acceptance criteria:
- Applicable contracts/policies/regulations:
- Task objectives:
- Pass/exit conditions:

4. RESULTS
- Pass:
- Fail:
- Blocked:
- Not run:
- Findings/observations:
- Related defects/change requests:

5. LIMITATIONS AND RISKS
- Data and environment:
- Differences from production:
- Untested scenarios:
- Residual risks:
- Mitigations:

6. DECISION
- Accepted / Accepted with conditions / Rejected / Pending / Pilot:
- Conditions/exceptions:
- Owner and deadline:
- Monitoring/rollback plan:
- Approver and timestamp:
~~~

Records must accurately reflect gathered evidence. Do not mark "pass" for unrun scenarios or "confirmed" before the authorized person decides.

## 14. Integrated Example: Accepting a Ticketing System

### 14.1. Scenarios and Evidence

| Stakeholder | Scenario | Illustrative Outcome | Notes |
|---|---|---|---|
| Ticket buyer | Select seat, hold, and pay | Pass | Buyer finishes, order and ticket consistent. |
| Ticket buyer | Network drop after submitting payment | Fail | UI does not indicate whether transaction is processing or failed. |
| Box-office staff | Look up order by transaction ID | Pass | Can find and explain status per role. |
| Finance | Reconcile orders against payment references | Blocked | Sandbox reports lack duplicate callback data. |
| Operations | Stuck transaction alert drill | Pass | Alert fires per test threshold; runbook has guidance. |
| Security | Staff views order outside permission scope | Fail | API returns data outside granted role. |

Figures are illustrative. Two failures directly affect transaction handling and data protection; reconciliation remains blocked.

### 14.2. Evaluation

- Normal ticket-buying flow has passing evidence.
- Connection-loss flow fails to communicate status and risks unsafe retries.
- Access control checks failed.
- Duplicate callback reconciliation lacks evidence due to environment block.
- OAT for alerts and runbooks passed under test conditions, though production limits must be noted.

### 14.3. Recommendation

In this example, the team should not recommend broad release yet. Priority actions:
1. Fix and retest order access permissions.
2. Improve post-timeout status querying, verify no double charges, and retest with users.
3. Restore reconciliation environment or use an approved representative test approach.
4. Run regression on impacted booking, cancellation, payment, and lookup flows.
5. Present updated evidence to authorized decision-makers; if considering a pilot, bound scope and define explicit stop conditions.

### 14.4. Phrasing the Conclusion

> "Acceptance testing confirmed the normal ticket-buying flow and certain support/operational activities within the tested scope. However, the post-payment lost-response scenario and lookup permission controls failed; duplicate callback reconciliation is blocked. The team recommends against broad release until high-priority issues are resolved, retest/regression completes, and stakeholders re-examine evidence. Current results apply solely to the build, data, and environment recorded in this report."

## 15. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Holding only a demo and calling it UAT | No clear tasks, criteria, or evidence. | Build acceptance scenarios and log results against criteria. |
| Inviting only developers | Perspective is biased by familiarity. | Choose stakeholders representing real roles and contexts. |
| Testing only happy paths | Misses exceptions, permissions, timeouts, and support flows. | Select scenarios by needs and risk. |
| Letting QA sign off all risks | Exceeds authority and lacks business accountability. | Define decision owners and approval rights upfront. |
| Assuming UAT pass means the entire product is safe | May miss security, performance, integration, and operations. | Combine system, security, performance, OAT, and needed evidence. |
| Treating every user feedback item as a defect | Turns preferences into bugs without requirements analysis. | Classify defects, usability findings, change requests, and unclear needs. |
| Leading participants | Test outcomes fail to reflect natural behavior. | Assign neutral tasks, observe before explaining. |
| Failing to record environment and data | Cannot reproduce or assess limits. | Save build, environment, roles, fixtures, and dependencies. |
| Treating accepted with conditions as full pass | Exceptions and risks get obscured. | Record conditions, owners, deadlines, and mitigations. |
| Generalizing small samples to all users | Conclusions lack statistical basis. | State sample limits and choose evaluation methods matching goals. |

## 16. Practice Exercise

### Scenario

A hospital deploys a medical appointment booking system. Stakeholders include patients, receptionists, doctors, operations, and data governance.

During UAT:
- Patients book successfully yet do not realize appointments are awaiting confirmation.
- Receptionists can look up appointments by patient ID.
- Doctors do not see confirmed appointments after synchronization.
- Operations has not yet tested backup recovery.
- Some test accounts have access to information outside their assigned department.

**Tasks:**

1. Identify perspectives and needs for at least four stakeholders.
2. Write acceptance criteria for pending confirmation status, doctor schedule sync, and data access rights.
3. Classify results as pass/fail/blocked/finding.
4. Propose actions before acceptance.
5. State who holds authority to accept residual risks and what evidence they need to review.

### Solution Guide

| Stakeholder | Need/Criterion |
|---|---|
| Patient | Clearly sees whether appointment is pending or confirmed; has next steps and lookup method. |
| Receptionist | Looks up appointments per granted permissions and assists patients. |
| Doctor | Confirmed appointment list syncs accurately and completely within assigned scope. |
| Operations | Can backup/restore and monitor sync errors. |
| Data governance / security | Users view only data within their permission scope. |

Classification:
- Patient unaware of status: validation finding, potentially leading to updated acceptance criteria.
- Receptionist lookup works: pass within tested roles and data.
- Doctor misses confirmed schedules: fail if violating sync criteria.
- Backup/restore untested: not run, or blocked if a specific obstacle exists.
- Account accessing cross-department data: authorization fail, high-priority fix needed.

Before acceptance, fix status display and schedule sync, resolve permissions, rerun affected tests, and rehearse recovery. Authorized hospital/business and security owners must review evidence, data risks, and operational conditions before accepting.

## 17. Acceptance Testing Checklist

### Stakeholders and Objectives
- [ ] Identified who uses, who owns processes, and who bears risk?
- [ ] Does each party have appropriate goals/tasks and criteria?
- [ ] Do participants represent target roles and contexts?
- [ ] Are decision-makers and authority scopes clear?

### Criteria and Preparation
- [ ] Are acceptance criteria observable, measurable, or reconcilable?
- [ ] Do scenarios include normal, exception, and high-risk flows?
- [ ] Are data, accounts, roles, and environments ready?
- [ ] Are production differences and test limitations recorded?
- [ ] Are facilitators, observers, and evidence capture in place?

### Execution and Conclusion
- [ ] Were participants assigned neutral tasks without leading?
- [ ] Are pass/fail/blocked/not run and findings distinguished?
- [ ] Are defects, usability findings, and change requests classified?
- [ ] Are residual risks, exceptions, and mitigations recorded?
- [ ] Does the acceptance decision have an explicit approver and rationale?
- [ ] Are post-acceptance monitoring, support, and rollback conditions defined?

## 18. Key Takeaways

**Acceptance testing evaluates a solution from the perspectives of those who will use, operate, own, or bear responsibility for it.** No single perspective represents all needs: customers care about commitments, users care about tasks, business cares about processes, operations cares about supportability, finance cares about reconciliation, and security cares about permissions and data.

Acceptance testing is valuable when criteria are clear, participants are representative, data and environments fit, evidence is recorded, and authorized decision-makers decide transparently. UAT passing does not replace system/security/performance testing; a successful demo does not replace evidence-backed acceptance.

Before accepting a product, ask: **"Who is accepting, what are they accepting, based on what criteria and evidence, what risks remain unaddressed, and who holds decision authority?"**
