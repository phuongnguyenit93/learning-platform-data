# Quality as a Shared Responsibility of the Development Team

## 1. Why Can't Quality Be Delegated Solely to QA?

An ordering application development team consists of a Product Owner (PO), developers, testers/QA, a designer, and an operations team. During a sprint, developers complete a feature, QA receives the build to test, finds a pricing calculation bug, and reports it back. Developers fix it, QA re-runs the tests, and marks it passed. However, after release, customers are still charged incorrectly in a scenario that initial requirements did not clearly specify. The PO understood the policy one way, the engineering team understood it another, and QA wrote tests based on their own assumptions.

If quality is treated as QA's job alone, issues in requirements, design, architecture, data, operations, and user experience easily slip through handover gaps. QA can detect discrepancies, but cannot single-handedly decide business policies, design systems, fix every defect, control production environments, and validate user value.

**Quality is the result of how the entire team understands, builds, verifies, operates, and improves the product.** Each role contributes through different expertise. Shared responsibility does not mean vague responsibility: it is necessary to define who owns decisions, who executes work, who provides evidence, and who must be consulted.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build a software testing foundation from error, defect, and failure to verification, validation, testing levels, and testing types; learn to design test cases, prepare data/environments, choose manual or automated testing, log bugs, and evaluate risk-based coverage. This lesson belongs to the **Roles and Collaboration** chapter, focusing on organizing quality responsibilities throughout the development lifecycle.

After this lesson, you will be able to:

- Explain why quality is a whole-team responsibility and why QA cannot be the "sole responsible party."
- Distinguish shared responsibility from decision-making authority and specific execution responsibilities.
- Describe the contributions of PO/business, designers, developers, QA/testers, architects, operations, security, and users.
- Organize collaboration from requirements discovery, design, development, and testing to release and operations.
- Use practices such as refinement, reviews, pairing, Three Amigos, test strategy, Definition of Done, and retrospectives to reduce errors caused by misunderstandings or incomplete handovers.
- Build responsibility matrices and communication approaches when defects, risks, or quality disagreements arise.
- Foster a learning culture around defects, focusing on systems and evidence rather than individual blame.

## 2. What Is Product Quality?

**Software quality** is the degree to which a product satisfies stated needs and requirements while being fit for its intended use and operational context. Quality is not merely "zero bugs" or "all tests green." A product can have few technical bugs yet be hard to use, insecure, slow, difficult to recover, or fail to solve the user's problem.

Quality dimensions commonly considered include:

| Quality Dimension | Practical Question | Example in an Ordering Application |
| --- | --- | --- |
| **Functional correctness** | Does the product implement the right rules and expected outcomes? | Totals, discounts, and shipping fees are calculated accurately |
| **Reliability** | Does the system operate stably and recover properly on failure? | Retries do not create duplicate orders or duplicate payments |
| **Performance** | Does the system respond adequately under expected load? | Checkout stays within the agreed latency threshold |
| **Security and privacy** | Are data and actions properly protected? | Customer A cannot view Customer B's orders |
| **Usability and accessibility** | Can users complete tasks, understand information, and operate the UI? | Customers clearly understand the total amount and order status |
| **Compatibility** | Does the product work on supported environments? | Web/mobile works on committed browsers and devices |
| **Maintainability** | Can the team modify, test, and fix the system with reasonable risk? | Pricing logic has tests and a structure easy to review |
| **Operability** | Can the team monitor, support, back up, and recover the system? | Stuck payment queues are detected and resolved via runbook |

Not every product needs the same priority across every dimension. A payment system may prioritize transaction integrity and security very highly; a low-traffic internal application may focus more on business correctness and maintainability. **Context, risks, and product commitments determine quality criteria.**

### 2.1. Quality Is Built at Many Points in Time

Quality does not appear for the first time when QA starts testing. It is shaped by:

- How needs are discovered and questions are asked about unclear rules.
- How architecture, interfaces, data, and error-handling flows are designed.
- How code is written, reviewed, and dependencies and boundaries are protected.
- How tests, oracles, data, and environments are designed.
- How deployment, configuration, observability, and incident handling are performed.
- How feedback is collected and new insights are turned into improvements.

Testing provides evidence about quality and helps uncover defects. **Fixing bugs, changing designs, controlling processes, and operating properly** are what reduce product risk. Thus, quality is the outcome of a connected chain of decisions and activities.

## 3. Shared Responsibility Does Not Mean Everyone Does Everything

A useful principle:

> **Every team member shares responsibility for creating a quality product; individual decisions and tasks still require clear owners.**

For example, QA can spot an ambiguous discount policy and ask the PO to clarify it. QA should not unilaterally decide the discount rate. Developers are responsible for the quality of code they modify, but should not unilaterally decide business exceptions. Operations is responsible for running the system in its assigned role, but cannot accept product risks on behalf of the PO or authorized owner.

### 3.1. Distinguishing Types of Responsibility

| Responsibility Type | Meaning | Question |
| --- | --- | --- |
| **Accountability** | The person with authority to ensure a decision or outcome is made | Who has the authority to approve policies, accept risks, or release? |
| **Responsibility** | The person directly performing the work or producing the deliverable | Who writes tests, fixes code, updates requirements, or runs drills? |
| **Consulted** | Specialists or stakeholders who need to give input before a decision | Who understands security, operations, business, or UX? |
| **Informed** | People who need to know results, changes, and impacts | Who needs to know about open defects, blocked scope, or release schedule changes? |

One person may hold multiple roles in a small team. However, for every critical decision, it must be clear who holds decision authority and who is responsible for execution.

### 3.2. QA Is a Testing and Quality Specialist, Not the "Final Bug Filter Gate"

QA/testers contribute strongly in:

- Analyzing the test basis, risks, and unverified assumptions.
- Designing test conditions, test cases, oracles, data, and scope.
- Executing manual/automated tests, exploratory testing, and analyzing results.
- Detecting failures, logging defects, and providing reproduction evidence.
- Evaluating coverage, residual risks, and evidence sufficiency.
- Supporting the whole team in improving how the product is built and verified.

Yet QA cannot guarantee quality if requirements have no owner to confirm them, developers do not review code, environments are unreliable, or the organization ignores severe defects. QA brings an independent perspective and testing expertise; quality still must be built in at every stage.

### 3.3. Developers Are Also Testers

Developers do not simply write code and throw it over the wall. They can:

- Write unit tests and tests for critical logic.
- Verify API contracts, data, state transitions, and exception handling.
- Review teammates' code and tests.
- Reproduce, diagnose, fix defects, and check regressions.
- Help QA build fixtures, tools, logs/traces, and suitable environments.
- Monitor the behavior of changes after deployment.

QA can still independently verify broader risks and user journeys. The two groups complement rather than replace each other.

## 4. Core Roles and Their Contributions to Quality

Actual roles vary by team size and organizational structure. The table below describes common contributions, not mandatory job descriptions for every company.

| Role | Typical Quality Responsibilities | Deliverables or Evidence |
| --- | --- | --- |
| **Product Owner / Product Manager** | Clarify needs, prioritize value and risk, confirm acceptance criteria, decide scope, and participate in acceptance per authority | Product goal, backlog, acceptance criteria, change decisions |
| **Business Analyst / Subject Matter Expert** | Analyze workflows, terminology, rules, exceptions, and dependencies across requirements | Business rules, flows, decision tables, traceable requirements |
| **Designer / UX / UI** | Design journeys, copy, states, usability, and accessibility; test prototypes with users | Prototypes, design specifications, copy, and research findings |
| **Developer** | Design and implement code, unit tests, reviews, error handling, and investigation support | Code, tests, pull requests, logs/traces, fixes |
| **QA / Tester** | Evaluate test basis, risks, conditions, test cases, execution, and evidence | Test strategy, test reports, defect reports, coverage/risk views |
| **Tech Lead / Architect** | Ensure design, boundaries, data, consistency, scalability, and testability | Architecture decisions, design reviews, technical risks |
| **DevOps / SRE / Operations** | Manage environments, deployments, observability, alerting, backups, recovery, and operability | Pipelines, monitoring, runbooks, incident records |
| **Security / Privacy** | Advise on and assess access controls, data, threats, compliance, and incident response | Threat models, security reviews, test findings, control evidence |
| **Data / Analytics** | Ensure data quality, metric definitions, pipelines, and report accuracy | Data contracts, validation rules, reconciliation, metric definitions |
| **User Representative / Customer** | Provide evidence on tasks, experience, and needs in real usage contexts | UAT feedback, usability observations, acceptance decision if authorized |

### 4.1. Product Owner and Business: Quality Begins with Understanding the Right Problem

The PO or business owner must clarify:

- What problem are users facing, and why does this feature need to exist?
- Which rules are mandatory, and which exceptions are permitted?
- What happens when input is invalid, dependencies fail, or state changes?
- Which criteria determine whether a requirement is accepted?
- Which risks are acceptable, and which must be resolved before release?

When a PO simply hands down "build the payment feature," the engineering team is forced to infer many details. A refinement session with QA, developers, and business uncovers early questions about duplicate callbacks, refunds, timeouts, and cancelled orders.

### 4.2. Designer: Experience Quality Must Also Be Designed and Tested

Designers contribute to:

- User journeys and interaction flows, including loading, error, and recovery states.
- Clear, consistent, user-appropriate messaging.
- Accessibility, contrast, keyboard navigation, touch target sizes, and assistive technology support.
- Prototypes or experiments to validate hypotheses before implementation.

For example, the API returns a `PENDING` status per specification, but the UI displays "Success," leading customers to think the order is confirmed. This is a quality issue requiring PO, designer, developer, and QA to resolve together.

### 4.3. Developer and Tech Lead: Building Quality into Design and Code

Developers and Tech Leads need to focus on:

- Readable code, clear boundaries, error handling, and input validation.
- Protecting business invariants in the right layer rather than relying solely on the UI.
- Appropriate tests for logic, integration, concurrency, and state.
- Reviewed changes, migrations, and rollback plans when needed.
- Logs, metrics, and traces that aid investigation without exposing sensitive data.

A test case can catch a defect, but proper transactional design and constraints prevent failures across many real-world execution paths.

### 4.4. QA: Designing a Meaningful Evidence System

QA clarifies:

- What needs to be tested, what is out of scope, and why?
- Do test oracles have clear sources and conditions of application?
- Are partitions, boundaries, states, permissions, integrations, and risks covered?
- Are environments and data sufficiently representative?
- Which outcomes count as PASS, FAIL, BLOCKED, NOT RUN, or INCONCLUSIVE?
- What can be concluded, and what remains unknown?

QA should participate early to influence design rather than waiting for the final build.

### 4.5. Operations/SRE: Quality Continues After Release

Systems run in real environments with changing load, data, and dependencies. Operations/SRE must participate in defining:

- Metrics and alerts for critical business flows.
- How to detect hung transactions, stuck queues, and rising error rates.
- Backups, restores, rollbacks, feature flags, and recovery procedures.
- Runbooks, on-call rotations, support channels, and escalation conditions.
- How to collect incident evidence while protecting privacy.

"Tests passed in staging" cannot replace production monitoring and incident response.

## 5. Collaboration Across the Development Lifecycle

Quality is highest when roles engage at the right moments. Below is a reference flow:

~~~mermaid
flowchart TD
    A["Discover needs and risks"] --> B["Refinement / clarify acceptance criteria"]
    B --> C["UX, architecture, and data design"]
    C --> D["Development + review + unit tests"]
    D --> E["Integration / system / exploratory testing"]
    E --> F["Acceptance, readiness, and release decision"]
    F --> G["Deploy, monitor, support, and handle incidents"]
    G --> H["Feedback, learning, and backlog/test updates"]
    H --> A
~~~

Activities can happen iteratively and in parallel. For example, QA can prepare test data while developers build the API; Operations can review logging and alerts before code is complete.

### 5.1. Before Development: Discovery and Refinement

Participants vary by topic: PO/business, designer, developer, QA, and security/operations specialists when relevant risks exist.

Key activities:

1. Define user goals and business outcomes.
2. Clarify terminology, conditions, boundaries, exceptions, and permissions.
3. Surface error scenarios, retries, timeouts, invalid data, and state transitions.
4. Identify risks and verifiable acceptance criteria.
5. Record unverified assumptions, owners, and clarification deadlines.
6. Define non-functional, observability, and environment requirements.

Outputs may include user stories, business rules, state diagrams, decision tables, acceptance criteria, and a risk list.

### 5.2. During Design: Checking Before Fix Costs Escalate

Designer, developer, architect, QA, and security/operations review where appropriate:

- UI journeys and states.
- API contracts, schemas, service boundaries, and data models.
- Retry/idempotency mechanisms, transactions, timeouts, and rollbacks.
- Authorization, sensitive data, threats, and controls.
- Testability: fixtures, clocks, mocks/stubs, test seams, and observability.

For example, if the payment design does not define how duplicate callbacks are handled, QA cannot compensate by inventing an expected result. The whole team must decide the behavior before implementation or explicitly record the assumption and risk.

### 5.3. During Development: Continuous Quality Verification

Developers run unit tests and reviews; QA can test APIs, perform exploratory testing, and prepare regressions; PO/designers view early demos; Operations reviews pipelines, configurations, and monitoring. When failures occur, the team diagnoses them together instead of tossing tickets back and forth between "dev" and "test."

### 5.4. Before Release: Evidence-Based Decisions

The team aggregates:

- Have key acceptance criteria and requirements passed?
- Which tests ran on the release build, and in which environments?
- What are the open defects and their impact?
- Which high risks remain BLOCKED/NOT RUN?
- Are rollback, monitoring, and support plans in place?
- Who has authority to accept residual risks?

QA provides reports and risk perspectives. The release decision belongs to the authorized person or body per organizational process, and should not default to QA alone.

### 5.5. After Release: Learning from Reality

Operations, support, product, developers, and QA review together:

- What difficulties or failures did users encounter?
- What do metrics, alerts, and incidents reveal?
- Did any defects escape testing? Why?
- Which test bases, data, environments, or coverage need updating?
- Are changes needed in design, process, documentation, or training?

Production feedback is new information to improve the test suite and product, not proof that the team "did wrong" in a personal sense.

## 6. Collaborative Practices That Improve Quality

### 6.1. Three Amigos: Clarifying Together Before Building

**Three Amigos** is a short conversation bringing together three common perspectives:

- Business/Product: desired value and rules.
- Development: how the system can implement it, dependencies, and technical limits.
- Testing: conditions, edge cases, oracles, and verification approaches.

The name does not restrict attendance to strictly three people. Designers, security, or operations may join when the topic requires it.

Example story: "Customers can cancel an order before delivery."

Questions:

- Business: Which order states allow cancellation? Is there a refund? Are there exceptions by shipping method?
- Developer: Are order and payment states updated atomically? Can callbacks arrive late?
- QA: How do we test cancellation in PENDING, CONFIRMED, SHIPPED, retries, and concurrent actions?

The desired output is acceptance criteria and concrete examples, not a meeting just to read the story aloud.

### 6.2. Reviews and Pairing

Code reviews, test reviews, design reviews, and pairing help multiple people catch flaws before they become failures.

| Activity | Participants | Quality Questions |
| --- | --- | --- |
| Requirement review | PO, BA, QA, developer | Are rules clear, complete, consistent, and testable? |
| Design review | Designer, architect, developer, QA, security | Are any states, exceptions, permissions, or recovery paths missing? |
| Code review | Developer, reviewer, Tech Lead | Is the change correct, maintainable, handling errors, and adequately tested? |
| Test review | QA, developer, PO when needed | Does the oracle have a source? Does data trigger risks? Are assertions accurate? |
| Pairing / mob review | Two or more members | Can we share understanding and uncover assumptions while working? |

Reviews should focus on risks and objectives, avoiding personal style debates or rubber-stamp approvals.

### 6.3. Definition of Ready (DoR) and Definition of Done (DoD)

**Definition of Ready** is an agreement on the minimum information needed for a work item to begin. **Definition of Done** is an agreement on the conditions required for an item to be considered complete.

Example DoR:

- User goal and business owner are identified.
- Acceptance criteria are clear enough to design tests.
- Key assumptions/risks are recorded with owners.
- Required dependencies or data are identified.

Example DoD:

- Code and configuration changes are reviewed.
- Appropriate unit/integration tests ran and passed.
- Acceptance criteria are verified within agreed scope.
- Documentation, logging/monitoring, and error handling are updated when needed.
- Severe defects and residual risks are resolved or accepted by proper authority.

DoR/DoD should be tailored to the work item type. Avoid creating bloated checklists that turn into box-ticking; the goal is to build quality into the workflow.

### 6.4. Pair Testing and Exploratory Testing

Developers and testers can explore a feature together:

- The developer explains the design, states, and observation points.
- The tester tries unexpected paths, data, and behaviors.
- Both inspect logs/traces together and create reproduction cases.
- When a defect is found, they agree on conditions and impact.

Pair testing shortens feedback loops and helps turn insights into appropriate regression tests. Exploratory testing still requires objectives, notes, and evidence; it is not unrepeatable random clicking.

### 6.5. Retrospectives and Continuous Improvement

After a sprint, release, or incident, the team should ask:

- What helped uncover issues early?
- Did any defect recur because requirements, reviews, tests, or environments fell short?
- Which handover lost information?
- Which automated tests were unstable or produced false signals?
- What small improvement can prevent the same class of failure from recurring?

Select a few concrete action items with owners and deadlines. Retrospectives should never become blame sessions targeting individuals.

## 7. Sample Responsibility Matrix (RACI)

RACI is one way to clarify roles:

- **R – Responsible:** the person who executes the work.
- **A – Accountable:** the person with final accountability/approval authority.
- **C – Consulted:** people consulted for input.
- **I – Informed:** people kept informed.

An activity should have one clear A; multiple people may share R or C depending on structure, while avoiding making everyone "accountable," which leaves decisions ownerless.

### 7.1. Sample RACI for a Product Team

Legend: PO = Product Owner; DEV = Developer/Tech Lead; QA = QA/Tester; UX = Designer; OPS = Operations/SRE; SEC = Security.

| Activity | PO | DEV | QA | UX | OPS | SEC |
| --- | --- | --- | --- | --- | --- | --- |
| Define business goals and priorities | A/R | C | C | C | I | C |
| Clarify acceptance criteria | A | R | R | C | C | C |
| Design UX and copy | C | C | C | A/R | I | C |
| Design architecture and data | C | A/R | C | C | C | C |
| Build unit tests and review code | I | A/R | C | I | C | C |
| Design test strategy and risk coverage | C | C | A/R | C | C | C |
| Integration and system testing | I | R | A/R | C | C | C |
| Specialized security testing | I | R | C | I | C | A/R |
| Operational readiness and runbooks | I | R | C | I | A/R | C |
| Product release decision | A* | R | C | I | C | C |
| Production incident response | I | R | C | I | A/R | C |

A* illustrates a case where the PO holds release authority. In other organizations, Accountable may be a release manager, customer, or release board. The matrix must reflect the organization's real decision authority, not be copied mechanically.

RACI is not a blame tool. It helps everyone know whom to ask, who executes, and who decides when disagreements or unresolved risks arise.

## 8. End-to-End Collaboration Example: Payment Error After Timeout

### 8.1. Scenario

A customer clicks Pay. The provider processes the transaction successfully, but the response to the browser is lost due to a network issue. The customer clicks again. The system creates two orders or records the transaction twice.

How roles can contribute:

| Role | Questions / Actions |
| --- | --- |
| PO / Business | What is the duplicate transaction policy? What status should the customer see? What are refund/reconciliation rules? |
| Developer | Where is the idempotency key handled? What do transactions and data constraints protect? |
| QA | How do we simulate response loss after server commit? Which sequential, concurrent, and retry tests are needed? |
| Operations | Can stuck transactions, failed callbacks, and retry counts be monitored? How does the runbook handle this? |
| Security | Are callback endpoints, signatures, and sensitive data properly protected? |
| UX/Designer | Does the UI guide customers to wait or check status instead of blindly clicking again? |

### 8.2. Creating a Collaboration Plan

1. **PO + QA + DEV:** confirm the definition of "one payment intent," order states, and expected results on retry.
2. **DEV + Architect:** define idempotency mechanisms, transactions, unique keys, and duplicate callback handling.
3. **QA + DEV:** build tests capable of triggering post-commit timeouts, duplicate callbacks, and two parallel requests.
4. **OPS + DEV:** set up logs/traces and metrics by transaction ID without logging secrets.
5. **UX + PO:** clarify messaging when payment outcomes are indeterminate and next steps for customers.
6. **Whole team:** review results, defects, regressions, and residual risks prior to the release decision.

### 8.3. Acceptance Conditions and Collaborative Tests

Illustrative requirement: **one idempotency key represents one order-creation intent; retrying with the same key must not create an extra order or duplicate payment side effects.**

| Test ID | Condition | Collaborating Roles | Observable Outcome |
| --- | --- | --- | --- |
| PAY-01 | Send the same request twice sequentially | DEV + QA | One order; retry response follows contract |
| PAY-02 | Two requests with the same key arrive concurrently | DEV + QA + Architect | Two orders are not created |
| PAY-03 | Server commits, but response is lost; client retries | DEV + QA | State is recovered without creating a duplicate business transaction |
| PAY-04 | Payment callback arrives multiple times | DEV + QA | Recorded once; no duplicate side effects occur |
| PAY-05 | Customer sees indeterminate result and reopens status page | UX + PO + QA | Customer understands status and is not prompted to pay again blindly |
| PAY-06 | Transaction hangs or callback never arrives | OPS + DEV + QA | Alert fires, lookup works, and reconciliation workflow runs |

A test may be designed by QA yet require developer help to trigger conditions and confirm observation points. An incident may be detected by operations yet require product to decide business handling. **Collaboration makes evidence more complete because each role sees a different slice of the risk.**

## 9. How to Communicate When Defects Are Found

The goal of a defect report is to help the team understand and resolve a failure, not to determine who is at fault.

### 9.1. What Makes a Report Useful?

~~~text
ID: BUG-PAY-217
Title: Retry after response loss creates an extra order for the same payment intent
Build / Environment: Build X, staging, payment sandbox
Requirement / Risk: REQ-PAY-04 / R-PAY-02

Preconditions:
  - Order is unpaid
  - Idempotency key K-001 has not been used

Steps to reproduce:
  1. Send checkout request with K-001
  2. Allow server to commit transaction but drop the response
  3. Resend the same request and K-001

Expected:
  - One order and one payment record
Actual:
  - Two orders created for the same intent

Evidence:
  - Request ID, trace ID, de-identified DB snapshot
Impact:
  - May cause duplicate orders or incorrect payment reconciliation
Root cause:
  - Undetermined at time of report
~~~

### 9.2. Fact-Based Communication

Recommended phrasing:

- "Under condition X, the system created two records; here are the trace and reproduction steps."
- "The expected result is based on requirement REQ-PAY-04 v2; we need to confirm the key's scope."
- "The test is BLOCKED because the sandbox does not support concurrent callbacks; the risk lacks evidence."

Phrasing to avoid:

- "The developer wrote sloppy code."
- "QA didn't test thoroughly."
- "Operations broke the environment."
- "It's not a bug because it works on my machine."

When disagreements arise, return to requirements, oracles, data, environments, and evidence. If the basis is unclear, the business owner must clarify; do not argue based on gut feeling or seniority.

### 9.3. Distinguishing Product, Test, Data, and Environment Issues

A FAIL result may stem from:

- A defect in the product.
- An incorrect or outdated expected result or test oracle.
- A bug in the test script, locator, fixture, or cleanup.
- Data not in the expected state.
- Unavailable environments or dependencies.
- Unstable product behavior under race conditions.

Do not automatically blame every FAIL on developers, nor automatically label it flaky to dismiss it. The team triages together based on evidence.

## 10. Building a Blameless Quality Culture

In complex systems, failures usually result from multiple factors: unclear processes, tool limitations, information not reaching the right person, wrong assumptions, and non-defensive design. Focusing on individuals makes people reluctant to report bugs or inclined to hide problems.

**A blameless culture** does not mean no one is accountable or discipline is unnecessary. It means analysis focuses on how systems and decisions led to a failure, while identifying concrete actions to prevent recurrence. Professional responsibility, security, and codes of conduct still apply.

### 10.1. Post-Incident Questions

- What happened, according to what timeline and evidence?
- How were users or the business affected?
- What conditions allowed the failure to occur?
- Which controls worked and which failed?
- Why were signals not detected earlier?
- Were any assumptions, requirements, or handovers unclear?
- What improvements can reduce the likelihood or impact of the incident?
- Who owns each action item, when will it be re-checked, and how will effectiveness be measured?

### 10.2. Examples of Shifting from Blame to Improvement

| Blaming Statement | System-Focused Question |
| --- | --- |
| "QA missed duplicate callbacks." | Did the test strategy cover duplicate callbacks and timeouts based on risk? |
| "The developer forgot a unique constraint." | Did the data design review check idempotency and concurrency? |
| "The PO wrote incomplete requirements." | Does the refinement process include a step to clarify failure modes and exceptions? |
| "Operations didn't alert on it." | Do metrics/alerts cover stuck transactions and anomalous callbacks? |
| "The customer clicked too fast." | Does the UI guide users on indeterminate states and provide safe retry mechanisms? |

A good improvement might add acceptance criteria, a DB constraint, concurrency tests, clearer messaging, or a dashboard. Simply telling people to "be more careful" rarely changes the system.

## 11. Measuring Quality as a Shared Responsibility

Metrics can help the team spot trends and make decisions, but should not be used in isolation to evaluate individuals or incentivize hiding bugs.

| Signal Group | Examples | Questions to Ask |
| --- | --- | --- |
| **Pre-release quality** | Defects by impact, test results, risk coverage, blocked items | Do critical risks have supporting evidence yet? |
| **Post-release quality** | Escaped defects, incidents, rollbacks, user-reported issues | Which failure modes were not modeled? |
| **Stability** | Availability, error rate, latency, queue lag | Is the system maintaining service targets? |
| **Experience** | Task completion, support contacts, feedback | Are users achieving their goals and understanding the product? |
| **Process effectiveness** | Time from detection to resolution, feedback time, flaky rate | How quickly does the team detect and fix issues? |
| **Maintainability** | Fix time, change difficulty, test suite runtime | Can we make changes without introducing unnecessary risk? |

### 11.1. Avoid Metrics That Drive Perverse Incentives

- Setting a "zero bug" target can discourage people from logging defects.
- Evaluating QA by number of bugs found can encourage trivial reports or conflict with developers.
- Evaluating developers by post-release bug count can encourage avoiding risky changes.
- Making code coverage the sole target can produce tests that execute lines without checking outcomes.
- Counting test cases can bloat suites without increasing detection power.

Use multiple signals alongside context, look at team-level trends, and ask what can be improved. Metrics are inputs for conversation, not automated verdicts.

## 12. When Is Independence or Specialized Expertise Needed?

Quality being a shared responsibility does not mean every assessment must be performed by the builders themselves. Some risks require an independent perspective or specialized expertise:

- Deep security testing may require independent specialists.
- Healthcare, financial, safety-critical, or regulated systems may require approval workflows and evidence under applicable standards/regulations.
- Accessibility assessments may require assistive technology users or specialists.
- Audits or contractual acceptance may require third parties or people not directly involved in implementation.

The purpose of independence is to reduce bias, bring specialized expertise, or satisfy governance requirements. It does not remove quality responsibility from the team building and operating the product.

## 13. Quality Collaboration Checklist for a Development Team

### During Discovery and Refinement

- [ ] Goals and business rules have clear owners.
- [ ] QA, developers, and relevant specialists are involved early.
- [ ] Acceptance criteria are verifiable, including exceptions and key states.
- [ ] Risks, assumptions, and dependencies are logged with owners.
- [ ] UX, security, performance, and operational needs are considered.

### During Design and Development

- [ ] Architecture, data, API contracts, and error flows are reviewed.
- [ ] Developers write and maintain tests appropriate to the logic they change.
- [ ] Code, requirements, and tests are reviewed according to risk.
- [ ] QA has access to builds, data, environments, and necessary observation points.
- [ ] Logs/metrics/traces are safely designed to support operations.

### During Testing and Release

- [ ] Test strategy has clear scope, goals, oracles, and coverage targets.
- [ ] Test results tie to exact builds/environments and include evidence.
- [ ] Defects are triaged by facts with clear owners and decisions.
- [ ] BLOCKED/NOT RUN risks and open defects are reported.
- [ ] Operations has monitoring, runbooks, rollbacks, and support contacts.
- [ ] The release decision rests with the properly authorized person.

### After Release

- [ ] User signals, errors, and service quality are monitored.
- [ ] Incidents are analyzed for learning, without blame.
- [ ] New defects are linked to corresponding requirements/risks/tests.
- [ ] Improvement actions have owners, deadlines, and effectiveness checks.
- [ ] New knowledge is fed back into requirements, designs, test suites, and processes.

## 14. Practice Exercises

### Exercise 1 — Dividing Responsibilities for an Unclear Requirement

Requirement: "Customers can cancel an order before delivery."

Identify which roles should participate and what questions each role should contribute.

**Hints:**

- PO/business: which states allow cancellation, deadlines, fees, and refunds.
- Developer/architect: state transitions, transactions, late callbacks, and inventory.
- QA: test conditions for states, time boundaries, retries, and concurrency.
- UX: cancellation messages and confirmation prompts, guidance when cancellation is not allowed.
- Operations: monitoring failed cancel requests and reconciliation.
- Security: who has permission to cancel and how order ownership is verified.

### Exercise 2 — Writing a RACI for an Incident

An SMS service goes down, preventing customers from receiving order confirmations. Assign Responsible, Accountable, Consulted, and Informed for these activities: detection, incident mitigation, deciding customer communications, fixing the integration, retesting, and approving release.

**Hints:** Operations/SRE may be Responsible for detection and service recovery; Tech Lead/service-owning team is responsible for fixing the integration; QA verifies; PO/business representative decides communication content and policy; security is consulted if sensitive data is involved. The Accountable person depends on actual organizational authority and must be defined in advance.

### Exercise 3 — Running a Three Amigos Session

Story: "Customers can retry payment when the previous transaction timed out."

Write at least six questions that must be agreed upon before implementation.

**Hints:** Did the timeout happen on the client or provider side? Could the transaction have succeeded already? Which idempotency key is used? When retrying with the same key, what is the response? Which order states allow payment retry? How are late callbacks reconciled? What should the UI display? Who handles indeterminate transaction outcomes?

### Exercise 4 — Evaluating a Distorted Metric

A team sets a KPI: "Each QA must find at least 10 bugs per sprint." Analyze three unintended consequences and propose a better way to evaluate quality.

**Hints:** The KPI can incentivize trivial bugs, duplicate reports, and conflict. Instead, track risk coverage, defect escapes by severity, response times, flaky rates, user incidents, and acceptance criteria quality at the team level; do not use bug counts to rank individuals.

### Exercise 5 — Shifting from Blame to Learning

After release, a customer is charged twice. The first question in the meeting is "Who failed to test callbacks?" Rewrite this into five questions that help the team find systemic causes and preventive actions.

**Hints:** What were the triggering conditions? Did the test basis describe duplicate callbacks? Did the test environment simulate timeouts? Did the design enforce atomic idempotency? Did monitoring detect duplicate transactions? Who owns action items to update requirements, design, tests, and alerts?

### Exercise 6 — Building a Team DoD

Propose a short Definition of Done for an order-creation feature. The DoD must cover functional, data, test, security, and operational quality without becoming a rubber-stamp checklist.

**Hints:** Acceptance criteria verified; code reviewed; relevant unit/integration tests; permission and data checks; order-creation and retry outcome tests; necessary logs/metrics; documentation/runbooks updated if operations changed; remaining defects/risks formally decided. Choose conditions genuinely applicable to the feature and record evidence.

## 15. Key Takeaways

**Quality is a shared responsibility of the development team, yet individual tasks and decisions still need clear owners.** The PO clarifies value and rules; designers protect experience; developers build and verify code; QA designs the evidence system; architects safeguard design; operations maintains operability; security and users contribute needed domain perspectives.

When roles collaborate from requirements through production, the team catches assumptions early, designs risk-aligned tests, handles defects using evidence, and learns from incidents. Quality is not a gate guarded by QA at the end of the process; it is **how the whole team makes decisions and takes responsibility for the product throughout its lifecycle**.
