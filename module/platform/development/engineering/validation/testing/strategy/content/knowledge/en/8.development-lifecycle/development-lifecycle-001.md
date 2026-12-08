# Designing Testing Activities in Sequential, Iterative, and Incremental Models

Testing activities need to be designed to fit the way a product is developed. In a sequential model, phases are typically organized in order with clear handover milestones. In an iterative model, the team continuously reviews and improves the solution across multiple cycles. In an incremental model, the product is built and delivered as valuable parts over time. In practice, many teams combine these approaches.

How development is organized affects when test planning happens, the level of detail in documentation, how environments are prepared, regression frequency, and how evidence is incorporated into release decisions. However, every model still requires defining quality objectives, risks, acceptance criteria, responsibilities, and defect-handling processes. The main differences lie in cadence, sequencing, and how feedback is fed back into the development process.

## 1. Distinguishing Sequential, Iterative, and Incremental Models

Before designing testing activities, it is necessary to understand how work is broken down and how the team receives feedback.

- **Sequential model:** work progresses through relatively distinct phases, such as requirements analysis, design, construction, testing, and deployment. One phase usually completes a set of outputs before the next phase begins.
- **Iterative model:** the team executes multiple cycles to clarify, experiment with, and improve the solution. An iteration may revisit existing design, implementation, or behavior based on feedback.
- **Incremental model:** the product is expanded through additional parts. Each part can deliver a valuable set of functionality and is integrated into the existing product.
- **Iterative and incremental model:** combines cycle-based improvement with adding functionality piece by piece. This is a common organization style in agile development teams.
- **Spiral or risk-driven model:** each cycle focuses on defining objectives, analyzing risks, building or testing a solution, and evaluating results before the next cycle.

Iterative and incremental are not the same concept. Iterative emphasizes revisiting and improving; incremental emphasizes adding new functional parts. A team can iterate on a feature's design multiple times before putting it into an increment, or deliver small increments and continue improving them.

| Characteristic | Sequential | Iterative | Incremental |
|---|---|---|---|
| Organization | By phases and handover milestones | By learning and improvement cycles | By added functional parts |
| Requirements | Usually clarified early and changes are managed via process | Can be adjusted through feedback | Split into the scope of each increment |
| Testing | May concentrate heavily in the testing phase, but needs early preparation | Occurs in every iteration | Occurs for each part and the integrated product as a whole |
| Feedback | Usually arrives at review or acceptance milestones | Collected frequently | Collected when each increment is integrated or delivered |
| Regression | Focuses on changes and the whole system at major milestones | Re-run after each change | Protects existing functionality when adding new functionality |
| Typical risk | Late discovery if testing is pushed to the end | Fast cycles that may lack control if discipline is not maintained | Accumulation of integration defects or test debt across increments |

No model automatically guarantees quality. A sequential model can still test early through requirements and design reviews. Iterative and incremental teams still need plans, criteria, and evidence; those artifacts are simply updated more frequently.

## 2. Designing Testing Across the Lifecycle Instead of Waiting Until the End

Testing is an activity spanning the entire development lifecycle. As soon as the team starts understanding the problem, it can review requirements and identify risks. As the architecture takes shape, the team can assess testability, design data, and prepare environments. As source code is built, automated and manual checks provide feedback. Once the system is deployed, monitoring and operational feedback continue to add evidence.

A general sequence of activities:

1. **Discovery and analysis:** understand users, goals, requirements, constraints, and risks.
2. **Solution design:** review architecture, interfaces, data, security, and testability.
3. **Construction:** perform unit testing, component testing, static analysis, and continuous checks.
4. **Integration:** test contracts, integration, data flows, and behavior between services.
5. **Product validation:** perform end-to-end, acceptance, non-functional testing, and assess remaining risks.
6. **Release and operations:** verify deployment, monitor, handle incidents, and collect feedback.
7. **Learning and improvement:** analyze defects, update risks, and improve requirements, design, and test suites.

Not every activity must occur in a rigid order. Some activities run in parallel or are repeated multiple times. For example, a team can design API test cases while the API contract is still under review; the review results will update the test cases before implementation.

The key principle is identifying which activities can start from currently available information, which depend on outputs from other steps, and when evidence is needed to make decisions.

## 3. Designing Testing Activities in a Sequential Model

In a sequential model, phases and handover milestones are typically well defined. This makes it easier to plan, assign responsibilities, and prepare test suites per phase. The major challenge is that if the team assumes testing only starts after construction finishes, discrepancies in requirements or design may be discovered too late.

### 3.1. Reviewing Requirements During the Analysis Phase

When requirements are gathered, testers can participate in reviews to detect:

- Ambiguous terminology or terms with multiple interpretations.
- Business rules missing conditions, boundary values, or exception states.
- Acceptance criteria that cannot be observed or measured.
- Non-functional requirements lacking thresholds.
- Unspecified access permissions, sensitive data, and compliance requirements.
- Unidentified external dependencies or environmental conditions.

From the requirements, the team can build a preliminary traceability matrix: which requirements need testing, at what level, with what data, and who confirms the results. Unclear points should be logged in an open-questions or assumptions list with assigned owners.

### 3.2. Preparing Testing in Parallel with Design

While architecture and design are being developed, the testing team can:

- Review data flows and trust boundaries.
- Identify integration points and API contracts.
- Evaluate observability, logging, and error handling.
- Plan environments, data, and tools.
- Design unit, integration, system, and acceptance tests at appropriate levels.
- Define entry conditions, exit conditions, and release criteria.

The V-model is one way to represent the relationship between specification activities on the development side and corresponding test levels on the verification side. For example, business requirements correspond to acceptance testing; system design corresponds to system testing; architectural and component interface design corresponds to integration testing; detailed design corresponds to unit testing.

The V-diagram does not mean all tests are designed only after the left-hand phase completes. The team can design tests early from requirements documents and refine them as the design becomes more detailed.

~~~mermaid
flowchart LR
    subgraph DEV["Specification and Construction"]
        A["Business requirements"]
        B["System specification"]
        C["Architectural design"]
        D["Component design"]
        E["Coding"]
        A --> B --> C --> D --> E
    end
    subgraph TEST["Verification and Validation"]
        F["Unit testing"]
        G["Integration testing"]
        H["System testing"]
        I["Acceptance testing"]
        E --> F --> G --> H --> I
    end
    A -. "Acceptance criteria" .-> I
    B -. "System requirements" .-> H
    C -. "Interfaces and architecture" .-> G
    D -. "Component logic" .-> F
~~~

### 3.3. Executing and Managing Test Milestones

Once the product is sufficiently integrated for testing, the team executes according to plan and stores evidence by milestone. Results should be linked to the build version, environment, data, and related requirements.

At each milestone, it is necessary to determine:

- Functional and non-functional scope tested.
- Environmental and data conditions.
- Mandatory tests executed and their results.
- Open defects, severity, and impact.
- Requirements or risks lacking evidence.
- Owners responsible for resolution and deadlines.
- Conditions to proceed, accept, or release.

If requirements change after test cases are designed, the team must analyze the impact on documentation, test code, data, and existing results. A test that passed before the change should not be treated as evidence for the new requirement.

### 3.4. When the Sequential Model Fits

A sequential approach is often useful when scope is relatively stable, there are formal acceptance milestones, clear traceability records are needed, or multi-party approval processes exist. For systems with strict safety, contractual, or compliance requirements, control gates and formal records can be very important.

Even so, the team should still find defects early through reviews and analysis before construction finishes. Pushing all testing activities to the end increases the risk of discovering major issues when time for fixes and changes is already constrained.

## 4. Designing Testing Activities in an Iterative Model

An iterative model creates multiple cycles for the team to learn from results and improve the solution. An iteration may focus on clarifying requirements, experimenting with design, building a prototype, or improving an existing feature.

Testing in this model must provide fast enough feedback so the team can adjust within the cycle. This requires preparing testing activities upfront, clarifying criteria for each iteration, and feeding results back into design decisions.

### 4.1. Defining Test Objectives for Each Iteration

Each iteration should have specific objectives. For example:

- Verify a hypothesis about how users complete a task.
- Compare two design approaches for an interaction flow.
- Evaluate the ability to process large data volumes.
- Check the feasibility of an integration.
- Reduce performance or security risks before investing in full construction.

Test objectives should state the questions to answer, methods for collecting evidence, and conditions for deciding to proceed, adjust, or stop a development direction.

For prototypes, exploratory testing, usability evaluation, data simulation, or technical experiments can be used. A prototype proving UI feasibility should not be treated as evidence that the production system already meets security, reliability, or scalability requirements.

### 4.2. Planning and Executing Within Each Iteration

At the start of an iteration, the team identifies changes, risks, acceptance criteria, and required checks. During construction, developers and testers collaborate to write, run, and adjust tests. At the end of the iteration, the team evaluates results, remaining defects, and feedback from users or stakeholders.

An illustrative cadence:

| Timing | Testing Activities | Outputs |
|---|---|---|
| Before iteration | Review backlog, risks, acceptance criteria, and dependencies | Test scope and completion conditions |
| At start | Prepare data, environment, test charters, or test cases | Testing readiness |
| During iteration | Unit tests, component tests, static analysis, integration and exploratory testing | Fast feedback and logged defects |
| Before completion | Regression, acceptance testing, and related risk checks | Evidence for the increment or change |
| End of iteration | Review defects, gaps, feedback, and lessons learned | Updates to backlog, risks, and next iteration plan |

Activities do not need to wait until the final day to run. Testing should execute as soon as a functional piece is ready enough, so defects are found while the person who made the change still has full context.

### 4.3. Maintaining Regression Across Multiple Iterations

When a team iterates on design or source code, a change can break previously verified behavior. Therefore, a selective regression test suite must be maintained.

A regression suite typically includes:

- Unit and component tests for stable rules.
- Contract and integration tests for critical boundaries.
- Selected end-to-end scenarios representing core user flows.
- Security, performance, or compatibility tests when changes affect those attributes.

Not every test case needs to run after every change. Test suites can be selected based on impact scope, dependencies, and risk; however, before a release milestone, a sufficiently broad suite must run according to agreed criteria.

### 4.4. When the Iterative Model Fits

The iterative model is useful when requirements are not yet completely clear, hypotheses need testing, or the product needs improvement through feedback. It also fits when technical risks must be explored before major investment.

The challenge is that teams may keep changing things without updating criteria, documentation, or tests. Decisions and reasons for changes must be recorded so results from earlier iterations remain understandable and traceable.

## 5. Designing Testing Activities in an Incremental Model

In an incremental model, each increment adds a piece of functionality to the product. Each piece must be of sufficient quality to integrate with existing parts without breaking already delivered behavior.

An increment may consist of a complete user flow or part of a technical capability. It is important to clearly define what is considered done, which dependencies are ready, and what is not yet included in the release scope.

### 5.1. Defining Criteria for Each Increment

Each increment needs:

- Business objective and value.
- Scope of added functionality.
- Requirements and acceptance criteria.
- New risks and impacted risks.
- Dependencies on existing components or services.
- Component-, integration-, and user-level tests.
- Regression criteria for existing product parts.
- Evidence and acceptance conditions.

An increment is only done when it meets agreed quality criteria, not merely when code has been written or demoed on a developer's machine.

### 5.2. Testing the Increment and the Integrated Product

Two scopes need attention:

1. **Testing the added part:** verify that new functionality works correctly against the increment's requirements.
2. **Testing the integrated product:** verify that new functionality collaborates properly with existing parts, data, and related services.

For example, when adding a refund feature to a payment system, the team must test refund rules, approval permissions, and new transaction states. At the same time, it must verify this feature does not break existing payments, reporting, reconciliation, or transaction history.

### 5.3. Managing Dependencies and Frequent Integration

If multiple teams build separate increments, late integration can expose interface conflicts or incompatible assumptions. Component contracts should be defined early, using contract tests and integrating frequently whenever possible.

Several aspects to manage:

- API versioning and backward compatibility policies.
- Data schemas and migrations.
- Deployment ordering across services.
- Feature flags and disabled feature states.
- Data created by old and new versions.
- How to roll back or disable the increment when an incident occurs.

### 5.4. Avoiding Test Debt Accumulation

If each increment only tests new functionality without maintaining regression, defects can accumulate and only surface when the product grows larger. Dedicate time in each increment to update tests, data, environments, documentation, and observability.

Test debt can be tracked as unautomated items, unstable tests, areas lacking data, risks without evidence, or repetitive manual checks. Each item needs a priority and an owner.

## 6. Combining Iterative and Incremental Models in Agile Workflows

In iterative and incremental development, teams typically split work into short cycles, each producing an increment that can be tested and evaluated. Testing is a shared team responsibility happening continuously throughout the cycle, rather than a separate handover phase at the end.

### 6.1. Clarifying Requirements and Acceptance Criteria

Before starting an item, the team must understand the goal, business rules, failure cases, and completion conditions. Testers can help ask questions to clarify criteria, for example:

- Which users are allowed to perform the action?
- What constitutes valid and invalid input data?
- How are pre- and post-operation states defined?
- When a dependent service is unavailable, how does the system respond?
- Are there performance, security, or accessibility requirements?

Acceptance examples can be turned into automated or manual tests at the appropriate level. Early discussion helps the team avoid differing interpretations of expected outcomes.

### 6.2. Integrating Testing into Daily Development Workflows

A common flow:

- When creating or updating source code, run formatting checks, static analysis, and unit tests.
- When opening a pull request, run fast test suites and change-dependent checks.
- During integration, run contract tests, component tests, and integration tests.
- When an increment is ready, run relevant regression and acceptance tests.
- Before release, run a broader test set based on risk and release criteria.

Pipelines must provide fast enough feedback so work is not disrupted. If a check is time-consuming, it can be scheduled or run before a release milestone, provided risks and evidence requirements are clearly managed.

### 6.3. Definition of Done (DoD)

Definition of Done (DoD) is an agreement on the conditions under which an item or increment is considered complete. DoD may include:

- Acceptance criteria have been met.
- Unit tests and appropriate tests have run.
- Relevant integration or contract tests pass.
- Critical defects are resolved or have valid exception decisions.
- Remaining risks and untested parts are documented.
- Necessary documentation, logs, and monitoring capabilities are updated.
- Source code is reviewed and integrated according to process.
- The increment is deployable under the team's conditions.

DoD must be clear enough for members to apply consistently. Conditions that are impossible to execute or irrelevant to the item type should not be included. For small changes, a corresponding subset of criteria may be used while still preserving mandatory quality requirements.

### 6.4. Definition of Ready and Test Readiness

Definition of Ready (DoR) typically describes conditions indicating an item is clear enough for the team to begin work. It is not a mandatory standard for every team, but it can help avoid taking on work missing critical information.

An item may be ready when:

- The goal and relevant users are clear.
- Acceptance criteria are verifiable.
- Important dependencies and assumptions have been identified.
- Required data or access permissions have a preparation plan.
- Significant risks have been reviewed.

DoR does not mean every detail must be known upfront. Remaining open questions should be documented with a plan to resolve them during the cycle.

## 7. Selecting Test Levels and Feedback Cadence by Model

The development model influences execution cadence, but does not rigidly dictate which test layers must exist. Teams should choose based on risk and when evidence can be obtained.

| Activity | Sequential | Iterative | Incremental / Iterative-Incremental |
|---|---|---|---|
| Requirements review | Before baseline lock and when changes occur | Every cycle when hypotheses or requirements are updated | Every increment and when scope changes |
| Design review | Before implementing major components | Every time architecture or design is refined | Before adding components or changing interfaces |
| Unit tests | During construction and at integration milestones | Continuously in every cycle | For every change with relevant logic |
| Contract / integration tests | At integration milestones and before acceptance | After dependency or contract changes | Every increment with affected integration boundaries |
| System / end-to-end | Per system plan and before release | In appropriate cycles, frequently regressing core flows | For integrated increments and the overall product |
| Acceptance testing | At acceptance milestones | Gathering feedback across cycles | Per each increment's value and criteria |
| Non-functional | Per plan, risk milestones, and before release | When hypotheses or changes affect quality attributes | When an increment affects load, security, data, or resilience |
| Regression | After changes and at major milestones | After changes within each cycle | After each increment and before release |

Teams can adjust frequency based on execution cost, rate of change, and automation capability. The key is not letting intervals between checks exceed acceptable risk levels.

## 8. Managing Change, Regression, and Configuration Across Lifecycles

When a product evolves across multiple phases or increments, changes in one part can affect others. Impact must be managed and result reproducibility maintained.

For each change, identify:

- Affected requirements, components, and interfaces.
- Data and states that may change.
- Existing tests needing updates or re-execution.
- New risks and impacted existing risks.
- Environments and versions needing verification.
- Deployment approach, backward compatibility, and rollback.

A traceability matrix can link requirements, risks, changes, test cases, results, and build versions. When a requirement is modified, the team can locate related checks. When a test fails, the team can trace back to the requirement or risk it protects.

Versioning of test data, environment configurations, feature flags, and dependencies must be managed. If results were produced under an unrecorded configuration, the team may be unable to reproduce a defect or prove the results remain valid after changes.

## 9. Example: Developing an Ordering Platform Across Multiple Increments

Suppose a team builds an online ordering platform increment by increment:

- **Increment 1:** browse catalog and add items to cart.
- **Increment 2:** create order and calculate shipping fees.
- **Increment 3:** payment and receiving transaction status.
- **Increment 4:** order cancellation, refunds, and viewing history.

In an incremental model, each increment requires testing the new part and regressing existing parts. When adding shipping fee calculation, the team not only verifies the formula but also confirms the cart still works and the total amount passes accurately to order creation.

When adding payment, the team must test provider contracts, transaction states, retries, callbacks, and access permissions. At the same time, it re-runs order creation, fee calculation, and cart display flows to catch integration defects.

When adding refunds, it must verify order status, refund amount, approval permissions, transaction history, and reconciliation. Earlier payment rules still need regression protection.

If the team applies an iterative approach, each increment can go through multiple cycles: testing flows, receiving feedback, adjusting criteria, improving design, and re-running tests. For example, the team might discover users do not understand the "processing" state after a timeout; the next iteration improves UI messaging and re-tests retry behavior to ensure duplicate transactions are not created.

The matrix below illustrates the allocation:

| Increment | Testing New Part | Required Regression | Evidence Before Acceptance |
|---|---|---|---|
| 1. Catalog and cart | Search, filter, add/remove items, quantities | Login and catalog display | Cart flow results and accurate quantity calculation |
| 2. Order creation | Total calculation, shipping fee, address, and confirmation | Catalog, cart, and user data | Order and total amount persisted consistently |
| 3. Payment | Contract, callback, retry, idempotency | Order creation, fee calculation, and cart state | Transaction ID, order status, and reconciliation results |
| 4. Cancellation and refund | Permissions, cancellation conditions, refund amount, and history | Payment, order creation, and reporting | Consistent transaction status, amounts, and history |

Before each release, the team still needs to evaluate the entire product within an appropriate risk scope. Accepting individual increments does not automatically prove the final integrated product meets all requirements.

## 10. Choosing Hybrid Models and Adjusting by Risk

Many projects do not follow a single pure model. An organization might manage contracts, architecture, and approvals using sequential milestones, while engineering teams develop features in iterations and increments. A product may also deploy continuously yet still require a formal acceptance test cycle or sign-off.

When combining approaches, clearly define:

- Which decisions are locked at the program or project level.
- Which parts are allowed to change within each cycle.
- Shared quality criteria and increment-specific criteria.
- How results from different teams are integrated.
- Who owns cross-system testing.
- What evidence is mandatory before acceptance or release milestones.

For high risks, the team can increase design reviews, independent testing, security testing, and traceability records. For low-risk features, fast automated checks and change-based evaluations can be used. Decisions should be based on consequences, complexity, and detectability in operations.

## 11. Common Pitfalls When Designing Lifecycle Testing

**Pushing testing to the end of a sequential model.** Requirement and architecture defects are discovered when fixes are already expensive. Participate in reviews from early stages and design tests in parallel with specifications.

**Assuming iterative teams do not need plans.** Short cycles still need goals, scope, data, criteria, and responsibilities. Updating plans per cycle does not mean abandoning planning.

**Only testing new functionality in an increment.** Changes can affect existing behavior. Perform regression based on impact and risk.

**Late integration.** Components developed separately may be incompatible when combined. Define contracts and integrate frequently.

**Letting test debt accumulate.** Unstable tests, missing data, or missing boundary checks can degrade quality over cycles. Put remediation items into the backlog and track them.

**Confusing a demo with acceptance.** A functional piece working in a demonstration scenario does not prove it meets all criteria, access permissions, error paths, and operational conditions.

**Not updating evidence when requirements change.** Passing tests for an old requirement version do not validate the new requirement version. Perform impact analysis and re-run appropriate checks.

## 12. Checklist for Designing Lifecycle Testing Activities

Before agreeing on an approach, check:

- Is the actual development model sequential, iterative, incremental, or hybrid?
- Are phases, iterations, increments, and release milestones clear?
- At which stage are risks and quality criteria considered?
- Who participates in reviewing requirements, design, source code, and results?
- Are tests designed early and updated when changes occur?
- Does each iteration or increment have acceptance criteria and completion conditions?
- Is testing of new parts accompanied by regression for affected parts?
- Are contracts and dependencies checked before late integration?
- Are data, environments, configurations, and versions reproducible?
- Does the pipeline provide timely and reliable feedback?
- Do remaining risks, unresolved defects, and exceptions have owners?
- Is appropriate evidence available before acceptance and release milestones?
- Are operational results and incidents fed back into the next development cycle?

The overall diagram below illustrates how testing connects to development activities across models:

~~~mermaid
flowchart TD
    A["Context, requirements, and risks"] --> B["Test planning and criteria"]
    B --> C["Design and construction"]
    C --> D["Early testing at component level"]
    D --> E["Increment integration"]
    E --> F["Integration, system, and regression testing"]
    F --> G["Evaluate feedback and remaining risks"]
    G --> H{"Continue iterating / add increment?"}
    H -->|Yes| B
    H -->|No| I["Acceptance and release"]
    I --> J["Monitoring and operational feedback"]
    J --> A
~~~

Designing testing along the lifecycle helps teams choose the right timing, depth, and scope of verification. Sequential models need early reviews and preparation to avoid late discovery; iterative models need fast feedback and continuous updates; incremental models need testing of new parts alongside regression for the existing product. When each approach is tied to clear risks, criteria, and evidence, testing becomes part of building a reliable product from start through operations.
