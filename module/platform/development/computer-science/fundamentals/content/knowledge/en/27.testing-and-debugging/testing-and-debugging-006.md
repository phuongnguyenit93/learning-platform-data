# Regression Testing and Protecting Confirmed Behavior

In software development, a change can fix a current bug while accidentally breaking a feature that previously worked. **Regression testing** is the practice of verifying that previously confirmed behaviors remain correct after changes to source code, configuration, data, libraries, or environments. The goal is not merely finding new bugs: it preserves evidence of the commitments the system must continue to satisfy.

This topic belongs to the **Testing and Debugging** chapter of computer science fundamentals. Regression tests build on conditional logic, data representation, algorithms, and invariants; at the integration level, they also verify communication with the operating system, network, database, and other components. Therefore, understanding the behavior being protected is just as important as knowing how to run an automated test suite.

## 1. What is a regression and why does it occur?

A **regression** occurs when a change causes a previously compliant behavior to become wrong, or degrades a committed attribute such as access control, data integrity, or response latency.

Examples:

- A search optimization causes results to lose their required priority ordering.
- Fixing a discount bug causes threshold orders to lose free shipping.
- Upgrading a library causes an API to return `null` instead of an empty list.
- Changing database schema causes reports to omit older transactions.
- Adding caching causes users to see stale data.
- Updating authorization logic allows unauthorized accounts to read private data.

A change can be **correct for the edited part** yet introduce a regression elsewhere. Causes typically lie in undocumented contracts, hidden dependencies, cross-component assumptions, missing test scope, or untested boundary data.

### 1.1. Distinguishing easily confused testing activities

| Activity | Core question | Example |
| --- | --- | --- |
| **Retesting / confirmation testing** | Is the known bug actually fixed? | Did the 500,000 VND order that previously miscalculated shipping become free after the fix? |
| **Regression testing** | Did the change break previously working behaviors? | Do below-threshold orders still pay 20,000 VND? Does express shipping still charge a fee? |
| **Smoke testing** | Is the build stable enough for further testing? | Does the app start and do core APIs respond? |
| **Integration testing** | Do components communicate and coordinate properly? | Does the order API fetch shipping fee and store the right total? |
| **End-to-end testing** | Do user flows across the system work properly? | From cart to payment confirmation, is the right total displayed? |

These concepts are **not mutually exclusive**. An integration or end-to-end test can belong to a regression suite; a retest case that once caught a bug can be retained to prevent the defect from reappearing.

### 1.2. Contract-based regression testing

Confirmed behavior needs a **test oracle**, such as business requirements, an API contract, mathematical rules, invariants, or outputs approved by an owner. Never assume "the old version behaved this way" automatically means "that behavior is right."

A contract can be described as:

```text
Input conditions + initial state
    -> output result
    -> state changes / side effects
    -> non-functional properties to satisfy
```

A check that compares only the return value can miss double writes, duplicate notifications, altered permissions, or broken performance. Conversely, asserting too tightly on internal implementation steps makes tests brittle during refactoring even when external behavior is unchanged.

## 2. Running example: protecting shipping fee rules

Suppose the sales system has an agreed business contract:

1. Order subtotal (`subtotal`) is a non-negative, finite `Decimal` value.
2. **Standard shipping:** orders **from 500,000 VND and above** ship free; below that, the fee is 20,000 VND.
3. **Express shipping:** always charges 40,000 VND, with no free-shipping threshold.
4. `express` is a Boolean; out-of-domain inputs must be explicitly rejected.
5. The function only computes the fee—it does not write to databases or call external services.

From this contract, we write an illustrative Python implementation:

```python
from decimal import Decimal

FREE_THRESHOLD = Decimal("500000")
STANDARD_FEE = Decimal("20000")
EXPRESS_FEE = Decimal("40000")

def shipping_fee(subtotal: Decimal, *, express: bool = False) -> Decimal:
    if not isinstance(subtotal, Decimal) or not subtotal.is_finite():
        raise ValueError("subtotal must be a finite Decimal")
    if subtotal < 0:
        raise ValueError("subtotal must be non-negative")
    if not isinstance(express, bool):
        raise TypeError("express must be bool")

    if express:
        return EXPRESS_FEE
    if subtotal >= FREE_THRESHOLD:
        return Decimal("0")
    return STANDARD_FEE
```

Using `Decimal` avoids binary floating-point errors common with `float` for money. This example assumes integer VND amounts and omits taxes, discount codes, or carrier fees; those rules must be specified separately if used.

### 2.1. Selecting test cases from the contract

| Scenario | `subtotal` | `express` | Expected fee | Rationale |
| --- | ---: | :---: | ---: | --- |
| Very small order | 0 | `False` | 20,000 | Valid domain, below threshold |
| Just below threshold | 499,999 | `False` | 20,000 | Tests pre-boundary branch |
| Right at threshold | 500,000 | `False` | 0 | Catches changing `>=` to `>` |
| Just above threshold | 500,001 | `False` | 0 | Tests post-boundary branch |
| Express shipping | 700,000 | `True` | 40,000 | Ensures express is not waived |
| Negative subtotal | -1 | `False` | `ValueError` | Disallows invalid monetary state |
| Non-finite subtotal | `NaN` | `False` | `ValueError` | Rejects special numeric values |
| Wrong flag type | 200,000 | `"yes"` | `TypeError` | Does not silently treat string as `True` |

A single boundary case can catch a bug missed by dozens of ordinary cases. Out-of-domain cases also protect how the system **rejects bad data**: expected error behavior is part of the contract.

### 2.2. Writing the regression suite with `unittest`

The following tests use Python's standard library and can sit alongside implementation code in a sample project:

```python
import unittest
from decimal import Decimal

class TestShippingFee(unittest.TestCase):
    def test_standard_shipping_boundary(self):
        cases = [
            ("0", "20000"),
            ("499999", "20000"),
            ("500000", "0"),
            ("500001", "0"),
        ]
        for subtotal, expected in cases:
            with self.subTest(subtotal=subtotal):
                actual = shipping_fee(Decimal(subtotal))
                self.assertEqual(actual, Decimal(expected))

    def test_express_keeps_its_fee_above_threshold(self):
        actual = shipping_fee(Decimal("700000"), express=True)
        self.assertEqual(actual, Decimal("40000"))

    def test_rejects_negative_subtotal(self):
        with self.assertRaises(ValueError):
            shipping_fee(Decimal("-1"))

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            shipping_fee(Decimal("NaN"))

    def test_rejects_non_boolean_express_flag(self):
        with self.assertRaises(TypeError):
            shipping_fee(Decimal("200000"), express="yes")

if __name__ == "__main__":
    unittest.main()
```

Because tests target **promised inputs and outputs**, they remain valid when refactoring `if` statements into rule tables, extracting helpers, or optimizing data structures. If the free-shipping policy intentionally changes, the contract must be updated and expectations adjusted via a traceable decision.

### 2.3. Regression introduced after refactoring

Suppose a developer simplifies a condition:

```python
# Buggy modification:
if subtotal > FREE_THRESHOLD:
    return Decimal("0")
```

With `subtotal = Decimal("500000")`, the modified function returns 20,000 instead of 0. The `test_standard_shipping_boundary` subtest at the exact threshold fails. This is a **regression caught by tests**: behavior that worked in the prior version broke after the change.

A good test case does more than record "there was a bug here." It tells the maintainer **which condition was violated** and provides a minimal reproducible example to locate the cause.

## 3. From bug discovery to durable regression tests

When a bug is discovered, a reliable approach is turning that scenario into a repeatable test:

```mermaid
flowchart TD
    A[Receive bug report or risk] --> B[Confirm contract and reproducer]
    B --> C[Write test expressing expected behavior]
    C --> D{Does test catch bug on old code?}
    D -- Not yet --> E[Refine test case or clarify oracle]
    E --> C
    D -- Yes --> F[Fix the root cause]
    F --> G[Bug-repro test passes]
    G --> H[Run related regression tests]
    H --> I{Unintended side effects?}
    I -- Yes --> F
    I -- No --> J[Keep test in CI and review change]
```

In practice, running the buggy old build is not always possible (e.g., rare production incidents). When feasible, seeing a test **fail before the fix and pass after the fix** is strong evidence that the test actually guards the needed behavior. A test that passes on both buggy and fixed versions may not be testing the right scenario.

Detailed workflow:

1. **Record the phenomenon:** data, actions, version, system state, expected vs. actual results.
2. **Verify the oracle:** confirm with requirements or business owners that expectations are right.
3. **Shrink the input:** keep only the minimal factors triggering the failure so tests stay fast and clear.
4. **Place the reproducer at the right test layer:** prefer the lowest layer exposing the defect; if it lies at cross-component boundaries, add an integration test.
5. **Fix the root cause:** avoid patching a single path if shared logic remains broken.
6. **Run related tests and expand by risk:** check neighboring branches, callers, APIs, and affected data.
7. **Save the test and its rationale:** descriptive test names, concise comments, or requirement/issue links aid future maintenance.

A valid change can turn many tests red when old expectations **are no longer valid**. In that case, update tests to match the new contract alongside approval evidence. Never tweak assertions just to "turn CI green" before confirming the right behavior.

## 4. Protecting behavior, avoiding locking down implementation

Test-suite maintainability depends on design. A regression test should fail when **protected behavior** breaks, yet should not fail merely because someone renamed variables, switched from a loop to a mapping, or split one function into two.

### 4.1. Testing outputs rather than internal details

Example of a good test:

```python
self.assertEqual(
    shipping_fee(Decimal("500000")),
    Decimal("0"),
)
```

It expresses a business rule. By contrast, a test forcing a function to call three specific private helpers in an exact order—when that order affects neither outputs nor promised side effects—breaks needlessly during refactoring.

Still, **ordering can be part of a contract**. For example, requirements may mandate checking permissions before querying sensitive records; in that situation, asserting order is justified. The criterion is not "ban all mocks," but whether the test verifies a genuine commitment.

### 4.2. Types of behavior worth protecting

| Contract type | Test example |
| --- | --- |
| Result values and types | Function returns `Decimal("0")` at free threshold |
| Valid domain and error paths | Negative inputs rejected cleanly |
| Side effects | Order recorded once; no duplicate emails sent |
| State | Successful checkout reduces stock by exact quantity |
| Compatibility | API continues supporting required fields for legacy clients |
| Authorization | User A cannot read User B's invoice |
| Timing | Operation meets defined latency limits |
| Fault tolerance | Retrying after timeout does not duplicate transactions |

Not every category belongs in unit tests. Pick an appropriate observation boundary and use integration layers when verification requires multiple real components.

### 4.3. Invariants and property-based checks

Beyond point cases, protect **invariants** or **properties**. For standard shipping in the example:

- Fee lies strictly in `{0, 20000}` for valid inputs.
- When `subtotal >= 500000`, standard fee is always 0.
- When `0 <= subtotal < 500000`, standard fee is always 20,000.
- Standard fee never increases as subtotal increases.
- Express fee is always 40,000 regardless of valid `subtotal`.

Representative check:

```python
def test_standard_shipping_never_increases_with_subtotal(self):
    values = ["0", "100", "499999", "500000", "900000"]
    fees = [shipping_fee(Decimal(value)) for value in values]
    self.assertTrue(
        all(left >= right for left, right in zip(fees, fees[1:]))
    )
```

Property-based tests can generate many inputs automatically to hunt for counterexamples. However, an **overly weak** property may pass on buggy code: `>` instead of `>=` still satisfies "fee never increases." Therefore, combine general properties with exact boundary examples and strict oracles.

### 4.4. Characterization tests

For legacy systems lacking documentation, teams sometimes need to **capture current behavior** before refactoring. Characterization tests or golden masters/snapshots help spot differences between versions.

However, existing behavior may contain historical bugs. Never assume every captured output is business-correct. A sound workflow is:

1. Capture current behavior on a representative dataset.
2. Classify confirmed behaviors, unclear behaviors, and known bugs.
3. Put only confirmed behaviors into the protective contract; ask owners about unclear ones.
4. During intentional changes, review and approve diffs rather than blindly bulk-updating snapshots.

Snapshots suit large, stable outputs with reviewable diffs. For a concise rule like the 500,000 threshold, direct assertions are clearer than snapshots.

## 5. Choosing regression scope by impact

Running every test after every edit is not always feasible. Balance **risk**, feedback latency, and defect-detection power across test layers:

| Test layer | Goal | Typical speed and isolation |
| --- | --- | --- |
| **Unit** | Verify small functions and algorithms | Usually fast, minimal dependencies |
| **Component/service** | Verify one service with local dependencies | Moderate, tied to component contracts |
| **Integration/contract** | Verify API, database, and queue boundaries | Slower, needs environment or dependencies |
| **End-to-end (E2E)** | Verify critical user journeys | Often costly and sensitive to environment |
| **Non-functional** | Performance, reliability, security, resilience | Requires load or specialized conditions |

Speed does not determine test value. Some bugs—such as lost updates when two requests run concurrently—only surface at integration levels. Conversely, you need not boot the full application to verify `>=` in a pure function.

### 5.1. Change impact matrix

| Change | Priority regression checks |
| --- | --- |
| Conditional branches, algorithms | Function unit tests, boundary tests, key callers |
| Data types / API formats | Contract tests, consumer tests, serialization, legacy data |
| Queries or schemas | Data integration tests, migrations, integrity, performance |
| Caching / concurrency | Consistency, race condition, idempotency, event ordering tests |
| Authorization | Role–action matrix, unauthorized-access tests |
| Library or runtime upgrade | Flows using the library, system behavior, deployment environment |
| Operational configuration | Smoke tests, integration, boundary checks, live telemetry |

A practical rule is **run tests closest to the edit first, then expand outward along the dependency graph and consequence severity**. For sweeping changes, hard-to-bound impacts, or high-safety systems, broaden the scope despite extra execution time.

### 5.2. Test selection model

```mermaid
flowchart TD
    A[Receive change] --> B[Identify impacted contracts and components]
    B --> C[Run unit / reproducer tests near change]
    C --> D{Pass?}
    D -- No --> E[Investigate and fix]
    E --> C
    D -- Yes --> F[Run related integration / contract tests]
    F --> G{Broad risk change?}
    G -- Yes --> H[Run full regression suite and relevant non-functional tests]
    G -- No --> I[Run critical-flow tests per CI policy]
    H --> J[Evaluate results for integration decision]
    I --> J
```

**Selective execution does not mean permanently dropping less-related tests.** Projects typically run a fast suite on every pull request and the full suite on a schedule or before releases. Partitioning must reflect real risk, detection capability, and desired feedback time.

## 6. Regression testing in CI and change workflows

**Continuous integration (CI)** runs repeatable tests whenever changes are pushed to a branch or pull request. An illustrative pipeline:

```text
Code change
  -> formatting and static analysis checks
  -> unit tests
  -> related integration / contract tests
  -> evaluate coverage and test failures
  -> code review
  -> merge decision or request fixes
```

When tied into release pipelines, add post-deploy smoke tests, operational metrics checks, canary rollouts, or rollbacks on incident.

### 6.1. Making results trustworthy

Automated tests are only useful when their outcomes are reliable:

- **Deterministic:** given identical code, data, and controlled environment, results are consistent.
- **Isolated:** tests do not depend on data mutated by other tests, execution order, or leftover state.
- **Reproducible:** on failure, logs and inputs suffice for others to investigate.
- **Appropriately fast:** tests close to code run often; heavy tests run on sensible schedules.
- **Time-independent:** for date/time logic, inject fake clocks or pin timestamps in tests.
- **Controlled network/resources:** use test environments, synthetic data, or simulators where appropriate; use real integration where actual contracts must be verified.

For instance, a test relying on real wall-clock time might pass in the morning and fail after midnight with zero code changes. Fix it by controlling time inputs and adding dedicated tests for midnight or timezone transitions.

### 6.2. Handling flaky tests

A **flaky test** alternates between passing and failing without relevant code or contract changes. Causes include asynchrony, resource contention, clocks, network issues, shared data, or order-dependent assertions.

Investigation steps should include:

1. Record build version, inputs, environment, timestamp, and failure frequency.
2. Reproduce under control; examine unstable factors and related parallel runs.
3. Fix synchronization, fixture cleanup, or execution isolation.
4. Use controlled retries only where appropriate while tracking flake rate; never treat "passed on rerun" as proof of correctness.
5. If temporarily quarantining a test, assign explicit ownership and a restoration plan.

An intermittently failing test may be exposing a **real concurrency race in the product**. Never assume the fault automatically lies in the test.

### 6.3. Coverage does not equal quality

Coverage metrics like line or branch coverage show which parts of code executed during tests. They **do not guarantee expectations are right**. A test executing `>=` with only input 700,000 can still miss a defect right at 500,000.

Combine:

- **Contract-based test matrices:** branches, boundaries, and error conditions.
- **Coverage:** find risky untested code regions.
- **Mutation testing:** deliberately inject small changes like `>=` → `>` to see if tests fail.
- **Integration tests and real-world telemetry:** catch defects crossing unit-test boundaries.

Do not run mutation testing merely to chase a high score; use surviving mutants to spot weak or missing assertions.

## 7. Regressions in databases, APIs, and distributed systems

Applications rely on durable storage and peer services. Protected behavior here includes **compatibility over time** and **cross-component consistency**.

### 7.1. Changing schemas or APIs

Suppose an API previously returned:

```json
{"order_id": "A01", "shipping_fee": 20000}
```

A new version plans to return `shipping_fee` as a string to support exact decimal representations. Even if internal math is flawless, older clients may break if expecting a number. Confirm compatibility contracts, API versioning, and conversion rules; consumer contract tests verify impact.

For databases, beyond the new schema, check existing rows after migration, key constraints, defaults, in-flight transactions, and mixed read/write behavior during rolling deployments. Never assume all components update instantaneously.

### 7.2. Repeatable transactions

Suppose a payment service receives the same request twice because the caller timed out and retried. If the contract mandates **business-level once-only processing**, regression tests should check idempotency keys and database state after two submissions.

Appropriate tests should cover:

- First request creates exactly one transaction.
- Retrying with the same key and same payload does not charge a second time.
- Reusing the same key with a different payload returns a consistent error per policy.
- Side effects like invoices, emails, or published events are not duplicated.
- Behavior under request timeout or queue redelivery.

A unit test merely counting mock calls cannot verify consistency against real storage. Thus, test at appropriate data and integration layers.

### 7.3. Performance regressions

Regressions can appear in latency or memory footprint. An algorithm shifting from `O(n)` to `O(n²)` may look fast on tiny inputs yet stall noticeably on large datasets. Use representative input sizes, measure multiple runs in a stable environment, and compare against agreed thresholds.

Performance checks should not rely on hardcoded timings on an uncontrolled developer laptop, where CPU load and background noise fluctuate. For strict requirements, use dedicated benchmarks with environment-calibrated thresholds.

## 8. Designing and maintaining test suites

### 8.1. Naming tests after contracts

Names like `test_case_17` reveal nothing about what broke upon failure. Names like `test_standard_shipping_is_free_at_threshold` or `test_retry_does_not_duplicate_payment` communicate the protected behavior. When a test fails, readers immediately connect it to business rules.

### 8.2. Small, purposeful fixtures

A fixture is the data, state, or environment prepared for a test. Keep needed data close to each test, avoiding massive fake setups just to verify one condition. For integration tests, use datasets with deterministic setup and teardown rather than relying on lingering shared state.

### 8.3. Distinguishing valid changes from regressions

A feature may intentionally change a contract: e.g., raising free shipping from 500,000 to 600,000 VND starting on a specific date. Old tests at 500,000 must then be re-evaluated:

1. Document the requirement, effective date, impacted data, and affected customers.
2. Update tests to reflect the new contract, keeping compatibility or historical-data tests where needed.
3. Review changed assertions carefully; never bulk-accept snapshot updates without understanding diffs.
4. Run both new-condition cases and behaviors that must stay unchanged.
5. Monitor post-deployment to catch regressions outside test scope.

Not every output change is a bug; what decides is **whether the new behavior matches the currently effective contract**.

### 8.4. Structuring test tiers

A pragmatic structure:

- **Fast suite on every commit/PR:** unit tests, bug reproducers, critical contract tests.
- **Integration suite before merge or deploy:** database queries, queues, peer APIs.
- **Full regression suite on schedule or release milestones:** critical flows, supported platforms, and configurations.
- **Specialized risk suites:** security, load, concurrency, disaster recovery, data migrations.

These are purpose-based groupings, not rigid rules for every team. Small projects can run everything on every edit; large projects must actively manage execution time and resources.

## 9. Practice exercises

**Context:** The team updates shipping-fee display logic. Previously, standard orders from 500,000 VND shipped free. The new requirement changes only UI currency formatting; fee calculation rules must stay unchanged.

**Exercise A — Identifying a regression.** A PR changes `subtotal >= FREE_THRESHOLD` to `subtotal > FREE_THRESHOLD`. Write the minimal reproducing input, outputs before and after the change, and a test name that catches it. Explain why testing only a 600,000 order is insufficient.

**Exercise B — Selecting contracts to protect.** List at least five behaviors of `shipping_fee`, including invalid input, exact threshold, and express shipping. Mark which can be verified with unit tests and which require integration with the ordering API to confirm total persistence.

**Exercise C — Building an impact matrix.** Suppose the project changes `shipping_fee` in the API from a number to a string while keeping calculation logic intact. Identify impacted consumers and propose at least three regression tests for legacy data, new data, and compatibility.

**Exercise D — Investigating an unstable test.** A test sending two parallel payment requests sometimes yields two transactions and sometimes one. Describe how to reproduce it, which details to capture, and why it must not be ignored merely because rerunning passed.

**Exercise E — Intentional contract change.** The business confirms a new free-shipping threshold of 600,000 starting on a specific date. Specify which tests must update, which stay unchanged, and how to review changes to separate intentional requirements from unintended regressions.

**Self-assessment criteria:** Another reader can look at your suite and understand which behavior is protected, why inputs were chosen, and confirm that tests fail when an essential rule is broken. If tests only assert implementation mechanics or depend on random environmental state, improve them before relying on them as regression guards.

## 10. Pre-merge checklist

1. **Contract:** Are intentional behavior changes clearly separated from behaviors that must remain intact?
2. **Reproduction:** Does every bug fix include a specific test case—and when feasible, proven to fail against the buggy version?
3. **Boundaries and error cases:** Are thresholds, empty/out-of-domain inputs, exception paths, and side effects covered?
4. **Scope:** Have affected callers, APIs, databases, and dependent components been evaluated?
5. **Results:** Do relevant tests pass, and are any red tests investigated or explained by approved contract changes?
6. **Reliability:** Can tests rerun cleanly with isolated data and no accidental ordering dependencies?
7. **Integration:** Are compatibility, concurrency, security, performance, or rollout risks backed by suitable evidence?
8. **Monitoring:** For high-risk changes, are observability signals and mitigation plans defined if live behavior diverges from expectations?

A checklist aids decision-making; it does not replace substantive review and risk judgment by the responsible engineer.

## 11. Key takeaways

**Regression testing protects confirmed behavioral contracts across software changes.** A strong regression test has a clear oracle, deliberate inputs, assertions tied to outputs or side effects that must hold, and automated execution at appropriate checkpoints. Past bug cases should be preserved to block recurrence, alongside coverage for neighboring flows that might be impacted.

The value of a test suite lies not in raw test count or bare coverage percentages, but in its ability to **catch changes that break committed behavior** while still allowing implementation improvements. When contracts intentionally evolve, tests must evolve alongside requirements; when code is refactored, reliable behavioral tests let teams improve code confidently without losing what the system already does right.
