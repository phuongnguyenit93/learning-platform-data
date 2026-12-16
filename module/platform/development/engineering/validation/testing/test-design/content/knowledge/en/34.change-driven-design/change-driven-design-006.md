# Distinguishing Adapting to New Requirements From Weakening Verification Conditions

Software requirements evolve with products, regulations, data, and user feedback. When approved behavior changes, tests must be updated to reflect the new contract. However, a test failing after a code change does not automatically prove the expected result is outdated. The test might also be catching a regression, an implementation defect, or an out-of-scope change.

**Adapting tests to new requirements** means making justified updates: identifying which rules changed and which stayed the same, updating inputs and expected results accordingly, and re-verifying invariants and related behaviors. **Weakening verification conditions** means modifying assertions in ways that reduce fault-detection capability without evidence that the contract changed—for instance, replacing an exact monetary check with "greater than 0," dropping an access-control assertion, or deleting a boundary test simply because the new implementation does not pass yet.

In test design, these two actions can look similar on the surface: both stop old tests from failing. The difference lies in rationale, scope, and oracle strength. Every change must trace back to a confirmed requirement, preserve unchanged conditions, and prove that tests still fail when behavior violates the new contract.

This lesson belongs to **VALIDATION_TESTING_TEST_DESIGN**: turning requirements and business rules into test cases with inputs, expected results, and clear traceability. It focuses on analyzing changes, deciding which assertions to update, deciding which conditions to preserve, designing test deltas, and assessing regression risk.

## 1. Why Must Tests Change Alongside Requirements?

Tests are an executable representation of a contract at a point in time. When a contract changes legitimately, some old expected results may no longer be valid.

For example, a product originally offered free shipping for orders from 500,000 VND. After business approved a new policy, the threshold rose to 600,000 VND. An old test at 550,000 VND expecting free shipping will fail after the change. Updating that test case's expected result is reasonable because the rule changed.

However, other conditions may still need to hold:

- Orders below the new threshold must still incur shipping fees.
- Orders exactly at the new threshold must follow the confirmed inclusive/exclusive rule.
- Ineligible users or out-of-area addresses still do not get free shipping.
- Totals must be calculated accurately.
- Promotions must not be applied twice.

If the team deletes all shipping-related assertions just to make tests pass, they weakened the tests rather than adapting to the requirement.

### Tests Are the Contract, Not a Mirror of the Code

Expected results must derive from approved requirements, business rules, standards, or contracts. The current implementation is the system under test. Never infer "correct behavior" from what the code currently does and edit tests to match the code.

When tests and code disagree, determine:

1. Is there an approved requirement change?
2. Is the test reflecting the old requirement?
3. Does the implementation satisfy the new requirement?
4. Were any rules outside the change impacted?
5. What evidence justifies changing the assertion?

## 2. Classifying Changes Before Modifying Tests

Not every code change entails changing expected results. Classify the change type and its expected impact.

| Change Type | Example | Expected Impact on Tests |
|---|---|---|
| Business requirement change | Free shipping threshold raised from 500,000 to 600,000 | Update tests for threshold and affected partitions |
| Rule clarification | Confirm coupon expires at exact `expiresAt` | Add/adjust boundary tests |
| Implementation bug fix | Tax calculated wrongly in one region | Keep expected result per requirement; failing bug test must pass after fix |
| Internal refactoring | Rename classes or change algorithms with contract unchanged | Behavioral tests should remain unchanged |
| UI change without business change | Change labels or layout | Update relevant UI tests; keep business logic tests |
| API contract change | Response adds required field or changes status | Update consumer/provider contracts per approved version |
| Environment change | Upgrade database or runtime | Check compatibility; do not arbitrarily alter business expected results |
| Test data change | Fixtures migrate to new IDs | Update data, keep behavioral assertions |

### Classification Questions

- Is this a requirement change, a bug fix, or a refactor?
- Is there a document, decision, ticket, or approval serving as the source?
- Does the change apply to all users or only one segment?
- Are there effective dates, versions, or transition conditions?
- Which behaviors are declared unchanged?

If you cannot yet distinguish a requirement change from a bug fix, do not relax expected results. Record the ambiguity and request confirmation from the rule owner.

## 3. What Is Justified Test Adaptation?

A valid test change can be explained by a trace chain:

**Changed requirement → affected rule → affected test condition → new inputs/expected results → verification evidence.**

Example:

- Source: product decision `REQ-SHIP-042`.
- Old rule: free shipping when subtotal >= 500,000 VND.
- New rule: free shipping when subtotal >= 600,000 VND from effective date.
- Affected tests: cases at 500,000, 550,000, 599,999, 600,000, and 600,001 VND.
- Preserved rules: delivery regions, customer tiers, subtotal calculation, and never charging shipping twice.
- Evidence: new tests proving boundaries plus regression suite for preserved conditions.

If you cannot point to a source requirement or changed condition, evaluate whether editing the test is masking a defect.

## 4. Weakening Assertions: Common Warning Signs

A test can pass after an assertion is relaxed, yet its ability to detect regressions drops. Common warning signs:

### Replacing Exact Comparisons With Overly Broad Checks

Before:

~~~java
assertEquals(new BigDecimal("600000"), result.freeShippingThreshold());
~~~

After weakening:

~~~java
assertTrue(result.freeShippingThreshold().signum() > 0);
~~~

The new assertion only proves the threshold is positive. Values like 1 VND, 500,000 VND, or 900,000 VND all pass, even though the contract mandates 600,000 VND.

### Checking Only That a Response Is Non-Null

Before:

~~~java
assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
assertFalse(repository.wasOrderChanged(orderId));
~~~

After weakening:

~~~java
assertNotNull(response);
~~~

The test no longer protects authorization or order integrity. A `200` response accompanied by unauthorized data mutation could pass.

### Deleting Side-Effect Assertions

An operation might return the right response while emitting an event twice, deducting inventory twice, or writing a faulty audit record. Removing side-effect assertions just to make a test pass lets critical regressions slip by.

### Replacing Expected Values With Actual Runtime Values

Example:

~~~java
assertEquals(actual, actual);
~~~

or auto-saving new snapshots without reviewing differences. This is not updating a contract; it strips the oracle of its ability to distinguish right from wrong.

### Dropping Boundary or Negative Tests

If a change makes a boundary test fail, deleting that test can hide off-by-one, authorization, or validation bugs. Only drop a test when the condition is removed from requirements and the decision is traceable.

### Widening Tolerances Without Justification

Changing `0.01` to `1000` to silence unstable currency tests can mask calculation bugs. Tolerances must derive from specified precision, rounding units, or acceptable measurement error.

## 5. Preserving Unchanged Conditions

A requirement typically has multiple dimensions. Changing one dimension does not mean the others automatically change.

For example, shipping policy may depend on:

- Subtotal.
- Customer tier.
- Delivery region.
- Product category.
- Promo code.
- Effective date.

If only the subtotal threshold changes, tests must continue protecting the remaining conditions. Create a "changed vs. preserved" table.

| Condition | Before Change | After Change | Handling |
|---|---|---|---|
| Subtotal threshold | 500,000 | 600,000 | Update boundary tests |
| Delivery region | Supported regions | Unchanged | Keep assertions |
| Customer tier | All eligible customers | Unchanged | Keep assertions |
| Charged once | Yes | Unchanged | Keep assertions and side effects |
| Effective date | None | Effective date applies | Add transition tests |

### Decomposing by Dimension

When a rule has multiple conditions, separate tests by dimension and risky interactions. This clarifies exactly which tests must change and which must stay intact.

Do not update an entire fixture or expected result just because one configuration value changed. Change only affected data and keep the rest so tests continue verifying the same invariants.

## 6. Change Impact Analysis

Before editing tests, determine the blast radius via dependencies and traceability.

### Analysis Questions

1. Which rule or requirement ID changed?
2. Which test cases link to that requirement?
3. Which components/APIs/services implement the rule?
4. Do any tests share fixtures, helpers, or contracts?
5. Are pre-/post-change states affected?
6. Do integrations or consumers depend on old behavior?
7. Must historical data or old versions stay compatible?

### Impact Matrix

| Subject | Relationship | Action |
|---|---|---|
| Direct requirement | Rule changed | Update source and version |
| Direct test | Assertion checks the rule | Update with justification and add boundaries |
| Related test | Shares data or flow | Run regression; edit only if impact is proven |
| Component | Implements rule | Verify logic and side effects |
| Consumer/provider | Depends on contract | Evaluate compatibility and versioning |
| Reports/analytics | Reads related data or state | Check semantics and output data |

### Distinguishing Impacted From Needs Modification

A test can lie inside the impacted zone while its expected result remains valid. For instance, refactoring a shipping fee calculator class can impact many tests, yet if the contract is unchanged, those tests only need to rerun without editing assertions.

Labeling a test "impacted" does not mean "update expected result." Concrete evidence is needed for every edit.

## 7. Test Delta: Identifying What to Add, Modify, and Keep

A test delta is the minimal set of changes needed in the test suite to reflect a new requirement and protect related behavior.

It can be categorized into:

- **Add:** new tests for new conditions or states.
- **Modify:** existing tests whose inputs/expected results changed.
- **Keep:** unaffected tests, preserved as-is.
- **Retire:** tests checking only removed rules; requires rationale and traceability.
- **Split:** old tests combining multiple rules that must be separated to isolate the scope of change.
- **Merge:** tests becoming redundant after requirement model changes; ensure no meaningful coverage is lost.

### Test Delta Example for Shipping Threshold

| Test | Action | Reason |
|---|---|---|
| SHIP-01: subtotal 499,999 | Keep | Still below threshold |
| SHIP-02: subtotal 500,000 | Modify | Formerly free boundary, now below threshold |
| SHIP-03: subtotal 550,000 | Modify | Outcome changes per new threshold |
| SHIP-04: subtotal 599,999 | Add | Just below new threshold |
| SHIP-05: subtotal 600,000 | Add/Modify | New boundary |
| SHIP-06: subtotal 600,001 | Add | Just above new threshold |
| SHIP-07: unsupported region | Keep | Region condition unchanged |
| SHIP-08: fee not charged twice | Keep | Invariant unchanged |

Test deltas help reviewers see the exact scope of change instead of sifting through blindly updated snapshots or assertions.

## 8. Complete Example: Changing the Free Shipping Threshold

Suppose the new rule has been approved:

- Before July 1st: free shipping when subtotal >= 500,000 VND.
- From July 1st: free shipping when subtotal >= 600,000 VND.
- Delivery regions and customer conditions are unchanged.
- Threshold applies based on order confirmation timestamp.

### Distinguishing Effective Time

Do not just swap the constant 500,000 to 600,000. Tests must clarify which timestamp determines the policy:

- Cart creation time.
- Checkout start time.
- Order confirmation time.
- Payment time.

This example uses order confirmation time. If the requirement is silent on this, clarify before writing expected results.

### Decision Table

| Confirmation Time | Subtotal | Supported Region | Expected |
|---|---:|---|---|
| Before 07/01 | 499,999 | Yes | Fee applied |
| Before 07/01 | 500,000 | Yes | Free |
| Before 07/01 | 550,000 | Yes | Free |
| From 07/01 | 550,000 | Yes | Fee applied |
| From 07/01 | 599,999 | Yes | Fee applied |
| From 07/01 | 600,000 | Yes | Free |
| From 07/01 | 600,001 | Yes | Free |
| From 07/01 | 700,000 | No | Fee applied or rejected per region policy |

### Test Cases

| ID | Key Inputs | Expected Result |
|---|---|---|
| SHIP-OLD-01 | Confirmed 06/30, subtotal 500,000, supported region | Free |
| SHIP-OLD-02 | Confirmed 06/30, subtotal 499,999, supported region | Fee applied |
| SHIP-NEW-01 | Confirmed 07/01, subtotal 550,000, supported region | Fee applied |
| SHIP-NEW-02 | Confirmed 07/01, subtotal 599,999, supported region | Fee applied |
| SHIP-NEW-03 | Confirmed 07/01, subtotal 600,000, supported region | Free |
| SHIP-NEW-04 | Confirmed 07/01, subtotal 600,001, supported region | Free |
| SHIP-REGION-01 | Confirmed 07/01, subtotal 700,000, unsupported region | Per approved region policy |
| SHIP-IDEMP-01 | Resend order confirmation action | Shipping fee not applied/refunded twice |

### Conditions That Must Hold

- Subtotal calculation is unchanged.
- Promo codes apply per active rules.
- Unsupported regions do not become supported.
- Shipping fee is never added twice.
- Total payable equals sum of components per current rules.

If old tests verify total price, do not delete the total price assertion. Update expected shipping fee for changed cases while keeping assertions for addition, taxes, discounts, and currency.

## 9. Determining Assertion Strength

A good assertion distinguishes valid outcomes from likely wrong outcomes. Strength must match the contract.

### Assertion Levels

| Assertion Type | Example | When Suitable |
|---|---|---|
| Exact value | `assertEquals(600000, threshold)` | Contract specifies an exact value |
| Exact structure | Compare required fields and relationships | Schema or response contract is stable |
| Bounded range | `600000 <= amount <= 700000` | Requirement genuinely allows a range |
| Predicate | `isEligible == true` | Rule is stated as a boolean condition |
| State transition | `PENDING -> CONFIRMED` | Contract defines states and transitions |
| Side-effect count | Exactly one event emitted | Side-effect invariant |
| Invariant | Non-negative balance, no duplicate reservations | Condition must always hold |

No single assertion type is universally strongest. Exact value is too rigid if the contract allows a range; a "non-null" predicate is too weak if the contract demands a specific value.

### Assertions Must Check What the Contract Promises

If an API guarantees status `201` and a `Location` header pointing to the new resource, checking only status `2xx` is insufficient. If an API guarantees a valid ID that is dynamically generated, do not hardcode a specific ID.

Distinguish:

- **Deterministic contract:** can assert exact values.
- **Allowed variation:** assert within permitted domains or rules.
- **Environment-dependent detail:** assert only what the contract guarantees.
- **Implementation detail:** omit from behavioral assertions unless explicitly promised.

## 10. Do Not Confuse Flexible Assertions With Weak Assertions

An assertion can be flexible while remaining strict if the allowed domain is defined by requirements.

For example, if an API returns timestamps with millisecond precision, tests can compare after normalizing to milliseconds. That is proper contract adaptation. Widening tolerance to one day just to pass tests, however, is weakening the assertion.

### Currency Example

If the contract rounds to whole VND:

~~~java
assertEquals(new BigDecimal("123457"), actualTotal);
~~~

If the contract permits a max 1 VND variance due to measurement/estimation:

~~~java
assertTrue(actualTotal.subtract(expectedTotal).abs()
    .compareTo(new BigDecimal("1")) <= 0);
~~~

Do not use range assertions when business requires exact amounts. For currency, clarify units, scale, and rounding rules.

### Collection Example

If the contract only guarantees an unordered result set:

~~~java
assertThat(actualIds).containsExactlyInAnyOrderElementsOf(expectedIds);
~~~

This assertion fits better than asserting unguaranteed ordering. Switching to `isNotEmpty()`, however, drops verification of set membership.

## 11. Updating Test Oracles for API Contract Changes

API changes can add fields, change types, change status codes, change error codes, or alter semantics. Never update whole-response snapshots without analyzing the contract.

### Classifying Response Fields

- Contractually required fields.
- Optional fields.
- Extension fields consumers may ignore.
- Deprecated fields.
- Internal fields not part of public commitments.

### Example

Old contract:

~~~json
{
  "id": "ORD-01",
  "status": "CREATED"
}
~~~

New contract adds optional `createdAt` field:

~~~json
{
  "id": "ORD-01",
  "status": "CREATED",
  "createdAt": "2026-07-01T09:00:00Z"
}
~~~

If consumers must stay compatible with both old and new responses, tests can verify required `id` and `status` while handling `createdAt` when present. Never weaken the `status` assertion to "non-empty" just because the response gained a field.

If the new contract requires `createdAt`, tests must verify presence, format, and semantics, tied to the appropriate version or effective date.

### Contract Tests

- Consumer tests specify response parts the consumer actually relies on.
- Provider verification proves the provider meets published contracts.
- Schema compatibility tests detect client-breaking changes.
- Regression tests verify unchanged business logic.

Do not delete provider tests merely because current consumers do not use a field if that field remains a public API commitment.

## 12. Requirement Changes and Boundary Value Testing

Threshold changes typically require updating boundary tests. Recalculate equivalence partitions and boundary values from the new rule.

Example: failed login limit raised from 5 to 7:

| Failed Attempts | Old Rule | New Rule |
|---:|---|---|
| 4 | Unlocked | Unlocked |
| 5 | Locked | Unlocked |
| 6 | Locked | Unlocked |
| 7 | Locked | Locked |
| 8 | Locked | Locked |

Tests at 5 and 6 need updating. Tests for expired tokens, disabled accounts, IP rate limits, or counter resets do not automatically change unless mentioned by requirements.

### Testing Both Sides of the Boundary

For a new threshold $N$, consider:

- $N - 1$ unit.
- $N$.
- $N + 1$ unit.
- Representative value in the lower class.
- Representative value in the upper class.
- Wrong-type, missing, or null values if inputs permit them.

Do not merely flip expected result from pass to fail on one test. Ensure new tests distinguish inclusive vs. exclusive conditions and detect off-by-one bugs.

## 13. State Changes and Valid Transitions

When requirements add or remove states, transition tests must update to match the new model.

Example: orders previously had:

~~~text
PENDING -> PAID -> SHIPPED
~~~

New requirement adds `PAYMENT_REVIEW`:

~~~text
PENDING -> PAYMENT_REVIEW -> PAID -> SHIPPED
~~~

Do not just add one test for the new state. Determine:

- Which states can transition into `PAYMENT_REVIEW`?
- Can `PAYMENT_REVIEW` transition to `PAID`, `FAILED`, or `CANCELLED`?
- Is shipping allowed while under review?
- Which side effects occur only after `PAID`?
- Which old transitions remain valid?

### Transition Delta Matrix

| Transition | Before Change | After Change | Action |
|---|---|---|---|
| `PENDING -> PAID` | Valid | May switch to review conditionally | Re-examine conditions |
| `PENDING -> PAYMENT_REVIEW` | Non-existent | Valid on risk signal | Add |
| `PAYMENT_REVIEW -> PAID` | Non-existent | Valid upon approval | Add |
| `PAYMENT_REVIEW -> SHIPPED` | Invalid | Still invalid | Keep negative test |
| `CANCELLED -> PAID` | Invalid | Unchanged | Keep negative test |

Negative transition tests are crucial. Do not delete them when adding a new state if old prohibited transitions remain forbidden.

## 14. Rule Changes Do Not Mean Arbitrary Test Data Edits

Fixtures and test data must reflect relevant conditions. When requirements change, update only the data genuinely impacted.

### Risks When Editing Fixtures

- Using a higher-privilege account makes authorization tests always pass.
- Increasing inventory causes ordering tests to miss stock boundaries.
- Pushing expiration dates far out prevents expiration tests from hitting deadlines.
- Replacing duplicate data with unique values breaks uniqueness checks.
- Using a default user whose state differs from the requirement.

### Fixture Update Rules

1. Identify the condition the fixture represents.
2. Tie the fixture to a test condition or requirement.
3. Make minimal changes to impacted values.
4. Keep negative and boundary fixtures.
5. Ensure data still traverses the same realistic code path.
6. Avoid over-privileged fixtures beyond requirements.

New fixtures must never make tests pass by removing the risk-inducing condition.

## 15. Characterization Tests When Current Behavior Is Unclear

Characterization tests capture existing behavior of hard-to-change or poorly documented systems. They help when preparing refactors or onboarding legacy code.

However, existing behavior is not automatically correct behavior. Distinguish:

- **Observed behavior:** what the system currently does.
- **Specified behavior:** what requirements/contracts say it must do.
- **Approved behavior:** behavior confirmed by owners as desired.

Characterization tests help observe and guard behavior during changes. Before adopting them as long-term oracles, determine which behaviors are intentional and which are bugs.

### Process

1. Write tests observing current behavior with concrete inputs.
2. Label them clearly as characterization, not contract confirmation.
3. Cross-check against requirements, logs, data, and business owners.
4. Classify behaviors as keep, change, or bugs to fix.
5. Promote confirmed tests into regression/acceptance tests.

Never use a status-quo snapshot to legitimize a known defect.

## 16. When Should a Test Be Retired or Deleted?

Deleting a test is not inherently wrong. A test can lose value if its requirement was dropped, the behavior moved to another system, or it fully duplicates a test with a stronger oracle.

Before retiring:

- Was the source requirement cancelled or replaced?
- Does the test protect any other invariant?
- Do old consumers or versions still depend on it?
- Is it truly redundant, or just similar in inputs?
- Does remaining coverage still detect the same defect class?
- Can it be replaced by a clearer test?

### Information to Record on Retirement

| Field | Content |
|---|---|
| Test ID | Retired test |
| Reason | Reason for removal |
| Source change | Requirement/decision that changed |
| Replacement | Replacement test if any |
| Coverage impact | Conditions no longer checked |
| Approval | Person/team confirming if required by process |

Do not delete a test simply because it is hard to fix, runs slowly, or is failing. Address those issues separately.

## 17. Mutation Testing to Assess Remaining Assertion Strength

Mutation testing introduces small intentional faults into the implementation to check whether tests catch them. This helps evaluate whether updated assertions remain sensitive to regressions.

For the 600,000 VND free shipping threshold, mutations could:

- Change `>= 600000` to `> 600000`.
- Change `600000` to `500000`.
- Remove delivery region check.
- Remove customer tier condition.
- Apply shipping fee twice.

A good test suite must catch mutations that violate the contract.

### Reading Mutation Results

- **Killed:** test caught the mutation.
- **Survived:** mutant still passed; test may be missing or mutant is equivalent.
- **Equivalent:** mutant does not alter observable behavior within scope.
- **Not covered:** mutated line/branch was never executed.

Not every surviving mutant proves weak tests; inspect whether the mutant creates a contractually different behavior. However, surviving mutants on boundary checks, permissions, or side effects signal a gap to review.

### Mutation Does Not Replace Requirement Review

Tests can kill mutants while still verifying the wrong contract. Mutation testing evaluates fault-detection sensitivity for code changes; it does not prove expected results match requirements.

## 18. Snapshots and Golden Files: Controlled Updates

Snapshot tests can be useful for response structures or UIs, yet auto-updating snapshots easily hides unintended changes.

### Before Accepting a New Snapshot

- Inspect the full diff.
- Classify changed fields per contract.
- Verify required fields were not dropped.
- Verify business values did not change unexpectedly.
- Verify sensitive information did not appear.
- Ignore ordering only if the contract does not promise ordering.
- Maintain separate assertions for critical invariants.

Never use snapshots as the sole oracle for logic like permissions, monetary totals, payment states, or event emission counts. Those conditions need direct, meaningful assertions.

## 19. Testing Changes Across Versions and Effective Times

A new requirement may apply only from a specific date or API version. Tests must cover transitions as well.

### Time Dimensions

- Before effective date.
- Exact effective timestamp.
- After effective date.
- Data created before but processed after effective date.
- Retried requests after effective date.
- Open transactions spanning the policy switchover.

### Version Dimensions

- Old consumer calling new provider.
- New consumer calling old provider if supported.
- Requests omitting version.
- Deprecated versions.
- Unsupported versions.

Do not change old expected results if historical versions or records must still follow the old contract. Document clearly whether policy selection uses creation time, processing time, or request version.

## 20. Distinguishing Flaky Tests From Outdated Expected Results

A failing test does not automatically need updating. It may be unstable due to timing, concurrency, shared data, or environment.

| Symptom | Likely Cause | How to Investigate |
|---|---|---|
| Intermittent failure, passes on rerun | Flaky or race condition | Inspect synchronization, timing, and fixtures |
| Consistent failure on same input after requirement change | Expected result may be outdated | Cross-check requirement/version |
| Many unrelated tests fail together | Regression or environment | Check shared dependencies and logs |
| Only boundary tests fail | Off-by-one or boundary rule changed | Verify inclusive/exclusive rules |
| Test passes when assertion removed | Assertion may be catching a real bug | Do not remove; find root cause |
| Large snapshot diff after refactor | Implementation or contract change | Analyze each changed field |

### Investigation Workflow

1. Rerun the test in the same environment and capture evidence.
2. Determine whether the failure reproduces reliably.
3. Compare inputs, fixtures, timing, and before/after states.
4. Cross-check source requirements and effective dates.
5. Pinpoint whether the issue lies in code, test, data, or environment.
6. Update assertions only when justified by the contract.

Do not "fix flakiness" by extending timeouts indefinitely, dropping assertions, or retrying tests until green. Retries help diagnose issues, not prove quality.

## 21. Designing Tests for Security Condition Changes

Security policy changes demand extra care because relaxing conditions can introduce vulnerabilities.

For example, an endpoint previously required role `ADMIN`; a new requirement permits `SUPPORT` for read-only operations.

### Conditions to Update

- `SUPPORT` allowed `GET` within scope.
- `SUPPORT` still denied `POST`/`PATCH`/`DELETE`.
- `ADMIN` retains existing permissions.
- Users without roles remain denied.
- Cross-tenant resources remain denied.
- Prohibited side effects do not occur on rejected requests.

### Permission Matrix

| Role | GET | POST | PATCH | DELETE |
|---|---|---|---|---|
| ADMIN | Allow | Allow per policy | Allow per policy | Allow per policy |
| SUPPORT | Allow in scope | Deny | Deny | Deny |
| USER | Per existing permissions | Per existing permissions | Per existing permissions | Per existing permissions |
| Unauthenticated | Deny | Deny | Deny | Deny |

An old test "`SUPPORT` cannot access endpoint" may need to be split into `GET` allowed and mutation denied. Deleting all old permission tests destroys protections that remain active.

## 22. Performance or Precision Changes: Do Not Arbitrarily Relax Thresholds

Non-functional requirements can also change—for example, API p95 SLA tightening from 500 ms to 400 ms, or measurement precision changing.

Before updating assertions:

- Identify percentiles, workload, data, and measurement environment.
- Specify warm-up duration and measurement window.
- Specify concurrency level.
- Specify pass/fail thresholds and confidence bounds.
- Separate environment limits from product requirements.

Do not change a 400 ms SLA to 1,000 ms simply because the current CI runner cannot meet it. If the measurement environment is unstable, improve measurement methodology or isolate performance tests; never silently weaken requirements.

### Precision Example

If a contract switches from 2 decimal places to 4, tests must update expected scales and rounding boundaries. However, do not drop total-sum checks or replace exact comparisons with "non-negative" checks.

## 23. Reviewing Test Changes Like Code Changes

Every test diff must explain:

- Which requirement changed?
- Which tests were impacted?
- Which assertions were updated?
- Why is the new expected result right?
- Which conditions were preserved?
- Were new boundary or negative tests added?
- Are any regression risks left untested?

### Review Checklist Table

| Question | Sign of Acceptance |
|---|---|
| Is there a change source? | Requirement/ticket/decision has ID and approved status |
| Is the scope right? | Only relevant tests were modified |
| Are assertions still strong? | Still distinguishes valid from invalid outputs |
| Are old valid conditions intact? | Preserved tests guard unchanged invariants |
| Are new boundaries covered? | Cases just before, at, and after threshold exist |
| Are negative cases intact? | Prohibited behaviors remain tested |
| Are fixtures reasonable? | Challenging conditions and failure data were not stripped |
| Is traceability complete? | Test IDs link to new requirements |
| Are snapshot diffs understood? | All significant changes are explained |

## 24. Template for Recording Test Update Decisions

When tests change, store a short decision note with the pull request or test record.

| Field | Content |
|---|---|
| Change ID | Change code |
| Requirement ID/version | Requirement and new version |
| Effective date | Applicable date/time if any |
| Old rule | Rule before change |
| New rule | Rule after change |
| Affected tests | List of impacted tests |
| Added tests | New tests |
| Modified tests | Tests with changed expected results |
| Retired tests | Removed tests and reasons |
| Preserved invariants | Unchanged conditions |
| Evidence | Run results, diffs, logs, or reports |
| Reviewer | Confirmer of contract/test delta |

### Sample Record

**Change ID:** REQ-SHIP-042  
**Old rule:** Free shipping from 500,000 VND.  
**New rule:** Free shipping from 600,000 VND, applied by order confirmation time from 07/01.  
**Modified:** Tests at 500,000 and 550,000 VND.  
**Added:** Tests at 599,999, 600,000, and 600,001 VND; before/on/after effective time tests.  
**Preserved:** Service regions, customer tiers, subtotal calculation, totals, and idempotency.  
**Evidence:** Boundary tests and regression suite for preserved conditions.

## 25. Before-and-After Test Case Sample

### Before

| ID | Input | Expected |
|---|---:|---|
| SHIP-05 | 499,999 | Fee applied |
| SHIP-06 | 500,000 | Free |
| SHIP-07 | 500,001 | Free |

### After

| ID | Input | Expected |
|---|---:|---|
| SHIP-05 | 499,999 | Fee applied |
| SHIP-06 | 500,000 | Fee applied |
| SHIP-07 | 500,001 | Fee applied |
| SHIP-08 | 599,999 | Fee applied |
| SHIP-09 | 600,000 | Free |
| SHIP-10 | 600,001 | Free |

Tests below and above the old threshold are kept or adjusted per inputs. What matters is that new tests verify the new boundary without losing fault detection on other conditions.

## 26. Anti-Patterns When Adapting Tests

- **Update all snapshots:** accepting all differences without review.
- **Delete failing tests:** deleting failing tests instead of finding root causes.
- **Assert less:** replacing specific values with generic predicates.
- **Broaden tolerance:** widening error bounds without justification.
- **Remove negative cases:** dropping prohibited scenarios just to pass the suite.
- **Change fixtures until green:** tweaking data to avoid failing branches.
- **Copy actual into expected:** adopting current output as the new oracle.
- **Ignore version/effective date:** applying new rules to out-of-scope legacy data or clients.
- **Refactor and rewrite tests together:** changing code and oracles simultaneously without independent evidence.
- **Use implementation as specification:** treating new code as ground truth simply because it was implemented.
- **Delete shared assertions:** dropping cross-flow checks because one sub-requirement changed.
- **Skip regression selection:** running only new tests while skipping related ones.

## 27. Workflow for Designing Tests When Requirements Change

1. **Confirm change source.** Record requirement ID, decision, version, and approver.
2. **Compare old/new rules.** Specify exact changed conditions, effective dates, and scope.
3. **Classify change.** Business rule, clarification, bug fix, refactor, API contract, or environment.
4. **Identify invariants.** Explicitly state conditions that must remain true.
5. **Analyze impact.** Link requirements to tests, components, APIs, and consumers.
6. **Draft test delta.** Group into add, modify, keep, split, merge, or retire.
7. **Recalculate classes and boundaries.** Create representative inputs, just-before/at/after values, and negative cases.
8. **Determine oracles.** Choose exact value, range, predicate, state transition, or invariant per contract.
9. **Make minimal test updates.** Change only affected inputs/expected results; preserve unchanged assertions.
10. **Check sensitivity.** Evaluate mutations or representative faults the tests must detect.
11. **Run test delta and regression.** Include direct, related, and high-risk flows.
12. **Review diff.** Explain every added, modified, or removed assertion.
13. **Update traceability.** Link new tests to requirement/version.
14. **Store evidence.** Record environment, outcomes, test IDs, and decisions.

## 28. Checklist: Proper Adaptation or Weakening Tests?

Before approving an assertion change, check:

- Is there a confirmed requirement or decision as the source?
- Are old and new rules described specifically?
- Are effective dates, versions, and scope clear?
- Was a requirement change distinguished from a bug fix/refactor?
- Were genuinely affected tests identified?
- Are unchanged invariants protected by retained tests?
- Do new assertions still distinguish right results from wrong ones?
- Is there clear justification for every removed or relaxed assertion?
- Are boundary tests before/at/after the new threshold present?
- Are negative cases and access controls still protected?
- Are side effects, states, and related data verified?
- Do fixtures retain risk-inducing conditions?
- Was every significant change in snapshot diffs reviewed?
- Was mutation testing or representative fault analysis checked for sensitivity?
- Did an appropriate regression suite run?
- Are test IDs linked to the new requirement/version?
- Can reviewers understand why the change happened without guessing?

Adapting tests to new requirements means updating exactly the changed portion of the contract while keeping remaining valid conditions intact. Weakening tests manifests as dropped assertions, loosened thresholds, deleted negative cases, or unverified acceptance of current outputs. With clear requirement sources, test deltas, preserved invariants, strong oracles, and explicit traceability, test suites can evolve alongside the product while retaining their ability to catch regressions.
