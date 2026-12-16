# Distinguishing Functional Test Scope from Test Resource Sizing

> **Levels and Scope** — Lesson in module **VALIDATION_TESTING_FUNDAMENTALS**. When planning testing, teams must answer two distinct questions: *which features and behaviors will we check?* and *how much effort, data, load, and time are required to check them?* Functional scope identifies which parts of the product are evaluated; resource sizing describes the scale of resources and conditions needed to execute testing. Distinguishing both aspects yields realistic plans and prevents confusing "having tested a lot" with "having tested the right key risks."

## Learning Objectives

After this lesson, you can:

1. Explain **functional test scope** and **test resource sizing**.
2. Distinguish functional scope from test case counts, data volume, system load, staffing effort, duration, and infrastructure.
3. Analyze why two test cycles with identical functional scope can require different resource scales.
4. Analyze why the same budget or staffing count can cover different functional scopes.
5. Identify drivers that increase effort and resources: complexity, risk, data, environment, integrations, platforms, automation, and regression.
6. Estimate test work by activity, capacity, and constraints while stating assumptions and uncertainty.
7. Build a table linking scope, risk, approach, resources, and evidence to track changes.
8. Adjust plans when resources are insufficient while remaining transparent about untested areas and residual risks.

## 1. Opening Scenario: How Many Resources Does "Testing Payments" Need?

A team prepares to test an online store's payment feature. The product owner says: "Just check the payment feature." The project manager asks: "So do we need two testers for two days or four testers for one week?"

Those two questions refer to different things.

**Functional scope** answers: which payment behaviors will the team check? For example: calculating totals, successful payment, declined payment, timeouts, retries, updating order status, permissions, and notifications.

**Resource sizing** answers: how much effort and what conditions are needed to perform those checks? For example: hours of analysis and design, skilled staff, transaction data, test accounts, sandboxes, environments, monitoring tools, and regression runtimes.

If testing only one valid card flow in a sandbox, the team may need minimal data and time. If testing additional payment methods, regions, browsers, concurrent transactions, heavy load, and accounting integration, scope or testing depth grows; resource needs can rise sharply.

A common mistake is equating **test case count** with scope or effort. A simple test case may run in seconds; another may require data setup, multi-service synchronization, and hours of log analysis. Conversely, a large automated suite can execute quickly on ready infrastructure.

This lesson separates three questions:

1. **What to test?** — Functional scope and risks.
2. **At what scale?** — Variant counts, data size, concurrent users, platform counts, or load duration.
3. **What resources are needed?** — Staffing, skills, time, environments, tools, and cost.

The three questions are linked, yet one question's answer cannot substitute for another's.

## 2. What Is Functional Test Scope?

**Functional test scope** is the set of features, business rules, user flows, states, interfaces, and behaviors chosen for evaluation in a test activity or cycle.

Scope typically specifies:

- Which features or modules are included.
- Which business flows and behaviors need verification.
- Which rules, boundary conditions, exceptions, and states need checking.
- Which user roles and permissions are considered.
- Which interfaces or integrations fall under test.
- Related quality attributes, such as security, usability, or performance.
- What is out of scope, undefined, or tested only conditionally.
- Test basis and risks used for selection.

Scope is not necessarily a list of screens. One feature can span screens, APIs, services, and states. For instance, "refunds" spans refund requests, permission checks, transaction state checks, issuing commands to the payment gateway, updating orders, and notifying outcomes.

### 2.1. Scope Is Not Just Feature Count

Suppose two teams both claim to test login. Team A tests only successful login with valid accounts. Team B also tests wrong passwords, locked accounts, attempt limits, expired sessions, logout, access rights, and recovery scenarios.

Both write "login" in their scope list, yet testing depth and verified conditions differ. Thus scope must describe **behaviors and conditions**, not just feature names.

### 2.2. Functional Scope vs. Overall Test Scope

Overall test scope can be broader than functional scope. It may include:

- Features and business flows.
- Non-functional attributes.
- Platforms, browsers, and devices.
- Data, roles, and configurations.
- Integrated components and dependencies.
- Test levels such as unit, integration, system, or acceptance.

Therefore, when stating "functional scope," clarify which product behaviors are described. Overall test scope additionally indicates **under what conditions, levels, and attributes** those behaviors are evaluated.

## 3. What Is Test Resource Sizing?

In this lesson, **test resource sizing** refers in a planning sense to the scale of resources and conditions needed to design, prepare, execute, evaluate, and report tests. It spans multiple dimensions rather than a single number.

### 3.1. Human Resources

- Number of participants.
- Required skills: domain, API, security, performance, automation, data.
- Experience level and product ramp-up time.
- Availability of specialists, product owners, and operators.
- Parallel execution capacity and coordination overhead.

Two testers may have different capabilities. Someone experienced in API testing and log analysis may finish certain tasks faster than someone new to the system. However, do not infer productivity solely from titles or years of experience.

### 3.2. Effort and Duration

Distinguish:

- **Effort:** total labor volume, usually measured in person-hours or person-days.
- **Duration:** calendar time from start to finish, including wait times and dependencies.
- **Capacity:** actual working hours the team can dedicate to the activity within a period.

For example, a 40-hour task will not necessarily finish in one day with five people. There may be environment dependencies, single-specialist bottlenecks, waiting for data, or work that cannot be safely split.

### 3.3. Data and Load Scale

Depending on test type, data resources may include:

- Counts of records, accounts, orders, or transactions.
- File sizes and storage capacity.
- Number of data variants.
- Data generation and cleanup speed.
- Concurrent users or request rates.
- Load sustain duration.
- Boundary data, large datasets, historical data, and migration data.

This dimension is critical in performance, scalability, data migration, and batch processing tests. However, a huge dataset does not automatically create broader functional scope.

### 3.4. Environment and Infrastructure

- Number of environments needed.
- Servers, containers, databases, and dependent services.
- CPU, RAM, storage, and bandwidth.
- Sandboxes, mock services, or real devices.
- Browsers, operating systems, and devices.
- Measurement, monitoring, logging, tracing, and result storage tools.
- Access permissions, certificates, and test secrets.

A large load test may require dedicated infrastructure, whereas a requirements review needs no application servers. Never size resources from test case counts alone.

### 3.5. Testware and Tools

Resources also include:

- Test plans, test cases, test procedures, and checklists.
- Scripts, frameworks, and test harnesses.
- Seed/reset datasets.
- Mocks, stubs, and service virtualization.
- Automation pipelines and runners.
- Test management, defect tracking, and reporting tools.
- Maintenance time for testware after changes.

Automation can reduce repeated execution effort, yet requires upfront cost to build, stabilize, and maintain.

## 4. Separating Three Axes: Functional Scope, Test Scale, and Execution Resources

To avoid confusion, use three separate axes:

| Axis | Question | Example |
| --- | --- | --- |
| **Functional scope** | Which product behaviors or parts are tested? | Login, payment, refund, authorization |
| **Test scale / load** | With how much data, variants, users, or duration? | 1 million records; 2,000 concurrent users; 30-minute load run |
| **Execution resources** | How many people, effort, environments, and tools are needed? | 2 testers, 40 hours effort, dedicated staging, load generator |

The three axes can influence each other, yet are not identical.

### 4.1. Same Functional Scope, Different Load Scale

Two plans both test product search:

- Plan A tests search with 100 products and 10 concurrent users.
- Plan B tests search with 10 million products and 5,000 concurrent users.

Both share the same functional scope: entering keywords, filtering, and displaying results. Yet data and load scales differ vastly; Plan B requires far more environment, tooling, data, and performance analysis effort.

### 4.2. Same Resources, Different Functional Scope

A team has 40 hours of effort for testing. The team can:

- Spend all 40 hours deeply testing the payment flow.
- Or run basic checks across payment, login, cart, and orders.

Both choices consume the same effort budget yet produce different coverage and depth. Choose based on risk and objectives while clearly recording what remains untested.

### 4.3. Same Test Case Count, Different Effort

A test case checking a button label may take seconds. A test case checking transaction timeouts, delayed callbacks, and reconciliation may require multiple steps, data, logs, and coordination.

Therefore:

- Test case count does not directly measure effort.
- Checklist line count does not directly measure coverage.
- Script runtime hours do not reflect total design, analysis, and defect-handling time.
- Tester headcount does not by itself tell capacity or completion time.

## 5. Functional Scope Can Be Described at Multiple Levels

Scope should decompose from goals into concrete behaviors for estimation and traceability.

### 5.1. From Business Goal to Features

Online store example:

| Description Level | Content |
| --- | --- |
| Business goal | Customers can buy and receive goods |
| Journey | Product search → cart → checkout → order tracking |
| Features | Search, cart management, pricing, payment, order management |
| Test conditions | Find products; calculate right total; payment success/failure; status updates |
| Test cases | Data, preconditions, execution steps, expected results |

Decomposition prevents overly vague scope. A line saying "test ordering" must translate into evaluable flows and conditions.

### 5.2. Functional Scope Is Not Identical to Test Levels

Test levels answer **at which level of the system testing occurs**:

- Unit/component: a function or component.
- Integration: interactions between components.
- System: the complete system.
- Acceptance: meeting acceptance criteria and usage needs.

One feature can be tested at multiple levels. Payment example:

| Feature | Unit/Component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- |
| Total calculation | Price and fee functions | Cart calls pricing service | User sees total at checkout | Business representative confirms pricing rules |
| Payment | Transaction state handling | Backend talks to gateway | Buyer completes ordering flow | Product owner confirms flow meets criteria |
| Authorization | Permission check function | API and identity service | User sees only own transactions | Business/security confirms right access |

Functional scope indicates which behaviors to evaluate; level indicates the system boundary at which checking happens.

### 5.3. Functional Scope and Test Types

The same feature can be tested against multiple objectives:

- Functional: does behavior match rules?
- Performance: do response time and throughput meet targets?
- Security: can users access or modify data without permission?
- Usability: do users understand and complete tasks?
- Compatibility: is behavior stable across supported platforms?
- Reliability: does the system maintain and recover right behavior on errors?

For example, login has functional scope covering authentication, sessions, and logout; yet it may also need performance, security, usability, and compatibility testing on that same feature.

## 6. Factors That Increase Resource Needs

### 6.1. Business Complexity

More rules, states, and exceptions raise analysis and design effort. A feature with 3 simple states is easier to test than a workflow with 20 states and many transition conditions.

### 6.2. Number of Integrations and Dependencies

Each external service can add:

- Contracts to verify.
- Configs and environments.
- Data and accounts.
- Error and timeout states.
- Vendor coordination.
- Cross-system consistency checks.

Interactions among dependencies can multiply scenario counts rapidly. Testing every combination is not always necessary; select using risk and test design techniques.

### 6.3. Number of Platforms and Configurations

Testing across multiple browsers, devices, OSes, locales, or configs increases variant counts. Define the official support matrix, then prioritize representative combinations instead of expanding arbitrarily.

### 6.4. Data and Load Scale

Generating 100 test records differs from generating millions of relational records. Testing 5 concurrent users differs from peak load, spike, or long-duration soak testing.

Data sizing must consider both content and quality:

- Is value distribution representative?
- Are there duplicate, missing, invalid, or complex relational records?
- Are historical and post-migration data present?
- Can data be recreated and cleaned safely?
- Does data contain sensitive info?

### 6.5. Risk Level and Testing Depth

High risk demands stronger evidence: more boundary cases, negative checks, security tests, independent reviews, regression runs, or representative environments.

A simple feature handling money, personal data, or safety can still require more resources than a complex low-impact feature.

### 6.6. Product and Testware Maturity

Stable environments, reproducible data, and reliable automated regression can reduce repeated effort. Frequent broken builds, flaky tests, missing docs, and inconsistent environments force extra investigation and prep time.

### 6.7. Changes and Regression Testing

A small change in a shared component can affect many features. Effort covers not just new tests but also:

- Impact analysis.
- Retesting.
- Selecting regression tests.
- Checking related integrations.
- Updating testware.
- Investigating new failures.

## 7. Estimating Test Resources

Estimates are evidence-based forecasts, not absolute guarantees. State assumptions, uncertainty, and dependencies that could alter outcomes.

### 7.1. Activity-Based Breakdown

A straightforward approach splits work into groups:

| Work Group | Examples |
| --- | --- |
| Analysis | Requirements review, condition identification, risk analysis |
| Design | Writing test cases, expected results, test data design |
| Preparation | Environments, accounts, data, tools, and permissions |
| Execution | Running manual/automated tests, collecting evidence |
| Investigation | Analyzing failures, reproducing, coordinating debugging |
| Retest/regression | Verifying fixes and related impacts |
| Reporting/closure | Summarizing results, untested scope, and risks |

Do not estimate only execution time. On many projects, preparation, analysis, and defect handling take a major share of effort.

### 7.2. General Estimation Formula

Expressed conceptually:

~~~text
Total effort =
  analysis effort
+ design effort
+ data/environment preparation effort
+ execution effort
+ defect investigation and reporting effort
+ retest and regression effort
+ reporting and handover effort
~~~

The formula is only a breakdown frame. Depending on the project, add reviews, automation, security checks, performance checks, vendor coordination, and contingencies.

### 7.3. Historical Estimation

If the team has prior cycle data, compare:

- Requirement counts and complexity.
- Condition/test case counts.
- Ratio of automated vs. manual tests.
- Platform and dependency counts.
- Blocked/flaky test rates.
- Investigation and retest effort.
- Environment preparation time.

Historical data must be normalized. A cycle with 100 simple test cases cannot be compared directly to one with 100 complex integration test cases.

### 7.4. Three-Point Estimation

For tasks with high uncertainty, use three values:

- **Optimistic (O):** favorable conditions, minimal obstacles.
- **Most likely (M):** most probable scenario.
- **Pessimistic (P):** notable yet plausible dependencies or obstacles.

A simple PERT calculation:

\[
E = \frac{O + 4M + P}{6}
\]

Example environment preparation effort:

- O = 4 hours.
- M = 6 hours.
- P = 14 hours.

\[
E = \frac{4 + 4(6) + 14}{6} = 7 \text{ hours}
\]

7 hours is an expected estimate under those assumptions, not a guarantee the environment will be ready in 7 hours. If vendor dependencies or admin rights are unclear, log separate risks and contingency plans.

### 7.5. From Effort to Duration

Suppose a team has 3 testers, each averaging 5 focused work hours per day for the test cycle. A total effort of 60 hours might correspond to:

\[
\text{Preliminary duration} = \frac{60}{3 \times 5} = 4 \text{ workdays}
\]

This is only a simple capacity division. Actual calendar time may be longer because:

- Tasks have sequential dependencies.
- Only one person holds required expertise or access rights.
- Environments or external services require waiting.
- Defects need developer fixes before retesting.
- Meetings, coordination, and other duties reduce capacity.
- A test suite cannot always be split into completely independent slices.

Never confuse total person-hours with calendar days.

## 8. Planning Example: Same Payment Scope, Two Resource Levels

### 8.1. Defined Functional Scope

A payment functional test cycle includes:

1. Calculating totals and fees.
2. Successful payment.
3. Declined payment.
4. Timeouts and delayed responses.
5. Resent duplicate requests.
6. Updating transaction and order statuses.
7. Transaction view permissions.

Suppose both options keep these same seven functional groups.

### 8.2. Option A — Basic Functional Verification

- One staging environment.
- Payment gateway sandbox.
- One primary supported browser.
- Small, resettable order dataset.
- Manual testing combined with existing unit/contract tests.
- No heavy load testing in this cycle.

This option suits an initial feedback cycle if goals and risks are clearly bounded. However, it cannot support conclusions that performance or broad compatibility passed.

### 8.3. Option B — Deep, Multi-Condition Verification

- Multiple browsers and devices per support matrix.
- Large transaction datasets with history.
- Testing timeouts, delayed callbacks, retries, and concurrency.
- Sandbox integration across multiple response configurations.
- Security authorization testing.
- Load testing for relevant endpoints.
- Capturing logs, traces, and reconciling data.

Option B still tests the same seven functional groups, yet condition scale, depth, load, and evidence are much greater. Thus it needs more tools, data, expertise, and time.

### 8.4. Comparison

| Dimension | Option A | Option B |
| --- | --- | --- |
| Functional scope | 7 listed groups | Same 7 groups |
| Condition depth | Basic flows and key errors | Many variants, boundaries, and failure scenarios |
| Data | Small dataset | Large dataset, diverse states |
| Platforms | One primary config | Multiple browsers/devices |
| Load | No heavy load measured | Dedicated load testing |
| Staffing | Small team | Needs performance/security skills and coordination |
| Permitted conclusion | Functional behavior under executed conditions | Broader evidence across tested behavior, load, and platforms |

Both can be reasonable plans in different contexts. Choice depends on release goals and acceptable risk.

## 9. Mapping Scope to Resources in a Table

The table below reveals which methods and resources each functional item requires.

| Functional Item | Risk | Checks | Data/Load Scale | Required Resources |
| --- | --- | --- | --- | --- |
| Total calculation | Wrong charges | Price, discount, rounding boundaries | Representative and boundary order set | Business tester, test data |
| Successful payment | Wrong status | API and end-to-end | Sandbox transactions | Accounts, sandbox, logs |
| Timeout/delayed callback | Duplicate transactions or state drift | Fault simulation, retries, reconciliation | Multiple event sequences | Integration tester, mocks, traces |
| Transaction permissions | Data exposure | Valid and unauthorized roles | Multiple accounts/roles | Security skills, isolated data |
| Load handling | Slow or rejected requests | Load/stress/soak per goal | Defined users, RPS, duration | Infrastructure, load tool, specialist |

From this table, the team can spot items lacking needed resources. For example, load testing is in scope yet lacks infrastructure or approved load targets. Clarify or adjust the plan before reporting outcomes.

### 9.1. Management Matrix Template

Use this template in test plans or management tools:

~~~text
Scope ID:
Feature / flow:
Test basis:
Conditions to test:
Test level / type:
Risk level:
Data and scale:
Environment / platforms:
Staffing / skills:
Tools / infrastructure:
Estimated effort:
Dependencies / assumptions:
Status:
Evidence to retain:
Residual risk:
~~~

This template traces from scope to resources and evidence. A standalone form is unnecessary if existing tracking tools already capture all fields.

## 10. Adjusting When Resources Are Insufficient

When estimated effort exceeds capacity, make transparent trade-offs. Options:

- Prioritize high-risk features and conditions.
- Trim redundant variants using sound data/combinatorial design techniques.
- Automate stable, repetitive checks.
- Use simulated environments or data for suitable dependencies.
- Split testing across multiple cycles.
- Add specialists or infrastructure for critical risks.
- Negotiate schedule or scope with authorized decision-makers.
- Clearly document untested items and risks requiring acceptance.

Never quietly drop critical items to hit a deadline. When reducing scope, update the test plan, inform stakeholders, and specify which evidence will be absent.

### 10.1. Risk-Based Prioritization

Qualitative assessment considers:

- Likelihood of failure occurring.
- Impact on users, organization, or other systems.
- Detectability before causing harm.
- Uncertainty in requirements or design.
- Safety, security, or compliance obligations.

Example:

| Item | Priority Direction Under Resource Constraints |
| --- | --- |
| Double-charging transactions | Very high priority; test retries, timeouts, and consistency |
| Unauthorized user views transactions | Very high priority; test roles and unauthorized access |
| Wrong shipping fee at threshold | High priority; test below, at, and above boundary |
| Minor secondary icon misalignment | Can defer if it neither blocks tasks nor impairs accessibility |

Levels are illustrative. Context can alter severity; for example, a UI layout bug on the payment confirmation button can have far greater impact than an ordinary display flaw.

### 10.2. Keeping Transparency Between Scope and Capacity

If a feature remains in scope yet lacks resources to test, mark it not run or blocked. Never convert it into "tested" by running an unrepresentative check.

Distinguish:

- **Out of scope:** explicitly decided to exclude from this cycle.
- **Not run:** planned yet not executed.
- **Blocked:** unable to execute or evaluate due to obstacles.
- **Partially tested:** only a subset of conditions or variants tested.

Statuses must follow team conventions. What matters is that reports never hide evidence gaps.

## 11. Measuring Scope and Resource Usage

Track **functional coverage** and **resource consumption** separately.

### 11.1. Scope and Coverage Indicators

- Number of requirements/flows in scope.
- Number of identified test conditions.
- Percentage of requirements with linked tests.
- Percentage of conditions executed.
- Whether high-risk items have evidence.
- Counts of pending, blocked, not run, and out-of-scope items.

For instance, if 20 requirements are in scope and 18 have linked test cases, requirement-to-test linkage is 18/20 = 90%. That metric describes linkage, not 90% quality or 90% passing behavior.

### 11.2. Resource and Execution Efficiency Indicators

- Actual effort vs. estimate.
- Actual duration vs. schedule.
- Hours waiting on environments or dependencies.
- Infrastructure and tool utilization.
- Test suite execution duration.
- Effort spent on investigation, retest, and regression.
- Testware creation and maintenance cost.
- Rate of flaky or rerun tests.

A cycle exceeding estimated effort does not necessarily mean poor estimation; it may stem from finding many severe defects or slow external dependencies. Analyze causes rather than looking solely at arithmetic variance.

### 11.3. Do Not Substitute Resource Metrics for Quality

- More testers do not guarantee appropriate scope.
- More test cases do not guarantee key risks are covered.
- Large datasets do not guarantee representative data.
- Fast test runs do not guarantee reliable tests.
- High pass rates do not prove the product meets every need.
- Low resource usage does not equal efficiency if severe risks were missed.

Metrics are useful only when tied to objectives, definitions, scope, and interpretation limits.

## 12. Common Confusions

| Confusion | Accurate Understanding |
| --- | --- |
| "Large scope means many test cases." | Possibly, though complexity, risk, reuse, and automation also affect counts. |
| "Many test cases mean broad scope." | One feature can have hundreds of test cases; many tests may still cover a narrow scope. |
| "Same scope requires same tester count." | Needs depend on skills, data, environments, automation level, and testing depth. |
| "40 hours effort means one person finishes in five days." | True only with full capacity, zero wait times, and cleanly divisible work. |
| "Adding more people always shortens schedules." | Dependencies, communication, and environments can limit parallelism. |
| "Heavy load testing expands functional scope." | It increases load/condition scale and evaluated attributes; it does not necessarily add features. |
| "Out of scope means zero risk." | Risk remains; record exclusion rationale and mitigation plans. |
| "Automation always reduces total resources." | Carries build, maintenance, infrastructure, and flakiness costs; ROI depends on frequency and stability. |

## 13. Practice Exercise: Scoping and Estimating a Discount Code Feature

### Context

An online store adds discount codes with approved rules:

- Only one code per order.
- Valid code gives 10% off goods subtotal, capped at 100,000 VND.
- Code applies only to eligible product categories.
- Expired or invalid codes are rejected.
- Upon order confirmation, the system persists code and discount amount.

The test cycle aims to verify the feature on the website in a staging environment. The team has two testers; order service and sandbox are available. No accounting integration environment exists yet.

### Tasks

1. Define functional scope and key test conditions.
2. List at least three test-scale dimensions that might need expansion.
3. List needed resources beyond the two testers.
4. Break down effort by activity.
5. With only 24 person-hours available, propose risk-based prioritization and state untested items.
6. Explain why test case count alone is insufficient.

### Analysis Guide

**1. Functional scope**

- Applying valid codes.
- Calculating 10% discount and 100,000 VND cap.
- Rejecting expired or nonexistent codes.
- Checking category eligibility.
- Allowing only one code per order.
- Saving code and discount amount on confirmation.
- Checking order total and status post-discount.

**2. Test scale**

- Number of orders and product records.
- Variants of codes, expiration dates, and categories.
- Concurrent requests when multiple users claim the final code use.
- Number of browsers/devices per support matrix.

**3. Resources**

- Two testers.
- Product owner or domain expert to clarify missing rules.
- Developers supporting logs and bug fixes.
- Staging, sandbox, accounts, and test data.
- Test/defect management and logging tools.
- Potentially performance specialist if load goals are added.

**4. Illustrative effort breakdown**

| Activity | Hypothetical Effort |
| --- | ---: |
| Requirements and risk analysis | 3 hours |
| Test and expected result design | 5 hours |
| Data/environment setup | 3 hours |
| Test execution | 7 hours |
| Investigation and retest buffer | 3 hours |
| Regression and reporting | 3 hours |
| **Total** | **24 hours** |

This is a hypothetical practice estimate, not a universal benchmark. If many defects arise or environments prove unstable, actual effort can increase.

**5. Prioritization with only 24 hours**

Prioritize testing maximum discount cap, expired codes, ineligible categories, single-code rule, accurate persistence of discount and total. Clearly mark untested items such as high concurrent load or accounting reconciliation due to missing environment. Do not report those two as passed.

**6. Why test case count is insufficient?**

A category-rule test case may run fast; a test for final-code contention needs data, multiple sessions, and state analysis. Equal test case counts can carry vastly different effort. Account for complexity, data, dependencies, environments, and required evidence.

## 14. Knowledge Self-Check

**Q1.** What question does functional test scope answer?

**Answer:** Which product features, behaviors, rules, flows, and conditions will be tested in a defined cycle or for a defined objective.

**Q2.** Is test resource sizing simply the number of test cases?

**Answer:** No. It covers effort, duration, staffing, skills, data, load, environments, tools, and conditions needed to run tests. Test case count is only one factor that may affect it.

**Q3.** Does it make sense for two test cycles with identical functional scope to need different resources?

**Answer:** Yes. Data scale, load, platforms, testing depth, environments, automation, and risks can differ.

**Q4.** Does 60 hours of effort with three testers guarantee completion in four days?

**Answer:** No. Division gives only a rough baseline. Dependencies, environment waits, skills, sequential tasks, and actual capacity can extend schedules.

**Q5.** When short on resources, should the team quietly drop a high-risk item?

**Answer:** No. Discuss with authorized owners, prioritize transparently, update scope, and record untested risks explicitly.

**Q6.** Does load testing with 5,000 concurrent users necessarily widen functional scope?

**Answer:** Not necessarily. It increases load scale and performance evaluation depth for relevant features. Functional scope may remain unchanged.

**Q7.** Does a suite of 200 passing test cases prove the entire scope was tested?

**Answer:** No. You need to know which requirements and risks those tests link to, which conditions ran, what is blocked/not run, and which environment was used.

## 15. Summary

Functional scope and test resource sizing are two related yet distinct dimensions:

- **Functional scope** defines which behaviors, features, rules, and flows are evaluated.
- **Test scale** describes variant counts, data size, user counts, request rates, and test duration.
- **Execution resources** encompass staffing, skills, effort, duration, environments, infrastructure, data, and tools.
- The same functional scope can require different resources when depth, load, platforms, or dependencies change.
- The same budget can cover different scopes; teams must prioritize by risk and keep untested areas transparent.
- Estimation should decompose by activity, use historical or three-point data when suitable, and note assumptions and uncertainty.
- Test case counts, pass rates, or tester headcounts cannot by themselves prove quality or coverage.
- When resources fall short, adjust in a controlled manner, name decision-makers, and record residual risks.

**Practical principle:** clearly establish *what to test*, *at what scale*, and *what resources are needed* before committing to schedules. When these three questions are answered separately yet connected through risk and evidence, test plans become more realistic and test reporting more trustworthy.
