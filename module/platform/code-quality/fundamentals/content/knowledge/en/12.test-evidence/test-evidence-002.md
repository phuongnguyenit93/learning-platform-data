# Choosing Test Levels Based on Risk and Feedback Cost

> **Chapter:** Test Evidence  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **test evidence** helps assess the correctness and reliability of code, yet does not equate to a “zero-defect” guarantee.
2. Distinguish **unit**, **component**, **integration**, **contract**, and **end-to-end (E2E)** testing by the **boundary under test**, not merely by test directory names.
3. Estimate the priority of a risk using likelihood, impact, and exposure, while evaluating the cost and feedback speed of each test level.
4. Choose the **lowest test level capable of reliably detecting the target defect**, then add tests at real boundaries when assumptions between systems are a source of risk.
5. Propose a balanced test strategy for a Java flow involving price calculation, database persistence, and payment service calls.
6. Read CI results, coverage, test stability, and test data to judge **which claims the evidence supports and which it does not yet support**.

## 1. Testing provides evidence, not absolute certainty

A passing test suite tells us: **in the executed scenarios, on the environment and configuration used, the program produced results matching the expectations in the tests**. It does not automatically prove that all inputs, all infrastructure conditions, or all future usage patterns are correct.

Consider an order creation API:

- Unit tests verify a 10% VIP discount on subtotals of 1,000,000 VND or more.
- Integration tests verify that orders are persisted properly in a real database.
- Contract tests verify that HTTP requests and JSON responses adhere to the contract.
- E2E tests verify that a user can place an order from the UI through to the confirmed state.

These checks **support different claims**. Unit tests on the formula do not check the database schema; one passing E2E run does not prove every boundary value of the calculation.

### The quality of evidence depends on the question

A test is valuable when it can answer four questions:

| Question | Example |
| --- | --- |
| **What risk is being controlled?** | An order with a promotion could be off by 1 VND due to rounding |
| **What behavior is correct?** | The final amount must follow the confirmed rounding rule |
| **Where does the test observe?** | Return value of the pricing function, DB record, or payment response |
| **What might the test miss?** | A unit test does not verify JSON, transactions, or the real payment gateway |

Setting goals by **risks to detect** is better than setting a goal like “every method must have at least one test”. The same logic might need several unit tests for boundary cases and one integration test at a critical connection point.

## 2. Distinguishing test levels by observed boundary

Names vary across teams and frameworks. To avoid debating labels, ask: **Which real components are participating? Which dependencies were replaced with test doubles? At which boundary is the outcome observed?**

| Test level/type | Typical scope | Defects detected effectively | Typical cost or limitation |
| --- | --- | --- | --- |
| **Unit test** | A single unit of logic using controlled data or dependencies | Formulas, conditions, transformations, boundary states | Does not prove integration with real DB, network, or config |
| **Component/service test** | A component at its public boundary, potentially mocking external dependencies | Orchestration, validation, error mapping, interaction across classes in the component | Results can depend on assumptions baked into fakes/mocks |
| **Integration test** | Two or more real parts: Java–database, test HTTP client–server, message broker | Mapping, transactions, constraints, serialization, wiring, timeouts | Environment setup and data isolation cost more |
| **Contract test** | The agreement between provider and consumer | JSON fields, types, error codes, cross-version serialization compatibility | Effective only if the contract reflects actual usage |
| **E2E/system test** | A journey running across multiple components and a real entry point | Misconfiguration, routing, permissions, missing links in the journey | Slow, harder to diagnose, and sensitive to environment fluctuations |
| **Targeted non-functional testing** | Load, security, fault tolerance, accessibility, etc. | Defects surfacing under non-functional conditions | May require specialized environments/criteria; cannot be replaced by unit test volume |

This is not a single rigid ladder: **contract tests can be implemented as a form of integration test**, and **component tests can use a real database**. The execution boundary and observable behavior matter more than the label “unit” or “integration”.

### Cross-cutting techniques differ from test levels

Several techniques can be applied across multiple levels:

- **Example-based testing:** supplying specific inputs and asserting specific outputs.
- **Property-based testing:** generating many valid inputs to check general properties.
- **Mutation testing:** deliberately introducing small changes into production code to see if tests detect them.
- **Fuzz testing:** feeding unusual inputs to find handling bugs, crashes, or invariant violations.
- **Exploratory testing:** testers actively learning the system and adapting scenarios based on observations.

Do not confuse **test level** (execution boundary) with **test technique** (how cases/expectations are constructed) or **risk type** (security, performance, correctness, resilience).

## 3. The level-selection problem: reducing risk with acceptable feedback time

In a real project, testing time and resources are always finite. Testing too little lets critical bugs reach production; testing everything via E2E makes feedback loops slow and root-cause diagnosis difficult.

A pragmatic mindset:

> **Choose the lowest level capable of detecting the target defect with sufficiently reliable evidence; add tests at real boundaries when risk lies in the connection between parts.**

Examples:

- Wrong `>=` operator at a promotion threshold: a short **unit test** detects it directly.
- DB fails to save state due to a unique constraint or transaction issue: requires an **integration test with the database**.
- Older client fails to parse a new JSON field: requires a **contract test** and possibly real serialization tests.
- Users cannot complete checkout due to auth cookies, routing, or the payment screen: requires an **E2E test on a representative journey**.

Do not escalate test levels merely on the assumption that “closer to production is always better”. A clear formula bug is typically reported faster and diagnosed more cleanly in a unit test. Yet do not use unit tests as a substitute for evidence they cannot provide.

### Two key quantities

**Risk** relates to the likelihood of a defect occurring and the damage if it does. **Feedback cost** includes execution time, environment setup, diagnosis, fixing tests, and waiting for a trustworthy signal.

Both quantities vary by architecture, CI infrastructure, dependency types, and team experience. Evaluating based on your own team's data is better than copying a time threshold from another project.

## 4. Prioritizing by risk instead of spreading tests evenly

You can start by listing failure scenarios and evaluating three factors:

1. **Likelihood:** Does the code change often, involve complex algorithms, have a history of bugs, face diverse inputs, or rely on unstable dependencies?
2. **Impact:** Incorrect monetary amounts, broken access control, data loss, downtime, customer harm, or only a minor display flaw?
3. **Exposure:** Is the feature used frequently, across many tenants/customers, or is it a rare workflow?

A qualitative scoring table can use a `1–3` scale for each criterion to rank risks. Illustrative example, **not an industry standard or measured probability**:

| Failure scenario | Likelihood (1–3) | Impact (1–3) | Exposure (1–3) | Suggested score |
| --- | ---: | ---: | ---: | ---: |
| Customer sees wrong color label on secondary button | 2 | 1 | 1 | 2 |
| VIP at exact threshold misses discount | 2 | 2 | 3 | 12 |
| Payment request is sent twice after timeout | 2 | 3 | 3 | 18 |
| User views another user's order via ID | 2 | 3 | 3 | 18 |
| Daily report drops end-of-day events | 2 | 2 | 2 | 8 |

Multiplying the three levels is only meant to **order the discussion**. Ratings of 1, 2, and 3 are not actual probabilities; a score of 18 does not mean “nine times the risk of a score of 2”. When reliable data is available, teams can use concrete probability and loss estimates, without inventing false precision from a qualitative scoring table.

### How to prioritize testing based on risk

- **High impact, likely:** requires evidence at the exact boundary, often at more than one level if important side effects exist.
- **High impact, hard to reproduce:** requires fault injection, race-condition testing, rollback checks, or appropriate recovery drills.
- **Low impact, simple path:** lightweight tests, type checks, or code review may suffice depending on team policy.
- **Frequently changing:** place a fast test loop close to the developer, since regressions easily occur in these areas.
- **Rarely changing but very dangerous:** still likely needs dedicated tests, even if run less frequently or on a schedule.

Do not ask only “which test runs fastest?” while ignoring **detection capability**. An ultra-fast test that completely mocks the most failure-prone part has limited value for integration risks.

## 5. What makes up feedback cost?

“Runs in 2 seconds” is not the full cost of a test. A useful signal must arrive early enough, stay stable, and pinpoint what needs fixing.

| Cost component | Example | Impact |
| --- | --- | --- |
| **Execution time** | 30 ms for a pricing function, several minutes for multi-browser E2E | Developers wait for results before continuing |
| **Environment setup** | Starting DB/containers, seeding data, configuring permissions | More complex CI, risk of diverging from real environment |
| **Stability** | Tests occasionally fail due to timing, network, or shared data | Team loses trust or must re-run |
| **Diagnosability** | Failing at a specific `assertEquals` vs. “checkout failed” | Time to locate and fix the bug differs drastically |
| **Maintenance** | UI selectors change, mocks tightly coupled to implementation | Tests break even when public behavior remains correct |
| **Resource cost** | Browsers, databases, parallel pipelines, staging environments | Affects CI speed and budget |
| **Detection delay** | Defect caught only after merge or before release | Larger scope of changes to search through |

This can be expressed simply:

~~~text
Actual feedback cost
  ≈ setup and execution time
    + CI queue wait time
    + reading/diagnosis time on failure
    + rerun and maintenance cost
~~~

This is a conceptual sketch, not an exact statistical formula. A slower test sometimes **saves more effort** if it significantly reduces escaped defects or verifies a risk that is very hard to catch at a lower level.

### Speed and reliability must be considered together

A test that passes in 1 minute with many false negatives is less valuable than a 3-minute test observing the real boundary. Similarly, tests that fail randomly can condition a team to ignore alerts, degrading the evidence value of the entire pipeline.

## 6. Java example: testing pricing rules at the unit level

Suppose orders use integer VND. Confirmed policy for this example:

- Unit price is non-negative; quantity per line must be positive.
- Subtotal is computed as `unit price × quantity`; `long` overflow must throw an error rather than wrap around.
- VIP customers receive **10% off the subtotal** when subtotal is **1,000,000 VND or more**.
- Discount is the integer quotient `subtotal / 10`, equivalent to rounding down to whole VND; do not silently apply another rounding mode.

This is an **assumed rule for the lesson**, not the default rule for every store.

~~~java
import java.util.List;
import java.util.Objects;

record OrderLine(long unitPriceVnd, int quantity) {}

final class PriceCalculator {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    private PriceCalculator() {}

    static long amountDueVnd(List<OrderLine> lines, boolean vip) {
        Objects.requireNonNull(lines, "lines");

        long subtotal = 0L;
        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            if (line.unitPriceVnd() < 0 || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }

            long lineTotal = Math.multiplyExact(
                    line.unitPriceVnd(), (long) line.quantity());
            subtotal = Math.addExact(subtotal, lineTotal);
        }

        if (vip && subtotal >= VIP_THRESHOLD_VND) {
            long discount = subtotal / 10;
            return subtotal - discount;
        }
        return subtotal;
    }
}
~~~

This unit is pure computation: no database connections, no HTTP calls, no real-time clock access. Therefore, **unit testing is the right place** to probe many boundary values, arithmetic properties, and data errors.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class PriceCalculatorTest {
    @Test
    void appliesVipDiscountAtExactThreshold() {
        assertEquals(900_000L,
                PriceCalculator.amountDueVnd(
                        List.of(new OrderLine(1_000_000L, 1)), true));
    }

    @Test
    void doesNotDiscountBelowThreshold() {
        assertEquals(999_999L,
                PriceCalculator.amountDueVnd(
                        List.of(new OrderLine(999_999L, 1)), true));
    }

    @Test
    void computesMultipleLinesWithoutDiscount() {
        long amount = PriceCalculator.amountDueVnd(
                List.of(new OrderLine(120_000L, 2),
                        new OrderLine(30_000L, 1)),
                false);
        assertEquals(270_000L, amount);
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceCalculator.amountDueVnd(
                        List.of(new OrderLine(50_000L, 0)), false));
    }

    @Test
    void detectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> PriceCalculator.amountDueVnd(
                        List.of(new OrderLine(Long.MAX_VALUE, 2)), false));
    }

    @Test
    void roundsDownDiscountByContract() {
        assertEquals(900_005L,
                PriceCalculator.amountDueVnd(
                        List.of(new OrderLine(1_000_005L, 1)), true));
    }
}
~~~

The last test checks an intentional outcome: `1,000,005 / 10 = 100,000` under integer division, leaving `900,005` due. If actual policy is 10% off followed by rounding the total under another rule, **both the specification and the test must change**, rather than assuming the current calculation is always right.

### Evidence this unit test suite provides

**Can claim:** for the tested inputs, the function computes the amount due according to the assumed policy, rejects zero quantity, and detects overflow in the tested multiplication.

**Cannot yet claim:** the HTTP endpoint sends the right JSON, the DB saves accurately, clients use the right currency unit, the gateway does not charge twice, permissions are enforced, or the application runs properly after deployment.

Precisely because its limits are clear, unit testing lowers feedback cost without creating a **false sense of security**.

## 7. When integration tests are needed: real data boundaries are the source of risk

An application can calculate prices accurately yet still fail when persisting:

- The DB schema uses a column smaller than the `long` range, causing errors or data loss.
- A transaction partially commits: the order is created while payment status remains un-updated.
- Two requests sharing an idempotency key create two records due to a missing unique constraint.
- The ORM maps `null`, enums, or timestamps contrary to the contract.
- A query filters by owner incorrectly, letting a user read someone else's order.

These issues require testing against **real adapters, schemas, and data constraints or trustworthy equivalents**, not just a mock repository.

### Integration test scenarios for the order repository

Suppose the repository has `createIfAbsent(idempotencyKey, payload)`. The contract to verify:

1. Creating with a new key: writes **one** valid order.
2. Retrying with the same key and same payload: returns the same logical outcome, does not create a second order record.
3. Calling with the same key but a different payload: rejects per policy, does not silently overwrite the old order.
4. Two near-concurrent calls: database constraints ensure a consistent result.
5. Failure mid-transaction: uncommitted steps roll back according to contract.

**Important note:** a database unique constraint **only helps guarantee uniqueness of database records**. It does not by itself prove that a payment gateway request was sent exactly once. If payment occurs outside the DB transaction, provider idempotency contracts, durable state, and reconciliation mechanisms are needed.

Why not use only mocks? A mock can be configured with “if called a second time, return the old record”, but it will not catch a missing index, an unsuitable isolation level, or column mapping errors in the real database.

### Infrastructure tests must be isolated and repeatable

A good integration test should have:

- A test database with **the same engine type and relevant migrations/schema**, or clearly documented limits of an alternative engine.
- Independent test data; no reliance on leftover data from prior tests.
- Rollback/cleanup rules preventing parallel tests from overwriting each other.
- Dependency timeouts and clear failure outcomes.
- Reproducibility on developer machines and CI within an appropriate environment scope.

Using Testcontainers or a containerized database is a means to **increase realism**, not automatic proof that every production configuration matches. Check differences in versions, privileges, collation, time zones, and networking.

## 8. Contract tests: checking both sides share the same promise

A system can have green unit and integration tests yet still break a **consumer** because the provider renamed `totalVnd` to `amountDueVnd`, added a new enum value, or changed error codes.

**Contract tests** focus on the interactions agreed upon by the parties:

| Aspect to verify | Example |
| --- | --- |
| Valid request | `POST /orders` accepts `items` and idempotency key in the expected format |
| Success response | Contains `orderId`, `amountDueVnd` in the agreed unit, and valid `status` |
| Types and nullability | `amountDueVnd` is an integer in VND, does not unexpectedly turn into a string |
| Published errors | Not-found differs from infrastructure error; error codes remain stable |
| Version compatibility | Older consumers can still parse responses when the provider upgrades |
| Authorization boundary | Does not return data for orders the caller is not authorized to access |

Contract tests can run on the provider side, consumer side, or both; consumer-driven contracts express interactions that are **actually used**. If a contract file is generated solely from provider code without checking how consumers use it, assumptions about data meaning can still be missed.

### Contract scope example

~~~json
{
  "orderId": "OD-123",
  "amountDueVnd": 900000,
  "status": "PAID"
}
~~~

Checking that the JSON contains all three fields is only part of the contract. It is also necessary to verify that **`amountDueVnd` means the post-discount amount**, that `PAID` only appears when payment evidence exists per contract, and that new statuses are handled safely by consumers.

Contract tests do not replace E2E when risks involve cookies, routing, CORS, security configuration, or multi-step UI journeys. Conversely, a passing E2E test does not exercise every schema variant.

## 9. E2E: use sparingly for high-risk journeys and junctions

An **E2E test** typically initiates a real journey from a user or API entry point through to an observable outcome across multiple configured components.

Example “successful order placement” journey:

~~~mermaid
flowchart LR
    A["Client submits order"] --> B["API authentication & validation"]
    B --> C["Price calculation"]
    C --> D["Persist order state"]
    D --> E["Test payment gateway"]
    E --> F["Record outcome"]
    F --> G["Client views confirmation"]
~~~

A key E2E scenario can verify that an authenticated user submits a valid cart, the final amount is displayed accurately, the system calls the test payment gateway, and the order status observed in the UI matches the persisted outcome.

Why not write **hundreds of E2E tests for every price threshold**?

- Each test must spin up multiple parts, consumes resources, and usually runs slower.
- On failure, the cause could be pricing logic, auth, routing, DB, gateway, browser, or environment.
- UI tests break easily on selectors or timing even when pricing rules have not changed.
- Boundary cases can be tested faster and explained more clearly in unit/component tests.

Keep **a few high-value journeys** at the E2E level, and push formula variations, validation errors, and boundary cases down to lower levels. The exact number of E2E tests depends on risk and operational capacity, with no fixed percentage.

### Conditions for reliable E2E tests

- Input data and expected outcomes are controlled.
- Synchronize on real events/outcomes rather than fixed `sleep` durations whenever possible.
- Use authorized test environments and accounts; never accidentally trigger real payments.
- Include logs, request IDs, or appropriate screenshots/artifacts to pinpoint failure locations.
- Isolate state across parallel tests, limit retries, and distinguish flakiness from product defects.

Tests that fail randomly should not be “fixed” by infinite retries and then treated as sufficient green evidence. Investigate race conditions and environment issues.

## 10. Security, performance, and resilience risks need specialized measurement

Non-functional defects can matter more than minor UI bugs yet are hard to detect with ordinary functional tests.

### Security and authorization

A unit test can verify that a policy function `canReadOrder(userId, order)` rejects non-owners. But to prove the API **actually enforces the permission check**, an HTTP/integration test with two accounts and an order not belonging to the caller should be run.

Risks like SQL injection, file handling, secrets in logs, data leaks on exceptions, or tenant isolation require testing and review at real boundaries, backed by suitable organizational tooling. Unit tests on field names are not enough to conclude the system is secure.

### Performance

A unit test of a pricing function running in 1 ms does not prove the API handles concurrent load. You must define targets (such as latency percentiles, throughput, error rates), traffic models, and an environment sufficiently close to the conditions being evaluated.

A single benchmark result does not automatically predict production behavior if datasets, caches, networks, and configurations differ. A performance regression test is only meaningful when comparison conditions are stable and targets are stated.

### Resilience and consistency

To test “a timeout after the gateway has processed the charge does not cause double charging”, you must simulate **failure at the exact point** and verify the outcome against durable state and the test gateway per contract. This can be an integration or fault-injection test without driving a full browser.

What must be observed is the **business invariant**: each logical operation yields a consistent payment outcome, retries do not cause unauthorized side effects, and reconciliation exists if the state is uncertain.

## 11. Case study: allocating tests for a checkout flow

Suppose a Java system consists of:

- `PriceCalculator` computing amounts from the cart.
- `CheckoutService` orchestrating authentication, pricing, order status updates, and payment.
- `OrderRepository` persisting to a DB with transactional constraints.
- `PaymentGateway` calling the payment partner with an idempotency key.
- An HTTP API and customer UI.

Prominent risks: wrong pricing, duplicate order records, duplicate charges, leaking other users' orders, and broken payment paths.

### Allocation table with rationale

| Risk/expectation | Primary test level | Required evidence | Need another level? |
| --- | --- | --- | --- |
| VIP at exact threshold, negative price, overflow | **Unit** | Return values and exceptions at boundary values | One integration test confirming prices pass through API without unit mismatch |
| Missing request fields, wrong data types | **Component/API** | Status, error codes, validation before side effects | Contract test if independent clients exist |
| Querying by `ownerId` accurately, no order leaks | **Integration/API** | Real outcome with two accounts; DB filters properly | May add security review/appropriate security tests |
| Idempotency key creates one logical order | **DB integration** | Unique constraint and durable state under concurrent calls | Gateway and full-flow retry tests |
| Timeout after gateway receives charge command | **Integration/fault injection** | Verify no uncontrolled duplicate side effects | One E2E critical failure journey if needed |
| Provider renames JSON field | **Contract** | Both old/new clients parse during support window | API serialization test with real configuration |
| User places an order from the UI | **E2E** | Journey runs through to final state | Separate unit tests for pricing variants and validation |
| Many concurrent requests cause overload | **Load/performance** | Latency distribution and error rate under load model | Unit tests cannot substitute |

The table shows **each risk placed where detection is most effective**, rather than pushing everything to E2E. Some risks require evidence at **two complementary levels**, because one level proves the rule while the other proves components uphold the contract at boundaries.

### Example: one defect, three perspectives

**Defect:** the user receives an invoice for 900,000 VND, but the system sends 1,000,000 VND to the gateway.

- `PriceCalculator` unit tests may pass: the function correctly returns `900000`.
- A `CheckoutService` component test with a fake `PaymentGateway` can catch that the service passed the subtotal instead of the discounted amount to the gateway.
- Integration or contract tests may be needed if the bug lies in the adapter's data or currency-unit mapping.

Therefore, when tests pass yet defects still occur, do not immediately conclude “we need more E2E tests”. Identify the **boundary across which the wrong expectation is passed** and add evidence right there.

## 12. Reading a risk matrix and deciding test levels

A process that can be applied right in code review:

1. **State the behavior that must hold:** “When an order is paid, the amount sent to the gateway equals the final policy-calculated amount.”
2. **List how it can go wrong:** formula, mapping, DB schema, retry, missing authorization, configuration.
3. **Assess the risk:** impact, likelihood, user blast radius; flag past failures.
4. **Find the earliest detection boundary:** unit for formulas, component for orchestration, integration for DB/gateway, contract for clients, E2E for journeys.
5. **Check evidence gaps:** what are fakes/mocks assuming? Which parts only run for real in production?
6. **Choose execution cadence:** fast tests on every edit/PR; heavy tests at suitable gates before release or on a risk-based schedule.
7. **Note test limits:** what green tests prove and what other verification is still needed.

To avoid picking tests by intuition, use a short decision table:

| Question | If “Yes” | Suggestion |
| --- | --- | --- |
| Can pure rules be separated from I/O? | Inputs can be passed and results observed directly | Start with unit tests |
| Does the defect depend on serializer, schema, transaction, or broker? | A real boundary needs checking | Integration or contract test |
| Does the defect only surface when multiple steps/routing/auth sessions combine? | A complete journey is needed | Representative E2E test |
| Does risk lie in load, permissions, infra failure, or concurrency? | Conditions differ from a simple happy path | Specialized/fault-injection testing at the appropriate level |
| Do failing tests clearly pinpoint the cause? | No | Improve observability, test slicing, and test data |

This is a **decision-support table**, not an absolute algorithm. Each team must weigh feedback time, tooling, architecture, and acceptable risk.

## 13. Structuring feedback loops: fast first, thorough at the right gates

A commonly useful organization is **layered feedback**:

~~~text
On the developer machine:
  Static checks + relevant unit tests
          ↓ fast feedback
On pull request:
  Unit + relevant component + contract + integration tests
          ↓ confirm changed boundaries
Before release / scheduled or conditional:
  Critical-journey E2E + appropriate security/performance/resilience tests
          ↓ strengthen evidence in near-production environment
After deployment:
  Monitoring, canary/smoke tests, alerts, and rollback plan
~~~

This layout is a **reference pattern**, not a rule that E2E tests may only run before release. A critical and stable E2E test can run on every PR; heavy load tests can run on a schedule or ahead of major infrastructure changes.

### Illustrative feedback budget example

Suppose a team wants basic signals within a few minutes:

| Loop | Hypothetical team target | Priority |
| --- | --- | --- |
| Developer local run | Seconds to ~1 minute | Relevant tests, boundary errors, and direct diagnostic info |
| Pull request | A few minutes | Catch major regressions and changed-boundary bugs |
| Extended pipeline | Longer window per internal SLA | Critical journeys, cross-version, load, or fault injection |
| Post-deployment | Continuous or at appropriate cadence | Real-world errors, health metrics, and business correctness |

This is a **planning example**, not measured data or mandatory thresholds. If integration tests currently take too long, split independent tests, parallelize safely, or improve data/environment setup rather than dropping high-risk tests just to meet CI time targets.

### Change-based test selection has a limit

Running only “affected tests” via a dependency graph saves time, but you must be confident the graph captures **runtime contracts, configuration, migrations, and indirect dependencies**. When changing schemas or shared logic, a broader test run is necessary.

## 14. Test doubles, mocks, and fakes: speeding up yet easily masking bugs

Mocks and fakes help control inputs, simulate errors, and speed up feedback. They are useful for testing **orchestration or isolated logic**. However, if a test double guarantees something the real system **does not guarantee**, passing tests can be misleading.

Example:

~~~java
interface PaymentGateway {
    PaymentResult charge(String idempotencyKey, long amountVnd);
}

record PaymentResult(String reference, boolean accepted) {}
~~~

In a component test, a fake gateway can record the amount received to verify `CheckoutService` passes the right value. Yet the fake does not prove:

- Whether the real gateway expects VND or minor currency units.
- Whether timeouts happen before or after the real gateway creates a transaction.
- How long and at what scope the real gateway guarantees idempotency.
- Whether the SDK maps error statuses and payment details properly.

**Usage rule:** mock where it keeps tests clear and fast; for dangerous assumptions at real boundaries, add contract/integration tests using an appropriate test environment.

Furthermore, verifying every internal call in exact execution order can couple tests too tightly to implementation. When refactoring preserves public behavior, such tests break unnecessarily. Prefer asserting **outputs, state, and interactions that are genuinely part of the contract**.

## 15. Coverage and metrics do not substitute for evidence quality

**Code coverage** shows which parts of the code executed during tests, typically at line or branch level. It is helpful for spotting untouched areas, yet **does not prove tests have accurate assertions or cover critical risks**.

Example:

~~~java
@Test
void testPriceWithoutMeaningfulAssertion() {
    PriceCalculator.amountDueVnd(
            List.of(new OrderLine(1_000_000L, 1)), true);
    // Executes many lines without verifying the expected amount.
}
~~~

This test increases line coverage even though it never checks that the discount is right. Conversely, a handful of well-chosen boundary tests can protect a critical business rule far better than many tests that merely invoke methods.

| Metric | Useful for asking | Must NOT be inferred |
| --- | --- | --- |
| Line/branch coverage | Which code areas/branches have not been executed? | “100% means zero bugs” |
| Mutation score | Do tests catch certain deliberate wrong changes? | “No bugs can exist outside the applied mutants” |
| Pipeline duration | Do signals arrive fast enough? | “Faster means better” |
| Flaky rate | Are results consistently repeatable? | “Every failure is an environment glitch” |
| Escaped production defect rate | Which risks lack pre-release evidence? | “Zero bug reports mean perfect tests” |
| Test count | Is automation scope growing or shrinking? | “More tests mean higher quality” |

A metric is useful when viewed alongside **risk, code type, environment scope, and trends over time**. Developers should not be evaluated solely by test count or a coverage number.

### The flaky test problem

A flaky test can produce different results on the same code due to uncontrolled conditions such as timing, shared data, concurrency, network, or execution order. It wastes team effort and gradually desensitizes people to failures.

The remedy should be **reproduce, isolate, find the root cause, and fix synchronization or test data**, rather than auto-retrying until green. If a test must be quarantined temporarily, record the risk and fix plan so the lost evidence area is not forgotten.

## 16. Tests must catch bugs and also enable fast fixes

Feedback cost does not end when a pipeline turns red. A failure can produce:

- **Clear signal:** `expected 900000 but was 1000000` in a threshold pricing test.
- **Opaque signal:** E2E reports “payment confirmation missing” after ten minutes, when the real cause is a wrong VIP condition.

For a formula defect, unit tests pinpoint well. For real connection defects, integration tests provide better evidence than mocks. Properly allocating test levels is therefore also a way to improve **diagnosability**.

A good test needs:

1. A name expressing behavior and input conditions.
2. Expectations independent of the implementation under test.
3. Meaningful test data representative of boundary values.
4. Controlled time and shared state.
5. Failure messages sufficient to reproduce without leaking sensitive data.
6. Intentional retry limits that do not mask unstable outcomes.

A slightly slower test that clearly exposes a critical bug is more valuable than a fast test that only says “something went wrong”.

## 17. Common misconceptions

**“Higher test levels always provide stronger evidence for every risk.”** E2E observes many components, but unit tests are usually sharper and more effective for formulas and boundary values.

**“Lots of unit tests are enough.”** Unit tests do not prove database schemas, serialization, real endpoint permissions, or external side effects.

**“One green E2E means the whole flow cannot fail.”** A single happy-path journey does not cover errors, concurrency, timeouts, unusual data, or alternate user actions.

**“If the mock passes, the real integration gateway will definitely work.”** Test doubles reflect the author's assumptions; critical assumptions must be verified at real boundaries.

**“Higher coverage always means higher quality.”** Coverage only describes executed code; missing or wrong assertions do not become right because coverage is high.

**“Every test must run on every commit.”** A pipeline can be tiered by risk and feedback latency, with additional gates before release or on a schedule.

**“Simply deleting slow tests makes a better pipeline.”** You must evaluate the risk being detected and look for ways to make tests reliable, isolated, and faster.

**“Just retry flaky tests until green.”** Retries can mask concurrency bugs, shared data issues, or infra flaws; investigate the root cause.

**“Every bug should be reproduced with E2E.”** Reproduce at the lowest level that expresses the cause, adding boundary tests where needed.

**“Green tests mean it is safe to deploy.”** You must still evaluate environment, data migrations, rollback capability, production observability, and out-of-scope risks.

## 18. Practice exercises

### Exercise A — Choosing test levels

For each scenario below, choose the **primary** level, state **what to assert**, and note **evidence limits**:

1. VIP customers get a discount when the subtotal is **exactly** 1,000,000 VND.
2. Two concurrent requests with the same idempotency key create only one logical order record.
3. The API changes the type of `amountDueVnd` from integer to string, breaking decoding on older apps.
4. A logged-in user cannot view an order belonging to another account.
5. A payment call times out after the gateway creates the transaction; retrying must not cause duplicate side effects.
6. The checkout page fails to show the confirm button after a routing change.
7. Under high load, 99% of requests must finish within the latency limit set by the product.

### Exercise B — Interpreting evidence

A team has 2,000 passing unit tests, 95% line coverage, no database integration tests, and just changed the schema of the `amount_due` column. What will you:

- Conclude?
- Not yet be able to conclude?
- Prioritize adding as three test cases or scenario groups before release?
- Do to keep feedback fast while still verifying the real schema?

### Exercise C — Designing a matrix for a change

A pull request changes the VIP discount policy and updates the JSON response from `totalVnd` to `amountDueVnd`. Build a matrix of **risk → test level → input → expectation → limits**. It must include threshold tests, legacy consumer tests, and a payment failure case.

## 19. Self-check questions

1. Why might the same business requirement need both unit tests and integration tests, even though both check the same “feature”?
2. How can you select test levels without defaulting to “whichever is easiest to write” or “everything must be E2E”?
3. What are the limits of a 1–3 qualitative risk score? Why shouldn't the product of those scores be treated as true probability?
4. A mock repository returns valid data, yet the real database violates a unique constraint. Which test should catch this?
5. What is a contract change that leaves backend tests passing yet breaks an old client?
6. Why does testing `Future.get(timeout)` or an HTTP timeout not prove that work on the remote side has stopped?
7. When is an E2E test more valuable than many unit tests, and when is the reverse true?
8. Can 100% coverage and an assertionless test coexist? What does that say about test evidence?
9. If a pipeline fails intermittently, what should you do before increasing retry counts?
10. Give one way to test a security risk and one way to test a performance risk suited to real boundaries.
11. Why is it necessary to test new consumers against old providers during multi-version rollouts?
12. How should you present the limitations of a test suite to release decision-makers?

## Key takeaways

**Choosing test levels is a decision about what evidence is needed for a specific risk, balanced against cost and feedback latency.** Use unit tests for pure rules and boundary cases; use integration/contract tests for boundaries open to different interpretations; reserve E2E for critical journeys; add specialized testing for security, load, and resilience. A good strategy does not merely keep the pipeline green—it tells developers **what has been verified, what has not, and how early failures will surface**.
