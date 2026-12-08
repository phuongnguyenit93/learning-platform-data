# Evaluating Tests and Verification Evidence

In the `CODE_QUALITY_FUNDAMENTALS` module, source code quality is judged by how well it makes software **reliable, understandable, and easy to change**. In the **Code Review** chapter, inspecting tests in a pull request (PR) is not merely checking whether a test file was added or the pipeline is green. Reviewers need to understand **what the change claims**, **what evidence supports that claim**, and **which scope remains unverified**.

A PR changes a discount condition from “greater than 500,000 VND” to “500,000 VND and above.” The author adds a test with a 500,000 VND order and the test passes. That is useful evidence for the boundary case, yet the reviewer still needs to ask: is behavior below the threshold unchanged? Is the discount above the threshold calculated accurately? Did rounding rules change? Does the test compute its expected value using the production formula itself? Did the CI configuration actually execute the new test?

**Passing tests only prove that the executed checks passed under specific conditions.** Good evidence connects to the business contract, covers critical scenarios, and is capable of catching defects the change might introduce. Reviewing tests is evaluating the strength of that argument.

After this lesson, learners will be able to:

- Read tests alongside the production diff to determine which behaviors are being protected.
- Evaluate whether expected results are independent and accurately reflect the contract.
- Spot missing tests for boundary values, invalid inputs, errors, state, and side effects.
- Distinguish tests checking behavior from tests coupled too tightly to implementation details.
- Evaluate test independence, determinism, reproducibility, and assertion usefulness.
- Interpret coverage, mutation testing, integration tests, and CI evidence within their true limits.
- Write specific, actionable, risk-based review comments.

## 1. Tests in a PR Are a Claim Requiring Evidence

A change typically carries one or more claims:

- “The boundary bug has been fixed.”
- “Added a new state without altering existing flows.”
- “Requests can be retried without creating duplicate transactions.”
- “Changed internal structure while preserving public behavior.”
- “Swapped provider adapter while preserving the business contract.”

Reviewers must look for **evidence matching each claim**, not just count new tests.

| PR Claim | Suitable Evidence | What That Evidence Does Not Prove on Its Own |
| --- | --- | --- |
| Fixed boundary bug | Test previously reproducing bug, passing after fix at boundary and adjacent sides | All combinations of prices, taxes, and fees are right |
| Preserved behavior during refactor | Before/after contract or characterization tests covering relevant branches | No differences in any environment |
| Prevented duplicate transactions | Same-idempotency-key tests, concurrency tests, and committed-data verification | External provider always responds properly |
| Improved performance | Same-condition benchmarks/load tests, latency/throughput/resource numbers | Correctness and safety under every load |
| API compatibility | Schema/status/contract tests with callers or providers | All real clients have upgraded |
| Fixed authorization bug | Tests for authorized and unauthorized roles at the real enforcement boundary | No vulnerabilities remain in other endpoints |

A unit test can prove a pure rule; it does not prove DB transactions, HTTP permissions, or provider integrations. Conversely, an end-to-end test traversing multiple layers may show a successful journey yet make it hard to pinpoint which rule is actually guarded. **Evidence must match the scope of the claim.**

### Chain of Reasoning During Review

```mermaid
flowchart TD
    A["Requirement / contract"] --> B["Changes in diff"]
    B --> C["Behaviors that may fail or shift"]
    C --> D["Corresponding tests and checks"]
    D --> E["Reproducible execution results"]
    E --> F["Conclusion within checked scope"]
    F --> G["Record limitations and residual risk"]
```

If a link in the chain is missing, the reviewer must ask for clarification. For instance, a test has assertions but the source of expected values is unclear; the pipeline is green yet it is unknown whether the test task ran; coverage rises without proving assertions can catch bugs.

## 2. Read Tests Alongside Production Changes

Do not start by reading an entire test file in isolation. First understand the production diff:

1. **Which contract changed?** Inputs, outputs, state, errors, side effects, or performance?
2. **Which conditions changed?** New branches, boundary conditions, data types, operation order, or retry policies?
3. **Who is affected?** Users, API clients, DB, external services, background jobs, or internal callers?
4. **What could break?** Wrong results, data loss, duplicate writes, leaked info, timeouts, or broken compatibility?
5. **Which tests demonstrate those behaviors?** Are there before/after, success/failure, and boundary cases?

Then read the tests to verify whether they actually describe **the behavior to preserve** or simply execute the new lines of code. A PR may add many tests that all check the same success scenario while a critical error branch has no evidence at all.

### From Diff to Behavior Matrix

Example change to order-quantity rules:

| Scenario Group | Behavior to Verify |
| --- | --- |
| Normal valid quantity | Order is created with requested quantity |
| Quantity equal to 1 | Smallest valid value is accepted |
| Quantity 0 or negative | Rejected before writing data |
| Quantity exceeding stock | Does not confirm beyond available stock |
| Quantity at maximum limit | No overflow or business-limit violation |
| Two concurrent requests | Does not oversell stock |
| DB or upstream fails | State and response accurately reflect level of certainty |
| Client retries request | Does not create order or deduct stock twice if contract is idempotent |

This matrix helps reviewers spot gaps that are hard to see from test names alone. Not every PR needs tests for every row; select based on **affected behaviors and relevant risks**.

## 3. Evaluating Expected Values: Does the Test Know What Is Right?

A clearly structured test usually has three parts:

- **Arrange:** set up inputs, initial state, and dependencies.
- **Act:** execute the behavior under test.
- **Assert:** verify outcomes or important interactions.

Test names should describe behavior and conditions, e.g. `rejectsQuantityAboveAvailableStock` instead of `testReserve2`. Yet a clear name cannot save a wrong expected value. Reviewers need to know the **source of the expected value**: requirements, domain rules, API contracts, data standards, or confirmed behavior.

### Expected Values Independent of Implementation

Tests lose value if they compute expected values using the production logic itself:

```java
@Test
void calculatesDiscount() {
    BigDecimal subtotal = new BigDecimal("500000");
    BigDecimal expected = pricing.discountedTotal(subtotal);

    assertEquals(expected, pricing.discountedTotal(subtotal));
}
```

The test above nearly compares a call to itself. If the function consistently returns wrong numbers, the test still passes.

A more useful test specifies an expected value independently derived from the contract:

```java
@Test
void appliesTenPercentDiscountAtThreshold() {
    BigDecimal actual =
            pricing.discountedTotal(new BigDecimal("500000"));

    assertEquals(new BigDecimal("450000"), actual);
}
```

The expected value 450,000 must come from the confirmed business rule “10% off from 500,000 VND and up,” not from running the code and copying its output. For monetary calculations, rounding policies and units must also be explicitly stated.

### Avoiding Weak Assertions

Some assertions are too weak to protect a change:

| Assertion | Gap |
| --- | --- |
| `assertNotNull(result)` | Does not prove the value or state is right |
| `assertTrue(result != null)` | Same, and less expressive than a dedicated assertion |
| `assertDoesNotThrow(action)` | Does not check whether results or side effects are right |
| `assertTrue(list.size() > 0)` | Does not verify exact elements, order, or count |
| `assertEquals(expected.size(), actual.size())` | Two lists of the same size can still contain wrong data |
| `verify(repository).save(any())` | Only proves save was called, not that the saved data is right |

Assertions should verify **what matters most in the contract**. Secondary assertions on side effects or state can be kept, while avoiding checking so many irrelevant details that tests break easily during refactoring.

## 4. Checking Boundary Cases, Errors, and State

Bugs commonly appear at rule boundaries: threshold values, empty lists, maximum counts, expiration instants, missing data, or two concurrent operations. Test review must look for cases where a comparison, conversion, or operation order can alter results.

### Input Partitioning

A useful approach is dividing inputs into groups with equivalent behavior (*equivalence partitions*), then choosing representatives and boundaries:

| Data Kind | Groups to Consider |
| --- | --- |
| Quantity | Negative, 0, smallest valid, typical, at limit, over limit, overflow |
| Money/rates | 0, negative, at threshold, just below/above threshold, scale, rounding, different currency |
| Strings/IDs | Null, empty, whitespace, malformed, max length, special characters |
| Lists | Empty, single element, duplicates, very large, null elements if contract allows |
| Time | Before, right at start/end, after, timezones and date rollovers |
| State | Initial state, valid transitions, invalid transitions, repeated operations |
| Integrations | Success, empty data, timeouts, auth failures, rate limits, malformed responses |

There is no need to generate the Cartesian product of all values. Select tests by **risk and relationships among variables**; use pairwise or combinatorial techniques when dimensions are large and justified.

### Java Example: Discount Rule and Three Sides of the Threshold

Suppose the confirmed contract states: orders from 500,000 VND get 10% off; smaller orders get no discount; results round to whole VND using `HALF_UP`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

final class DiscountPolicy {
    private static final BigDecimal THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal RATE =
            new BigDecimal("0.10");

    BigDecimal discountedTotal(BigDecimal subtotal) {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (subtotal.compareTo(THRESHOLD) < 0) {
            return subtotal.setScale(0, RoundingMode.HALF_UP);
        }
        return subtotal.multiply(BigDecimal.ONE.subtract(RATE))
                .setScale(0, RoundingMode.HALF_UP);
    }
}
```

Regression tests can verify:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void doesNotDiscountJustBelowThreshold() {
        assertEquals(new BigDecimal("499999"),
                policy.discountedTotal(new BigDecimal("499999")));
    }

    @Test
    void discountsAtThreshold() {
        assertEquals(new BigDecimal("450000"),
                policy.discountedTotal(new BigDecimal("500000")));
    }

    @Test
    void discountsJustAboveThreshold() {
        assertEquals(new BigDecimal("450001"),
                policy.discountedTotal(new BigDecimal("500001")));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountedTotal(new BigDecimal("-1")));
    }
}
```

Reviewers can verify three points: tests match the contract, expected values are independent, and values around the boundary can catch using `>` instead of `>=`. If the real rule is “greater than 500,000,” the threshold test must change to match the confirmed contract; never infer rules solely from test names.

### Testing State Transitions Matters More Than Testing Setters

For orders, testing each enum value is not enough. The contract may require:

- `DRAFT -> CONFIRMED` when stock is sufficient and data is valid.
- `CONFIRMED -> PAID` when payment is confirmed.
- `CANCELLED` cannot transition to `PAID`.
- Calling `confirm()` a second time must not produce duplicate side effects.

Tests must invoke **state-transition behavior** and check both final state and side effects. A test that merely sets `status = PAID` and asserts the getter returns `PAID` does not prove transition rules are enforced.

## 5. Tests Must Be Stable, Independent, and Reproducible

A test provides useful evidence only if its results are reliable enough for others to trust and investigate. A test that occasionally passes/fails without intentional changes is called a **flaky test**. It erodes trust in CI, trains teams to rerun blindly, and can mask real bugs.

### Sources of Instability

| Source | Symptom | How to Review |
| --- | --- | --- |
| System time | Fails only near midnight, start of month, or expiration | Inject `Clock`; fix timestamps and test boundaries |
| Randomness | Rare failures, unknown how to reproduce | Use logged seeds or fakes controlling output; keep secure random in production |
| Test order | Passes alone, fails in suite | Check static state, system properties, DB/cache, and cleanup |
| Concurrency | Fails only under load or parallel runs | Inspect synchronization, races, timeouts, and wait conditions |
| Network/external services | Depends on sandbox or internet state | Use fakes/stubs in unit tests; isolated controlled integration tests |
| Shared data | Another test edits the same record/file | Isolated data, transaction rollback, or independent namespaces |
| Arbitrary sleeps and timeouts | Fails on slow CI, passes locally | Wait on completion signals with meaningful deadlines |
| Locale/timezone/environment | Differs between dev machines and CI | Explicitly configure locale, timezone, encoding, and runtime version |

### Example of Waiting the Wrong Way in a Test

```java
@Test
void exportCompletes() throws Exception {
    exportService.start();
    Thread.sleep(200);
    assertEquals("DONE", exportService.status());
}
```

This test assumes the task always finishes within 200 ms. Sleeping establishes no happens-before completion relationship; it merely delays the test. If the API provides a completion signal, wait on that result with a timeout:

```java
@Test
void exportCompletesWithinTestDeadline() throws Exception {
    String result = exportService.startAsync()
            .toCompletableFuture()
            .get(5, java.util.concurrent.TimeUnit.SECONDS);

    assertEquals("DONE", result);
}
```

`startAsync()` is an illustrative API. In a real project, reviewers need to assess whether a 5-second timeout suits the test environment and contract. Test timeouts prevent infinite hangs; they do not prove production SLAs.

### Tests Should Not Depend on Ordering or Leftover Data

A test should prepare the data it needs and clean up state it owns. Reviewers should be alert when:

- Tests use hardcoded IDs in a shared DB without cleanup or isolation.
- A test relies on another test having created caches, files, or configuration.
- A test alters `System.setProperty`, default timezone, or locale without restoring it.
- Tests use mutable `static` variables or singletons as shared state.
- Tests run in parallel while writing to the same resource.

If a test requires historical data or state prepared by another workflow, state clearly that it is an **integration test** and how fixtures are prepared. Never disguise that dependency as an independent unit test.

### Do Not Mock Everything

Mocks help isolate dependencies and simulate failure cases, yet too many mocks can make tests prove only **that calls occurred in the sequence the author imagined**, not that the system actually works.

| Test Double Usage | When Useful | What to Review |
| --- | --- | --- |
| Fake repository in unit test | Checking domain logic without DB | Does the fake uphold key repository contracts? |
| Stub HTTP client returning timeout | Checking how app handles upstream error | Does not prove real HTTP client timeout configuration |
| Mock verifying email sent once | When “do not duplicate send” is a business rule | Are the trigger conditions and commit state checked? |
| Mocking every class inside one module | May indicate splitting a complex component | Tests easily couple to internal structure, failing on refactor |
| Real DB in integration test | Verifying SQL, transactions, constraints, mapping | Data must be isolated; tests manage lifecycle and environment |

A sign of over-coupled tests is when switching from one helper to another while preserving outputs and contracts causes dozens of tests to fail because they verify exact internal call sequences. Reviewers should ask whether that interaction is a requirement or merely an implementation detail.

## 6. Choosing the Testing Layer Matching the Claim

No single test type proves everything. A change often needs multiple layers of evidence with different scopes:

| Layer | What It Verifies Well | Common Limitations |
| --- | --- | --- |
| **Unit test** | Pure rules, boundaries, error branches, local invariants | Does not prove real DB, network, serialization, or configs |
| **Integration test** | Interactions among repositories, transactions, frameworks, adapters, and real DB | Covers only the configured environment and integration path |
| **Contract test** | Communication structure and behavior between consumer/provider | Contract may omit a business rule or not reflect every provider |
| **Component/service test** | One service with controlled dependencies | Does not cover full journeys across all services |
| **End-to-end test** | Journeys from UI/API across involved systems in test env | Slow, hard to diagnose, unsuitable for checking every small combination |
| **Performance/load test** | Latency, throughput, resources, behavior under described load | Does not prove logic correctness or identical production env |
| **Security test** | A specific control layer or attack scenario | Does not prove no other vulnerabilities exist |

### Example: Adding a Currency Field to Storage

Suppose a PR adds a `currency_code` column to orders:

- Unit tests verify `Money` refuses to add two different currencies.
- Integration tests verify the DB stores/reads both `amount` and `currency_code`, constraints, and migrations.
- Contract/API tests verify JSON returns the right currency code and clients can read it.
- Historical-data tests verify old records convert according to agreed rules.
- End-to-end tests can verify users create and view orders with the right currency.

If the PR only adds unit tests for `Money`, the reviewer should not conclude migrations and APIs are compatible. If only end-to-end tests pass, the reviewer can still ask for unit tests on boundary values because broad tests isolate causes poorly.

### When Tests Depend on External Services

A test calling a payment provider sandbox may be needed to verify protocol handling, yet should not be the sole evidence on every CI run if the sandbox is unstable. Separate:

- Unit tests: fake success, decline, timeout, and unknown-state responses.
- Contract/integration tests: check schemas, auth, timeouts, and status mappings against sandbox or stub server.
- End-to-end: verify representative journeys with isolated test data and accounts.

For operations with side effects, use idempotency keys or safe environments so tests do not trigger real transactions. Timeouts do not prove the provider never processed the request; tests must check how the system queries and reconciles state.

## 7. Reading Coverage Within Its True Limits

**Code coverage** reports which parts of code executed during a given measurement run according to the tool's definition. It helps locate untested code, yet **does not directly measure assertion quality**.

A line of code can execute without any test checking its output. A branch can run while assertions are too weak. A test suite can reach 100% line coverage and still miss corrupt data states or duplicate side effects.

### Common Coverage Metrics

| Metric | Question Answered | Does Not Prove on Its Own |
| --- | --- | --- |
| Line coverage | Which lines executed? | Whether those lines were checked accurately |
| Statement coverage | Which statements executed? | All branches and conditions were verified |
| Branch coverage | Were decision branches traversed? | All condition combinations or all domain values |
| Condition coverage | Did sub-conditions evaluate true/false? | All combinations or relationships between conditions |
| Method coverage | Which methods were called? | The method was thoroughly tested |
| Path coverage | Which execution paths were traversed? | Often impractical to cover fully with exponential paths or loops |

Do not set a blanket coverage threshold and treat it as the sole quality goal. Thresholds can serve as a **minimum quality gate**, but must combine with reviewing test content, business risk, and unchecked scenarios.

### Coverage Can Rise Without Making Evidence Stronger

Consider adding this test:

```java
@Test
void callsDiscountMethod() {
    pricing.discountedTotal(new BigDecimal("500000"));
}
```

The test calls the method and can raise coverage, yet asserts nothing about the result. If the logic is wrong, the test still passes. A test with independent assertions verifying boundary cases provides far stronger backing for correctness claims.

When reviewing a coverage report, ask:

- Does the report belong to the **exact commit** under review?
- Do generated code, DTOs, adapters, or test fixtures skew the denominator?
- Was coverage gathered from tests that actually ran, or from a stale/cached task?
- Have high-risk branches been tested?
- Do tests have strong enough assertions and clear expected sources?
- Were lines/branches excluded from the report without justification?

## 8. Mutation Testing: Do Tests Catch Wrong Changes?

**Mutation testing** evaluates a test suite's fault-detection power by introducing small, deliberate variants into production code (*mutants*). For example:

- Changing `>=` to `>`.
- Changing `&&` to `||`.
- Inverting a boolean condition.
- Replacing a return value with a constant.
- Removing a call or changing an arithmetic operator.

If a mutant changes behavior yet all tests still pass, tests may not be checking what that change affects.

### Example with the Discount Rule

Original code:

```java
if (subtotal.compareTo(THRESHOLD) >= 0) {
    return applyDiscount(subtotal);
}
return subtotal;
```

Mutant:

```java
if (subtotal.compareTo(THRESHOLD) > 0) {
    return applyDiscount(subtotal);
}
return subtotal;
```

If tests only cover 600,000 VND and 400,000 VND, both versions can pass. A test at exactly 500,000 VND causes the mutant to be detected (*killed*). That is concrete evidence that the test guards equality at the boundary.

### Interpreting Mutation Scores

A tool may report:

- **Killed:** tests failed when running the mutant; tests detected that change.
- **Survived:** tests still passed; assertions may be missing or the mutant did not affect tested paths.
- **No coverage:** the mutated code was never executed by tests.
- **Timeout/error:** mutant could not be classified normally; inspect separately.
- **Equivalent mutant:** variant that does not alter observable behavior in the relevant scope; should not be counted as a surviving test gap without analysis.

Mutation score is usually computed over classifiable mutants, though handling of equivalent mutants and tool errors differs across platforms. **Do not compare percentages between two tools or configurations without understanding how they calculate them.**

Mutation testing carries execution and review cost. It need not run across the whole repository on every PR; it can target critical modules/rules or run periodically. It adds evidence on test quality and does not replace specifications, reviews, or integration testing.

## 9. Test Changes That Reviewers Must Watch Especially Closely

A PR can add tests while simultaneously **weakening or removing** old evidence. Inspect the entire test diff, not just new files.

### 9.1. Assertions Deleted or Relaxed

Warning signs worth questioning:

- `assertEquals(expected, actual)` replaced with `assertNotNull(actual)`.
- Tests checking exact status codes loosened to “not an error.”
- Checks on side-effect call counts deleted even though “send only once” still holds.
- Error-state tests changed to `assertDoesNotThrow` without a contract rationale.
- Expected snapshots auto-updated without reviewing business differences.

Not every assertion change is wrong. Old expectations may be outdated or a contract may have been clarified. Reviewers should ask for the **reason and source of the new expectation**, while verifying tests still catch important defects.

### 9.2. Tests Deleted, Skipped, or Disabled

When a PR deletes or skips a test, ask:

1. Does the behavior guarded by the old test still exist?
2. Does another test replace the same evidence?
3. Did the old test fail due to a contract change, flakiness, or environment?
4. If temporarily skipped, who owns fixing it, and is there a tracking issue/target date?
5. Does the pipeline clearly display skipped tests?

A flaky test can be temporarily quarantined to restore pipeline reliability, yet **quarantine does not solve the root cause**. Save failure evidence, rationale, risk scope, owner, and reinstatement criteria.

### 9.3. Mocks/Stubs Altered to Always Pass

For example, previously a fake repository threw an error when a record was missing, and the PR alters the fake to always return a valid object. Error-path tests might vanish while production remains unprotected. Reviewers should check:

- Does the new setup reflect the real contract?
- Does the mock return the value the test needs or accidentally mask a branch?
- Are critical call counts or sent payloads verified?
- Are there integration tests verifying real mappings?

Do not judge a test good merely because it uses many mocks or many `verify` lines. The number of verified interactions does not equal evidence quality.

### 9.4. Tests Checking Only Implementation Details

A test that fails when renaming a helper, swapping a collection structure, or extracting a method—even when public behavior is unchanged—is a sign of over-coupling to implementation.

For example, if the requirement is “each valid request emits one confirmation event,” verifying the event emission count is reasonable because it is a meaningful side effect. Yet verifying the exact invocation order of three private helpers inside a service is usually not part of the contract. Reviews must separate **important business interactions** from **changeable internal structure**.

### 9.5. New Tests Not Executed by CI

A test file can exist yet never run because:

- File/class naming does not match the test runner's discovery conventions.
- It sits outside configured source sets or modules.
- An annotation/condition skips it.
- The test task does not run in the PR pipeline.
- CI profiles exclude the test or run a different selective suite.

Reviewers should inspect the report for the exact commit, counts of executed/skipped/disabled tests, and tasks run. **The presence of a test in the diff is not proof that the test ran.**

## 10. Reading CI and Environment Evidence

When the pipeline reports green, verify **which steps ran, on which commit, and under what conditions**. A reliable report typically includes:

- Exact commit SHA or revision of the PR.
- JDK version, build tool, dependency lock/versions, and relevant configurations.
- Executed task names (compile, unit test, integration test, static analysis...).
- Counts of passed/failed/skipped/aborted tests and corresponding reports.
- Analyzer status and scope of source analyzed.
- Environment info for dependent services or test containers when relevant.
- Artifacts, logs, or traces sufficient to reproduce failures without leaking sensitive data.

### Distinguishing Pipeline Statuses

| Status | Actual Evidence Available |
| --- | --- |
| **Passed** | Step ran and its criteria passed within configured scope |
| **Failed** | Step ran and assertions, build errors, or quality gates failed |
| **Skipped** | Step was not executed per configuration conditions |
| **Blocked/Error** | Could not complete checks due to environment, dependencies, permissions, or tool failure |
| **Inconclusive** | Results exist yet lack critical parts to conclude, e.g., truncated report or incomplete test run |

If integration tests were skipped because the sandbox was unavailable, do not say “all tests passed.” An accurate report is “unit tests passed; integration tests skipped due to sandbox; integration contracts not verified in this run.”

### Re-Run Passes and Stable Tests Are Different Evidence

Passing on a rerun after failing may indicate flakiness or environmental recovery. It **does not erase** the evidence of the initial failure. For flaky tests, record:

- Initial run and rerun, with commit.
- Observed failure rate and attempt count.
- Environment, load level, execution order, and dependencies.
- Reproduction conditions or evidence of inability to reproduce.
- Remediation plan and owner if the test is quarantined.

Do not conclude “flaky test fixed” merely because a few reruns turned green. A fix must explain the source of variability and include an appropriate check.

## 11. Focused Test Review Process

A practical review workflow can follow these steps:

**Step 1 — Read PR goal and relevant contracts.** Summarize before/after behavior and acceptance criteria. If requirements are vague, ask the author or business owner before judging expected values.

**Step 2 — Identify diff risks.** Look for changes to conditions, data types, state, transactions, concurrency, side effects, APIs, and dependencies.

**Step 3 — List scenarios needing evidence.** Success, error, boundaries, empty/missing data, repeated states, contention, and timeouts depending on scope.

**Step 4 — Read new and modified/deleted tests.** Check Arrange/Act/Assert, test names, expected values, assertions, fakes/mocks, cleanup, and coupling to implementation.

**Step 5 — Check test layers.** Do unit, integration, contract, end-to-end, or performance tests match the claims? Is evidence needed at another boundary?

**Step 6 — Inspect execution reports.** Right commit? Required tasks ran? Any skipped, flaky, setup errors, or incomplete analyzers?

**Step 7 — Assess coverage and assertion strength.** Does coverage expose gaps? For critical logic, could mutation testing catch weak tests?

**Step 8 — Write concrete comments.** Specify behavior/risk, missing evidence, and which test or change resolves it.

**Step 9 — Re-evaluate after fixes.** Verify new tests actually catch the target bug and control tests still pass.

```mermaid
flowchart TD
    A["Read goal and contract"] --> B["Inspect production diff"]
    B --> C["Build behavior/risk matrix"]
    C --> D["Evaluate tests, expected values, and assertions"]
    D --> E["Check test layers and CI reports"]
    E --> F{"Evidence sufficient for risk?"}
    F -->|Not yet| G["Leave specific comments / request additions"]
    G --> D
    F -->|Sufficient| H["Review limitations and approve"]
```

Not every PR needs a coverage report, mutation run, or new end-to-end tests. Evidence depth must be **proportional to consequences and change scope**. Renaming a local variable needs no large suite; changing payment recording, authorization, or inventory updates requires stronger proof.

## 12. Writing Actionable Review Comments

A useful comment has three parts:

1. **What is observed:** what is missing or asserted in the test or diff?
2. **Risk:** what incorrect behavior could slip through?
3. **Specific request:** what check, contract confirmation, or evidence should be added?

### Comment Examples

**Not specific enough:**

> “Missing edge-case tests.”

**More specific:**

> “The new condition uses `>=`, so behavior differs at exactly 500,000 VND. Tests currently only check 400,000 and 600,000, so both `>` and `>=` pass. Please add a test right at the threshold with the expected value per confirmed policy.”

**Insufficiently grounded:**

> “Coverage is low, raise it to 90%.”

**More specific:**

> “The timeout branch of `PaymentGateway` has no test. If the provider processed the request but the response was lost, retries could double-charge. Please add a test for the unknown state and verify the lookup flow reuses the same idempotency key.”

**Over-coupled to implementation:**

> “Mock these exact three helpers in this order.”

**Focused on the contract:**

> “The test needs to prove confirmation emits only one event after the transaction commits. We can assert the side effect at that boundary; how internal helpers are organized can stay flexible.”

### Distinguishing Comment Severity

- **Blocking:** missing evidence for a high-consequence risk, or tests showing contract-violating behavior.
- **Non-blocking/suggestion:** improves clarity, test durability, or lowers maintenance cost without blocking current criteria.
- **Question:** need contract clarification or expected-value source before concluding.
- **Nit:** minor style/phrasing note that should not be presented as a functional defect.

Do not slap blocking labels on every test preference. A serious comment must state **consequences and evidence**, so the author understands why it must be resolved before merge.

## 13. Test Data, Fixtures, and Understandability

A test can have right assertions yet set up overly complex data, hiding which condition actually matters. Reviewers should check whether fixtures highlight **the condition under test** or bury it under layers of configuration.

### Data Should Be Small Yet Meaningful

For a pricing test, the following data is easy to read:

```java
BigDecimal subtotal = new BigDecimal("500000");
String tier = "VIP";
BigDecimal expected = new BigDecimal("450000");
```

Compared to building 30 products, 5 customers, multiple order states, and stacks of mocks when the test only verifies one threshold, a small example helps reviewers quickly grasp **condition and outcome**.

However, do not shrink data so far that you drop the factor triggering the bug. If the bug comes from two requests booking the last item simultaneously, the fixture must create **two truly concurrent operations**; collapsing the test into one sequential call no longer tests the same risk.

### Builders and Shared Fixtures

Builders help construct complex objects, yet builder defaults must be reasonable and visible. Reviewers should ask:

- Could defaults cause a test to use an unintended state accidentally?
- Are critical fields set implicitly inside a helper?
- Could changing a default alter the meaning of many tests without showing up clearly in diffs?
- Do fixtures share mutable state across tests?

A helper named `validOrder()` can be helpful if it genuinely creates a valid contract-compliant order. Yet if a test checks a specific field, display that field explicitly in the test instead of forcing readers to open multiple helpers to find it.

### Parameterized Tests When Multiple Cases Share One Rule

For threshold boundaries, parameterized tests avoid repetition and clarify data tables:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class DiscountPolicyParameterizedTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    static Stream<Arguments> thresholdCases() {
        return Stream.of(
                Arguments.of("499999", "499999"),
                Arguments.of("500000", "450000"),
                Arguments.of("500001", "450001"));
    }

    @ParameterizedTest
    @MethodSource("thresholdCases")
    void appliesThresholdRule(String input, String expected) {
        assertEquals(
                new BigDecimal(expected),
                policy.discountedTotal(new BigDecimal(input)));
    }
}
```

Parameterized tests express a set of cases sharing one behavior. Do not lump situations with **different reasons** into a single test until the test name and failure report no longer pinpoint the problem.

### Property-Based Testing When Inputs Cannot Be Exhaustively Listed

For functions with wide input domains, **properties** can be tested instead of only a few examples:

- With a non-negative pre-discount total and a discount rate in [0, 1], the post-discount result never exceeds the original total if the policy has no surcharges.
- Summing valid quantities must never silently overflow.
- Normalizing a valid value twice must yield the same value.
- Repeating an idempotent operation with the same identifier produces no additional business effects.

Property-based frameworks can generate many inputs and shrink failing cases. During review, inspect **whether properties match the domain**, whether seeds are reproducible, and whether shrunk data still preserves the failure condition. Generating thousands of inputs against a wrong property only runs the wrong check faster.

## 14. Evaluating the Evidence Package Before Accepting a PR

A good review concludes at the **right level of confidence**. The table below can help summarize:

| Question | Evidence Needed | Conclusion If Missing |
| --- | --- | --- |
| Is the changed behavior understood? | PR goal, contract, input/output examples | Clarify requirements before judging expected values |
| Do tests check what matters? | Independent assertions, boundaries/errors, state | Tests may pass while letting bugs slip through |
| Are tests stable and self-contained? | Clear setup, cleanup, controlled time/randomness | CI results hard to reproduce |
| Are test layers appropriate? | Unit/integration/contract/e2e matching boundaries | No evidence for related integration or operations |
| Did evidence run on the exact commit? | CI run, SHA, task, test counts, and reports | Have not verified the change under review |
| Is coverage interpreted accurately? | Scope, coverage type, risky branches | Do not use percentage as a quality verdict |
| Was test strength checked when needed? | Mutation results or assertion analysis for key logic | Unknown if tests catch subtle wrong changes |
| Are residual risks clear? | Skipped tests, missing env, assumptions, follow-up plan | Scope conclusion or request extra evidence |

### Example Review Summary Conclusion

> **Verified:** new discount rule is tested below, at, and above threshold; expected values match confirmed contract. Negative inputs remain rejected. Unit tests for the exact commit ran and passed.
>
> **Not verified:** integration tests against the real repository were skipped because the DB environment was unavailable. Mapping and transactions were therefore not verified in this run.
>
> **Recommendation:** add/restore integration tests before release if the change impacts storage; do not conclude the whole payment path is verified from unit tests alone.

This conclusion both acknowledges available evidence and states limits clearly. It is far more helpful than “LGTM, CI is green” when an important boundary remains unchecked.

### When New Tests Are Not Needed

Not every PR requires new tests. A change may only touch comments, formatting, or variable names without changing behavior. Reviewers still verify diff scope and can rely on existing tests if they fit well. However, if a PR **changes conditions, state, data, side effects, or contracts**, the author should explain how existing tests protect the new behavior or why no extra evidence is needed.

Skipping tests because “there are already lots of tests” is insufficient. Point to **which existing tests** cover the behavior and which assertions catch discrepancies.

## 15. Practice Exercises

### Exercise 1 — From Diff to Evidence

A PR changes the free-shipping condition from `subtotal > 1,000,000` to `subtotal >= 1,000,000`. Current tests only check 900,000 and 1,100,000. Write a minimal test matrix, expected values per the new contract, and one concrete review comment explaining the gap.

### Exercise 2 — Are Expected Values Independent?

A test calls `service.calculate()` to get expected, then calls the same method with the same inputs to get actual. Explain why the test still passes when the implementation is wrong. Rewrite the test with an expected value derived from a confirmed rule and state the source of expected.

### Exercise 3 — Weak Assertions

A test for order creation only asserts `assertNotNull(orderId)`. Identify key behaviors that could still be wrong (customer, total, inventory, state, side effects) and select assertions aligned with the contract. Do not add assertions on meaningless internal details.

### Exercise 4 — Flaky Test

A test starts a background job, calls `sleep(100)`, then checks `DONE` status. The test fails on CI yet passes locally. Propose how to await a completion signal, set a deadline, isolate data, and record evidence of the initial failure. Explain why a passing rerun does not prove the test is stable.

### Exercise 5 — Coverage and Mutation

A module achieves 95% line coverage yet a mutant changing `>=` to `>` survives. Explain why these two results do not contradict each other. Propose an additional test to kill the mutant and state limits of mutation scores.

### Exercise 6 — Choosing Test Layers

A PR changes how `currencyCode` maps across JSON, domain objects, and DB. Split the required evidence across unit, integration, and contract/API tests. State what cannot be concluded from unit tests with a fake repository.

### Exercise 7 — Deleted Test

A PR deletes a test checking transaction timeout because the test is “unstable.” Write the review questions to ask, details to preserve from the failure, responsible quarantine measures, and criteria to reinstate the test.

### Exercise 8 — Reviewing Mocks

A test verifies five private methods were invoked in exact order, yet asserts nothing about business outcomes. Explain what the test protects, what is left unguarded, and how to re-test the contract at the public boundary.

### Exercise 9 — Incomplete CI Report

CI reports green, yet integration tests were skipped and the analyzer emitted no report. Write an accurate conclusion detailing what passed, what did not run, and what evidence must be added before releasing a DB-related change.

### Exercise 10 — Tiered Review Comments

Write three comments for the same PR: one blocking due to missing tests for a data-loss risk, one question because expected behavior is unclear against requirements, and one suggestion to make tests easier to read. Each comment must state observation, risk, and concrete action; avoid turning personal taste into a blocker.

**Self-assessment criteria:** learners must connect **contract → risk → test → assertion → execution outcome → conclusion limits**. Answering merely “tests exist,” “coverage is high,” or “CI is green” is insufficient without explaining which behavior that evidence protects.

## Key Takeaways

**Reviewing tests means reviewing the quality of evidence for changed behavior.** Read tests alongside the diff and contract, check independent expected values, strong assertions, boundaries/error cases, and stability. Pick the right testing layers; interpret coverage and mutation testing within their true limits; verify tests actually ran on the right commit. When writing comments, specify risks and missing checks. A trustworthy PR is not the one with the most tests or highest coverage percentage, but the one with **risk-appropriate, reproducible evidence whose limits are reported honestly**.
