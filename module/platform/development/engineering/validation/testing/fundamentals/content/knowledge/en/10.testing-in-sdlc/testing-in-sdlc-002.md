# Testing in Sequential and V-Model Approaches

> **Chapter:** Testing in the SDLC  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — software testing fundamentals from distinguishing error, defect, and failure to verification, validation, test levels and types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage.

## 1. Why Understand How Testing Is Organized in the SDLC?

A team developing a movie ticket booking system plans phases sequentially: requirements gathering, analysis, design, coding, testing, and deployment. When the system is nearly finished, QA receives the requirements document and the first build. At that moment, the team discovers many undecided questions:

- When two customers select the last seat at the same time, who gets the hold?
- Does the hold duration start when the customer clicks the button or when the server confirms?
- If payment succeeds but the response is lost, can the customer retry without being charged twice?
- After expiration, is the seat released immediately or by a background job?
- Do customers understand the difference between "holding a seat" and "ticket purchased"?

If these questions only surface during system testing, the team may have to rework requirements, design, code, data, and release plans simultaneously. Cost and feedback latency increase.

Software Development Life Cycle (SDLC) models describe how teams organize work from user need to operations. The **sequential model** organizes phases one after another; the **V-model** emphasizes the relationship between development artifacts on the left branch and corresponding test levels on the right branch. Both can be used to plan, assign, and trace testing.

Key takeaway: **testing is not just a phase after coding**. Teams can analyze requirements, review designs, prepare the test basis, and design test cases early; test execution at each level happens as soon as the artifact or system is ready enough.

### Learning Objectives

After this lesson, learners will be able to:

- Describe the place of testing within the software development life cycle.
- Distinguish how testing is organized in sequential and V-model approaches.
- Explain the pairings linking requirements/design with acceptance, system, integration, and component testing.
- Distinguish between verification, validation, test levels, and test types.
- Plan testing early, design the test basis/test cases, and maintain traceability when requirements change.
- Identify strengths, limitations, and risks of each organizational approach.
- Tailor testing activities based on risk level, evidence, and project context.

## 2. SDLC and Where Testing Fits

The **Software Development Life Cycle (SDLC)** encompasses activities from identifying needs, analysis, design, building, checking, and deployment to operations and maintenance. Naming and phase boundaries vary across organizations.

A high-level sequence of activities:

1. **Needs and feasibility:** identifying problems, users, goals, and constraints.
2. **Requirements analysis:** describing behavior, data, interfaces, quality attributes, and acceptance criteria.
3. **Design:** architecture, components, contracts, data models, and interactions.
4. **Implementation:** writing code, configuring, integrating libraries and services.
5. **Testing:** reviews, executing tests across levels, recording results and defects.
6. **Deployment/release:** environment preparation, migrations, rollout, and monitoring.
7. **Operations/maintenance:** incident handling, changes, updates, and regression testing.

In practice, activities may iterate, run in parallel, or occur continuously. A team might refine requirements while testing a prototype; developers might write unit tests alongside code; QA might run integration tests on every build; operational feedback might generate new requirements.

### 2.1. What Does Testing Contribute to the SDLC?

Testing provides information on quality and risk so teams can make informed decisions. It can:

- Detect defects before the product reaches users.
- Verify that artifacts satisfy specified requirements and contracts.
- Validate that the solution fits user needs in real usage contexts.
- Check the effectiveness of security, recovery, performance, and data controls.
- Expose unverified areas and residual risks.
- Supply evidence for decisions to proceed, fix, narrow scope, or release.

Testing does not prove absolutely that software has zero defects. Every conclusion must be tied to the version, environment, data, scope, and methods used.

## 3. Sequential Model (Sequential/Waterfall)

A sequential model organizes work into major phases where outputs of one phase become inputs to the next. A common form is called Waterfall:

~~~mermaid
flowchart TD
    A["Needs and feasibility"] --> B["Requirements analysis"]
    B --> C["System design"]
    C --> D["Coding and integration"]
    D --> E["Testing"]
    E --> F["Deployment"]
    F --> G["Operations and maintenance"]
~~~

In traditional setups, system testing is often concentrated after most of the code is complete. Teams can plan and prepare tests earlier, but execution requires the corresponding build and environment.

### 3.1. Testing Within Each Sequential Phase

| Phase | Key Artifacts | Testing Activities Possible |
|---|---|---|
| Needs/feasibility | Goals, scope, assumptions, business workflows | Reviewing feasibility, consistency, risks, and verifiability. |
| Requirements analysis | Requirements, use cases, acceptance criteria | Reviewing requirements, finding ambiguities/conflicts, defining test conditions and oracles. |
| Design | Architecture, API contracts, data models, state machines | Design reviews, threat modeling, evaluating testability, designing integration tests. |
| Coding | Source code, components, builds | Static analysis, code reviews, unit/component tests, and early integration checks. |
| Testing | Integrated builds, test environments, test data | Planned integration, system, security, performance, regression, and acceptance tests. |
| Deployment | Release packages, configurations, migrations | Deployment verification, smoke tests, configuration checks, and rollback readiness. |
| Operations | Logs, metrics, incidents, feedback | Monitoring, recovery testing, defect investigation, and regression for changes. |

This table outlines possible activities; not every Waterfall project restricts testing to the final phase. Requirements reviews, static analysis, unit tests, and test case preparation can still happen early.

### 3.2. Ticket Booking Project Example

Suppose a project is organized into sequential milestones:

- **Requirements milestone:** business approves seat selection, hold duration, payment, and refund rules.
- **Design milestone:** architects define the booking service, payment integration, database, and anti-double-booking mechanism.
- **Implementation milestone:** developers build and integrate components.
- **Testing milestone:** QA runs prepared test suites, checking purchase flows, network failures, concurrency, and access permissions.
- **Release milestone:** the team handles defects, evaluates exit criteria, and deploys.

If the team only discovers during the testing phase that rules for payment after a seat hold expires are unclear, they must circle back to clarify requirements. This can impact design, code, test cases, and the release schedule.

### 3.3. Strengths and Limitations

**Strengths:**

- Milestones and outputs are relatively clear, aiding projects with stable scope.
- Phase-based documentation and approvals support governance, audits, and contracts.
- Straightforward overall planning when work has clear sequential dependencies.
- Can fit tightly regulated environments or formal change-control processes.

**Limitations/risks:**

- System test feedback arrives late if tests are only executed at the end.
- Requirement changes impact many completed artifacts.
- Users may not see the real product until late stages.
- Documentation can fall out of sync with the product if changes are not traced.
- Pressure to finish testing in a compressed window can cause poorly reasoned risk-based cuts.

A sequential model does not automatically produce low quality. Results depend on early involvement, change management, artifact quality, and evidence discipline.

## 4. The V-Model

The V-model illustrates the relationship between specification/design activities on the left branch and test levels on the right branch. At the bottom of the V is coding; thereafter, the system is integrated and verified across progressively larger scopes.

~~~mermaid
flowchart TD
    A["Business needs"] --> B["System requirements"]
    B --> C["Architectural design"]
    C --> D["Detailed component design"]
    D --> E["Coding"]
    E --> F["Component / Unit testing"]
    F --> G["Integration testing"]
    G --> H["System testing"]
    H --> I["Acceptance testing"]
    I --> J["Accepted product"]
    A -. "Basis for" .-> I
    B -. "Basis for" .-> H
    C -. "Basis for" .-> G
    D -. "Basis for" .-> F
~~~

The V shape is a **model of relationships and planning**, not a strict rule forcing every project to have exactly four levels or run all tests in a rigid sequence. Variants of the V-model may use different level names, artifacts, and pairings.

### 4.1. Meaning of the Two Branches

**Left branch — analysis and decomposition:**

- Understand business needs and goals.
- Define system requirements.
- Build architecture and component interfaces.
- Create detailed module/component designs.
- Prepare for coding.

**Bottom of the V — implementation:**

- Write code and produce testable components.
- Create builds, configurations, and data for execution.

**Right branch — integration and evaluation:**

- Check individual components.
- Check communication between components.
- Check the integrated system against requirements.
- Evaluate fitness for business needs and acceptance.

The crucial insight is that **as soon as an artifact is created on the left branch, the team thinks about how to test it on the right branch**. You do not wait for a finished product before asking "what do we test?".

### 4.2. Common Artifact and Test Level Pairings

| Left-Branch Artifact | Question to Clarify | Corresponding Test Level | Ticket Booking Example |
|---|---|---|---|
| Business needs/requirements | Does the solution meet user goals and workflows? | Acceptance testing | Can customers buy tickets, understand statuses, and receive valid tickets? |
| System requirements | Does the system meet specified functions and attributes? | System testing | Are seat selection, holding, payment, and ticket issuance flows correct? |
| Architectural design | Do components communicate and coordinate properly? | Integration testing | Do booking, payment, and ticket services exchange consistent states? |
| Detailed/module design | Does the component implement internal logic and contracts? | Component/unit testing | Do the expiration-check function and seat-hold module handle logic accurately? |
| Source code | Does the implementation follow design and conventions? | Review, static analysis, and appropriate tests | Are there missed error branches, null handling issues, or boundary conditions? |

These pairings represent **common associations**, not absolute one-to-one relationships. A single requirement may need tests at multiple levels; one system-level test may simultaneously provide evidence for multiple requirements.

### 4.3. Planning Tests Alongside Design

When the team analyzes the seat-hold requirement, QA can prepare:

- Questions clarifying start and end timestamps of the hold window.
- Test conditions for available, held, sold, and expired seats.
- Acceptance scenarios for the ticket-buying journey.
- Test data for two customers competing for the same seat.
- Test oracles for uniqueness and order states.
- Environment dependencies: database, payment sandbox, message queue.
- Risks requiring checks at unit, integration, and system levels.

When the architecture is designed, the team adds integration tests for transactions, retries, and events. When module details are defined, developers/QA design unit tests for state logic. Once builds are ready, tests execute at their respective levels.

### 4.4. Why Does the V-Model Help Catch Issues Early?

- Requirements are reviewed before coding, reducing ambiguity.
- Test basis and expected results are prepared prior to execution.
- Integration risks are examined during architectural design.
- Unit/component tests can be designed alongside detailed design.
- Links between requirements and tests support impact analysis when changes occur.
- Stakeholders understand clearly what evidence is required before acceptance.

The V-model **does not automatically guarantee** every defect is found early. If reviews are superficial, the test basis lacks detail, data is unrepresentative, or tests run on the wrong environment, issues can still slip through.

## 5. Verification and Validation in the V-Model

These two terms are closely related but do not correspond identically to the two geometric sides of the V.

- **Verification:** checking whether an artifact/product meets specified requirements and criteria.
- **Validation:** evaluating whether the product fits real-world needs, purpose, and usage context.

Useful shorthand questions:
- Verification: **"Are we building the product right according to spec?"**
- Validation: **"Are we building the right solution for the need?"**

### 5.1. Non-Interchangeable Evidence Pairs

| Activity | Verification Evidence | Validation Evidence |
|---|---|---|
| Requirements review | Requirements are clear, consistent, testable. | Need assumptions are discussed with users/business. |
| Design | Design satisfies defined constraints and interfaces. | Prototype or flow is judged fit for purpose by users. |
| Component test | Module logic matches detailed design. | Usually insufficient to conclude product usability/value. |
| System test | System meets system requirements. | Can support validation if scenarios represent real needs. |
| Acceptance test/UAT | Acceptance criteria are checked. | Representatives confirm solution fits workflows and goals. |
| Pilot/operations | Operational data and behavior meet technical criteria. | Usage feedback and outcomes show whether the problem is solved. |

Do not assume verification lives strictly on the left and validation strictly on the right. Document reviews can both verify requirements and expose mismatched business assumptions; system/acceptance tests can provide evidence for both perspectives.

### 5.2. Example: Spec Met, Yet Need Unfulfilled

A requirement states: "After holding a seat, the UI displays 'Hold successful'." UI tests confirm the exact text appears. However, buyers assume the ticket is already paid for and leave the page.

- **Verification:** the UI meets the specified wording.
- **Validation:** the phrasing fails to help users understand the actual status.
- **Action:** update the criterion to "Seat is held; ticket is not yet paid", add the expiration timer and next step, then retest both the copy and user journey.

This is why teams must gather validation feedback early rather than merely ticking off tests against an outdated specification.

## 6. Test Levels and Their Roles in the V-Model

### 6.1. Component/Unit Testing

Checks individual functions, classes, modules, or isolated components. Typical goals are detecting logic bugs, boundary value handling, state errors, and internal contract issues.

Examples:

- Function determining whether a hold has expired.
- Function calculating total price after discounts.
- Component checking the transition condition from `HELD` to `SOLD`.

**Evidence:** inputs, expected/actual values, assertions, exceptions, code version, and replaced or controlled dependencies.

Limitation: passing unit tests does not prove the database, APIs, queues, or user interactions work properly.

### 6.2. Integration Testing

Checks interactions between two or more components or systems. Scope can cover module-to-database, service-to-message-broker, booking-to-payment, or consumer/provider contracts.

Examples:

- Booking service saves a hold record to the database.
- Payment service emits a success event.
- Ticket service receives the event and issues a ticket.
- Retries do not create duplicate orders or charges.

**Evidence:** request/event IDs, responses, logs/traces, database states, and reconciliation results.

Limitation: integrating a few components does not prove the entire system or user experience works.

### 6.3. System Testing

Checks the integrated system as a whole against system requirements. May include functional, performance, security, resilience, compatibility, and other quality attributes.

Examples:

- Customer selects a seat, holds it, pays, and receives a ticket.
- Two customers cannot buy the same seat.
- System handles timeouts and recovers state.
- Access permissions are enforced across APIs.

### 6.4. Acceptance Testing

Evaluates the system/solution against acceptance criteria, business objectives, or user needs. May be conducted by customers, users, business teams, or authorized representatives; format and scope depend on the organization.

Examples:

- Theater staff confirm the ticketing workflow meets operational rules.
- Customer representatives check reports and ticket-exchange flows.
- Users try tasks and confirm status information is easy to understand.

Acceptance testing does not have to be a "single final test". Acceptance/prototype activities can happen early and repeat per increment.

### 6.5. Quick Comparison Table

| Level | Focus | Failure Example | Typical Participants |
|---|---|---|---|
| Component/unit | Logic and small responsibilities | Seat hold duration miscalculated | Developers, QA |
| Integration | Communication and coordination | Payment event never reaches ticket service | Developers, QA, integration owner |
| System | Integrated system behavior | Payment succeeded but no ticket issued | QA, developers, security/performance specialists |
| Acceptance | Purpose and acceptance criteria | Purchase flow does not fit operations | Product, business, customer/user reps, QA |

Level names vary by organization. What matters is stating the SUT boundary and the question being answered.

## 7. Test Types Are a Different Dimension From Test Levels

Test levels answer **at what scope are we checking**; test types answer **what attribute or behavior are we evaluating**. One level can incorporate multiple test types.

| Test Type | Question | Application Example |
|---|---|---|
| Functional | Is the business behavior correct? | Holding seats, paying, issuing tickets. |
| Performance | Do speed, throughput, and resources meet targets? | Many customers choosing seats during peak hours. |
| Security | Can permissions be bypassed, data leaked, or transactions forged? | Customers cannot read others' orders; callbacks are authenticated. |
| Compatibility | Does it work on supported platforms? | Browsers and mobile devices. |
| Reliability/recovery | How does the system handle failures and recover? | Payment timeouts, retries, and reconciliation. |
| Usability/accessibility | Can users understand and operate it? | Hold-status messages, keyboard navigation, and screen readers. |
| Regression | Did changes break existing working behavior? | Fixing seat holds while ticket cancellation still works. |

For example, **security testing** can run at the component level (permission-check function), integration level (API + identity provider), system level (cross-service access), and acceptance level (data protection workflows in a business context).

## 8. Early Test Planning Following V-Model Logic

A useful plan connects each development artifact with testing questions and expected evidence.

### 8.1. Upon Receiving Needs and Requirements

- Identify user goals and business outcomes.
- Review requirements for clarity, completeness, consistency, and feasibility.
- Clarify terminology, states, exceptions, and timing rules.
- Identify risks: double-selling, double-charging, data loss, information leaks.
- Define acceptance criteria and validation approaches with users/business.
- Build an initial traceability matrix linking requirements, risks, and test conditions.

### 8.2. During Architectural Design

- Review interfaces and contracts between components.
- Identify real dependencies, sandboxes, and mocks.
- Analyze transactions, retries, timeouts, queues, caches, and consistency.
- Plan integration tests and required environments.
- Identify test data, permissions, configurations, and reconciliation methods.

### 8.3. During Detailed Design

- Identify logic, boundary conditions, state transitions, and exceptions.
- Design unit/component tests.
- Define test oracles and test data.
- Review observability, logging, and testability.
- Identify candidates for test automation.

### 8.4. During Coding and Integration

- Run static analysis and code reviews.
- Execute unit/component tests.
- Integrate incrementally, running contract/integration tests.
- Record builds, results, and defects.
- Update tests when requirements/designs change.

### 8.5. During System and Acceptance Testing

- Run system tests based on requirements and risks.
- Test functional and quality attributes.
- Retest defects and run regression on impacted areas.
- Conduct UAT/acceptance against criteria.
- Summarize pass/fail/blocked/not run counts, coverage, and residual risks.
- Present evidence for the release decision.

## 9. Bidirectional Traceability Between Requirements and Testing

**Traceability** shows which requirements have tests, which requirements/risks a test verifies, and what evidence is impacted when something changes.

Abbreviated matrix example:

| Requirement/Design ID | Risk | Test Level | Illustrative Test ID | Evidence |
|---|---|---|---|---|
| REQ-HOLD-01: hold seat within duration | Seat held for wrong duration | Component, system | UNIT-HOLD-01, SYS-HOLD-03 | State, expiresAt, API, and UI |
| REQ-HOLD-02: no duplicate holds | Double-selling a seat | Integration, system | INT-RACE-02, SYS-RACE-01 | Request IDs, DB, and final state |
| ARCH-PAY-01: payment callback | Duplicate charge or ticket | Integration, system | INT-PAY-RETRY-04, SYS-PAY-06 | Payment reference, event ID, ticket records |
| REQ-AUTH-03: protect order data | Another user views order | Component, integration, system | UNIT-AUTH-01, INT-AUTH-03, SYS-AUTH-02 | Role-resource matrix and responses |
| NEED-UX-01: customer understands status | Customer assumes ticket bought while holding | Acceptance/product validation | UAT-UX-01 | Task observation, feedback, and sample limits |

Traceability must be bidirectional:

- **From requirements to tests:** does every critical requirement have suitable evidence?
- **From tests back to requirements/risks:** what does this test provide evidence for; are there tests lacking a clear basis?

Not every row in the matrix needs a separate test at every level. Choose tests based on risk and the boundaries where failures can be observed.

### 9.1. Coverage Is More Than Test Count

Teams can track:
- Requirement coverage: which requirements have linked tests.
- Test execution coverage: which tests have been executed.
- Risk/scenario coverage: which risk scenarios have evidence.
- Code coverage: which code paths/branches were executed.
- Environment/platform coverage: which configurations and platforms were tested.

These measures do not replace each other. 100% code coverage does not prove the oracle is right; 100% requirement linkage does not prove all tests ran; passing in staging does not prove production matches staging.

## 10. Managing Change in Sequential and V-Model Approaches

Requirements and designs can change after reviews, user feedback, newly discovered risks, or technical constraints. When changes occur, the team must assess impacts across both branches.

Example: seat-hold duration changes from 10 minutes to 8 minutes.

1. **Requirements:** update the requirement and reason for change.
2. **Acceptance criteria:** revise timestamps and boundary behavior.
3. **Design:** review server expiry, schedulers, APIs, and UI.
4. **Unit/component tests:** update duration logic tests.
5. **Integration tests:** check database, expiry jobs, and retries.
6. **System tests:** verify booking and payment flows under the new duration.
7. **Acceptance:** confirm the updated workflow still fits customers and operations.
8. **Regression:** check related flows like cancellation, slow payments, and seat release.

If only the UI countdown timer changes while the server still holds for 10 minutes, the product enters an inconsistent state. The traceability matrix helps spot artifacts and tests needing updates.

### 10.1. Change Impact Analysis

When receiving a change request, ask:

- Which requirements changed and why?
- Which designs/modules/services depend on them?
- Which acceptance criteria and test oracles changed?
- Which test cases must be updated, re-run, or added?
- Are existing test data and environments still suitable?
- What new risks emerge?
- Are there backward-compatibility or existing-data impacts?
- Who approves the change and who is accountable for verification?

Never alter documentation or test expected results simply to match the current implementation without a business decision.

## 11. Strengths and Limitations of the V-Model

### Strengths

- Ties testing activities to requirements and design right from the start.
- Encourages defining the test basis, oracles, and acceptance criteria early.
- Strengthens traceability from needs down to evidence.
- Helps forecast needed environments, data, and dependencies.
- Useful for projects needing documentation, formal approvals, and audits.
- Provides a structured basis for planning by test level and accountability.

### Limitations

- Can be applied too rigidly, making teams reluctant to adapt when requirements shift.
- Documentation and traceability matrices can become bureaucratic overhead if not maintained.
- User feedback still arrives late if validation happens only at the end.
- Does not by itself solve dependency issues, unstable environments, or weak test oracles.
- If V-pairings are misinterpreted as strict one-to-one mappings, cross-level tests may be missed.
- Does not automatically guarantee testing time or budget; risk and change management remain necessary.

The V-model is valuable when used as a **way of thinking about correspondence and traceability**, not a rigid diagram forcing every project down a single linear track.

## 12. Comparing Sequential and V-Model Approaches

| Criterion | Sequential Model | V-Model |
|---|---|---|
| Organization | Development phases follow one after another. | Left-branch development phases map to right-branch test levels. |
| Emphasis | Completing phase outputs and handoffs. | Early test planning, criteria definition, and traceability. |
| Test execution timing | May concentrate after implementation, depending on the project. | Tests prepared early; executed as artifacts and system become ready. |
| Test basis | May form phase by phase. | Explicitly tied to each development artifact and corresponding test level. |
| Requirement changes | May force revisiting multiple completed phases. | Impact easier to analyze via traceability matrix, though change costs remain. |
| Best suited for | Relatively stable scope, clear sequential dependencies, explicit docs/approvals. | Projects needing tight links among requirements, design, and tests; high traceability demands. |
| Risks | Late test feedback if testing is pushed to the end. | Can become rigid if treated linearly without change management. |

The V-model can be viewed as a sequential organization emphasizing development–testing relationships. The two are not strictly opposing choices; organizations can combine features tailored to their context.

## 13. Adapting V-Model Thinking in Iterative and Agile/DevOps Models

Modern projects often develop in increments, sprints, or continuous integration flows. That does not invalidate V-model pairings; teams can apply them **within each small slice**.

For example, for each ticket-booking increment:

- Clarify a portion of needs and acceptance criteria.
- Review the design and risks of the changed slice.
- Write unit tests alongside code.
- Run integration tests in the pipeline.
- Test system/acceptance scenarios on an integrated environment.
- Gather user or business feedback.
- Update requirements, tests, and risks for the next increment.

~~~mermaid
flowchart LR
    A["Small need / backlog item"] --> B["Acceptance criteria and risks"]
    B --> C["Design + test design"]
    C --> D["Code + unit tests"]
    D --> E["CI: integration / contract"]
    E --> F["System / acceptance"]
    F --> G["Feedback and monitoring"]
    G --> A
~~~

In CI/CD:
- Unit tests and static checks can run on every commit.
- Contract/integration tests run when components change or before merge.
- System/regression tests run on pipelines or before release.
- Performance/security/resilience tests run based on risk, schedule, or relevant changes.
- Acceptance and validation happen whenever a sufficiently representative build or prototype is ready.

There is no need to run the entire slow test suite on every commit. Define test gates, suite scopes, and selection rationale based on risk.

## 14. Choosing a Model Based on Context and Risk

No single model fits every project. When choosing an organizational approach, consider:

| Factor | Evaluation Question |
|---|---|
| Requirement stability | Are requirements clear and unlikely to change frequently? |
| Business/technical risk | Could failures cause financial loss, data loss, data leaks, or downtime? |
| Regulation and audits | Are formal approvals, records, and traceability required? |
| Dependencies | Are there many partners, APIs, legacy systems, or hard-to-control environments? |
| Feedback capability | Can user feedback be gathered early and often? |
| Automation capability | Are test oracles, data, and environments stable enough to automate? |
| Resources | Does the team have the skills, time, and access to test as planned? |

Examples:
- A contract-driven integration project with stable requirements and heavy audits may use a sequential/V-model plan with clear reviews and approvals.
- A fast-evolving digital product may use sprints/CI while preserving requirement–risk–test traceability and multi-level checks.
- A critical payment system may combine formal approval gates with continuous automated testing and journey validation.

### 14.1. Risk-Based Prioritization in Every Model

Regardless of the model, assess:

1. Consequences if a failure occurs.
2. Likelihood or exposure.
3. Ability to detect the failure before impacting users.
4. Reliability of existing evidence.
5. Cost and information value of the next test.

Do not allocate effort solely by feature count or document order. One concurrency test can matter far more than many low-risk UI tests if double-selling seats carries severe consequences.

## 15. Example V-Model Test Plan for a Feature

### 15.1. Scope and Requirements

Feature: seat holding and ticket purchase.

- REQ-01: Customers can hold an available seat for 10 minutes.
- REQ-02: One seat cannot have two active holds simultaneously.
- REQ-03: Duplicate payment callbacks do not create duplicate orders/charges/tickets per business rules.
- REQ-04: Customers clearly see hold and payment statuses.
- REQ-05: Users cannot view another customer's orders or tickets.

### 15.2. Linking Artifacts and Testing

| Artifact | Left-Branch Activity | Right-Branch Test Activity | Expected Evidence |
|---|---|---|---|
| Needs/REQ-04 | Review journey and status copy | Acceptance/usability test | Users understand holding differs from buying |
| System reqs REQ-01/02/05 | Review states, permissions, duration | System/security test | API/UI/DB, permission matrix |
| Architecture REQ-03 | Review payment callback, retry, transaction | Integration test | Event ID, payment reference, states |
| Component design | Review state transitions and boundaries | Component/unit test | Expected/actual, test logs |
| Source code | Code review, static analysis | Unit and relevant automated tests | CI results, commits |

### 15.3. Illustrative Entry/Exit Criteria

**Entry criteria for system testing:**
- Build has a clear version and passed smoke tests.
- Required services and databases are operational.
- Test data, role-based accounts, and sandboxes are ready.
- Acceptance criteria and test oracles are agreed upon.

**Exit criteria for release review:**
- High-risk scenarios have results or documented exceptions.
- Blocker/critical defects have clear disposition decisions.
- Related retests and regression tests are complete.
- Blocked/not run tests, environment gaps, and residual risks are reported.
- Monitoring, rollback/disable plans, and accountable owners are clear.

These are illustrative examples, not universal pass thresholds. Exit criteria must be agreed upon by authorized stakeholders before evaluation.

## 16. Common Pitfalls

| Pitfall | Consequence | Better Practice |
|---|---|---|
| Waiting until the test phase to read requirements | Late discovery of ambiguities, higher fix costs. | Review requirements and prepare test basis early. |
| Interpreting V-model as testing starts only after code | Missing early reviews, test design, and validation. | Plan testing alongside artifact development. |
| Treating V-model pairings as 1-to-1 mappings | Missing cross-level tests and multi-level evidence for a requirement. | Use traceability across requirements, risks, and tests. |
| Equating verification with validation | Tests passing spec are mistaken for a user-fit product. | State distinct questions and evidence for each perspective. |
| Treating acceptance testing as a final UI check | Neglecting business workflows, operations, and customer criteria. | Identify acceptors, goals, and UAT scope. |
| Not updating tests when requirements change | Stale expected results, false fails/passes. | Run change impact analysis and update traceability. |
| Using documentation instead of execution evidence | Unknown actual system behavior. | Combine reviews, test runs, logs, and reconciliation. |
| Running only E2E tests, skipping unit/integration | Slow tests, poor isolation, missed fine-grained logic. | Tier tests by risk and desired feedback speed. |
| Assuming V-model fits every project | Rigid processes, slow response to change. | Choose and adapt the model to context. |

## 17. Practice Exercise

### Scenario

An e-commerce store builds a payment gateway integration. The team chooses the V-model and has these artifacts:

- Need: customers pay quickly and know whether the transaction succeeded.
- System requirement: each payment request is recorded only once.
- Architecture: checkout service sends requests to the payment provider; callbacks update order status.
- Detailed design: callback verification function and status update function.
- Build: unit tests pass, but duplicate-callback integration tests have not run because the sandbox is unstable.

During user trials, some users click pay again after seeing no immediate feedback on a slow network.

**Tasks:**

1. Identify suitable artifact–test level pairings on each branch of the V.
2. Distinguish verification and validation in this scenario.
3. Propose a test condition and expected result for duplicate callbacks.
4. List the evidence gaps caused by blocked integration tests.
5. Propose next actions before making a release decision.

### Suggested Solution

| Artifact | Level/Evidence |
|---|---|
| Need for customers to know transaction status | Acceptance/validation: task trials observing how users interpret status. |
| Requirement to record each payment once | System testing and acceptance criteria: E2E behavior check, not just UI. |
| Architecture checkout–provider–callback | Integration test: verify contracts, retries, idempotency, and status updates. |
| Detailed design of verification/update functions | Component/unit test: signatures, valid states, boundaries, and errors. |

**Verification:** passing unit tests supports conclusions about logic within the test scope; it is insufficient to prove duplicate callbacks across real integration are handled properly.

**Validation:** users clicking again because they cannot tell the status shows the solution poorly satisfies the need for clear outcome feedback; status messaging and lookup need improvement.

**Test condition:** resending the same callback or idempotency key after the initial request was processed by the provider but the client lost the response.

**Expected result:** only one valid transaction exists for the request; order status is queryable; no duplicate charges/tickets are created; client response stays consistent with the contract.

**Actions:** restore the sandbox or build a representative fault-injection environment; run duplicate-callback integration/system tests; update status UI and re-validate with users; evaluate residual risk before release review. Never treat `blocked` as `pass`.

## 18. Checklist for Applying Sequential and V-Model Approaches

### Planning and Requirements

- [ ] Are goals, scope, users, and risks defined?
- [ ] Do requirements have verifiable acceptance criteria and test oracles?
- [ ] Are left-branch artifacts reviewed with clear versioning?
- [ ] Are the test basis and test conditions prepared before execution?

### Design and Testing

- [ ] Are requirements/design properly linked to test levels?
- [ ] Do component, integration, system, and acceptance tests have clear boundaries?
- [ ] Are functional/non-functional test types chosen by risk?
- [ ] Are data, environments, dependencies, and expected results ready?
- [ ] Do verification and validation have distinct questions/evidence, even when sharing activities?

### Changes and Decisions

- [ ] Do requirement changes trigger impact analysis and traceability updates?
- [ ] Do defects receive appropriate retesting and regression?
- [ ] Are blocked/not run tests and environment limitations documented?
- [ ] Are exit criteria and residual risks reviewed before release?
- [ ] Is there an accountable decision owner and a post-release monitoring plan?

## 19. Key Takeaways

The **sequential model** arranges development phases one after another. The **V-model** clarifies the relationship between requirements/design artifacts on the left branch and test levels on the right branch, encouraging early preparation of the test basis, criteria, and evidence.

Common pairings link needs to acceptance testing, system requirements to system testing, architecture to integration testing, and detailed design to component/unit testing. These are guiding relationships, not rigid one-to-one mappings. Each requirement may need multiple tests across levels; each test must have clear boundaries, oracles, and limitations.

Before starting or closing any phase, ask: **"What artifact is being produced, which test level will provide evidence for it, how have user needs been validated, and what risks remain untested?"**
