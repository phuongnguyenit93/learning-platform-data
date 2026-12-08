# Building Smoke, Core Regression, and Extended Regression Suites

Within the `VALIDATION_TESTING_STRATEGY` testing strategy, regression testing confirms that a new change does not break previously working behavior. As a product grows, the number of features, business flows, integrations, and configurations increases. Running all tests after every change can consume excessive time and resources; running only a few tests close to edited code can miss cascading impacts. Therefore, teams need to organize test suites into layers with distinct objectives and scopes: **smoke**, **core regression**, and **extended regression**.

These three layers form a priority-based feedback strategy. Smoke quickly checks whether a build or environment is healthy enough to continue testing. Core regression verifies high-risk or high-business-value journeys and rules. Extended regression covers broader features, variants, integrations, and quality attributes to increase confidence before key release milestones. Tiering helps teams select the right test set based on the change, risk, and required feedback time.

## 1. Regression Testing and the Rationale for Tiering

Regression testing is the activity of re-running existing checks after software changes to detect unintended impacts on existing behavior. Changes can include bug fixes, new features, refactoring, library upgrades, configuration changes, data schemas, infrastructure, or dependent services.

Regression is necessary because software has many dependencies. A change in pricing can affect the cart, payment, invoices, and reports. A change in authentication can affect login, APIs, admin permissions, and background jobs. Defects can appear in components outside the scope of recently edited code.

Running only a tiny test set risks missing propagating defects. Always running the entire large suite increases feedback time, slows pipelines, and delays defect detection. Tiering balances:

- **Feedback speed:** detect critical errors early after build or deploy.
- **Coverage depth:** check critical behaviors first, then expand to variants and less frequent risks.
- **Execution cost:** reserve longer resource runs for milestones requiring deep evidence.
- **Diagnostic clarity:** each layer has a clear goal, showing which risks have been checked.
- **Release governance:** different quality gates can be set for commits, pull requests, nightly builds, release candidates, and production rollouts.

Tiering is not splitting tests by count or folder name. Each test must be assigned to a layer based on its purpose, criticality, execution time, stability, and required conditions.

## 2. Distinguishing Smoke, Core Regression, and Extended Regression

### Smoke Tests — Confirming Build Readiness

Smoke tests are a small, fast set of checks confirming that essential features or components are not severely broken. The goal is early detection of blockers that render deeper testing pointless—for instance, the app fails to start, login fails, a critical API stops responding, or the primary database connection fails.

Smoke typically runs after a build, after deploying to test/staging environments, or after major infrastructure changes. Smoke results answer: "Is this build healthy enough to continue testing?"

Common characteristics:

- Small scope, focused on startup flows and vital functions.
- Short execution time and easy-to-interpret results.
- Prioritizes stability, minimal dependencies, and ability to catch blockers.
- Automatable in CI/CD and post-deployment.
- When smoke fails critically, stop longer suites to save resources and avoid cascading failure reports.

Smoke does not prove all functionality works. A passing login flow does not prove role-based permissions, boundary data handling, or payment integration work.

### Core Regression

Core regression checks high-value behaviors, business flows, and contracts whose failure carries severe consequences. It typically includes primary user paths, critical business rules, access permissions, data integrity, and essential integrations.

Core regression answers: "Do the product's most critical capabilities still work properly after the change?"

Common characteristics:

- Covers primary end-to-end business journeys to the necessary extent.
- Prioritizes high-frequency or high-impact features.
- Includes regression tests for severe historical defects.
- Can run on every pull request or integration build, depending on duration.
- May take longer than smoke but must remain fast enough for development-cycle feedback.

Core regression does not have to consist solely of end-to-end tests. A unit, component, API, contract, or integration test can belong to core if it protects a core risk and provides reliable feedback. Checks should generally sit at the lowest layer capable of accurately verifying the boundary and behavior being protected.

### Extended Regression

Extended regression is a broader suite covering variants, edge cases, less common roles, configurations, browsers/devices, supplementary integrations, and risks not needing verification on every build.

Extended regression answers: "Beyond core behaviors, what else might be affected and requires additional evidence before release?"

Common characteristics:

- Broad coverage of features, data combinations, states, and configurations.
- May include cross-browser UI testing, compatibility testing, migrations, reporting, exception handling, and rarely used integrations.
- May run nightly, before release candidates, before handoff milestones, or when changes have a large impact scope.
- May require specialized environments, large datasets, or sandbox services.
- Longer execution time; requires managing parallelism, data, and stability.

Extended regression is not an arbitrary dumping ground for "all remaining tests". This set still requires goals, owners, selection criteria, and evidence showing it covers identified risks.

### Summary Comparison Table

| Dimension | Smoke | Core regression | Extended regression |
|---|---|---|---|
| Primary question | Is the build/environment healthy enough to continue? | Do the most critical behaviors still work? | Are broader variants and risks still controlled? |
| Scope | Very small, vital flows | High-value/high-risk flows and rules | Broad, multiple variants and integrations |
| Duration | Very short | Short to medium | Medium to long |
| Timing | After build/deploy, before other suites | PR/integration build, pre-deploy, or main cadence | Nightly, release candidate, major changes |
| On failure | Usually blocks further testing or rollout | Blocks merge/release depending on severity | Triggers investigation, bug fixes, or risk assessment before release milestones |
| Examples | App startup, health, basic login, critical APIs | Order creation, pricing, payment, key permissions | Browser matrix, boundary data, reports, migrations, infrequent integrations |

Durations and timings in the table are guidelines, not rigid standards. One product might have a few-minute smoke suite, a tens-of-minutes core regression, and a multi-hour extended regression; another product may scale differently. Measure actual durations and design to fit needs.

## 3. Principles for Classifying Tests into Layers

A test can be valuable at multiple stages. To avoid duplication or gaps, teams should agree on classification criteria.

### Behavior Criticality

Prioritize smoke or core for behaviors whose failure renders the system unusable, causes data loss, corrupts transactions, violates permissions, or severely impacts customers. Less frequent variants can belong to extended unless their consequences are severe enough to require early checks.

### Ability to Catch Blockers

Smoke should detect severe errors with few steps and few dependencies. A long test requiring many external services and complex data is usually unsuitable for smoke, even if it tests a critical feature. You can extract a simple check for smoke and keep the full scenario in core.

### Execution Time and Stability

Fast, reliable, easily diagnosable tests fit frequent feedback gates. Slow tests requiring special environments or prone to variability can run in extended after investing in stabilizing them. Do not demote an important test to extended merely because it is flaky; fix the instability or design a better check.

### Change Scope and Dependencies

Tests close to modified code should run early, but do not stop there. Impact analysis must identify modules, APIs, data, and dependent flows that may be affected. A change in an authentication library may require core regression for login and permissions, plus extended regression for SSO integrations or less common browsers.

### Defect History and Risk

Tests reproducing severe past defects should be placed in the appropriate suite to prevent recurrence. If a defect is easy to detect, fast to run, and high impact, prioritize core. If it requires specialized data or environments, place it in extended while ensuring a clear schedule and verification gate.

## 4. Building the Smoke Test Suite

Smoke tests need to be small and capable of confirming that the application and essential flows work at a basic level.

### Selecting Essential Checks

Depending on the system, smoke may include:

- Artifact matches the expected version and the application starts successfully.
- Health/readiness of mandatory components is ready.
- Application connects to the database or essential dependencies.
- A test user can log in and access main features.
- Critical APIs return valid responses with test data.
- A short business flow completes without creating dangerous side effects.
- Primary UI or endpoints are accessible post-deploy.

Do not put every feature into smoke. Select checks with high blocker-detection capability that represent basic usability of the build.

### Keeping Smoke Short and Reliable

For smoke to be valuable:

- Use stable data that is easy to prepare and clean up.
- Avoid unnecessary external service dependencies; if needed, perform minimal connectivity checks or use a stable sandbox.
- Limit large data generation or multi-step workflows.
- Avoid fixed sleeps if you can wait on readiness or explicit conditions.
- Ensure failures emit clear messages and logs to pinpoint causes.
- Enforce overall and per-step timeouts so the suite does not hang.

An overly simplistic smoke test can pass while business features fail; an overly broad smoke suite becomes slow and brittle due to dependencies. Balance by clearly defining "healthy enough" criteria for the build.

### Post-Build Smoke vs. Post-Deploy Smoke

Post-build smoke can check artifacts, basic configuration, startup tests, and packaged components. Post-deploy smoke checks the application in a deployed environment, including readiness, dependency connectivity, and representative flows.

The two smoke runs can differ because their goals differ. Post-build smoke does not prove staging config is valid; post-deploy smoke does not replace verifying artifact provenance and the build pipeline.

### Smoke Example for an Ordering Application

1. Verify the version endpoint returns the expected release identifier.
2. Health/readiness of Order Service and Payment Adapter passes.
3. A test account can log in.
4. The product listing API returns at least one valid result.
5. Create a test order in an appropriate state and verify an order ID is generated.

If smoke fails at readiness, do not run hundreds of downstream UI tests, since most will fail from the same environmental cause. If creating a test order has side effects, use a sandbox or identifiable, cleanable data.

## 5. Building the Core Regression Suite

Core regression protects the highest-value behaviors. Teams should select based on risk, user journeys, and critical contracts.

### Covering Primary Business Journeys

Identify journeys that users or systems must complete for the product to deliver value. Examples:

- Login, authentication, and role-appropriate feature access.
- Creating, viewing, updating, and completing a critical transaction.
- Accurate calculation of values, fees, taxes, or limits.
- Payment, refund, or recording transaction state.
- Saving and retrieving critical data without loss or duplication.
- Synchronizing information with essential systems.

A journey can be split across multiple tests at different levels. Not every rule must be tested via end-to-end UI; unit/API/integration tests often give faster feedback and better diagnostics.

### Covering Core Rules and Constraints

Select rules with major consequences if wrong, such as:

- Calculating totals, discounts, taxes, and currencies.
- Controlling permissions and data ownership.
- Preventing duplicate processing of transactions or messages.
- Ensuring state transitions follow only valid rules.
- Persisting data consistently after critical operations.
- Enforcing limits, thresholds, and acceptance conditions.

These rules can often be tested at unit or component level, supplemented by a few integration flows to verify boundaries.

### Adding Fixed Severe Defects to Core

When a production or release defect is fixed, evaluate how to prevent recurrence. If reproducible via a fast, stable test, place it in core or the appropriate lower layer to run frequently. If dependent on special environments or rare scenarios, place it in extended while guaranteeing a schedule and owner.

Do not add duplicate tests just because a defect occurred. Identify which test was missing, which layer catches the defect earliest, and whether an existing test can be expanded to protect the same rule.

### Keeping Core Small Enough for Frequent Feedback

Core can grow over time. Review periodically to remove duplicates, push tests down to faster layers, split slow tests, or improve data. Do not let core turn into a mini extended regression suite and lose its fast feedback capability.

## 6. Building the Extended Regression Suite

Extended regression increases evidence breadth and depth before key milestones or when changes have a large impact scope.

### Covering Variants and Edge Cases

Examples:

- Min/max values, empty data, very large data, or unusual formats.
- Multiple business states, invalid state transitions, and repeated operations.
- Users with uncommon roles or special configurations.
- Different languages, locales, time zones, currencies, and formats.
- Browser, OS, device, and resolution compatibility.
- High load, resource contention, timeouts, retries, and recovery.
- Migrations, upgrades, and compatibility between old/new versions.

### Covering Infrequent Features and Integrations

Reporting, data exports, admin configurations, scheduled jobs, partner integrations, or exception-handling workflows may not run on every build yet still need periodic or pre-release testing.

### Covering Non-Functional Attributes

Extended may contain performance, security, resilience, compatibility, accessibility, or operability checks. These tests may require dedicated environments, large datasets, or specialists. If risk is high, do not default them solely to extended; critical security or performance checks may need dedicated pre-release gates.

### Choosing an Appropriate Schedule

- Nightly: run stable tests requiring longer durations or larger datasets.
- Weekly schedule: check browser/OS matrices, partner integrations, or rarely changing scenarios.
- Release candidate: run a representative extended suite prior to release.
- On major changes: trigger relevant suites based on impact analysis.
- Before migrations or upgrades: run specialized compatibility and recovery checks.

Schedules must be determined by risk and feedback deadlines. An important test that only runs monthly may be insufficient if the product releases daily.

## 7. Mapping Tests to Layers and Avoiding Duplication

Smoke/core/extended tiering does not replace classification by test level or test type. A unit test can belong to core; a UI test can be smoke; a performance test can be extended or a mandatory pre-release gate.

### Classifying by Goal and Execution Profile

When deciding which layer a test belongs to, consider:

1. **Protected risk:** what consequence does the test detect, and how severe is it?
2. **Early detection value:** can the test catch defects right after a change?
3. **Duration and stability:** how long does it run, is it flaky, or does it have external dependencies?
4. **Impact scope:** does the test verify a component, API, integration, or cross-system journey?
5. **Required frequency:** does the risk need checking on every commit, daily, or before release?
6. **Diagnosability:** on failure, can the team quickly pinpoint the cause?

### Avoiding Testing the Same Rule at Too Many Layers

A discount calculation rule can be tested in detail by unit tests, verified via API tests, and appear in a few representative end-to-end tests. There is no need to duplicate dozens of UI flows just to test every formula combination. Place detailed checks at lower layers and keep enough end-to-end flows to verify how parts collaborate.

### Maintaining Requirement — Risk — Test Links

Every test should trace back to a requirement, risk, historical defect, or quality goal it protects. Metadata may include:

- Test ID and behavior description.
- Requirement/risk ID or feature group.
- Test level and test type.
- Suite membership: smoke, core, extended, or multiple layers with justification.
- Execution duration, environment, and required data.
- Owner and execution frequency.
- Skip conditions, quarantine status, or known limitations.

Assigning a test to multiple suites requires clear rationale. For example, a critical API test might run in core on every pull request and re-run in extended across multiple datasets or dependency versions.

## 8. Orchestrating Suites in CI/CD

Tiering is only valuable when integrated into development and release workflows.

### Reference Pipeline Flow

```text
Commit / Pull Request
        |
        v
 Build + static checks + unit tests
        |
        v
 Smoke (artifact / test environment)
        |
        v
 Core regression
        |
        v
 Deploy to staging / release candidate
        |
        v
 Extended regression + non-functional checks
        |
        v
 Release decision
        |
        v
 Production rollout + post-deployment smoke
```

This is a sample flow. Unit tests can run in parallel with build checks; some core API tests can run before smoke; extended can run nightly or in parallel across workers. What matters is that blocking gates and continuation criteria are clearly defined.

### Pull Requests and Commits

Run fast checks so developers get feedback before merging. Depending on the project, this may include static checks, unit tests, component-level smoke, and part of core regression. If core duration is too long, analyze risk and run change-related tests first, while retaining a periodic core regression gate.

### Integration Builds and Staging Environments

After merging, run smoke to confirm the artifact and environment. Once smoke passes, run core regression with appropriate data and dependencies. Before release candidates, run extended according to change scope and release schedule.

### Nightly and Periodic Schedules

Nightly runs suit longer suites, configuration matrices, and tests requiring large datasets. Monitor results, triage environmental errors, and ensure someone reviews reports the next workday. A nightly suite that fails continuously with no one addressing it loses value as a quality signal.

### Post-Production Deployment

Run safe post-deployment smoke checks to confirm version, health, readiness, and representative flows. Continue monitoring metrics and alerts. Do not run full extended regression on production if tests could create transactions, mutate data, or cause unexpected load.

## 9. Quality Gates and Decisions on Test Failure

Each layer needs clear rules for handling results.

### Smoke Failure

Smoke is typically a blocking gate. If the app fails to start, the database is unavailable, or vital flows fail, stop downstream suites and resolve the cause. Do not bypass smoke just to make the pipeline green.

### Core Regression Failure

Core failures must be evaluated immediately because they may affect critical behavior. Determine whether it is a defect, broken test, environmental error, or invalid data. If it is a product defect, block merge/release per policy. If the test is flaky, follow an investigation process rather than ignoring it indefinitely.

### Extended Regression Failure

Extended failures must be triaged by severity and scope. A security flaw or data loss can be a blocking condition even if the test resides in extended. A minor UI glitch on an out-of-support browser may be handled per different policy. Suite membership alone does not dictate severity.

### Managing Flaky Tests and Quarantine

Flaky tests produce inconsistent results without corresponding product changes. Causes may include timing, shared data, network dependencies, test ordering, environment, or improper assertions.

When a test must be quarantined:

- Record test ID, reason, assignee, and review date.
- Assess the risk that the test protects.
- Provide substitute tests or temporary checks if risk is high.
- Do not remove the test from all suites without a decision.
- Track until fixed and restored to the suite.

Quarantine should not become an indefinite dumping ground for troublesome tests. Quarantine rate is a health indicator of the test suite.

## 10. Data, Environments, and Suite Independence

Smoke, core, and extended may run in the same environment or separate environments. Regardless of choice, ensure suites do not interfere with one another.

### Reproducible Data

- Generate data via versioned fixtures or setup APIs.
- Use unique identifiers to avoid collisions during parallel runs.
- Define input states and cleanup targets.
- Avoid depending on data created by another test unless managed explicitly.
- Use synthetic or properly sanitized data; avoid unnecessary sensitive data.

### Environment Isolation

Parallel tests can contend for databases, accounts, queues, or files. Use dedicated namespaces, tenants, schemas, or containers. For tests requiring global state, tag and serialize them if safe isolation is impossible.

### Controlling External Dependencies

Smoke and core should minimize dependence on unstable services unless testing those services directly. Use fakes or simulators for logic tests; use periodic contract/integration tests to verify real communication. Extended can include additional sandbox or partner integration checks.

### Environment Compatibility

Record application, runtime, database, browser, service, and configuration versions. If extended runs across a version matrix, know which tests ran on which combinations and which combinations remain uncovered.

## 11. Selecting Tests by Change Scope

Not every change needs the exact same set of tests. Impact analysis helps add relevant checks without losing basic protection layers.

### UI Changes

Run UI smoke for essential pages and flows; core regression for primary user journeys; extended for relevant browsers, resolutions, accessibility, and less common states.

### Calculation Logic Changes

Run unit tests for boundary values and rules; core for APIs or flows consuming the results; extended for large datasets, currencies, rounding, locales, and affected reporting integrations.

### Authentication/Authorization Changes

Smoke confirms basic login; core checks key roles and data access; extended checks expired tokens, SSO, concurrent sessions, uncommon permissions, and endpoint combinations.

### Schema or Database Changes

Run migration tests, core for critical reads/writes and business flows; extended for large data, old/new version compatibility, rollback/restore, and reconciliation.

### Library or Runtime Upgrades

Run smoke to confirm startup, core for main flows, extended for compatibility matrices, security scans, and features depending on library behavior.

### Production Bug Fixes

Create a test reproducing the defect at the appropriate layer. If the defect is severe and the test is fast, put it in core. If it requires a specialized environment, put it in extended with a clear schedule. Run adjacent tests to check side effects of the fix.

## 12. End-to-End Example: Tiering Regression for E-Commerce

Suppose a commerce platform has login, search, cart, ordering, payment, inventory, shipping, and notification flows. The team is preparing to release changes to discount codes and payment integration.

### Smoke Suite

| Test | Objective |
|---|---|
| Version/health check | Confirm correct build and service readiness |
| Basic login | Confirm test user can log in |
| Product API | Confirm product listing is accessible |
| Cart API | Confirm a test cart can be created |
| Basic checkout | Confirm a simple flow creates a test order in sandbox |

### Core Regression Suite

| Test | Protected risk |
|---|---|
| Calculate total with valid discount code | Incorrect payment or invoice value |
| Expired/ineligible discount code | Improper discount application |
| Create order and reserve inventory | Order inconsistent with inventory |
| Payment success/failure | Wrong transaction status |
| Retry after timeout with same idempotency key | Duplicate transactions or orders |
| Permissions to view and edit orders | Unauthorized data exposure or modification |
| Record order and emit events | Loss or duplication of critical events |

### Extended Regression Suite

| Group | Example checks |
|---|---|
| Boundary values | Discount code right at threshold, below threshold, zero unit price, max quantity |
| States | Canceling order while payment is pending, delayed or out-of-order webhooks |
| Compatibility | Supported browsers, devices, and mobile app versions |
| Integration | WMS, shipping, notifications, and payment reconciliation |
| Data | Migrations, revenue reports, large historical datasets |
| Non-functional | High load at checkout, dependency timeouts, and appropriate security checks |

### Selection by Specific Change

Since the change involves discount codes and payments, the team runs smoke post-build/deploy, and core regression for pricing, checkout, payments, retries, and order states. Extended adds discount code combinations, locales/currencies, out-of-order webhooks, reconciliation, and supported browsers. If the change does not touch reporting or shipping, the team still considers running extended periodically before release but may omit all those tests from the PR gate.

## 13. Measuring Suite Health

Do not measure only passing test counts. You need to know whether suites are fast, stable, capable of catching defects, and producing useful information.

### Speed Metrics

- Median and high-percentile durations of smoke, core, and extended.
- Pipeline queue wait time and actual execution time.
- Parallelization ratio and resource utilization.
- Time from commit to first meaningful feedback.

### Stability Metrics

- Flaky rate and retry counts due to unstable tests.
- Quarantined test rate and age of tests in quarantine.
- Environmental or external dependency failure rate.
- Rate of tests requiring manual intervention or manual data fixes.

### Detection Value Metrics

- Number of defects detected by suite and severity.
- Proportion of production defects with regression tests preventing recurrence.
- Time to detect defects after a change.
- Ratio of defects caught pre-merge, pre-release candidate, or post-production.
- Critical risk areas lacking tests or tested only at late layers.

Do not judge suite effectiveness solely by how many defects it catches. A suite catching few defects may signal a stable product—or weak tests failing to find bugs. Examine defect history, changes, risk levels, test quality, and production outcomes together.

### Periodic Suite Review

Each release cycle or on schedule, the team should review:

- Which tests are obsolete because features were removed?
- Which tests are duplicated and can be consolidated?
- Which tests are too slow relative to their detection value?
- Which tests are frequently flaky and need root-cause fixes?
- Which new risks have not yet been added to the suites?
- Which tests need moving between smoke, core, and extended?
- Are any suites lacking an owner or anyone reviewing results?

Tiering must evolve with the product. A test once in extended may become core when a feature becomes essential or suffers severe bugs; a test can move to a lower layer when logic is decoupled and a faster check becomes possible.

## 14. Common Mistakes

**Treating smoke as an arbitrary mini regression suite.** Smoke must confirm essential conditions to proceed, not randomly sample a few tests. Define "healthy enough" criteria and keep scope short.

**Putting every important test into smoke.** If smoke becomes too long and depends on many services, it loses fast feedback capability. Isolate minimal checks in smoke and deeper behaviors in core.

**Running core only after release.** Core must provide feedback before critical merge or release decisions. Choose schedules suited to change velocity and risk.

**Letting extended become a graveyard of unmanaged tests.** Every test needs a goal, owner, schedule, and result criteria. Extended failures can still be severe defects that must block release.

**Tiering mechanically by test level.** Unit is not always core, nor is UI always extended. Classify by risk, feedback value, and required confirmation scope.

**Running only tests near edited code.** Impacts can propagate across APIs, data, and other flows. Analyze dependencies and maintain a stable core layer.

**Duplicating the exact same scenario across multiple suites.** Duplication raises cost and creates confusing results. Place tests at the right layer; re-run in another suite only when goals or conditions differ.

**Ignoring flaky tests.** Retrying until pass or quarantining indefinitely erodes pipeline trust. Document causes, assignees, and due dates; assess the risk of skipped tests.

**Not isolating data across suites.** Smoke creating data that breaks core, or parallel tests mutating the same record. Use independent fixtures, namespaces, and cleanup.

**Using pass rate as the sole metric.** High pass rates can result from insensitive tests. Combine speed, stability, defect history, risk, and production defects.

## 15. Checklist for Building and Maintaining Regression Suites

### Tiering Design

- [ ] Distinct goals defined for smoke, core, and extended.
- [ ] Each test is tiered by risk, detection value, duration, and stability.
- [ ] Critical business flows and rules have protective tests.
- [ ] Fixed severe defects are evaluated for regression additions.
- [ ] Tests are linked to requirements, risks, or defect history.
- [ ] Duplicate tests and coverage gaps are identified.

### Smoke

- [ ] Confirms correct artifact/build and application readiness.
- [ ] Covers selected vital features and representative flows.
- [ ] Runs fast and reliably, with timeouts and clear error messages.
- [ ] Safe data, easy to create and clean up.
- [ ] Rules in place to halt suites after blocking errors.

### Core Regression

- [ ] Covers high-value/high-risk journeys and rules.
- [ ] Includes checks for permissions, data integrity, and essential integrations.
- [ ] Tests sit at appropriate layers for fast feedback and easy diagnostics.
- [ ] Executed at defined development/release gates.
- [ ] Has owners and failure-handling criteria.

### Extended Regression

- [ ] Covers additional variants, boundary values, states, and configurations.
- [ ] Includes compatibility, integration, migration, and non-functional tests by risk.
- [ ] Has a nightly/release candidate schedule or change-based triggers.
- [ ] Environments and data are stable enough for meaningful results.
- [ ] Severe errors are evaluated as blockers even if tests sit in extended.

### Operations and Improvement

- [ ] Pipeline clearly shows suite order, conditions, and individual results.
- [ ] Flaky/quarantined tests have assignees and review deadlines.
- [ ] Execution duration, stability, and detection value are tracked.
- [ ] Suites are reviewed periodically and updated for new risks.
- [ ] Reports clearly document executed suites, skipped suites, and reasons.

## 16. Self-Check Scenarios

**Scenario 1:** After deploy, the app fails to start due to a missing config variable. The team should catch this via smoke or health/readiness checks and halt downstream suites. Running extended regression now does not help because the environment is not ready.

**Scenario 2:** Changing a discount formula can affect payment amounts. Unit tests for thresholds and core regression for checkout should run early. Extended can add multiple currencies, locales, and promotion combinations.

**Scenario 3:** A production defect once created duplicate transactions after timeouts. A test reproducing retries with idempotency keys should go into core if fast and stable; delayed, out-of-order webhook or broker error variants can belong to extended or a specialized gate depending on risk.

**Scenario 4:** A 40-minute performance test in extended detects a sharp latency spike. Despite sitting in extended, this defect may block release if it violates SLOs or causes major impact. Suite membership does not determine severity.

**Scenario 5:** Core regression increasingly takes 90 minutes due to duplicate UI tests. The team should review test layers, push detailed rules down to unit/API, keep representative UI flows, and re-measure duration. Do not remove risk checks without substitute evidence.

**Scenario 6:** Nightly extended frequently fails due to an unstable partner sandbox. Separate environment errors from product defects, track dependency reliability, and maintain contract/simulator tests for frequent feedback; retain real integration checks per schedule and risk.

When building suites, ask: **what must be known right after build, what behavior must never break, and which variants need broader evidence before release?** The answers help allocate tests to smoke, core, and extended with clear purpose.

## Conclusion

Smoke, core regression, and extended regression are three complementary layers in a regression strategy. Smoke confirms the build and environment are healthy enough to proceed; core protects critical behaviors and risks with frequent feedback; extended broadens coverage for variants, integrations, configurations, and quality attributes ahead of milestones requiring deep evidence. By classifying by risk, maintaining stable data and environments, integrating suites into CI/CD, managing flaky tests, and reviewing periodically, teams can catch regressions early while controlling testing time and cost.
