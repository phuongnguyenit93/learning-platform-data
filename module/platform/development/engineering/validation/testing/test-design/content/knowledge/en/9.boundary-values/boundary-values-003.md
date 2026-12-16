# Boundary Analysis with Two or Three Values Around Transition Points

Defects often concentrate where a condition flips from unsatisfied to satisfied, or from one handling rule to another. For example, minimum order quantity is 1, maximum file size is 10 MB, an account is allowed at most 5 wrong password attempts, or a voucher expires at a specific timestamp. Testing a value in the middle of the valid domain often misses comparison defects such as using greater-than instead of greater-than-or-equal, off-by-one errors, or mishandling the transition timestamp.

**Boundary Value Analysis (BVA)** targets values lying on and right next to boundaries between equivalence partitions. Two common selection approaches are **2-value BVA** and **3-value BVA**. Both target transition points, but differ in the number of positions taken around each boundary. 2-value BVA selects one value on each side of the boundary; 3-value BVA adds an adjacent value on the remaining side to test both directions close to the transition point.

Within the scope of **VALIDATION_TESTING_TEST_DESIGN**, choosing properly between two or three values balances coverage, cost, and risk. Designers must identify exact boundaries, the resolution of the data domain, inclusive or exclusive boundary rules, and expected results for each value. Boundary-adjacent values cannot be selected reliably if requirements have not clearly defined limits or units of measure.

## 1. What Are Transition Points and Boundary Values?

A **boundary (transition point)** is the location where behavior or validity changes between two data domains. A domain can be defined by a numeric range, string length, date/time, capacity, number of operations, or a business condition.

For example, if the system accepts integer quantities from 1 to 99:

- Values less than 1 belong to the invalid partition.
- Values from 1 to 99 belong to the valid partition.
- Values greater than 99 belong to the invalid partition.

The two transition points are the lower limit 1 and upper limit 99. Values of interest lie immediately below, at, and immediately above each limit.

~~~text
Invalid      | 1 (lower boundary) | 2 ... 98 (valid) | 99 (upper boundary) | Invalid
      0      |         1          |    2 ... 98      |         99          |   100
~~~

Boundary values do not have to be plain counts or numbers. Examples:

- Start date and end date of a validity period.
- Moments immediately before or right at login session expiration.
- Strings with a maximum length of 100 characters.
- Files with a maximum size of 10 MB.
- Accounts allowed 5 failed password attempts.
- Maximum number of line items in an order.
- Minimum subtotal required for free shipping.

What they share is a change in outcome at the boundary. BVA exploits this because defects commonly arise in comparisons, rounding, unit conversions, or state updates.

## 2. Distinguishing 2-Value and 3-Value BVA

The two techniques pick different numbers of values around each transition point.

### 2.1. 2-Value BVA

**2-value BVA** chooses two values on opposite sides of a transition point: one value on one side and one value on the other side. For an integer domain from 1 to 99, at the lower boundary the two values are 0 and 1; at the upper boundary the two values are 99 and 100.

| Transition point | Value on invalid side | Value on valid side |
|---|---:|---:|
| Lower boundary | 0 | 1 |
| Upper boundary | 100 | 99 |

When the boundary includes the limit value, one of the two values is the boundary value itself. If the boundary is exclusive, the threshold value lies on the invalid side and the nearest valid value lies on the other side. What matters is choosing one representative for each side according to the confirmed rule.

2-value BVA is useful when you need to check transition points with relatively few test cases, or when execution time is constrained yet both sides of the boundary still need verification.

### 2.2. 3-Value BVA

**3-value BVA** chooses three adjacent values around the transition point: one value immediately before the boundary, the value at the boundary, and one value immediately after the boundary. For the integer domain from 1 to 99:

| Transition point | Immediately below | At boundary | Immediately above |
|---|---:|---:|---:|
| Lower boundary | 0 | 1 | 2 |
| Upper boundary | 98 | 99 | 100 |

This selection tests both sides, the boundary value itself, and its nearest neighbors. It can detect off-by-one defects or defects where behavior at the boundary value is correct yet an adjacent interior value is mishandled.

### 2.3. Direct Comparison

| Criterion | 2-value BVA | 3-value BVA |
|---|---|---|
| Values per boundary | 2 | 3 |
| Selected positions | One on each side of the transition point | Immediately below, at boundary, immediately above |
| Primary goal | Verify two partitions on opposite sides of boundary | Verify the neighborhood around the boundary in greater detail |
| Tests required | Fewer | More |
| Defect detection power | Good for cross-boundary misclassification | Stronger for off-by-one and local near-boundary defects |
| When appropriate | Moderate risk, clear domains, cost savings needed | High risk, complex boundary logic, or past off-by-one defects |

For the same two transition points of the domain 1 to 99, 2-value BVA requires four unique values: 0, 1, 99, and 100. 3-value BVA requires six values: 0, 1, 2, 98, 99, and 100. These are input value counts; actual test case counts may differ if a test verifies multiple independent conditions or if multiple configurations exist.

## 3. Identifying Boundaries Before Choosing Values

Choosing two or three values is only meaningful once the transition point is accurately identified. First read the business rules, define the data domain, and clarify limit interpretation.

### 3.1. Identifying Lower and Upper Limits

For each data field, record:

- Where the valid domain starts and ends.
- Whether limits are inclusive or exclusive.
- Data type and unit of measurement.
- Minimum or maximum representable value.
- Whether dynamic limits exist depending on role, configuration, or current data.
- Behavior when values fall outside the domain.

For example, the requirement "each order has 1 to 99 items" is incomplete if it is unclear whether 99 is the quantity per line item or the total quantity across the entire order. These are two different boundaries and must be analyzed separately.

### 3.2. Distinguishing Inclusive and Exclusive Boundaries

The following two expressions have different outcomes at the threshold itself:

- Quantity **from 1 upward**: value 1 is valid.
- Quantity **greater than 1**: value 1 is invalid.

Similarly:

- Subtotal **not exceeding 500,000 VND**: 500,000 VND is accepted.
- Subtotal **less than 500,000 VND**: 500,000 VND is outside the accepted domain.

Pay attention to words like "at least", "minimum", "from ... upward", "greater than", "not exceeding", "under", "before", and "through". They determine which partition the boundary value belongs to. If wording is ambiguous, confirm before setting expected results.

### 3.3. Selecting the Smallest Meaningful Adjacent Unit

Adjacent values are not always plus or minus 1. They depend on the resolution of the data domain:

| Data type | Adjacent unit to consider |
|---|---|
| Integer quantity | 1 unit |
| Currency stored in whole VND | 1 VND |
| Currency with smaller sub-units | Smallest supported currency unit |
| String length | 1 character or 1 character unit per system rule |
| File size | Byte or smallest unit defined by contract |
| Date | 1 day |
| Timestamp | Supported precision, such as 1 second or 1 millisecond |
| Percentage | Smallest accepted decimal step |

Do not pick an arbitrary epsilon. For example, if currency is stored in whole VND, using 499,999, 500,000, and 500,001 VND is clear. If currency supports two decimal places, choose boundary-adjacent values using the smallest unit the system actually accepts and stores.

## 4. Process for Applying BVA

Use the following process to produce traceable test data and test cases.

### Step 1: Find Conditions with Boundaries

Look for rules with limits on numbers, lengths, time, capacity, rate, or range. Each condition may have one or two boundaries, and sometimes multiple boundaries across tiers.

### Step 2: Define the Valid Domain and Adjacent Partitions

Document the valid domain, invalid domains on both sides, and boundary inclusivity. If the domain is discontinuous or has multiple tiers, identify each transition point separately.

### Step 3: Determine Resolution

Pick the nearest representable and meaningful adjacent values in the data domain. For time or currency, determine precision before generating values.

### Step 4: Choose 2-Value or 3-Value BVA Level

Select based on risk and coverage goals. 2-value BVA may suffice to verify both sides of a boundary. 3-value BVA is suitable when you need to check the additional adjacent value on the opposite side, especially for comparison or calculation logic prone to off-by-one errors.

### Step 5: Define Expected Result for Each Value

Each value needs a concrete outcome: accepted, rejected, new state, error code, message, or side effect. Never write merely "at boundary" or "out of boundary."

### Step 6: Prepare Preconditions and Data

Ensure other conditions are held constant so the result reflects only the boundary under test. For example, when testing a subtotal threshold, account, voucher status, permissions, and expiration must all be valid.

### Step 7: Link to Requirements and Risk

Tag each test case with Requirement ID, Test Condition ID, and rationale for the coverage level. If a boundary involves money, permissions, or critical data, log the risk to explain why 3-value BVA or extra checks are needed.

## 5. Integer Example: Quantity from 1 to 99

Suppose the confirmed requirement states:

- Quantity per line item is an integer.
- Valid values are 1 to 99, inclusive on both limits.
- Quantities of 0, negative numbers, or greater than 99 must be rejected.

### 5.1. Value Set Under 2-Value BVA

| ID | Boundary tested | Data | Expected result |
|---|---|---:|---|
| TC-QTY-2V-01 | Lower boundary | 0 | Reject as below minimum limit |
| TC-QTY-2V-02 | Lower boundary | 1 | Accept |
| TC-QTY-2V-03 | Upper boundary | 99 | Accept |
| TC-QTY-2V-04 | Upper boundary | 100 | Reject as exceeding maximum limit |

This set verifies both sides of each transition point. It does not separately test 2 or 98, because the goal of 2-value selection is to test each side of a boundary with the minimum number of values.

### 5.2. Value Set Under 3-Value BVA

| ID | Boundary tested | Data | Expected result |
|---|---|---:|---|
| TC-QTY-3V-01 | Lower boundary | 0 | Reject |
| TC-QTY-3V-02 | Lower boundary | 1 | Accept |
| TC-QTY-3V-03 | Lower boundary | 2 | Accept |
| TC-QTY-3V-04 | Upper boundary | 98 | Accept |
| TC-QTY-3V-05 | Upper boundary | 99 | Accept |
| TC-QTY-3V-06 | Upper boundary | 100 | Reject |

The three-value set around each boundary reveals behavior on the outside, right at the limit, and immediately adjacent inside. If the system rejects 2 or 98 even though both are in the valid domain, the defect may lie in a comparison, normalization, or an undocumented secondary limit.

### 5.3. Assertions to Verify

For each case, beyond verifying accept or reject, you can check:

- Whether the stored value remains intact after normalization.
- Whether the line-item total is calculated from the exact quantity.
- Whether the error message attaches to the right field upon rejection.
- That no order is created or inventory reserved when quantity is invalid.
- That quantity is not truncated, cast, or auto-adjusted outside rules.

If the API accepts quantity as an integer, add separate tests for numeric strings, decimals, null, and overflow values. Those belong to data-type or representation-domain testing; they do not replace integer boundary values.

## 6. Monetary Threshold Example: Orders from 500,000 VND

Suppose the confirmed rule states: a voucher applies only when eligible item subtotal, after prior discounts and before shipping fee, reaches at least 500,000 VND. Money is stored in whole VND.

### 6.1. Two Values Around Threshold

| ID | Eligible item subtotal | Expected result |
|---|---:|---|
| TC-AMT-2V-01 | 499,999 VND | Reject |
| TC-AMT-2V-02 | 500,000 VND | Accept |

The two values lie on opposite sides of the transition point. If the condition is "from 500,000 VND", the exact threshold value must be accepted.

### 6.2. Three Values Around Threshold

| ID | Eligible item subtotal | Position | Expected result |
|---|---:|---|---|
| TC-AMT-3V-01 | 499,999 VND | Immediately below threshold | Reject |
| TC-AMT-3V-02 | 500,000 VND | Right at threshold | Accept |
| TC-AMT-3V-03 | 500,001 VND | Immediately above threshold | Accept |

This triplet is useful when there is a chance of error from rounding, type conversion, or discount calculation. If money has fractional parts, determine the smallest accepted unit and select corresponding values around the threshold.

### 6.3. Isolating the Condition Under Test

To ensure the outcome reflects only the monetary threshold:

- Use an account with an eligible tier.
- Ensure the voucher is ACTIVE and unexpired.
- Ensure the account has not already used the voucher.
- Keep products and cart valid.
- Hold shipping fee constant and exclude it from the threshold per rule.
- Fix currency configuration and rounding method.

If customer tier or voucher status changes simultaneously, a rejection result no longer tells you whether the monetary threshold was handled properly.

## 7. String Length and File Size Boundary Examples

BVA applies to non-integer data as long as ordering and adjacent values can be defined.

### 7.1. Display Name Length from 2 to 30 Characters

Suppose the system specifies display name length from 2 to 30 characters, inclusive on both limits.

| Boundary | 2-value BVA | 3-value BVA |
|---|---|---|
| Lower boundary | 1, 2 | 1, 2, 3 |
| Upper boundary | 30, 31 | 29, 30, 31 |

Expected result:

- Length 1 is rejected.
- Length 2 is accepted.
- Length 3 is accepted.
- Length 29 is accepted.
- Length 30 is accepted.
- Length 31 is rejected.

Clarify whether "character" is counted by bytes, code points, grapheme clusters, or an application-specific rule. A single emoji can occupy multiple bytes or code units. If the specification says 30 visible characters, testing only simple ASCII strings is insufficient to verify Unicode counting.

### 7.2. Maximum File Size 10 MB

If the system limits files to 10 MB, determine whether MB is 1,000,000 bytes or 1,048,576 bytes. Do not use MB and MiB interchangeably when the contract requires precision.

If the limit is 10,000,000 bytes, three-point values around the boundary can be:

- 9,999,999 bytes: accept.
- 10,000,000 bytes: accept if the limit is inclusive.
- 10,000,001 bytes: reject.

Also verify which layer enforces the limit: browser, API gateway, application, or storage service. If the gateway rejects before the request reaches the application, the test must explicitly note which component is being tested.

## 8. Time and Expiration Boundary Examples

Time is often tricky to test because of precision, timezones, and asynchronous jobs. Before choosing values, determine the reference timestamp and how the system compares.

Suppose a voucher is valid through time T and the system uses one-second precision. You can choose:

| Case | Test timestamp | Result per illustrative rule |
|---|---|---|
| Before boundary | T minus 1 second | Valid |
| At boundary | T | Valid if "through T" includes T |
| After boundary | T plus 1 second | Expired |

If the requirement only says "expires on 31/12" without specifying timezone or end-of-day time, you cannot finalize those results yet. Ask which timezone governs the date and whether expiration occurs at start or end of day.

For a login session lasting 30 minutes from creation, test before, at, and after the mark. Clarify whether timeout is greater-than or greater-than-or-equal to the allowed duration, which clock is used, and how requests started before the mark but finishing after it are handled.

## 9. Multiple Boundaries and Interactions Between Conditions

A test case can involve multiple fields with their own boundaries. Changing all fields at once makes it hard to pinpoint the cause when an outcome is wrong. Start by testing each boundary individually, then design combinations based on risk.

### 9.1. Testing Each Field Independently

For example, account creation requires:

- Valid age from 18 to 65.
- Display name from 2 to 30 characters.
- Password from 12 to 64 characters.

First, hold the other fields at representative valid values and test each boundary:

| Field | Lower boundary 3-value | Upper boundary 3-value |
|---|---|---|
| Age | 17, 18, 19 | 64, 65, 66 |
| Name length | 1, 2, 3 | 29, 30, 31 |
| Password length | 11, 12, 13 | 63, 64, 65 |

This isolates defects per field. Afterward, test important combinations—such as age exactly 18 and password exactly 12 characters—if there is a relevant business reason or risk.

### 9.2. Boundary Combinations

Some defects appear only when multiple fields are simultaneously at boundaries. Examples:

- Quantity at maximum and product price at a high value.
- Start date and end date both hitting limits.
- File size right near the limit and filename also at maximum length.
- Two requests concurrently ordering the last remaining inventory unit.
- Total amount hitting a threshold after multiple rounding rules apply.

You do not need to try every combination of all boundaries. Select combinations based on relationships between fields, calculation complexity, defect history, and impact. Combine BVA with decision tables or pairwise testing when the number of conditions is large.

### 9.3. Avoid Confusing BVA with Exhaustive Domain Testing

BVA selects only a few representative values around boundaries. It does not prove every interior value is handled properly. If the valid domain is 1 to 1,000,000, testing 0, 1, 2, 999,999, 1,000,000, and 1,000,001 does not cover all values in between.

For large domains, combine equivalence partitioning to pick interior representatives with BVA to focus on boundaries. For logic with complex calculations or transforming data, consider adding property-based testing or seeded randomized testing to widen defect-detection capability.

## 10. Choosing 2-Value or 3-Value BVA by Risk

No single BVA level fits every case. The choice depends on defect impact, likelihood of boundary errors, and execution cost.

| Situation | Recommended level | Rationale |
|---|---|---|
| Simple quantity input, low risk | 2-value may suffice | Need to verify both sides of limit at low cost |
| Fee or discount calculation | 3-value is usually suitable | Off-by-one can alter monetary amounts |
| Transaction limits or auth retry counts | 3-value is usually suitable | Off-by-boundary errors can cause loss or enable abuse |
| Large file data with high upload cost | Risk-based, may start with 2-value | Reduces file creation/transfer cost while testing rejection point |
| Deadline or expiration logic | 3-value is usually suitable | Need to verify before, at, and after transition time |
| Boundary with production defect history | 3-value and expanded regression | Evidence of risk in the neighborhood |

3-value BVA does not automatically replace all other testing. If defects can arise from combined conditions, test combinations. If dependencies behave unstably, test timeouts and states. If data has multiple partitions, use equivalence partitioning.

### 10.1. Weighing Cost Against Defect-Detection Value

When choosing, consider:

- Number of boundaries to test.
- Number of configurations or roles that alter boundaries.
- Cost of generating boundary-adjacent data.
- Execution time and parallelizability.
- Impact if a boundary is mishandled.
- Defect history in the neighborhood.
- Observability and reproducibility of defects.

If test cases run through the UI and require heavy setup, increasing from two to three values at every boundary can enlarge the suite significantly. Prioritize 3-value BVA for high-risk boundaries and use 2-value BVA for simpler ones, provided criteria are documented.

## 11. Writing Test Cases from Boundary Values

A boundary test case needs enough information for others to reproduce the exact value and conclusion.

### 11.1. Required Fields

- Test Case ID and objective.
- Requirement ID or Test Condition ID.
- Boundary under test and inclusive/exclusive rule.
- Preconditions and background data.
- Exact input value with unit.
- Execution steps.
- Expected result.
- State and side effects to verify.
- Evidence or observation source.
- Priority and rationale if needed.

### 11.2. Test Case Example for a Monetary Threshold

Suppose a voucher applies when eligible item subtotal is 500,000 VND or more.

| ID | Subtotal | Technique | Action | Expected result |
|---|---:|---|---|---|
| TC-VCH-BND-01 | 499,999 | 2-value / 3-value | Apply voucher | Reject as below threshold |
| TC-VCH-BND-02 | 500,000 | 2-value / 3-value | Apply voucher | Accept |
| TC-VCH-BND-03 | 500,001 | 3-value | Apply voucher | Accept |

Preconditions for all three cases must be identical: eligible account tier, ACTIVE voucher, unexpired, unused, and valid items. Shipping fees and amounts outside the threshold basis must be fixed or excluded from data.

Outcomes should verify both voucher acceptance and the exact discount amount. If rejected, verify no voucher-usage record is created and the total does not change unexpectedly.

### 11.3. Documenting Coverage Criteria

In the test plan or report, explicitly record:

- Identified lower and upper boundaries.
- Whether 2-value or 3-value BVA was used.
- Values executed.
- Any untested boundaries and why.
- Whether boundary combinations or extra risks need coverage.

Do not simply write "BVA coverage: 100%" without stating the criteria. A good report states how many values were tested per boundary and whether the suite follows 2-value or 3-value depth.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Failing to confirm whether boundary includes limit | Expected result at boundary may be wrong | Clarify wording and comparison rule |
| Picking arbitrary adjacent values | Test is not actually near transition point | Use smallest meaningful resolution |
| Confusing 2-value with any two arbitrary values | May miss one side of the boundary | Select one value on each side of the transition point |
| Using 2-value but omitting boundary value when inclusive | Fails to verify the limit value itself | Place the boundary value on its appropriate side |
| Using 3-value without checking both sides | Defeats the purpose of 3-value BVA | Select immediately below, at boundary, and immediately above |
| Using decimals incompatible with precision | Test cannot reproduce realistic data | Determine smallest unit and rounding rules |
| Changing multiple fields simultaneously | Hard to isolate root cause of defect | Isolate each boundary before testing combinations |
| Assuming BVA covers the entire domain | Overestimates coverage | Combine equivalence partitioning and fitting techniques |
| Failing to verify state and side effects | Misses invalid mutations despite correct response | Check persisted data, state, and related events |

## 13. BVA Application Checklist

**Identify boundaries**
- Are the valid domain and adjacent partitions on both sides identified?
- Is the boundary inclusive or exclusive of the limit value?
- Are data units and resolution clear?
- Are there dynamic boundaries depending on config, role, or state?

**Select values**
- Does 2-value BVA pick one value on each side of the transition point?
- Does 3-value BVA pick immediately below, at boundary, and immediately above?
- Are adjacent values representable and meaningful in the system?
- Are overlapping values between boundaries handled sensibly?

**Expected result**
- Does each value have a specific expected result?
- Are error codes, messages, and persisted values verified where needed?
- Are state and side effects checked?
- Are other conditions held fixed to isolate the boundary?

**Risk and traceability**
- Is the 2-value or 3-value level justified by risk?
- Are boundaries linked to requirements and test conditions?
- Have important boundary combinations been considered?
- Does the report state coverage criteria and suite limitations?

## 14. Conclusion

Both 2-value and 3-value BVA examine the neighborhood around transition points between data partitions. 2-value BVA picks one value on each side of a boundary, making it suitable for verifying transition points with a compact set of cases. 3-value BVA picks values immediately below, at, and immediately above the boundary, yielding stronger evidence of behavior on both adjacent sides.

To apply them properly, pinpoint exact limits, inclusive or exclusive rules, the smallest meaningful unit, and expected results. Choose testing depth based on defect impact and boundary error likelihood, and combine with equivalence partitioning and combinatorial testing as needed. When every value links to requirements, data, expected results, and evidence, the test suite targets error-prone areas with clear coverage.
