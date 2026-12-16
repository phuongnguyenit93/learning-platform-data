# Verifying That Test Suites Still Protect Required Behavior After Changes

## Learning Objectives

After this lesson, you will be able to identify which behaviors are affected by a change; select and adjust test suites based on impact and risk; distinguish expectations that should change from behaviors that must remain preserved; verify that tests still execute, observe the right outcomes, and detect faults; use coverage, mutation testing, and targeted regression checks to assess protection strength; and deliver evidence showing that changes did not erode critical product guarantees.

## 1. Why Re-Verify the Test Suite After Every Change?

A code change can make the product more accurate while inadvertently weakening the test suite. This happens when:
- Old tests are deleted or skipped to make the build green.
- Assertions are relaxed—for instance, replacing exact value comparisons with non-null checks.
- Fixtures change so tests no longer traverse the business branch they meant to protect.
- Renamed methods or restructured code cause tests to no longer execute.
- Business rules change while tests keep stale expectations.
- Tests verify only responses while ignoring data states or side effects.
- Only a tiny subset of tests runs, missing impacted areas.
- New dependencies or schemas let mocked tests pass while real integration fails.

Therefore, after a change, two separate questions must be answered:

1. **Does the product implement the newly required behavior properly?**
2. **Do the tests still detect faults when new or critical old behaviors go wrong?**

A passing test only indicates observed results match current assertions. It does not prove assertions are still accurate, tests still traverse necessary paths, or the suite still guards critical rules.

The objective is preserving test evidence for both modified behaviors and related behaviors that must remain valid.

## 2. Identifying Behaviors Requiring Protection Before Inspecting Tests

Do not start by running all tests and fixing only the red ones. First establish the behavioral contract of the change.

Sources for defining the contract include:
- Approved requirements and acceptance criteria.
- Business rules and decision tables.
- API contracts or event contracts.
- Data invariants.
- Authorization and security rules.
- Compatibility behaviors required for existing consumers.
- Fixed defects and reproduction conditions.
- Performance, reliability, or resilience commitments.

For each behavior, document:
- Input conditions and initial state.
- Action performed.
- Outcomes that must happen.
- Outcomes that are prohibited.
- Boundaries and exceptions.
- Components or users relying on that behavior.
- Evidence currently provided by existing tests.

For example, a coupon rule might state:
- Only first-time buyers may use the coupon.
- Coupon must be active and unexpired.
- Subtotal must reach a minimum threshold.
- Discount is 10% on eligible item value.
- Applying the coupon only updates the preview without creating an order.
- Invalid coupons leave the total unchanged.

If the subtotal threshold changes, the remaining rules still need protection. A sound test suite must demonstrate both the new threshold and the preserved conditions.

## 3. Classifying Changes to Determine Verification Scope

Different change types create different risks. Classification guides locating the right tests and choosing verification depth.

| Change Type | Primary Risk | Evidence to Verify |
|---|---|---|
| Bug fix | Old bug recurs or fix breaks neighboring behavior | Regression test reproducing bug plus related behavior tests |
| Business rule change | Old or new expectations applied wrongly | Boundary, decision table, negative, and positive cases |
| Refactoring | Behavior accidentally shifts despite intent to preserve | Contract and invariant tests before/after |
| API or schema change | Legacy consumers become incompatible | Request/response contract and compatibility tests |
| Database or migration change | Data loss, type errors, or broken relations | Migration, persistence, and rollback tests |
| Dependency change | Behavior, errors, or timeouts differ from before | Contract/integration tests and dependency failure checks |
| Performance optimization | Wrong results from caching, concurrency, or batching | Functional invariants, concurrency, and performance tests |
| Config or feature flag change | Old/new branches untested | Per-configuration tests and transition state tests |
| Pipeline or test framework change | Tests stop being discovered or executed | Test discovery, tags, reports, and CI configurations |

Do not apply the exact same test set mechanically to every change. However, every change requires clear rationale for its selected test scope.

## 4. Impact Analysis: From Code Changes to Behaviors Needing Verification

Impact analysis identifies behaviors, components, and tests potentially affected by a change.

Combine multiple sources:

### 4.1. Source Code Diffs

Read diffs to determine:
- Changed files, classes, functions, or modules.
- Modified conditions, branches, and values.
- Whether public interfaces changed.
- Whether validation, mapping, or serialization was impacted.
- Whether error handling, transactions, or concurrency changed.

Do not read only modified lines. Inspect callers and direct dependencies to trace data flow.

### 4.2. Call Graphs and Dependency Graphs

Locate:
- Who calls the modified component.
- Which services or repositories the component calls.
- Which APIs, events, or jobs consume the results.
- Which modules share schemas or models.
- Which tests depend on that interface.

A shared helper can affect many areas even if only one file changed.

### 4.3. Coverage Data

Coverage from earlier runs can reveal which tests traversed modified lines or branches. Use it to locate candidate tests, without treating coverage as sole proof:
- A test might traverse a line without asserting outcomes.
- Old coverage may not reflect current configurations or data.
- Unexecuted branches might lack tests altogether.
- Coverage cannot fully capture impacts across messages, databases, or external services.

### 4.4. Defect and Test History

Inspect:
- Tests that previously caught similar bugs.
- Chronically flaky or skipped tests.
- Regression tests added for past defects.
- Earlier changes that broke the same area.
- Tests running only on schedules or in separate pipelines.

History informs risk assessment, though it never replaces reading current requirements and diffs.

### 4.5. Data Flow and Contracts

If a change impacts data, trace:
- Where data is created.
- Where it is validated and transformed.
- Where it is stored.
- Where it is read back.
- Where events emit or responses return.
- Which consumers use that data.

Changing a field from optional to required can affect clients, migrations, fixtures, event consumers, and legacy data. Testing only the class defining the field is insufficient.

## 5. Building a Change–Behavior–Test Traceability Matrix

After impact analysis, create a concise matrix to prevent omissions.

| Changed Part | Behavior to Protect | Existing Test | Missing Evidence |
|---|---|---|---|
| Coupon threshold | Accept at new threshold | Happy path test | Missing just-below and exact-threshold points |
| Customer condition | Only first-time buyers eligible | New customer test | Missing returning customer test |
| Discount calculation | Accurate 10% reduction | Total price test | Missing discount amount assertion |
| Order status | Preview creates no order | API response test | Missing persistence check |
| Expired coupon | Reject and leave total intact | Expired coupon test | Missing no-side-effect assertion |

The matrix can live in a test plan, issue, or pull request. For small changes, a checklist suffices. What matters is that every risk has either a test or a documented risk acceptance rationale.

### 5.1. Distinguishing Existing Tests From Existing Evidence

A test named `applies coupon` does not automatically prove every coupon rule is guarded. Inspect:
- Actual inputs.
- Fixtures and initial states.
- Actions invoked.
- Expected results.
- Assertions and expected sources.
- Verified side effects.
- Whether the test actually runs in the pipeline.

Test names and counts never replace reviewing assertions.

## 6. Selecting Test Scope After Changes

A practical strategy has three tiers:

1. **Targeted tests:** tests directly covering changed logic or interfaces.
2. **Impacted regression tests:** tests for dependent or adjacent behaviors uncovered by impact analysis.
3. **Broader regression:** wider suites to catch unexpected interactions or propagation.

Example: changing the coupon calculation formula:
- Targeted: unit tests for the formula and boundary points.
- Impacted regression: checkout API, order totals, taxes, or promotion stacking if values are shared.
- Broader regression: checkout smoke tests and critical ordering flows.

### 6.1. When Are Targeted Tests Alone Insufficient?

Expand scope when:
- Components are shared across many places.
- Database, API, or event schemas changed.
- Transactions, concurrency, or async processing are involved.
- Access permissions or sensitive data changed.
- History shows the area frequently regresses.
- Targeted tests rely heavily on mocks without real integration verification.
- Reliable coverage or dependency data is unavailable.

### 6.2. When Can Impact-Based Selection Suffice?

Prioritizing relevant tests works when:
- Changes are isolated and interfaces are stable.
- Dependency graphs and coverage are trustworthy.
- Targeted tests have strong assertions.
- Behaviors outside the impact zone share neither modified logic nor data.
- Pipelines still enforce smoke tests or mandatory baseline checks.

Document test selection logic and unexecuted areas so reviewers understand evidence bounds.

## 7. Distinguishing Changed Behaviors From Preserved Behaviors

This is where test suites commonly get weakened. When requirements change, some expectations must update—yet never change every related expectation just to pass tests.

Group tests into three buckets:

- **Changed behavior:** outcomes permitted to change per new requirements. Update expectations and add new cases.
- **Preserved behavior:** behaviors outside change scope that must remain accurate. Keep old expectations.
- **Adjacent behavior:** behaviors potentially affected indirectly. Add supplementary tests or inspect closely.

Example: coupon threshold rises from 500,000 to 600,000 VND:
- Changed: 550,000 VND orders were accepted previously, now must be rejected.
- Preserved: coupon still discounts 10% when eligible.
- Preserved: returning customers still cannot use the coupon.
- Preserved: expired coupons are still rejected.
- Adjacent: order totals, tax calculations, and preview states remain consistent.

Do not edit expectations for returning-customer or expired-coupon tests if requirements did not change those rules.

### 7.1. When to Delete or Replace a Test?

Only delete tests when the tested behavior was removed or the test is proven redundant. Before deleting:
- Verify whether the old requirement remains active.
- Locate another test with equivalent or stronger assertions.
- Check if the test covers a unique branch or side effect.
- Replace with tests for new behavior if needed.
- Record deletion rationale.

A failing test alone is never sufficient reason to delete it. It may be catching a genuine regression.

## 8. Updating Tests Without Weakening Assertions

When code changes, tests sometimes need structural adjustments. Preserving protective strength is critical.

Example of a weak assertion:

~~~python
assert result is not None
~~~

If the test previously checked exact `discount_amount` and `total_payable`, replacing those with a non-null check destroys business verification.

Common weakening patterns:
- Replacing equality checks with existence checks.
- Widening tolerances excessively.
- Dropping field assertions because responses changed.
- Adding skip conditions to failing cases.
- Mocking the very outcome under test.
- Auto-updating snapshots without review.
- Catching and ignoring exceptions.
- Replacing specific expected values with values copied from actual runs.

### 8.1. Keeping Assertions Bound to the Contract

Assertions should check values or relationships promised by requirements. For example:
- `Discount amount` equals `60000`.
- `Total payable` equals `540000`.
- Order status stays `DRAFT`.
- No order record is created.
- `OrderSubmitted` event is not emitted.

If outputs gain new fields while old behavior stays unchanged, extend assertions to verify needed new fields without dropping checks on old ones.

### 8.2. Expected Results Need an Independent Source

When formulas change, do not compute expected values by calling the same production function. Use:
- Approved requirements.
- Confirmed test vectors.
- Independent calculations for small examples.
- Reviewed reference models.
- Clearly defined invariants or relationships.

Never copy implementation algorithms into tests and compare two outputs prone to the same bug.

## 9. End-to-End Example: Changing the Minimum Coupon Threshold

Suppose the old requirement:
- Coupon `MIN500` gives 10% off.
- Subtotal must be >= 500,000 VND.
- Only first-time customers are eligible.
- Coupon must be active and unexpired.
- Applying coupon does not create an order.

New requirement raises minimum threshold to 600,000 VND. Remaining rules stay unchanged.

### 9.1. Identifying Pre-Change Test Suite

| Test ID | Subtotal | Customer | Coupon | Old Expected |
|---|---:|---|---|---|
| CP-01 | 499,999 | First-time | Active | Reject |
| CP-02 | 500,000 | First-time | Active | Accept |
| CP-03 | 500,001 | First-time | Active | Accept |
| CP-04 | 600,000 | First-time | Active | Accept |
| CP-05 | 700,000 | Returning | Active | Reject |
| CP-06 | 700,000 | First-time | Expired | Reject |

The old suite verifies the old threshold, yet cannot pinpoint the new threshold accurately without tests around 600,000.

### 9.2. Updating Matrix per New Requirement

| Test ID | Subtotal | Other Conditions | New Expected | Group |
|---|---:|---|---|---|
| CP-01 | 499,999 | Otherwise eligible | Reject | Preserved |
| CP-02 | 500,000 | Otherwise eligible | Reject | Changed |
| CP-03 | 500,001 | Otherwise eligible | Reject | Changed |
| CP-04 | 599,999 | Otherwise eligible | Reject | Boundary |
| CP-05 | 600,000 | Otherwise eligible | Accept | Boundary |
| CP-06 | 600,001 | Otherwise eligible | Accept | Boundary |
| CP-07 | 700,000 | Returning customer | Reject | Preserved |
| CP-08 | 700,000 | Expired coupon | Reject | Preserved |

Tests around the new threshold prove `subtotal >= 600000`. Relevant old tests update expectations with rationale. Customer eligibility and coupon status tests preserve old expectations.

### 9.3. Writing Parameterized Tests

~~~python
from decimal import Decimal
import pytest

@pytest.mark.parametrize(
    "subtotal, expected_accepted, expected_discount",
    [
        (Decimal("499999"), False, Decimal("0")),
        (Decimal("500000"), False, Decimal("0")),
        (Decimal("500001"), False, Decimal("0")),
        (Decimal("599999"), False, Decimal("0")),
        (Decimal("600000"), True, Decimal("60000")),
        (Decimal("600001"), True, Decimal("60000.10")),
    ],
)
def test_min600_coupon_threshold(
    first_time_customer,
    active_min600_coupon,
    subtotal,
    expected_accepted,
    expected_discount,
):
    cart = make_eligible_cart(subtotal=subtotal)

    result = checkout.apply_coupon(
        first_time_customer,
        cart,
        active_min600_coupon,
    )

    assert result.accepted is expected_accepted
    assert result.discount_amount == expected_discount
~~~

This example assumes a flat 10% discount across total subtotal with no rounding or cap rules. In real systems, expected values must comply with confirmed rounding and coupon cap policies.

Tests should also assert `total_payable`, coupon state, and absence of order creation if contracted for preview actions.

### 9.4. Verifying Unchanged Conditions

~~~python
def test_min600_coupon_still_rejects_existing_customer(
    existing_customer,
    active_min600_coupon,
):
    cart = make_eligible_cart(subtotal=Decimal("700000"))

    result = checkout.apply_coupon(
        existing_customer,
        cart,
        active_min600_coupon,
    )

    assert result.accepted is False
    assert result.rejection_reason == "first_order_only"
    assert result.discount_amount == Decimal("0")
    assert order_repository.count_for_cart(cart.id) == 0
~~~

This test protects a rule outside the change. It catches bugs where new code checks only subtotal while accidentally dropping the customer condition.

## 10. Verifying Tests Still Actually Execute

A test existing in the repository is not guaranteed to run. After changes, check discovery and execution configs.

Verify:
- Test filenames still match naming conventions.
- Test classes or methods did not lose annotations/tags.
- Tests were not disabled, skipped, or excluded.
- Packages or test source sets are configured in the build.
- Pipeline tag filters do not exclude tests.
- New tests are included in the appropriate suite.
- Test reports confirm execution rather than compilation only.

Distinguish statuses:
- **Passed:** test ran and assertions passed.
- **Failed:** test ran and assertions or setup failed.
- **Skipped/Disabled:** test did not run per config or condition.
- **Not discovered:** framework failed to locate the test.
- **Aborted/Incomplete:** test failed to finish due to timeout, crash, or infrastructure.

Never report a green suite if critical tests were skipped or undiscovered.

## 11. Using Coverage to Spot Gaps, Not Replace Expectations

Coverage shows which code ran. Common metrics:
- Line coverage.
- Statement coverage.
- Branch coverage.
- Condition coverage.
- Function/method coverage.
- Path coverage within analyzable scope.

After changes, inspect coverage of new areas and related branches. If a new branch lacks tests, evaluate risk and add suitable tests.

However, high coverage never automatically proves test quality:
- Tests can traverse branches without asserting outcomes.
- Assertions might only check non-null responses.
- Tests might mock the very logic needing verification.
- Fixtures might prevent key conditions from occurring.
- Coverage cannot prove absence of faulty side effects.

Use coverage as a map to ask: "Which test executes this branch, and what does that test verify?"

### 11.1. Comparing Coverage Before and After

When a trustworthy baseline exists, compare:
- Are newly added lines or branches executed?
- Did older areas lose coverage?
- Did deleted tests weaken protection in critical regions?
- Did config edits cause fewer tests to run?

Never inflate percentages by adding empty assertions or excluding code from measurement. Prioritize coverage of high-risk behaviors.

## 12. Mutation Testing to Check Detection Strength

Mutation testing introduces small, deliberate faults into the implementation to check whether tests detect them.

For the new threshold condition:

~~~python
if subtotal >= Decimal("600000"):
    apply_discount()
~~~

Possible mutants include:
- Changing `>=` to `>`.
- Changing `600000` to `500000`.
- Removing the first-time customer check.
- Setting discount rate to `0`.
- Removing expired-coupon validation.

A strong test suite must fail when mutants break critical rules.

### 12.1. Mutation Outcomes

| Outcome | Meaning | Action |
|---|---|---|
| Killed | A test detected the mutant | Inspect which test failed and which assertion caught it |
| Survived | Mutant still passed | Find missing inputs, branches, or assertions |
| Equivalent | Mutant produces no observable behavioral change | Review and exclude from denominator if confirmed |
| Not reached | Tests never executed the mutated code | Inspect fixtures, setups, and execution paths |
| Invalid/Inconclusive | Mutant failed to run or yielded unclear outcome | Fix environment or reclassify |

Mutation score is an indicator of fault-detection strength across generated mutants. Never game scores by adding assertions on internal details or substituting unjustified expected values.

### 12.2. Focusing Mutants Around Changes

Mutation testing does not need to run repository-wide on every commit. Prioritize:
- Newly modified conditions.
- New branches.
- High-risk rules.
- Newly added regression tests.
- Newly edited assertions.

If a mutant flipping `600000` to `500000` survives, tests in the `500001–599999` range may be missing. If a mutant dropping customer validation survives, add a returning-customer test with a sufficiently high subtotal.

## 13. Verifying Test Independence and Reproducibility

Changes can expose hidden coupling between tests:
- Tests sharing database records.
- Tests depending on execution order.
- Tests sharing static mutable state.
- Tests relying on unpinned clocks or randomness.
- Tests depending on unstable external services.
- Tests cleaning up another test's data.

After major changes:
- Run related tests in isolation.
- Rerun in shuffled order if coupling is suspected.
- Run concurrently if supported by the pipeline and suite design.
- Use namespaced data.
- Pin clocks, seeds, or dependencies as needed.
- Verify cleanup after both passes and failures.

A test passing only when preceded by another setup test is not reliable independent evidence.

## 14. Verifying Migrations, APIs, and Compatibility

When changes touch schemas or interfaces, tests must verify both legacy data and existing consumers.

### 14.1. Database Migrations

Verify:
- Migration applies cleanly onto the old schema.
- Existing data is preserved or converted properly.
- Defaults and nullability are accurate.
- Indexes, constraints, and foreign keys are sound.
- Rollback or recovery aligns with policy.
- Old and new code stay compatible during multi-step deployments.

Never test migrations solely against empty databases. Representative and boundary data expose conversion defects.

### 14.2. API Contracts

Verify:
- Old requests stay supported if compatibility is promised.
- Response fields and error codes stay within scope.
- Old consumers handle new values gracefully.
- Required/optional and nullability match contract.
- Field semantics did not silently shift.

Passing schema validation does not prove semantic compatibility. Verify actual values and behaviors consumers depend on.

### 14.3. Events and Messages

If event schemas or producers change:
- Verify old consumers.
- Verify event versions.
- Verify replaying old messages.
- Verify idempotency and ordering where relevant.
- Verify no success events emit when transactions fail.

## 15. Evaluating Flaky and Environment-Failing Tests

A test failing after a change might be a regression, or it might be flaky or environmental. Classify using evidence instead of blindly retrying until green.

Distinguish:
- **Product regression:** repeatable wrong outcome under stable conditions.
- **Test defect:** faulty expectation, fixture, or assertion.
- **Flaky test:** inconsistent outcome across equivalent runs.
- **Environment failure:** unavailable database, browser, network, or test dependency.
- **Test discovery/configuration failure:** test does not run or runs in the wrong suite.

When encountering flakiness:
1. Capture logs, seeds, requests, and timestamps.
2. Rerun under controlled conditions to check reproducibility.
3. Hunt for races, timeouts, shared state, or data dependencies.
4. Never delete assertions to turn tests green.
5. Separate fixing flakiness from changing business expectations when independent.

If a test must be quarantined, record owner, reason, risk, and remediation deadline. Quarantine must never become a dumping ground for forgotten critical tests.

## 16. Reviewing Test Changes Like Production Code

Test diffs need reviews as thorough as production diffs.

Ask:
- Do new tests accurately reflect requirements or defects?
- Do expected results have independent sources?
- Do tests genuinely traverse the changed code?
- Are assertions specific enough?
- Do tests verify prohibited side effects?
- Which old tests were deleted, skipped, or re-tagged?
- Do fixtures strip away conditions needing verification?
- Are mocks overly deep or mocking the exact logic under test?
- Are tests independent and deterministic?
- Are compatibility and failure paths covered appropriately?

### 16.1. Reviewing Expected Result Changes

Every expected-result edit must explain:
- Which requirement changed.
- Old and new values.
- Affected scenarios.
- Preserved expectations.
- Why the new outcome is right.

Never accept bulk snapshot or expected-result updates merely citing "tests failed after refactor."

### 16.2. Reviewing Deleted Tests

For deleted or skipped tests:
- Identify the rule the test protected.
- Locate replacement tests.
- Check coverage and mutation evidence.
- Record deletion rationale.
- Verify no security, compatibility, or side-effect checks were lost.

## 17. Repeatable Post-Change Verification Workflow

A repeatable workflow:

1. **Read requirements:** separate new behavior from preserved behavior.
2. **Read diffs:** locate modified components, branches, data flows, and interfaces.
3. **Analyze impact:** find callers, consumers, related tests, and defect history.
4. **Build matrix:** map changes to behaviors, existing tests, and gaps.
5. **Select tests:** targeted, impacted regression, and broader regression per risk.
6. **Update tests:** change expectations only with justification; add boundary and negative cases.
7. **Review assertions:** verify fixtures, expectations, and independent oracles.
8. **Verify discovery:** confirm frameworks and CI actually run the tests.
9. **Run tests:** start with targeted tests, then expand to selected scope.
10. **Evaluate coverage:** find untested new or old branches.
11. **Evaluate mutation:** confirm tests catch critical faults where applicable.
12. **Verify stability:** confirm test independence, cleanup, and environment health.
13. **Deliver evidence:** report outcomes, unexecuted scope, and residual risks.

## 18. Post-Change Evidence Report Template

A concise report may include:

| Field | Content |
|---|---|
| Change ID | Pull request or issue ID |
| Requirement | Changed rule |
| Preserved behavior | Behavior that must remain intact |
| Impacted components | Related modules, APIs, databases, or consumers |
| Tests added/updated | New and adjusted tests |
| Tests removed/skipped | Rationale and replacement tests |
| Targeted results | Outcomes of direct tests |
| Regression results | Regression scope and outcomes |
| Coverage evidence | Executed branches or modified areas |
| Mutation evidence | Critical mutants killed or surviving |
| Known gaps | Unverified scope |
| Residual risk | Remaining risks and accountable owner |

Reports must distinguish executed tests from merely selected tests. If a test was skipped due to an unavailable dependency, never record it as PASS.

## 19. Common Mistakes

- **Running only red tests:** risks missing other related tests. Use impact analysis to expand scope.
- **Running the full suite without reading diffs:** passing old tests do not prove new behavior is right. Define contracts and expectations first.
- **Editing all expectations to turn the build green:** can accept regressions. Update expectations only when authorized by requirements.
- **Deleting old regression tests:** allows old defects to return. Keep them or replace with stronger evidence.
- **Weakening assertions:** suites pass while protection erodes. Keep exact value, state, and side-effect checks.
- **Using coverage as sole criterion:** executing code does not verify outcomes. Inspect assertions and use mutation testing where appropriate.
- **Ignoring test discovery:** tests exist in code yet CI skips them. Check tags, source sets, and reports.
- **Overlooking adjacent behaviors:** helper refactors can break multiple callers. Trace dependencies and data flows.
- **Skipping legacy data checks:** migrations or schema changes may fail only on existing records. Use representative fixtures.
- **Mocking the very component changed:** tests miss real implementations. Keep mocks at proper boundaries.
- **Treating timeouts as guaranteed failures:** external outcomes may remain unknown. Reconcile before retrying or altering expectations.
- **Retrying flaky tests until they pass:** masks concurrency or environment bugs. Classify causes and retain evidence.
- **Unbounded quarantine:** critical tests get forgotten. Record owners and deadlines.
- **Omitting unexecuted tests from reports:** misleads reviewers on protection level. State gaps explicitly.

## 20. Checklist to Confirm Test Suites Still Protect Behavior

### Contracts and Impact
- New requirements and preserved behaviors are distinguished.
- Diffs and related dependencies are reviewed.
- Negative behaviors, boundaries, and key invariants are identified.
- A change–behavior–test matrix or equivalent note exists.

### Test Quality
- Targeted tests traverse the paths needing verification.
- Expected results have independent sources.
- Assertions are specific and unweakened.
- Fixtures do not carry out the behavior under test themselves.
- Side effects and post-action states are checked where needed.
- Removed/skipped old tests have rationale and replacement evidence.

### Execution and Evidence
- Test discovery and CI configurations are verified.
- Targeted tests executed.
- Regression expanded per impact and risk.
- Coverage used to locate gaps, not replace assertions.
- Mutation considered for critical logic where appropriate.
- Tests are independent and reproducible.
- Flaky and environment failures are classified.
- Reports list tests run, tests not run, and residual risks.

## 21. Practical Principles

After every change, clarify what is allowed to change and what must continue holding true. Use diffs, dependencies, data flows, coverage, and defect history to locate impacted areas. Select direct tests, impacted regression tests, and broader suites according to risk.

When updating suites, keep expectations anchored to confirmed requirements, protect unchanged behaviors, and never weaken assertions merely to pass builds. Confirm tests are discovered and actually executed; inspect assertions rather than relying solely on counts or coverage; use mutation testing to uncover gaps when warranted.

A post-change test suite remains valuable when it proves new behavior is right, proves critical old behavior remains right, and fails whenever meaningful deviations occur.
