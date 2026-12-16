# Relationship Between Development Activities and Testing Activities

A team developing a ticket booking application may complete the seat-selection UI, seat-hold API, and payment service right on schedule. However, if testing only starts at the end of the project, the team might discover that two customers can hold the same seat simultaneously, a late payment callback puts an order into the wrong state, or the departure time is displayed in the wrong time zone. These issues do not live in a single line of code: they can stem from requirements, design, service contracts, data, configuration, and operations.

Therefore, **testing activities need to be integrated with development activities throughout the Software Development Life Cycle (SDLC)**. When the team clarifies needs, testers can spot ambiguities; when designing the architecture, the team can evaluate testability and integration risks; during coding, reviews and unit tests provide early feedback; and during deployment, smoke tests and monitoring verify behavior in the live environment.

This lesson belongs to the **Testing in the SDLC** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The focus is on the relationship between each development activity and its corresponding testing activity, how to collaborate across lifecycle models, how to maintain continuous feedback, and how to use evidence for risk-based quality management.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the SDLC and the role of testing throughout the entire development lifecycle.
2. Map development activities such as requirements analysis, design, coding, integration, deployment, and operations to appropriate testing activities.
3. Distinguish between **SDLC phases**, **testing activities**, and **test levels**.
4. Describe the relationship between development and testing in sequential, V-model, iterative/incremental, Agile, and DevOps models.
5. Explain how to apply shift-left and shift-right practices while maintaining quality control.
6. Identify roles, work products, handoff points, and feedback loops among developers, testers, product, operations, and stakeholders.
7. Establish traceability, entry/exit criteria, and test evidence for each piece of work.
8. Analyze a running example to propose suitable testing activities at each point in a project.

## 2. What Is the SDLC and Where Does Testing Fit?

The **SDLC** is the way activities are organized to create, change, release, and maintain a software system. Depending on the organization and model, these activities may include:

- Discovering problems, needs, and feasibility.
- Eliciting, analyzing, and managing requirements.
- Designing architecture, interfaces, data, and components.
- Coding and checking changes.
- Integrating components and services.
- System testing and acceptance evaluation.
- Packaging, deploying, and releasing.
- Operating, monitoring, supporting, fixing defects, and improving.

**Software testing** produces evidence about quality and helps detect deviations from requirements, criteria, or fitness for use. Testing encompasses analysis, design, preparation, execution, result evaluation, and reporting; it is not merely the act of running a program.

A problematic misconception is treating testing as a stage that begins only after coding is complete. Organizing work that way delays feedback: by the time an ambiguous requirement or hard-to-test design is uncovered, many dependent parts may already be built. In practice, a team can test or evaluate a work product **as soon as that work product is created**: requirements can be reviewed, designs can be analyzed, and code can be statically checked and executed via unit tests.

### 2.1. Development and Testing Jointly Produce Evidence

| Development Activity | Quality Question | Appropriate Testing/Evaluation Activity |
|---|---|---|
| Needs discovery | Does the solution solve the right problem? | Interviews, observation, prototype trials, needs validation |
| Requirements analysis | Are requirements clear, complete, consistent, and verifiable? | Requirements review, risk analysis, creating acceptance criteria |
| Design | Do the architecture and data flow meet requirements? | Design review, interface analysis, threat modeling, test design |
| Coding | Does the code implement the right logic and standards? | Code review, static analysis, unit/component tests |
| Integration | Do components exchange data and coordinate properly? | Integration tests, contract tests, dependency failure checks |
| System building | Does the overall behavior meet requirements? | System tests, end-to-end tests, non-functional testing |
| Acceptance | Does the product fit needs and acceptance criteria? | Acceptance tests, UAT, operational acceptance |
| Deployment/operations | Does the release operate safely in the real environment? | Smoke tests, canary verification, monitoring, planned recovery testing |

Activities do not necessarily happen in a straight line or get performed by different people. Developers can write unit tests; testers can review requirements; product owners can participate in acceptance testing; operations can provide recovery scenarios. What matters is that **responsibilities and evidence are clearly defined**, not that a specific job title holds a monopoly on testing.

### 2.2. Any Work Product Can Be Evaluated

A work product is not just executable software. It can be:

- User stories, requirements, acceptance criteria.
- Architecture diagrams, API designs, data models.
- Source code, configurations, deployment scripts.
- Test suites, test data, test scripts, and operational documentation.
- Installation packages, container images, releases.
- Dashboards, runbooks, and incident response guides.

For example, if an API contract defines the `amount` field as an integer in VND while the client design interprets `amount` as a decimal in thousands of VND, the team can catch the mismatch when reviewing the contract **before both sides complete integration**.

## 3. Linking Each Development Activity to Testing

### 3.1. Needs Discovery and Scope Definition

During discovery, the team investigates users, problems, goals, constraints, and the value to be delivered.

Appropriate testing/evaluation activities:

- Interviewing and observing users in real-world contexts.
- Testing prototypes or process models to detect misunderstandings early.
- Identifying critical tasks and user success criteria.
- Assessing initial risks: financial, personal data, safety, downtime, and compliance.
- Checking the feasibility of quality targets.

**Linked outputs:** need hypotheses, user groups, user journeys, validation criteria, risk lists, and open questions. These outputs become the basis for requirements and test planning.

For example, users booking tickets need to know the **local time at the departure station**, not just a valid timestamp. This discovery can change time-display requirements and time-zone test scenarios.

### 3.2. Requirements Analysis and Specification

The team analyzes functionality, business rules, data, interfaces, performance, security, and other constraints.

Appropriate testing activities:

- Reviewing requirements for clarity, completeness, consistency, and testability.
- Breaking large requirements down into test conditions and acceptance criteria.
- Identifying test oracles, actors, preconditions, outcomes, and exceptions.
- Analyzing risks to prioritize critical conditions.
- Designing early test cases, data, and verification methods.
- Clarifying vague terms like "fast", "secure", "easy to use", and "immediately".

**Linked outputs:** reviewed requirements, resolved questions, acceptance criteria, initial traceability matrix, test conditions, and risk lists.

If a seat-hold rule states "seats are held for 10 minutes" without specifying whether confirmation is allowed at the exact 10-minute mark, a requirements review can catch the gap before coding. The team needs to lock down the boundary before writing expected results for test cases.

### 3.3. Architectural and Detailed Design

Design activities define components, interfaces, data, states, security, and how services coordinate.

Appropriate testing/evaluation activities:

- Reviewing architecture diagrams, data flows, and state models.
- Checking API contracts, data types, timeouts, retries, and error handling.
- Analyzing testability: can states be observed, data created, time controlled, and environments reset?
- Threat modeling and permission reviews.
- Designing integration tests, system tests, and non-functional tests from identified dependencies.
- Building mocks/stubs or test harnesses when components need isolation.

**Linked outputs:** design decisions, interface contracts, state diagrams, architectural risks, integration test plans, and planned test scenarios.

For example, the design must ensure two customers cannot confirm the purchase of the same seat. If there is only a "read available seat then write booking" sequence without concurrency protection, an architecture review can require clarifying data or transaction constraints before implementation.

### 3.4. Coding and Component Checking

Developers implement the design into source code and configuration.

Appropriate testing activities:

- Code review against requirements, coding standards, and risks.
- Static analysis, linting, type checking, and appropriate bug scanning.
- Unit tests for functions/logic rules.
- Component tests with mocked dependencies or test doubles.
- Checking errors, exceptions, boundary data, and conditional branches.
- Running automated tests in CI when changes are submitted.

**Linked outputs:** reviewed code, static analysis results, unit/component test reports, builds, and logged defects.

For example, a ticket pricing formula can be tested at the unit level with values below, at, and above a promotional threshold. Low-level tests run fast and help pinpoint deviations close to the logic that caused them.

### 3.5. Component and Service Integration

Once individual components are created, the team connects APIs, databases, queues, external services, and dependent systems.

Appropriate testing activities:

- Integration testing between components.
- Contract testing to verify data exchange structures and expectations.
- Checking mapping, units, formatting, permissions, and states.
- Simulating timeouts, network failures, retries, and duplicate or out-of-order messages.
- Testing transactions, consistency, and concurrency handling.

**Linked outputs:** contract/integration test results, logs/traces, data state evidence, and integration defect lists.

A payment function may pass unit tests yet still fail when receiving duplicate callbacks from a payment gateway. Only integration testing observes how the payment, order, and inventory services coordinate under that condition.

### 3.6. System Testing

Once components are integrated into a system, the team evaluates overall behavior in a defined environment and configuration.

Appropriate testing activities:

- Functional testing against requirements and user flows.
- End-to-end testing across components.
- Performance, load, endurance, and resilience testing against requirements.
- Security, authorization, compatibility, usability, and accessibility testing.
- Regression testing based on change impact.
- Verifying data, logs, states, and notifications across the entire flow.

**Linked outputs:** system test reports, non-functional measurement results, defects, RTM, and residual risk assessments.

System testing requires an environment suited to its objectives. For instance, performance testing on a local machine does not prove the system handles production load; conclusions must be tied to the documented configuration, data, load, and measurement method.

### 3.7. Acceptance and Usage Validation

Acceptance evaluates the product against acceptance criteria and business purpose. Participants may include the product owner, domain experts, user representatives, or operations.

Appropriate activities:

- Acceptance testing against approved criteria.
- User Acceptance Testing (UAT) in a business task context.
- Operational acceptance: backups, monitoring, permissions, runbooks, recovery, and support.
- Checking contractual or industry-specific regulatory requirements if applicable.
- Collecting feedback, observing tasks, and assessing unverified limitations.

**Linked outputs:** acceptance sign-off records, UAT results, acceptance/risk decisions, and lists of open conditions.

UAT does not replace technical testing. A user may complete a sample transaction, but that alone does not prove the system is free of race conditions or can handle high load.

### 3.8. Deployment, Release, and Operations

After release, the product runs in the live environment with real data, load, users, and dependencies.

Appropriate testing/evaluation activities:

- Verifying deployment, configuration, and post-release smoke tests.
- Canary or progressive delivery with defined observation criteria.
- Synthetic monitoring and scheduled checks of critical journeys.
- Tracking logs, metrics, traces, errors, latency, and user behavior.
- Testing backup/restore, failover, and recovery according to approved plans.
- Incident analysis, post-incident reviews, and adding regression tests.

**Linked outputs:** release verification, dashboards, alerts, incident reports, operational data, and new test cases derived from incidents.

Production monitoring does not mean arbitrarily running destructive actions on real data. Operational testing must have an appropriate scope, authorization, recovery plan, and safety conditions.

## 4. Development–Testing Map Across the SDLC

| Development Activity | Work Product | Parallel Testing/Evaluation Activity | Evidence/Output |
|---|---|---|---|
| Needs discovery | Problem statement, user journey, prototype | User research, task trials, risk analysis | Validated needs, UX issues, risks |
| Requirements analysis | Requirement, user story, acceptance criteria | Requirements review, testability check, test analysis | Requirements review, resolved questions, test conditions |
| Design | Architecture, API/schema, state model | Design review, threat modeling, test design | Review findings, contract test design, risk assessment |
| Coding | Source code, configuration | Code review, static analysis, unit/component tests | Review approval, analysis report, test results |
| Integration | Integrated services, database, messaging | Integration/contract tests, fault injection | Integration report, traces/logs, defects |
| System building | Deployable build | System, end-to-end, non-functional, regression tests | System report, performance/security evidence |
| Acceptance | Release candidate, user documentation | Acceptance/UAT/operational acceptance | Sign-off, open risks, acceptance record |
| Release | Release package, deployment config | Deployment check, smoke/canary verification | Release evidence, rollback readiness |
| Operations | Logs, metrics, incidents, user feedback | Monitoring, synthetic tests, recovery tests, incident learning | SLO/operational report, post-incident actions |

Some activities can repeat across multiple rows. For example, regression testing runs after defect fixes at the component, integration, or system level, or after a release. The table illustrates common relationships, not a rigid schedule for every project.

## 5. The V-Model: Linking Development Activities to Testing

The **V-model** illustrates the relationship between specification/design activities on the development branch and test levels on the verification/evaluation branch. The core idea is **thinking about how to test when defining requirements and design**, rather than waiting until code exists.

~~~mermaid
flowchart TB
    A["User needs and requirements"] --> B["System requirements"]
    B --> C["Architectural design"]
    C --> D["Component design"]
    D --> E["Coding"]
    E --> F["Unit / Component test"]
    F --> G["Integration test"]
    G --> H["System test"]
    H --> I["Acceptance test / UAT"]
    I --> J["Acceptance and release"]
    A -. "Validate needs" .-> I
    B -. "System criteria" .-> H
    C -. "Interfaces and interactions" .-> G
    D -. "Component logic" .-> F
~~~

Common pairings are described as:

| Development-Side Activity | Typical Corresponding Testing Activity | Key Question |
|---|---|---|
| User needs and requirements | Acceptance test/UAT | Does the product serve its intended purpose? |
| System requirements | System test | Does the complete system meet specified requirements? |
| Architectural design | Integration test | Do components coordinate properly across interfaces? |
| Component/detailed design | Unit/component test | Does the component logic meet the design? |
| Source code | Review, static analysis, and appropriate tests | Are there structural/logic defects detectable early? |

**The V-model is a conceptual model, not an absolute one-to-one mapping rule.** UAT can verify both system requirements and business needs; integration testing can start as soon as two components exist; unit tests can be written before code under TDD. Many modern projects combine V-model thinking with short iterations and automation.

### 5.1. Benefits of Early Test Design

- Uncovering ambiguous requirements when clarification costs are still low.
- Creating test oracles and data before implementation.
- Designing architecture with observation points and testability.
- Identifying environment, account, data, and external service dependencies early.
- Reducing the risk of discovering integration defects too late.
- Establishing clear criteria to decide readiness for each piece of work.

Early test design does not mean writing every script before coding. You can start with reviews, test conditions, acceptance criteria, and a data plan, then refine details as understanding of the solution grows.

## 6. Testing Across SDLC Models

The relationship between development and testing varies with how the lifecycle is organized. Regardless of the model, testing still needs clear objectives, evidence, and feedback.

### 6.1. Sequential Model (Waterfall)

In a sequential approach, phases are typically organized into large steps: requirements → design → build → test → deploy.

Testing can participate early through requirements reviews and test design, while system test execution typically occurs after the software is built/integrated.

**Strengths:** milestones, documentation, and handoffs can be clear; suited to projects with relatively stable requirements and processes requiring phase-gate approvals.

**Risks:** if the team treats testing solely as a final phase, requirement/design deviations may be discovered late; major changes afterward require costly rework and retesting.

### 6.2. V-Model

The V-model emphasizes planning and designing tests alongside analysis and design. Test levels on the right branch provide evidence for work products on the left branch.

**Suited when:** tight traceability, clear criteria and records are needed, or milestone-based control or acceptance is required.

**Limitations:** if applied mechanically, the team may produce extensive documentation with little real feedback; tests and artifacts must be updated when requirements and architecture change.

### 6.3. Iterative and Incremental Models

The product is developed through multiple iterations or increments. Each cycle may include analysis, design, coding, testing, and feedback.

For example, the first iteration delivers trip search; the next adds seat selection; a later one adds payment and e-tickets. Each increment needs testing within its own scope as well as regression testing of existing functionality.

**Benefits:** early feedback, ability to adjust requirements, and testing deliverable slices.

**Challenges:** accumulating test debt, broad regression scope, shared data, and dependencies between increments. The test suite and traceability must be maintained across cycles.

### 6.4. Agile and Scrum

In Agile, teams work in short iterations, prioritize valuable slices, communicate frequently, and adapt to change. Testing happens within each backlog item/sprint rather than waiting for a separate "testing sprint" at the end.

Common activities:

- Refinement: reviewing stories, acceptance criteria, and testability.
- Planning: identifying risks, test effort, environments, and completion criteria.
- During the sprint: developers write unit tests, testers analyze and test, and the team reviews integration.
- Definition of Done (DoD): defining the minimum evidence required to consider an item complete.
- Sprint review: product owner/stakeholders evaluate the increment.
- Retrospective: improving the process based on defects, blocked tests, and feedback.

**Agile does not mean abandoning documentation or testing.** Documentation can be lean and live alongside the product; high-risk, contractual, or compliance requirements still require commensurate records and evidence.

### 6.5. DevOps and Continuous Delivery

DevOps strengthens collaboration between development and operations, automating the build–test–release–monitor flow.

A pipeline may include:

~~~text
Commit / Pull Request
        |
        v
Build + lint + static analysis
        |
        v
Unit / component tests
        |
        v
Integration / contract tests
        |
        v
Package + security checks
        |
        v
Deploy to test / staging
        |
        v
System smoke + selected regression
        |
        v
Approval / release policy
        |
        v
Canary / production rollout
        |
        v
Monitoring + feedback + incident learning
~~~

Real pipelines may parallelize stages, tier checks by duration and risk, or include manual approval gates. Heavy end-to-end tests should not be run on every commit if they are too slow or unstable; teams need appropriate test tiers and mechanisms to run deeper tests before release.

### 6.6. Comparing Testing Across Models

| Model | Development Cadence | Typical Testing Approach | Key Management Focus |
|---|---|---|---|
| Waterfall | Large, sequential phases | Early reviews, test plan, milestone-based system/UAT | Late discovery risk, change management |
| V-model | Specs/design linked to test levels | Tests designed in parallel with each specification layer | Traceability, criteria, and evidence |
| Iterative/Incremental | Multiple cycles, each adding functionality | Testing within each increment, continuous regression | Incremental integration, regression debt |
| Agile/Scrum | Short sprints, evolving backlog | Testing per story, DoD, reviews, and retrospectives | Cross-functional coordination, testability, regression |
| DevOps/Continuous Delivery | Pipelines and frequent releases | Multi-layered automation, canary, monitoring | Pipeline reliability, operations, production feedback |

No model automatically guarantees quality. Outcomes depend on how the team applies it, alignment with risk, team skills, tooling, and testing discipline.

## 7. Shift-Left and Shift-Right

### 7.1. Shift-Left: Moving Testing Activities Earlier

**Shift-left** is the practice of bringing defect detection and prevention activities earlier in the lifecycle:

- Reviewing requirements before design.
- Designing acceptance criteria and test conditions during refinement.
- Reviewing architecture, APIs, and threat models before integration.
- Code reviews, static analysis, and unit tests during development.
- Running automated checks directly in CI.

The benefit is fast feedback and reducing the gap between where a deviation is introduced and where it is detected. However, shift-left does not mean every issue can be found before running the system; some defects only surface during integration, realistic load, or real user behavior.

### 7.2. Shift-Right: Gathering Evidence Post-Deployment

**Shift-right** brings checking/evaluation into near-real or controlled production environments:

- Monitoring and synthetic transactions.
- Canary releases and tracking metrics before expanding rollout.
- Feature flags to toggle feature exposure.
- Planned safety testing for recovery, failover, or resilience.
- Analyzing feedback, support tickets, and incidents.

Shift-right uncovers conditions that cannot be fully simulated in staging, but it requires risk controls, authorization, data protection, rollback, and incident response plans. Never use real customers as uncontrolled test subjects.

### 7.3. Two Complementary Directions

| Shift-Left | Shift-Right |
|---|---|
| Focuses on early prevention/detection | Focuses on observing operational behavior |
| Requirements, design, code reviews, unit/integration tests | Monitoring, canary, synthetic checks, incident learning |
| Feedback close to when the change is made | Feedback from real usage conditions |
| May lack production data and complexity | Carries risk of impacting real users and data |

A strong strategy combines both: reducing risk before release and learning from operational evidence to improve requirements, designs, and test suites.

## 8. Testing Activities Across the Lifecycle

Testing is typically organized into interconnected activities that can repeat within each sprint or increment:

1. **Test planning:** defining objectives, scope, approach, resources, schedule, risks, and criteria.
2. **Test monitoring and control:** tracking progress, results, risks, and changes, and adjusting the plan.
3. **Test analysis:** examining the test basis to identify and prioritize test conditions.
4. **Test design:** turning conditions into test cases, test data, oracles, and expected results.
5. **Test implementation:** preparing procedures, scripts, fixtures, environments, and data.
6. **Test execution:** running tests, recording actuals, comparing against expecteds, classifying results, and logging defects.
7. **Test completion:** summarizing evidence, reporting results, archiving test assets, and capturing lessons learned.

Not every project executes seven strictly sequential steps. For instance, in a short sprint, analysis and design may occur during refinement; execution runs automatically many times; and completing a single story does not mean testing for the entire product is finished.

### 8.1. Feedback Loops Between Development and Testing

~~~mermaid
flowchart LR
    A["Requirement / change"] --> B["Review and test analysis"]
    B --> C["Design and coding"]
    C --> D["Unit / static checks"]
    D --> E["Integration and system tests"]
    E --> F["Evidence evaluation"]
    F --> G["Bug fix / requirement adjustment"]
    G --> B
    F --> H["Controlled release"]
    H --> I["Monitoring / feedback"]
    I --> G
~~~

Feedback loops do not flow solely from testers back to developers. A defect may reveal an ambiguous requirement for product/BA to resolve; a production issue may prompt operations and architects to alter the design; an irreproducible test may call for improved logging or observability.

### 8.2. Distinguishing Activities, Levels, and Types of Testing

Three classifications are frequently confused:

- **Testing process activities:** planning, analysis, design, implementation, execution, completion.
- **Test levels:** component/unit, integration, system, acceptance.
- **Test types/characteristics:** functional, performance, security, usability, compatibility, regression, exploratory, confirmation, etc.

For example, an integration performance test is still at the **integration level**, of a **non-functional type (performance)**, and carried out during the **test execution** activity. These three groups of terms should not be treated as interchangeable phases.

## 9. Roles and Team Collaboration

Quality is a shared responsibility. Assignments vary by organization, but it must be clear who provides the test basis, who executes, and who makes decisions.

| Role | Contribution to Development | Contribution to Testing/Quality |
|---|---|---|
| Product Owner/Product Manager | Clarifies goals, scope, and priorities | Confirms acceptance criteria, joins validation and business decisions |
| Business Analyst | Analyzes rules and requirements | Reviews testability, clarifies expected results, maintains traceability |
| Architect/Designer | Designs architecture, interfaces, and data | Reviews testability, integration risks, security, and recovery |
| Developer | Implements code, config, and defect fixes | Code review, static analysis, unit/component tests, aids investigation |
| Tester/QA | Risk analysis and quality perspective | Designs, executes, evaluates, reports, and advises on scope |
| Operations/SRE | Deploys, operates, monitors | Operational acceptance, monitoring, resilience, and incident learning |
| Security/Domain specialist | Defines specialized requirements | Threat/risk reviews, specialized testing, and criteria sign-off |
| User representative | Provides context and needs | Performs task trials, UAT/usability, and gives feedback |

Testers are neither the sole "owners of quality" nor passive recipients waiting for a finished product to hunt for bugs. Developers are responsible for checking their changes; product must clarify needs; operations must provide feedback on operational conditions.

### 9.1. What Should Accompany a Handoff?

When a piece of work moves from design to development, or from development to testing, it should include:

- Requirement/issue ID and effective version.
- Scope of changes and affected components.
- Acceptance criteria and resolved questions.
- Build/commit, configuration, feature flags.
- Instructions for data and environment setup.
- Tests already run, results, and known limitations.
- Open defects, workarounds, and risks.

A handoff consisting solely of "it's done, please test" usually lacks the context needed for testers to know expected behavior and pick the right scope.

## 10. Running Example: Developing a Train Ticket Booking Feature

Suppose a team builds a feature for searching trips, selecting seats, holding reservations, paying, and receiving e-tickets. The system includes web/mobile clients and inventory, booking, payment, and notification services. The following requirements are **assumptions used for this lesson**, not universal rules for all booking systems.

### 10.1. Key Requirements and Risks

| ID | Assumed Requirement | Risk if Violated |
|---|---|---|
| R-01 | A seat is held for 10 minutes; at or after expiration, an unpaid booking cannot be confirmed | Seat held past expiration, blocking other buyers or confirming an invalid seat |
| R-02 | One seat on a trip cannot be successfully sold to two bookings | Double-selling a seat |
| R-03 | Retrying with the same idempotency key does not create a second charge or ticket | Duplicate charging or duplicate ticket issuance |
| R-04 | Ticket price 450,000 VND, service fee 20,000 VND; SAVE10 gives 10% off ticket price, capped at 30,000 VND | Miscalculated payment amount |
| R-05 | Customers can only view tickets belonging to their own account, unless explicitly authorized by role | Exposure of passenger data |
| R-06 | Trip search achieves p95 ≤ 2 seconds at 100 requests/second for 10 minutes on the agreed environment | Sluggish experience, inability to meet load |
| R-07 | Departure time is displayed accurately in the designated local time zone | Passenger misreads time and misses the trip |

R-01 through R-07 should be added to the test basis, risk register, and traceability matrix. If the owner changes the hold duration, pricing formula, or load threshold, affected tests must undergo impact assessment.

### 10.2. Which Testing Activities Follow Each Development Activity?

| Development Stage | Team Activity | Parallel Testing/Evaluation Activity | Artifacts to Retain |
|---|---|---|---|
| Discovery | Customer interviews, mapping purchase journey | Prototype trials, observing time and price comprehension | UX issues, task criteria, risks |
| Requirements | Finalize R-01…R-07 | Review expiration conditions, retries, permissions, p95 | Acceptance criteria, open questions |
| Design | Select inventory/payment coordination | Review state model, API contracts, concurrency, idempotency | Diagrams, contracts, test design |
| Coding | Write pricing logic, hold-expiration checks | Unit tests, code reviews, static analysis | Test reports, review findings |
| Integration | Connect booking with inventory and payment | Integration/contract tests, duplicate callbacks, timeouts | Logs/traces, final states, defects |
| System | Complete ticket purchase flow | E2E, security, performance, timezone, regression | System test report, measurement evidence |
| Acceptance | Prepare release candidate | UAT and operational acceptance | Sign-off records, residual risks |
| Release | Partial rollout | Smoke/canary, error and latency tracking | Release verification |
| Operations | Customer support and incident response | Monitoring, synthetic checks, post-incident tests | Incident learning and new regression tests |

### 10.3. Catching Deviations Right at Requirements

In requirement R-01, if the phrase "held for 10 minutes" does not specify behavior at the exact expiration timestamp, the tester logs a question:

**Q-01:** If held at 10:00:00 UTC, is a confirmation attempt at 10:10:00 UTC accepted?

The business owner confirms: at the exact expiration mark, the hold has expired. The team updates the acceptance criteria and design:

| Test ID | Confirmation Time | Expected |
|---|---|---|
| TC-HOLD-01 | 10:09:59 UTC | Can proceed with confirmation if other conditions are met |
| TC-HOLD-02 | 10:10:00 UTC | Cannot confirm an expired seat hold |
| TC-HOLD-03 | 10:10:01 UTC | Cannot confirm |

The team can review the timing condition before coding; developers write unit tests using a fake clock; integration tests verify inventory releases the seat back to available. This illustrates a single requirement verified at multiple stages and levels.

### 10.4. Catching Issues in Design and Integration

During design review, the tester/architect asks: "What if two customers read the seat status as available before either writes a booking?". The team realizes application-layer status checks are insufficient. The design needs a mechanism ensuring only one transaction succeeds in confirming the same seat/trip.

During integration, a test fires two nearly simultaneous requests and checks:

- At most one booking is confirmed for that seat.
- Two valid tickets do not exist for the same seat/trip.
- The other request receives a contract-compliant response.
- Inventory and booking states remain consistent.

A unit test on the seat-availability check function cannot replace a concurrency test at the integration level.

### 10.5. Catching Issues in Operations

Post-release, dashboards show trip-search latency spiking during peak hours. The team investigates metrics, traces, and configuration; after fixing the issue, they add performance tests and alert conditions to the pipeline/monitoring. If the incident involves caching or realistic data, test data and staging environments must also be reviewed to improve representativeness.

The testing lifecycle does not end at sign-off. **Operational evidence feeds back into requirements analysis, design, test cases, and future release decisions.**

## 11. Environments, Data, and Tools Across the SDLC

### 11.1. Development and Testing Environments

Common environments include:

- **Local/developer:** running unit/component tests and fast checks on changes.
- **CI:** automated environment for builds, static checks, and repeatable tests.
- **Integration:** connecting test components or services.
- **Staging/pre-production:** near-production configuration for system and release candidate verification.
- **Production:** live environment; checks/monitoring governed by authorization, scope, and safety controls.

Not every project has all these environments or uses identical names. What matters is documenting **which environment represents which conditions** and the limits of any conclusions drawn.

### 11.2. Test Data Management

Data must fit the test conditions:

- Typical valid data to verify main flows.
- Boundary and invalid data to test constraints.
- Before/after states to test state transitions.
- Different accounts and roles to test authorization.
- Concurrent/repeated data to test race conditions and idempotency.
- Data of representative volume and distribution for performance testing.

There must be ways to seed/reset data, isolate tests, control shared data, and protect sensitive data. If a test fails due to a faulty fixture or data mutated by another test, it may be an environment/test-artifact issue rather than a product defect.

### 11.3. Tools Should Support the Process, Not Replace Thinking

A team may use:

- Requirements, backlog, and traceability tools.
- Test case/test run management systems.
- Code review, static analysis, and security scanning tools.
- Unit, API, integration, UI, and performance testing frameworks.
- CI/CD pipelines for event-driven checks.
- Logs, metrics, traces, and dashboards for post-release investigation.

Tools help automate repetition, store evidence, and share status. They do not automatically determine correct requirements, reliable expected results, or which risks matter most. Those decisions require people with domain and technical expertise.

## 12. Entry and Exit Criteria for Testing Activities

### 12.1. Entry Criteria

Before starting a testing activity, define minimum conditions suitable for the scope, such as:

- Versioned test basis and acceptance criteria are clear.
- The correct build/commit is provided.
- Environments, permissions, and dependent services are ready.
- Test data is prepared and resettable.
- Test procedures, oracles, and measurement tools are ready.
- Defects/blockers that would render the check meaningless have been resolved or noted.

Entry criteria are not an excuse for indefinite delay. If a condition is unmet, assess the impact and decide which independent parts can proceed and which must be marked BLOCKED.

### 12.2. Exit Criteria

Exit criteria should be based on objectives and risks:

- High-priority tests have executed or have clear disposition decisions.
- Pass/fail/blocked/not run results are fully reported.
- Critical defects are resolved or risks are accepted by authorized stakeholders.
- Key requirements have traceable evidence.
- Non-functional results are measured under agreed conditions.
- Residual risk assessments and release rollback/monitoring plans are in place.

Do not set a criterion of "zero defects remaining" as an absolute guarantee. Teams should state known defects, impacts, workarounds, decision owners, and monitoring conditions.

### 12.3. Definition of Done in Agile Teams

The Definition of Done (DoD) is a shared set of criteria determining when an increment or item is complete to an agreed quality standard. An illustrative DoD might include:

- Acceptance criteria reviewed and verified.
- Code review completed.
- Relevant unit/component tests passing.
- Appropriate integration tests executed.
- No unresolved critical defects lacking disposition decisions.
- Documentation/APIs/schemas and logging updated.
- Applicable security and accessibility requirements checked.

The DoD must suit the product and organization. High-risk contexts may require additional evidence; never copy a generic DoD while ignoring industry-specific obligations.

## 13. Quality Measurement and Feedback

Metrics should help the team make decisions and improve, not just produce flattering reports.

| Metric | What It Can Show | Caution Needed |
|---|---|---|
| Test pass rate | Proportion of executed cases passing in a defined set | Says nothing about unexecuted tests or flawed oracles |
| Test/CI feedback time | Speed of receiving feedback | A fast pipeline that skips critical tests is not a quality improvement |
| Defect leakage | Defects found late or post-release as defined by the team | Depends on usage volume and reporting practices |
| Defect reopen rate | Issues reopened after fixing | Needs root cause and complexity context, not just percentages |
| Time from detection to resolution | Responsiveness and handling capability | Must distinguish waiting, investigation, and fix times |
| Flaky test rate | Instability of the test suite | Can be caused by tests, environment, or product; requires triage |
| SLO/production signals | System behavior in operations | Must understand scope, sample, conditions, and metric sources |

Do not use bug counts to evaluate individuals in ways that incentivize hiding defects. Do not rely on pass rate alone to make release decisions. Combine **test evidence, risk levels, defect status, and operational signals**.

## 14. Common Mistakes When Linking Development and Testing

| Mistake | Consequence | Improvement |
|---|---|---|
| Starting testing only after coding ends | Requirement/design flaws caught late | Review and design tests alongside requirements and architecture |
| Viewing testers as solely responsible for quality | Developers/product/operations fail to proactively check their work | Clarify roles and share responsibility |
| Confusing test levels with SDLC phases | Missing appropriate tests or creating rigid processes | Distinguish testing activities, levels, and types |
| Using only unit tests | Missing communication, state, and operational bugs | Add integration/system/acceptance tests based on risk |
| Using only end-to-end tests | Slow tests, hard diagnosis, brittle environment dependencies | Combine tests across multiple levels |
| Automating everything without oracles | Scripts run without proving requirements | Clarify test basis, expecteds, and maintenance value |
| Not testing requirement changes | Outdated tests or missing regression | Impact analysis and updating RTM/test suites |
| Treating staging as identical to production | Ignoring load, data, permission, and config differences | Document environment limits and use monitoring/canary |
| Treating monitoring as a substitute for pre-release testing | Users hit bugs that could have been caught early | Combine shift-left with shift-right |
| Not learning from incidents | Same defects recur | RCA, adding tests, and process improvements |

## 15. Practice Exercises

### Exercise 1 – Pair Development and Testing Activities

Match each development activity with an appropriate evaluation approach:

1. Writing the requirement "The API must respond quickly."
2. Designing two services: booking and payment.
3. Writing a discount calculation function.
4. Connecting booking to the payment gateway.
5. Releasing a new version to a subset of users.

**Suggested solution:**

- (1) Testability review, clarifying load/thresholds/percentiles, and designing performance tests.
- (2) Architecture/contract review, analyzing timeouts, retries, idempotency, and designing integration tests.
- (3) Code review, static analysis, unit tests with independent oracles and boundary values.
- (4) Contract/integration tests simulating duplicate callbacks and timeouts.
- (5) Smoke/canary verification, metric tracking, and rollback criteria.

### Exercise 2 – Identify Early Testing Activities

Requirement: "A seat is held for 10 minutes." List three questions to answer during the requirements stage and two activities that can be done before coding.

**Suggested solution:** Ask whether the hold is still valid at exactly 10 minutes, which clock/time zone is used, and how pending payments are handled. Early activities: reviewing requirements/acceptance criteria and building a state model/test conditions covering before, at, and after expiration.

### Exercise 3 – Choose the Test Level

A test verifies that two customers cannot purchase the same seat. Explain why unit testing an availability-check function is insufficient and propose an appropriate level.

**Suggested solution:** Race conditions can occur between two requests and during database writes. An integration/concurrency test with two independent sessions is needed, observing final booking/inventory states and ensuring at most one transaction succeeds.

### Exercise 4 – Distinguish V-Model and Agile

A team runs two-week sprints yet still reviews requirements, designs tests before coding, runs unit tests in CI, and conducts UAT per increment. Does this contradict V-model thinking?

**Suggested solution:** Not necessarily. The V-model describes the link between specification/design work products and corresponding test activities; Agile organizes work into short iterations and feedback loops. You can apply V-model traceability thinking within an Agile workflow.

### Exercise 5 – Shift-Left or Shift-Right?

Classify each activity:

1. Reviewing an API contract before implementation.
2. Running unit tests on a pull request.
3. Monitoring latency after a canary release.
4. Analyzing an incident and adding a regression test.
5. Testing a prototype with users before building the real UI.

**Reference answer:** (1), (2), and (5) are early evaluation/shift-left activities; (3) is shift-right; (4) uses operational evidence to improve and can produce tests executed in subsequent development cycles.

### Exercise 6 – Evaluate a Handoff

A developer sends a message: "Feature is done, tester please test." List at least six pieces of information that should be in the handoff for effective testing.

**Suggested solution:** Requirement/issue ID, acceptance criteria, scope of changes, build/commit, environment/configuration, test data and accounts, tests already run, known defects, dependencies, and remaining limitations.

## 16. Checklist for Linking Development and Testing

- [ ] Needs and target users are clarified before locking down the solution.
- [ ] Requirements have acceptance criteria, sources, and versions; ambiguities are tracked.
- [ ] Design reviews examine interfaces, data, security, states, and testability.
- [ ] Developers perform code reviews, static analysis, and appropriate unit/component tests.
- [ ] Integration tests verify contracts, retries, timeouts, concurrency, and consistency based on risk.
- [ ] System tests cover critical journeys and quality attributes.
- [ ] Acceptance/UAT evaluates business criteria and fitness for purpose.
- [ ] Releases have smoke/canary checks, monitoring, and incident response plans.
- [ ] Test basis, data, environment, builds, and results are traceable.
- [ ] Entry/exit criteria and PASS/FAIL/BLOCKED/NOT RUN classifications exist.
- [ ] Defects and incidents feed back to update requirements, designs, and test suites.
- [ ] Residual risks are reported and authorized owners make acceptance decisions.

## 17. Key Takeaways

Development and testing activities are **interconnected throughout the SDLC**. When needs are discovered, the team evaluates suitability; when requirements are written, the team reviews testability and designs tests; when architecture is created, the team examines interfaces and risks; when code is written, the team reviews, runs static analysis, and executes unit tests; when integrating and deploying, the team checks behavior across components and in real environments; and during operations, monitoring and incidents provide lessons for the next development cycle.

The V-model highlights links between specifications/design and test levels; Agile structures feedback into short loops; DevOps extends automation and feedback into deployment and operations. Shift-left and shift-right complement one another: detecting early and learning from real-world usage conditions.

A sound process does not merely ask **"did we test at the end?"**—it asks **"how is each work product evaluated, where is the evidence, who provides feedback, what risks remain, and how do operational outcomes feed back into improvement?"**. That is how testing becomes a continuous part of building and maintaining software.
