# From a Simple Fee Requirement to Verifiable Acceptance Criteria

A short requirement like “shipping fee is 30,000 VND, orders from 500,000 VND get free shipping, remote areas have a surcharge” sounds easy to implement. However, if it has not been clarified whether “order value” is calculated before or after discounts, whether the 500,000 VND threshold includes exactly 500,000, and whether free shipping waives the remote area surcharge as well or only the base fee, each person can interpret it differently. A developer may write code matching their understanding, a tester may write expected results matching a different understanding, and users may end up paying an unexpected fee.

This practice exercise walks through a complete cycle from the initial requirement to testing evidence: spotting ambiguities, asking questions, finalizing rules, writing acceptance criteria, building a decision table, equivalence partitioning, selecting boundary values, defining a test oracle, designing test cases, assessing risk, and collecting evidence. The goal is not merely to check a formula, but to turn a business need into verifiable behavior and draw conclusions based on evidence.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds the foundation of software testing from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. This lesson connects those skills in a comprehensive exercise on shipping fee calculation.

After completing this lesson, learners will be able to:

- Detect ambiguous wording and unconfirmed assumptions in requirements.
- Ask targeted clarification questions focused on rules that can change the outcome.
- Convert agreed-upon requirements into acceptance criteria with observable conditions and results.
- Use a decision table to verify combinations of conditions.
- Use equivalence partitioning and boundary value analysis to select data effectively.
- Define an independent test oracle and explainable expected results.
- Design test cases containing preconditions, inputs, actions, expected results, and evidence.
- Prioritize tests based on the impact and likelihood of failure.
- Evaluate unit, API, and integration test evidence according to their proper scope.
- Establish traceability from requirements to test runs, evidence, and defects.

## 1. Initial scenario: a seemingly clear requirement

The Product Owner sends a requirement:

> Shipping fee is 30,000 VND. Orders from 500,000 VND get free shipping. Remote areas have a surcharge.

This is a good starting point for discussion, but not yet sufficient for two independent people to produce the same expected result.

### 1.1. What is known

From the requirement statement, we can note:

- There is a base shipping fee of 30,000 VND.
- There is an order value threshold of 500,000 VND.
- There is a free-shipping rule related to the threshold.
- There is a location category called “remote area”.
- Remote areas have a surcharge.

### 1.2. What is unknown

We cannot yet conclude:

- Is “order value” the total before discounts or after discounts?
- Are taxes and the shipping fee included in the threshold?
- Does “from 500,000 VND” mean greater than or equal to 500,000, or strictly greater than 500,000?
- Does free shipping apply to all delivery methods?
- When shipping is free, is the remote area surcharge still charged?
- How much is the remote area surcharge?
- Who or which system determines whether an address belongs to a remote area?
- If the area cannot be determined, how is the fee calculated?
- How are negative, null, or decimal order values handled?
- What currency is used for the fee and how is rounding handled?

### 1.3. Why shouldn't we choose the answers ourselves?

If the tester assumes the threshold is strictly greater than 500,000, tests will expect an order of exactly 500,000 to still be charged. If the developer interprets “from 500,000” as greater than or equal to 500,000, both sides will disagree even though both think they are right.

When a requirement is unclear, record the questions and wait for a decision from the business rule owner. You can propose options for the Product Owner to decide, but do not turn a tester's proposal into an approved requirement.

## 2. Uncovering ambiguities with targeted questions

There is no need to ask vaguely, “Is this requirement clear?” Ask about things that can change inputs, conditions, or outputs.

### 2.1. Clarification checklist

| Topic | Question | Why it matters |
| --- | --- | --- |
| Order value | Use subtotal before or after discounts? | Can push an order above or below the threshold |
| Tax | Does subtotal include tax? | Tax can push the value past the threshold |
| Shipping fee | Is the shipping fee added to the threshold check? | Can create a circular dependency between fee and threshold |
| Threshold | Is 500,000 free? | Determines whether the operator is >= or > |
| Remote surcharge | How much is the surcharge and when is it added? | Determines the total fee |
| Free shipping | Waive everything or only the base fee? | Affects orders in remote areas |
| Zone | Who classifies standard/remote? | Determines the data source and boundaries |
| Unknown zone | What happens if lookup fails? | Avoids silently calculating the wrong fee |
| Currency | Is it VND, in integer dong units? | Determines data types and rounding |
| Invalid orders | How are negative, null, or decimal subtotals handled? | Defines the validation contract |

### 2.2. Example discussion with the Product Owner

The tester can present concrete scenarios:

**Scenario A:** Pre-discount subtotal is 520,000 VND, voucher discount is 20,000 VND. Is the value used to check free shipping 520,000 or 500,000?

**Scenario B:** Subtotal is exactly 500,000 VND and the address is in a remote area. Is the final fee 0, 20,000, or another amount?

**Scenario C:** The address is not recognized by the zoning service. Does the system default to standard area or stop quoting?

Concrete examples force the rules to be specific. They also become test data once confirmed.

### 2.3. Separating finalized decisions from open questions

In the requirement documentation, record:

- Decisions confirmed by the Product Owner.
- Who confirmed them and the confirmation date.
- Open questions.
- Scope affected if an answer is not yet available.
- Temporary assumptions if the project permits using assumptions.

Do not record a temporary assumption as an approved acceptance criterion.

## 3. Finalizing business rules for the practice exercise

To continue the exercise, assume the Product Owner has confirmed the following decisions. This is an illustrative rule set for the scenario, not a default rule for every shipping system.

### 3.1. Confirmed decisions

1. The currency is VND, and fees are represented in integer dong.
2. The value evaluated against the threshold is the **merchandise subtotal after all item discounts and vouchers**, before taxes and before shipping fees.
3. If the subtotal is greater than or equal to 500,000 VND, the system waives the base shipping fee.
4. If the subtotal is less than 500,000 VND, the base shipping fee is 30,000 VND.
5. Addresses in a remote area incur a 20,000 VND surcharge.
6. The remote area surcharge still applies when the base fee is waived.
7. The zone is determined by the address classification service; valid results are STANDARD or REMOTE.
8. If the address is missing or the service cannot determine the zone, the system does not issue a fee quote; it returns an error with code DESTINATION_NOT_SUPPORTED.
9. Subtotal must be a non-negative integer. Negative, null, non-numeric, or decimal values are rejected.
10. This problem only calculates the shipping fee; taxes or other charges, if any, are out of scope.

### 3.2. Fee calculation model

Let:

- S: valid subtotal after discounts.
- Z: shipping zone.
- BASE: base fee, 30,000 VND.
- REMOTE: remote area surcharge, 20,000 VND.

Base fee:

\[
BaseFee(S) =
\begin{cases}
0 & \text{if } S \ge 500000\\
30000 & \text{if } S < 500000
\end{cases}
\]

Surcharge:

\[
RemoteSurcharge(Z) =
\begin{cases}
20000 & \text{if } Z = REMOTE\\
0 & \text{if } Z = STANDARD
\end{cases}
\]

Total fee:

\[
ShippingFee(S,Z)=BaseFee(S)+RemoteSurcharge(Z)
\]

For invalid S or invalid Z, the system rejects quote creation instead of applying the formula.

### 3.3. Why document both the rules and the calculation order?

If you only state “orders from 500,000 are free”, a developer might evaluate the pre-voucher subtotal. If you only state “remote areas have a surcharge”, a developer might waive the surcharge as well when the threshold is met. The model above specifies:

- Which subtotal is used.
- The boundary condition at the threshold.
- Which fee is waived.
- Which fee is still added.
- Which inputs make a request invalid.

This is the basis for independent teams to compute the same expected result.

## 4. Turning rules into acceptance criteria

Acceptance criteria (AC) describe the conditions a product must satisfy for a requirement to be accepted. Each criterion needs input conditions and observable outcomes.

### 4.1. Acceptance criteria set

| ID | Given | When | Then |
| --- | --- | --- | --- |
| AC-FEE-01 | Valid subtotal under 500,000, STANDARD zone | Request shipping quote | Base fee and total fee are 30,000 VND |
| AC-FEE-02 | Subtotal exactly 500,000, STANDARD zone | Request quote | Base fee and total fee are 0 VND |
| AC-FEE-03 | Subtotal above 500,000, STANDARD zone | Request quote | Base fee and total fee are 0 VND |
| AC-FEE-04 | Subtotal under 500,000, REMOTE zone | Request quote | Total fee is 50,000 VND |
| AC-FEE-05 | Subtotal 500,000 or more, REMOTE zone | Request quote | Base fee is 0; surcharge 20,000; total fee 20,000 VND |
| AC-FEE-06 | Subtotal is negative, null, decimal, or wrong type | Request quote | Request is rejected; no valid quote created |
| AC-FEE-07 | Zone is missing, unsupported, or lookup fails | Request quote | Returns error DESTINATION_NOT_SUPPORTED; does not default to STANDARD |
| AC-FEE-08 | Subtotal is built from a cart with discounts | Request quote | Threshold is evaluated on post-discount subtotal, before tax and shipping |

### 4.2. Checking whether ACs are verifiable

For each criterion, ask:

- Can the inputs be created?
- Do we know exactly which conditions must be true?
- Can the expected result be observed via API, domain result, or data?
- Can Pass/Fail be determined without guessing?
- Are there any unspecified conditions?

For example, AC-FEE-05 needs to verify the base fee and surcharge separately if the response includes both fields. If the API only returns the total fee, at minimum verify the total of 20,000 and possibly add component/domain-level evidence to confirm both components are calculated accurately.

### 4.3. Acceptance criteria do not replace test cases

ACs describe acceptance conditions. Test cases specify concrete data, execution steps, environment, and expected results. One AC may require multiple test cases, especially when there are boundary values, error branches, and external integrations.

## 5. Decision table for the fee calculation rules

A decision table is appropriate when the outcome depends on multiple combinations of conditions.

### 5.1. Identifying conditions

Two primary conditions:

- C1: does subtotal meet the threshold (S >= 500,000)?
- C2: is the address in the REMOTE zone?

Two outcomes:

- R1: base fee.
- R2: remote area surcharge.

### 5.2. Decision table

| Rule | C1: meets threshold? | C2: REMOTE? | Base fee | Surcharge | Total |
| --- | --- | --- | ---: | ---: | ---: |
| R1 | No | No | 30,000 | 0 | 30,000 |
| R2 | No | Yes | 30,000 | 20,000 | 50,000 |
| R3 | Yes | No | 0 | 0 | 0 |
| R4 | Yes | Yes | 0 | 20,000 | 20,000 |

Unit: VND.

### 5.3. Reading the table to spot missing rules

R4 clarifies a critical point: waiving the base fee does not mean waiving the surcharge. If the Product Owner had not confirmed this, R4 could not have an official expected result.

A decision table also helps catch forgotten combinations. With two binary conditions, there are four combinations. If you only test R1 and R3, the team has not verified remote-area cases.

### 5.4. Separate table for invalid inputs

Validation conditions should not be forced into the two-condition table above. You can build a separate table:

| Input subtotal | Zone | Expected result |
| --- | --- | --- |
| Non-negative integer | STANDARD/REMOTE | Calculate fee according to decision table |
| Negative | Any | Reject INVALID_SUBTOTAL |
| Null or missing | Any | Reject INVALID_SUBTOTAL |
| Decimal | Any | Reject INVALID_SUBTOTAL |
| Non-numeric | Any | Reject INVALID_SUBTOTAL |
| Valid number | Missing/unsupported/lookup error | Reject DESTINATION_NOT_SUPPORTED |

This avoids mixing business logic with input validation.

## 6. Equivalence partitioning: selecting representatives for data classes

Equivalence partitioning divides the input domain into classes whose values are expected to be processed by the same rule. Testers choose one or a few representatives instead of trying every value.

### 6.1. Partitioning subtotal

| Class | Value range | Expectation |
| --- | --- | --- |
| EP-S1 | Negative integer | Rejected |
| EP-S2 | 0 to 499,999 | Base fee 30,000 |
| EP-S3 | 500,000 and above | Base fee 0 |
| EP-S4 | Number with decimal part | Rejected |
| EP-S5 | Null, missing, or non-numeric | Rejected |

Classes EP-S2 and EP-S3 are the two valid classes with different behaviors. EP-S1, EP-S4, and EP-S5 are invalid classes under the confirmed rules.

### 6.2. Partitioning zone

| Class | Value | Expectation |
| --- | --- | --- |
| EP-Z1 | STANDARD | No surcharge |
| EP-Z2 | REMOTE | 20,000 surcharge |
| EP-Z3 | Missing/null | Rejected |
| EP-Z4 | Unsupported value | Rejected |
| EP-Z5 | Lookup service error/timeout | Do not create a valid quote |

### 6.3. Partitioning discount states

Because subtotal is evaluated after discounts, check the source of subtotal calculation:

- No discount.
- Discount applied and still below threshold.
- Discount drops subtotal from above threshold to below threshold.
- Discount cannot push subtotal from below threshold up to threshold if rules only reduce price.
- Rejected voucher or item discount.

Voucher validity itself may belong to another test; this exercise needs to verify that the fee uses the properly determined subtotal.

### 6.4. Limitations of equivalence partitioning

Picking one value in each class is not enough when a rule has a threshold. It must be combined with boundary value analysis around 500,000. Combinations between subtotal and zone also need to be checked using a decision table.

## 7. Boundary value analysis: testing around the threshold

Defects frequently occur at boundaries because code mistakenly uses `>` instead of `>=`, mixes up units, or rounds before comparing.

### 7.1. Boundary value set

With a 500,000 VND threshold and integer dong units:

| Value | Relation to threshold | Expected base fee |
| ---: | --- | ---: |
| 499,999 | Just below | 30,000 |
| 500,000 | At threshold | 0 |
| 500,001 | Just above | 0 |

All three values must be tested for both STANDARD and REMOTE because the remote area surcharge is an independent condition.

### 7.2. Additional domain boundary points

You can test:

- 0: smallest valid value under the current rules.
- -1: first negative value that must be rejected.
- Null: missing data.
- 499999.5: number with a decimal part.
- Very large values within the supported system range: check for overflow or technical limits if specified.

If the system has not defined a maximum subtotal limit, ask the Product Owner or architect to define the valid domain. Do not invent a business limit in tests.

### 7.3. Boundaries of subtotal calculation

Do not only test the subtotal value passed directly into the calculator. Verify the subtotal generation process as well:

Example:

- Pre-discount total: 520,000.
- Valid voucher: 20,000.
- Post-discount subtotal: 500,000.
- Threshold evaluation result: meets threshold, base fee is 0.

If the implementation evaluates the threshold before the voucher, it might accidentally produce the same result in this example. Add a discriminating case:

- Pre-discount total: 510,000.
- Valid voucher: 20,000.
- Post-discount subtotal: 490,000.
- Correct result: base fee 30,000.

This case detects the bug of mistakenly using the pre-discount subtotal.

## 8. Defining an independent test oracle

A test oracle is the basis for determining whether an actual result is correct. For this fee calculation problem, the oracle must come from the rules confirmed by the Product Owner and an independent calculation.

### 8.1. Oracle from business rules

The oracle includes:

- Approved fee policy.
- Reviewed decision table.
- Currency unit and threshold rules.
- Zone classification rules.
- Expected result examples confirmed by the Product Owner.

### 8.2. Do not use the production function itself as the oracle

Bad example:

~~~python
expected = production_shipping_fee(subtotal, zone)
actual = production_shipping_fee(subtotal, zone)
assert actual == expected
~~~

The test above checks nothing independently. If the production function is wrong, the expected value is wrong too.

### 8.3. Table-based example oracle

You can store confirmed examples:

| Subtotal | Zone | Expected fee |
| ---: | --- | ---: |
| 0 | STANDARD | 30,000 |
| 499,999 | STANDARD | 30,000 |
| 500,000 | STANDARD | 0 |
| 500,001 | STANDARD | 0 |
| 499,999 | REMOTE | 50,000 |
| 500,000 | REMOTE | 20,000 |
| 500,001 | REMOTE | 20,000 |

Expected results are computed independently from the decision table. This is a clear data source for testers, developers, and reviewers to cross-check together.

### 8.4. Metamorphic relations for supplementary checks

Besides specific expected values, you can check relationships between inputs:

- For the same valid subtotal, the REMOTE fee is always higher than the STANDARD fee by exactly 20,000 VND.
- For the STANDARD zone, every subtotal from 500,000 upward has a fee of 0.
- For the REMOTE zone, every subtotal from 500,000 upward has a fee of 20,000.
- Increasing subtotal from below the threshold to exactly the threshold reduces the base fee from 30,000 to 0.

These relations supplement concrete examples and do not replace the business oracle. Do not apply a monotonic relation to the total fee without accounting for the step jump at the threshold.

## 9. Designing test cases from acceptance criteria

A test case needs enough detail for someone else to prepare data, execute it, and verify the same result.

### 9.1. Test case structure

| Component | Content |
| --- | --- |
| ID and name | Unique identifier, describing the main condition |
| Requirement/AC | Clause being verified |
| Priority/risk | Priority level and rationale |
| Preconditions | Initial state and dependencies |
| Test data | Subtotal, zone, discount breakdown |
| Steps | Actions or requests |
| Expected result | Fee, error code, state, and side effects |
| Evidence | Response, assertion, log, trace, or record |

### 9.2. Core test case suite

| Test ID | Data | Expected result | AC |
| --- | --- | --- | --- |
| TC-FEE-01 | 499,999, STANDARD | Total fee 30,000 | AC-FEE-01 |
| TC-FEE-02 | 500,000, STANDARD | Total fee 0 | AC-FEE-02 |
| TC-FEE-03 | 500,001, STANDARD | Total fee 0 | AC-FEE-03 |
| TC-FEE-04 | 499,999, REMOTE | Total fee 50,000 | AC-FEE-04 |
| TC-FEE-05 | 500,000, REMOTE | Total fee 20,000 | AC-FEE-05 |
| TC-FEE-06 | 500,001, REMOTE | Total fee 20,000 | AC-FEE-05 |
| TC-FEE-07 | 0, STANDARD | Total fee 30,000 | AC-FEE-01 |
| TC-FEE-08 | -1, STANDARD | INVALID_SUBTOTAL; no quote | AC-FEE-06 |
| TC-FEE-09 | 499999.5, STANDARD | INVALID_SUBTOTAL; no quote | AC-FEE-06 |
| TC-FEE-10 | null, STANDARD | INVALID_SUBTOTAL; no quote | AC-FEE-06 |
| TC-FEE-11 | 500,000, missing zone | DESTINATION_NOT_SUPPORTED | AC-FEE-07 |
| TC-FEE-12 | 500,000, unsupported zone | DESTINATION_NOT_SUPPORTED | AC-FEE-07 |
| TC-FEE-13 | 510,000 pre-discount, 20,000 discount, STANDARD | Subtotal 490,000; total fee 30,000 | AC-FEE-08 |
| TC-FEE-14 | 520,000 pre-discount, 20,000 discount, STANDARD | Subtotal 500,000; total fee 0 | AC-FEE-08 |

The currency is VND. In the table, commas are used as thousands separators.

### 9.3. Testing at different levels

- Unit test: calculator receives subtotal and zone, returns the correct fee components.
- Component test: quote service takes determined subtotal and zone, returns results per contract.
- Integration test: cart, discount service, and address classification coordinate properly.
- API test: request/response, error codes, and data are returned accurately.
- Selective E2E: user changes cart and address, UI displays the correct final fee.

There is no need to run every boundary value through the browser. Use small tests for extensive data variations and reserve E2E for wiring and critical user journeys.

## 10. Example test code using independent data

The following pseudocode illustrates parameterizing tests from a reviewed expected-results table:

~~~python
import pytest

@pytest.mark.parametrize(
    "subtotal, zone, expected_fee",
    [
        (0, "STANDARD", 30000),
        (499999, "STANDARD", 30000),
        (500000, "STANDARD", 0),
        (500001, "STANDARD", 0),
        (499999, "REMOTE", 50000),
        (500000, "REMOTE", 20000),
        (500001, "REMOTE", 20000),
    ],
)
def test_shipping_fee(subtotal, zone, expected_fee):
    result = shipping_fee_calculator.quote(subtotal, zone)
    assert result.total_fee == expected_fee
~~~

The test uses expected literals from the decision table, without calling the production function again to generate expected values. In a real project, verify that the calculator under test is the implementation used by the build.

### 10.1. Validation tests

~~~python
@pytest.mark.parametrize(
    "subtotal",
    [-1, None, 499999.5, "500000"],
)
def test_invalid_subtotal_is_rejected(subtotal):
    result = shipping_fee_calculator.quote(subtotal, "STANDARD")

    assert result.error_code == "INVALID_SUBTOTAL"
    assert result.quote is None
~~~

If the API accepts JSON, data types can be validated at the request validation layer. Define a contract distinguishing JSON integers from numeric strings.

### 10.2. Surcharge relationship test

~~~python
def test_remote_zone_adds_exact_surcharge():
    standard = shipping_fee_calculator.quote(500000, "STANDARD")
    remote = shipping_fee_calculator.quote(500000, "REMOTE")

    assert remote.total_fee - standard.total_fee == 20000
~~~

This is a supplementary metamorphic check. Concrete tests are still required for both expected results to prevent both from being equally wrong while keeping the difference accurate.

## 11. Preparing test data and environment

### 11.1. Required data

For unit tests:

- Valid and invalid subtotals.
- STANDARD and REMOTE zones.
- Values around the threshold.
- Discount breakdowns producing the desired subtotals.

For integration tests:

- Cart or order with concrete items and prices.
- Configured discounts/vouchers.
- Addresses classified by the address service.
- Zone mappings with a defined version or fixture.
- Error states of the address service if needed.

### 11.2. Controlling the subtotal source

Do not merely send a subtotal number from the client if the system must compute it from the cart. Integration tests need to verify:

- Item prices are fetched from an authoritative source.
- Valid discounts are applied.
- Post-discount subtotal is computed accurately.
- Tax and shipping are not added to the subtotal evaluated for the threshold.
- Clients cannot tamper with the subtotal to claim free shipping.

This is a security and data-integrity risk.

### 11.3. Controlling the zone

Unit tests can pass STANDARD or REMOTE directly. Integration tests need to verify that address classification returns the correct zone. If the service errors, tests verify that the system does not silently default to STANDARD.

### 11.4. Environment

Record:

- Build/commit.
- Fee policy version.
- Address service version or fixture.
- Currency and locale.
- Relevant feature flags.
- Test data ID.
- Environment: unit, integration, staging, or sandbox.

## 12. Risk assessment and test prioritization

Not all test cases carry the same importance. Fee calculation bugs can cause revenue loss, overcharging customers, or complaints.

### 12.1. Key risks

| Risk | Impact | Example failure |
| --- | --- | --- |
| R-FEE-01: Wrong threshold | High | Order of exactly 500,000 is still charged the base fee |
| R-FEE-02: Wrong discount order | High | Post-voucher order below threshold still gets free shipping |
| R-FEE-03: Missing remote surcharge | Medium–high | Remote order does not charge the surcharge |
| R-FEE-04: Charging surcharge on wrong zone | High | Standard address is charged as remote |
| R-FEE-05: Trusting client subtotal | Very high | User tampers with subtotal to get free shipping |
| R-FEE-06: Zone lookup error defaults | High | Inconsistent fees when a dependency fails |
| R-FEE-07: Wrong type or overflow | Medium–high | Unusual values cause wrong fees or system errors |

### 12.2. Prioritizing tests

An Impact and Likelihood scale can be used to order priorities:

\[
Risk\ Score = Impact \times Likelihood
\]

This is a reference ordering method; the team must agree on the scoring scale. For this exercise:

- Verifying subtotal is calculated server-side and client values are untrusted: very high priority.
- Verifying the exact 500,000 threshold: high priority because operator bugs are common.
- Verifying discounts are applied before threshold checks: high priority because it directly affects the fee.
- Verifying the remote surcharge: high priority due to revenue and user experience impact.
- Verifying zone lookup failures: high priority because they can silently produce wrong quotes.

### 12.3. Coverage is not just test count

A suite of 14 test cases that lacks a check on server-side subtotal calculation can still miss critical risks. Trace:

- Which ACs have tests?
- Which tests ran on the current build?
- Which evidence proves the expected behavior?
- Which risks lack tests?
- Which tests are blocked or inconclusive?

## 13. Evidence: what to store for credible conclusions?

Evidence is an artifact supporting a test's conclusion. A Pass result must prove the right criterion under the right build and conditions.

### 13.1. Evidence for unit tests

Can include:

- Test ID and test report.
- Build/commit.
- Inputs: subtotal and zone.
- Expected fee.
- Actual fee.
- Assertion result.
- Fee policy or test data version.

### 13.2. Evidence for integration/API tests

In addition to the fields above, include:

- Request ID/correlation ID.
- Cart/order ID.
- Discount breakdown.
- Server-calculated subtotal.
- Address classification result.
- API response and error code.
- Required database records or audits.
- Dependency logs/traces if applicable.

### 13.3. Evidence must support the specific claim

Examples:

- A screenshot showing “Free shipping” does not prove the server calculated it correctly if the UI computes it locally.
- An API response with totalFee equal to 0 does not prove the subtotal was calculated after the voucher if there is no evidence of the discount breakdown.
- A passing calculator unit test does not prove the address service classifies zones accurately.

Choose observation points that match the clause being verified.

### 13.4. Sample evidence record

| Field | Example |
| --- | --- |
| Evidence ID | EV-FEE-014 |
| Requirement/AC | REQ-FEE-01 / AC-FEE-08 |
| Test case/run | TC-FEE-13 / RUN-CI-2208 |
| Build | B-310, commit a1b2c3d |
| Input | Pre-discount subtotal 510,000; voucher 20,000; zone STANDARD |
| Expected | Post-discount subtotal 490,000; fee 30,000 |
| Actual | Subtotal 490,000; fee 30,000 |
| Artifact | Test report, request/response, discount breakdown |
| Result | Pass |

The IDs and build in the example only illustrate how to record evidence.

## 14. Tracing requirements to tests and results

A traceability matrix helps identify which criteria have been tested and where gaps remain.

| Requirement/AC | Test case | Test level | Required evidence |
| --- | --- | --- | --- |
| AC-FEE-01 to 05 | TC-FEE-01 to 07 | Unit | Input, expected/actual, assertion |
| AC-FEE-06 | TC-FEE-08 to 10 | Unit/API | Error code, no quote |
| AC-FEE-07 | TC-FEE-11, 12 | Component/API integration | Zone lookup result and error |
| AC-FEE-08 | TC-FEE-13, 14 | Integration | Discount breakdown, server subtotal, fee |

### 14.1. States to distinguish

- Designed: test case has been designed.
- Reviewed: test has been reviewed.
- Ready: data and environment are ready.
- Not run: not yet executed.
- Passed: assertions succeeded.
- Failed: discrepancy detected.
- Blocked: cannot run due to external conditions.
- Inconclusive: insufficient evidence.
- Evidence verified: artifacts reviewed and support the criterion.

Do not equate “having a test case” with “having evidence”.

### 14.2. When requirements change

If the Product Owner changes the threshold from 500,000 to 600,000:

- Update the requirement version and ACs.
- Find all test cases using the old threshold.
- Update the decision table and boundary values.
- Mark old evidence as stale with respect to the new requirement.
- Run regression on the new build.

Do not just change a number in code and keep the old test report.

## 15. Practice exercise: weight-based fee variant

A new product requires:

> Orders weighing over 5 kg have a 10,000 VND surcharge. Orders from 500,000 VND get free base shipping. Remote areas still have a surcharge.

### 15.1. Tasks

1. List at least five ambiguities for the Product Owner to clarify.
2. Propose questions about weight calculation, units, the 5 kg threshold, and how surcharges combine.
3. Write acceptance criteria after assuming the answers are confirmed.
4. Create a decision table containing subtotal, zone, and weight conditions.
5. Identify equivalence classes and boundary values.
6. Write at least six test cases with expected results.
7. Identify the highest risk and the evidence to collect.

### 15.2. Suggested points to clarify

- Is weight the total item weight or packaged weight?
- Are kilograms rounded?
- Does exactly 5 kg incur the surcharge?
- Does the weight surcharge stack with the remote surcharge, or is only the higher one charged?
- Does free base shipping waive the weight surcharge?
- Is there a maximum weight limit?
- Is weight taken from catalog data or actual weighing?

### 15.3. Sample solution with approved assumptions

Suppose the rules are confirmed:

- Use total packaged weight, in grams.
- A 10,000 VND surcharge applies when weight is strictly greater than 5,000 grams.
- Exactly 5,000 grams incurs no surcharge.
- Weight surcharge and remote surcharge stack independently.
- Free base shipping does not waive either surcharge.

Boundaries:

- 4,999 g: no weight surcharge.
- 5,000 g: no weight surcharge.
- 5,001 g: 10,000 weight surcharge.

Sample extended decision table:

| Meets base-free threshold? | Remote? | Weight > 5,000 g? | Total fee |
| --- | --- | --- | ---: |
| No | No | No | 30,000 |
| No | Yes | No | 50,000 |
| No | No | Yes | 40,000 |
| No | Yes | Yes | 60,000 |
| Yes | No | No | 0 |
| Yes | Yes | No | 20,000 |
| Yes | No | Yes | 10,000 |
| Yes | Yes | Yes | 30,000 |

Sample tests:

- Subtotal 500,000, STANDARD, 5,000 g → 0.
- Subtotal 500,000, STANDARD, 5,001 g → 10,000.
- Subtotal 500,000, REMOTE, 5,001 g → 30,000.
- Subtotal 499,999, REMOTE, 4,999 g → 50,000.
- Subtotal 499,999, STANDARD, 5,001 g → 40,000.
- Negative or missing weight → reject per the agreed validation contract.

Expected results must be derived from approved rules. If the Product Owner has not confirmed how surcharges combine, the related expected results cannot be finalized.

## 16. Common mistakes

- **Guessing requirements:** turning personal interpretation into expected results.
- **Not asking about threshold values:** omitting the exact 500,000 case.
- **Not defining subtotal:** using pre-discount instead of post-discount subtotal.
- **Confusing base-free shipping with waiving all surcharges:** producing wrong results for remote areas.
- **Testing only one example:** failing to cover combinations of zone and threshold.
- **Not using a decision table:** missing a condition branch.
- **Picking only typical values:** skipping boundaries.
- **Using the production function as the oracle:** expected and actual may fail in the same way.
- **Not verifying the subtotal source:** allowing client tampering.
- **Testing only the UI:** failing to prove the server calculates and persists correctly.
- **Evidence missing build or input:** others cannot reproduce it.
- **Measuring coverage by test count:** hiding acceptance criteria without evidence.
- **Not updating tests when requirements change:** reusing stale evidence for a new version.
- **Not recording blocked status:** creating a false impression that testing happened.

## 17. Checklist for completing a requirement-to-test problem

### Clarifying requirements

- [ ] Recorded the verbatim original requirement.
- [ ] Listed ambiguous terms and conditions.
- [ ] Asked questions that can change expected results.
- [ ] Recorded decisions and who confirmed them.
- [ ] Marked open questions clearly.

### Designing criteria and data

- [ ] Acceptance criteria use Given/When/Then or an equivalent structure.
- [ ] Decision table covers all finalized condition combinations.
- [ ] Equivalence classes include valid and invalid classes.
- [ ] Boundary values are selected around thresholds.
- [ ] Test oracle is independent and sourced.

### Test cases and risk

- [ ] Test cases have preconditions, inputs, steps, and expected results.
- [ ] Test cases link to ACs/requirements.
- [ ] Risks are assessed by impact and likelihood.
- [ ] High-risk branches have appropriate boundary tests.
- [ ] Validation and dependency failure tests exist.

### Evidence and conclusion

- [ ] Evidence records build, environment, input, expected, and actual.
- [ ] Observation points match the claim.
- [ ] Traceable from requirement to test run and evidence.
- [ ] Pass, Fail, Blocked, and Inconclusive are distinguished.
- [ ] Old evidence is re-evaluated when requirements change.
- [ ] Gaps have an owner and next action.

## Conclusion

A simple fee calculation requirement only becomes reliably testable once terms, thresholds, calculation order, and exceptions are clarified. From confirmed business decisions, testers break down acceptance criteria, use decision tables to cover condition combinations, equivalence partitioning to select data classes, and boundary analysis to test rule transition points. The test oracle must be independent of the implementation; test cases must tie to specific requirements, risks, data, and evidence. A Pass result is meaningful only when the evidence matches the right build, right conditions, and supports the specific claim. This workflow applies to shipping fees, taxes, discounts, limits, commissions, and many other business rules: clarify first, model, select tests purposefully, and conclude from evidence.
