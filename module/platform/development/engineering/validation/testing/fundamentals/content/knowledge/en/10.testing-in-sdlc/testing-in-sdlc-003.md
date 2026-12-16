# Testing in Iterative and Incremental Development

In an iterative and incremental development project, a team does not wait until the entire product is finished before starting to test. The team builds a valuable slice of functionality, checks that slice, integrates it with existing parts, gathers feedback, and uses the outcomes to adjust the next cycle. Each development pass generates additional evidence about quality and clarifies remaining risks.

This approach catches issues early, lowers rework costs, and brings the product closer to real needs with each cycle. However, it requires the team to maintain regression testing, manage change, prepare reusable environments and data, and coordinate closely across business, development, and testing. If the team only tests new parts while neglecting impacts on existing ones, each increment can make the product less stable.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module establishes software testing foundations—from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson focuses on organizing those activities within the SDLC when a product is built across multiple iterations and increments.

After this lesson, learners will be able to:

- Distinguish iterative development from incremental development and explain how they combine in a modern SDLC.
- Organize testing activities throughout each cycle, from clarifying requirements to evaluating results and feedback.
- Define readiness criteria (Definition of Ready) and completion criteria (Definition of Done) that incorporate testing.
- Allocate static testing, dynamic testing, test levels, and test types at appropriate times.
- Design regression testing and select scope based on change impact and risk.
- Understand the role of continuous integration, pipelines, and automation in delivering fast feedback.
- Prepare reusable test data, environments, and testware across cycles.
- Track quality, log defects, and use feedback to improve subsequent cycles.

## 1. What Are Iterative and Incremental Development?

These two concepts often appear together yet emphasize two different aspects of the development process.

- **Iterative development:** the team repeats cycles of understanding the problem, designing, building, checking, and evaluating. With each cycle, the team can adjust or refine the solution based on feedback and new insights.
- **Incremental development:** the product is built and delivered through valuable additive slices. Each increment expands product capabilities and integrates with existing parts.

An iteration may refine an already-built area without adding new features. An increment may add a new capability on top of existing architecture and foundations. In practice, most teams combine both: each cycle adds capabilities while refining prior work.

Example using a course registration platform:

| Cycle | Added Increment | Iterative & Refinement Activity |
| --- | --- | --- |
| 1 | View course catalog. | Trial with users, refine filtering and information layout. |
| 2 | View details and prerequisites. | Clarify terminology, improve messages when prerequisites are unmet. |
| 3 | Enroll and enforce capacity limits. | Test concurrency, handle resubmissions, refine transaction rules. |
| 4 | Cancel enrollment and notify. | Refine exception flows, resilience, and user experience. |

In each cycle, the team must check the new slice and confirm existing parts still work. For example, adding enrollment cancellation can affect remaining seat counts, class rosters, notifications, and history permissions. Therefore, testing must cover both the new increment and its impact on the cumulative product.

## 2. Testing Is an Activity Throughout the SDLC

The SDLC (Software Development Life Cycle) is the software development lifecycle, comprising activities such as needs analysis, requirements definition, design, construction, testing, deployment, operations, and maintenance. Names and phase structures vary by methodology, yet testing contributes at every stage.

Testing is not merely executing a program to find failures. It also includes analyzing the test basis, questioning requirements, reviewing designs, designing test cases, preparing data, checking code and configurations, executing tests, evaluating results, and reporting risks.

| SDLC Activity | Testing Contribution | Example Output |
| --- | --- | --- |
| Needs and requirements discovery | Clarifying goals, terminology, rules, boundary cases, and acceptance criteria. | Open questions, examples, verifiable criteria. |
| Solution design | Reviewing architecture, data flows, access permissions, observability, and testability. | Design review notes, risks, test conditions. |
| Construction | Code reviews, static analysis, unit tests, and component checks. | Review outcomes, static analysis reports, test runs. |
| Integration | Checking communication across services, APIs, data, and external systems. | Integration test and contract test results. |
| System and acceptance testing | Checking end-to-end flows, quality attributes, and user needs. | Test summary, defects, acceptance evidence. |
| Deployment and operations | Checking configs, smoke tests, tracking metrics, and post-release feedback. | Post-deploy check results, alerts, operational data. |
| Maintenance and changes | Impact analysis, confirmation testing, and regression testing. | Impact matrices, regression test runs, testware updates. |

### 2.1. Early Detection and Continuous Feedback

"Shift left" describes moving quality and testing activities earlier in the lifecycle. For instance, reviewing acceptance criteria before coding can catch contradictions; unit checks written alongside code can catch logic defects before integration.

"Shift right" emphasizes continuing to evaluate behavior and quality after software is deployed through monitoring, telemetry, controlled experiments, and user feedback. This adds evidence from real-world contexts that pre-release environments struggle to replicate fully.

These two directions complement each other. Early checks do not replace post-deployment observation; production monitoring does not replace pre-release testing. On live systems, any post-deployment testing requires appropriate scope, authorization, blast-radius control, and stop mechanisms.

### 2.2. Verification and Validation in Every Cycle

Verification asks whether a work product meets agreed specifications and criteria. Validation asks whether the product solves the right need and fits its usage context.

Within an iteration, the team can verify via requirements reviews, design checks, static analysis, and criteria-based tests. They can validate via prototypes, increment demos, acceptance trials, or observing users perform tasks. Relying solely on verification risks building the right thing according to a flawed spec; relying solely on demo feedback risks missing critical rules, access controls, or quality attributes.

## 3. Organizing Testing Work Within an Iteration

An iteration typically comprises interconnected activities. Names and sequence vary by methodology, yet core responsibilities still must be fulfilled.

### 3.1. Planning and Scoping

During iteration planning, the team aligns on goals, planned increments, risks, dependencies, and completion criteria. Testers join early to estimate testing effort and identify needed environments, data, and tools.

Questions to answer:

- What behaviors or data does this increment change?
- Are requirements and acceptance criteria clear enough to design tests?
- What are the highest risks and what evidence must be collected?
- Which existing components might be impacted?
- Which test levels and test types are required?
- Which dependencies, data, devices, or environments could slow testing down?
- What should be automated and what needs manual evaluation?

Estimates must not count only test-case execution time. Include reviews, requirement clarification, data preparation, defect investigation, regression runs, and test completion summaries.

### 3.2. Test Analysis and Design

From requirements, user stories, acceptance criteria, designs, and risks, the team identifies test conditions and designs test cases. Techniques like equivalence partitioning, boundary value analysis, decision tables, state transitions, and combinatorial testing remain valuable in iterative settings.

Example for the "cancel enrollment" increment:

- Valid condition: learner has a confirmed enrollment and the course has not started.
- Rejection conditions: enrollment already completed or course already started, per approved policy.
- Boundary values: cancellation timing immediately before, right at, and immediately after start time.
- States: `CONFIRMED` transitions to `CANCELLED`; repeating cancellation must not produce duplicate side effects.
- Integration: seat capacity is freed, notification is generated, and refund transaction follows policy.

Test design should include expected results and the source determining them (test oracle). If the refund policy is not yet confirmed, log an open question rather than guessing the outcome.

### 3.3. Preparing Testware, Data, and Environments

The team prepares test cases, scripts, data, accounts, configurations, and observation tools before execution. In iterative development, reusability is vital: data and environments must support both new features and regression of existing ones.

Prepare:

- Reproducible data via versioned fixtures or scripts.
- Accounts across different roles and states.
- Environments matching target conditions in relevant respects.
- Traceable configurations and dependent service versions.
- Logs, metrics, traces, and evidence-collection methods.
- Cleanup, reset, and isolation mechanisms when tests run in parallel.

Do not use sensitive production data without justification and proper safeguards. Synthetic or anonymized data is usually more suitable for repeatable testing.

### 3.4. Execution and Result Evaluation

Once an increment is testable, the team executes tests at appropriate levels. For discovered defects, testers record reproduction steps, data, environment, expected results, actual results, and evidence.

When changes or fixes arrive, the team performs confirmation testing (retesting) to verify the defect is resolved, followed by regression testing on potentially impacted areas. Do not rerun only the failed test case if the change could affect other flows.

### 3.5. Demo, Feedback, and Adjustment

At cycle end, the team may demonstrate the increment to stakeholders or users. Demos support validation and feedback collection, but they do not replace comprehensive testing. Feedback can lead to:

- Clarifying or changing requirements.
- Reprioritizing and adjusting the next increment's scope.
- Adding test conditions or test data.
- Updating risks and acceptance criteria.
- Improving architecture, observability, or testability.

All changes must be recorded and evaluated for impact on existing testware.

## 4. Definition of Ready and Definition of Done

In Agile teams, two concepts are commonly used to align on starting and completion conditions for work.

- **Definition of Ready (DoR):** the set of conditions making a user story or task clear and ready to enter an iteration.
- **Definition of Done (DoD):** the set of quality conditions an increment or work item must satisfy to be considered complete per team agreement.

These are working agreements, not identical mandatory templates across all organizations. Teams should tailor them to the product, risk level, and compliance requirements.

### 4.1. Example Definition of Ready

A story may be considered ready when:

- User goal and expected value are described.
- Scope and key dependencies are identified.
- Terminology, business rules, and acceptance criteria are sufficiently clear.
- Success, failure, and boundary examples matching risks are included.
- Required data or external systems are identified.
- The team understands how to verify outcomes and has a feasible test oracle.
- Unresolved questions do not block execution or have assigned owners and explicitly recorded interim decisions.

DoR prevents pulling an ambiguous requirement into a cycle only to discover too late that the team disagrees on expected outcomes. However, DoR does not mean every detail must be known upfront; teams still explore and learn during the cycle.

### 4.2. Example Definition of Done

An increment may be considered Done when:

- Source code has been reviewed per team rules.
- Static analysis and relevant code quality checks pass.
- Relevant unit/component tests have executed with recorded results.
- Necessary integration or contract tests have run.
- Story acceptance criteria have been verified.
- Regression testing based on change impact is complete.
- Severe defects are handled per policy; remaining risks are documented and accepted by authorized owners.
- Necessary docs, configs, logs, and operational guides are updated.
- The increment can be integrated into the target branch or environment per team workflow.

Not every story requires every type of test. DoD can mandate a baseline minimum while adding risk-driven checks per change. For example, a static UI text change may not need load testing, whereas an authentication change needs appropriate security checks.

### 4.3. Avoiding Checkbox Formalism in DoD

A checkbox only holds value when backed by evidence or verification. "Tested" is too vague; "executed test cases linked to acceptance criteria on build X and archived results" is clear. DoD should be reviewed whenever the product, architecture, risks, or processes evolve.

## 5. Test Levels in Iterative and Incremental Development

Test levels are typically allocated by component boundaries and integration scope. Do not wait until the end of the project to run all levels.

| Level | Timing & Purpose in Iterative Cycles | Example |
| --- | --- | --- |
| **Unit/component** | Executed frequently while developing logic or small components. | Checking prerequisite evaluation rules or seat count calculations. |
| **Integration** | Run when components or services connect, and whenever contracts change. | Checking enrollment service writes data accurately and coordinates with notification queue. |
| **System** | Run on integrated increments to validate end-to-end flows and system-wide attributes. | Checking learner browsing courses, enrolling, canceling, and viewing status. |
| **Acceptance** | Conducted with business or users when the increment is mature enough to evaluate goals. | Training staff confirming enrollment workflow fits real operations. |
| **System integration** | When the product integrates with external or separate systems. | Verifying communication with a payment gateway or identity service. |

Level names and divisions vary across organizations. What matters is defining scope, target, and testing objectives clearly.

### 5.1. Early Checking at the Component Level

Unit and component tests typically run fast, isolate easily, and suit logic verification. They give rapid feedback on calculation or conditional bugs. However, they cannot prove integration, configurations, user experience, or full-system behavior are correct.

### 5.2. Continuous Integration and Integration Testing

In iterative development, code is frequently integrated into a shared branch. When a change lands, a pipeline can automatically compile, run static analysis, unit tests, component tests, contract tests, and a smoke/integration subset.

Integration testing should focus on contracts and boundaries: data formats, authentication, error handling, timeouts, retries, consistency, and behavior when dependencies are unavailable. Doubles (mocks/stubs) help isolate components, yet never completely replace checks against real systems or representative integration environments.

### 5.3. System and Acceptance Testing by Increment

When an increment is cohesive enough, the team tests flows from system and user viewpoints. You do not need to wait for the entire product to finish before validating; prototypes, demo environments, or feature flags allow evaluating ready slices.

If an increment is not standalone enough for end-user evaluation, the team can verify it via component and integration tests while noting that user validation awaits a complete flow.

## 6. Test Types to Maintain Across Cycles

Iterative development does not change the core goals of test types, but it changes their frequency, scope, and timing.

- **Functional testing:** verifying behaviors and rules of new increments while ensuring old flows do not break.
- **Regression testing:** finding unintended side effects caused by changes to code, data, configurations, or dependencies.
- **Confirmation testing:** verifying a specific defect has been fixed.
- **Non-functional testing:** evaluating performance, security, reliability, usability, compatibility, and related qualities.
- **Static testing:** reviewing requirements, designs, code, configs, and docs throughout the lifecycle.
- **Exploratory testing:** investigating new behaviors, undocumented assumptions, and unexpected situations.
- **Acceptance testing:** confirming the increment or product meets acceptor needs and criteria.

### 6.1. Do Not Push Non-Functional Testing to the End

Some non-functional issues only emerge under sufficient data or load. Even so, teams can check foundational factors early:

- Security: reviewing permission models, authentication, secret management, and input validation from design onward.
- Performance: measuring queries, service latency, and resource consumption as key components are built.
- Reliability: checking retries, timeouts, recovery, and consistency during integration.
- Usability: testing prototypes and increment flows with target users.
- Compatibility: defining browser, device, and API support matrices before expanding scope.

Full-system load testing may require a more representative environment and data, yet component benchmarks and architectural checks should start early to avoid discovering foundational bottlenecks too late.

## 7. Regression Testing as the Product Grows

Each increment grows product capabilities and can also expand the surface area needing protection. Regression testing seeks bugs introduced into previously working features by new changes.

For example, adding cancellation can affect:

- Remaining course seat counts.
- Class rosters and staff reports.
- Duplicate-enrollment prevention rules.
- Viewing permissions and enrollment history.
- Notifications, refunds, and related integrations.
- Performance metrics of the enrollment flow.

Running the entire test suite after every change can be slow. Running too little regression increases risk. Teams need to scope regression by impact and risk.

### 7.1. Change Impact Analysis

Before selecting regression tests, identify:

1. Which components, APIs, data, and configs changed?
2. Which components depend directly or indirectly on them?
3. Which business flows use those affected components?
4. What risks increased—especially security, data integrity, transactions, and integrations?
5. Which historical defects are prone to resurfacing?
6. Are reliable automated checks covering those paths?

Traceability matrices, dependency graphs, defect histories, and architectural knowledge help scope testing. When impact is unclear, widen testing or add specialist reviews.

### 7.2. Regression Tiers

A common strategy divides regression suites by execution time and risk level:

| Tier | Scope | When Run |
| --- | --- | --- |
| Smoke test | Fast check of core flows and baseline health to judge whether a build is stable enough for further testing. | After build or deployment. |
| Fast regression | Critical, fast automated tests focused on core flows and changed areas. | In pipeline or on each integration. |
| Extended regression | Broader flows, integrations, and data/platform combinations. | On schedule, before release milestones, or when risk demands. |
| Comprehensive regression | Broadest product-scope suite, potentially including non-functional checks. | Before major releases or on a periodic strategy. |

This is a reference grouping; organizations may use different names and schedules. Track pipeline duration, test reliability, and defect-detection value to tune tiers.

### 7.3. Regression Is Not Just Rerunning Old Tests

When requirements change, old tests may become invalid. Teams must update the test basis and test oracles before drawing conclusions. An old test passing under an obsolete policy does not prove the system meets the new policy.

## 8. Continuous Integration and Testing Pipelines

Continuous Integration (CI) is the practice of integrating changes frequently into a shared branch and verifying them via automated steps. A pipeline is an automated or semi-automated workflow triggered by changes or schedules.

A typical pipeline may include:

```text
Commit / Pull Request
        |
        v
Build and dependency checks
        |
        v
Static analysis / formatting checks
        |
        v
Unit and component tests
        |
        v
Contract / integration tests
        |
        v
Package and deploy to test environment
        |
        v
Appropriate smoke / API / system regression
        |
        v
Report results and proceed/gate decision
```

Specific pipelines depend on architecture, tools, and target feedback times. Not every test must run on every pull request; slow tests or ones needing specialized environments can run on schedules or before release milestones. However, skipping conditions must be explicit and controlled.

### 8.1. Fast and Reliable Feedback

A pipeline is useful when feedback arrives fast enough that the author still remembers the context. Slow tests, shared-data collisions, or random failures erode trust and cause teams to ignore alerts.

To improve reliability:

- Keep unit tests independent and fast.
- Use isolated data per test run or proper isolation mechanisms.
- Make dependencies explicit and environment setup reproducible.
- Avoid execution-order dependencies unless justified.
- Capture sufficient logs and error reports for diagnosis.
- Track flaky tests and fix root causes.
- Set quality gates by risk level, not just pass counts.

### 8.2. Test Pyramid and Choosing Automation Layers

The test pyramid guides automated test distribution: typically many small unit tests, fewer service/integration tests, and a selective number of UI/end-to-end tests. The goal is fast feedback and lower maintenance cost.

```text
             /\
            /UI\          Fewer, typically slower and environment-sensitive
           /----\
          / API  \        Moderate count, verifying contracts and integration
         /--------\
        /  Unit    \      Many small, fast, isolated checks
       /------------\
```

This is guidance, not a rigid ratio. A product with complex UI rules may need more UI tests; a multi-service architecture may need more contract and integration tests. Evaluate cost, stability, risk coverage, and feedback speed rather than chasing a geometric triangle.

### 8.3. Controlling Pipeline Results

When a pipeline fails, the team must determine whether it is a product defect, test bug, environment error, or infrastructure failure. Do not dismiss an entire pipeline just because one test is unstable. If a temporary exception is granted, log the reason, approver, risk, and remediation deadline.

## 9. Manual and Automated Testing Across Iterations

Automation delivers fast repeatable feedback, while manual testing enables humans to explore and judge aspects requiring discretion. Both complement each other.

| Task | Typically Suitable Approach | Reason |
| --- | --- | --- |
| Checking stable calculation rules | Automated at unit/service level | Fast, repeatable, easy comparison. |
| Checking API contracts | Automated | Suited for structure and data-rule verification. |
| Regression of core flows | Automated combined with selective manual checks | Cuts repetitive clicks while retaining experience review. |
| Exploring new increments | Directed manual, exploratory testing | Testers can form new questions from observations. |
| Evaluating usability | Involving users or specialists | Requires understanding intent and reactions in context. |
| High-load performance testing | Automated load tools and metric analysis | Needs controlled, repeatable load and measurement. |
| Security evaluation | Combining automated scans and expert review | Tools catch known patterns; experts assess logic and context. |

Do not automate a test just because it can be scripted. Weigh run frequency, stability, oracle clarity, maintenance cost, and the consequence of missed bugs. When requirements are volatile, exploratory testing often yields better insights than a brittle UI automation suite.

## 10. Managing Changing Requirements and Testware

In iterative development, change is routine. Changes come from user feedback, technical discoveries, defects, market conditions, or new risks.

When requirements change, the team must:

1. Record the change details and rationale.
2. Identify impacted requirements, rules, APIs, data, and flows.
3. Assess impacts on test cases, test data, oracles, and automation.
4. Update acceptance criteria and related examples.
5. Identify needed regression tests and residual risks.
6. Keep version history to know what baseline prior test results relied upon.

### 10.1. Traceability Between Requirements and Tests

A traceability matrix links user stories, criteria, test cases, defects, and test runs. Example:

| User Story / Requirement | Criterion | Test Case | Type / Level | Latest Result |
| --- | --- | --- | --- | --- |
| Course enrollment | Eligible with open seats confirms one enrollment. | TC-ENR-VALID | Functional / system | Pass on recorded build |
| No duplicate enrollment | Resubmitting does not create a second record. | TC-ENR-IDEMPOTENT | Functional / integration | Pass or linked defect |
| Never exceed capacity | Two users competing for final seat allow at most one confirmed. | TC-ENR-CONCURRENT | Reliability / system | Needs data-state evidence |
| Data protection | Learners cannot view other learners' records. | TC-ENR-AUTHZ | Security / API, system | Tied to build and config |

IDs and outcomes in the table are illustrative. In real projects, results should point to specific test runs rather than generic status labels.

### 10.2. Managing Reusable Testware

Testware includes test cases, scripts, data, configs, environments, reports, and evidence. To reuse across cycles:

- Version-control test cases and scripts.
- Record the build, environment, and configuration for each test run.
- Generate data via repeatable scripts or fixtures.
- Clean up state between runs.
- Update tests when rules change.
- Log defects and lessons to build relevant regression checks.
- Protect sensitive data in logs and evidence.

If testware is neglected, regression suites end up checking outdated behavior or producing unreliable results.

## 11. Evaluating Quality and Risk in Each Cycle

Every cycle should produce an updated picture of quality, not just a tally of completed tasks.

### 11.1. Evaluation Questions

- Does the new increment meet acceptance criteria?
- Were existing flows adversely affected?
- Do high-priority risks have adequate evidence?
- Which defects were newly found, fixed, reopened, or remain open?
- Which tests were unexecuted or inconclusive, and why?
- Did non-functional quality change due to the increment?
- Are pipelines and environments stable enough for the next cycle?
- Are there findings to feed back to the product owner or users?

### 11.2. Useful Metrics

Teams can track:

- Proportion of requirements with acceptance criteria and test evidence.
- Test run breakdown: Pass, Fail, Blocked, Not run, and Inconclusive.
- Defects by severity, status, age, and origin area.
- Pipeline feedback time and failure rates split by product, test, or environment cause.
- Flaky test rate and rerun counts.
- Risk coverage and areas lacking evidence.
- Escaped defects across stages and issues found post-deployment.

Metrics must accompany definitions, denominators, scope, and context. For example, a rising pass rate might mean critical tests were dropped from scope; falling defect counts might reflect under-reporting. Never use a single metric to judge individual performance or make release decisions.

### 11.3. End-of-Cycle Decisions

After reviewing evidence, the team and authorized owners can:

- Accept the increment for further integration.
- Require defect fixes and rerun confirmation/regression tests.
- Defer a slice due to unready dependencies or environments.
- Reprioritize work based on newly uncovered risks.
- Accept residual risks formally with clear accountability.

Testers provide evidence and recommendations; accepting product risk rests with the role authorized by the organization.

## 12. Running Example: Four Increments of an Enrollment Feature

Suppose a team builds a course enrollment flow across four increments, aiming to deliver early value while preserving cumulative quality.

### Increment 1: View Course Catalog

**Scope:** displaying courses, searching, and filtering by semester.

**Testing needed:**

- Review requirements for data fields and filter rules.
- Unit tests for filtering and sorting logic.
- Component/API tests for returned payloads.
- System tests for the basic search flow.
- Usability and compatibility checks on supported platforms.

**Outputs:** confirmed criteria, test cases, execution results, and user feedback on finding courses.

### Increment 2: View Prerequisites

**Scope:** displaying academic prerequisites and determining whether a learner is eligible.

**Testing needed:**

- Partition testing on course completion states and boundary cases.
- Integration tests with the academic-record service.
- Access-control checks on viewing academic records.
- Regression on catalog search and listing from increment 1.
- Validating explanations shown when a learner is ineligible.

**Key risk:** stale academic record updates or inconsistent completion states.

### Increment 3: Enroll and Enforce Capacity

**Scope:** creating enrollments, preventing duplicates, and ensuring capacity limits hold.

**Testing needed:**

- Unit tests for eligibility rules.
- Integration tests for transactions saving enrollment and updating seat counts.
- Concurrency testing for competing requests on the last available seat.
- Retry testing after timeouts to verify idempotency.
- Regression on search, prerequisite checks, and access permissions.
- Performance measurement of enrollment under representative load.

**Key risk:** overbooking capacity, duplicate records, or inconsistent seat counts.

### Increment 4: Cancel Enrollment and Notify

**Scope:** canceling enrollment, freeing seats, and sending outcome notifications.

**Testing needed:**

- State transition and cancellation-deadline boundary tests.
- Integration tests with the notification queue and related services.
- Dependency failure, retry, and no-duplicate-side-effect tests.
- Regression on enrollment, capacity, history, and permissions.
- User validation on notifications and status comprehension.

**Key risk:** duplicate cancellations, wrong seat release, misdirected notifications, or failed downstream transactions.

### Cumulative Testing Picture

With each increment, the test suite expands:

| Milestone | New Tests | Regression Tests to Maintain |
| --- | --- | --- |
| After increment 1 | Catalog, search, filter, and display. | Foundational application checks. |
| After increment 2 | Prerequisites, record integration, and authorization. | Catalog, search, filter, and baseline flows. |
| After increment 3 | Enrollment, capacity, concurrency, retries, and performance. | All relevant increment 1 and 2 flows. |
| After increment 4 | Cancellation, notifications, retries, and state transitions. | Enrollment, capacity, authorization, history, and earlier flows. |

This example shows product capabilities growing step by step while regression testing protects existing behavior. Teams can automate stable checks at unit/API levels while keeping manual testing for exploration, demos, and UX evaluation.

## 13. Roles and Team Collaboration

Iterative development thrives when quality responsibility is shared. Testers are not solely responsible for quality; developers, product owners, operations, and users all contribute essential information or evidence.

| Role | Typical Contribution |
| --- | --- |
| Product Owner / business representative | Clarifies goals, priorities, rules, and accepts business outcomes. |
| Business Analyst | Analyzes requirements, terminology, examples, criteria, and traceability. |
| Developer | Reviews designs/code, writes unit/component tests, fixes defects, and supports investigation. |
| Tester / QA | Analyzes risks, designs tests, explores, executes, evaluates evidence, and reports. |
| QA lead / test lead | Supports strategy, criteria, resource coordination, and test risk tracking. |
| DevOps / SRE | Supports pipelines, environments, deployment, observability, and operational reliability. |
| Users / domain experts | Validate workflows, usability, and real-world fitness. |

In small teams, one person may wear multiple hats. Regardless of structure, clarify who authorizes rules, who fixes defects, who maintains environments, and who accepts risks.

## 14. Common Mistakes

- **Leaving testing to the end of the cycle:** compresses bug fixing and requirement clarification, delaying integration bug discovery.
- **Testing only the new increment:** overlooks impacts on existing functionality and data.
- **Treating DoD as a formalistic checkbox:** lacks backing evidence or fails to reflect actual risk.
- **Relying solely on UI end-to-end tests:** slows pipelines, complicates diagnosis, and creates flakiness.
- **Neglecting regression maintenance:** each cycle risks breaking previously verified behavior.
- **Automating indiscriminately:** creates hard-to-maintain tests with unclear oracles or low rerun value.
- **Ignoring flaky tests:** erodes alert trust until the team ignores pipeline failures.
- **Failing to update the test basis:** test cases keep verifying obsolete rules.
- **Measuring only test or defect counts:** obscures evidence quality and untested risks.
- **Not feeding operational feedback into future cycles:** recurring issues persist despite real-world telemetry.

## 15. Practice Checklist for an Iteration

Before and during each cycle, teams can use this checklist:

- [ ] Increment goals, scope, and risks are agreed upon.
- [ ] Requirements, examples, and acceptance criteria are clear enough to verify.
- [ ] Dependencies, environments, data, and observability needs are identified.
- [ ] Test conditions cover success, failure, and relevant boundaries.
- [ ] Static testing is performed when requirements, designs, code, or configs change.
- [ ] Appropriate unit/component and integration tests have run.
- [ ] System/acceptance tests are executed when the increment meets readiness conditions.
- [ ] Regression scope is selected based on change impact and risk.
- [ ] Automated tests produce reliable results; flaky tests are tracked and investigated.
- [ ] Relevant non-functional testing is considered early.
- [ ] Defects include reproduction steps, data, environment, and evidence.
- [ ] Untested risks and limitations are logged and escalated to decision makers.
- [ ] Feedback from demos or operations enters the backlog and test basis.
- [ ] Results, testware, and changes are stored with traceable versions.

## Conclusion

In iterative and incremental development, each cycle both adds new capabilities and re-verifies the existing foundation. Testing must join when requirements are clarified, accompany design and construction, verify at appropriate levels, and feed insights into the next cycle. Definition of Ready and Definition of Done align teams on start and completion standards; CI and automation provide frequent feedback; regression testing protects cumulative behavior; and risk assessment directs effort where evidence matters most. When testware, data, and results are maintained with version control, teams can move quickly while keeping quality under control across every increment.
