# The Cycle of Writing Code, Receiving Feedback, and Improving Design

**Chapter:** Testing in the SDLC  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why development teams should establish short feedback loops across coding, test execution, and design improvement.
2. Describe the **Red–Green–Refactor** cycle in Test-Driven Development (TDD) and distinguish TDD from test-last testing.
3. Choose appropriate test levels to receive fast feedback while maintaining evidence at integration boundaries and business flows.
4. Write small tests with clear expected results, observable external behavior, and enough independence to support design changes.
5. Use test results to isolate issues, fix root causes, and refactor without altering agreed behavior.
6. Integrate feedback loops into reviews, continuous integration (CI), and team workflows; recognize testing habits that make designs rigid.

## 1. Coding Should Not Be a Long Step Without Feedback

Imagine a developer spending three days building a promotion calculation feature. Only after finishing does the team run the full test suite and discover the system miscalculates right at the promo threshold while breaking compatibility with another API. By then, many changes have piled atop each other; pinpointing which edit caused the bug is hard, and investigation costs climb.

An alternative approach breaks work into small increments:

1. Clarify one specific business rule.
2. Create a check expressing the expected behavior.
3. Run the test and observe the result.
4. Write the minimal code to satisfy the behavior.
5. Rerun the test to receive feedback.
6. Improve code structure once evidence protects the behavior.
7. Rerun related checks and integrate the change.

Each short cycle generates fresh information while change scope remains small. If a test fails, the developer has far less new code to inspect. If it passes, the team holds evidence that a concrete behavior holds under test conditions.

**The cycle of writing code – receiving feedback – improving design** is an iterative rhythm: define behavior, write a check, make a small change, observe outcomes, and refine structure under test protection. This embeds testing into daily development instead of treating testing as a final gate at project end.

## 2. What Makes Up a Short Feedback Loop?

An effective loop combines four tightly connected activities:

| Activity | Question | Outcome |
|---|---|---|
| Understand behavior | What should the product do under specific conditions? | Rules, examples, expecteds, and scope |
| Check | How do we know that behavior is right or wrong? | Executable and observable test |
| Write code | What is the smallest change that makes the test pass? | Code implementing the behavior |
| Improve design | Can structure be made clearer, easier to change, and easier to test? | Cleaner code, tests still guard behavior |

~~~mermaid
flowchart TD
    A["Clarify one behavior"] --> B["Write test for behavior"]
    B --> C["Run test: RED"]
    C --> D["Write minimal code"]
    D --> E["Run test: GREEN"]
    E --> F["Refactor design"]
    F --> G["Rerun tests and related checks"]
    G --> H{"Behavior and structure sound?"}
    H -- "No" --> A
    H -- "Yes" --> I["Commit / CI / integrate"]
    I --> A
~~~

This diagram shows a typical test-first loop. In daily work, teams might start from a reproduced defect, a new acceptance criterion, or a design area needing clarity. What matters is preventing large changes from piling up without feedback.

### 2.1. Multi-Layered Feedback

Not every check needs to run after typing a single line. Pick the right layer for speed and risk:

| Feedback Layer | Examples | Typical Timing | Value |
|---|---|---|---|
| Static | Compiler, formatter, linter, type checker, review | On file save or pre-commit | Catches syntax, type, convention, and structural issues |
| Unit | Pricing functions, permission rules, state transitions | After small edits | Rapid feedback on isolated logic |
| Component | A module with mocked dependencies | During development loop | Checks component behavior and dependency usage |
| Integration/contract | APIs, DBs, message brokers, adapters | After boundary-impacting changes | Catches contract and interaction mismatches |
| System/end-to-end | Cross-system user journeys | Pre-integration/release and CI schedules | Confirms critical business flows |
| Operations | Smoke checks, metrics, alerts, canaries | Post-deploy and in production | Detects issues under live conditions |

Unit tests give the fastest feedback; E2E tests take longer and depend heavily on environments. Therefore, keep many small low-level tests paired with a selective set of high-risk integration/end-to-end scenarios.

## 3. Test-Driven Development: Red – Green – Refactor

**Test-Driven Development (TDD)** is a workflow where the developer writes a test describing expected behavior first, writes code to make that test pass, and then improves structure. TDD is commonly described in three steps:

### 3.1. Red — Create a Failing Test

Write a small test expressing an unimplemented rule. Run it and confirm it fails for the right expected reason.

RED matters because it:

- Proves the test can actually detect missing behavior.
- Confirms the expected condition being checked makes sense.
- Gives developers and analysts a concrete example to discuss.

If the test fails due to a broken import, unstarted environment, or missing fixture, that is not a useful RED. Fix setup issues before proceeding.

### 3.2. Green — Write Minimal Code to Pass

Write the smallest amount of code satisfying the described behavior. Rerun the test and confirm it passes.

GREEN is not an excuse to write sloppy hacks or hard-code answers to pass one example. Code should implement the rule accurately within the defined scope without breaking existing related tests.

### 3.3. Refactor — Improve Structure

Once tests pass, inspect code organization:

- Remove duplication.
- Choose clear, meaningful names for variables, functions, and types.
- Separate responsibilities and cut unnecessary dependencies.
- Clarify boundaries between business rules and infrastructure.
- Reduce shared mutable state and hard-to-control side effects.

Refactoring improves structure **without changing verified behavior**. After every structural edit, rerun tests to catch regressions. If business rules change, that is a behavioral change—update the test basis and tests deliberately rather than calling it a refactor.

## 4. TDD Example: Discount Calculation Rule

### 4.1. Clarify the Basis Before Writing Tests

Suppose the confirmed rule states:

- Code `GIAM10` applies when the item subtotal is **200,000 VND or above**.
- Discount is 10% of the item subtotal.
- Maximum discount is **50,000 VND**.
- Shipping fees are excluded from the discount calculation.
- This example assumes integer VND amounts using agreed rounding rules; taxes and stacked promotions are out of scope.

Verification examples:

| Subtotal | Expected Discount | Reason |
|---:|---:|---|
| 199,999 VND | 0 VND | Just below threshold |
| 200,000 VND | 20,000 VND | Exact threshold |
| 250,000 VND | 25,000 VND | Within valid partition |
| 600,000 VND | 50,000 VND | Hits maximum discount cap |
| 800,000 VND | 50,000 VND | Above maximum discount cap |

### 4.2. Red — Write Tests First

Example in Python and pytest:

~~~python
from discount import discount_for


def test_no_discount_below_minimum():
    assert discount_for(199_999) == 0


def test_discount_applies_at_minimum():
    assert discount_for(200_000) == 20_000


def test_discount_is_capped():
    assert discount_for(800_000) == 50_000
~~~

When the module or function does not yet exist, tests may fail on import. Once a minimal stub module and function exist, run tests to observe failure from wrong return values. A sound test should fail because the behavior is missing, not because the test runner is broken.

### 4.3. Green — Implement Minimal Behavior

A simple implementation:

~~~python
MINIMUM_SUBTOTAL = 200_000
DISCOUNT_RATE_PERCENT = 10
MAX_DISCOUNT = 50_000


def discount_for(subtotal: int) -> int:
    if subtotal < 0:
        raise ValueError("subtotal must not be negative")

    if subtotal < MINIMUM_SUBTOTAL:
        return 0

    discount = subtotal * DISCOUNT_RATE_PERCENT // 100
    return min(discount, MAX_DISCOUNT)
~~~

Upon rerunning, all three tests should pass. Additional tests can check negative inputs, invalid types, and other rules if covered by the agreed basis.

### 4.4. Refactor — Improve While Preserving Behavior

As logic grows, you might separate eligibility checking from discount calculation, or encapsulate promotion rules into a dedicated object with clear responsibilities. Avoid creating abstractions purely to make code look clever.

For instance, if multiple promo codes share capping rules, extract a shared cap helper. After refactoring, boundary and cap tests must still pass. If any fail, inspect your structural change before touching expected values.

### 4.5. Why Does This Example Deliver Good Feedback?

- The exact-threshold test fails if `>` is mistakenly used instead of `>=`.
- The cap test catches implementations computing percentages correctly yet forgetting the ceiling.
- Expected values derive from approved rules, not from the function's current output.
- Pure functions make no network, DB, or system-clock calls, keeping tests fast and repeatable.

This example does not prove the entire checkout feature works. It checks one slice of discount logic; integrations, UI display, persistence, and transactions still require tests at their proper layers.

## 5. How Do Test-First, TDD, ATDD, and BDD Differ?

All these approaches use examples and testing to create clarity, yet differ in focus and participants.

| Approach | Focus | When Are Examples/Tests Created? | Typical Roles Involved |
|---|---|---|---|
| **Test-last** | Write code first, then tests | After implementation | Developer/tester |
| **Test-first** | Define checks before writing code | Prior to code changes | Developer/tester, sometimes BA |
| **TDD** | Red–Green–Refactor loop in small steps | Before each small code increment | Mainly developers, possibly pairing |
| **ATDD (Acceptance Test-Driven Development)** | Align on acceptance criteria via examples before building | Before story development | Product/BA, tester, developer |
| **BDD (Behavior-Driven Development)** | Describe behavior in shared language, often Given–When–Then | During discovery and before/alongside coding | Product/BA, tester, developer |

ATDD and BDD align teams on business behavior; TDD operates at code-design and small-unit levels. They reinforce one another:

1. Product, testers, and developers align on acceptance examples.
2. Developers break rules into unit tests.
3. Code is written via Red–Green–Refactor.
4. CI runs unit, contract, and appropriate integration tests.
5. The team verifies acceptance scenarios on the integrated build.

### 5.1. Given–When–Then Example

~~~gherkin
Feature: Applying a discount code

  Scenario: Applying code at exact minimum threshold
    Given the cart item subtotal is 200000 VND
      And promo code GIAM10 is valid
    When the buyer applies code GIAM10
    Then the discount is 20000 VND
      And the discount base excludes shipping fees
~~~

Scenarios articulate business language. Developers can back them with multiple detailed unit tests underneath; not every Given–When–Then sentence needs to become a slow E2E test.

## 6. Designing Tests for Useful Feedback

A test can run blazingly fast yet still fail to produce trustworthy feedback. Test quality rests on expected results, isolation, data, stability, and failure diagnosability.

### 6.1. Tests Must Check Meaningful Behavior

Prioritize verifying outcomes that users or dependent components rely upon:

- Return values or public state.
- Persisted records conforming to contracts.
- Events emitted with accurate payloads.
- Access granted or denied properly.
- Side effects occurring the exact expected number of times.

Avoid over-relying on implementation details like internal variable names, helper call counts without contractual meaning, or class layouts liable to change during refactoring. Tests coupled to internals break when refactoring even though behavior stayed intact, discouraging design improvements.

### 6.2. Small, Independent, and Repeatable Tests

A good test typically:

- Has one clear purpose, checking one behavior or cohesive set of conditions.
- Prepares its own data, independent of other test execution order.
- Avoids arbitrary sleeps or flaky external services unless necessary.
- Cleans up state afterward.
- Has clear expected results and readable failure messages.
- Reruns consistently with identical data.

For example, rather than sleeping a fixed 10 seconds waiting for an event, poll for the condition up to a defined deadline, logging timeouts and traces if exceeded. Never hide race conditions behind long sleeps.

### 6.3. Controlling Test Data and Test Oracles

Test data must reflect realistic conditions and be reproducible. Test oracles must be independent of the logic under test. For discount rules, expected values come from the approved spec—never call the discount function itself to compute the expected value you assert against.

When testing money, timestamps, or decimals, align on units, precision, time zones, and rounding rules. Generate unique IDs so parallel test runs do not overwrite each other's state.

## 7. Improving Design Through Test Feedback

Tests do more than catch bugs. Friction encountered while writing or running tests often reveals design flaws.

### 7.1. Signs of Hard-to-Test Design

- A single function queries DBs, calls external APIs, calculates business rules, and sends emails.
- Results rely on the live system clock or hard-to-control environment variables.
- External dependencies cannot be swapped for adapters or test doubles.
- Multiple tests share one database or account whose state is hard to clean up.
- One minor change breaks dozens of tests because tests know too many internals.
- No observation points exist to verify side effects or state.
- Business logic is tangled with HTTP handling, SQL queries, and UI formatting.

These signs do not automatically mean code produces wrong outputs, yet they warn that change and debugging costs will run high.

### 7.2. Improving by Separating Responsibilities

For example, a monolithic payment function can be split into:

- **Payment policy:** defines business rules and valid states.
- **Payment service:** orchestrates workflows and transactions.
- **Gateway adapter:** communicates with the external provider.
- **Repository:** reads and persists state.
- **Notification publisher:** emits alerts or events once state permits.

Clear boundaries allow testing business rules with direct inputs, swapping gateways for fakes/mocks when appropriate, and using integration tests to check the real adapter against a sandbox.

### 7.3. Dependency Injection and Test Seams

Dependency injection supplies dependencies from outside rather than hard-coding instantiation inside a function, creating controlled substitution points for testing.

~~~python
class CheckoutService:
    def __init__(self, payment_gateway, order_repository):
        self.payment_gateway = payment_gateway
        self.order_repository = order_repository

    def pay(self, order_id, amount):
        result = self.payment_gateway.charge(order_id, amount)

        if result.status == "APPROVED":
            self.order_repository.mark_paid(order_id, result.transaction_id)

        return result.status
~~~

In unit/component tests, inject fake gateways and fake repositories to simulate `APPROVED`, `DECLINED`, or timeouts, then check state updates. Separate integration tests verify the real adapter and repository.

Avoid creating abstractions just to mock everything. Stable, pure, inexpensive dependencies can be used directly. Introduce seams only when they separate responsibilities, control conditions, or isolate costly dependencies.

### 7.4. Controlled Refactoring

A safe refactoring workflow:

1. Ensure existing tests pass and have valid expecteds.
2. Pick one small structural change, such as renaming, extracting a function, or shifting responsibility.
3. Apply the change.
4. Rerun the closest tests.
5. Run broader related tests if the change touches multiple components.
6. Review the diff to confirm no unintended behavioral shifts slipped in.
7. Repeat step by step rather than launching a massive unverified rewrite.

If tests fail during refactoring, stop expanding edits and investigate. The refactor may have altered behavior, tests may rely on internals, or the environment may be flaky.

## 8. Team-Level Feedback: Reviews and Continuous Integration

Local developer loops must connect to whole-team feedback.

### 8.1. Before Committing

Developers can run:

- Formatting and linting.
- Type checking/compilation.
- Relevant unit tests.
- Appropriate component or contract tests.
- Automated secret scanning and security rules if configured.

The aim is catching issues early while context is fresh in the author's mind. Record executed tests and outcomes for high-risk changes.

### 8.2. Pull Requests and Code Review

An easily reviewable pull request typically:

- Has focused scope and explains behavioral changes.
- Links to requirements or defects.
- Adds tests for new behavior and regression tests for bug fixes.
- States which tests ran, in what environment, and any limitations.
- Avoids mixing large refactors with unrelated business edits when separable.

Reviewers should inspect test quality too: do expecteds match the basis, can tests fail when behavior breaks, are there data/order dependencies, and do tests poke too deeply into internals?

### 8.3. Continuous Integration (CI)

CI automatically integrates changes and runs configured checks. An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build and static checks"]
    B --> C["Unit tests"]
    C --> D["Component / contract tests"]
    D --> E["Integration tests"]
    E --> F["Key E2E / appropriate non-functional checks"]
    F --> G{"Mandatory gates pass?"}
    G -- "No" --> H["Report failure, fix, and rerun"]
    H --> A
    G -- "Yes" --> I["Review / merge per workflow"]
~~~

Not every pipeline needs to run all tests on every commit. Tier checks by duration and risk: run unit tests frequently; run integration/E2E on demand or schedule. Still, mandatory gates must be clear, and critical failures must never be bypassed merely to turn CI green.

### 8.4. Keeping Feedback Fast and Trustworthy

If pipelines take hours or tests flake, teams start ignoring signals. Improve by:

- Running fast, stable checks first and expensive ones later.
- Running isolated tests in parallel when infrastructure allows.
- Using build/artifact caches safely without skewing correctness.
- Flagging flaky tests with owners and fix deadlines; never leave them quarantined forever.
- Providing clear logs, test IDs, and artifacts so developers see exactly what failed and why.
- Tracking feedback duration, flaky rates, and pipeline recovery times.

## 9. TDD Is Not Equally Suited to All Types of Work

TDD excels when rules map cleanly to inputs and outputs—such as calculations, validations, state transitions, and data processing. Other areas require different approaches or combinations.

| Type of Work | Suitable Approach | Reason |
|---|---|---|
| Calculations, stable business rules | Unit TDD | Clear expecteds, fast feedback |
| Integration APIs/adapters | Test-first + contract/integration tests | Requires checking real contracts and communication |
| UI and user experience | Prototypes, usability tests, acceptance examples | Many expectations require user observation and feedback |
| Exploring unclear requirements | Example mapping, exploratory testing, business syncs | Basis too fluid for detailed tests upfront |
| Performance and load | Define targets, workload models, performance tests | Needs representative load and environment |
| Hardware/device-dependent systems | Simulation, hardware-in-the-loop, physical checks | Unit tests cannot fully simulate physical behavior |
| Technical research or spikes | Controlled experiments, prototypes, learning criteria | Initial goal is reducing uncertainty |

Do not force TDD onto problems lacking clear expected outcomes. Start with requirement clarification, prototypes, or exploratory checks; once behavior settles, add automated tests at appropriate layers.

## 10. Anti-Patterns That Undermine Feedback Loops

| Anti-Pattern | Problem | Improvement |
|---|---|---|
| Writing tests solely for coverage | Executes code paths without checking right behavior | Write assertions tied to requirements and risks |
| Tests passing even without implementation | Fails to prove test detects missing behavior | Verify tests fail for the right reason before coding |
| Testing only happy paths | Misses boundaries, errors, and abnormal states | Analyze conditions, boundaries, decision tables, failure paths |
| Mocking every dependency | Tests reflect mock assumptions rather than real contracts | Supplement with contract and integration tests |
| Tests coupled to private methods | Structural refactors break tests even when behavior holds | Check behavior via meaningful interfaces |
| One test checking too many things | Hard to isolate failures, bloated setup | Split into small tests per condition or behavior |
| Editing expecteds to pass without checking basis | Masks defects by rubber-stamping broken behavior | Cross-check requirements and record change decisions |
| Ignoring flaky tests | Erodes warning signals and trust in CI | Investigate root causes, isolate data, assign owners and deadlines |
| Huge refactors between check points | Hard to isolate what broke when failures occur | Break refactoring into small steps, running tests after each |
| Running tests only locally | Misses integration, config, and shared environment bugs | Use CI and tiered tests by risk |

## 11. Measuring Feedback Loop Effectiveness

No single metric proves a team runs feedback loops well. Examine multiple angles:

| Metric | Question It Helps Answer | Limitation |
|---|---|---|
| Time from change to test result | Do developers get fast feedback? | Fast does not guarantee test quality |
| Flaky test rate | How many runs produce unstable outcomes? | Must separate test, environment, and product causes |
| Time to resolve CI failures | Does the team restore broken signals quickly? | Never disable tests just to improve the metric |
| Defect leakage | Are issues escaping to later stages or production? | Depends on definitions and detection channels |
| Time from detection to fix verification | Does the defect resolution loop flow smoothly? | Affected by environment access and priorities |
| Post-change regression rate | Do edits frequently break existing behaviors? | Needs context on change type and test scope |

The aim is not maximizing test counts or forcing every loop under an arbitrary time cap. The aim is delivering feedback fast enough, reliable enough, and close enough to changes that the team fixes issues before they spread.

## 12. Practice Exercises

### Exercise 1 — Complete a Red–Green–Refactor Cycle

**Scenario:** A shipping-fee function. Confirmed illustrative rules:

- Orders with item subtotal of 300,000 VND or above get free shipping.
- Below 300,000 VND, shipping fee is 20,000 VND.
- Subtotal cannot be negative.

Tasks:

1. Write three tests for below threshold, exact threshold, and negative input.
2. Describe the RED result to observe.
3. Write minimal code to reach GREEN.
4. Propose a reasonable refactor and tests to rerun.

**Suggested answer:**

~~~python
def test_shipping_fee_below_threshold():
    assert shipping_fee_for(299_999) == 20_000


def test_shipping_fee_at_threshold():
    assert shipping_fee_for(300_000) == 0


def test_negative_subtotal_is_rejected():
    with pytest.raises(ValueError):
        shipping_fee_for(-1)


def shipping_fee_for(subtotal):
    if subtotal < 0:
        raise ValueError("subtotal must not be negative")
    if subtotal >= 300_000:
        return 0
    return 20_000
~~~

RED: initial tests fail because the function does not exist or lacks the rule. GREEN: all three pass. Refactor could extract constants for threshold and fee, or clarify function naming; rerun the full suite to confirm behavior stays unchanged. In real code, import `pytest` and organize test/implementation modules properly.

### Exercise 2 — Diagnose Unhelpful Feedback

**Scenario:** An automated test fails after refactoring. Its assertion checks a private method that was removed, yet the user flow returns the exact right result.

Determine:

1. Was the test guarding behavior or implementation details?
2. Should you delete the test immediately?
3. How should you rewrite it to still protect the requirement?

**Suggested answer:**

The test depended on implementation details. Do not delete it blindly; first identify the requirement it originally guarded. Rewrite it against a public interface or meaningful outcome—for example, calling the service with inputs and asserting outputs/side effects. If the private method held high-risk standalone logic, extract it into a clear module/function and test via its interface.

### Exercise 3 — Pick Feedback Layers

**Scenario:** A team adds an order-confirmation email feature. Propose which tests run in the fast developer loop, which run in CI, and which need a sandbox.

**Suggested answer:**

- Unit: template rendering, recipient selection rules, send conditions.
- Component: service consuming order events and deciding to send exactly once via a fake provider.
- Contract: email provider request, auth, mapping, and response schemas.
- Integration/sandbox: sending test emails, callbacks, quotas, and provider errors.
- Key E2E: placing a test order and verifying notification status across the flow.

Avoid emailing real customers during tests; use sandboxes, test addresses, and data controls.

## 13. Self-Check Questions

**Question 1.** What are the three steps of Red–Green–Refactor?  
**Answer:** Write a test that fails because behavior is missing; write minimal code to make it pass; improve structure and rerun tests to guard behavior.

**Question 2.** Why confirm the test fails for the right reason in the RED step?  
**Answer:** If a test fails from broken imports, environments, or setup, it has not proven it detects missing behavior.

**Question 3.** Can refactoring change expected results?  
**Answer:** Refactoring preserves behavior. If expected results change, an approved requirement change basis is needed and tests must be updated intentionally.

**Question 4.** Does TDD replace integration and end-to-end testing?  
**Answer:** No. TDD guides small-step logic development; contracts, integrations, and end-to-end flows still require evidence at their respective layers.

**Question 5.** Why do tests tightly coupled to private methods hinder design improvement?  
**Answer:** Tests break whenever internal structure shifts even if external behavior holds, making refactoring costly and triggering false alarms.

**Question 6.** When a test flakes, should we ignore it just to keep CI green?  
**Answer:** No. Identify root causes, assign an owner and deadline; flaky tests erode trust in feedback.

## Key Takeaways

The cycle of writing code, receiving feedback, and improving design helps teams work in small increments, catch deviations early, and keep code structures maintainable. In TDD, **Red** proves tests detect missing behavior, **Green** implements minimal behavior, and **Refactor** improves structure while preserving confirmed behavior.

Effective feedback loops demand tests with trustworthy expecteds, reproducible data, fitting scope, and clear failure diagnosis. Fast unit tests power the local loop; contract, integration, E2E, and CI checks add evidence across broader boundaries. When writing tests reveals awkward design, treat that signal as an invitation to separate responsibilities and manage dependencies. Testing does not merely check written code—it actively shapes better design through every small change.
