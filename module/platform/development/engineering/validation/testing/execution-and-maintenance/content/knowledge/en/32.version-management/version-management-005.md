# Reviewing Test Changes Like Production Code Changes

Test code is part of the quality control system. A flawed test can turn a pipeline red even when the product is correct, or green even when the product violates requirements. Therefore, test changes must be reviewed with rigor equivalent to production code: understanding purpose, checking logic, assessing risk, evaluating maintainability, and verifying via execution results.

A pull request adding only a few lines of assertions can still alter a release decision. Modifying a test tag can drop a test from a release gate; changing a fixture can flip hundreds of tests; editing a mock can mask a contract regression; relaxing a timeout can make performance bugs vanish from the pipeline. Reviewers must examine both technical impact and impact on quality signals.

This guide explains how to review test changes like production code changes. Key areas include requirement traceability, test oracle and assertion quality, reproducibility, isolation, test data, mocks/fixtures, maintainability, security, performance, CI evidence, and approval decisions.

## 1. Why Do Test Changes Need Rigorous Review?

Tests are not merely auxiliary code. They define which behaviors are verified, which conditions are accepted, and which failures can block a release.

A test change can:

- Add capability to detect new defects.
- Remove assertions protecting legacy behavior.
- Alter expected results or oracles.
- Move tests into or out of quality gates.
- Change shared data and affect other tests.
- Alter execution order, concurrency, or duration.
- Strip details needed for triage from reports.
- Change reported coverage for a requirement.

If teams review only production code while skimming test diffs, they risk merging changes that weaken regression detection without noticing.

### 1.1. Tests Can Have Defects Too

A test can contain bugs in setup, assertions, synchronization, cleanup, or data. For instance, an assertion always passes because it compares two values computed by the same buggy function; the test stays green without protecting behavior.

### 1.2. Test Changes Can Alter Release Policy

Changes to annotations, tags, filters, suite membership, retries, or quarantine can directly affect gates. Reviewers must check which tests are actually discovered and executed after the change.

### 1.3. Review Objectives

A review should answer four questions:

1. Does the test verify the committed behavior accurately?
2. Can the test detect incorrect behavior?
3. Is the test stable, isolated, and reproducible?
4. Does the change preserve the intended scope and signal of the test suite?

## 2. Determining the Scope of a Test Pull Request

Before inspecting individual assertions, reviewers need to understand all file types and behaviors affected.

### 2.1. Changes Requiring Review

A test PR may contain:

- Test source and helpers.
- Fixtures, seeds, datasets, and test resources.
- Mocks, stubs, fake servers, and recorded interactions.
- Contracts, schemas, and snapshots.
- Test annotations, tags, filters, and suite definitions.
- Build scripts, dependencies, and runner configurations.
- Timeouts, retries, parallelism, and sharding.
- CI workflows, report aggregation, and artifact uploads.
- Quarantine, disable, or exclusion policies.

Do not read only files ending in `Test`. Build or configuration changes can prevent tests from running even when test source is untouched.

### 2.2. Inspect Diffs in Context

Read the modified code alongside related callers and helpers. Verify tests use the right APIs, fixtures, and lifecycles. If a helper changes, find other tests using that helper to understand blast radius.

### 2.3. Inspect Deleted Changes

Deleted test lines might have been guarding an old regression. Reviewers need to know why lines were removed: retired requirement, duplicate test, replaced test, or weakened test to get CI green.

### 2.4. Check Test Membership Before and After

If a PR modifies tags, filters, or suites, compare discovered test inventories before and after. A green PR that accidentally excludes a group of tests from the pipeline is not proof of quality.

## 3. Linking Tests to Requirements and Verification Purpose

Every critical test needs a clear purpose so reviewers know where expected results come from.

### 3.1. Traceability

A baseline link includes:

- Requirement ID and revision.
- Acceptance criterion or business rule.
- Test ID.
- Test layer and component.
- Test data/fixture revision if applicable.
- Execution run and evidence.

Test titles should describe behavior; descriptions or metadata can hold requirement references. Avoid relying solely on stale comments.

### 3.2. A Test Must Have an Explainable Purpose

Reviewers should be able to state which invariant the test protects. If a test has multiple assertions for unrelated behaviors, consider splitting the test so failures pinpoint the exact problem.

### 3.3. Expected Values Must Have an Authoritative Source

Expected values can come from requirements, contracts, business rules, state machines, security policies, or data invariants. Never treat the current implementation's output as expected simply to make the test pass.

### 3.4. Requirement Changes

When a requirement revision changes, the PR should identify which tests are updated, added, kept, or retired and why. Valid existing tests must be retained; obsolete tests should be retired with history preserved.

### 3.5. Exploratory Tests vs. Release Gate Tests

Exploratory tests can probe unfinalized behavior. Release gate tests require approved expectations. Reviewers must know the test category to judge the appropriate level of commitment.

## 4. Reviewing Test Design and Coverage Scope

Good tests focus on meaningful behavior and clearly pinpoint failure conditions.

### 4.1. Arrange, Act, Assert

A readable structure typically has three parts:

- Arrange: establish required state and data.
- Act: perform one primary action.
- Assert: verify results and significant side effects.

Code does not have to use these exact labels, but the verification flow must be clear. If setup dominates the test and obscures the action, move complex setup into clearly named fixtures.

### 4.2. One Test, One Primary Behavior

A test may check multiple assertions belonging to one invariant, but avoid bundling independent scenarios into one test. If an early assertion fails and aborts later checks, reports can hide other defects.

### 4.3. Positive, Negative, and Boundary Cases

Reviewers should check whether changes cover success paths, rejections, boundary inputs, and relevant state transitions. Not every PR needs all of them, but omissions require justification.

### 4.4. Verifying Preconditions

Tests must establish the correct initial state. If a scenario requires an active user yet the fixture creates a disabled user, a failure does not demonstrate product behavior.

### 4.5. Verifying Side Effects

For write operations, check final state, record counts, events, audit trails, or permissions when they belong to the contract. HTTP 200 or a UI success toast does not suffice to prove all side effects are right.

## 5. Reviewing Test Oracles and Assertions

Assertions are where tests convert behavior into a verdict. This is the part reviewers must examine most closely.

### 5.1. Assertions Must Distinguish Right from Wrong

A good assertion fails if critical behavior is altered incorrectly. Avoid assertions checking only that an object is non-null, a collection is non-empty, or status is 200 when requirements demand much more.

### 5.2. Avoid Under-Asserting

For example, a requirement states an order has the exact total amount and emits an event. Asserting only response status 201 misses wrong amounts or missing events.

### 5.3. Avoid Testing Implementation Details

Do not assert private method call order or internal variable names unless that is part of the contract. Valid implementation refactorings should not break tests.

### 5.4. Compare Data Types Appropriately

Watch for:

- Decimal and floating-point precision.
- Instants and timezones.
- Null, absent, and default values.
- Whether collection ordering is guaranteed by the contract.
- Case sensitivity and Unicode normalization.
- Numeric units, currencies, and rounding modes.

### 5.5. Useful Assertion Messages

On failure, messages should indicate expected, actual, and necessary context. Avoid vague messages like "wrong result". For sensitive data, messages must never print secrets or PII.

### 5.6. Independently Computed Expectations

If a test verifies a fee calculation formula, expected values should be derived from approved rules or reference fixtures, never by calling the same production function to compute the answer.

### 5.7. Examples of Weak vs. Strong Assertions

~~~java
@Test
void createsOrder() {
    var response = client.createOrder(validRequest());

    assertEquals(201, response.statusCode());
}
~~~

The assertion above only proves the server returned status 201. It does not verify the order was persisted accurately or that an event was published.

~~~java
@Test
void createsOrderWithExpectedAmountAndPublishesConfirmation() {
    var request = orderRequest("customer-42", "SKU-100", 2, 150000);

    var response = client.createOrder(request);

    assertEquals(201, response.statusCode());
    assertEquals(300000, response.body().totalAmount());
    assertEquals("CONFIRMED", response.body().status());

    var stored = orderRepository.findById(response.body().id());
    assertTrue(stored.isPresent());
    assertEquals(300000, stored.get().totalAmount());

    assertThat(eventProbe.awaitOrderConfirmed(response.body().id()))
        .isPresent();
}
~~~

Illustrative examples must be tailored to the actual contract. If an event is not part of the scenario's requirement, do not add that assertion merely to lengthen the test.

## 6. Reviewing Test Data, Fixtures, and Seeds

Test data must represent the exact conditions under test without creating unintended dependencies.

### 6.1. Data Must Have Provenance

Record fixture ID/version, seed, generator version, schema revision, and namespace. Reviewers need to know where data came from and how it can be reproduced.

### 6.2. Avoid Implicit Data

Helpers like `createDefaultUser()` can hide roles, tenants, statuses, or permissions. For critical preconditions, pass explicit parameters or use builders whose names convey intent.

### 6.3. Do Not Share Mutable Fixtures

Tests should not mutate an object or record used by other tests. Create isolated data per test/run/attempt or use immutable fixtures.

### 6.4. Safe Cleanup

Cleanup must delete only resources created by the test. Avoid broad deletions by shared status or tenant. Verify cleanup executes even if assertions throw exceptions.

### 6.5. Boundaries and Unusual Data

Review null, empty, duplicate, max length, timezone, encoding, precision, and complex relational data when relevant to requirements.

### 6.6. Synthetic Data and Privacy

Never place real credentials, tokens, cookies, or personal data in fixtures or reports. Use synthetic or approved redacted data.

## 7. Reviewing Mocks, Stubs, and Test Doubles

Test doubles isolate dependencies, yet can also drift tests away from real behavior.

### 7.1. Mocks Must Reflect Contracts

Check whether mock responses, schemas, and error semantics match current contracts. Stale mocks can let unit tests pass while integration tests fail.

### 7.2. Do Not Mock the Logic Under Test

If a test verifies a client's retry policy, mocking the external dependency makes sense; mocking the retry handler itself destroys the test's value.

### 7.3. Avoid Over-Mocking

Mocking every collaborator can reduce a test to verifying assumed calls rather than real behavior. Keep the integration boundaries needed for the test's objective.

### 7.4. Check Interaction Verification

Verify interactions only when call counts, order, or side effects are part of the contract. Do not lock tests to meaningless internal call sequences.

### 7.5. Supplementary Contract Tests

When mocks change, consider contract/provider verification to ensure mocks do not invent an interface diverging from the provider.

## 8. Reviewing Determinism and Reproducibility

Equivalent code, inputs, and conditions should yield consistent results. Otherwise, tests erode CI trust.

### 8.1. Randomness

If a test uses random data, record the seed and generator version. Do not rely on global random state that shifts with execution order. On failure, save minimal inputs needed to reproduce.

### 8.2. Time

Use controllable clocks for time-dependent logic. Avoid direct system clock calls scattered everywhere, which make tests sensitive to execution time, timezones, or daylight-saving transitions.

### 8.3. Network and Dependencies

Integration tests need explicit readiness checks, deadlines, and failure handling. Never use infinite retries or disable TLS verification to make tests pass.

### 8.4. Fixed Sleeps

Fixed sleeps often mask races and slow suites down. Prefer waiting on observable conditions with a deadline. Reviewers should ask which condition is awaited and what happens when the deadline expires.

### 8.5. Nondeterministic Ordering

If an API does not guarantee order, tests should compare by key or set. If ordering is a requirement, assertions must check the exact ordering contract.

### 8.6. Failure Reproducibility

Failures must capture commit, environment, seed, fixture, attempt, and correlation ID. Reviewers should check whether the PR retains enough context for triage when CI fails.

## 9. Reviewing Isolation and Parallel Execution

A test may pass alone yet fail in a suite due to shared state or resource contention.

### 9.1. Shared State

Inspect static fields, singletons, `ThreadLocal`, system properties, environment variables, timezones, working directories, and shared database namespaces.

### 9.2. Test Order Dependencies

Tests must establish their own preconditions. If test B passes only after test A, setup or cleanup is missing. Running in reverse order or standalone helps uncover this.

### 9.3. Parallel Safety

Verify tests use unique identifiers, namespaces, and resource ownership. Do not share accounts, file paths, queues, or records if tests can write concurrently.

### 9.4. Locks and Exclusive Resources

If a test needs exclusive access, locks must have clear scope and timeouts. Never use a global lock to paper over unsafe shared state in test design.

### 9.5. Worker/Thread Lifecycle

In JUnit or runners that reuse threads, check that `ThreadLocal` and contexts are cleared in `finally`/teardown. Never assume every test receives a fresh thread.

### 9.6. Practical Verification

For isolation changes, run tests standalone, within the suite, in varied orders, and in parallel at representative concurrency. A single sequential pass does not prove parallel safety.

## 10. Reviewing Timeouts, Retries, and Asynchronous Assertions

Timeout/retry changes can heavily impact both stability and failure signals.

### 10.1. Contract-Based Timeouts

Timeouts should reflect SLAs or defined workflow bounds. When increasing a timeout, the PR should cite evidence showing valid behavior requires more time. Never use large timeouts to mask performance regressions.

### 10.2. Bounded Retries

Retries need limits on attempts, backoff, and total duration. Retry only errors classified as retryable. Never retry wrong assertions or deterministic validation errors.

### 10.3. Preserving the First Attempt

If a retry passes, reports must retain the first-attempt failure and show `PASSED_AFTER_RETRY` or equivalent. Never overwrite initial failures with a clean pass.

### 10.4. Asynchronous Conditions

Observers/listeners should register before the action that emits events. Await by correlation ID or business key with a deadline to avoid catching events from other tests.

### 10.5. Idempotency and Side Effects

Retrying a request can produce duplicate side effects if an operation is not idempotent. Tests must verify duplicate handling when that is part of the contract.

## 11. Reviewing Structure and Maintainability

Test code must also be readable, easy to modify, and low-cost to maintain.

### 11.1. Behavior-Expressive Test Names

Names should convey condition and outcome, such as `appliesDiscountForEligibleCustomer` or `rejectsExpiredToken`. Avoid `test1`, `shouldWork`, or naming tests after internal methods.

### 11.2. Intent-Revealing Helpers

Helpers should reduce duplication without hiding preconditions. Overly generic helpers full of boolean flags are harder to read than focused builders.

### 11.3. Avoid Premature Abstraction

Do not build a new test framework for one-off use. Abstractions should address observed duplication or complexity and have an owner.

### 11.4. Separate Test Data from Assertions

Fixture builders can construct inputs, while critical expectations should appear explicitly in the test or named constants with provenance. Never let a helper compute both actual and expected using the same logic.

### 11.5. Comments Explaining Why

Comments should explain why a special condition, dependency constraint, or historical bug workaround exists. Do not restate what the code already clearly expresses.

### 11.6. Keep Tests Independent of Implementation Details

Favor public behavior, contracts, and observable state. Tests should not fail merely from renaming a private method or rearranging internal helpers.

## 12. Reviewing Test Architecture and Appropriate Testing Layers

Not every behavior belongs in an end-to-end test. Reviewers should verify tests sit at the right layer.

| Layer | Scope | Best Suited to Test |
|---|---|---|
| Unit | One function/class with isolated dependencies | Business rules, boundaries, branching. |
| Component | One component with nearby dependencies | Wiring, persistence adapters, service behavior. |
| Contract | Provider/consumer boundaries | Requests/responses, schemas, and semantics. |
| Integration | Multiple real components | Databases, brokers, networks, and cross-service workflows. |
| End-to-end | Complete user or business flow | Critical journeys and cross-system behavior. |

### 12.1. Place Tests at the Fastest Reliable Layer

Pure business rules belong in unit tests. No browser or database is needed for an isolated calculation. Conversely, unit tests cannot replace contract verification when behavior depends on wire formats.

### 12.2. Avoid E2E-Only Coverage

E2E tests are valuable yet slow and hard to diagnose. A bug in a business rule should have unit/component tests that pinpoint the root cause.

### 12.3. Avoid Unit-Only Coverage

Unit tests do not prove service wiring, serialization, database transactions, or event delivery work together. Add tests at necessary boundaries.

### 12.4. The Test Pyramid Is Guidance, Not a Quota

Do not enforce rigid unit/integration/E2E ratios across all modules. Choose layers based on risk, architecture, and observability of behavior.

## 13. Reviewing Coverage and Regression Detection Capability

Coverage identifies executed code regions but does not prove assertions are strong enough.

### 13.1. Coverage Changes

If a PR adds new behavior, check that tests exercise the new branches and assert corresponding outcomes. If coverage drops, explain whether removed paths remain protected at another layer.

### 13.2. Assertion Coverage

Executing a line of code does not mean its output was verified. Check whether assertions cover key invariants and failure modes.

### 13.3. Mutation Testing

Mutation testing introduces small code changes to see if tests catch them. If a mutation corrupts a business rule yet tests still pass, assertions may be weak or test data may miss that branch.

Mutation score is a supporting signal, not a standalone target. Some mutations may not affect behavior or may be unobservable in appropriate tests.

### 13.4. Regression Linkage

When adding a test for a bug fix, link the defect ID, reproduction, and protected invariant. Reviewers should verify the new test fails before the fix when possible and passes after the fix.

### 13.5. Do Not Chase Test Counts

Adding duplicate tests does not necessarily increase defect detection. Prioritize tests with independent assertions, clear boundaries, and helpful failure messages.

## 14. Reviewing Failure Diagnostics and Evidence

Tests must help investigators understand what happened when CI fails.

### 14.1. Failure Messages

Messages should show expected/actual values and identifying data. Avoid dumping huge objects or entire responses when a single field suffices.

### 14.2. Logs and Correlation

In distributed tests, preserve run ID, test ID, attempt ID, worker, trace/correlation ID, and operation ID. These tie test reports to service logs.

### 14.3. Screenshots, Videos, and Traces

Collect artifacts suited to the failure type. UI failures may need screenshots/DOM/network logs; API failures need redacted requests/responses; event tests need message IDs and consumer traces.

### 14.4. Artifacts Must Be Stored Durably

Do not leave files only inside temporary runner workspaces. Upload and verify artifacts with appropriate manifests and retention.

### 14.5. Prevent Diagnostics from Leaking Data

Logs and screenshots may contain tokens, cookies, PII, or internal data. Review redaction and access permissions before storing artifacts.

## 15. Reviewing Test Security and Permissions

Test code can access sensitive data, secrets, and environments. Test changes also need permission and data checks.

### 15.1. Secret Handling

Never hardcode passwords, API keys, tokens, or private keys. Use managed secret injection and never print values into reports.

### 15.2. Least Privilege

Test accounts should have only the permissions required by the scenario. Do not use admin accounts for every test unless required.

### 15.3. Data Privacy

Use synthetic/masked data and inspect artifacts before upload. Never store raw production payloads unless explicitly permitted by policy.

### 15.4. Test Environment Boundaries

Ensure tests cannot mistakenly call production endpoints, send real emails, create real transactions, or delete data outside their namespace. External dependencies should be sandboxed or stubbed under control.

### 15.5. Security Tests Must Not Be Silently Dropped from Gates

Tag, skip, or quarantine changes on security tests require appropriate review and approval. Any resulting coverage gap must be documented.

## 16. Reviewing Test Suite Performance and Cost

Tests should run fast enough for timely feedback without sacrificing critical assertions for speed.

### 16.1. Execution Time

Check before/after durations, dependency call counts, and allocated resources. One new test can noticeably lengthen the whole suite.

### 16.2. Timeout and Retry Budgets

Total runtime grows with retry attempts. Check worst-case duration, not just average duration.

### 16.3. Resource Cleanup

Ensure browsers, containers, threads, connections, files, and queue subscriptions are released. Cumulative leaks can fail tests near the end of a suite.

### 16.4. Parallelism

Do not raise concurrency solely to cut runtime if dependencies lack capacity. Monitor contention and data isolation.

### 16.5. Caching and Test Result Reuse

Caches must be keyed by source, dependencies, test data, config, and targets. Never reuse stale results when factors affecting the test have changed.

### 16.6. Diagnostic Overhead

Recording video and traces for every test can consume significant storage. Capture selectively by failure or risk policy while retaining minimum necessary evidence.

## 17. Pull Request Review Process for Tests

A consistent workflow prevents reviewers from overlooking critical layers.

### 17.1. PR Author Provides

- Change objective and requirement/defect links.
- Test IDs added, modified, deleted, or transitioned in status.
- Expected results and their sources.
- Changes to test data/fixtures/mocks.
- Suites and execution targets run.
- Before/after results when changes have broad impact.
- Risks, limitations, and evidence.

### 17.2. Reviewer Checks in Order

1. Understand behavior and change scope.
2. Check traceability and expected sources.
3. Read test logic, setup, and assertions.
4. Check data, fixtures, mocks, and cleanup.
5. Assess determinism, isolation, and concurrency.
6. Check suite membership, tags, and CI configuration.
7. Inspect execution evidence and failure diagnostics.
8. Evaluate security, performance, and maintainability.
9. Confirm regression impact and required approvals.

### 17.3. Distinguishing Blocking Comments from Suggestions

Blocking comments highlight risks to correctness, coverage, security, or reliability. Suggestions improve naming, style, or readability without necessarily blocking merge.

Reviewers should state the exact fix condition and expected evidence to resolve a comment.

### 17.4. Re-Review After Updates

After the author makes edits, reviewers inspect the new diff and re-run affected checks. Do not rely solely on a "fixed" reply if the change can affect gates.

### 17.5. Approval by Ownership

Test or domain owners confirm expectations; test platform owners review runners/frameworks/CI; security owners participate when security coverage changes. Not every PR needs every role, yet approvals must match risk.

## 18. Quality Gates for Test Changes in CI/CD

CI provides automated evidence for review, though it does not replace reading diffs and verifying intent.

### 18.1. Static Checks

- Compile and lint test source.
- Check formatting and dependencies.
- Detect disabled tests or invalid tags.
- Check for duplicate test IDs or missing requirement links when policy requires.
- Scan fixtures for secrets and sensitive data.

### 18.2. Test Discovery

Compare expected inventory against discovered inventory. New tests must be discovered; missing tests require reasons. Discovery failures should mark the run `BLOCKED`/`INCOMPLETE`.

### 18.3. Targeted Execution

Run added/modified tests plus tests sharing modified fixtures/helpers. Expand suite scope appropriately when frameworks or lifecycles change.

### 18.4. Regression Execution

Run component, contract, integration, or full regression based on impact/risk. Do not treat a passing unit test as proof across all layers.

### 18.5. Stability Checks

For changes touching timing, parallelism, or shared state, run repeatedly across representative workers/concurrency. Retain first-attempt outcomes and attempt history.

### 18.6. Quality Gate Decision

Gates must evaluate test results, mandatory suite completion, missing results, environment health, artifact completeness, and policy. Skipped or `NOT_RUN` tests must never count as passing.

## 19. Example Review of a Test Change

Suppose a PR adds a test for order creation and updates the customer fixture.

### 19.1. Initial Diff

~~~java
@Test
void createOrder() {
    var customer = fixture.customer();
    var order = service.create(customer, 2);

    assertNotNull(order);
}
~~~

The reviewer notices the test does not clarify what permissions the customer has, what quantity means, what expected amount applies, or which side effects must exist. If the service returns an empty object, the test still passes.

### 19.2. Review Questions

- Which requirement specifies order creation?
- What status and permissions does the customer fixture have?
- Does quantity `2` create exactly two lines/units?
- Which business rule supplies the expected amount?
- Is the order persisted?
- Are there mandatory events or audit entries?
- Is the test independent of other fixtures?
- Do failures log order ID and run ID?

### 19.3. Clearer Test Version

~~~java
@Test
void createsOrderForActiveCustomerAndPersistsExpectedQuantity() {
    var customer = fixture.activeCustomer("customer-test-42");
    var request = new CreateOrderRequest("SKU-100", 2);

    var order = service.create(customer.id(), request);

    assertEquals(customer.id(), order.customerId());
    assertEquals("SKU-100", order.lines().get(0).sku());
    assertEquals(2, order.lines().get(0).quantity());

    var stored = orderRepository.findById(order.id());
    assertTrue(stored.isPresent());
    assertEquals(2, stored.get().lines().get(0).quantity());
}
~~~

This remains an illustrative example. Reviewers must check actual business rules—such as total amount, initial status, and events—when they belong to the requirement.

### 19.4. Verifying Failure Before Fix

When feasible, run the test against an intentionally broken implementation (wrong quantity or skipped persistence) to confirm assertions fail. Mutation/fault injection can prove the test catches the defect it claims to guard.

### 19.5. Post-Review Verification

Run targeted tests, related suites, and verify discovery. Record run ID, commit, environment, and artifacts. Approve only when intent, assertions, isolation, and evidence align.

## 20. Reviewer Checklist and Approval Decision

### 20.1. Content and Traceability

- [ ] PR states objective and scope of change.
- [ ] Tests link to requirements, defects, or contracts.
- [ ] Expected results come from authoritative sources.
- [ ] Test titles and descriptions express behavior.
- [ ] Deleted/retired tests have rationale and history.

### 20.2. Logic and Assertions

- [ ] Preconditions are established explicitly.
- [ ] Assertions verify meaningful behavior.
- [ ] Assertions can fail when behavior is wrong.
- [ ] Expectations are computed independently of implementation.
- [ ] Negative/boundary/side-effect cases are considered.
- [ ] Failure messages are helpful.

### 20.3. Data, Isolation, and Determinism

- [ ] Fixtures/seeds/versions are managed.
- [ ] No unintended shared mutable state exists.
- [ ] Cleanup is safe even when tests fail.
- [ ] Randomness/time/network are controllable.
- [ ] Parallel execution causes no collisions.
- [ ] Timeouts/retries have limits and rationale.

### 20.4. Maintainability and Security

- [ ] Test/helper names are clear.
- [ ] No unnecessary abstractions exist.
- [ ] Mocks align with contracts.
- [ ] Secrets/PII are protected.
- [ ] Tests cannot affect production accidentally.
- [ ] Resources are released.

### 20.5. CI and Release Impact

- [ ] Test discovery and inventory are verified.
- [ ] Suite membership/tags/filters are not altered unintentionally.
- [ ] Appropriate targeted and regression suites have run.
- [ ] First-attempt and retry histories are preserved.
- [ ] Artifacts/evidence are accessible.
- [ ] Mandatory tests are not disabled/skipped outside policy.
- [ ] Approvals match owner and risk level.

### 20.6. Decision Matrix

| Situation | Decision |
|---|---|
| Expectations lack a source or contradict requirements | Request changes; require oracle confirmation. |
| Assertions cannot detect wrong behavior | Request changes; add assertions or counterexamples. |
| Test depends on order/shared state and causes flakiness | Request changes or require quarantine with owner and expiration per policy. |
| Test removed from gate without replacement/approval | Block merge. |
| Fixture contains secrets or unauthorized personal data | Block merge and remediate data. |
| Test has clear intent, strong assertions, stability, and full CI evidence | Can approve. |
| Only style suggestions with no material impact on correctness/maintainability | Can approve with suggestions. |

## Conclusion

Reviewing test changes like production code changes means examining purpose, correctness, bug-detection capability, stability, security, and maintenance cost. Reviewers must verify requirement traceability, expected sources, assertion strength, fixtures, mocks, isolation, timeouts/retries, test discovery, and release gate impact.

CI supplies execution evidence and automated checks, while human review confirms tests protect the intended behavior. When test PRs have clear descriptions, independent assertions, deterministic data, traceable evidence, and controlled membership changes, the test suite maintains its reliability as a vital part of the product.
