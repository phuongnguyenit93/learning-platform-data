# Adding Tests From Discovered Defects Without Only Copying a Single Scenario

In **VALIDATION_TESTING_TEST_DESIGN**, a discovered defect is vital evidence of a gap in requirement understanding, design, or quality control. When fixing a bug, teams typically add a regression test to ensure that exact scenario does not recur. This is a necessary step, yet merely copying the incident's exact inputs and actions may only guard one specific example without checking the underlying rule or condition that caused the failure.

Designing tests from a defect requires two levels. First, reproduce the exact bug that occurred to prove the test can detect the issue. Next, analyze the failure mechanism and expand into cases representing relevant data classes, boundary values, decision branches, states, roles, or environmental conditions. Extended tests must be grounded in verified causes and rules, avoiding speculation into out-of-scope behaviors.

For example, an order receives an incorrect shipping fee when the address has a postal code starting with `0`. Adding a single test with the exact customer postal code from the incident protects that specific case. Deeper analysis might show that the system converted the postal code from string to number, stripping leading zeros. From this cause, tests should cover multiple codes with leading zeros, valid lengths, inputs coming from the API, and values read back from the database—while ensuring codes without leading zeros still work correctly.

After this lesson, learners will be able to:

- Turn a confirmed defect into a reproducible regression test.
- Distinguish incidental facts of an incident from causal conditions.
- Identify root causes and describe failure mechanisms at a testable level.
- Generalize defects into violated rules, data classes, or invariants.
- Add justified variants, boundaries, negative cases, and near-miss cases.
- Select test levels and test oracles matching the cause.
- Avoid overfitting to a single payload, ID, environment, or sequence.
- Verify that the fix does not break neighboring cases.
- Prioritize regression coverage based on risk and defect history.
- Link defects, causes, requirements, risks, tests, and evidence.

## 1. Why a Single Reproduction Test Is Not Enough?

A regression test reproducing the exact incident confirms the bug is detected before the fix and disappears afterward. However, it may test only a single point in a much broader input space.

### Example of a Test That Only Copies the Incident

Incident: postal code `01234` was saved as `1234`, causing the system to misroute the region.

Narrow test:

~~~text
input postalCode = "01234"
save address
assert postalCode == "01234"
~~~

This test is valuable because it reproduces the exact failing data. Yet it fails to prove that:

- Other codes with leading zeros are preserved.
- Codes of other valid lengths still work.
- Codes without leading zeros remain unaltered.
- Data passing through API, mapper, database, and response retains the correct type.
- Old data read and updated still complies with the rule.

### Expanding Based on Root Cause

If the cause is converting a string identifier to a number, the team can add:

- Another code with a leading zero.
- A code consisting entirely of zeros.
- Codes at minimum and maximum valid lengths.
- Valid codes without leading zeros.
- Wrong-type inputs or disallowed characters.
- Round-trip through serialization, persistence, and deserialization.

Each case must tie back to the failure mechanism. Avoid generating every data combination if it adds no check on an additional rule or risk.

### The Goal Is Protecting the Rule, Not Memorizing an Example

The incident provides a concrete example. The regression suite must protect the general rule that was violated and neighboring conditions prone to the same defect.

## 2. Starting by Reproducing the Original Defect

Before generalizing, build a test that accurately reproduces the confirmed defect. Without reproduction, the team lacks evidence that the new test actually checks the right bug.

### Capturing Incident Facts

Collect:

- Defect ID and severity/impact.
- Failing product version, commit, or build.
- Related actor, tenant, and permissions.
- Original input data or a sanitized version.
- Initial state.
- Action sequence and event ordering.
- Expected result per requirement.
- Observed actual result.
- Logs, traces, responses, and side effects.
- Special environment or configuration conditions.

### Distinguishing Expected and Actual

Describe clearly:

| Component | Content |
|---|---|
| Expected | What must happen per requirements |
| Actual | What happened in the incident |
| Trigger | Input or action that triggered it |
| Preconditions | State before the bug appeared |
| Evidence | Evidence confirming actual behavior |

Never treat buggy implementation behavior as expected simply because it occurred in production.

### Writing the Reproduction Test Before Fixing

If the workflow permits, run the test against the buggy version to confirm it fails specifically for the defect. After the fix, rerun to verify it passes. If unable to run on the buggy version, document reproduction evidence from the incident and verification limits.

### Preserving Meaningful Facts

Do not alter IDs, payloads, event sequences, or timestamps if they are triggering conditions. Sensitive data may be sanitized, but preserve the structure and relationships necessary for the test to reproduce the same mechanism.

## 3. Distinguishing Incident Facts From Failure Causes

Not every attribute present in an incident is causally related. Some are merely incidental details.

### Example

A transaction was recorded twice:

- Customer ID is `C-100`.
- Request arrived at `09:15`.
- Gateway responded slowly.
- Client timed out.
- Client resent the request for the same business operation with a new key.
- Server created two payment records.

The cause may relate to an unstable idempotency key across retries. Customer ID `C-100` and timestamp `09:15` may simply be incidental details of the incident.

### Classifying Facts

| Category | Meaning | Handling |
|---|---|---|
| Causal condition | Condition directly contributing to the bug | Must be preserved in cause-based tests |
| Trigger | Event making the bug appear | Keep in the reproduction test |
| Context | Environmental condition affecting likelihood | Document and recreate if needed |
| Incidental detail | Detail not affecting the failure mechanism | Can be replaced with other data |
| Unknown | Causal relationship not yet known | Record assumption and investigate |

### Questions to Distinguish

- If this value changes, does the bug still occur?
- If this condition is removed, does the failure mechanism still exist?
- Which rule or invariant relates to this attribute?
- Is this a mandatory condition to reproduce, or merely present in one run?
- What evidence confirms the causal relationship?

Do not discard a condition simply because its role is not yet understood. Mark it as `Unknown` until evidence confirms otherwise.

## 4. Finding the Root Cause and Describing the Failure Mechanism

Extended tests must rest on a cause verified at a sufficiently concrete level.

### Common Root Cause Categories

- Missing or incorrect validation.
- Improper data types or type conversions.
- Boundary conditions or off-by-one errors.
- Wrong decision rules or rule precedence.
- Invalid state transitions.
- Missing authorization at a boundary.
- Transaction or concurrency races.
- Incorrect retry/idempotency handling.
- Stale cache or replica.
- Serialization, parsing, or schema mismatch.
- Inconsistent configuration or feature flags.
- Incomplete exception handling or cleanup.

### Asking "Why" With Discipline

Ask "why" repeatedly to move from symptoms to cause, verifying each answer with code paths, logs, traces, data, or reproduction. Do not treat a plausible hypothesis as the root cause without verification.

Example:

1. Why were two payments created? Because two requests created two records.
2. Why wasn't the second request deduplicated? Because its key differed from the first request.
3. Why was the key different? Because the client generated a new key on every retry.
4. Which rule was violated? Retried operations must retain a stable idempotency identity.

The root cause may be key lifecycle design or the client failing to preserve keys across retries. Tests must target this rule.

### Writing the Failure Mechanism as a Testable Statement

Template:

~~~text
When [precondition and trigger],
the system [incorrect behavior]
because [verified mechanism].
The required behavior is [business rule/invariant].
~~~

A clear statement shows test writers which inputs to vary and what to observe.

## 5. From Root Cause to General Rule

Once the mechanism is identified, restate it as a clearly scoped rule or invariant.

### Examples

Incident: postal code loses leading zeros.

General rule:

> Postal codes are string identifiers; the system must preserve exact characters and order throughout ingestion, storage, retrieval, and output.

Incident: two retries create two payments.

General rule:

> Retries of the same payment operation must reuse the same idempotency identity and must not generate duplicate side effects.

Incident: a tenant A user reads tenant B's invoice.

General rule:

> Every invoice read operation must verify actor permissions on the specific resource and tenant scope server-side.

### Rule Scope

Specify:

- Applicable data types or operations.
- Involved actors and boundaries.
- Applicable states or conditions.
- Approved exceptions.
- Expected result when the rule is not satisfied.

Do not over-extend rules beyond evidence. If an incident only proves a defect at endpoint A, you may check endpoint B if it shares the same mapper, but verify that they genuinely share the mechanism.

## 6. Expanding Tests With Equivalence Partitioning

Equivalence partitioning turns a single example into input classes sharing equivalent expected behaviors.

### Identifying Data Classes

For the string postal code rule:

| Class | Example | Objective |
|---|---|---|
| Valid string with leading zero | `01234` | Preserve zero |
| Valid string without leading zero | `54321` | Leave valid data unchanged |
| Valid string with multiple leading zeros | `00123` | Preserve all characters |
| Empty or missing string | empty/null | Validate per contract |
| Invalid length | `123` | Reject or handle per rule |
| Disallowed characters | `12A34` | Validate per contract |

Select at least one representative per class with distinct expected outcomes. If two classes share the same expected result yet carry different risks or execution paths, consider keeping separate tests.

### Do Not Infer Equivalence From Data Type Alone

Two values both being strings does not mean they belong to the same class. Rules may distinguish empty strings, whitespace, leading zeros, Unicode, or lengths.

### Combining With Production Data

Incident history can hint at frequently overlooked classes. However, test data should represent rules rather than merely copying raw values seen in production.

## 7. Expanding With Boundary Values and Near-Miss Cases

Root causes frequently involve thresholds, lengths, timings, or comparison operators. Tests must probe the region around the trigger condition.

### Boundary Values

If a defect occurs at an amount limit of 500,000:

- Just below the threshold.
- Exact threshold.
- Just above the threshold.

If the bug stems from a 2-second timeout:

- Response before deadline.
- Response at exact deadline per contract.
- Response after deadline.

If the bug involves a maximum of 3 retries:

- Succeeds on attempt 1.
- Succeeds on attempt 3.
- Fails on attempt 3 with no attempt 4.

### Near-Miss Cases

A near-miss is a case closely resembling the trigger while missing one critical condition. It verifies that the error does not appear—and valid cases are not wrongly blocked—when the trigger condition is incomplete.

Idempotency example:

- Same key, same payload: must deduplicate.
- Same key, different payload: handle per conflict policy.
- Different key, different operation: treated as a separate operation.
- New key accidentally generated on retry: test must expose duplicate risk.

### Why Are Near-Miss Cases Needed?

Testing only the trigger can produce overly broad tests or cause fixes to mistakenly block valid cases. Near-miss cases verify the precision of conditions and prevent over-correction.

## 8. Adding Tests With Decision Tables and Combined Conditions

A defect may only occur when multiple conditions hold simultaneously.

### Identifying Related Conditions

Example of incorrect discount application:

- Customer is VIP.
- Coupon is valid.
- Order meets threshold.
- Product is not in the excluded category.

Testing only the exact incident data may miss other condition combinations.

### Decision Table

| VIP | Valid Coupon | Meets Threshold | Excluded Product | Expected |
|---|---|---|---|---|
| Yes | Yes | Yes | No | Apply per precedence |
| Yes | No | Yes | No | Apply VIP benefit only if rule allows |
| No | Yes | Yes | No | Apply coupon |
| Yes | Yes | No | No | Follow minimum threshold rule |
| Yes | Yes | Yes | Yes | Do not apply excluded discount |

Expected results must come from confirmed rules. If precedence is unclear, log a question instead of inventing an outcome.

### Controlled Combination Reduction

You do not need every combination if conditions are proven independent or if pairwise/risk-based selection applies. However, interacting conditions that caused the defect must be tested together.

## 9. Adding Tests With State Transitions and Event Sequences

If a defect occurs after a sequence of actions, do not test only the final state. Verify the path leading to that state.

### Example: Late Callback

A payment callback arrives after an order has transitioned to `CANCELLED`. Extended tests:

- Callback arrives while order is `PENDING_PAYMENT`.
- Callback arrives after `CANCELLED`.
- Duplicate callback after processing.
- Callback arrives out of order with another event.
- Callback has mismatched amount or transaction reference.

### State Model

~~~text
PENDING_PAYMENT
    -- PaymentCaptured -->
CONFIRMED

PENDING_PAYMENT
    -- CancelRequested -->
CANCELLED

CANCELLED
    -- LatePaymentCaptured -->
RECONCILIATION_REQUIRED
~~~

This model is illustrative. Target states must follow actual policy.

### Verifying Both Transitions and Invariants

For each test:

- Is the initial state valid?
- Does the event have the right actor and correlation?
- Which guard conditions are satisfied?
- What is the target state?
- Which side effects are permitted or prohibited?
- Which invariants must hold across the workflow?

A test asserting only the final state can miss an invalid side effect triggered mid-sequence.

## 10. Selecting Test Level by Failure Mechanism

Not every defect requires an end-to-end test. Pick the testing layer where the cause is observable at appropriate cost.

| Failure Mechanism | Suitable Test Level | Primary Evidence |
|---|---|---|
| Conversion function drops leading zeros | Unit | Output preserves string |
| Mapper stores wrong data type | Repository/integration | Read-back from database |
| API skips tenant scope validation | API/integration | Response, state, and audit |
| Two services retry creating duplicates | Integration/contract workflow | Idempotency record and side effects |
| Events arrive out of order | Component/integration | Timeline, state, and events |
| Whole compensating workflow fails | End-to-end or workflow integration | Multi-aggregate states |

### Testing Where the Cause Is Observable

If a bug lives in a mapper, a unit test can be fast and accurate. But if a defect involves transaction boundaries or queue delivery, unit tests with mocks cannot prove real behavior.

### Keeping a Reproduction Test at the Right Boundary

You may keep:

- A unit test for core logic.
- An integration test proving the faulty boundary.
- An end-to-end test if cross-workflow risk is high enough.

Avoid duplicating the exact same test at every layer without independent verification value.

## 11. Verifying the Fix and Neighboring Cases

A fix can resolve the incident while breaking other valid data or branches. The regression suite must check positive, negative, and near-miss cases.

### Three Test Groups

- **Reproduction:** the exact incident scenario no longer fails.
- **Generalization:** variants sharing the same mechanism also pass.
- **Guardrail:** neighboring valid cases are unaffected by the fix.

### Postal Code Conversion Example

| Group | Input | Expected |
|---|---|---|
| Reproduction | `01234` | Preserved |
| Generalization | `00123` | Both leading zeros preserved |
| Generalization | `00000` | String preserved |
| Guardrail | `54321` | Remains valid |
| Guardrail | `12A34` | Validated per contract |
| Persistence | `01234` through save/read | Read-back remains `01234` |

### Checking Legacy Data

If the fix alters data types or schemas, examine existing records:

- Is legacy data read properly?
- Does migration preserve information?
- Does partial updating corrupt other fields?
- Do old API versions stay compatible?

Add migration or compatibility tests only when the change impacts corresponding data or contracts.

## 12. Avoiding Overfitting to the Incident

Overfitting occurs when a test memorizes a specific value, ID, environment, or sequence without testing the general mechanism.

### Warning Signs

- Test uses only one production record ID.
- Expected results are hardcoded to incident data instead of rules.
- Test relies on an unrelated specific timestamp.
- Runs with only one tenant or role even though the cause is authorization.
- Test runs a single fixed sequence without probing the failure condition.
- Fix is verified only by making the special incident payload pass.

### How to Avoid

- Separate causal conditions from incidental details.
- Use factories to generate multiple values within the same class.
- Add boundary and near-miss cases.
- Test relevant actors, tenants, or states.
- Derive expected results from independent business rules.
- Verify both persisted states and side effects.
- Keep the reproduction case as a clear example, not as total coverage.

### Do Not Over-Generalize

Do not turn one defect into dozens of unrelated tests. Every variant must protect a specific class, boundary, rule, or risk. If you cannot explain what distinct thing a new test checks, consider merging or removing it.

## 13. Structured Process for Turning Defects Into Regression Tests

A structured workflow keeps links intact between incidents and new tests.

1. **Confirm the defect:** record expected, actual, trigger, and evidence.
2. **Reproduce:** build the original test and confirm it detects the bug on the faulty version if possible.
3. **Find root cause:** trace code paths, data, events, and dependencies to confirm the causal mechanism.
4. **State the rule:** formulate the violated rule or invariant.
5. **Determine scope:** identify related data classes, boundaries, actors, states, and conditions.
6. **Generate variants:** pick equivalence classes, boundaries, decision combinations, transitions, and near-misses.
7. **Select test level:** place tests where the failure mechanism is observable.
8. **Determine oracle:** take expected results from requirements/rules, not copied actuals.
9. **Verify the fix:** reproduction, generalization, and guardrails all pass.
10. **Evaluate regression:** run related tests and record coverage delta.
11. **Trace:** link Defect ID, Root Cause ID, Rule ID, Risk ID, and Test ID.
12. **Maintain:** update tests as rules, schemas, or architecture evolve.

## 14. Practical Example: Retries Creating Duplicate Payments

### Incident

Client sends a payment request. The gateway succeeds, but the response is lost. The client times out and retries. The retry uses a new idempotency key, causing the server to create a second payment.

### Root Cause and Rule

Confirmed root cause: the key was generated per attempt instead of at the operation level and persisted across retries.

Rule: all attempts of the same payment operation must use the same idempotency key; a single operation must not create multiple payment side effects.

### Proposed Test Set

| Test ID | Condition | Expected |
|---|---|---|
| TC-PAY-01 | Reproduction: first response lost, retry same operation | Only one payment |
| TC-PAY-02 | Same key, same payload, sequential repeats | Return previously recorded result |
| TC-PAY-03 | Same key, same payload, two concurrent requests | Only one side effect |
| TC-PAY-04 | Same key, different payload | Conflict per contract |
| TC-PAY-05 | Different keys for different operations | Two independent operations if valid |
| TC-PAY-06 | Retry after operation already completed | No second capture |
| TC-PAY-07 | Timeout before server receives request | Retry per policy, no ambiguous state |

### Evidence

- Operation ID and idempotency key.
- Attempt count and timeline.
- Gateway interactions.
- Payment record count.
- Capture/refund side effects.
- Response of each attempt.

### Avoiding Overfitting

Do not use only the incident's order ID. Generate multiple independent orders to check key scoping and uniqueness. Yet do not generate thousands of transactions if a single concurrency test proves atomicity.

## 15. Practical Example: Cross-Tenant Access

### Incident

A tenant A user read tenant B's invoice by changing the ID in the URL.

### Root Cause and Rule

Root cause: the endpoint authenticates the user but fails to verify invoice ownership/tenant scope.

Rule: every operation on an invoice must validate actor permissions on the resource server-side.

### Proposed Test Set

| Test ID | Actor/resource | Expected |
|---|---|---|
| TC-TENANT-01 | User A reads invoice A | Allowed |
| TC-TENANT-02 | User A reads invoice B | Denied, no data leaked |
| TC-TENANT-03 | User A updates invoice B | Denied, state unchanged |
| TC-TENANT-04 | User A exports invoice B | No tenant B data in file |
| TC-TENANT-05 | Admin A reads invoice A | Allowed per role policy |
| TC-TENANT-06 | Admin A reads invoice B | Denied if role is not cross-tenant |
| TC-TENANT-07 | Search/list with varied filters | Never returns tenant B records |

### Evidence

- Principal and tenant context.
- Resource owner/tenant.
- Responses and export content.
- Pre-/post-database state.
- Audit records.

### Avoiding Overfitting

Testing only `GET` by invoice ID will not protect `list`, `search`, `export`, or `update` paths if they use separate queries. Expand across all boundaries capable of accessing the same asset.

## 16. Practical Example: Date and Time Boundary Bug

### Incident

An overdue fee failed to apply on the final day of the cycle because the code used greater-than instead of greater-than-or-equal.

### Rule

The fee applies when the current business date is on or after `dueDate` in the specified business timezone.

### Proposed Test Set

| Test ID | Business Date | Expected |
|---|---|---|
| TC-DATE-01 | One day before `dueDate` | Fee not applied |
| TC-DATE-02 | Exact `dueDate` | Applied per rule |
| TC-DATE-03 | One day after `dueDate` | Fee applied |
| TC-DATE-04 | Instant near UTC midnight before local date flips | Per business timezone |
| TC-DATE-05 | Instant after local date flips | Per new date |
| TC-DATE-06 | Job retried within same cycle | No duplicate fee applied |

### Evidence

- `DueDate`.
- Business timezone.
- Clock source.
- Job execution time.
- Fee record and idempotency/reference.

### Avoiding Overfitting

Do not hardcode only the incident's timestamp. Use a fake clock to test before, on, and after the boundary while preserving the business timezone in fixtures.

## 17. Prioritizing Test Expansion by Risk

Not every defect requires the same number of variants. Select scope based on impact and likelihood of the same mechanism appearing elsewhere.

### Prioritization Factors

- Impact on users or data.
- Frequency or likelihood of occurrence.
- Number of endpoints/services sharing the logic.
- Public or partner exposure.
- Likelihood of creating hard-to-reverse side effects.
- History of similar defects.
- Difficulty of catching before production.

### Examples

| Defect | Priority Expansion Scope |
|---|---|
| Wrong format in a display field | Input classes, serialization, and round-trip |
| Stripped leading zeros on identifier | Same-type identifiers and all related mappers |
| Duplicate payment | Retries, timeouts, concurrency, and idempotency scope |
| Cross-tenant data leak | Read, list, search, update, export, and role variants |
| Wrong time boundary | Before/on/after boundary, timezones, and job retries |

### Limiting Scope

If multiple services share a faulty component, inspect relevant callers. Do not expand into services sharing no code, contract, or data simply because feature names look similar.

## 18. Reviewing Quality of New Regression Tests

A good regression test proves the right bug, protects the root cause, and avoids unnecessary coupling.

### Review Questions

- Did the test fail on the buggy version or have equivalent reproduction evidence?
- Is the root cause verified rather than merely hypothesized?
- Does the test verify the violated rule/invariant?
- Is there at least one test reproducing the original incident?
- Do selected variants represent relevant classes or boundaries?
- Are there near-miss cases protecting neighboring valid behavior?
- Do expected results have an independent source?
- Can the test level observe the failure mechanism?
- Does the test verify side effects and persisted state when needed?
- Does the test run independently and reproducibly?
- Is it linked to the defect and risk?

### Acceptance Criteria

You can track statuses:

- **Reproduced:** test accurately reproduces the defect.
- **Root-cause covered:** test verifies the faulty mechanism or rule.
- **Variants covered:** high-risk variants are verified.
- **Guardrails covered:** neighboring valid cases still work.
- **Traceable:** linked to defect, rule, risk, and test.
- **Stable:** deterministic execution without reliance on external order or state.

Do not mark work complete simply because the reproduction test passes after the fix.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Copying only the incident payload | Misses data classes and nearby conditions | Find causal rule and expand systematically |
| Treating all incident facts as causal | Tests locked to incidental IDs/timestamps | Classify causal, trigger, context, and incidental |
| Guessing root cause | Tests protect the wrong mechanism | Verify via code paths, evidence, and reproduction |
| Testing only the happy path after fix | Fix may break neighboring branches | Add negative and near-miss cases |
| Over-generalizing | Suite balloons with low-value tests | Tie every variant to a rule/risk |
| Testing only at unit level for transaction bugs | Fails to verify real boundaries | Choose suitable integration tests |
| Using implementation as expected | Repeats same defect in the oracle | Use confirmed business rules or contracts |
| Ignoring persisted state | Response passes while stored data is wrong | Read back and assert invariants |
| Skipping side-effect checks | Duplicate events/payments slip through | Assert interactions and states |
| Dropping original reproduction | Hard to prove the incident is guarded | Keep original test linked to defect |
| Skipping test independence review | Flaky regression tests | Isolate fixtures, clocks, and resource scopes |
| Failing to update traceability | Unknown which defect a test protects | Link Defect/Root Cause/Rule/Risk/Test |

## 20. Template for Converting a Defect Into a Regression Suite

### Defect Analysis Template

| Field | Content |
|---|---|
| Defect ID | Defect code |
| Incident summary | Symptom and impact |
| Product version | Failing build/commit |
| Trigger | Triggering input or event |
| Preconditions | Initial state |
| Expected | Correct behavior per rule |
| Actual | Observed behavior |
| Evidence | Logs, traces, responses, states |
| Root cause | Verified mechanism |
| Violated rule/invariant | Violated rule |
| Affected scope | Components, callers, boundaries |
| Fix reference | Related commit/change |

### Regression Test Template

~~~text
Test ID:
Defect ID:
Root Cause ID:
Requirement / Rule ID:
Risk ID:

Purpose:
Reproduction or generalized coverage:

Arrange:
- Preconditions:
- Fixture:
- Actor/context:
- Input:
- Dependency/schedule:

Act:
- Action:
- Event sequence:

Assert:
- Expected response:
- Expected persisted state:
- Expected event/interaction:
- Invariants:
- Forbidden side effects:

Variant rationale:
- Equivalence class / boundary / decision / transition:
- Why this variant matters:

Test level:
Evidence:
Cleanup:
~~~

### Traceability Matrix

| Defect | Root cause/rule | Test ID | Role of test | Evidence |
|---|---|---|---|---|
| DEF-1001: Dropped leading zero | Identifiers must stay strings | TC-ADDR-01 | Reproduction | API and read-back |
| DEF-1001 | Same rule with multiple leading zeros | TC-ADDR-02 | Generalization | Mapper and persistence |
| DEF-1001 | Codes without zeros stay valid | TC-ADDR-03 | Guardrail | Validation and output |
| DEF-2002: Duplicate payment | Stable idempotency identity across retries | TC-PAY-01 | Reproduction | Payment count and gateway calls |
| DEF-2002 | Concurrent duplicates must deduplicate | TC-PAY-03 | Generalization | Transaction/side effects |
| DEF-3003: Cross-tenant read | Object authorization must check tenant | TC-TENANT-02 | Reproduction | Response, state, and audit |

IDs in the table are illustrative examples. Real projects should use actively managed defect, rule, risk, and test IDs.

## 21. Review Process After Adding Regression Tests

1. **Check reproduction:** does the original test accurately reproduce the incident?
2. **Check cause:** is the root cause backed by confirming evidence?
3. **Check rule:** do tests protect the general rule/invariant?
4. **Check variants:** were relevant equivalence classes, boundaries, decisions, and transitions considered?
5. **Check near-misses:** does the fix preserve neighboring valid behavior?
6. **Check level:** do tests run at a boundary where the cause is observable?
7. **Check oracle:** are expected results independent of the implementation?
8. **Check side effects:** are data, events, and dependency interactions verified?
9. **Check independence:** do tests own isolated fixtures without order dependence?
10. **Check traceability:** are defect, root cause, rule, risk, and tests linked?
11. **Evaluate scope:** no shared callers or boundaries using the same mechanism are missed.
12. **Record decisions:** explain why specific variants were added or excluded.

## 22. Pre-Completion Checklist

- [ ] Defect has an ID, expected, actual, and evidence.
- [ ] Original incident scenario is reproducible or has clear reproduction evidence.
- [ ] Trigger and preconditions are accurately documented.
- [ ] Causal facts are separated from incidental details.
- [ ] Root cause is verified.
- [ ] Violated rule or invariant is stated generally.
- [ ] A reproduction test preserving the original scenario exists.
- [ ] Relevant equivalence classes were considered.
- [ ] Boundary values and near-miss cases were considered.
- [ ] Decision combinations or state transitions were considered where applicable.
- [ ] Extended tests have rationale linked to root cause or risk.
- [ ] Expected results come from authoritative requirements/rules.
- [ ] Test level fits the failure mechanism.
- [ ] Persisted state, events, and side effects are verified as needed.
- [ ] Neighboring valid cases are unbroken by the fix.
- [ ] Tests do not overfit to incidental IDs, timestamps, or environments.
- [ ] Fixtures and test resources are independent with proper cleanup.
- [ ] Defect, root cause, rule, risk, test, and evidence are linked.
- [ ] Coverage delta and untested scope are documented clearly.

## Conclusion

A defect is a starting point for improving test design, but a regression suite must not stop at memorizing a single payload. Reproduce the original incident, verify the root cause, translate the cause into a general rule or invariant, and select justified variants using equivalence partitioning, boundary analysis, decision tables, and state transitions. Combining reproduction tests, generalized coverage, and guardrail cases protects against both the observed bug and neighboring cases while avoiding overfitting and keeping the suite traceable over the long term.
