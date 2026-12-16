# Costs of Building, Running, and Maintaining Automated Tests

> **Learning Objective:** After this lesson, learners can (1) distinguish upfront, execution, and maintenance costs of test automation; (2) build a Total Cost of Ownership (TCO) model for a test suite over a period; (3) compare manual and automated testing costs by run count and human involvement; (4) calculate the break-even point and recognize assumptions that can skew results; (5) identify hidden costs such as data, environments, CI, flaky tests, alert investigation, and wait times; (6) select suitable tests to automate by frequency, stability, risk, and observability; (7) evaluate benefits in feedback, repeatability, and risk reduction alongside labor hours saved; and (8) create a plan to pilot, measure, maintain, and review return on investment.

This lesson belongs to the **Manual and Automated** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment. This lesson focuses on economic and operational decisions: **an automated test consumes resources throughout its lifecycle, so both build, run, maintenance costs, and the quality of signal it produces must be evaluated**.

## 1. Automation Is Not Free

A manual test requires someone to prepare data, perform actions, observe results, record evidence, and report bugs. An automated test turns part of that work into code and pipelines. That conversion reduces repetitive execution effort, yet creates additional work to build and sustain the testing system.

For example, a UI test might automatically log in, create an order, apply a coupon, and verify the total. For that test to run stably, the team must:
- understand requirements and choose scenarios;
- write scripts and assertions;
- prepare accounts, data, and initial state;
- set up browsers, drivers, environments, and secrets;
- integrate into CI;
- collect logs, screenshots, traces, and reports;
- fix tests when UI, APIs, or business flows change;
- investigate failures to distinguish product bugs from test or environment issues.

Therefore, the right question is not just "how long does writing the script take?" but:

**What is the total cost of obtaining a trustworthy test result throughout its useful lifetime?**

### 1.1. Automation Creates Value When There Is Repetitive Work

Automation usually pays off when:
- the test runs frequently;
- the scenario has clear inputs and expected results;
- behavior is relatively stable;
- repeated actions take considerable time;
- defects can be caught early and meaningfully;
- data, environments, and outcomes can be controlled;
- tests run fast enough to provide timely feedback.

Automation is usually less attractive when:
- the test runs once or very rarely;
- the UI changes continuously;
- results require sensory evaluation or exploration;
- data is hard to prepare and expected results are vague;
- upkeep costs exceed manual execution effort;
- tests are prone to flakiness with no way to pinpoint root causes.

These are signals for analysis, not rigid rules. A rarely run security check with severe failure consequences may still be worth automating.

### 1.2. Distinguishing "Can Be Automated" from "Should Be Automated"

Just because an action can be scripted does not mean automating it is a good decision. Clicking through 20 screens can be automated, yet if screens change frequently and the test only runs before a release, script repair costs may exceed the benefits.

Conversely, an API checking a balance limit might lack a flashy UI, yet run hundreds of times daily, have a clear contract, and have easy data setup. That is usually a better automation candidate.

## 2. Total Cost of Ownership (TCO) Model

**Total Cost of Ownership (TCO)** is the total cost to build, operate, and maintain an asset over a defined period. For test automation, TCO must include all direct and indirect costs associated with creating, running, evaluating, and maintaining tests.

A general model:

\[
TCO_{auto} =
C_{build} + C_{run} + C_{maintenance} +
C_{triage} + C_{platform} + C_{opportunity}
\]

Where:
- \(C_{build}\): analysis, design, scripting, and initial integration;
- \(C_{run}\): resources per execution;
- \(C_{maintenance}\): fixing tests and updating when the product changes;
- \(C_{triage}\): classifying and investigating test failures;
- \(C_{platform}\): CI, runners, licenses, browser grids, storage, and tooling;
- \(C_{opportunity}\): opportunity cost from slow pipelines, false alarms, or tied-up capacity.

Not every organization accounts for every item in monetary terms. Labor hours and infrastructure costs can be converted into a common unit, or hard-to-convert items can be reported separately. What matters is not omitting them from comparisons.

### 2.1. Upfront Build Costs

Upfront costs typically include:

| Item | Resulting work | Example |
|---|---|---|
| Test basis analysis | Understanding requirements, choosing cases, defining oracles | Defining coupon rules and boundary points |
| Test design | Choosing layers, data, preconditions, and expected results | Designing API tests for limits |
| Framework | Project structure, helpers, fixtures, assertions | Setting up test runner and reporting |
| Scripts | Writing actions, checks, and error handling | Creating order, applying coupon, verifying total |
| Test data | Data creation, seeding, factories, cleanup | Account, order, payment fixtures |
| Environment | Containers, sandboxes, credentials, networking | Test database and payment sandbox |
| CI/CD | Triggers, runners, artifacts, parallelism | Running suite on pull request open |
| Observability | Logs, traces, screenshots, reports | Storing request IDs and browser traces |
| Documentation | Guides for running, debugging, and ownership | README for the test suite |
| Review and training | Code reviews, user onboarding | Onboarding for the development team |

Do not estimate only script-writing time. A test might take one hour to write yet many more hours for data setup, CI configuration, and access permissions.

### 2.2. Per-Run Operating Costs

Each run can incur:
- CPU, memory, disk, and network;
- CI runner time;
- per-minute or per-worker licensing;
- container/browser startup;
- data seeding and resetting;
- storing logs, screenshots, videos, and traces;
- human time reviewing results;
- rerun and failure classification time;
- sandbox provider quotas or fees.

A 10-second test is not necessarily cheap if every run must spin up a large environment or wait minutes for an external dependency.

### 2.3. Maintenance Costs

Maintenance is often underestimated because it accrues gradually alongside product changes.

Examples:
- UI locators change;
- API schemas change;
- provider contracts change;
- business rules change;
- test data factories become invalid;
- framework or browser versions upgrade;
- CI images change;
- credentials expire;
- seed data becomes stale;
- tests no longer reflect real behavior.

A suite with many tests that goes unmaintained can become a liability: failing constantly, ignored, or no longer protecting critical behavior.

### 2.4. Investigation and Result-Handling Costs

When a test fails, the team must determine the cause:
- product defect;
- defect in the test;
- wrong data;
- environment unavailable;
- external dependency failure;
- timeout or insufficient resources;
- flaky test due to races or timing.

If reports lack sufficient detail, investigation costs rise. An automated test can run unattended yet still require humans to interpret and act on results.

## 3. Often-Overlooked Hidden Costs

### 3.1. Data and State

A reliable test needs reproducible data:
- accounts and permissions;
- tenants;
- orders;
- payment states;
- reference data;
- files and messages;
- clocks and feature flags.

Costs arise from generating data, resetting state, deleting orphaned records, and preventing worker collisions. If data is prepared manually before each run, that work remains an operating cost of automation.

### 3.2. Environments and Dependencies

Tests may depend on:
- databases;
- caches;
- queues;
- identity providers;
- payment sandboxes;
- browsers;
- external services;
- networks;
- secrets and certificates.

Every dependency carries configuration, availability monitoring, upgrade, and troubleshooting costs. Even a free sandbox test consumes effort managing quotas, webhooks, accounts, and data.

### 3.3. Flaky Tests and False Alarms

A **flaky test** produces inconsistent results under equivalent conditions. It may pass or fail depending on timing, load, ordering, or environment state.

Flaky tests incur costs:
- reruns;
- log analysis;
- waiting on pipelines;
- delayed merges;
- eroded trust in the suite;
- quarantining or skipping tests;
- risk of real defects hiding in the noise.

If a test fails randomly 5% of runs, the team may spend time investigating many failures unrelated to code changes. As test count and run frequency grow, total triage time can become substantial.

Automatic retries should not be viewed as a fix for flaky tests. Retries can help confirm instability, yet the first failure remains a signal requiring investigation.

### 3.4. False Negatives and Obsolete Tests

A test can always pass while no longer checking the right requirement:
- expected results were updated alongside the implementation without review;
- assertions are too weak;
- mocks do not reflect the contract;
- tests were disabled;
- data no longer exercises the critical branch;
- tests run in an environment substantially different from the target.

This is a hard-to-see quality cost. The team paid to build and run the test without receiving corresponding evidence.

### 3.5. Pipeline Wait Time and Opportunity Cost

An overly long suite can:
- leave developers waiting for feedback;
- lengthen bug-fix loops;
- delay defect discovery;
- consume runners on low-value tests;
- force the team to reduce run frequency.

Account for slow-feedback costs, not just compute bills. A 45-minute suite run only overnight can deliver slower feedback than a selective 5-minute suite on pull requests.

### 3.6. Tooling and Team Capability

Costs may include:
- licenses;
- framework maintenance;
- plugin updates;
- managing browser/device farms;
- training;
- platform builders' time;
- supporting other teams;
- managing permissions and secrets.

If only one person understands the framework, operational risk rises if that person changes teams or leaves.

## 4. Comparing Manual and Automated Testing Costs

For a fair comparison, use the same:
- scenario scope;
- test basis;
- data quality;
- evidence requirements;
- number of runs;
- result evaluation time;
- calculation timeframe.

### 4.1. Manual Cost

Manual cost over a period can be calculated as:

\[
C_{manual} =
C_{design,manual} +
N \times (C_{prepare} + C_{execute} + C_{record} + C_{review})
\]

Where \(N\) is the number of test executions in the period.

Typical components include:
- preparing environment and data;
- executing actions;
- observing and comparing;
- recording evidence;
- reporting defects;
- resetting state.

Some costs like requirement analysis and test case design may be shared by both options. When comparing incremental costs, count only the difference to avoid double-counting.

### 4.2. Automated Cost

A simple model:

\[
C_{auto} =
C_{design,auto} + C_{build} + C_{platform} +
C_{maintenance} + C_{triage} +
N \times (C_{machine/run} + C_{human/run})
\]

Where:
- \(C_{design,auto}\): design tailored for automation;
- \(C_{build}\): writing scripts, framework, and integration;
- \(C_{platform}\): fixed platform infrastructure in the period;
- \(C_{maintenance}\): fixes and updates;
- \(C_{triage}\): investigating failures;
- \(C_{machine/run}\): resources per run;
- \(C_{human/run}\): monitoring or review per run.

Automation reduces repetitive actions but does not eliminate review, investigation, and maintenance.

### 4.3. Do Not Compare Machine Runtime With Human Effort

An automated test running in 2 minutes does not cost only 2 minutes. Include:
- runner time;
- environment startup time;
- reruns;
- reading reports;
- fixing tests;
- work humans still perform.

Likewise, a manual test might take 10 minutes yet execute only once. Automating it may not pay back over its lifetime.

## 5. Break-Even Point

The **break-even point** is the number of runs at which cumulative total cost of automation becomes less than or equal to manual testing under chosen assumptions.

For simplicity, assume:
- \(F\): incremental fixed automation cost over the period, including build, fixed platform, and maintenance;
- \(M\): manual cost per run;
- \(A\): automated cost per run, including compute and average human review/triage.

If \(M > A\), the approximate break-even point is:

\[
N_{break-even} = \frac{F}{M-A}
\]

The formula is meaningful only if:
- both options have equivalent scope and evidence quality;
- costs are converted to the same unit;
- run counts and maintenance over the period can be estimated;
- \(M-A\) is positive.

If \(M \leq A\), automation does not break even on per-run savings under this model. Other reasons like feedback speed, repeatability, or risk reduction may still exist, but must be stated explicitly.

### 5.1. Quantitative Example

Suppose a team considers automating a regression test for the coupon application flow.

**Manual option:**
- preparing data and state: 0.5 hours;
- execution and verification: 1.5 hours;
- recording evidence and reporting: 0.5 hours;
- total: 2.5 hours per run.

**Automated option:**
- result review and routine handling: 0.25 hours per run on average;
- compute/runner and environment: 20,000 VND per run;
- upfront automation build time: 40 hours;
- expected maintenance: 2 hours per month;
- evaluation period: 12 months.

Assume labor cost is converted at 500,000 VND/hour.

Calculations:
- manual per run: \(2.5 \times 500,000 = 1,250,000\) VND;
- automated per run: \(0.25 \times 500,000 + 20,000 = 145,000\) VND;
- upfront build: \(40 \times 500,000 = 20,000,000\) VND;
- 12-month maintenance: \(2 \times 12 \times 500,000 = 12,000,000\) VND;
- fixed automation cost over the period: 32,000,000 VND;
- variable savings per run: \(1,250,000 - 145,000 = 1,105,000\) VND.

Break-even point:

\[
N_{break-even} =
\frac{32,000,000}{1,105,000}
\approx 28.96
\]

Thus, about 29 runs in 12 months are needed for total cost under these assumptions to turn favorable.

If the test runs 30 times:
- manual: \(30 \times 1,250,000 = 37,500,000\) VND;
- automated: \(32,000,000 + 30 \times 145,000 = 36,350,000\) VND.

In this example, automation saves about 1,150,000 VND after 30 runs. The margin is modest; if actual maintenance rises or tests flake, the savings can vanish.

### 5.2. Sensitivity Analysis

The break-even point shifts with:
- run count;
- manual time;
- build time;
- product change frequency;
- triage cost;
- rerun count;
- infrastructure cost;
- number of tests reusing the framework.

If the test runs only 24 times in a year:
- manual: 30,000,000 VND;
- automated: 32,000,000 + 24 × 145,000 = 35,480,000 VND.

Under these assumptions, automation does not yet save direct cost in the first year.

If the test runs 52 times:
- manual: 65,000,000 VND;
- automated: 32,000,000 + 52 × 145,000 = 39,540,000 VND.

As frequency rises, upfront cost spreads over more runs and savings become clearer.

### 5.3. Fixed Costs vs. Variable Costs

Some costs are fixed per period:
- framework setup;
- base licenses;
- shared environments;
- platform maintenance.

Some costs grow with run count:
- runner minutes;
- artifact storage;
- review;
- triage;
- per-request quotas.

Some costs grow with product change rate:
- fixing locators;
- updating expected results;
- changing fixtures;
- updating contracts.

Do not assume all automated costs are fixed or all manual costs are variable. Proper classification makes models more realistic.

## 6. ROI and Benefits Beyond Cost Savings

**Return on Investment (ROI)** expresses net benefit relative to investment over a period. A simple financial model:

\[
ROI = \frac{Benefit - Cost}{Cost} \times 100\%
\]

However, with test automation, not every benefit converts cleanly into money. Separate:
- labor hours saved;
- higher run frequency;
- shorter feedback time;
- earlier defect detection;
- reduced repetitive tasks;
- improved reproducibility;
- reduced release risk;
- evidence generation for audits or compliance.

Do not assign an arbitrary dollar figure to "better quality" without a measurement method and basis. Quality metrics can be reported separately alongside financial ROI.

### 6.1. Feedback Benefits

Automated tests running in CI can detect regressions right after changes. This helps the team quickly know which commit or component caused the bug while context is still fresh.

The benefit is not just test runtime minutes. Early feedback reduces root-cause search time and prevents rework from piling up across stacked changes.

### 6.2. Repeatability Benefits

A scenario with stable data, setup, and assertions can be run:
- on every pull request;
- after deploying a test environment;
- nightly;
- before release;
- after dependency upgrades;
- after migrations.

Repetition yields more consistent evidence for observable, well-defined behaviors.

### 6.3. Scope Benefits

Automation can increase the number of combinations, data sets, or configurations checked within the same time budget. However, test count does not automatically equal quality. One thousand tests with weak assertions or covering the same path are not necessarily better than one hundred well-grounded tests.

### 6.4. Risk-Reduction Value

For high-consequence behaviors such as access control, payments, billing, or migrations, automation enables frequent re-verification. The benefit may lie in lowering the chance a regression escapes, even if hard to quantify precisely.

Document clearly:
- protected failure modes;
- impact severity;
- run frequency;
- test reliability;
- uncovered risk areas.

## 7. Which Tests Should Be Automated First?

Prioritization should not be based on what is easiest to script or hitting a script quota. Evaluate each candidate by lifecycle value and cost.

### 7.1. Prioritization Criteria

| Criterion | Favorable signal | Unfavorable signal |
|---|---|---|
| Run frequency | Runs on every PR, daily, or every release | Runs very rarely |
| Stability | Rules and interfaces rarely change | Flow changes continuously |
| Expected result | Clear, independent oracle | Ambiguous or requires judgment |
| Repeatability | Setup and data are reproducible | Depends on humans or hard-to-control data |
| Manual duration | Long execution, many repeated steps | Very short |
| Risk | Failure causes severe impact | Low impact |
| Observability | Output/state/side effects are measurable | Requires sensory evaluation |
| Maintenance cost | Stable locators/APIs, right layer | Very brittle |
| Detection capability | Can expose real defects | Only checks trivial internal details |

### 7.2. Typically Suitable Candidates

- unit tests for business rules;
- API regression with clear contracts;
- calculation and validation checks;
- migration and data integrity checks;
- permission and limit checks;
- repeated pre-release regression;
- contract tests;
- smoke tests with controlled side effects;
- high-volume data or multi-configuration tests needing repetition.

### 7.3. Candidates Needing Careful Thought

- rapidly changing UI;
- exploratory tests seeking unknown behaviors;
- usability evaluations;
- visual checks requiring human judgment;
- one-off flows;
- tests dependent on unstable sandboxes;
- scenarios with unconfirmed expected results;
- tests with far more setup steps than the behavior being tested.

This does not mean these tests cannot be automated at all. They can be partially automated, such as automated accessibility checks paired with manual review, or scripts preparing data for exploratory testing.

## 8. Choosing the Right Layer to Reduce Maintenance Cost

The same rule can be tested at multiple layers. Lower layers are typically faster and more stable; higher layers provide broader integration evidence at higher cost.

### 8.1. Unit Tests

Pros:
- fast;
- easy to isolate;
- minimal environment dependencies;
- typically cheap to run.

Costs:
- designing test seams;
- fakes/stubs;
- maintenance when logic changes;
- risk of coupling tests tightly to implementation if over-mocked.

### 8.2. API/Component Tests

Pros:
- test contracts and behavior across boundaries;
- less UI-dependent;
- can run many data variations;
- CI-friendly.

Costs:
- service environments;
- test data and cleanup;
- authentication;
- dependency integration;
- API version management.

### 8.3. UI End-to-End Tests

Pros:
- verify user journeys;
- catch frontend/backend integration bugs;
- provide UI-level evidence.

Costs:
- browsers/drivers;
- locators and rendering;
- run duration;
- screenshots/videos;
- flakiness from timing and animations;
- maintenance when UI changes.

Reserve UI end-to-end tests for a select set of critical journeys. Business rules and numerous data variations generally belong at the unit/API layer.

### 8.4. Allocation Principle

A balanced strategy typically:
- verifies many logic cases at lower layers;
- verifies API and integration boundaries at middle layers;
- verifies key journeys at UI/system layers;
- complements with manual exploratory and usability testing.

This is an allocation principle, not a rigid percentage split for every project.

## 9. Maintenance Costs Rise With Test Brittleness

A test may run fast yet take lots of effort to fix. **Test brittleness** is how easily a test breaks due to changes that do not alter the tested behavior.

### 9.1. Sources of Brittleness

- locators relying on fragile DOM position or structure;
- assertions checking text or CSS outside the contract;
- relying on unguaranteed data ordering;
- fixed sleeps;
- shared mutable test data;
- over-mocking internal details;
- hard-coded IDs or timestamps;
- setup dependent on personal environments;
- tests sharing state with other suites.

### 9.2. Reducing Maintenance Costs

- place tests at the lowest layer that still verifies the goal;
- use stable locators/accessibility roles;
- use APIs or factories to create data;
- use namespaced fixtures and cleanup;
- use controllable clocks and dependencies;
- avoid asserting on presentation details outside requirements;
- keep shared helpers focused with clear responsibilities;
- keep tests independent and runnable individually;
- document owners and debugging guides.

Do not create abstractions prematurely. Overly complex frameworks also carry learning, debugging, and upgrade costs.

### 9.3. Maintenance Is More Than Fixing Failing Tests

Periodically:
- remove duplicate tests;
- delete tests without remaining value;
- update test bases;
- review expected results;
- update contracts and fixtures;
- review data and secrets;
- measure run durations;
- assess flaky rates;
- review quarantined tests.

An old test that always passes can be dangerous if requirements have changed.

## 10. Managing Flaky Tests and Triage Costs

### 10.1. Measuring Flakiness

Track:

\[
Flake\ Rate =
\frac{\text{Number of unstable runs}}
{\text{Total evaluated runs}}
\times 100\%
\]

Define "unstable run" clearly: same build, same inputs, and equivalent conditions yielding different outcomes. Do not mix genuine nondeterministic product bugs with test flakiness.

### 10.2. Triage Cost

\[
C_{triage} =
N_{failure} \times T_{investigation} \times R_{hour}
\]

This is a simple estimate. Also consider rerun costs, pipeline waits, and team interruptions.

For instance, 40 failures per month taking 15 minutes each to triage equals 10 hours of triage effort. If many failures are false alarms, improving stability can yield more value than adding new tests.

### 10.3. Failure Classification

When a test fails, classify:
- product defect;
- test defect;
- environment/dependency issue;
- data/setup issue;
- flaky/timing issue;
- unclear requirement/expected result.

Do not automatically retry every failure and keep only the final outcome. Preserve first-run results and retry history as evidence.

### 10.4. Time-Bounded Quarantine

If a noisy test must be paused temporarily:
- record the reason;
- assign an owner;
- open a repair task;
- set a review deadline;
- retain manual or triggered execution if appropriate;
- track the uncovered risk.

Indefinite quarantine turns a test into dead weight in the repository that no longer protects the product.

## 11. Phased Planning for Automation Investment

Do not automate an entire test suite all at once without cost and stability data.

### 11.1. Phase 1: Measure Baseline

Before investing, measure:
- manual execution time;
- run count per period;
- data preparation time;
- recording time;
- feature change frequency;
- defect history;
- wait and repetition costs;
- test criticality.

A baseline enables later comparison. Without a baseline, it is hard to know whether automation created value or merely shifted costs elsewhere.

### 11.2. Phase 2: Small Pilot

Choose a group of tests that:
- run frequently;
- have clear expected results;
- have controllable data;
- have few external dependencies;
- carry notable risk or manual time.

Measure:
- build time;
- runner cost;
- maintenance hours;
- flaky rate;
- triage time;
- run count;
- defects caught;
- feedback time.

Do not report only the number of tests converted into scripts.

### 11.3. Phase 3: Conditional Expansion

Expand only when:
- tests are stable;
- results are trustworthy;
- maintenance stays within expectations;
- runners and environments cope;
- owners exist;
- tests run at the right time;
- benefits are confirmed.

If the pilot shows a UI suite is too flaky, shift more checks down to the API or component layer instead of piling on locators and retries.

### 11.4. Phase 4: Lifecycle Review

Periodically:
- review rarely run tests;
- review environment-failing tests;
- review triage costs;
- update TCO;
- retire tests no longer useful;
- add tests for new risks;
- tune run schedules and parallelism.

## 12. Effectiveness Evaluation Metrics

Do not use automated test count or automation ratio alone as the measure of success.

| Metric | Meaning | Usage |
|---|---|---|
| Cost per reliable run | Cost per run yielding trustworthy results | Compare suites/layers |
| Automation build effort | Initial build labor hours | Compare against estimates |
| Maintenance hours | Periodic repair and update effort | Spot overly brittle tests |
| Flake rate | Rate of unstable results | Track reliability |
| Triage time | Time to classify failures | Measure report quality |
| Feedback latency | Time from commit to result | Assess loop speed |
| Eligible test coverage | Share of suitable tests automated | Do not count every test as needing automation |
| Defect detection | Defects caught by tests before release | Assess detection value |
| Escaped defect trend | Defects escaping tests across periods | Review alongside risks and changes |
| Suite duration | Time to finish suite | Tune layers and parallelism |

### 12.1. Cost per Reliable Run

A helpful lens is dividing total cost by runs producing trustworthy outcomes:

\[
CostPerReliableRun =
\frac{TCO}{N_{reliable\ runs}}
\]

If a suite runs 1,000 times yet 150 runs needed retries or were quarantined due to noise, do not treat all 1,000 as reliable results without analysis.

### 12.2. Automation Ratios Need Proper Denominators

If reporting "80% of tests automated," clarify 80% of which set:
- all test cases;
- eligible regression tests;
- tests with deterministic expected results;
- frequently executed tests;
- machine-executable tests.

Activities like exploratory testing, usability reviews, or content evaluation still require humans. Do not include them in the denominator and treat a lower ratio as failure.

## 13. Portfolio Analysis: Automated, Manual, or Hybrid?

| Activity type | Commonly suitable approach | Reason |
|---|---|---|
| Billing rule checks | Automated at unit/API | Many cases, clear expected results |
| Access control checks | Automated at API/security layer, plus review | Repetitive and high risk |
| API regression | Automated | Controlled contracts and data |
| Migration checks | Automated with real database | Repeatable and verifies integrity |
| Exploratory testing | Manual with note-taking | Needs exploration and questioning |
| Usability testing | Human evaluation, optional tooling support | Experience and context |
| Visual regression | Automated assistance, manual review | Snapshots may have valid differences |
| Content/tone checks | Combined tooling and human review | Meaning goes beyond string matching |
| Post-deploy smoke tests | Controlled automation | Fast feedback |
| Sandbox integration checks | Partial automation, monitored | Providers have quotas and state |
| Release risk evaluation | Automated data + human decision | Requires holistic risk weighing |

It is not a binary choice. Automation can prepare data and run repetitive steps while testers explore or evaluate judgment areas.

## 14. Running Example: Deciding Automation for a Scheduling Regression Suite

### 14.1. Context

A scheduling product has 120 test cases:
- 50 API tests checking rules, validation, and permissions;
- 30 UI end-to-end tests;
- 20 queue/email integration tests;
- 20 exploratory and usability tests.

The team releases twice weekly. Currently one tester spends about 8 hours running and logging the core regression suite, excluding exploratory testing.

### 14.2. Candidate Analysis

**50 API tests**
- clear expected results;
- run frequently;
- easy data setup;
- low runtime;
- high-priority automation candidates.

**30 UI end-to-end tests**
- valuable for critical journeys;
- locators and timing can change;
- keep a small set for login, booking, and cancellation;
- verify detailed rules at API/unit layers.

**20 integration tests**
- some require a real broker and email in the test environment;
- some can use stubs;
- require contract checks and cleanup;
- select by risk and frequency.

**20 exploratory/usability**
- remain human-executed;
- scripts can assist by resetting data, creating accounts, and capturing evidence;
- do not force all into automated assertions.

### 14.3. Phased Decisions

1. Automate API rules and validation first.
2. Set up database/containers and test data factories.
3. Automate high-value UI journeys, keeping count moderate.
4. Add queue and email integration tests per contract.
5. Maintain exploratory and usability testing as distinct activities.
6. Measure manual time saved, flaky rate, maintenance, and triage across several release cycles.
7. Adjust the portfolio based on results.

### 14.4. Effectiveness Reports Must State Limitations

You cannot conclude the entire regression suite is automated simply because 100 of 120 tests have scripts. State:
- which tests are automated;
- which remain manual;
- layers and dependencies used;
- run counts;
- reliability;
- build and maintenance costs;
- untested risks;
- next decisions.

## 15. Common Cost-Calculation Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Counting only script-writing time | Underestimates TCO | Include data, environments, CI, triage, and maintenance |
| Assuming one run suffices | Ignores reruns and flakiness | Use realistic run counts and failure rates |
| Omitting human result review | Overstates automation level | Record review/triage time |
| Using script count as ROI | Encourages duplicate or weak tests | Measure reliable runs and defect detection |
| Assuming every test suits automation | Wastes investment on low-value tests | Classify by objective and risk |
| Ignoring pipeline opportunity cost | Slow feedback | Measure feedback latency and suite duration |
| Ignoring maintenance when UI/API changes | Suite degrades | Forecast change rate and assign owners |
| Using retries to hide flakiness | Raises cost and false confidence | Investigate causes and track retries |
| Comparing manual/auto with different scopes | Invalid conclusions | Use identical test basis and evidence |
| Omitting break-even assumptions | Unverifiable model | State period, rates, frequency, and assumptions |
| Counting only monetary savings | Ignores risk and feedback gains | Report both financial and quality metrics |
| Keeping unused tests | Inflates runtime and maintenance | Review and retire systematically |

## 16. Practice Exercise: Building TCO for a Payment Test

### Context

A test checking card payment can run manually or automatically.

**Manual:**
- prepare order and account: 20 minutes;
- execute and verify: 25 minutes;
- record evidence and cleanup: 15 minutes;
- total 60 minutes per run.

**Automated:**
- initial build: 24 hours;
- result review per run: 5 minutes;
- runner and sandbox: 12,000 VND per run;
- expected maintenance: 3 hours per quarter;
- converted labor rate: 400,000 VND/hour;
- evaluation period: 1 year.

### 16.1. Tasks

1. Calculate manual cost per run.
2. Calculate automated cost per run.
3. Calculate fixed automation cost for one year.
4. Calculate break-even point.
5. Compare if the test runs 12, 30, or 60 times in the year.
6. Identify costs omitted from the assumptions.
7. Recommend whether to automate, with conditions and limits.

### 16.2. Suggested Answer

Manual:
- 60 minutes = 1 hour;
- cost per run = 400,000 VND.

Automated:
- review: 5 minutes = 1/12 hour;
- labor cost per run = about 33,333 VND;
- plus runner/sandbox 12,000 VND;
- total about 45,333 VND per run.

Fixed cost for one year:
- build: 24 × 400,000 = 9,600,000 VND;
- maintenance: 3 hours/quarter × 4 quarters × 400,000 = 4,800,000 VND;
- total: 14,400,000 VND.

Variable savings per run:
- 400,000 − 45,333 = about 354,667 VND.

Break-even point:

\[
N \approx \frac{14,400,000}{354,667} \approx 40.6
\]

About 41 runs in the year are needed under these assumptions.

Comparison:
- 12 runs: manual 4,800,000 VND; automated about 14,944,000 VND, not yet broken even.
- 30 runs: manual 12,000,000 VND; automated about 15,760,000 VND, not yet broken even.
- 60 runs: manual 24,000,000 VND; automated about 17,120,000 VND, saves about 6,880,000 VND.

This omits sandbox setup, licensing, CI, false alarms, triage beyond routine review, provider contract changes, and risk-reduction benefits. If payment failure consequences are high, low run frequency can still justify automation for protective value, but document clearly that this is a risk-based decision rather than a labor-savings decision.

### Self-Check Questions

1. Why does automation still incur costs after scripts are written?
2. What cost categories make up TCO?
3. What are the hidden costs of test data and environments?
4. In what ways do flaky tests increase costs?
5. What does the break-even point mean?
6. Why must comparisons use the same test scope?
7. When might automation fail to break even financially?
8. What benefits exist beyond saving labor hours?
9. Why is automated test count not a sufficient measure of success?
10. Which tests are usually best to automate first?
11. Why do UI end-to-end tests usually need selective usage?
12. When should manual testing activities be kept?
13. What conditions should a quarantined test have?
14. How does cost per reliable run differ from cost per execution?
15. When should TCO and break-even be recalculated?

**Answer guidance:** (1) Because runners, data, environments, reviews, triage, and updates are still needed. (2) Build, run, maintenance, triage, platform, and opportunity cost. (3) Creating/resetting data, accounts, quotas, cleanup, and shared state. (4) Reruns, investigation, pipeline waits, eroded trust, and masking real failures. (5) The run count at which total automated cost no longer exceeds manual cost under assumptions. (6) If scope or evidence differs, comparisons are unfair. (7) When tests run rarely, build/maintenance is high, or per-run automated cost is not lower than manual. (8) Early feedback, repeatability, broader scope, and risk reduction. (9) There may be many weak, duplicate, or untrustworthy tests. (10) Frequently repeated, clear expected results, stable, with controllable data. (11) Because timing, locators, browsers, and UI changes create high maintenance costs. (12) Exploratory, usability, and judgment-based assessments. (13) Owner, reason, deadline, and restoration plan. (14) Reliable runs exclude untrustworthy outcomes or runs requiring noise handling per definition. (15) When frequency, architecture, requirements, maintenance, or infrastructure costs change.

## 17. Automation Investment Evaluation Checklist

**Before building**
- [ ] Are the test objective and test basis clear?
- [ ] Does the test have deterministic expected results and reproducible data?
- [ ] Have run frequency and manual duration been measured?
- [ ] Have stability and feature change rate been assessed?
- [ ] Have risks of not automating been recorded?
- [ ] Has the appropriate test layer been selected?
- [ ] Have build, data, environment, CI, and training costs been estimated?

**During operation**
- [ ] Are runners, licenses, sandboxes, and quotas accounted for?
- [ ] Does the test have an owner and debugging guide?
- [ ] Are flaky rate, retries, and triage time tracked?
- [ ] Are logs, traces, screenshots, and evidence stored in a controlled way?
- [ ] Are cleanup and isolation reliable?
- [ ] Are feedback latency and suite duration measured?

**During maintenance and review**
- [ ] Are maintenance hours recorded?
- [ ] Are contracts, test data, and expected results updated with review?
- [ ] Are duplicate, weak, or obsolete tests removed?
- [ ] Do quarantined tests have owners and deadlines?
- [ ] Do TCO and break-even use matching scope and evaluation periods?
- [ ] Are assumptions, units, and omitted costs stated?
- [ ] Are quality benefits reported separately from financial ROI?
- [ ] Are decisions to expand or stop automation grounded in metrics and risk?

---

**Key takeaway:** Automation shifts repetitive execution costs into build, platform, operating, triage, and maintenance costs. Calculate TCO over a specific period, compare identical scopes, and treat the break-even point as an assumption-driven model rather than a guaranteed promise. Prioritize tests that are frequent, stable, have clear expected results, and protect significant risks; choose test layers to minimize brittleness. Measure reliable runs, flaky rates, maintenance hours, triage time, and feedback latency alongside ROI. Keep manual testing for exploration and human judgment, while using automation to support repetitive work. **Automation is worthwhile when the total trustworthy evidence it produces outweighs its lifecycle cost and fits product risk.**
