# Manual and Automated Testing Support Different Goals

> **Chapter:** Manual and Automated  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds the foundations of software testing from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and assessing risk-based coverage.

## 1. There Is No Single Testing Approach for Every Question

A team is developing a movie ticket booking feature. Before release, the team needs to answer many different questions:

- Do users understand how to select a showtime and seats?
- When a seat is already held by someone else, does the system reject the request properly?
- Is the total price accurate when a discount code is applied?
- Does a duplicate payment callback create two tickets?
- Can the API handle hundreds of concurrent requests within performance limits?
- Is the layout easy to use on small screens and accessible via keyboard?
- Does a small change break functionality that previously worked?

A tester can directly interact with the application to observe understandability, spot confusing areas, and try unexpected usage patterns. An automated test suite can send thousands of requests with controlled data, check invariants, and run regression after every change. Both are valuable, but they answer different questions.

**Manual testing** is an activity where a human directly executes or controls test steps, observes results, interprets behavior, and decides the next step. Tools can still assist with recording, generating data, capturing screenshots, or calling APIs; the key point is that a human controls and evaluates the testing activity.

**Automated testing** uses scripts, frameworks, or execution systems to prepare conditions, perform actions, observe results, and evaluate expected results according to programmed rules. Humans still design tests, select oracles, review results, and handle failures.

The two approaches are not mutually exclusive choices. Effective testing teams typically combine them based on goals, risk, frequency, stability, and maintenance cost.

### Learning Objectives

After this lesson, learners can:
- Explain the difference between manual and automated testing.
- Choose a testing approach based on the question to be answered and the risk to be reduced.
- Identify tasks suited to human exploration and tasks suited to repeated execution.
- Distinguish manual execution from using supporting tools.
- Design automated tests with clear data, oracles, setup, teardown, and evidence.
- Evaluate the cost of building, running, and maintaining automation.
- Combine manual exploratory, usability, and automated regression testing in the same strategy.
- Measure effectiveness by risk reduced, feedback quality, and diagnosability, not just test count.

## 2. Where Do the Two Testing Approaches Differ?

The main difference lies in who or what controls execution and interprets results.

| Aspect | Manual testing | Automated testing |
|---|---|---|
| Control | The tester directly executes and adjusts steps. | A script/framework executes according to predefined logic. |
| Observation | Humans can notice new or unexpected signals. | The machine checks observations that were programmed or collected. |
| Adaptation | Can change direction immediately when an anomaly is spotted. | Usually requires modifying scripts or data to change behavior. |
| Repetition | Can be time-consuming and easily vary between runners. | Can repeat quickly and consistently if the environment and data are controlled. |
| Scale | Difficult to manually repeat thousands of combinations or requests. | Can run many cases and integrate into a pipeline. |
| Initial cost | Usually lower to start a simple scenario. | Requires investment in design, code, framework, and environment. |
| Maintenance cost | Requires updating procedures and knowledge when the product changes. | Requires maintaining code, locators, fixtures, data, and infrastructure. |
| Judgment | Humans can evaluate understandability, suitability, and experience. | Only evaluates criteria that have been modeled. |
| Evidence | Notes, screenshots, videos, logs, and tester observations. | Reports, assertion results, traces, logs, metrics, and artifacts. |

One should not conclude that manual testing is always slow or automated testing is always accurate. A poorly designed script can run fast while checking the wrong conditions. A skilled tester can uncover issues that an automation suite was never programmed to look for.

## 3. Manual Testing Shines When Exploration Is Needed

Humans can recognize context, interpret ambiguous signals, and shift investigation direction. This is an advantage when the team does not yet know all failure modes or when the quality being evaluated involves user experience.

### 3.1. Suitable Situations

- Exploring a new, unstable feature.
- Evaluating usability and understanding of business flows.
- Observing UI, layout, content, and visual feedback.
- Trying unexpected behaviors based on observations during execution.
- Assessing experience across different users or roles.
- Investigating a failure with an unclear root cause.
- Checking a rare, infrequently repeated change, or one without a sufficiently stable oracle.
- Performing UAT when confirming real-world workflows.

### 3.2. Exploratory Testing

Exploratory testing is an approach in which learning about the product, test design, and test execution occur concurrently. Testers do not merely follow a fixed list of steps; they use observed results to choose the next step.

For example, while trying the ticket booking flow, a tester notices that the seat-hold notice disappears when switching tabs. They might continue by:
- Opening two tabs with the same account.
- Refreshing one tab.
- Logging in with another account.
- Waiting until the hold is nearly expired.
- Returning to the original tab and attempting payment.

A good exploratory session still has a goal, scope, data, duration, notes, and evidence. "Free exploration" does not mean lacking records or completion criteria.

### 3.3. When Does Manual Testing Help Uncover the Unexpected?

- Requirements are ambiguous or do not cover all usage patterns.
- The UI has many subtle signals such as focus, notifications, content order, or loading states.
- Input data is hard to predict completely.
- Users may follow journeys different from the happy path.
- An observed failure suggests a new hypothesis to test.

## 4. Automated Testing Shines When Repetition and Consistent Checks Are Needed

Automation fits when tests have conditions and outcomes clear enough for a machine to execute and evaluate stably.

### 4.1. Suitable Situations

- Regression for well-defined behavior.
- Frequently executed unit/component tests.
- API contracts and validation.
- Calculations, rules, and data invariants.
- Large data combinations that can be generated and checked by rules.
- Repeated checks across multiple builds or configurations.
- Post-deploy smoke tests.
- Migration or batch data checks with clear oracles.
- Load/performance tests requiring controlled load generation.
- Security checks with defined scope and expected results.

### 4.2. Why Is Automation Useful for Regression?

Once behavior is stable and checked repeatedly, automation can:
- Re-run after every change.
- Detect regressions early.
- Check many boundary values.
- Execute faster than manual repetition.
- Store consistent results and evidence.
- Run on a schedule or in CI/CD.

For example, every time discount logic changes, an automated test suite can verify defined rules: expired codes, orders below threshold, ineligible customer tiers, and valid cases. Testers still need to assess whether a new rule was missed.

### 4.3. Automation Does Not Understand the Goal on Its Own

A script only checks what it is written to check. If a test only asserts response status 200, it does not automatically know to verify the amount, order status, or number of tickets issued. Automation quality depends on test design and oracle quality.

## 5. Manual and Automated Are Not Test Levels

It is important to distinguish **execution approach** from **test level or test type**.

- Manual/automated describes who or what executes and evaluates test steps.
- Unit, component, integration, system, and acceptance describe scope/levels.
- Functional, performance, security, usability, compatibility, and accessibility describe the target or attribute being tested.

For example:
- Unit tests can be automated.
- An integration test can run automatically in CI or be executed manually by a tester through a tool.
- Usability tests usually require participants and human observation.
- Performance tests usually require automation to generate load and collect metrics.
- Acceptance tests can be executed by users or partially automated once criteria are stable enough.

Do not label usability as "manual" or unit as "automated" as if it were a mandatory relationship.

## 6. Comparing Benefits and Limitations by Goal

| Goal | Where manual usually has an advantage | Where automation usually has an advantage |
|---|---|---|
| Finding unknown issues | Flexible exploration and pivoting. | Can fuzz or generate data strategically, but requires definition. |
| Repeated regression | Can confirm directly, but labor-intensive. | Runs consistently and frequently. |
| Usability | Observes how users understand and react. | Can measure some behaviors, but cannot replace experience interpretation. |
| Visual UI | Assesses overall aesthetics and context. | Screenshot comparison and layout checks can catch rule-based differences. |
| API validation | Uses tools to quickly try individual cases. | Sends many inputs and systematically checks schemas and results. |
| Concurrency | Can observe some realistic scenarios. | Generates many concurrent requests with controlled repetition. |
| Performance | Difficult to generate high load manually. | Generates load and measures percentiles/throughput. |
| Security | Testers can explore unusual flows and permissions. | Static/dynamic checks and regression can run repeatedly. |
| UAT | Business users confirm workflow fit. | Can automate stable acceptance criteria. |

A single goal may need both. For instance, automation can compare screenshots against a baseline to detect layout shifts; humans need to review whether a shift is a defect or an intentional design update.

## 7. Choosing an Approach Based on the Testing Question

Do not start with the question "Can we automate this test?". Start with:
- What risk needs to be reduced?
- What needs to be observed?
- Is the expected result clear and stable enough?
- How many times does the test need to run?
- Is human judgment required?
- Can the environment and data be controlled?

### 7.1. Decision Matrix

| Characteristic | Leans toward manual | Leans toward automated |
|---|---|---|
| Unclear goal | Yes | Not yet suitable for full automation |
| Requires experience judgment | Yes | Only supports partial measurement |
| Clear, machine-comparable expected result | Possible | Yes |
| Runs frequently | Possible for review | Very suitable |
| Many data values/combinations | Hard to do manually | Suitable if the oracle is clear |
| Constantly changing UI | Flexible exploration | UI automation has high maintenance cost |
| Hard-to-control dependencies | Can observe directly | Requires sandbox/mock or stable setup |
| High risk, severe consequences | Expert review necessary | Repeated regression is very valuable |
| One-off execution | Often more economical | Investment may not pay off |

### 7.2. A Test Can Start Manual and Become Automated Later

A generally sensible flow:
1. Tester explores and understands behavior.
2. Team confirms requirements, rules, and oracles.
3. Test case is standardized.
4. Team selects parts with high enough frequency/risk to automate.
5. Manual testing continues exploring unmodeled variations.
6. Regression automation is updated when requirements change.

Do not automate a poorly understood scenario merely because it has been written down as a few steps.

## 8. Costs and Benefits of Automation

Automation has upfront costs and ongoing maintenance costs. Automating is only worthwhile when cumulative benefits exceed costs over a reasonable lifecycle.

### 8.1. Cost Items

- Test analysis and design.
- Writing scripts/frameworks/helpers.
- Setting up environments, data, and dependencies.
- CI/CD integration.
- Debugging failures and flaky tests.
- Updating when UI/API/contracts change.
- Managing secrets, accounts, licenses, and infrastructure.
- Reviews, documentation, and maintainer training.

### 8.2. Benefits

- Reduced execution time for repeated runs.
- Early feedback after changes.
- Increased number of testable combinations.
- Reduced repetitive manual effort.
- Increased regression detection capability.
- Consistent execution history and evidence.
- Support for more frequent testing in CI/CD.

### 8.3. Simple Benefit Calculation Example

Suppose a regression suite takes 3 hours to run manually each time and needs to run 8 times per month. Total effort is 24 hours/month.

If building automation takes 32 hours upfront and maintenance averages 4 hours/month, automated execution takes 20 minutes per run, totaling about 2 hours 40 minutes/month. This excludes result review, failure investigation, and infrastructure costs.

Execution time saved per month is about 21 hours 20 minutes. However, actual net benefit depends on stability, debugging cost, how often the suite runs, and whether testers use the saved time for higher-value activities.

Do not use a single ROI formula to decide every automation effort. A high-risk security test may be worth automating even with low run frequency; a brittle UI test may not be worth the investment even if run frequently.

## 9. Selecting Automation Candidates

Commonly good candidates:
- Have a clear expected result.
- Can reproducibly create initial state.
- Run frequently or across multiple configurations.
- Carry significant consequences if a regression goes undetected.
- Can be observed via APIs, state, or reliable oracles.
- Take significant manual execution time.
- Can run stably in a controlled environment.

### 9.1. Candidates Usually Not Yet Suitable

- Exploratory scenarios without stable conclusions.
- UI undergoing major daily changes.
- Tests requiring aesthetic judgment or human perception.
- Expected results still debated or unapproved.
- Non-reproducible setup with no owner.
- One-off, low-risk tests that are cheap to run manually.
- Scripts requiring workarounds more complex than the value they bring.

### 9.2. Priority Scoring

Candidates can be evaluated using factors such as:
- Run frequency.
- Failure risk/consequence.
- Requirement stability.
- Ability to automate setup and cleanup.
- Oracle reliability.
- Build and maintenance cost.
- Required feedback time.

There is no need to invent false numerical precision. A qualitative High/Medium/Low table can suffice to compare and explain decisions.

## 10. Choosing the Right Automation Layer

Automation is not just UI scripts. Checks can happen at many layers, generally picking the lowest layer that still provides suitable evidence.

| Layer | Example | Strengths | Limitations |
|---|---|---|---|
| Unit | Testing a discount calculation function. | Fast, isolated, easy to localize bugs. | Does not prove integration. |
| Component/service | Testing booking service with substituted dependencies. | Verifies component logic. | Depends on test double fidelity. |
| API/contract | Sending a seat-hold request and checking response/state. | Less UI-dependent, easy to create data. | Does not test the full UI experience. |
| Integration | Combining service with real database or queue. | Tests integration boundaries. | Slower and requires environment. |
| UI/end-to-end | Interacting from UI through to final outcome. | Covers user journeys. | Slow, sensitive to UI and environment changes. |
| Performance | Generating load and measuring latency/throughput. | Evaluates capacity under load. | Requires suitable environment and measurement method. |

### 10.1. Avoid Putting Everything at the UI Layer

If a discount rule can be verified at the unit/API layer, there is no need to use a browser to test every combination. UI automation should focus on integrated behavior and valuable user flows.

A few meaningful E2E tests can verify critical journeys; many smaller tests verify rules and states at the appropriate layer.

## 11. Designing Reliable Automation

An automated test needs parts similar to a manual test case:
- Goal and link to requirement/risk.
- Preconditions and fixtures.
- Input data.
- Steps or actions.
- Expected result and oracle.
- Assertions.
- Timeout/retry policy.
- Cleanup.
- Evidence on failure.

### 11.1. Arrange–Act–Assert Structure

A common pattern:

~~~typescript
// Arrange: prepare state and dependencies
const repository = new InMemoryFakeHoldRepository();
const service = new HoldSeatService(repository);
const now = 1000;

// Act: perform the behavior under test
const result = await service.hold(
  {
    id: "HOLD-1",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "H1",
    expiresAt: 5000
  },
  now
);

// Assert: compare observation with the expected behavior
expect(result).toBe("HELD");
~~~

This example illustrates structure, not real database or concurrency behavior. For API/integration tests, Arrange needs to create fixtures through appropriate paths and Assert needs to check both the response and required state/side effects.

### 11.2. Tests Must Be Independent

- Each test creates or receives fixtures with clear ownership.
- Does not depend on the order of previous tests.
- Data has its own namespace.
- Teardown does not delete resources from other runs.
- Tests can run individually and within the suite.
- On failure, evidence is sufficient to reproduce.

### 11.3. Assertions Must Be Meaningful

Avoid:
- Only checking that a response exists.
- Only checking HTTP 2xx.
- Only checking that an element appears without verifying content/state.
- Catching an exception and marking the test as passed.
- Ignoring cleanup errors or important side effects.

## 12. Controlling Flaky Tests

A flaky test is a test that can inconsistently pass or fail when the relevant code and conditions have not changed significantly. Flaky tests erode trust in automation and lead teams to ignore failures.

### 12.1. Common Causes

- Using fixed sleeps instead of waiting for conditions.
- Shared data or accounts.
- Test ordering affecting results.
- Unstable UI selectors.
- Uncontrolled clocks/timezones.
- Network/dependency fluctuations.
- Race conditions in setup or cleanup.
- Retries masking real failures.
- Tests relying on unnecessary animations or timing.

### 12.2. Ways to Reduce Flakiness

- Use explicit waits on meaningful states.
- Isolate data, sessions, and resources.
- Create fixtures deterministically.
- Use a test clock where appropriate.
- Use stable selectors based on accessibility/contracts.
- Distinguish product timeouts from test harness timeouts.
- Capture traces, screenshots, logs, and execution context.
- Investigate root causes before adding retries.
- Track flaky rate and resolution time.

Do not automatically rerun indefinitely until passing. Retries can help collect extra evidence, but the first-run result must still be recorded and investigated.

## 13. Manual Exploratory Testing Needs Structure

Exploratory testing does not need detailed scripts, but it needs a charter or session objective.

### 13.1. Sample Test Charter

~~~text
CHARTER:
Exploration goal:

SCOPE:
Feature / role / platform:

RISKS:
What could cause major consequences?

DATA AND ENVIRONMENT:
Account / state / build:

DURATION:
Session duration:

EXPLORATION AREAS:
Ideas or branches to try:

OBSERVATIONS:
Unexpected behaviors / questions / evidence:

RESULTS:
Defects / risks / questions / areas covered:
~~~

### 13.2. Recording Enough to Reproduce

When discovering an issue, record:
- Build, environment, and device/browser.
- Role and test data.
- Initial conditions.
- Actions performed.
- Expected and actual results.
- Screenshots/videos/logs if needed.
- Timestamp and correlation ID.
- Reproducibility and limitations.

Manual testing still requires quality evidence and test design. Documentation cannot be replaced by a tester's memory.

## 14. Usability and Accessibility Often Require Human Evaluation

Automation can check certain objective criteria:
- Elements have accessible names.
- Focus order matches the expected structure.
- Contrast ratio meets standards.
- Form fields have labels.
- No critical console errors.
- Layout does not overflow at selected viewports.

However, those checks do not fully answer:
- Do users understand the content?
- Do messages help them recover from errors?
- Does the flow feel confusing or stressful?
- Can users complete the task easily?
- Does the information order make sense in context?

Combine automated accessibility checks with keyboard testing, screen reader reviews, and usability sessions. Automation helps find rule-based defects; humans evaluate real-world experience and usability.

## 15. Regression, Smoke, and CI/CD

Automation is often highly valuable when placed at the right points in the development lifecycle.

### 15.1. Smoke Tests

Smoke tests quickly verify critical capabilities after a build/deploy:
- Application starts up.
- Login works.
- Critical APIs respond.
- A basic business flow is accessible.
- Essential dependencies are ready.

Smoke tests should be short, stable, and catch severe defects early. They do not replace full regression.

### 15.2. Regression Tests

Regression tests check existing behaviors after changes. They can be selected by:
- Changed components.
- Related dependencies.
- Affected requirements/risks.
- Defect history.
- Release scope.

Automation enables frequent runs, while manual exploratory testing remains necessary to catch unintended side effects.

### 15.3. Multi-Layered Pipeline

A pipeline can:
1. Run fast unit tests on commit.
2. Run component/API tests after build.
3. Run integration tests when dependencies are ready.
4. Run smoke tests after deploying to a test environment.
5. Run selective UI/E2E suites.
6. Run performance/security suites on schedule or at release gates.
7. Require manual/UAT review for changes affecting user experience or business behavior.

Not every test needs to run on every commit. Choose fast feedback for frequent changes and deeper checks at appropriate stages.

## 16. Manual and Automated Collaboration in One Workflow

Example of implementing a discount code feature:

| Phase | Manual contribution | Automated contribution |
|---|---|---|
| Clarifying requirements | Discuss ambiguous cases and exceptions. | Do not lock expected results while rules are unclear. |
| Initial exploration | Try UI, API, and different usage patterns. | May create experimental harnesses, not necessarily added to regression yet. |
| Confirming rules | Review expected results and business behavior. | Run decision table cases once rules are approved. |
| Regression | Spot-check experience and unintended changes. | Run stable rules across many data sets. |
| Release | UAT/visual review for critical flows. | Smoke/regression and integration checks. |
| Post-release | Gather feedback and explore real-world issues. | Monitor metrics/synthetic checks and add regression for bug fixes. |

Manual testing helps the team understand the product and surface new questions. Automation protects behaviors that are understood and require repeated checks.

## 17. Complete Example: Testing Strategy for Ticket Booking

### 17.1. Goals and Risks

The feature allows customers to choose a showtime, hold seats, apply a discount code, and pay. Risks:
- Two customers hold the same seat.
- Price is calculated incorrectly.
- Payment succeeds but no ticket is issued.
- Duplicate callbacks create duplicate tickets.
- A customer accesses someone else's order.
- UI causes confusion about seat hold status.

### 17.2. Checks Suited for Automation

- Unit tests for fee and discount calculations.
- API tests for validation, roles, and seat status.
- Integration tests for repository transactions/constraints.
- Contract tests for payment callbacks.
- Regression tests for idempotency and ticket issuance.
- Performance tests for searching showtimes and holding seats under load.
- Smoke tests for login and the basic booking flow.

### 17.3. Checks Requiring Manual Testing

- Do customers understand the remaining hold time?
- Is the message clear when a seat has just been held by someone else?
- Is the flow to switch showtimes or release seats easy to understand?
- Is the small-screen experience reasonable?
- Do users notice the total amount and fees before confirming?
- Are loading/error states misleading?

### 17.4. Scenarios That Can Be Combined

**Scenario: holding a seat that already has a hold**
- Automation: create hold H1, send request H2, assert response and invariant that only one hold remains active.
- Manual: observe the notification and how the UI updates seat status on conflict.

**Scenario: duplicate payment callback**
- Automation: send the same event ID twice, assert one logical payment and one ticket.
- Manual: review customer-facing notifications and order status after processing.

**Scenario: discount code**
- Automation: run defined rules and boundary values.
- Manual: explore how users understand eligibility conditions, code entry errors, and cart adjustments.

## 18. Measuring Effectiveness Without Chasing Test Counts

Automated test count is not the sole measure of quality. A large suite that is flaky, redundant, or weakly asserted can create a false sense of security.

### 18.1. Useful Metrics

- **Risk coverage:** critical risks have appropriate tests/evidence.
- **Requirement/rule coverage:** rules have tests and execution status.
- **Regression detection:** regression defects caught before release.
- **Feedback time:** time from change to actionable results.
- **Flaky rate:** proportion of tests with unstable outcomes.
- **Maintenance effort:** effort spent fixing tests and infrastructure.
- **Failure diagnosis time:** time to identify root cause from a failure.
- **Escaped defects:** defects discovered after release.
- **Manual exploration findings:** new issues discovered through exploration.

### 18.2. Reports Must Include Denominators and Context

Example:
- 42/50 rules have executed automated regression tests.
- 6 rules have tests that are currently blocked.
- 2 rules do not have tests yet.
- 3 UI tests flaked across 100 runs.
- Median feedback time is 12 minutes in the measured pipeline.

Do not call 42/50 "100% coverage" just because all 42 tests passed. State scope, coverage type, status, and untested areas clearly.

### 18.3. Evaluating the Value of Manual Testing as Well

Manual exploration can uncover defects not yet captured in requirements or test suites. Record findings, impact, reproducibility, and exploration time. Do not compare manual and automation productivity merely by executed case count because the two activities have different goals.

## 19. Common Mistakes

| Mistake | Consequence | Better approach |
|---|---|---|
| Treating automation as a full replacement for manual testing | Misses usability, exploratory findings, and unknown behaviors. | Maintain human exploration and evaluation. |
| Automating immediately while requirements are vague | Scripts encode wrong assumptions. | Clarify rules and oracles first. |
| Putting every test at the UI layer | Slow and brittle suite. | Pick the lowest layer that provides suitable evidence. |
| Counting scripts as a KPI | Encourages duplicate tests and weak assertions. | Measure risk coverage, feedback, and defect detection. |
| Retrying until passing | Masks real failures and erodes trust. | Record the first run, investigate flakiness, and retry with control. |
| Using automated tests with shared data | Results depend on ordering/parallel runs. | Isolated fixtures, namespaces, and cleanup. |
| Not maintaining tests | Outdated tests or false positives. | Owners, reviews, and update cadence. |
| Only manual regression | Time-consuming and prone to missing variants. | Automate stable, repetitive, high-risk parts. |
| Treating automated pass as zero remaining risk | Tests only prove the modeled scope. | Report limitations and continue exploration. |
| Ignoring poor failure messages | Slow debugging and ignored failing tests. | Clear assertions and sufficient evidence. |

## 20. Practice Exercise

### Scenario

The team is preparing to release a ticket exchange feature. The feature lets customers:
- Select an existing ticket.
- Select a new showtime with available seats.
- Calculate the price difference.
- Pay extra or receive a refund for the difference.
- Receive the new ticket.

Business requirements are approved for pricing rules, exchange eligibility, and deadlines. The UI is still being adjusted; APIs and domain services are relatively stable.

**Requirements:**
1. List the main risks.
2. Choose what should be tested manually and explain why.
3. Choose what should be automated and explain why.
4. Identify suitable layers for unit, API, integration, and E2E tests.
5. Propose an exploratory charter.
6. Propose a pre-release smoke/regression suite.
7. State how fixtures, payment sandbox, accounts, and evidence will be managed.
8. Propose reporting metrics and their limitations.

### Suggested Solution

**Manual**
- Explore how users locate tickets and choose a new showtime.
- Check content explaining the price difference.
- Observe errors when the new showtime sells out while the user is interacting.
- Review understandability of refund/extra-payment notifications.
- UAT with appropriate business roles.

**Automated**
- Unit tests for price difference calculation, fees, and exchange conditions.
- API tests for permissions, deadlines, and showtime status.
- Integration tests for transactions and ticket updates.
- Contract tests for the payment/refund provider sandbox.
- Regression for duplicate callbacks and preventing duplicate ticket issuance.
- Smoke tests for the basic ticket exchange journey.

**Exploratory charter**
- Goal: find ways users could lose state or misunderstand amounts during ticket exchange.
- Scope: switching showtimes, sold-out seats, higher/lower prices, timeouts, and navigating back.
- Data: CUSTOMER account, exchangeable ticket, available new showtime, and a nearly sold-out showtime.
- Evidence: build, device, steps, expected/actual, screenshots, and request/correlation IDs.

**Reporting**
- Rule coverage, risk coverage, regression pass/fail/blocked.
- Flaky rate and feedback time.
- Defects by severity and where they were found.
- Areas covered manually only or not yet automated.
- Explicitly state environment and result limitations.

## 21. Controlled Automation Adoption Roadmap

A team without automation does not need to start with a massive UI suite.

1. **Understand the product:** manual exploration to clarify behavior, data, and failure modes.
2. **Standardize the test basis:** confirm requirements, rules, expected results, and oracles.
3. **Build the foundation:** choose framework, environment, fixtures, secret handling, and reporting.
4. **Start at the right layer:** unit/API/component for stable, high-repetition rules.
5. **Integrate into the pipeline:** run smoke/regression at the needed feedback cadence.
6. **Add integration/E2E:** focus on boundaries and critical journeys.
7. **Measure and improve:** track flakiness, maintenance, risk coverage, and diagnosis time.
8. **Continue manual exploration:** use new insights to uncover risks not yet in the suite.

Every automated test needs an owner, goal, test data, oracle, evidence, and maintenance plan. If nobody owns fixing broken tests, the suite quickly loses value.

## 22. Manual vs. Automated Selection Checklist

### Goals and Risks
- [ ] Is the testing question clearly stated?
- [ ] Have risks and consequences of missing a defect been assessed?
- [ ] Is human judgment or user feedback needed?
- [ ] Is the expected result/oracle sufficiently clear and stable?

### Feasibility
- [ ] Can the test reproducibly create data and state?
- [ ] Can environments/dependencies be controlled?
- [ ] Does it need to run many times, across many builds, or with many combinations?
- [ ] Which automation layer provides suitable evidence at the lowest cost?

### Cost and Maintenance
- [ ] Have build, run, debugging, and maintenance costs been accounted for?
- [ ] Is there an owner and time allocated for updates?
- [ ] Can the test run independently and stably?
- [ ] Are failure messages and evidence sufficient for investigation?

### Combination and Reporting
- [ ] Is there exploratory/usability/manual review in areas requiring judgment?
- [ ] Is stable regression automated at an appropriate level?
- [ ] Have manual execution, automated execution, test level, and test type been distinguished?
- [ ] Does the report include denominators, scope, blocked/not run items, and limitations?

## 23. Key Takeaways

**Manual and automated testing support different goals.** Manual testing helps humans explore, interpret experiences, ask new questions, and evaluate behavior in context. Automated testing enables repeated execution, consistent checking, data/load scaling, and fast regression feedback.

Choose an approach based on the question to answer, risk, requirement stability, oracle availability, execution frequency, and lifecycle cost. Neither automate every action nor rely solely on manual testing for repetitive checks that can run reliably. Combine exploratory/usability testing with unit, API, integration, smoke, and regression tests at the right layers.

An automation suite is valuable when tests are independent, data is isolated, assertions are meaningful, failures are diagnosable, and someone maintains it. Manual testing is valuable when goals, scope, observations, and evidence are recorded. Before choosing an execution method, ask: **"What do I need to learn or prove, is human judgment needed, and which approach provides reliable evidence at a reasonable cost?"**
