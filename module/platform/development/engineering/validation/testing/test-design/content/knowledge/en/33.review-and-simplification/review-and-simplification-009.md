# Evaluating Test Design Using Real Defects or Appropriate Mutants

In **VALIDATION_TESTING_TEST_DESIGN**, a passing test alone does not prove the test can detect bugs. A test can execute the exact lines of code yet have assertions that are too weak, data that fails to trigger key conditions, or an oracle that repeats the implementation's mistake. To evaluate detection strength, confront the test with an intentional change that breaks behavior and observe whether the test catches it.

Two useful sources of evidence are **real defects** and **appropriate mutants**:

- A real defect is a bug that previously occurred in the product, reproduced with concrete inputs and state.
- A mutant is a small, deliberate variant of the logic representing a plausible way the implementation could be wrong.

Real defects show whether tests protect against failure modes that have actually occurred. Mutants help probe additional plausible deviations even when no corresponding incident has happened yet. Both must tie cleanly to requirements, risks, and expected results.

This lesson guides you through evaluating test designs using defect-based regressions and mutation testing, selecting business-relevant mutants, interpreting killed/survived outcomes, identifying equivalent or unreachable mutants, and turning evaluation outcomes into targeted test improvements.

## 1. Why Evaluate Test Detection Strength?

A test can pass because:
- Inputs do not reach the buggy branch.
- Preconditions differ from the conditions triggering the bug.
- Assertions check overly generic properties like non-empty or greater than zero.
- Expected results are computed using the same logic as production.
- The test checks only the response while ignoring committed data or side effects.
- Mocks replace the exact boundary needing verification.
- The test fails to observe the final outcome of the workflow.

Evaluating with real defects or mutants answers the question: **if this behavior changes in a specific way, does the test fail for the right reason?**

This tests the quality of test design, rather than merely counting executed lines of code.

## 2. Two Complementary Evidence Sources

| Source | Evidence provided | Strengths | Limitations |
|---|---|---|---|
| Real defect | Test reproducing a past bug | Close to real operational behavior and conditions | Reflects only bugs already discovered and logged |
| Mutant | Test catching a deliberately injected deviation | Systematically probes many failure forms | Quality depends on choosing meaningful mutants |

Neither source completely replaces the other. Regression tests for major incidents preserve lessons learned from outages. Mutants expand evaluation to similar deviations or unseen conditions.

## 3. Starting from Requirements and Risks

Before creating mutants, identify the behavior needing protection:
- Requirement or business rule ID.
- Input conditions and initial state.
- Action performed.
- Expected result.
- Invariants or side effects to preserve.
- Impact severity if behavior fails.

Example:

~~~text
Requirement: INV-RESERVE-04
Rule: Cannot reserve a quantity greater than available stock.
Given: Available quantity = 5.
When: Request reserve quantity = 6.
Then: Request is rejected; available quantity remains 5;
      no reservation is created.
~~~

From this rule, mutants can alter the comparison operator, remove the quantity check, or corrupt inventory updates. Every mutant should relate to a plausible way the rule can be violated.

## 4. What Is a Real Defect?

A real defect is an observed system deviation backed by evidence such as:
- Incident or defect ticket.
- Sanitized logs/traces stripped of sensitive data.
- Triggering request or event.
- Before-and-after state.
- Affected code version.
- Environmental or configuration conditions.
- Verified fix.

Do not use vague descriptions like "payments occasionally fail" as a test case. Find the specific trigger: redelivery of the same event, response timeout after provider capture, or two concurrent requests sharing an idempotency key.

## 5. Turning a Defect into a Regression Test

A defect regression test should reproduce the trigger and verify proper behavior after the fix.

Process:

1. Identify the version or state where the bug existed.
2. Collect required inputs, state, and operation sequence.
3. Minimize the scenario while keeping the bug-triggering condition intact.
4. Establish expected results from requirements or contracts.
5. Write the test and prove it fails on the buggy version if possible.
6. Verify the test passes after the fix.
7. Retain the test in an appropriate suite to prevent recurrence.

Tests should fail due to broken behavior, not setup errors, missing services, or stale fixtures.

## 6. Creating a Minimal Reproduction Scenario

Real incidents often involve many requests, users, services, and records. Regression tests should keep only the minimum needed to reproduce:
- Triggering input.
- Initial state.
- Relevant data relationships.
- Event or operation sequence.
- Timing/concurrency if required.
- Required dependency response or fault.

Do not remove concurrency if the bug only manifests when two operations run simultaneously. Do not retain heaps of unrelated data merely because they appeared in incident logs.

For duplicate events, a minimal scenario can be one order, one payment event, and two deliveries of the same event ID. Two different event IDs test two separate operations rather than reproducing duplicate delivery of the same event.

## 7. Proving the Regression Test Actually Catches the Bug

When runnable against the pre-fix version:
- The test must fail on buggy code with the expected assertion.
- The test must pass on fixed code.
- Failure must not stem from differing environments or fixtures.

If running the old version is impossible, document why and verify by creating an equivalent condition or a mutant mimicking the exact deviation. Never claim a test proves reproducibility if it has only ever passed on current code.

A regression test written after a fix can still be weak if its expected result fails to distinguish the old buggy behavior from the new right behavior.

## 8. Mutants and Mutation Testing

A mutant is a version of the program with a small, intentional modification. Mutation testing runs the test suite against mutants to see whether tests detect the changes.

Original code example:

~~~ts
if (requestedQuantity > availableQuantity) {
  throw new InsufficientStockError();
}
~~~

Mutant:

~~~ts
if (requestedQuantity >= availableQuantity) {
  throw new InsufficientStockError();
}
~~~

The mutant alters behavior when the request equals exact available stock. If rules allow reserving all remaining stock, a test with `requestedQuantity` equal to `availableQuantity` must detect the mutant.

Mutants are only meaningful if they represent a plausible bug observable across the contract under test.

## 9. Distinguishing Mutants from Syntax or Build Errors

A useful mutation must produce a program that can be tested meaningfully. If a change breaks compilation, a build failure does not prove assertions caught a business deviation.

Classification:
- **Valid mutant:** code compiles/runs and has altered semantics.
- **Invalid mutant:** code fails to compile or run because mutation broke syntax/types.
- **Equivalent mutant:** code differs in form without changing observable behavior within the considered domain.
- **Unreachable mutant:** mutated location cannot be executed under test conditions or configurations under study.

Invalid mutants should be excluded from mutation adequacy denominators or reported separately per tool convention. Never count compile errors as valuable kills for test logic.

## 10. Common Outcomes of a Mutation Run

| Outcome | Meaning | Review action |
|---|---|---|
| Killed | Test failed because mutant altered observable behavior | Inspect assertion and failure to confirm test caught the exact deviation |
| Survived | Suite still passed on mutant | Check for missing inputs, paths, oracles, or assertions |
| No coverage | Tests did not execute mutated code region | Add path coverage if region belongs to objectives/risks |
| Timed out | Mutant or test failed to finish within limit | Check whether timeout stems from mutant behavior or infra/test |
| Invalid | Mutant failed to form a valid program | Exclude or fix mutation operator |
| Equivalent | No observable behavioral difference in considered domain | Record evidence and exclude from score per policy |

Status names and tool reporting vary. Always read tool conventions before computing scores.

## 11. What Does a Killed Mutant Mean?

A mutant counts as killed when the test suite detects the change and fails. However, inspect the failure:
- Did the assertion check the exact altered behavior?
- Did the test fail due to an unrelated setup error?
- Did the mutant crash the service before reaching assertions?
- Did the test fail due to unstable timing or environment?

A failure caused by violating the right invariant is strong evidence. A failure caused by import errors, uninitialized fixtures, or infrastructure timeouts does not prove the test has a good oracle.

Therefore, do not just count KILLED statuses; inspect causes of critical kills, especially on high-risk business flows.

## 12. Survived Mutants Are Signals to Investigate

A survived mutant can point to:
- No test reaching that line of code.
- Tests executing the code yet inputs failing to distinguish original from mutant.
- Overly weak assertions.
- Oracle using the same mutated logic.
- Changed outcomes going unobserved.
- Mutant not affecting contracted behavior.

Do not blindly add assertions for every surviving mutant. First determine whether the mutant represents a realistic bug and whether that behavior sits within protected scope.

## 13. Equivalent Mutants

An equivalent mutant alters code without producing any behavioral difference within the considered input domain or environment.

For instance, if `quantity` is already validated to be strictly greater than 0 before a branch, altering an expression in that branch that differs only for negative numbers creates no difference on the reachable domain.

Equivalent mutants are hard to detect automatically. Base judgments on:
- Preconditions and invariants.
- Valid input domain.
- Language/compiler semantics.
- Reachable paths to the mutated site.
- Observable outputs and side effects.

Do not label a mutant equivalent merely because writing a killing test is hard. Without sufficient evidence, mark it for investigation rather than discarding it.

## 14. Unreachable Mutants

A mutant can survive because its code path never executes:
- Feature flag disabled.
- Test configuration does not enable the adapter.
- Tests hit cache only.
- Inputs are rejected by validation before reaching the mutated block.
- Dependency mocks bypass that implementation.
- Code path only runs on another platform.

This is a coverage/path gap rather than necessarily a weak oracle. Check coverage or instrumentation to see whether tests reach the mutated location.

If the code path belongs to product commitments, add tests triggering it. If out of scope or unreachable per contract, document the rationale.

## 15. Common Mutation Operators

A mutation operator is a rule generating code variants. Common groups:

| Group | Change | Bugs simulated |
|---|---|---|
| Boundary | `>` to `>=`, `<` to `<=` | Off-by-one errors at boundaries |
| Boolean | `&&` to `\|\|`, negated conditions | Wrongly allowed/denied branches |
| Arithmetic | `+` to `-`, `*` to `/` | Wrong money, quantity, or ratio calculations |
| Constant | Replace constants or limits | Wrong timeouts, limits, fees, or thresholds |
| Return value | Replace result with true/false/null/default | Returning wrong data or dropping data |
| Conditional removal | Remove a guard/validation | Accepting invalid inputs or states |
| Comparison | Swap comparator or operand | Wrong sorting, min/max selection, or access checks |
| Exception | Remove throw or alter error branch | Errors not rejected properly |
| State update | Remove or alter assignment | Missing or incorrect state transitions |

Select operators suited to the language and domain. Not every operator fits every module.

## 16. Selecting Mutants Aligned with Business Rules

Appropriate mutants should satisfy:
- Could arise from ordinary programming mistakes.
- Alters a meaningful condition or calculation.
- Resides in code tied to requirements/risks.
- Can be triggered by valid inputs/states.
- Produces an observable difference under the contract.
- Has a clear expected result to judge right/wrong.

Examples:
- Inventory: `requested > available` changed to `requested >= available`.
- Pricing: subtracting discount before adding shipping when order matters.
- Authorization: removing tenant ownership predicate.
- Payment: removing processed idempotency-key check.
- State machine: allowing CANCELLED to transition to SHIPPED.
- Pagination: changing `>` to `>=` at cursor boundary.
- Retry: altering max retry count or removing retry limit.

A mutant that merely renames variables or restructures code without changing behavior does not evaluate detection strength.

## 17. Example Boundary Mutant for Inventory

Rule: reservation requests equal to exact available stock are accepted; requests exceeding it are rejected.

Original code:

~~~ts
function canReserve(requested, available) {
  return requested <= available;
}
~~~

Mutant:

~~~ts
function canReserve(requested, available) {
  return requested < available;
}
~~~

Test data needs at least:

| Requested | Available | Expected |
|---:|---:|---|
| 4 | 5 | Allowed |
| 5 | 5 | Allowed |
| 6 | 5 | Rejected |

If testing only `requested = 4` and `available = 5`, both original and mutant return true. The test cannot distinguish the two implementations. The exact-boundary case is essential to kill the mutant.

## 18. Example Mutant for Tenant Access Control

Rule: users can only read resources belonging to their own tenant.

Original code:

~~~ts
return invoice.tenantId === currentUser.tenantId;
~~~

Mutant:

~~~ts
return true;
~~~

An effective test requires:
- Tenant A and Tenant B.
- User belonging to Tenant A.
- Invoice belonging to Tenant B.
- Request from User A to read Invoice B.
- Expected: rejected, and response reveals no invoice data.

If fixtures contain only one tenant, the test can pass on both original and mutant because no cross-tenant resource exists to test.

## 19. Example Mutant for Idempotency

Rule: reprocessing the same payment operation creates no extra payment records or events.

Illustrative original code:

~~~ts
if (inbox.hasProcessed(event.id)) {
  return;
}
await applyPayment(event);
await inbox.markProcessed(event.id);
~~~

Mutant removing the duplicate guard:

~~~ts
await applyPayment(event);
await inbox.markProcessed(event.id);
~~~

Tests must resend the exact same event ID and payload. Expected:
- Order stays in valid state.
- Only one payment record exists.
- Only one OrderPaid event is emitted.
- No second payment side effect occurs.

If the test sends two different event IDs, those are two distinct events and do not prove duplicate detection.

## 20. Example Mutant for State Transitions

Rule: a DELIVERED order cannot transition back to CANCELLED.

Original code:

~~~ts
if (currentState === "DELIVERED") {
  throw new InvalidTransitionError();
}
~~~

Mutant removing the rejection condition:

~~~ts
if (false) {
  throw new InvalidTransitionError();
}
~~~

Tests require:
- Create order in DELIVERED state.
- Invoke cancel operation.
- Assert domain error or response contract.
- Re-read order and confirm it stays DELIVERED.
- Confirm no OrderCancelled event or unauthorized refund is issued.

Asserting only the exception without re-reading state can miss side effects executed before the exception was thrown.

## 21. Arithmetic Mutants for Pricing

Assume rule:

~~~text
total = subtotal + shipping - discount
~~~

Mutants can include:
- Adding discount instead of subtracting.
- Omitting shipping.
- Subtracting discount twice.
- Using faulty integer division.
- Changing rounding order.
- Replacing fee with wrong constant.

Pick test data so each deviation yields a distinct expectation. If `shipping = 0`, a mutant omitting shipping can survive. If `discount = 0`, mutants omitting or flipping the sign of discount can go undetected.

A strong pricing suite needs non-zero values and boundary cases exposing every component, paired with expected values calculated independently from confirmed rules.

## 22. Mutants for Validation and Error Handling

Simulated changes can include:
- Removing required-field validation.
- Loosening min/max limits.
- Accepting unsupported enums.
- Mapping dependency timeouts to success.
- Dropping error mapping and returning generic errors.
- Retrying permanent errors too.
- Swallowing exceptions and returning defaults.

Tests must verify both response/error codes and state plus side effects. For example, when quantity is invalid, do not just expect HTTP 4xx; confirm no order or reservation was created.

## 23. Mutants for Concurrency and Transactions

Simulated mutants can include:
- Removing unique checks.
- Removing optimistic version checks.
- Reading balance outside transactions and writing unconditionally.
- Removing locks or compare-and-set.
- Committing state before writing outbox records.
- ACKing messages before commit.

These mutants generally need integration/concurrency tests and cannot be thoroughly evaluated by mocked unit tests.

Tests must control interleaving with barriers/latches or equivalent mechanisms. Running two requests sequentially may fail to trigger race conditions.

## 24. Evaluating the Oracle When a Mutant Survives

If a mutant was triggered yet tests still pass, inspect the oracle:
- Is the expected value independent?
- Are assertions specific enough?
- Are the right fields or states checked?
- Are key side effects overlooked?
- Are tolerances overly wide?
- Are the right identities/keys compared?
- Is committed persistence verified?

For example, a mutant dropping shipping fees survives when assertions check only `total > 0`. The fix is not adding any random assertion, but checking `total` against an exact expected value from the business formula.

## 25. Evaluating Data When a Mutant Survives

If a mutant survives, compare inputs against conditions distinguishing the two versions:
- Mutant changing `>` to `>=`: requires exact-boundary input.
- Mutant dropping discount checks: requires non-zero discount.
- Mutant dropping tenant filters: requires resources from another tenant.
- Mutant dropping idempotency: requires resending the same operation ID multiple times.
- Mutant changing timezones: requires timestamps near day boundaries or DST transitions if relevant.

Data must make the outputs of original code and mutant differ. A non-discriminating test case cannot kill a mutant no matter how syntactically clean its assertions are.

## 26. Evaluating Execution Paths and Observation Points

When a mutant survives, inspect in order:

1. Does the test reach the mutated code region?
2. Do inputs trigger the differing condition?
3. Does the change propagate to outputs/state/side effects?
4. Does the test read the right observation point?
5. Does the oracle compare precisely enough?

If tests never reach the code, that is a coverage/path gap. If code executes yet inputs do not alter outcomes, that is a test data gap. If outputs differ yet assertions still pass, that is an oracle/assertion gap.

Accurate diagnosis fixes the real issue instead of adding duplicate tests.

## 27. Mutation Score and Interpretation

A common calculation:

~~~text
Mutation score =
  killed valid non-equivalent mutants
  ----------------------------------- x 100%
  all valid non-equivalent mutants
~~~

Depending on the tool, the denominator may be expressed as killed plus survived after excluding equivalent/invalid mutants; no-coverage and timeout cases may have specific rules. Follow your tool's definition and explicitly note which categories are excluded or included in the denominator.

Example: 80 valid non-equivalent mutants; 60 killed and 20 survived. Mutation score is 75%.

This score describes only the selected mutant set. It does not mean 75% of all possible bugs are detected or that the product is 75% safe.

## 28. Why Not Chase an Absolute Score?

A high mutation score can mislead if:
- Mutants chosen were trivial or misaligned with business logic.
- Equivalent mutants were misclassified.
- Many mutants do not affect contracts.
- Tests failed due to compile/setup rather than assertions.
- Only a small slice of code was run.
- Test assertions are overly coupled to implementation details.

Low scores also require interpretation:
- Critical code areas may genuinely lack tests.
- Operators may generate unsuitable mutants.
- Many mutants may be unreachable in the test environment.
- Integration tests may be needed rather than unit tests.

Inspecting each surviving mutant matters more than staring at one aggregate percentage.

## 29. Prioritizing Mutants by Risk

Do not mutate every line with equal priority. Prioritize:
- Rules calculating money, balances, inventory, and limits.
- Authorization and tenant isolation.
- Critical state transitions.
- Idempotency, retries, and duplicate handling.
- Transactions, outbox, and message acknowledgments.
- Boundaries of time, limits, and pagination.
- Error handling affecting side effects.

Consider factors such as:
- Impact on failure.
- Likelihood of bug occurrence.
- Flow traffic/popularity.
- Incident history.
- Difficulty of production detection.

Record rationale for mutant selection so reviewers understand why certain mutants took priority.

## 30. Change-Focused Mutation Testing

When a pull request modifies high-risk logic, prioritize mutants in changed areas:
- Newly added/modified conditions.
- Comparison operators.
- Formulas.
- Enum/error mappings.
- State updates.
- Retry/timeout conditions.
- Authorization predicates.

Change-focused mutation lowers cost and targets where regressions are likeliest. Broader tests remain needed to catch cascading impacts on other components.

## 31. Mutation Testing by Layer

| Layer | Objective | Mutant usage |
|---|---|---|
| Unit | Verify pure logic | Boundary, boolean, arithmetic, return value |
| Component | Verify service rules | Guard removal, state transition changes, wrong mappings |
| Integration | Verify real interactions | Removing transaction/outbox/unique-constraint behavior |
| Contract | Verify schema/semantics | Removing field checks, altering error mapping or protocol handling |
| E2E | Verify critical user journeys | Select only a few representative mutants for cross-system behavior |

Low-layer mutations run fast and diagnose easily. Mutants involving persistence, brokers, or concurrency require the corresponding integration layer.

## 32. Mutation Testing Differs from Line/Branch Coverage

Line/branch coverage answers which code ran. Mutation testing asks whether tests detect when code semantics change.

A branch can execute while failing to distinguish outcomes:

~~~ts
if (quantity <= available) {
  reserve(quantity);
}
~~~

Testing `quantity = 2`, `available = 5` exercises the allow branch. Yet if a mutant changes `<=` to `<`, the test still passes. Branch coverage can reach 100% while a boundary mutant survives.

Thus, coverage and mutation testing complement each other. Never replace requirement coverage, boundary analysis, or state-transition coverage with mutation scores.

## 33. Manual Mutants When Tools Lack Support

Not every domain defect is generated by automated mutation operators. Create manual mutants in a temporary change or isolated branch/worktree:
- Removing tenant predicate.
- Changing target state.
- Skipping outbox insert.
- Altering retry condition.
- Removing idempotency guard.

The workflow requires:
- Recording mutation description and rationale.
- Keeping changes isolated.
- Running relevant tests.
- Logging which assertion/failure caught the mutation.
- Reverting the mutant after evaluation.

Never let manual mutants enter production branches or release commits. Save results as review evidence.

## 34. Distinguishing Killing a Mutant from Catching the Right Defect

A mutant can crash the program and make a test fail, yet that failure might not correspond to the protected invariant.

Example:
- A mutant removes a null guard, causing setup to throw before the action.
- The test fails during fixture initialization.
- The tool marks the mutant killed.

This is weak evidence that the test verifies the intended behavior. Inspect stack traces and failure locations. If tests fail before reaching target assertions, classify the kill as invalid or needing investigation per review convention.

## 35. When Mutants Time Out

Timeouts can stem from:
- Mutant introducing infinite loops or deadlocks.
- Overly slow test suite.
- Overloaded runner.
- Unresponsive external dependencies.
- Overly tight timeout settings.

Do not automatically treat every timeout as a kill. Check:
- Did timeout happen only with the mutant or also on baseline?
- Do traces or thread dumps show mutant-induced nontermination?
- Does the test use a reasonable deadline?
- Did the runner suffer resource errors?

If the mutant creates non-terminating behavior tied to a risk under test, timeout can serve as detection evidence after root-cause verification. If infrastructure caused the timeout, the result is inconclusive.

## 36. Managing Equivalent and Undetermined Mutants

Equivalent mutants require rationale:
- Preconditions prevent the difference from occurring.
- Both expressions are semantically equivalent.
- Different outputs lie outside the observed contract.
- Code path is unreachable under supported configurations.

If equivalence is unproven, keep the mutant on the investigation list. Never exclude surviving mutants solely to boost mutation scores.

Maintain a register:

| Mutant ID | Location | Type | Status | Rationale |
|---|---|---|---|---|
| M-INV-01 | inventory guard | Boundary | Killed | Test exact available quantity |
| M-PAY-02 | inbox guard | Conditional removal | Survived | Needs test with identical event ID |
| M-AUTH-03 | tenant predicate | Conditional removal | Killed | Cross-tenant access test |
| M-UTIL-04 | helper expression | Equivalent candidate | Review | Needs proof of input domain |

IDs and entries are illustrative. Real registers should link commits, files, tests, and evidence.

## 37. Turning Surviving Mutants into Test Improvements

Do not stop at logging "survived." Turn outcomes into actions:

1. Identify which deviation the mutant represents.
2. Check whether current tests reach the mutated site.
3. Find inputs where original and mutant diverge.
4. Determine which oracle needs observation.
5. Add or refine tests at the appropriate layer.
6. Re-run tests against both original code and mutant.
7. Log results and link to requirements/risks.

If a mutant falls outside the contract or is equivalent, record the exclusion rationale. If it represents a high-impact defect lacking suitable tests, create a new test or schedule the gap.

## 38. Do Not Alter Tests Merely to Inflate Scores

Some edits boost scores while degrading suite trustworthiness:
- Adding assertions on implementation details.
- Asserting every method call.
- Hardcoding non-contract values.
- Writing tests just to touch lines without expected behaviors.
- Dismissing surviving mutants without equivalence proof.

Every test improvement must answer: which requirement or risk is better protected after this change? Without an answer, a higher score means little.

## 39. Evaluating Failure Quality When a Mutant Is Killed

Review a kill:
- Related Test ID and requirement.
- Deviation simulated by the mutant.
- Triggering test inputs/state.
- Origin of expected result.
- Which assertion failed.
- Actual output on the mutant.
- Whether failure happened at the right observation point.

Failure messages should be specific enough to show which condition the mutant violated. Seeing only a generic exception warrants checking whether the test catches the exact behavior.

## 40. Using Defect History to Design Mutants

Past incidents suggest fitting mutation operators:

| Past bug | Corresponding mutant | Required test |
|---|---|---|
| Off-by-one at stock threshold | `<=` to `<` | Request equal to exact available quantity |
| Double payment on retry | Remove idempotency guard | Resend identical operation key |
| Cross-tenant data leak | Remove tenant predicate | User A reads Tenant B resource |
| Event missing after commit | Remove outbox insert | Commit state and verify outbox |
| Cancel order after delivery | Remove state guard | Cancel while order is DELIVERED |
| Shipping dropped from total | Remove shipping component | Cart with non-zero shipping |

Defect history yields far more realistic mutants than arbitrary code tweaks.

## 41. Checking Both the Fix and Side Effects

Regression tests must prove the defect is fixed, yet bug fixes can break adjacent behaviors.

For example, fixing inventory conditions to allow `quantity == available` must not:
- Allow `quantity > available`.
- Allow `quantity == 0`.
- Cause negative available stock.
- Create duplicate reservations on retry.

Design a cluster of tests around the rule:
- Normal case.
- Exact boundary.
- Just above boundary.
- Lower boundary.
- Repeated requests or concurrency if applicable.

Never write only a single test matching the incident input if the code edit affects neighboring partitions.

## 42. Mutation Testing for APIs and Contracts

Possible mutants:
- Removing required-field validation.
- Changing status codes.
- Dropping error code mapping.
- Changing defaults or enum handling.
- Removing tenant filters.
- Removing idempotency-key checks.
- Omitting required response fields.

Contract tests must check both schema and semantics. For example, if a response still includes `status` yet transitions from PENDING_PAYMENT to PAID at the wrong moment, pure schema tests will miss it.

## 43. Mutation Testing for Events and Message Consumers

Fitting mutants:
- Removing deduplication.
- ACKing before commit.
- Removing sequence/version guards.
- Dropping schema version checks.
- Flipping retryable to permanent errors or vice versa.
- Failing to write DLQ metadata.
- Publishing events before transaction commit.

Tests must observe:
- Post-processing state.
- Inbox/outbox records.
- ACK/NACK or redelivery.
- Side-effect counts.
- Post-crash/restart state if in scope.

## 44. Mutation Testing for Time and Asynchrony

Possible mutants:
- Changing `now >= expiresAt` to `now > expiresAt`.
- Using local time instead of UTC.
- Dropping deadlines.
- Changing retry delays or retry counts.
- Processing late events as the latest event.
- Removing watermark or allowed-lateness guards.

Tests should use virtual clocks and exact time-boundary data. System-clock tests risk flakiness and fail to prove exact boundary conditions.

## 45. Choosing Appropriate Mutation Run Scopes

Mutation runs cost more than standard test runs. Tier them:

- Pull request: mutants in changed code and high-risk logic.
- Nightly: mutations on critical packages or components.
- Release review: representative mutants for payment, authorization, persistence, events, and state machines.
- Incident follow-up: mutants related to the fixed defect.

Set appropriate time limits and parallelism. If a mutation run is truncated mid-way, report unrun mutant counts explicitly; never count them as survived or killed.

## 46. Selecting Small Suites to Diagnose Mutants

When a mutant survives or runs slowly:
- Run the closest component tests first.
- Then run necessary integration tests.
- Finally run the broader regression suite.

A small test helps pinpoint missing oracles or data. Final conclusions still need higher-layer tests when behavior depends on persistence, brokers, or networks.

Do not skip the overall suite after adding regression tests. New tests can introduce fixture collisions or slow down runs.

## 47. Writing Meaningful Mutation Reports

Reports should contain:
- Component/package and commit.
- Evaluated requirements/risks.
- Count of valid mutants generated.
- Killed, survived, equivalent, invalid, no-coverage, and timeout counts.
- Score calculation convention.
- Notable surviving mutants.
- Test IDs that killed mutants.
- Gaps and next steps.

Example:

| Metric | Result |
|---|---:|
| Valid non-equivalent mutants | 40 |
| Killed | 32 |
| Survived | 8 |
| Excluded equivalent/invalid | Reported separately |
| Mutation score using above denominator | 80% |

Do not report only the score. List surviving mutants in critical logic so reviewers see concrete risks.

## 48. Rating Mutants by Risk Severity

A mutant in a log-formatting helper matters less than one removing a tenant predicate. Rank as:

- **Critical:** can cause financial loss, data leaks, data corruption, or break key invariants.
- **High:** affects core business flows or recoverability.
- **Medium:** affects limited-scope functionality.
- **Low:** low-impact technical difference or outside committed behavior.

Fix Critical/High mutant gaps first. Never use mutant count as a proxy for severity.

## 49. Review Process Using Real Defects or Mutants

An evaluation pass can run as follows:

1. Select an impactful requirement, risk, or defect.
2. Describe initial conditions and expected result.
3. Choose the real defect to reproduce or mutant hypothesis.
4. Verify the mutant is valid and observable.
5. Run current tests on baseline.
6. Run tests on the defect/mutant in an isolated environment.
7. Inspect failures and classify outcomes.
8. If survived, pinpoint whether the gap is path, data, oracle, or observation.
9. Add/refine tests and re-run.
10. Record evidence, score conventions, and remaining untested areas.

## 50. Mutant Recording Template

~~~text
Mutant ID: INV-BOUNDARY-M01
Requirement: INV-RESERVE-04
Location: inventory/reservation guard
Mutation: requested <= available becomes requested < available
Risk: Rejects a reservation that exactly consumes available stock
Trigger data: requested=5, available=5
Expected: Reservation accepted; available becomes 0
Observed on mutant: Reservation rejected
Test: INV-RESERVE-BOUNDARY-002
Result: KILLED
Evidence: Assertion on reservation result and persisted available quantity
~~~

This template shows reviewers which bug the mutant represents and what evidence the test used to catch it.

## 51. Real Defect Recording Template

~~~text
Defect ID: PAY-INC-014
Requirement: PAY-IDEMPOTENCY-02
Trigger: Provider commits capture, response is lost, client retries same operation
Initial state: Order=PENDING_PAYMENT
Expected: One capture and one payment record
Observed before fix: Two captures
Regression test: PAY-RETRY-UNKNOWN-003
Oracle: Provider capture ledger + persisted payment count
Result before fix: FAIL
Result after fix: PASS
~~~

Never put secrets, tokens, personal data, or real customer info into fixtures/reports. Use sanitized data and synthetic IDs.

## 52. Anti-Patterns in Mutant Evaluation

1. **Running random mutants without targets.** Scores fail to reflect risk.
2. **Counting compile errors as kills.** Proves nothing about catching broken behavior.
3. **Dismissing all surviving mutants as equivalent.** Hides test gaps.
4. **Looking only at mutation score.** Overlooks surviving critical mutants.
5. **Picking inputs that do not differentiate original and mutant.** Tests cannot kill the mutant.
6. **Failing to verify tests reach mutated code.** Confuses path gaps with oracle gaps.
7. **Asserting only exceptions.** Misses state/side-effect checks.
8. **Deriving expectations from the same implementation.** Mutants survive because oracles share the bug.
9. **Counting infra timeouts as kills.** Distorts scores.
10. **Adjusting assertions to implementation details.** Brittle, misdirected tests.
11. **Failing to keep incident regression tests.** Old bugs can return.
12. **Omitting score calculation conventions.** Runs cannot be compared.

## 53. Checklist for Evaluating with Real Defects

- [ ] Defect has an ID or evidence source.
- [ ] Trigger and initial state are reproduced.
- [ ] Minimal scenario preserves bug-triggering conditions.
- [ ] Expected result has a grounded basis.
- [ ] Test fails on buggy version if verifiable.
- [ ] Test passes after fix.
- [ ] Assertions catch the exact violated invariant.
- [ ] State and side effects are observed.
- [ ] Regression test links to requirement/risk.
- [ ] Incident data is sanitized.

## 54. Checklist for Evaluating with Mutants

- [ ] Mutant represents a plausible bug.
- [ ] Mutant links to requirement/risk.
- [ ] Mutant is syntactically valid and alters semantics.
- [ ] Inputs yield differing outcomes between original and mutant.
- [ ] Test reaches the mutated site.
- [ ] Expected result is independent of implementation.
- [ ] Killed mutants fail due to the exact altered behavior.
- [ ] Surviving mutants are analyzed for path/data/oracle/observation gaps.
- [ ] Equivalent mutants have documented rationale.
- [ ] Invalid/no-coverage/timeout cases are classified separately.
- [ ] Scores follow clear conventions and denominators.
- [ ] Critical/High mutants are prioritized.

## 55. Checklist for Turning Findings into Improvements

- [ ] Gap is described via concrete behavior.
- [ ] New test has one clear objective.
- [ ] Test data triggers the exact deviation.
- [ ] Oracle has an independent basis.
- [ ] Assertions check required state/side effects.
- [ ] Test runs stably and independently.
- [ ] Related regression suite remains passing.
- [ ] Evidence includes test ID, mutant/defect ID, and results.
- [ ] Remaining limitations are explicitly noted.

## 56. Practice Exercise

An ordering service has these rules:
- Entire available stock can be reserved, yet never more than available.
- A payment operation can be captured only once.
- Users can view only orders within their own tenant.
- Delivered orders cannot be cancelled.
- Total amount equals subtotal plus shipping minus discount.

Evaluate the test design using these scenarios:

1. Mutant changing `requested <= available` to `requested < available`.
2. Mutant removing idempotency guard.
3. Mutant removing tenant ownership predicate.
4. Mutant removing state guard for DELIVERED.
5. Mutant dropping shipping from total.
6. A past defect creating two payment records when response timed out after capture.

For each scenario, record:
- Related requirement/risk.
- Triggering conditions and data.
- Independent expected result.
- Test ID and assertion needed to detect.
- Expected outcome: killed, survived, or regression fail/pass.
- If survived, whether gap is path, data, oracle, or observation.
- Risk severity and improvement action.

**Self-assessment criteria:** Mutants represent realistic deviations; tests include data distinguishing right code from wrong code; oracles are independent; failures occur due to violated invariants; surviving outcomes are analyzed rather than arbitrarily dismissed; mutation scores are interpreted within the scope of the mutant set.

Evaluating tests with real defects and mutants shifts the question from "do the tests run?" to "do the tests catch critical deviations?" When each defect or mutant is chosen by requirement and risk, data can trigger it, and oracles have an independent basis, evaluation outcomes become concrete evidence for improving test design rather than a mere coverage ratio.
