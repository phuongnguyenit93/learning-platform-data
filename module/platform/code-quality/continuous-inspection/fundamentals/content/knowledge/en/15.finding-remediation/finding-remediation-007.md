# Adding Tests When an Issue Can Reappear

Once a bug has been detected and fixed, closing the finding is not enough to guarantee the issue will not return. A later change can accidentally reintroduce the faulty condition, a rarely used branch can be overlooked, or a dependent component can alter behavior. When an issue can reappear, the team should add automated tests to capture the failure condition and confirm intended behavior across future changes.

Regression testing turns a lesson from a finding into a repeatable check. A good test reproduces the situation that caused the bug, fails when the bug is present, and passes when properly fixed. It verifies the contract or behavior that users and callers depend on, rather than merely asserting the current internal implementation.

Not every finding requires adding a separate test. Teams must evaluate recurrence likelihood, impact severity, stability of the condition, and the appropriate test layer. A small unit test can guard a boundary condition; a bug spanning multiple collaborating services may require an integration or contract test. The goal is sufficiently strong evidence with reasonable execution and maintenance cost.

## 1. When Can an Issue Reappear?

An issue risks recurring when its root cause can be reintroduced by code, data, configuration, or environmental changes. Common signals include:

- **Repeatable failure conditions:** empty inputs, boundary values, unusual states, or specific event sequences can occur again.
- **Volatile business rules:** pricing logic, access control, transaction limits, or state transitions may be edited in later PRs.
- **Multiple implementations of one rule:** one copy was fixed, while another copy may still retain the bug.
- **Changing dependencies or contracts:** APIs, database schemas, message formats, or library versions can bring the bug condition back.
- **Regression history:** the same class of bug has appeared multiple times or after similar refactors.
- **Missing test coverage on critical branches:** the finding sits on a rarely executed path or existing tests only check happy paths.
- **Wide blast radius:** a function or module used by many business flows means later edits can easily break other callers.

Recurrence risk does not depend solely on how many times a bug has happened. A severe bug that has happened only once still warrants a test if its trigger condition is easy to recreate. Conversely, an alert caused only by an unstable environment and not reproducible in product behavior may need other controls, such as monitoring or configuration validation.

### Distinguishing Recurring Defects from Regressions

- **Recurring defect:** the same root cause or bug pattern appears repeatedly, whether in the same or different locations.
- **Regression:** previously working behavior is broken by a new change.
- **Reappearing finding:** a scanner detects a rule or similar issue again; you must verify whether it is the same bug, a new bug, or a fingerprint change.

These three cases are related but distinct. A regression test is typically written to prevent a known wrong behavior from returning. For recurring defects across multiple modules, tests at each boundary or a shared test for the common rule may be needed.

## 2. Evaluating Whether to Add a Test

Before writing a test, identify what kind of bug it can prevent and what evidence will prove the test has value.

| Situation | Recurrence likelihood | Suitable testing direction |
|---|---|---|
| Bug from a boundary condition in a calculation function | High if similar inputs can occur | Unit tests for boundary values and error cases |
| Incorrect access control on an endpoint | High if endpoints or policies change often | Integration/API tests through authentication and authorization layers |
| Two services interpret a message contract differently | Can return when either side changes schema | Contract tests between producer and consumer |
| Bug occurs only under concurrent requests | Can reappear under load or specific ordering | Concurrency tests, integration tests, or deterministic synchronization tests |
| New dependency alters library behavior | Can occur on version or config upgrades | Integration/compatibility tests at the library boundary |
| Bug from misconfigured deployment | Can return when provisioning new environments | Configuration validation, deployment tests, or smoke tests |
| Style warning with no behavioral impact | Does not necessarily need a dedicated runtime test | Automated rules/linters/formatters are usually better |

Consider four questions:

1. Can the failure condition recur in normal operation or future changes?
2. If the bug returns, what is the consequence for data, security, service, or users?
3. Can that condition be reproduced reliably in a test?
4. Which test layer catches the bug with the lowest cost and fragility?

If risk is high but hard to reproduce with automated tests, do not ignore the issue. Combine tests at feasible boundaries with monitoring, alerts, configuration validation, or operational procedures.

## 3. Starting from Reproduction and Root Cause

A reliable regression test usually begins with a small reproduction. Before fixing the bug, record the inputs, system state, actions, or event sequence that make the failure occur.

Investigation workflow:

1. **Confirm the finding:** check commits, rules, logs, stack traces, reports, or user reports.
2. **Collect conditions:** capture inputs, pre-operation state, relevant configuration, and dependency versions.
3. **Create a reproduction:** find a way to reproduce the bug with a small test, verification script, or reproducible environment.
4. **Identify the root cause:** distinguish symptoms from the code, data, or component interaction condition actually causing the bug.
5. **Write the test before fixing if feasible:** confirm the test fails against the buggy version.
6. **Fix the cause:** update necessary logic or configuration, keeping the test as proof.
7. **Re-run tests:** confirm the test passes after the fix and related tests are unaffected.

### The Test Must Fail Before the Fix

If a new test passes on the buggy code version, it may not be testing the condition that caused the issue. When possible, run the test on the pre-fix commit or temporarily revert the fix in a verification worktree/branch. Expected results:

- Buggy version: the test fails because the wrong behavior is observed.
- Fixed version: the same test passes because intended behavior is restored.

You do not need to run tests against production or real data to prove this. Use fixtures and safe synthetic data to recreate the condition.

## 4. Choosing the Right Test Layer

Tests should sit at the lowest layer capable of fully reproducing the cause and protecting the required contract. Lower layers run faster, diagnose more easily, and depend less on the environment. However, if a bug lies in multi-component interactions, an isolated unit test may miss it.

| Test layer | Appropriate when | Example |
|---|---|---|
| Unit test | The cause lies inside a single function, class, or pure rule | Negative value corrupts fee calculation |
| Component test | Need to test a component with mocked or local dependencies | Service ignores error returned by an adapter |
| Integration test | Bug arises in interactions among service, database, queue, or framework | Transaction fails to roll back when an update fails |
| Contract test | Producer and consumer may diverge on API/message expectations | Consumer mishandles a new field or new enum value |
| End-to-end test | Bug can only be confirmed via a multi-layer user flow | User receives wrong permissions after login and role switching |
| Configuration/deployment test | Cause lies in configuration, environment variables, or deployment | Feature flag defaults to enabled mistakenly in production |

An end-to-end test proves the overall flow, yet is typically slow and hard to diagnose. When the cause is a condition inside a function, a unit test is usually the primary safeguard; add an integration test if wiring or inter-component contracts also need verification.

## 5. Writing Behavior-Focused Regression Tests

A test must describe what must hold true under the conditions that triggered the bug. A common structure is Arrange–Act–Assert:

1. **Arrange:** set up required inputs, state, and dependencies.
2. **Act:** perform the operation producing the behavior under test.
3. **Assert:** verify outcomes, side effects, or post-operation state.

Example of a fee-calculation bug when an order reaches the free-shipping threshold:

```typescript
describe("calculateShippingFee", () => {
  it("waives the fee when subtotal reaches the free-shipping threshold", () => {
    // Arrange
    const order = {
      subtotal: 100,
      isRemote: false,
    };

    // Act
    const fee = calculateShippingFee(order);

    // Assert
    expect(fee).toBe(0);
  });
});
```

Suppose the bug previously used `>` instead of `>=`. Testing at the exact threshold fails before the fix and passes after. The test does not need to know whether the function uses `if`, a lookup table, or a policy object; it protects the business contract that orders reaching the threshold get free shipping.

### Choosing Meaningful Assertions

A test that merely calls a function and asserts it does not throw may miss wrong outputs. Assertions must check what users or callers actually rely on:

- Return values.
- Data state after the operation.
- Emitted messages or events.
- Access permissions granted or denied.
- Whether side effects occurred the right number of times.
- Whether the system rolls back or stays consistent on error.

Do not over-assert internal details outside the contract. If a test couples to variable names, helper call order, or private structure, valid refactoring can break the test even while behavior remains correct.

## 6. Covering Failure Conditions and Neighboring Cases

A regression test must reproduce the failed case, yet one specific input is sometimes insufficient. Examine boundary conditions and neighboring cases to avoid fixing one example while leaving an entire class of bugs open.

Example with a free-shipping threshold of 100:

| Subtotal | Behavior to confirm |
|---:|---|
| 99.99 | Still charges fee according to policy |
| 100.00 | Fee waived if rule is greater than or equal to threshold |
| 100.01 | Fee waived |
| 0 | Handled per empty or invalid order rules |
| Negative value | Rejected or handled per input contract |
| Non-numeric / infinity | Validation must have defined behavior |

There is no need to add every conceivable combination. Pick cases that cleanly distinguish the rule—especially values immediately below, at, and immediately above thresholds, null/empty states, differing permissions, and dependency errors.

### Table-Driven Testing

When a rule has multiple inputs and deterministic outputs, parameterized tests express cases cleanly in a table:

```typescript
it.each([
  [99.99, 5],
  [100, 0],
  [100.01, 0],
])("calculates the fee for subtotal %s", (subtotal, expectedFee) => {
  expect(calculateShippingFee({ subtotal, isRemote: false })).toBe(expectedFee);
});
```

Values in this example assume free shipping at 100 or above and a domestic fee of 5. In real projects, use constants or fixtures from the agreed policy so tests do not redefine rules incorrectly.

## 7. Tests Must Catch Bugs, Not Just Execute Lines

Higher coverage does not prove a regression test has bug-catching power. A test can execute the exact line that caused a bug yet have assertions so weak it still passes when the bug returns.

For example, this test is too weak:

```typescript
it("calculates shipping", () => {
  expect(() => calculateShippingFee(order)).not.toThrow();
});
```

If the function returns 5 instead of 0, the test still passes. A stronger test asserts the exact contract output:

```typescript
it("waives shipping at the threshold", () => {
  expect(calculateShippingFee({ subtotal: 100, isRemote: false })).toBe(0);
});
```

### Checking Test Strength

You can evaluate tests by:

- Running against the buggy version to confirm the test fails.
- Introducing a small change simulating the old bug (mutation) and checking whether the test catches it.
- Checking whether assertions validate outputs or critical side effects.
- Reviewing whether the test skips error paths, boundary values, or relevant state.
- Verifying the test actually runs in required CI rather than only locally.

Mutation testing alters operators, return values, or conditions to simulate faults. If a mutation matching the old bug survives (tests still pass), the test suite may not protect the required behavior. Mutation score is not an absolute goal; select relevant mutations and avoid optimizing metrics mechanically.

## 8. When Bugs Recur in Component Interactions

A bug may not live in an isolated function, instead arising from call order, transactions, retries, or messages between services. In those cases, tests must reproduce interactions at the appropriate boundary.

### Example: Duplicate Webhook Delivery

A payment provider may resend the same webhook when no acknowledgment is received. If the system processes every delivery as a new transaction, an order could be recorded as paid twice.

The test must verify idempotency:

```typescript
it("does not apply the same payment event twice", async () => {
  const event = paymentEvent({ id: "evt-123", orderId: "order-9" });

  await paymentWebhookHandler(event);
  await paymentWebhookHandler(event);

  expect(await paymentRepository.countSuccessfulPayments("order-9")).toBe(1);
});
```

This test requires a test database or a sufficiently realistic adapter to confirm idempotency constraints. If you merely mock the repository and assert a function was called once, the test can miss race conditions or unique constraints in the persistence layer.

### Example: Rollback When One Step Fails

If updating an account succeeds while writing the ledger fails, the system may leave inconsistent state. Integration tests should simulate a failure in the second step and confirm transaction rollback or compensating actions execute properly.

For concurrency bugs, avoid arbitrary `sleep` calls hoping to trigger a race condition. Use barriers, latches, controllable schedulers, or test-framework synchronization primitives for deterministic execution ordering. Tests must repeat reliably in CI.

## 9. Testing for Dependency, Configuration, and Environment Bugs

Not every regression comes from source code. Dependency upgrades can alter timeouts, serialization, or error handling. Environment configuration can toggle a feature flag incorrectly. These cases need tests at boundaries where changes are observable.

Options include:

- **Contract tests:** confirm request/response or message formats promised by dependencies.
- **Compatibility tests:** verify critical behavior when upgrading dependencies or runtimes.
- **Configuration validation:** verify environment variables, secret references, feature flags, and required settings.
- **Smoke tests:** confirm the service starts and critical flows work in a deployed environment.
- **Consumer-driven contracts:** protect consumer assumptions about provider APIs.

Tests should not rely on flaky external services when sandboxes or contract fixtures can substitute. Still, mocks must not redefine contracts on their own. When real interaction must be verified, keep at least one integration test or appropriate environment check.

## 10. Keeping Regression Tests Stable and Maintainable

Regression tests help only if the team trusts their results. Flaky tests (passing sometimes and failing other times) erode confidence and cause developers to ignore CI warnings.

Principles:

- Use small, clear fixture data independent of production data.
- Control time, timezones, random seeds, and clocks whenever they affect behavior.
- Clean up state between tests; avoid execution-order dependencies.
- Avoid network calls or shared services unless the test targets that integration.
- Use specific assertions without coupling to non-contract implementation details.
- Never mask flaky tests with retries before investigating root causes.
- Capture logs, seeds, and reproduction data on test failures.
- Keep execution speed aligned with the test layer and pipeline purpose.

### Safe Test Data

Do not copy personal data, tokens, secrets, or real payment details into fixtures. Generate structurally equivalent synthetic data and mask sensitive fields if deriving cases from an incident. Tests must be repeatable without affecting customers or external systems.

## 11. Integrating Regression Tests into Continuous Inspection and CI

After adding tests, ensure they actually run in the change-control pipeline. A test living only on a developer's machine does not protect subsequent commits or PRs.

A pipeline can look like:

```mermaid
flowchart TD
    A[Finding confirmed] --> B[Create reproduction and regression test]
    B --> C{Test fails on buggy version?}
    C -- No --> D[Review conditions and assertions]
    D --> B
    C -- Yes --> E[Fix root cause]
    E --> F[Run targeted tests]
    F --> G[Run relevant unit / integration suites]
    G --> H[Static analysis and coverage report]
    H --> I[Quality Gate evaluates commit/PR]
    I --> J{All conditions met?}
    J -- No --> K[Investigate and fix]
    K --> F
    J -- Yes --> L[Review and merge per policy]
    L --> M[Monitor finding and regressions post-integration]
```

### Running Tests by Tier in the Pipeline

- **Local/commit:** run fast targeted tests for quick feedback.
- **Pull request:** run unit, component, and relevant integration tests; generate coverage reports; run profile-based scanners.
- **Main branch:** run broader suites, contract tests, and mandatory checks.
- **Pre-release or post-deploy:** run smoke tests and behavioral checks in the target environment.

Not every test needs to run on every commit. Balance feedback speed with risk level. However, regression tests for severe bugs must reside in an appropriate mandatory suite, with an owner, and never be skipped silently.

### Linking Tests to Findings

In the ticket or finding record, record:

- Related Finding ID and rule ID.
- Commit or release that contained the bug.
- Reproduction conditions.
- Name of the test or suite guarding the behavior.
- Test layer and CI job executing it.
- Evidence that the test failed before the fix and passed after, if available.
- Link to the confirming CI run or report.

This link shows future investigators why the test exists and which behavior it protects.

## 12. Connecting Regression Tests to Coverage and Quality Gates

Regression tests may raise coverage, yet their main purpose is protecting previously broken behavior. Do not add tests merely to increase coverage percentages if assertions fail to test the root cause.

When evaluating results:

- Confirm the test executes the relevant lines/branches.
- Confirm assertions catch the faulty behavior.
- Check that the test is included in a mandatory suite.
- Inspect new-code coverage and whole-project scope separately.
- Verify the scanner confirmed the finding fixed on the new commit.
- Verify the Quality Gate has complete criteria and reports to evaluate.

A Quality Gate can enforce minimum coverage or zero critical new issues, yet metrics alone cannot tell whether a test truly verifies the bug. Code review and test design must still judge assertion quality. When reports are missing, status should be unknown/not evaluated or handled per policy—never treated as passing.

## 13. When Automated Tests Are Not the Only Measure

Some issues are difficult or impossible to reproduce reliably in standard tests:

- Bugs triggered only by external infrastructure or rare network incidents.
- Bugs dependent on production load, large real datasets, or long runtimes.
- Incidents caused by operational actions or environment configuration.
- Behavior tied to a provider lacking an equivalent sandbox.
- Bugs occurring only on specialized hardware or operating systems.

In these cases, still capture the lesson and add appropriate safeguards:

- Tests simulating conditions at controllable boundaries.
- Configuration validation or pre-deployment checks.
- Monitoring, metrics, and alerts for early detection.
- Scheduled chaos/resilience tests or load tests.
- Runbooks and operational verification steps.
- Contract tests or compatibility suites when dependencies change.

Do not build an unrealistic mock test and claim the risk is eliminated. Document clearly which parts are covered by automated tests and which require observability or operational controls.

## 14. End-to-End Example: Access Control Bug Returning

An endpoint lets users view order details. A finding is confirmed because the handler checks whether the user is logged in, not whether they own the order. After fixing, the team judges recurrence risk high because multiple endpoints share the query pattern and past code reviews missed the ownership check.

The team takes these steps:

1. Build fixtures with two users and two orders with different owners.
2. Write an API integration test: user A can view A's order.
3. Write a negative test: user A cannot view B's order and receives the expected status per API contract.
4. Run tests on the buggy version to confirm the negative test fails.
5. Fix ownership enforcement at the appropriate authorization/service layer.
6. Re-run the tests, related suites, and the scanner.
7. Audit similar endpoints; if sharing one rule, consider shared tests at the policy boundary.
8. Link the tests to the finding and place the suite into required CI checks.

Tests must verify access outcomes and ensure no order data leaks, not just check that the endpoint returns some status code. Test data is synthetic; never use real customer records.

Later, if a new endpoint is added without applying the ownership policy, policy-layer regression tests or integration tests can catch the defect. If the architecture lacks a shared policy, add corresponding tests at individual boundaries rather than assuming one test covers every endpoint.

## 15. Common Mistakes When Adding Regression Tests

1. **Writing tests after fixing without confirming failure before fixing:** the test may not reproduce the root cause.
2. **Checking only that code was called:** tests fail to assert outcomes or key side effects.
3. **Coupling tests too tightly to implementation:** valid refactoring breaks tests even though behavior is unchanged.
4. **Choosing the wrong layer:** unit tests cannot catch wiring or transaction bugs across components.
5. **Testing only the single failure case:** overlooks boundary values and neighboring conditions.
6. **Using mocks in place of real contracts:** tests validate mock assumptions without testing integration.
7. **Flaky tests:** depend on time, order, randomness, or external services.
8. **Leaving tests out of CI:** tests exist locally but never run when code changes.
9. **Increasing coverage without increasing bug-detection power:** optimizes metrics instead of protecting behavior.
10. **Using sensitive production data:** introduces a new risk inside test environments.
11. **Closing findings without re-running analysis:** no evidence confirms the issue is resolved.

## 16. Pre-Closure Checklist for Findings with Regression Tests

- [ ] Finding and root cause have been confirmed.
- [ ] Failure conditions are documented with a stable reproduction.
- [ ] Tests verify behavior or contracts, not just implementation details.
- [ ] Tests failed on the buggy version or have equivalent evidence.
- [ ] Tests pass after fixing the root cause.
- [ ] Key boundary values and neighboring branches are covered.
- [ ] Tests sit at the layer matching the root cause.
- [ ] Tests are deterministic, isolated, and use safe data.
- [ ] Tests execute in appropriate CI checks with an owner.
- [ ] Coverage reports and Quality Gate are evaluated on the exact commit.
- [ ] Finding is linked to tests, CI run, and post-fix evidence.
- [ ] Monitoring or operational controls supplement gaps where tests cannot fully cover risk.

## 17. Practice Principles

- Prioritize regression tests when failure conditions can recur and consequences are significant.
- Start from reproduction and root cause rather than writing tests solely from symptom descriptions.
- When possible, prove the test fails before the fix and passes afterward.
- Choose the lowest test layer that adequately protects the target behavior.
- Assert outcomes, permissions, states, or side effects meaningful to callers.
- Cover the failure condition alongside related boundary values and branches.
- Keep tests deterministic, independent, appropriately fast, and data-safe.
- Wire regression tests into CI and link them to the source finding.
- Treat coverage as a signal; assess assertion quality and fault-detection strength separately.
- Pair automated tests with monitoring, validation, and runbooks when risks cannot be fully reproduced.

When an issue can reappear, regression tests preserve the failure condition and turn a lesson into a repeatable check. A test delivers value when it catches faulty behavior, confirms intended behavior after fixing, and runs in a CI workflow the team trusts. Combining right-layered tests with findings, coverage reports, and Quality Gates lowers recurrence risk without turning coverage into a box-ticking exercise.
