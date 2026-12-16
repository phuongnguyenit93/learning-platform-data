# Adding defect reproduction tests to the appropriate test suite

Once a defect is confirmed, fixing the code completes only part of the job. Without adding a test that can reproduce the buggy behavior, the bug can return in future changes undetected by the pipeline. A regression test for a defect must accurately describe the conditions that caused the error, verify the behavior the product commits to, and be placed in the right test suite so it continues running in subsequent builds.

A good defect reproduction test must prove two things: it fails on the buggy version due to the exact behavior needing repair, and it passes after the fix is applied. The test needs to preserve the essential conditions of the defect while remaining sufficiently stable, independent, and understandable. If a test only passes because mocks bypass the buggy part, or fails because the environment is not ready, it fails to protect the previously broken behavior.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, adding defect reproduction tests helps verify defect fixes and preserve them within regression suites. This lesson covers how to turn defect evidence into tests, select the right test layer and suite, design assertions, confirm red-green execution, integrate into CI, and maintain tests over time.

## 1. Why add tests for fixed defects?

A fixed defect can resurface when:

- Related code is refactored or optimized.
- A dependency or library is upgraded.
- Schemas, API contracts, or configurations change.
- A conditional branch is missed while adding a new feature.
- Test fixtures or data change in a way that re-exposes the error path.
- Another component alters processing order or concurrency.

If only verified manually once after the fix, that evidence does not automatically protect future builds. Regression tests turn defect-triggering conditions into repeatable checks inside the test suite.

New tests also serve as executable documentation of previously broken behavior. The test name, data, and assertions explain what must remain true, helping developers understand why a code branch or invariant must be preserved.

## 2. Start from defect evidence

Do not write tests based solely on ticket titles like "retry failed" or "API unstable." First, gather enough information to describe the defect accurately:

- Defect ID and related component/feature.
- Original test case or scenario that discovered the bug.
- Build, commit SHA, configuration, and environment.
- Preconditions and input data.
- Reproduction steps in exact order.
- Expected result per requirement or contract.
- Observed actual result.
- Reproduction frequency and influencing conditions.
- Logs, traces, screenshots, request IDs, and artifacts.
- Workarounds or temporary mitigations if any.

Separate observed facts from root-cause hypotheses. For example, "retry request creates two order records" is an observable behavior; "due to transaction race between two workers" may be a hypothesis requiring investigation. Tests should protect confirmed business behavior unless the defect specifically concerns a technical contract.

## 3. Rewrite the defect into testable behavior

A defect report typically narrates an incident. A test case needs to convert it into conditions, actions, and automatically verifiable outcomes.

A useful structure is:

1. **Given:** initial state and required data.
2. **When:** the action or sequence of actions that triggers the defect.
3. **Then:** the correct outcome the system must guarantee.

Example:

- Given: a valid order creation request with idempotency key K.
- When: the client resends the same request with the same key K after failing to receive the first response.
- Then: the system returns the same order identity and creates only one order along with its corresponding side effects.

This structure keeps the focus on behavior. It also clarifies which conditions the test must create for the bug to appear and which assertions prove the defect is resolved.

## 4. Verify the test can reproduce the bug before fixing

Before using the test as a regression guard, run it on the defective revision if possible. The test must fail on the assertion related to the bug, not due to setup, timeouts, missing data, or runner errors.

Red-green workflow:

1. Create the test from defect evidence.
2. Run the test in isolation on the buggy revision.
3. Confirm the test fails on the expected assertion or invariant.
4. Save reports and artifacts from the reproduction run.
5. Apply the fix.
6. Re-run the test and confirm it passes.
7. Run related tests to detect side effects.

If the old revision cannot be checked out, use a reproduction environment or saved fixtures. Clearly document the reproduction method and confidence level. Do not claim the test proved the defect if it has never failed on the buggy behavior and lacks equivalent evidence.

## 5. Distinguishing true failures from test setup failures

A test failing on the old revision is not enough to prove it caught the defect. Examine the failure signature.

Meaningful failures typically are:

- Assertions on order ID, state, count, or response not satisfied.
- Data invariants violated.
- An event/side effect appearing multiple times.
- API returning status/body violating the contract.
- Incorrect calculation results under the described input conditions.

Failures do not prove the defect if they stem from:

- Database or broker not ready.
- Test account does not exist.
- Fixture seeding failed.
- Port occupied by another run.
- Mock server failed to start.
- Overly short timeout or lost runner.
- Assertions relying on unguaranteed ordering.

Record the failure category and artifacts for the red run. If the test fails due to setup, fix the test harness first and re-run to confirm it genuinely catches the defect.

## 6. Choosing the right test layer

Place the test at the lowest layer that can reliably reproduce the defect, while retaining enough components to produce the bug.

| Layer | Appropriate when defect is in | Strengths | Limitations |
|---|---|---|---|
| Unit test | Algorithms, conditions, state transitions in one unit | Fast, isolated, easy root-cause identification | Does not verify wiring or real dependencies |
| Component/service test | Interactions between classes within a service | Checks logic and near-real configuration | Dependencies may still be substituted |
| Integration test | Transactions, databases, brokers, caches, or multiple modules | Verifies real interactions between components | Slower and requires environment management |
| API/contract test | Requests/responses, schemas, statuses, and inter-service contracts | Protects public interfaces | May not verify internal side effects |
| End-to-end test | Flows spanning multiple services or systems | Checks overall behavior | Slow, many dependencies, hard to diagnose |

Do not push every defect up to end-to-end tests. If the bug is in a standalone tax calculation function, a unit test is usually enough. If the bug only appears when transactions and unique constraints interact with a real database, a unit test cannot reproduce it; an integration test is needed.

## 7. Place the test in the suite that owns the behavior

Tests should live in the suite maintained by the team responsible for the related behavior:

- Business logic tests belong in unit or domain suites.
- Transaction/database tests belong in the service's integration suite.
- Contract tests belong in API/provider-consumer suites.
- Browser flow tests belong in UI/E2E suites.
- Retry, timeout, and failover tests belong in reliability or resilience suites.
- Migration tests belong in upgrade/schema compatibility suites.

Place tests by the component or capability owning the contract, not merely by whichever team fixed the code. If a defect spans multiple services, choose one primary test protecting the violated contract and add supporting tests at other layers when they verify independent risks.

Avoid creating a separate catch-all regression folder full of unstructured defect tests. Over time, such folders become hard to search, hard to selectively execute, and unclear in ownership.

## 8. Keep assertions at the public behavior level

Tests should verify outcomes that consumers or the business are entitled to rely on. Avoid locking tests to implementation details outside the contract, such as private method names, helper call order, or how many times an internal method is invoked if that is not a requirement.

For example, if the defect is creating two orders on retry, appropriate assertions might verify:

- Both responses reference the same order ID.
- Only one order record exists for the idempotency key.
- Published side effects, such as outbox events, appear only once.
- Final business state is correct.

It is unnecessary to assert that the service calls a repository method exactly twice or uses a specific class. If the implementation changes while the contract remains valid, the regression test should continue passing.

## 9. Choose minimal test data while keeping bug conditions

Test data must be sufficient to reproduce the defect while avoiding irrelevant factors.

A good fixture typically:

- Contains only fields needed for the error path.
- Has a test-specific ID or namespace.
- Includes boundary values if the defect depends on boundaries.
- Has an explicit initial state.
- Can be recreated from code or fixture versions.
- Has deterministic cleanup or rollback.
- Never uses production data or secrets.

Do not oversimplify data to the point of removing the cause. If the defect only occurs when two records share a key or when an account is in a pending state, the fixture must preserve that condition.

If original data contains sensitive information, create synthetic fixtures with the same structure and business conditions while stripping personal data.

## 10. Ensure tests are independent and deterministic

Regression tests need stable outcomes whether run alone, alongside the suite, or in parallel.

Principles:

- Do not depend on the execution order of other tests.
- Create isolated data or use test/run-scoped namespaces.
- Do not share mutable fixtures across tests without isolation mechanisms.
- Do not rely on real system time if a simulated clock can be used.
- Seed randomness and record the seed when randomness is part of the scenario.
- Wait for conditions using deadline-bounded polling instead of fixed sleeps.
- Clean up resources even when assertions fail.
- Do not rely on an uncontrolled external service if a contract fixture can be used.

If the defect is a race condition, do not remove concurrency from the test just to make it stable. Design synchronization and observable conditions to trigger the race in a controlled manner, while setting deadlines and saving diagnostics.

## 11. Example: regression test for order creation idempotency

Suppose a confirmed defect occurs when a client resends an order creation request with the same idempotency key after a timeout, and the system creates two order records and emits two events. An integration test can verify the contract and side effects.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderIdempotencyRegressionTest {

    @Test
    void retryWithSameKeyReturnsOriginalOrderAndCreatesOneSideEffect() {
        String idempotencyKey = UUID.randomUUID().toString();
        CreateOrderRequest request = OrderFixtures.validRequest();

        OrderResponse first =
            orderApi.createOrder(request, idempotencyKey);

        OrderResponse retry =
            orderApi.createOrder(request, idempotencyKey);

        assertAll(
            () -> assertEquals(first.orderId(), retry.orderId()),
            () -> assertEquals(
                1L,
                orderRepository.countByIdempotencyKey(idempotencyKey)
            ),
            () -> assertEquals(
                1L,
                outboxRepository.countByAggregateId(first.orderId())
            )
        );
    }
}
~~~

This is an illustrative example assuming the test harness has an API client, fixtures, and repository test adapters. In contract suites, only check what consumers can observe; checking repositories/outboxes is better suited to integration suites.

The test generates a new key per execution to avoid relying on data from previous runs. Both requests in the same scenario share the key because they represent retries of the same logical operation. On the buggy revision, the test must catch duplicated orders or side effects. After the fix, both identity and counts must be accurate.

The example above tests semantics when the same key is resent. If the specific defect is that the server committed but the first response was lost in transit, add a proxy or fault hook in the integration test to drop the response after commit and let the client retry. Only discard the response in the test client when that genuinely simulates the failure boundary under verification.

## 12. Check boundary conditions related to the defect

A primary defect reproduction test should be supplemented with boundary cases if they protect the same invariant without unnecessarily bloating the suite.

For idempotency, consider:

- Same key, same payload, sequential repeated requests.
- Same key, same payload, concurrent requests.
- Same key with different payload per contract.
- Expired key or outside the retention window.
- First request timing out after server commit.
- Worker restart between commit and event publication.
- Two instances receiving the same key near-simultaneously.

Not every variant belongs in a single test case. Split them into targeted tests, select appropriate layers, and include them in the suite only when contracts or risks require it.

## 13. Testing concurrency and timing bugs

Some defects only appear when multiple requests or workers interact. Random sleeps are not a reliable way to reproduce races.

Consider using:

- Barriers/latches to synchronize requests before a critical operation.
- Controlled executors with a fixed worker count.
- Hooks/test seams at boundaries designed for testability.
- Database constraints or transactions to verify invariants.
- Overall deadlines and per-task timeouts.
- Bounded repetitions with recorded seeds and diagnostics.

Do not add hooks solely to control private implementations if verification is possible through the contract. If fault points or test hooks are required, keep them within a test profile and never expose them in production environments.

For concurrency tests, record how many requests were actually issued, how many completed, errors, and final state. If workers fail to reach a barrier or time out, classify that as a test infrastructure failure rather than concluding the defect reproduced.

## 14. Testing asynchronous processing

Defects in queues, event handlers, or background workers often do not complete immediately after the API response. Tests must wait for terminal business conditions.

For example, an API returning 202 Accepted only means the request was received. A regression test must poll operation status or wait for an event with the correlation ID until:

- The operation reaches completed/failed status per contract.
- Side effects are confirmed.
- No duplicate or missing events exist.
- The scenario deadline has not expired.

Do not use `Thread.sleep(5000)` and assume the worker finished. Poll with a finite timeout, log observed states, and return the failure reason when the deadline expires.

If tests use a message broker, create dedicated consumer groups or topic namespaces, explicitly commit offsets, and clean up subscriptions afterward.

## 15. When to use parameterized tests?

Parameterized tests are suitable when the same invariant must be verified across multiple similarly structured inputs or conditions.

Examples:

- Boundary values for quantities, currencies, or dates.
- Different roles sharing the same authorization rule.
- Order statuses sharing the same transition contract.
- Timeout types or retryable errors under one policy.

Do not bundle fundamentally different scenarios into one parameterized test just to save lines of code. Test names and reports must indicate which dataset failed. Use parameterized display names and ensure each case has an independent fixture.

## 16. Avoid overfitting tests to a single reproduction

A regression test can be too narrow if it hardcodes only one accidental input from logs. It can also be too broad if it adds unrelated assertions.

To avoid overfitting:

- Identify the violated invariant or contract.
- Keep the conditions necessary to trigger the bug.
- Verify outcomes meaningful to consumers.
- Add boundary cases when tied to the same cause or risk.
- Do not assert whole objects if only certain fields belong to the contract.
- Do not depend on unguaranteed ordering or timestamps.
- Review whether the test would fail if the defect resurfaced under an equivalent variant.

If a defect is caused by a specific boundary value, the test should keep that boundary. You can add an adjacent case to verify the general rule, without creating a matrix of every value unless corresponding risk exists.

## 17. Do not use mocks to bypass the exact root cause

Mocks help isolate unit and component tests, but they can mask defects if the buggy behavior lives inside the mocked dependency.

For example, if the bug is caused by a database unique constraint or transaction isolation, mocking the repository cannot prove the database enforces the constraint properly. If the bug is caused by broker redelivery, a simple callback mock does not test real delivery semantics.

Choose real dependencies at the test layer needing verification. Use containerized databases/brokers, ephemeral environments, or integration test sandboxes when appropriate. Mocks remain useful for bugs in service logic, provided the mock does not eliminate the defect-inducing condition.

## 18. Proving the test can catch the bug

Beyond passing after the fix, review the test to verify it genuinely catches the defect.

Ways to verify:

- Run the test on the buggy revision and confirm red on the right assertion.
- Temporarily revert the fix in a local/experimental branch to see if the test fails again.
- Perform controlled mutation on the relevant condition.
- Change inputs to recreate the violated invariant.
- Confirm the test does not pass merely because a mock returns canned expected results.

Do not push buggy code to the main branch or commit an intentionally failing regression test to CI. Red evidence can be saved in the run record of the buggy revision or a separate test environment. If using mutation, apply experimental changes only in an isolated workspace and never commit the mutation.

## 19. Determining regression scope after adding a test

The new test protects the specific defect, but the fix may affect adjacent flows. Select regression scope based on root cause and dependency graph.

Execution can proceed in order:

1. The new defect reproduction test.
2. Tests in the same class or module.
3. Contract tests for the changed API or component.
4. Integration tests for related dependencies/transactions.
5. Regression suites for related business flows.
6. Full suite or release test set per policy.

If the change is in billing logic, you may need to test discounts, taxes, rounding, and refunds. If the change is in retry middleware, test timeouts, idempotency, cancellations, and clients using that middleware.

Do not run only the new test and conclude the fix is safe. Nor is it necessary to run the full suite after every tiny change if the pipeline has reliable selection rules; clearly record the executed scope and unexecuted parts.

## 20. Naming and attaching metadata to tests

Test names should describe conditions and outcomes, not merely cite tickets.

Good names:

- retryWithSameKeyReturnsOriginalOrder
- rejectsUpdateWhenVersionIsStale
- preservesCommittedRecordsAfterWorkerRestart
- deniesCrossTenantReadForRegularUser

Less helpful names:

- bug4821
- testFix
- regressionTest2
- shouldWork

Metadata or tags can be attached following project conventions:

~~~java
@Tag("regression")
@Tag("order")
@Tag("defect-4821")
@Test
void retryWithSameKeyReturnsOriginalOrder() {
    // arrange, act, assert
}
~~~

Do not let ticket tags become the sole mechanism for selecting tests. Tagging by capability, suite, and test type keeps selection meaningful even after tickets close or defect IDs change.

## 21. Linking tests to defects and requirements

Traceability helps reviewers understand why a test was added and which requirement it protects.

A test record should link:

- Defect ID.
- Requirement, acceptance criterion, or contract.
- Test case ID and suite.
- Commit/PR that fixed the bug.
- Run IDs proving red and green.
- Artifacts from the reproduction attempt and post-fix attempt.
- Test and component owner.
- Creation or modification date.

Defect IDs can be placed in annotations, test metadata, or short comments per convention. Avoid stuffing entire ticket histories into test names. The source of truth remains the defect tracker and test management system; test code holds only stable links.

## 22. Integrating into CI/CD

Regression tests need to run at times matching their cost and risk level:

- Unit tests run on every pull request or commit per policy.
- Component/integration tests run in the corresponding service pipeline.
- Contract tests run when providers or consumers change.
- E2E and reliability tests run based on risk, schedule, or release gates.
- Slow tests can run in parallel or in separate pipelines, but results and unexecuted statuses must be published.

If a new test has a regression tag, verify which pipeline executes that tag. An added test that does not match any selection rule will not protect against the defect.

When pipelines select tests via impact analysis, store the selection manifest and rule revision. If a test does not run due to selection, reports must record not selected with a reason rather than treating the whole suite as passed.

## 23. Monitoring whether the new test is stable

After adding, track the test across multiple runs to confirm it does not introduce flaky noise.

Metrics may include:

- First-attempt pass rate.
- Retry rate and passed-after-retry rate.
- Failure category distribution.
- Duration and timeout frequency.
- Rate of blocked or interrupted tests.
- Rate of complete artifacts.
- Number of times the test was selected to run in CI.
- Defects resurfacing after the test was added.

If the test fails randomly, investigate seeds, shared state, test data, time dependencies, resource contention, and async waits. Do not raise retry limits or timeouts indefinitely just to turn the pipeline green. If temporary quarantine is required, record owner, reason, deadline, and how risk remains controlled.

## 24. Maintaining tests when requirements or implementations change

Regression tests can become outdated when contracts change. When that happens, do not delete a test simply because it fails after a new change.

Review process:

1. Determine whether the old requirement/contract is still valid.
2. Determine whether the new change has been approved.
3. Check which invariant the test protects.
4. Update expected results if the contract genuinely changed.
5. Preserve defect links and the history of reasons for change.
6. Re-run the test on the new revision.
7. Delete the test only when the behavior no longer applies and replacement tests/controls exist.

If a test is modified to pass without an approved requirement change, there is a risk the test is masking a resurfaced defect.

## 25. Managing duplicate tests and overly broad scope

Two tests checking the exact same invariant at the exact same layer with nearly identical data can create unnecessary maintenance overhead. However, tests at two different layers can provide independent evidence.

When reviewing a new test:

- Search existing tests by behavior, requirement, and failure signature.
- Determine whether an existing test can reproduce the defect.
- If yes, add the scenario to the existing test if it stays clear.
- If no, add a new test with its own name and purpose.
- Do not delete an old test if it protects a distinct invariant.
- Evaluate runtime and fixture cost.

The goal is protecting critical behavior with an understandable set of tests that have clear ownership and unambiguous failure signals.

## 26. When a defect cannot be reproduced in a test environment

Some bugs depend on production scale, rare data, race windows, or external systems. Do not write tests pretending to reproduce exact conditions when the environment lacks equivalent capabilities.

Options include:

- Creating synthetic fixtures preserving the same invariants and relevant states.
- Using redacted recorded requests/events for replay.
- Creating deterministic fault points in a test profile.
- Using contract tests to protect observable behavior.
- Adding telemetry/assertions or health checks to detect recurrence.
- Running tests on a more production-like sandbox.
- Explicitly documenting limitations and residual risks if reliable automated tests do not yet exist.

If the test has not been proven able to catch the bug, mark it as partial coverage or follow-up. Do not call it a fully verified regression test.

## 27. Security and data in regression fixtures

Defect evidence sometimes contains tokens, cookies, personal data, payloads, or customer details. When converting into fixtures:

- Create synthetic data instead of real data.
- Keep the structure and conditions needed for the defect while removing personal identifiers.
- Do not commit secrets or credentials.
- Use secret managers for integration environments.
- Redact artifacts before storing or sharing.
- Restrict access to special fixtures.
- Document data sources and sanitization procedures when using recorded traffic.

Do not commit raw production dumps into the repository just to reproduce a bug. Fixtures must be shareable and runnable in test environments per data policy.

## 28. Common mistakes

**Fixing code without adding a regression test:** bugs can return. Turn the defect into a repeatable test.

**Writing the test after fixing without confirming red:** unknown whether the test catches the old behavior. Run on the buggy revision or a reproduction environment.

**Choosing the wrong test layer:** mocks eliminate the bug-inducing dependency. Place tests at a layer retaining sufficient defect conditions.

**Asserting implementation details:** harmless refactors break tests. Verify contracts and invariants.

**Shared fixtures:** tests depend on ordering or conflict in parallel runs causing flakiness. Isolate namespaces and data.

**Using fixed sleeps:** timing shifts destabilize tests. Poll conditions with deadlines.

**Checking only responses:** misses duplicate side effects or bad data. Check essential invariants at the right layer.

**Overly broad tests:** failures are hard to diagnose and suites become slow. Split scenarios by behavior.

**Overly narrow tests:** catches only one accidental input. Identify invariants and add related boundary cases.

**Adding tags that CI does not run:** regression tests fail to protect builds. Check selection rules and pipelines.

**Indefinite quarantine:** flaky tests are forgotten. Record owner, deadline, and controls.

**Changing expected results to turn tests green:** can mask defects. Only change expected results when contracts are updated and approved.

## 29. Checklist for adding defect regression tests

**Before writing**

- [ ] Defect ID and reproduction evidence exist.
- [ ] Revision, environment, preconditions, and test data clearly recorded.
- [ ] Observed behavior distinguished from root-cause hypotheses.
- [ ] Violated invariant or contract identified.
- [ ] Test layer and suite owning the behavior selected.

**When designing the test**

- [ ] Name describes conditions and outcomes.
- [ ] Minimal fixture preserves bug-inducing conditions.
- [ ] Assertions verify required behavior and side effects.
- [ ] Test is independent, deterministic, and cleans up safely.
- [ ] Timeouts exist for async/concurrency.
- [ ] No reliance on secrets or production data.
- [ ] Boundary cases sharing the invariant considered.

**When verifying**

- [ ] Test fails on buggy revision on the right assertion.
- [ ] Artifacts from the red run saved.
- [ ] Test passes after fix.
- [ ] Related tests and selected regression scope executed.
- [ ] Repeated runs executed to check stability when needed.
- [ ] Confirmed CI actually selects and runs the new test.

**After adding**

- [ ] Defect, requirement, and test ID linked.
- [ ] Owner and suite recorded.
- [ ] Retries, flaky rate, and duration tracked.
- [ ] Reviewed when contracts change.
- [ ] Documentation and selection rules updated if needed.

## 30. Operational principles

Adding defect reproduction tests to appropriate test suites should follow these principles:

1. **Start from evidence:** use the observed conditions and outcomes from the defect.
2. **Identify the invariant:** describe the behavior needing protection per requirement or contract.
3. **Prove red-green:** the test catches the bug on the old revision and passes after the fix.
4. **Choose the right layer:** retain sufficient dependencies and defect-producing conditions.
5. **Verify behavior:** prioritize meaningful contracts and side effects over implementation details.
6. **Independent data:** fixtures have deterministic namespaces, seeds, and cleanup.
7. **Stable outcomes:** avoid fixed sleeps, shared mutable state, and uncontrolled dependencies.
8. **CI executes the test:** tags, suites, and selection rules must route the test into the right pipeline.
9. **Traceable:** link defect, requirement, revision, run, and artifacts.
10. **Maintain with justification:** only alter expected values or delete tests when contract changes are confirmed.

A regression test is valuable when it reproduces the conditions that previously broke the system, catches the bug again if that behavior returns, and continues running reliably within the suite owning the feature. When red-green evidence, fixtures, and defect links are fully preserved, every bug fix adds a verifiable layer of protection for future changes.