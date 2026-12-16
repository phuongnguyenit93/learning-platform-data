# Distinguishing Weak Oracles, Wrong Oracles, and Unspecified Behavior

Within **VALIDATION_TESTING_TEST_DESIGN**, a test case is trustworthy only when it can determine whether actual results satisfy requirements. The test oracle (the source or method for determining correct results) plays that decisive role. However, not every oracle is strong enough, accurate, or grounded. A test might pass green even though the product returns wrong data; a test might fail even though the product behaves correctly; or the team might lack grounds to conclude because behavior is unspecified.

These three situations must be distinguished:

- **Weak oracle:** expected results exist, yet criteria are too broad or lack power to catch defects.
- **Wrong oracle:** expected results or evaluation methods contradict authoritative requirements, rules, or golden data.
- **Unspecified behavior:** requirements do not specify enough outcome detail to form a grounded expected result.

If misdiagnosed, the team may break working product behavior, leave serious bugs untouched because tests stay green, or turn test author assumptions into business rules. This lesson guides how to recognize each type, locate verification sources, and turn them into traceable testing actions.

## 1. What Is a Test Oracle and What Must It Guarantee?

A **test oracle** is an information source or method used to determine whether system outputs, states, or impacts are right. An oracle can be:

- Approved business rules or formulas.
- Functional and non-functional requirements.
- API contracts, event schemas, or integration standards.
- State models, decision tables, or business invariants.
- Confirmed reference datasets.
- An independent reference implementation or results from another proven-compatible system.
- Relations across multiple runs, such as metamorphic properties.
- Evaluation criteria agreed upon by accountable experts or users.

A useful oracle should have four properties:

1. **Authoritative:** expected results come from a source empowered to decide behavior.
2. **Accurate:** rules, data, and calculations reflect requirements faithfully.
3. **Discriminating:** criteria can detect critical discrepancies, not just verify that the system responds.
4. **Observable and repeatable:** others can collect evidence and evaluate outcomes by the same criteria.

Accuracy and strength are two separate questions. An oracle can be accurate yet weak: "response has a `total` field" is structurally true, yet fails to prove the total amount is calculated properly. An oracle can also be very strict yet wrong: comparing total against a fixed number computed with a wrong formula will reject valid results.

## 2. Recognizing Weak Oracles

A weak oracle has expected results, yet those expected results are not specific enough or lack discriminating power between right and wrong behavior. Tests still run, may report PASS, yet miss defects within the intended test scope.

### Common Signs

- Checking only that response is non-empty or has a success code.
- Verifying only that a field exists without checking its value, data type, or cross-field relationships.
- Checking only that an object was created without checking its content and state.
- Checking only element count without verifying which elements were returned.
- Checking only a generic message like "success" without checking business impacts.
- Accepting a value interval wider than specified limits.
- Checking final state while ignoring duplicate or wrong-target side effects.
- Using assertions unrelated directly to the test objective.

### Example: Verifying Total Amount

A requirement states that order total equals the sum of line item values after applying confirmed discounts. The test writes only:

~~~text
assert response.total exists
assert response.total > 0
~~~

This oracle is weak. If the application returns 1, 999999, or a wrong total that is still positive, the test still passes.

A stronger oracle must independently compute expected total per business rules, then compare against actual value per specified precision and rounding rules. The test should also check currency units and related fields if required by contract.

### Example: Verifying Order Creation

Weak oracle:

~~~text
assert createOrderResponse.status is success
~~~

This criterion only proves the response looks successful by the test's current view. It does not prove:

- Order ID is queryable.
- Order is tied to the right user.
- Line items and quantities are right.
- Initial state is right.
- Stock was reserved exactly once.
- No duplicate order exists on client retry.

Add assertions matching requirements and test objectives. You do not need to verify every detail in every test; ensure the suite covers key behaviors and risks.

### How to Fix Weak Oracles

1. Identify specific defects the test needs to catch.
2. Ask whether current assertions can still PASS when those defects occur.
3. Add values, conditions, relations, or invariants to check.
4. Verify both state and critical side effects if within scope.
5. Choose sufficiently reliable observation points and avoid coupling to irrelevant internal details.
6. Deliberately inject a wrong result into test data or use appropriate mutation to see if the test catches it.

A quick sanity check is asking: **If the product returns a wrong result that still satisfies current assertions, will the test fail?** If the answer is no, the oracle may be too weak for that goal.

## 3. Recognizing Wrong Oracles

A wrong oracle occurs when expected results, reference data, or result calculation methods disagree with authoritative sources. In that case, tests can:

- Report FAIL even when the product meets requirements.
- Report PASS because expected results and the product share the same wrong assumption.
- Prompt fixing the product to match an unapproved rule.

### Common Origins

- Misreading requirements or overlooking a condition.
- Using calculation formulas in the wrong order.
- Inventing boundary values or rounding rules.
- Using outdated or unconfirmed reference data.
- Confusing time zones, measurement units, or precision.
- Taking the output of the very logic under test as expected results.
- Treating current implementation behavior as a business rule.
- Failing to update expected results when requirements changed.

### Example: Discount and Tax Calculation Order

Suppose an approved rule mandates discounting first and then calculating tax on the post-discount amount. If the test computes tax on the original price and then subtracts the discount, expected total is wrong. When the product follows the rule properly, the test reports FAIL.

To diagnose, you must:

1. Locate the source specifying discount and tax application order.
2. Recompute expected results independently using concrete data.
3. Compare against actual results and identify whether the discrepancy lies in the test or the product.
4. Update the oracle and document source, rule version, and calculation.

### Example: Time Zones and Deadlines

A requirement specifies expiration time in UTC. The test converts the timestamp to the test runner's local time zone and compares directly with a timezone-naive time string. Results may shift by hours and generate false FAILs.

The right oracle must specify:

- Source timestamp and time zone.
- Conversion rules.
- Committed precision.
- Boundary-time handling.

Do not change the product merely to match an expected result using the wrong time zone.

### Example: Oracle Sharing Logic with the Product

Suppose a test gets expected total by calling the application's own `calculateTotal()` function, then compares with `response.total`. If the calculation function is buggy, both values can still match and the test PASSes.

This is a potentially wrong or non-independent oracle. Derive expected results from confirmed rules independently, such as pre-computed golden data or a separately verified simple reference calculation.

### How to Handle Wrong Oracles

1. Pause concluding a product defect based on the suspect assertion.
2. Verify requirement sources, versions, business rules, and reference data.
3. Compute or determine expected results via an independent method.
4. Separate test defects from product defects using factual evidence.
5. Fix the oracle and update tests depending on the same rule.
6. Document root cause, impact scope, and rationale for change to prevent recurrence.

Never silently tweak expected results until a test turns green. Every change must be grounded and traceable.

## 4. Recognizing Unspecified Behavior

Unspecified behavior is a situation where requirements or contracts do not clearly state what the system must do under a concrete condition. The team then lacks sufficient grounds to produce an expected result for that part of behavior.

This is neither proof the product is wrong nor necessarily a test bug. It is an information gap needing clarification.

### Common Signs

- Requirements use terms like "fast", "reasonable", "optimal", "friendly" without measurable criteria.
- Unclear outcome when inputs fall outside ordinary domains.
- Unspecified state after an integration step fails.
- Unspecified handling for duplicate or out-of-order events.
- Unspecified sort order when multiple results share the same key value.
- Omitted rounding method, precision, units, or time zones.
- Unspecified behavior when two competing operations update the same object simultaneously.
- Authoritative documents conflict or fail to indicate precedence.

### Example: Search Result Ordering

Requirements state only "return product list matching keyword". Yet the test expects the list to be sorted ascending by price.

Without an ordering requirement, this expected result is an assumption of the test author. The system may return a valid list in another order while still meeting the described requirement.

The team should ask the owner:

- Is ordering part of the contract?
- If yes, what is the sort criterion?
- If multiple products have the same price, what secondary rule stabilizes ordering?
- If there is no ordering requirement, should tests verify only the matching result set or any other conditions?

### Example: Payment Arriving After Order Expiration

A model specifies an order can expire when unpaid. Yet documentation does not clarify what to do if payment confirmation arrives after expiration.

Do not decide on your own that the system must auto-refund, reopen the order, or ignore the event. This behavior must be confirmed by business and integration owners because each option carries different consequences.

While awaiting clarification, the team can still check specified portions: order expires under right conditions, event is recognized as late if specified by contract, and data is recorded via supported channels. The final business decision must be marked as lacking an expected result.

### How to Handle Unspecified Behavior

1. Record the concrete scenario and missing requirement piece.
2. Identify who has authority to decide behavior: business owner, product manager, architect, or integration contract owner.
3. Ask neutral questions outlining scenarios and potential impacts.
4. Record the decision in the appropriate specification source with examples and boundary conditions.
5. Update models, expected results, and test cases once the decision is agreed.
6. If undecided, mark the test blocked or scope inconclusive; do not pick an outcome just to make tests green.

Not everything needs detailed specification. If a detail does not affect contracts, risk, or usability, the team may not need to test it. What matters is not turning an unsourced assumption into a mandatory criterion.

## 5. Comparing the Three Situations

| Criterion | Weak Oracle | Wrong Oracle | Unspecified Behavior |
|---|---|---|---|
| Has expected result? | Yes | Yes | Lacks sufficient grounds |
| Core issue | Criteria lack power to catch discrepancies | Criteria contradict authoritative sources | Sources do not yet define behavior |
| Common consequence | False PASS | False FAIL or false PASS | Arbitrary conclusions, disputes |
| Verification method | Inject errors and check if assertions catch them | Reconcile requirements and calculation independence | Review docs and ask owner |
| Action | Increase oracle discriminating power | Fix expected result per right source | Clarify and supplement specification |
| Should product be fixed immediately? | Only with defect evidence | Not before verifying oracle | Do not rely on unapproved assumptions |

These three situations can be related yet are not synonymous. Unspecified behavior can tempt a test author to guess expected results; when that guess contradicts a later decision, the oracle becomes wrong. A weak oracle can hide a defect the team has not yet noticed. Therefore, diagnose the root cause before changing tests or product code.

## 6. Diagnostic Process When Tests Yield Anomalous Results

When a test reports FAIL or PASS with suspicious results, follow this sequence:

### Step 1: Confirm Initial Data and Conditions

Verify the test established the right initial state, data, permissions, configuration, version, and environment. Wrong data can cause unexpected outcomes even when the oracle is right.

### Step 2: Separate Actual Results from Conclusions

Record verbatim responses, observed states, related data, side effects, and timestamps. Do not merely write "expected X, actual Y"; store evidence so others can verify independently.

### Step 3: Verify Expected Result Provenance

Trace back from assertions to requirements, rules, contracts, or models. Check versions, applicability scope, exceptions, and newer decisions.

### Step 4: Check Assertion Strength

Ask whether a significant wrong result could still satisfy current assertions. If yes, the oracle is weak or fails to check the necessary aspect.

### Step 5: Check Accuracy and Independence

Recompute expected results from an independent source. Verify units, operation order, time zones, precision, reference data, and boundary handling.

### Step 6: Identify Specification Gaps

If no source deciding the behavior is found, log the unanswered question. Do not choose behavior based on source code or personal opinion.

### Step 7: Classify and Act

Classify the outcome as product defect, test/oracle defect, unspecified behavior, data/environment issue, or insufficient evidence. Record owner and next steps.

## 7. Integrated Diagnostic Example

Suppose a test checks a product search API and observes the returned list is not sorted ascending by price.

**Case A — Wrong Oracle:** The API doc specifies sorting descending by relevance, yet the test expected ascending price. Fix expected results per contract; the product is not wrong for that ordering.

**Case B — Unspecified Behavior:** Documentation specifies only filters and result contents, specifying no order. The test is imposing an assumption. Ask the owner whether ordering is a requirement.

**Case C — Weak Oracle:** The test checks only that the list has at least one element. If the API returns a product not matching the keyword, the test still PASSes. Verify every element satisfies filter conditions and verify counts/identifiers per requirements.

All three cases share the same initial symptom yet demand different actions. Looking solely at FAIL or PASS does not tell who needs to make a fix.

## 8. Techniques to Strengthen Oracles

### Contract-Based Assertions

Verify required fields, data types, value domains, response codes, and compatibility rules per contract. Do not only check that a schema exists; verify values and cross-field relationships if required by contract.

### Model-Based Oracles

For lifecycle objects, define source states, events, guards, and target states. Test both valid transitions and blocked events. Models must be confirmed and reflect the exact requirement version under test.

### Invariants

Verify conditions that must always hold, such as total allocated quantity not exceeding inventory or a single transaction not being recorded as multiple payment outcomes. Invariants are useful when listing every output value is unnecessary, yet they must have clear business provenance or rationale.

### Independent Reference Oracles

Use confirmed golden data or reference calculations. Avoid copying product logic verbatim into tests. For large datasets, record dataset versions, generation methods, and change controls.

### Metamorphic Testing

When exact outputs per input are hard to know, check relations that must hold across multiple runs. Example:

- If only line item order changes and rules are order-independent, total must remain unchanged.
- If the quantity of one item increases while other factors stay fixed, pre-discount total must change per unit price and quantity.
- If a stricter filter condition is added, the result set must be a subset of the prior result.

These relations are valid only when assumptions are explicitly stated and do not conflict with requirements. For example, changing input order can alter outcomes if business rules prioritize by line order.

### Mutation Testing and Detection Power Checks

Mutation testing deliberately alters part of logic or results to see if tests catch discrepancies. If a behavior-breaking change still passes tests, the oracle or test scope may be weak.

Mutation score does not by itself prove overall suite quality. Examine which mutations have business meaning, which are unreachable or equivalent, and which scope tests actually verify.

## 9. Logging Oracle Issues and Traceability

When an issue is discovered, record sufficient info for others to follow up:

| Field | Content to Record |
|---|---|
| Issue ID | Unique identifier |
| Test ID | Affected test case |
| Classification | Weak oracle, wrong oracle, unspecified, or other cause |
| Scenario | Conditions and inputs triggering the issue |
| Current expected result | Criterion currently used |
| Authoritative source | Document, rule, contract, and version |
| Actual result | Actual outcome with evidence |
| Impact | Risk if keeping current test or spec unchanged |
| Action | Strengthen assertions, fix oracle, clarify requirements, or investigate further |
| Owner | Responsible person and resolution status |

Example:

~~~text
Issue ID: ORACLE-SEARCH-01
Test ID: TC-SEARCH-007
Classification: Unspecified behavior
Scenario:
  Multiple products share the same relevance score in search results.
Current expected result:
  Sorted ascending by name.
Source:
  API specification mandates only relevance; specifies no tie-breaker.
Actual result:
  Products with equal relevance appear in different orders across runs.
Impact:
  Test may report false failures; users may see unstable ordering.
Action:
  Confirm whether a stable tie-breaker is needed; update contract and test after decision.
~~~

Do not use the label "flaky test" to hide an unclear oracle. A flaky test has unstable results under identical conditions; root causes may be concurrency, data, environment, execution order, or oracle. Find the concrete cause before classifying.

## 10. Distinguishing Product Defects from Test Defects

When a test FAILs, do not immediately conclude the product has a defect. Check:

- Are requirements clear and on the right version?
- Were expected results derived properly?
- Do assertions inspect the right object at the right time?
- Is prepared data right and independent?
- Does the environment meet test conditions?
- Does the actual result violate the contract or merely differ from a test assumption?

When a test PASSes, also ask:

- Are assertions strong enough to catch target defects?
- Can any wrong case still satisfy the PASS conditions?
- Does the test actually observe state and side effects requiring checks?
- Did the oracle come from an independent source or copy product logic?

A PASS result only has meaning within the scope of the test, data, environment, and oracle used. Do not generalize that all untested behaviors are right.

## 11. Pre-Finalization Checklist for Expected Results

- [ ] Expected results have a clear source and version.
- [ ] Business rules, units, precision, and boundary conditions are confirmed.
- [ ] Assertions are strong enough to catch critical discrepancies.
- [ ] Expected results are computed or determined independently of the logic under test.
- [ ] No unapproved assumptions are turned into mandatory criteria.
- [ ] Unspecified behavior is logged as questions or gaps.
- [ ] Actual results and evidence are observable and reproducible.
- [ ] State, data, and side effects within scope are all verified.
- [ ] Oracle changes trace back to decisions or new sources.
- [ ] Test PASSes are not interpreted more broadly than what assertions actually prove.

## 12. Practice Exercise

An order placement test has these assertions:

~~~text
assert response.status == 200
assert response.orderId is not null
assert response.total > 0
~~~

Existing business requirements state that an order is only created when the user has permission, the cart is valid, and all products have sufficient stock. New orders must have awaiting-payment status and total amount must be calculated per published price lists and discount policies.

Perform the following:

1. Identify which assertions are weak and explain which defects can still slip through.
2. Write stronger expected results for response, order ID, state, line items, total amount, and inventory.
3. Compute expected total independently from published data and rules.
4. Propose a scenario where the current oracle could be wrong due to applying the wrong discount or rounding rule.
5. Identify an unspecified behavior, e.g., how duplicate order placement requests are handled without an idempotency rule.
6. Write questions to send to the business owner and identify which tests can execute before receiving answers.

**Self-assessment criteria:** Can clearly explain differences among weak criteria, wrong criteria, and missing specs; each expected result has a source; does not invent rules; tests can catch critical wrong results; unclear points are logged for authorized decision-making.

Distinguishing weak oracles, wrong oracles, and unspecified behavior helps teams avoid both types of false conclusions: letting bugs slip through due to loose assertions and reporting false failures due to incorrect expected results. When expectation sources are verified, criteria have discriminating power, and specification gaps are handled transparently, test cases produce reliable and traceable evidence.
