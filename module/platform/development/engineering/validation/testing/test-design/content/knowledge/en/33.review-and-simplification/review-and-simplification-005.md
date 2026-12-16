# Minimizing a Test Suite While Preserving Coverage and Protection Value

A large test suite does not automatically mean strong protection. Over time, tests are added to address bugs, expand features, and verify different layers. Some tests may come to overlap in objective, check unrepresentative data, or verify only implementation details that have since changed. They increase runtime and maintenance costs while critical risks may still remain unprotected.

Test suite minimization is the process of selecting and reorganizing tests to reduce duplication or unnecessary cost while preserving valuable coverage objectives and evidence. You cannot simply delete tests with similar names or keep one test per feature. Two tests calling the same API may protect two different risks; conversely, two tests in different files may verify the exact same condition with the same data and same oracle.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with clear inputs, expectations, and traceability. This article guides you through modeling coverage obligations, identifying duplicate or subsumed tests, evaluating unique contributions and costs, and trimming the test suite while still protecting critical requirements, boundaries, state transitions, and risks.

## 1. What Does Minimizing a Test Suite Mean?

A test suite must provide evidence for what the system must do right and which risks must be detected. Minimizing does not mean shrinking the test count at all costs. The goal is to maintain a sufficiently strong set of tests at reasonable execution and maintenance costs.

When evaluating a test, ask:
- Which requirement, business rule, NFR, contract, or risk does the test protect?
- Which conditions and failure modes are verified?
- Does the test contribute unique evidence not provided by other tests?
- If the test is removed, what kinds of defects might go undetected?
- Can another test cover the same objective with comparable reliability?
- What are the execution, setup, data, environment, and maintenance costs?

A test should only be removed when there is evidence that its protection is fully covered elsewhere or that its objective is no longer within the scope needing protection.

### 1.1. Distinguishing Quantity Reduction from Value Reduction

For example, suppose 10 UI tests create orders with nearly identical data. If all of them merely verify an "Order placed successfully" message, some tests may be repeating the same objective. However, if each test checks different tenant permissions, coupons, inventory, payments, and order statuses, merging them could lose coverage.

| Change | Possible outcome |
|---|---|
| Remove tests duplicating objective, input class, and oracle | Reduces cost without losing protected objectives |
| Move multiple logic cases down to unit/API and keep representative E2E | May reduce runtime and improve diagnosability |
| Delete a test merely because it runs slowly | May discard evidence for a critical risk |
| Keep only the test with highest line coverage | May lose tests protecting other rules or boundaries |
| Merge many tests into one huge multi-branch test | Lowers count yet degrades diagnosability and oracle clarity |

### 1.2. Minimization Differs from Test Selection

These two activities are related but not identical:

- **Test suite minimization:** permanently changing the maintained test set by removing or merging proven-redundant tests.
- **Test selection:** picking a subset to run in a single build or when a code area changes, while the full suite remains intact.

For example, every commit might run only unit and integration tests tied to modified modules, whereas before release the full regression suite still runs. Test selection shortens feedback loops without necessarily removing tests from the regression suite.

## 2. Defining Coverage Obligations Before Trimming

You cannot know which tests are redundant without first defining what needs to be covered. Start by listing coverage obligations from requirements, business rules, and risks.

A coverage obligation can be:
- An acceptance criterion.
- An equivalence class or boundary.
- A condition combination in a decision table.
- A valid or forbidden state transition.
- An invariant that must be preserved.
- A failure mode at a boundary.
- An NFR with specified workload and thresholds.
- A supported contract or configuration.
- A historical regression defect.

### 2.1. Coverage Dimensions to Consider

| Coverage dimension | Example obligation |
|---|---|
| Requirement / acceptance criterion | Active members qualify for discounts |
| Business rule | Subtotal at or above threshold triggers discount |
| Equivalence class | Active member, guest, expired member |
| Boundary | Values below, at, and above threshold |
| Decision combination | Valid membership combined with eligible subtotal |
| State transition | PENDING to PAID; CANCELLED cannot become DELIVERED |
| Invariant | No overselling; no double charging |
| Risk / failure mode | Retry after timeout does not create duplicate payment |
| Integration boundary | Events are not lost after database commit |
| Non-functional requirement | p95 latency meets threshold under specified workload |
| Compatibility | Supported browsers, OSes, or API versions |
| Historical regression | Previously encountered defect does not recur |

Not every test must cover every dimension. Link each test only to obligations that its data, actions, and oracle genuinely verify.

### 2.2. Distinguishing Mandatory from Optimizable Obligations

Before minimizing, classify coverage obligations:
- **Mandatory:** legal, security, financial, safety, contract, or high-risk obligations.
- **Important:** common behaviors, frequent boundaries, core integration flows.
- **Supplementary:** secondary checks, low-risk cases, or corroborating evidence.
- **No longer applicable:** removed behaviors or superseded requirements.

Classification must rely on risk and owner decisions. Never downgrade a mandatory obligation to supplementary merely because its test is hard to run.

## 3. Building a Coverage Matrix

A coverage matrix shows which tests protect which obligations. It serves as the foundation for spotting duplicate tests and single-point coverage protected by only one test.

Example:

| Test ID | BR-01 Discount | BR-02 Guest | RISK-01 Payment duplicate | RISK-02 Oversell | RISK-03 Event loss |
|---|---:|---:|---:|---:|---:|
| T-01 Member boundary unit | ✓ |  |  |  |  |
| T-02 Member discount above threshold | ✓ |  |  |  |  |
| T-03 Guest discount unit |  | ✓ |  |  |  |
| T-04 Checkout API member active | ✓ |  |  |  |  |
| T-05 Checkout UI member active | ✓ |  |  |  |  |
| T-06 Payment retry integration |  |  | ✓ |  |  |
| T-07 Inventory concurrency |  |  |  | ✓ |  |
| T-08 Outbox recovery |  |  |  |  | ✓ |
| T-09 Checkout UI guest |  | ✓ |  |  |  |

The matrix is a simplified model. In practice, each obligation may need multiple levels of evidence, such as:
- Unit tests proving the discount calculation.
- API integration tests proving data and contracts.
- E2E tests proving a critical user journey.

Do not mark coverage just because a test mentions a feature. Verify that preconditions, inputs, actions, and the oracle genuinely check that obligation.

### 3.1. Weighted Coverage Matrix

Some obligations carry higher importance than others. Assign weights based on impact, likelihood, exposure, and mandatory status.

| Coverage obligation | Example weight | Requirement level |
|---|---:|---|
| No double charging | 10 | Mandatory |
| No overselling inventory | 10 | Mandatory |
| No event loss after commit | 9 | Mandatory |
| Accurate discount at boundary | 7 | Important |
| Guest receives no member discount | 6 | Important |
| Minor UI notification wording | 2 | Supplementary |

Weights aid prioritization; they do not replace mandatory requirements. A low-weight obligation may still need retention if required by contract or policy.

## 4. Identifying Duplicate Tests

Duplicate tests provide virtually identical evidence for the same obligation. Do not compare only names, files, or endpoints.

Compare six factors:
1. Objective or protected requirement/risk.
2. Preconditions and initial state.
3. Input class, boundary, or condition combination.
4. Action and traversed boundary.
5. Oracle, invariants, and side effects verified.
6. Failure modes the test can detect.

Two tests qualify as duplicate candidates only when these factors are sufficiently equivalent and removing one loses no necessary evidence.

### 4.1. Duplicate Test Example

T-10:
- Create active member.
- Subtotal 600,000.
- Call pricing service.
- Assert 10% discount.

T-11:
- Create active member.
- Subtotal 600,000.
- Call same pricing service.
- Assert 10% discount.

If both use the same fixture type, layer, and oracle with no environmental or regression-history differences, they may be duplicates. Keep one test with a clear name, stable data, and thorough assertions.

### 4.2. Same Endpoint Does Not Mean Duplicate

Two tests both calling **POST /orders** can protect two distinct objectives:
- A user cannot create an order in another tenant.
- Retrying with the same **idempotency key** does not create a duplicate order.

Same endpoint, yet actor, condition, risk, and oracle differ. Never merge them just for sharing an API.

### 4.3. Same Expected Status Does Not Mean Same Oracle

Two tests both expecting HTTP 403 may verify:
- User lacks role.
- User belongs to another tenant.
- Resource access was revoked.
- Token is valid but lacks scope.

If they assert only status 403, the tests look alike, yet each rule and dataset must be examined. One test may need to verify no data leak, no side effects created, or proper audit event logging.

## 5. Test Subsumption: Does One Test Subsume Another?

Test A potentially subsumes test B if A verifies all important obligations protected by B with equal or better evidence quality. This **subsumption** relationship is stronger than two tests merely looking alike.

Example:
- B checks an active member at subtotal 600,000.
- A checks a dataset of 499,999, 500,000, and 600,000 with proper assertions for each case.
- If A runs at the same layer or provides appropriate evidence, B may no longer contribute uniquely.

However, an integration test does not automatically subsume a unit test merely because it runs through the same logic. Unit tests can check many independent branches and boundaries faster and diagnose more easily. Integration tests provide evidence of wiring, serialization, and persistence. Differing evidence levels must be recognized.

### 5.1. Conditions for Concluding Subsumption

Before removing test B, verify:
- Every coverage obligation of B is present in A.
- A constructs the exact data and conditions of B.
- A's oracle checks the same outcomes or invariants.
- A runs stably in a reliable environment.
- A does not rely on mocks for a boundary that B verifies against real dependencies.
- Feedback time when A fails remains adequate for diagnosis.
- No regression history or policy requires keeping B separate.

### 5.2. Do Not Confuse Subsuming Tests with Stronger-Everywhere Tests

An E2E test traverses more components than a unit test, yet is not inherently better for every obligation. E2E tests are typically slower, prone to environmental noise, and harder to pinpoint root causes. Unit tests check boundary values with high precision.

Rather than choosing a single layer, keep a multi-layer evidence suite:
- Unit for rules and boundaries.
- Integration for transactions, contracts, and persistence.
- E2E for selected critical journeys.

Minimization reduces redundancy within and across layers while preserving genuinely needed complementary evidence.

## 6. Evaluating Each Test's Unique Contribution

A test is especially valuable if it is the sole test covering an obligation or failure mode. Before deleting, identify **unique coverage obligations** protected by that test.

Examples:
- Only T-06 tests retrying after the payment provider committed yet the response was lost.
- Only T-07 tests concurrency when one unit of inventory remains.
- Only T-08 tests outbox behavior when the broker is unavailable after DB commit.

Even if these tests run slower, they protect high risks and should not be dropped simply because other tests cover the same feature.

### 6.1. Unique Coverage Is More Than a Checkmark ✓

Verify the test genuinely creates the condition:
- Concurrency tests must fire concurrent requests, not run sequentially.
- Payment timeout tests must inject the fault after provider commit if the objective is unknown outcome.
- Outbox tests must fail the broker after the database commits.
- Authorization tests must use genuinely distinct actors or tenants.
- NFR tests must generate load and measure metrics against thresholds.

A checkmark ✓ in a matrix without concrete conditions and oracles creates false coverage.

## 7. Evaluating Test Cost and Reliability

Coverage is one side; cost and reliability are the other. A test may cover many obligations yet:
- Take very long to run.
- Require hard-to-provision environments.
- Fail flakily.
- Create hard-to-clean-up data.
- Fail without pointing to the cause.
- Depend on external services.
- Be difficult to parallelize.

Factors to record:

| Factor | Evaluation question |
|---|---|
| Execution time | How long does it take to run and wait for results? |
| Setup cost | How many dependencies and fixtures must be initialized? |
| Maintenance cost | Does it frequently break when implementation changes? |
| Flakiness | What is the rate of unstable failures? |
| Diagnostic value | When it fails, can the cause be pinpointed? |
| Isolation | Can it run in parallel without data collisions? |
| Environment dependency | Does it require a special sandbox or environment? |
| Unique protection | Is there an obligation only this test protects? |
| Risk importance | If dropped, what is the potential consequence? |

Do not rank tests solely by execution time. A 10-minute test protecting payment idempotency can be far worthier to keep than a 2-second test without a clear objective.

### 7.1. A Flaky Test Is Not Automatically Redundant

A flaky test has outcomes that vary inconsistently under equivalent conditions. It may reflect:
- A real race condition.
- Shared test data.
- Environment-dependent timing or clock behavior.
- Unstable dependencies.
- Unsynchronized oracles.
- Incomplete cleanup.

If the test protects a high risk, investigate and stabilize it. Quarantine may serve as a temporary pipeline measure, provided it has an owner, reason, and review deadline. Never delete a test just to improve pass rates.

## 8. Estimating Protection Value

A simple evaluation model can support decisions. The model is not a mandatory standard and should not replace review.

One way to view it:

~~~text
Test value =
  unique risk-weighted coverage
  x evidence confidence
  x diagnostic usefulness
  ------------------------------------------------
  execution cost + maintenance cost + instability cost
~~~

Where:
- **Unique risk-weighted coverage:** weight of obligations for which the test is the sole or key complementary evidence.
- **Evidence confidence:** trustworthiness of the environment, oracle, and actually tested boundaries.
- **Diagnostic usefulness:** ability to pinpoint root cause when the test fails.
- **Execution cost:** runtime and compute resources.
- **Maintenance cost:** effort to keep the test accurate as requirements and implementations change.
- **Instability cost:** effort investigating flaky results and reruns.

You do not need an exact numerical score for every test. The model prevents reviewers from equating "slow test" with "low-value test."

### 8.1. Decision Table for Keep, Fix, or Remove

| Unique protection | Risk | Confidence | Cost | Reference decision |
|---|---|---|---|---|
| High | High | High | Moderate | Keep |
| High | High | Low | High | Fix or replace; do not delete yet |
| Low | Low | High | High | Consider merging or removing |
| Low | High | Low | Low | Improve oracle or test layer |
| Exact duplicate | Low/Moderate | Equivalent | One test cheaper | Keep the better representative |
| Same objective, different boundary | High | Different | Moderate | Keep both if protecting distinct conditions |

## 9. Using the Set Cover Problem as a Supporting Tool

When facing many tests and many coverage obligations, selecting a subset can be modeled as **Set Cover**:
- Set U: obligations needing coverage.
- Each test Tᵢ: set of obligations the test genuinely verifies.
- Cost Cᵢ: runtime, resources, and maintenance.
- Weight Wⱼ: importance of each obligation.

The goal is choosing a subset of tests with reasonable total cost while covering all mandatory obligations.

Optimal subset selection can become complex when suites are large and constrained. A greedy heuristic can help rank candidates, though results must be reviewed.

### 9.1. Marginal-Contribution Selection Heuristic

You can iterate as follows:
1. Pre-select tests mandated by policy or risk.
2. Compute remaining uncovered coverage obligations.
3. For each remaining test, sum the weights of newly covered obligations.
4. Divide the new contribution by estimated cost.
5. Select the test with the highest contribution-to-cost ratio.
6. Update the set of missing obligations.
7. Repeat until all mandatory obligations are covered.
8. Review excluded tests to ensure no loss of layered evidence or historical value.

Illustrative pseudocode:

~~~python
selected = set(mandatory_tests)
uncovered = required_obligations - coverage(selected)

while uncovered:
    candidates = []

    for test in remaining_tests - selected:
        new_items = coverage(test) & uncovered
        weighted_gain = sum(weight(item) for item in new_items)
        cost = estimate_cost(test)

        if new_items:
            score = float("inf") if cost == 0 else weighted_gain / cost
            candidates.append((score, test))

    if not candidates:
        raise CoverageGap(uncovered)

    best_test = max(candidates, key=lambda item: item[0])[1]
    selected.add(best_test)
    uncovered -= coverage(best_test)
~~~

This code illustrates the concept only. You must handle zero-cost cases, test-layer constraints, dependencies, co-located test groups, and obligations requiring multiple types of evidence. Never let an algorithm auto-delete tests without human review.

### 9.2. When One Obligation Requires Multiple Pieces of Evidence

Basic Set Cover typically treats an obligation as covered once at least one test covers it. Yet some risks demand independent evidence across layers:
- Unit test verifying idempotency logic in the service.
- Integration test verifying provider references are never duplicated.
- Recovery test verifying response loss after commit.

In such cases, model the obligation as separate obligations—such as **idempotency_logic**, **provider_contract**, and **unknown_outcome_recovery**—instead of one generic "payment idempotent" obligation.

## 10. Example: Minimizing a Checkout Test Suite

Assume checkout has these requirements:
- BR-01: Active members get a discount when subtotal meets the threshold.
- BR-02: Guests do not receive member discounts.
- RISK-01: Retrying after payment timeout does not double charge.
- RISK-02: Never oversell inventory under concurrent requests.
- RISK-03: Events are not lost after database commit when the broker is unavailable.

Initial test list:

| Test | Description | Assumed cost |
|---|---|---:|
| T-01 | Unit member discount at threshold | 1 |
| T-02 | Unit member discount above threshold | 1 |
| T-03 | Unit guest receives no discount | 1 |
| T-04 | API checkout active member | 4 |
| T-05 | UI checkout active member | 8 |
| T-06 | Payment retry after response loss | 6 |
| T-07 | Inventory concurrency | 7 |
| T-08 | Outbox recovery on broker failure | 7 |
| T-09 | UI checkout guest gets no discount | 8 |
| T-10 | Unit test calling private discount helper | 1 |

Costs are illustrative relative points, not actual minutes.

### 10.1. Identifying Contributions

- T-01 and T-02 test two distinct value classes. If requirements only need proof of the boundary and formula at those values, they can be parameterized while keeping each case in reports.
- T-03 protects the guest path.
- T-04 tests API integration, data, and checkout contract.
- T-05 tests the member UI journey. It can add evidence for UI rendering and frontend integration.
- T-06 protects payment unknown outcome.
- T-07 protects the inventory invariant under concurrency.
- T-08 protects outbox and event recovery.
- T-09 may largely overlap T-03 if it checks only the same guest rule; however, if it protects UI content or price display, document that objective separately.
- T-10 only tests a private helper. If it has no separate technical contract or risk, replace with public behavior tests or retire after verification.

### 10.2. An Acceptable Minimized Set

Suppose T-04 already verifies member discounts at the API and T-05 only checks that same outcome in the UI without a dedicated UI objective. We can keep T-01, T-02, T-03, T-04, T-06, T-07, and T-08; consider retiring T-05 or scoping it to check one representative UI journey; review T-09 after confirming no separate display oracle exists; and replace or retire T-10 if no technical objective is found.

Never drop T-06, T-07, or T-08 merely because T-04 runs through checkout successfully. T-04 does not inject the faults and interleavings those three tests verify.

### 10.3. Before-and-After Comparison

| Obligation | Before minimization | After minimization |
|---|---|---|
| Member discount boundary | T-01, T-02, T-04, T-05 | T-01, T-02, T-04 |
| Guest discount | T-03, T-09 | T-03 |
| Payment unknown outcome | T-06 | T-06 |
| Inventory concurrency | T-07 | T-07 |
| Outbox recovery | T-08 | T-08 |
| UI presentation | T-05, T-09 if separate assertions exist | Keep one UI test if mandatory obligation |

The resulting set has fewer tests while preserving critical obligations. If UI presentation is a separate requirement, keep the corresponding UI evidence; never use an API test to claim UI rendering coverage.

## 11. Merging Tests Without Losing Diagnosability

Merging tests can reduce repeated setup, yet an overly large test often increases the number of potential failure causes.

For example, a single checkout test might:
- Create a user.
- Create a cart.
- Apply a coupon.
- Reserve inventory.
- Pay.
- Create an order.
- Emit an event.
- Send an email.

If the test fails at the end, it is hard to tell whether the bug is in discount rules, inventory, payment, persistence, or notifications. If each step has a distinct objective, keep small tests at appropriate layers and retain only a few representative E2E tests.

### 11.1. When Is Merging Appropriate?

Merging fits when:
- Tests share the same objective.
- Conditions and data do not represent different equivalence classes.
- Oracles are equivalent.
- Separate outcomes or owners are not required.
- Parameterizing does not obscure which row failed.
- The merged test introduces no extra side effects or hard-to-control dependencies.

### 11.2. When Should You Avoid Merging?

Do not merge if:
- Tests protect different risks.
- Tests verify different boundaries or transitions.
- One test requires a real dependency while the other intentionally uses a mock.
- One test is a regression for a critical incident.
- Merging lets one failure mask subsequent assertions.
- One test runs standalone whereas the merged test demands a special environment.
- Tests need different execution frequencies or priority levels.

## 12. Preserving Multi-Layer Evidence

A balanced test suite typically spans multiple layers because each layer catches a different category of defects.

| Layer | Protection value | Example |
|---|---|---|
| Unit | Logic, boundaries, decision rules, local invariants | Discount calculation |
| Component/service | Service behavior and collaborators | Coupon eligibility |
| API integration | Contracts, validation, auth, persistence | Checkout request and order state |
| Database integration | Transactions, constraints, isolation, locking | No lost updates |
| Message integration | Publishing, acknowledgement, redelivery | Outbox and consumer dedup |
| UI/E2E | User journeys and cross-component wiring | Member checkout |
| NFR | Performance, reliability, and capacity | Load, soak, and recovery metrics |

Not every rule needs tests at every layer. Choose layers based on where the oracle is best observed and which defect classes must be caught. Reserve higher-layer tests for cross-boundary risks or critical journeys.

## 13. Change-Based Test Selection

If the goal is shortening CI duration, select tests based on change impact:
- Modified files or modules.
- Dependency graph.
- Related requirements and risks.
- Test tags or ownership.
- Defect history and high-churn areas.
- Mandatory smoke or contract tests.

Examples:
- Modifying pricing rules: run unit boundary, pricing service, checkout API, and one representative E2E test.
- Modifying payment adapter: run contract, payment integration, idempotency/recovery, and critical checkout tests.
- Modifying outbox publisher: run database/outbox, broker integration, redelivery, and recovery tests.

Test selection must never skip tests mandated by policy. Periodic or pre-release full regressions are needed to catch dependencies missed by impact analysis.

### 13.1. Avoid Relying Solely on Failure History

A test that has never failed can still protect a high risk. Test selection based only on failure history can drop critical tests that rarely trigger defects. Use history as an auxiliary signal, not the sole criterion.

## 14. Impact Assessment Before Deleting Tests

Before retiring a test, conduct a controlled review:

1. Read the objective, requirement/risk link, preconditions, and oracle.
2. Identify unique coverage obligations.
3. Find other tests that might subsume the objective.
4. Compare test layers and verified boundaries.
5. Inspect defect history that the test previously caught.
6. Check whether the test is invoked by any suite, pipeline, or release gate.
7. Check whether fixtures, setups, or artifacts are shared with other tests.
8. Run the replacement candidate and verify its oracle.
9. Update traceability and record the rationale.
10. Retire via a reversible process in case a gap emerges.

Never delete a test first and look for proof of intact coverage afterward. Verify replacement tests before retiring old ones.

### 14.1. Recording Decisions

A minimization decision should include:
- Test ID under review.
- Related requirements/risks and coverage obligations.
- Replacement test or rationale why no replacement is needed.
- Differences in layer, oracle, and boundary.
- Verification run results.
- Owner and decision timestamp.
- Residual risks or unproven coverage areas.

## 15. Measuring Effectiveness After Minimization

After modifying the suite, compare before and after under identical conditions.

Useful metrics:
- Total execution time.
- CI feedback time.
- Flaky rate.
- Percentage of diagnosable failures.
- Count of protected coverage obligations.
- Count of requirements/risks lacking evidence.
- Defects detected per layer.
- Setup and maintenance cost.
- Percentage of tests requiring retry or quarantine.

Example:

| Metric | Before | After | Interpretation |
|---|---:|---:|---|
| Test count | 420 | 350 | Reduced by 70 tests after review |
| Suite duration | 48 min | 34 min | Shorter runtime |
| Flaky rate | 3.2% | 1.1% | Improved if measured with same definition |
| Mandatory coverage obligations | 100% | 100% | Must be preserved |
| High-risk obligations with evidence | 100% | 100% | Must not degrade |
| Requirements lacking tests | 4 | 4 | Unchanged; still needs decision |
| Tests with weak oracles | 18 | 9 | Improved or replaced |

Numbers are illustrative. Do not treat lower test counts or shorter CI times as the sole proof of success.

## 16. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Deleting tests with similar names | May lose distinct coverage | Compare objective, data, oracle, and risk |
| Optimizing only line coverage | Misses business rules and failure modes | Use requirement/risk coverage |
| Keeping only the fastest tests | Loses integration or recovery evidence | Balance cost against unique protection |
| Pushing everything into E2E | Slow, hard-to-diagnose suite | Pick right layer for each oracle |
| Merging tests into huge scenarios | One failure masks multiple causes | Split by independent objectives |
| Immediately deleting flaky tests | May ignore real races or bugs | Investigate, fix, time-boxed quarantine |
| Assuming integration subsumes unit | Loses detailed boundary and logic checks | Evaluate evidence quality by layer |
| Applying Set Cover mechanically | Misses obligations needing multi-layer proof | Add constraints and manual review |
| Selecting tests only by fail history | Drops tests guarding rare severe risks | Use risk and policy as mandatory rules |
| Deleting first, checking later | Creates hard-to-trace gaps | Verify replacement before retiring |
| Measuring only CI duration | Unclear if protection degraded | Compare coverage and evidence alongside cost |

## 17. Test Suite Minimization Process

1. **Lock scope:** define module, suite, release, or pipeline to minimize.
2. **Establish baseline:** save test inventory, coverage, execution time, flaky rate, and defect history.
3. **List coverage obligations:** requirements, rules, boundaries, states, risks, contracts, and NFRs.
4. **Build matrix:** determine which tests genuinely protect each obligation.
5. **Spot redundant candidates:** duplicates, subsumed, stale, weak-oracle, or implementation-only tests.
6. **Evaluate unique contributions:** find single-test obligations and obligations needing multi-layer evidence.
7. **Evaluate cost and reliability:** runtime, setup, maintenance, flakiness, and diagnosability.
8. **Choose actions:** keep, fix, parameterize, split, merge, move, replace, or retire.
9. **Verify replacements:** execute and check oracles before removing old tests.
10. **Update traceability:** log requirement/risk mappings and decisions.
11. **Compare post-change:** mandatory coverage, high-risk evidence, runtime, and stability.
12. **Monitor:** re-review when requirements, architecture, or risks change.

### 17.1. Checklist Before Removing a Test

- Which requirement, risk, contract, or invariant does the test protect?
- Is that obligation still valid?
- Does the test contribute unique coverage?
- Does another test subsume the same input class, boundary, and oracle?
- Does the replacement provide the same evidence level at needed boundaries?
- Does the test have a history of catching critical defects?
- Does the test hold dependencies or artifacts used by other tests?
- If removed, does any risk go untested?
- Can the test be fixed or moved to another layer instead of deleted?
- Does the decision have an owner, rationale, and evidence?

### 17.2. Post-Minimization Verification Checklist

- Are all mandatory coverage obligations still protected?
- Do high risks still have sufficient evidence?
- Were any important boundaries or state transitions lost?
- Have replacement tests passed in appropriate environments?
- Do tests at different layers still contribute complementary value?
- Does pre-release full regression still include mandatory tests?
- Did flaky rate and diagnostic value improve?
- Is bidirectional traceability updated?
- Do remaining gaps have owners and risk-acceptance decisions?

## 18. Conclusion

Test suite minimization must start from coverage obligations and risks, not from test counts. Identify which requirement, boundary, state transition, or failure mode each test protects; find genuinely duplicate or subsumed tests; and evaluate unique contributions, oracle quality, evidence layers, and costs.

Only remove a test after verifying its objective is protected elsewhere or no longer applies. Retain tests essential for high risks, important regressions, and boundaries that other tests cannot prove. After trimming, re-measure coverage, evidence quality, stability, and execution cost. A better test suite is one that is easier to maintain and diagnose while still catching the defects the system must avoid.
