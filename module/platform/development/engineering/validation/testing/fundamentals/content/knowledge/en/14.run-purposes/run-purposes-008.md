# Why an Old Regression Suite Needs Updating and Review

A team developing a ticketing platform had a regression test suite of hundreds of cases. For months, at every release, the team re-ran this suite and reported a high pass rate. After adding e-wallets, changing seat-hold rules, and migrating the payment service to a new API version, an incident still occurred: customers were charged yet bookings remained pending; some seats stayed held longer than specified; the refund screen displayed wrong amounts. Upon investigation, the team realized the old suite mostly tested card payments and happy paths. Many tests had run for so long that the team no longer knew which requirements they protected.

This is why a regression suite cannot be treated as a static list simply re-run forever. A **regression test suite** needs updating and review as the product, requirements, architecture, data, environment, usage patterns, or risks change. Otherwise, the suite may stay green while no longer representing what the system must guarantee.

This lesson belongs to the **Run Purposes** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It explains why old regression suites lose value over time, how to spot gaps and outdated tests, how to add cases driven by changes and risks, how to remove redundancy under control, and how to sustain a trustworthy test suite across releases.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain regression testing and the objective of a regression test suite.
2. State reasons why an old regression suite no longer covers current risks.
3. Identify obsolete tests, duplicate tests, flaky tests, oracle-less tests, and untraceable tests.
4. Analyze the impact of requirement, code, architecture, data, and dependency changes on regression scope.
5. Add test cases from defects, incidents, feature changes, and emerging risks.
6. Select a regression test set based on change scope, risk level, and execution time.
7. Evaluate whether a test should be kept, updated, added, split, merged, or retired.
8. Establish a review workflow, metrics, and ownership for maintaining the regression suite.

## 2. Regression Testing and the Regression Test Suite

**Regression testing** is executing appropriate tests to detect unintended deviations caused by a change in previously working functionality or related areas. A change can be a defect fix, feature addition, refactoring, library upgrade, configuration change, schema change, infrastructure change, or external service update.

A **regression test suite** is a maintained collection of test cases re-run during change scenarios to verify functions, attributes, and risks that must be protected.

A healthy regression suite typically features:

- Test cases with clear objectives and bases.
- Links to requirements, components, or risks.
- Independent and still-valid expected results.
- Reproducible data, environments, and reset mechanisms.
- Traceable execution statuses and evidence.
- Scope suited to available time, risk levels, and change frequency.

A regression test suite does not equal every test case ever created. An old test should only remain in the suite if it still protects a meaningful requirement, behavior, or risk and yields reliable results.

### 2.1. Distinguishing Confirmation Testing and Regression Testing

Both activities run close together yet serve different goals:

| Activity | Goal | Example |
|---|---|---|
| **Confirmation testing / re-testing** | Confirm a specific defect has been fixed | Re-run the case that found a shipping fee miscalculation |
| **Regression testing** | Find defects introduced by changes in related or other areas | After fixing pricing formula, check cart, payment, refunds, and reports |

One test can serve both goals across different runs. When fixing a defect, first confirm the specific bug is resolved; then select regression tests based on impact scope.

### 2.2. Purpose of the Regression Suite

A well-maintained suite supports:

1. **Protecting critical behaviors:** prevents old functionality from breaking when adding or modifying features.
2. **Detecting ripple effects:** catches when a change in one module impacts another module.
3. **Providing pre-release feedback:** informs the team of remaining risks before shipping to users.
4. **Preserving product knowledge:** retains key scenarios and past defects encountered.
5. **Supporting automation:** repeatedly executes stable checks in CI/CD.
6. **Improving decisions:** supplies evidence of what was tested, untested, and what risks remain.

A suite cannot prove zero defects remain. Its value lies in early detection of deviations that are likely to occur and carry significant consequences.

## 3. Why Does an Old Regression Suite Gradually Lose Validity?

Software products constantly evolve. A test case written accurately at inception can become unsuitable when requirements, behaviors, interfaces, architecture, or environments change.

### 3.1. Requirements and Business Rules Change

Examples:

- Previously, discount codes applied only to merchandise; later policy allows discounting shipping fees as well.
- Previously, customers could cancel before packing; later rules depend on shipment status.
- Seat hold duration changed from 10 minutes to 7 minutes.
- A new role gained refund permissions.

If a test's expected result still relies on the old rule, the test may report false failures or accidentally accept wrong behavior under the new policy. Conversely, updating expected results just to match actual results without confirming requirements can legitimize defects.

**Action needed:** review test basis, requirement versions, acceptance criteria, and test oracles; update relevant test cases once authorized stakeholders confirm the new rules.

### 3.2. New Features Create New Paths and Interactions

An old suite may test card payments yet lack:

- E-wallets or new payment methods.
- Partial or split payments.
- Partial refunds.
- Retries after timeouts.
- Late or duplicate callbacks.
- Behavior when customers switch payment methods mid-flow.

New features generally increase states and interaction combinations. Adding only one happy-path test for the new feature still leaves the regression suite missing related branches.

### 3.3. Architecture and Component Boundaries Change

Examples:

- Splitting a monolith into multiple services.
- Switching synchronous processing to message queues.
- Replacing databases or caches.
- Adding an API gateway.
- Changing inter-service authentication.
- Moving price calculation from frontend to backend.

Older tests may no longer test the right boundaries or dependencies. A UI-only regression suite can miss contract breaks between two services; old integration tests may still rely on mocks that no longer reflect the new flow.

### 3.4. New Defects and Incidents Expose Untested Risks

Every severe defect or incident signals that the current suite has a gap, weak oracle, or unrepresentative environment.

For instance, a double-sold seat incident occurred under two concurrent requests. If the suite only tests sequential single requests, add concurrency tests or verify final state invariants.

Not every defect requires a new E2E test. Pick the lowest level capable of reproducing and guarding the root cause, supplementing with integration/system tests if the risk depends on cross-component interactions.

### 3.5. Data, Load, and User Behavior Change

A test using 20 records may no longer be representative when the system holds millions of bookings. A test using only an admin account cannot represent customer flows. A test on an old browser is insufficient when users shift to newer devices.

Data and workloads need review when:

- Data volume grows or distribution shifts.
- User segments or markets expand.
- New devices, browsers, locales, or timezones appear.
- Transaction frequency or peak hours shift.
- External integrations introduce new limits/rates/responses.

### 3.6. Environments, Platforms, and Dependencies Change

Upgrading runtimes, browsers, operating systems, databases, libraries, container base images, or external services can create behavioral differences even when business code is unchanged.

Examples:

- A new database version alters collation or transaction handling.
- A time library updates timezone rules.
- Browsers change cookie or storage behavior.
- A partner API drops an old field.
- TLS configurations or token policies change.

The suite needs tests suited to affected areas and the current environment matrix. Do not assume tests passing on old versions still represent the new platform.

### 3.7. Test Cases Become Obsolete or Unexecutable

A test can lose value when:

- Screens, APIs, or precondition data no longer exist.
- Accounts/fixtures were deleted or lost permissions.
- Expected results rely on superseded rules.
- Scripts rely on outdated selectors, timing, or endpoints.
- Tests are chronically flaky with no owner addressing them.
- Nobody knows which requirement or risk the test protects.

An old test is not automatically a good test. Age does not determine value; **current relevance and reliability** do.

## 4. Signs a Regression Suite Needs Review

The following signals typically indicate the suite needs inspection:

| Signal | What May Be Happening | Action to Consider |
|---|---|---|
| Tests pass consistently yet production still sees recurring defects | Suite misses real conditions/risks or has weak oracles | Analyze incidents, add tests at appropriate levels |
| Many tests fail after UI tweaks though functionality is unchanged | Tests are overly coupled to UI details | Review assertions, pick stabler observation points |
| Tests inconsistently alternate pass/fail | Flaky tests, shared data, or unstable environment | Categorize cause, fix or time-bounded quarantine |
| Suite takes so long that teams skip running it | Tests lack layering or contain redundant cases | Organize smoke, targeted regression, and full regression by risk |
| Multiple tests share identical data and expected results | Redundancy, high maintenance cost | Evaluate merging while keeping distinct conditions |
| Tests lack requirement/risk IDs | Unclear why running them matters | Re-establish traceability or consider retiring |
| New requirements have no corresponding tests | Coverage gap | Design new test conditions and test cases |
| Dependency changes fail to trigger related tests | Weak impact analysis | Update dependency maps and test selection rules |
| Expected results are repeatedly edited just to make tests pass | Oracle drift or unconfirmed product changes | Verify test basis and business decisions |
| Nobody owns the test suite | Obsolete tests linger indefinitely | Assign owners and review schedule |

A single signal is not enough to conclude the suite must be deleted or rewritten. Inspect evidence, impact, and each test's purpose.

## 5. Types of Gaps in a Regression Suite

### 5.1. Requirement Gap — Missing New Requirements

New requirements lack test conditions or execution evidence.

For example, adding an e-wallet while keeping only card payment tests. Add success, decline, timeout, duplicate callback, cancellation, and reconciliation state flows per the wallet contract.

### 5.2. Risk Gap — Untested Known Risks

A known risk exists without tests strong enough to detect it.

For instance, unauthorized ticket access happened previously, yet the suite only checks that a UI button is hidden. Add API authorization tests using two independent accounts and check returned payloads.

### 5.3. State/Transition Gap — Missing States or Transitions

The suite checks only initial state and final outcome, skipping intermediate states or invalid transitions.

For example, payments have states INITIATED, PENDING, PAID, FAILED, REFUNDED. Tests only check INITIATED → PAID, missing a late callback arriving after cancellation.

### 5.4. Boundary and Data Gap — Missing Boundaries and Data

The suite uses only typical data and fails to check:

- Values just below, at, and above limits.
- Empty, null, wrong-type, or over-length inputs.
- Rounding amounts, timezones, and date transitions.
- Large datasets and skewed distributions.
- Different accounts/roles and states.

### 5.5. Integration Gap — Missing Interactions

Services are tested individually without verifying contracts, retries, timeouts, message ordering, or cross-component consistency.

### 5.6. Non-Functional Gap — Missing Quality Characteristics

The functional suite passes yet lacks evidence for required performance, security, usability, accessibility, compatibility, resilience, or recovery.

### 5.7. Environment Gap — Missing Representative Environments

Tests run on only one browser, locale, configuration, or dependency version while the product commits to supporting many environments.

### 5.8. Oracle Gap — Missing Trustworthy Expected Sources

Tests contain assertions whose expected values were copied from actual outputs, mirror the production algorithm, or rely on outdated documentation. This is a serious gap because tests can falsely pass.

## 6. Reviewing Individual Test Cases in the Suite

Do not look solely at whether a test passes. Evaluate whether its objective, data, oracle, scope, and detection value remain sound.

### 6.1. Test Case Evaluation Checklist

| Question | If the Answer Is "No" |
|---|---|
| Is the test still relevant to current requirements/risks? | Re-establish traceability, update, or retire with rationale |
| Are test basis/expected results on the current version? | Confirm with owner and update oracle |
| Does the test have a single, clear objective? | Rewrite or split |
| Does the data distinguish right from wrong behavior? | Choose data capable of exposing defects |
| Are preconditions and cleanup reproducible? | Fix fixtures and reset mechanisms |
| Is the test stable in the target environment? | Investigate flakiness, dependencies, and timing |
| Is the test completely duplicated by another test? | Consider merging, or keep if risks differ |
| Does it have evidence and an owner? | Add metadata and ownership |
| Is runtime proportional to value? | Optimize, shift test level, or adjust run cadence |

### 6.2. Keep, Update, Add, Split, Merge, or Retire?

| Decision | When to Use | Example |
|---|---|---|
| **Keep** | Test remains accurate, stable, and protects an important risk | Verify customer cannot view another account's ticket |
| **Update** | Objective remains valid yet requirements, data, environment, or scripts changed | Update API version or test data |
| **Add** | New requirements, branches, defects, or risks lack coverage | Add duplicate callbacks and timeouts |
| **Split** | One test holds multiple goals, making diagnosis hard | Split payment success from refund |
| **Merge** | Multiple tests duplicate goal/data/expected with no unique value | Merge identical cases differing only in name |
| **Retire** | Feature removed, requirement obsolete, or test adds no value with documented proof | Old API test removed after migration |
| **Quarantine** | Flaky test under investigation, avoiding noisy main suite signals | Move to tracked group with owner and deadline |

Never delete a test merely because it fails or runs slowly. Before retiring, check whether it guards a mandatory requirement, a rare yet severe risk, or a special operational condition.

### 6.3. Managing Flaky Tests

A **flaky test** is a test whose outcome varies across runs under supposedly equivalent conditions without a product change explaining it.

Common causes:

- Shared data or state between tests.
- Timing dependencies, fixed sleeps, or unstable timing.
- Race conditions in test setup/cleanup.
- Unstable networks or external services.
- Assertions overly strict on unguaranteed ordering or content.
- Changing environment resources or unstable load generators.

Handling steps:

1. Gather result history, builds, environments, and logs.
2. Reproduce and isolate the condition causing oscillation.
3. Fix the root cause in the test, fixture, environment, or product.
4. Repeat enough times to confirm stability under proper conditions.
5. If quarantine is necessary, record owner, reason, masked risk, and review deadline.

Never disable flaky tests indefinitely. Quarantining protects pipeline signals during investigation, yet can mask real defects if left unmanaged.

## 7. Change Impact Analysis for Regression Test Selection

You do not need to run every test after every change, nor should you run only tests inside the modified file. Understand dependency paths and risks.

### 7.1. Sources for Impact Analysis

- Source code diffs and modified modules.
- Updated requirements/acceptance criteria.
- Dependency graphs and architecture diagrams.
- API/schema/event contracts.
- Databases, migrations, and shared data.
- Feature flags, configs, and permissions.
- Test cases/automation linked to components.
- Historical defects and related incidents.

### 7.2. Impact Analysis Workflow

1. Identify the exact change: objective, scope, build, and components.
2. Trace directly impacted requirements, rules, and risks.
3. Identify dependent components and related data flows.
4. Locate test cases covering those components, contracts, states, and risks.
5. Add tests for new behavior or discovered gaps.
6. Select a regression set based on risk level, duration, and reliability.
7. Document unexecuted parts, reasons, and remaining risks.

### 7.3. Example: Changing a Pricing Formula

Change: promo code now discounts 10% off merchandise subtotal, capped at 100,000 VND; shipping fee is not discounted.

Potentially impacted areas:

| Area | Tests to Review |
|---|---|
| Pricing service | Formula, rounding, cap, zero merchandise subtotal |
| Cart/checkout | Displayed price breakdown and grand total |
| Order service | Price snapshot and quote state |
| Payment | Amount sent to payment gateway |
| Refund/cancel | Refund amount and fee refund rules |
| Receipt/report | Displayed values, history, and reconciliation |
| Promotion service | Promo conditions, usage counts, expiration |

A formula unit test runs fast yet cannot guarantee other services receive the right amount. Add integration/system tests at risky boundaries.

### 7.4. Example: Selecting Tests by Dependencies

~~~text
Change: pricing.calculate_discount()
        |
        +--> Unit: formula and boundary values
        |
        +--> Cart API: quote returns right breakdown
        |
        +--> Checkout: total on UI/API
        |
        +--> Payment adapter: amount sent to gateway
        |
        +--> Refund: refund value per rules
        |
        +--> Receipt/report: displayed amounts and reconciliation
~~~

A dependency diagram is only a starting point. Teams must verify real architectural and contract links, avoiding both assuming every module is affected and overlooking hidden dependencies.

## 8. Adding Tests from Defects and Incidents

An occurred defect reveals a condition the suite failed to catch or verify thoroughly. Added tests should aim to prevent recurrence.

### 8.1. Process to Turn a Defect into a Regression Test

1. Confirm the defect and reproduction conditions.
2. Identify the root cause or failure mechanism with sufficient confidence.
3. Locate the requirement/risk and lowest level able to check the cause.
4. Design a test with data distinguishing right and wrong behavior.
5. Define an independent oracle and concrete expected result.
6. Run the test against the buggy version to confirm it catches the defect if safely reproducible.
7. Rerun after fixing to confirm the defect is resolved.
8. Select additional regression tests for impacted areas.
9. Trace the new test back to the defect, requirement, and risk.

### 8.2. Example: Duplicate Payment Callback

Incident: the payment gateway sent a success callback twice after the first response timed out. The system created two transaction records and issued two tickets.

New tests should check:

- Create a valid booking and submit payment.
- Simulate the first success callback.
- Resend the same callback/event ID.
- Check valid transaction count.
- Check issued ticket count.
- Check booking, payment, and audit log states.

Expected: one logical transaction is recorded once per idempotency key; no second ticket is issued; final state is consistent.

Unit tests can verify idempotency logic; integration tests verify event handling; system tests verify the payment-and-ticketing journey. Pick levels based on root cause and risk.

### 8.3. Do Not Turn Every Bug Report into an E2E Test

An oversized E2E suite becomes slow and hard to diagnose. If a defect stems from a tax calculation function, a unit test with an independent oracle protects better. If a defect stems from a callback between two services, integration testing may be the primary level. Add E2E tests only when overall behavior or cross-system effects require protection.

## 9. Reviewing Oracles and Expected Results

A test may run stably for years while its expected results became wrong because requirements changed or reference sources went stale.

### 9.1. Signs of Oracle Drift

- Expected values were updated repeatedly without links to requirement decisions.
- Tests still compare against old snapshots even though business data changed.
- Tests use outputs from the current API as the ground truth for that same API.
- Tests copy the exact algorithm from production code.
- Tolerances no longer match new precision or quality thresholds.
- Tests assert old messages/formats after contracts changed.

### 9.2. How to Verify Oracles

- Identify the test basis source and effective version.
- Confirm the owner of the rule or contract.
- Compute expected values independently whenever possible.
- Check units, rounding, timezones, and precision.
- Define states, side effects, and exceptions.
- Record reasons for expected-result changes and approvers.

For example, if shipping fees become discountable, do not just edit the expected number. Update requirements, reference formulas, test conditions, and related cart, payment, and refund tests.

## 10. Balancing Breadth, Duration, and Suite Reliability

A suite that is too small misses risks; a suite that is too large runs slowly, duplicates checks, and leads teams to ignore results. The goal is maximizing detection value within available resources.

### 10.1. Layering the Regression Suite

A common organization:

| Group | Content | When Run |
|---|---|---|
| **Smoke/sanity** | Core flows and readiness checks | After build/deploy or before deep testing |
| **Targeted regression** | Tests directly tied to changes and dependencies | After specific changes, in suitable PR/CI gates |
| **Critical regression** | High-risk, essential features and mandatory criteria | Pre-release or scheduled |
| **Full regression** | Broader set covering key areas and integrations | Before major releases, platform upgrades, or per strategy |
| **Extended/non-functional** | Long load, deep security, recovery, broad compatibility | Scheduled by risk and environment availability |

Groups can overlap; names and schedules must fit the project pipeline. Smoke tests do not replace full regression, and full regression need not run on every commit.

### 10.2. Test Selection Criteria

Tests can be ranked by:

- Severity if a defect escapes.
- Likelihood and exposure.
- Relevance to the change.
- Defect history in that area.
- Test independence and reliability.
- Execution time and setup cost.
- Incremental coverage beyond already selected tests.

A 15-minute test may still be necessary if it protects monetary transactions or vital data. A fast test that completely duplicates another may not need to run every cycle, though evaluate impact before removing it.

### 10.3. Constrained Prioritization

Do not pick only high-risk-score tests and drop mandatory requirements. Contractual, legal, security, and release criteria must be included first; then optimize remaining tests within available time.

If everything cannot run, explicitly report:

- Which tests ran and their results.
- Which tests were not run or blocked.
- Why items were skipped or deferred.
- Impacted risks.
- Who has authority to accept the risk.

## 11. Example: Rebuilding a Regression Suite for a Ticketing Platform

Suppose the old suite has these cases:

| Old Test ID | Description | Issue After Changes |
|---|---|---|
| RT-001 | Search trips and display list | Has not checked new load or locales |
| RT-002 | Book ticket by card successfully | Lacks e-wallet and duplicate callback |
| RT-003 | Hold seat for 10 minutes | New rule is 7 minutes |
| RT-004 | Customer views own ticket | Has not checked customer A accessing customer B's ticket |
| RT-005 | Full refund | Lacks partial refund |
| RT-006 | Confirmation email | New template displays local timezone |

### 11.1. Decision Analysis

| Old Test | Decision | Rationale / Action |
|---|---|---|
| RT-001 | Update + add | Update environment/locale; add performance test if load requirements changed |
| RT-002 | Keep + add | Keep card flow; add e-wallet, timeout, and duplicate callback |
| RT-003 | Update | Change expected per 7-minute rule; add before, at, and after boundary cases |
| RT-004 | Keep + add | Keep owner access; add negative authorization tests |
| RT-005 | Keep + add | Keep full refund; add partial refund, limits, and reconciliation |
| RT-006 | Update | Review local-time oracle; add representative locales/timezones |

### 11.2. New Suite by Group

| Group | New / Updated Tests | Objective |
|---|---|---|
| Smoke | Search trips, login, create test booking | Confirm system readiness |
| Payment | Card, wallet, timeout, duplicate callback | Prevent double charges / duplicate tickets |
| Inventory | 7-minute hold, expiry, concurrency | Protect seat state |
| Security | Cross-account ticket access, new roles | Prevent data leaks |
| Refund | Full and partial refunds | Ensure accurate amounts and states |
| Notification | Locale/timezone, new templates | Display accurate information |
| Performance | Trip search under approved load | Evaluate latency and error rate |

Every group does not need the same test count. Scope reflects risk and requirements, not balancing counts.

### 11.3. Post-Review Verification

After updating, the team should check:

- Do new tests actually fail on a buggy version under reproducible conditions?
- Do old tests still match current requirements?
- Were expected results confirmed by owners?
- Does the suite run stably within a suitable duration?
- Do new tests cover distinct risks rather than repeating old assertions?
- Are untestable areas clearly documented?

## 12. Maintaining an Automated Regression Suite

Automation enables repeatable runs yet increases maintenance needs. A good automated suite must be managed as part of the product.

### 12.1. Organization Rules

- Use stable IDs and behavior-descriptive names.
- Tag requirement/risk/defect IDs.
- Manage reproducible test data and fixtures.
- Separate setup/teardown and assertions by goal.
- Keep expected values independent of product logic.
- Tag smoke, critical, integration, UI, performance, etc.
- Track runtime, owners, and flaky history.
- Version scripts alongside product changes.

### 12.2. Test Pyramid and Regression Placement

A typical strategy combines:

- Many fast unit/component tests protecting small logic units.
- Integration/contract tests for service boundaries.
- Selected system/E2E tests for critical journeys.
- Dedicated non-functional suites for performance, security, recovery, and compatibility.

No single test ratio fits every project. An E2E-only suite slows feedback and complicates diagnosis; a unit-only suite misses integration and user-behavior bugs.

### 12.3. Do Not Hide Failures with Automatic Retries

Retrying tests can aid flakiness investigation, yet if pipelines auto-retry until green, teams can hide flaky tests or real defects. Ensure you:

- Record initial attempts and retry attempts separately.
- Define a clear retry policy.
- Track flaky rates and owners.
- Never treat a retry pass as equivalent to a stable first-pass success.
- Investigate root causes instead of raising retry counts indefinitely.

## 13. Periodic Regression Suite Review Workflow

A suite review session can proceed through these steps:

1. **Select scope:** modules, flows, test types, or changes in the period.
2. **Gather signals:** new requirements, defects, incidents, code changes, flaky history, and runtimes.
3. **Evaluate traceability:** find tests lacking requirement/risk links and requirements lacking tests.
4. **Review test cases:** check oracles, data, preconditions, cleanup, environments, and independence.
5. **Assess value:** does the test cover a distinct risk, duplicate others, or sit obsolete?
6. **Decide action:** keep, update, add, split, merge, retire, or quarantine.
7. **Implement and verify:** update suite, re-run, verify stability, and save evidence.
8. **Report:** update coverage, duration, flaky tests, gaps, and owners.

### 13.1. Review Cadence

No single schedule fits every project. Combine:

- Lightweight review during each pull request or test-impacting change.
- Sprint/release reviews for frequently changing modules.
- Broad review before major releases or platform upgrades.
- Post-incident reviews or after severe defects escape to production.
- Periodic reviews of flaky, slow, and untraceable tests.

Cadence should match change velocity and risk level. The payment module may need more frequent review than a rarely changing static content page.

### 13.2. Maintenance Responsibilities

| Role | Responsibility |
|---|---|
| Product/BA | Confirm new requirements and rules, resolve expected-result questions |
| Developer | Update unit/component tests, assist code and dependency impact analysis |
| Tester/QA | Analyze risks, maintain test conditions/cases, traceability, and suite evaluation |
| Automation engineer | Maintain framework, fixtures, stability, and test performance |
| Architect | Provide dependency maps, contracts, and architectural impact assessments |
| Operations/SRE | Feed back incidents, environment changes, and operational requirements |
| Test owner/team | Coordinate reviews, decide suite scope, and track metrics |

Every test case needs an owner or responsible group. Without ownership, tests silently rot undetected.

## 14. Measuring Regression Suite Health

Do not measure only test counts or pass rates. Look at coverage, reliability, duration, and defect detection capability.

| Metric | Meaning | Interpretation Caveat |
|---|---|---|
| Requirement/risk coverage | Share of requirements/risks with suitable tests and evidence | Linked test might not have run or might use a wrong oracle |
| Execution rate | Percentage of scoped tests executed | Does not reflect test quality |
| Pass/fail/blocked/not run | Actual status of the run | Never merge blocked/not run into pass |
| Flaky rate | Rate of test oscillation across equivalent runs | Must separate test, environment, and product causes |
| Regression duration | Suite runtime by layer | Fast suite achieved by dropping critical tests is no improvement |
| Defect detection/leakage | Issues found pre/post release per team definition | Depends on logging practices and usage volume |
| Duplicate/redundant tests | Degree of overlapping goals or assertions | Partial overlap does not automatically mean total redundancy |
| Test maintenance effort | Effort spent updating, fixing, and investigating suite | Weigh against risk-reduction value and run frequency |

### 14.1. Example Suite Dashboard

| Group | Total Tests | Executed | Pass | Fail | Blocked/Not Run | Duration |
|---|---:|---:|---:|---:|---:|---:|
| Smoke | 20 | 20 | 20 | 0 | 0 | 3 min |
| Unit/component regression | 240 | 240 | 238 | 2 | 0 | 5 min |
| Integration | 85 | 80 | 77 | 3 | 5 | 18 min |
| System/E2E | 40 | 36 | 34 | 2 | 4 | 32 min |
| Performance | 8 | 6 | 5 | 1 | 2 | 45 min |

These numbers are examples. Reports must explain why 5 integration tests and 4 E2E tests did not run; if they touch high risks, release decisions must factor in those gaps.

## 15. Common Mistakes When Maintaining a Regression Suite

| Mistake | Consequence | How to Improve |
|---|---|---|
| Keeping every old test forever | Suite bloats, runs slowly, hard to maintain | Review value, traceability, and retire with rationale |
| Deleting tests just because they fail often | May erase signals of real defects | Investigate oracle, script, environment, and product first |
| Adding tests for new bugs without root-cause analysis | New test repeats symptoms without preventing same-mechanism bugs | Identify root cause and appropriate test level |
| Editing expected results to match actuals | Legitimizes broken behavior | Confirm test basis and oracle before changing expected |
| Only running full suite or nothing at all | Feedback too slow or evidence missing | Layer smoke, targeted, critical, and full regression |
| Testing only the modified module | Misses cross-component impacts | Use dependency maps and impact analysis |
| Quarantining flaky tests without expiry | Suite silently loses scope unnoticed | Assign owner, resolution deadline, and report masked risks |
| Counting tests to prove coverage | Many tests can still miss key risks | Trace requirements/risks and evaluate assertion quality |
| Neglecting test data management | Unrepeatable results and order dependencies | Seed/reset, isolate, and version data |
| Failing to learn from incidents | Similar errors recur | Add tests and update processes post-investigation |

## 16. Practice Exercises

### Exercise 1 — Identifying Reasons to Update a Suite

An application previously supported only card payments, and now adds e-wallets. The current suite still passes 100%. List at least five new test conditions to consider.

**Hint:** successful payment, declined, timeout, duplicate callback, user cancellation, retry, reconciliation, refund, booking status, and ticket issuance. Select based on actual wallet contract and risks.

### Exercise 2 — Distinguishing Confirmation and Regression

After fixing a shipping fee calculation defect, the team re-runs the case that caught the bug plus cases for totals, payments, and refunds. Classify each group's objective.

**Answer:** Re-running the case that caught the defect is confirmation testing; running related cases to detect unintended side effects is regression testing.

### Exercise 3 — Deciding How to Handle an Old Test

A UI test relies on exact button pixel coordinates and frequently fails on theme updates without catching business defects. What should be done?

**Hint:** Identify original objective. If verifying the button works, replace pixel assertions with stable selectors/roles and behavioral checks; if the goal is visual regression, maintain it separately with managed baselines. Do not delete solely because it fails.

### Exercise 4 — Impact Analysis

The system changes seat hold duration from 10 minutes to 7 minutes. Identify areas and tests needing updates.

**Hint:** requirements/acceptance criteria, timer/state model, API/booking/inventory, UI countdown, notifications if any, cleanup, before–at–after boundary tests, concurrency, and near-expiry payment flows.

### Exercise 5 — Handling a Flaky Test

An E2E payment test passes 8/10 times on the same build. Propose an investigation sequence.

**Hint:** preserve build/environment/traces, check shared data, async callbacks, timing, retries, sandboxes, cleanup, and assertions; classify root cause, fix or quarantine with owner/deadline; do not merely add retries to hide failures.

### Exercise 6 — Reviewing Oracles

An old test expects a total of 750,000 VND. New policy allows discounting shipping fees as well, so actual is 747,000 VND. Should you update expected immediately?

**Answer:** Not yet. Confirm the requirement and approver, update test basis/independent formula, inspect cart/payment/refund/receipt areas, and only then update expected results and regression tests.

### Exercise 7 — Prioritizing Under Limited Time

Only 30 minutes remain before release. There is a 3-minute smoke suite, a 12-minute targeted regression, and a 90-minute full regression. What should the team do?

**Hint:** Run smoke to verify build/readiness; run targeted regression per changes and high risk; review mandatory/critical tests. Report clearly that full regression did not run, state remaining risks, and seek an authorized stakeholder decision. Do not claim full regression passed.

## 17. Regression Suite Review Checklist

- [ ] Every test remains relevant to current requirements, features, or risks.
- [ ] Test basis and expected results are on the right version from trustworthy sources.
- [ ] New tests are added for new features, rules, dependencies, and emerging risks.
- [ ] Defects/incidents are analyzed to add suitable regression tests.
- [ ] Boundary values, states, exceptions, and critical interactions are checked.
- [ ] Non-functional tests match required quality attributes and risks.
- [ ] Test cases specify preconditions, data, steps, expected results, cleanup, and evidence.
- [ ] Flaky tests have classification, owner, resolution deadline, and clear quarantine policy.
- [ ] Duplicate tests are evaluated before merging/retiring.
- [ ] Obsolete tests are updated or retired with rationale and traceability.
- [ ] Appropriate layering across smoke, targeted, critical, full, and extended suites exists.
- [ ] Impact analysis identifies tests tied to changes.
- [ ] Execution duration and stability are tracked.
- [ ] Blocked/not run tests are reported separately, never counted as pass.
- [ ] Untested risks and risk-accepting owners are explicitly recorded.
- [ ] Suite has an owner and periodic or event-driven review schedule.

## 18. Key Takeaways

**Old regression suites need updating and review because products and risks never stand still.** Requirements, features, architecture, data, platforms, dependencies, user groups, and new defects can all make a suite lose relevance. A suite passing repeatedly can still miss critical risks if not maintained.

Review test basis, oracles, data, environments, stability, traceability, and detection value. On changes, use impact analysis to select tests; on defects/incidents, add tests at the right level; for old tests, decide to keep, update, add, split, merge, retire, or quarantine based on evidence.

A trustworthy regression suite is not the one with the most tests. It is one that **protects current requirements and risks, gives timely feedback, produces stable results, is explainable, and is maintained by clear owners**.