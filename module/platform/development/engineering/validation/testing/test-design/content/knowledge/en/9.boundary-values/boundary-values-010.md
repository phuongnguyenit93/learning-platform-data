# Combining Boundary Values with Partitioning to Reduce Duplicate Tests

## Objectives and Scope

Equivalence partitioning and boundary value analysis are two black-box test design techniques commonly used together. Equivalence partitioning divides the input domain into groups expected to behave identically; boundary value analysis focuses on points right along the borders between those groups. Combining both techniques helps select a well-targeted dataset that exercises important partitions and cuts redundant cases without sacrificing meaningful coverage.

Within **VALIDATION_TESTING_TEST_DESIGN**, the goal is turning requirements and business rules into test cases with clear inputs, expected results, and traceability. Therefore, reducing duplicate tests must rely on behavior and risk under test, not merely on row counts of data. Two test cases with identical input values may still be necessary if they test different roles, states, processing flows, or effects. Conversely, multiple test cases with different data that test the same partition, rule, and outcome can be merged or replaced with better representatives.

After this lesson, learners will be able to:

- Distinguish the objective and scope of equivalence partitioning versus boundary value analysis.
- Identify valid, invalid, and boundary partitions from conditional requirements or value domains.
- Select representative values and near-boundary points without missing important partitions.
- Combine boundary testing with equivalence partitions to eliminate redundant data.
- Distinguish true duplicate tests from tests sharing data yet serving different objectives.
- Handle boundaries for numbers, strings, dates/times, collections, and multi-dimensional parameters.
- Curb combinatorial explosion by selecting based on rules, interactions, and risk.
- Build coverage matrices explaining why each test case is retained.
- Link data, expected results, and test cases to source requirements or rules.

## 1. Two Complementary Techniques

### 1.1. Equivalence Partitioning

Equivalence Partitioning (EP) divides an input domain into partitions such that values within the same partition are expected to be processed identically for the rule under test.

For example, a rule allows ages from 18 to 60, inclusive on both ends:

- Invalid low partition: age less than 18.
- Valid partition: age from 18 to 60.
- Invalid high partition: age greater than 60.

Examining this rule alone, testing one representative value in each partition indicates how the system handles that partition. However, a value in the middle of the valid partition will not expose comparison errors at thresholds 18 or 60.

### 1.2. Boundary Value Analysis

Boundary Value Analysis (BVA) selects data at and near boundaries of valid or invalid partitions. Defects often appear in conditions like greater-than instead of greater-than-or-equal, wrong units, rounding, length truncation, or mishandling endpoints.

For the age domain 18 to 60, points near the two boundaries can include:

- Around lower boundary: 17, 18, 19.
- Around upper boundary: 59, 60, 61.

These values check outside, right at, and inside the boundaries. If the system uses integer ages, adjacent values are 17/18/19 and 59/60/61. If input is decimal or a birthdate, determine the smallest step unit and age calculation method before choosing data.

### 1.3. Why Combine Them?

EP answers: "Which behavioral partitions need representation?"

BVA answers: "Where are defects most likely along boundaries between partitions?"

Used alone:

- EP alone may pick a mid-partition value and miss defects at thresholds.
- BVA alone may concentrate on borders while missing interior partitions, special values, or branches unrelated to boundaries.

When combined, a team selects a test set that both represents partitions and checks near-boundary points. A value chosen for one purpose can simultaneously satisfy another; there is no need to add extra test cases merely to repeat the same value and test check.

## 2. Identifying Input Domains and Equivalence Partitions

Boundaries cannot be selected properly without understanding the data domain and applicable rules.

### 2.1. Starting from Testable Requirements

Example requirement:

"Users may register if age is 18 to 60. The age field is an integer representing completed years."

We can extract:

- Data type: integer.
- Minimum valid value: 18.
- Maximum valid value: 60.
- Both endpoints inclusive.
- Values below 18 invalid.
- Values above 60 invalid.
- Strings, decimals, null, and missing fields need separate rules.

If a requirement merely states "adult users" without specifying a minimum age, the team has no basis to pick threshold 18. Clarify with the business owner or authoritative rule source. Do not invent a boundary and treat it as an expected result.

### 2.2. Splitting Domains by Rule

A single input can be governed by multiple simultaneous conditions. For instance, an order amount may need to:

- Be a non-negative integer.
- Not exceed the system limit.
- Meet a minimum threshold for a promotion.
- Use a supported currency.

Do not lump everything into one "valid amount" partition. Each condition can generate its own partitions and boundaries.

Example:

| Rule | Low partition | Valid partition | High / other partition |
|---|---|---|---|
| Non-negative amount | Negative | 0 and above | No high boundary under this rule |
| Processing limit | Below 0 | 0 to limit | Exceeds limit |
| Free-shipping threshold | Below 500,000 | From 500,000 | No high partition if no upper limit |
| Data type | Wrong type / format | Integer | Decimal if unsupported |

A value can be valid under one rule yet invalid under another. For example, 600,000 VND meets the free-shipping threshold yet remains invalid if it exceeds the system's maximum order limit.

### 2.3. Valid and Invalid Partitions

For each field, identify both valid and invalid partitions. Do not test only accepted data.

Example of a product quantity field with limit 1 to 99:

| Class ID | Partition | Value domain | Expected behavior |
|---|---|---|---|
| EQ-QTY-01 | Invalid low | Integers less than 1 | Reject |
| EQ-QTY-02 | Valid | Integers from 1 to 99 | Accept |
| EQ-QTY-03 | Invalid high | Integers greater than 99 | Reject |
| EQ-QTY-04 | Wrong type | String, boolean, object | Reject per data-type contract |
| EQ-QTY-05 | Non-integer | Decimal number | Reject or handle per confirmed rule |
| EQ-QTY-06 | No value | Missing or null | Per required/nullable rules |

Partitions EQ-QTY-04 through EQ-QTY-06 are not arithmetic boundaries of domain 1–99. They are distinct partitions for type and data presence. Separating them prevents confusing data-type errors with limit-exceeded errors.

## 3. Identifying Boundaries and Selecting Test Points

### 3.1. Inclusive and Exclusive Boundaries

First, determine the rule's operator:

- From 1 to 99: both boundaries inclusive.
- Greater than 1 and less than 99: both boundaries exclusive.
- At least 1: lower boundary inclusive, not necessarily an upper boundary.
- Less than 100: 100 is the first invalid value if the domain is integers.

Distinctions among "from", "above", "not exceeding", and "less than" must appear accurately in expected results.

### 3.2. Three Points Around a Boundary

For an integer domain with boundary at B, the standard selection is:

| Position | Value | Purpose |
|---|---:|---|
| Immediately below | B - 1 | Test outer side of boundary |
| At boundary | B | Test inclusive or exclusive condition |
| Immediately above | B + 1 | Test inner side of boundary |

This is three-point selection around a boundary for integers. For real numbers, use the smallest supported precision, such as B - 0.01, B, B + 0.01 if field unit and precision permit. For dates, use day before, exact day, and day after. For string lengths, use character count immediately below, equal to, and immediately above the limit.

### 3.3. Two Points Around a Boundary

A 2-value BVA strategy typically selects the value right at the boundary and the adjacent value on the opposite side. This selection focuses on verifying the system transitions from one partition to another. Clearly record which boundary and which sides are tested so others understand how tests were chosen.

For instance, with valid domain 18 to 60 inclusive on both ends, a two-point set at each boundary could be:

- Lower boundary: 17 and 18.
- Upper boundary: 60 and 61.

This set tests right at the boundary and immediately outside the valid domain. It does not directly test adjacent interior values. When both sides and the boundary point need testing, use the three-point strategy with 17, 18, 19 at the lower boundary and 59, 60, 61 at the upper boundary.

Never claim a set containing only valid values covers both sides of a boundary if requirements call for verifying rejection behavior.

### 3.4. Strong BVA and Negative Boundary Testing

With multiple inputs, you can choose:

- **Simple BVA:** vary one variable at a boundary while holding other variables at nominal values.
- **Robust BVA:** include out-of-domain values at each boundary to verify invalid-data handling.
- **Worst-case BVA:** combine multiple variables simultaneously at boundary values.
- **Risk-based BVA:** select a subset of boundary combinations based on impact and interaction likelihood.

Terminology and point counts may vary across literature or methods. What matters is recording coverage criteria: which boundaries, sides, and combinations are tested.

## 4. Combining EP and BVA into a Compact Test Set

A sound workflow does not build two independent datasets and merge them afterward. Instead, identify partitions first, mark partition boundaries, and then choose a unified value set.

### 4.1. Data Selection Workflow

1. Identify the field or business condition to test.
2. Determine data type, value domain, and validity rules.
3. Partition the domain into equivalence classes by behavior.
4. Mark lower boundaries, upper boundaries, and boundaries between partitions.
5. Select representative values for any unrepresented partition.
6. Select values immediately below, at, and immediately above important boundaries.
7. Merge duplicate values.
8. Verify every partition and every boundary is covered at least once.
9. Add condition combinations where interactions or risk exist.
10. Document reasons for retaining or dropping each test case.

### 4.2. Example: Age from 18 to 60

Requirement: integer age from 18 to 60, inclusive on both boundaries.

Equivalence partitions:

| Partition | Domain | Possible interior representative |
|---|---|---:|
| Invalid low | Age less than 18 | 10 |
| Valid | 18 to 60 | 35 |
| Invalid high | Age greater than 60 | 70 |

BVA points:

| Boundary | Points |
|---|---|
| 18 | 17, 18, 19 |
| 60 | 59, 60, 61 |

Simply concatenating the lists yields nine values: 10, 17, 18, 19, 35, 59, 60, 61, 70. However, some values already cover the same partition:

- 17 already represents the invalid low partition.
- 19 and 59 lie inside the valid partition.
- 61 already represents the invalid high partition.
- 18 and 60 are the two inclusive boundaries.

The compact set can be 17, 18, 19, 35, 59, 60, 61. If the objective is purely EP combined with 3-point BVA at both boundaries, 35 can be dropped because the valid partition is already represented by 19 and 59. If you need to test a non-boundary interior value, or if another rule applies mid-domain, keep 35.

Minimal set size is not an absolute goal. The goal is avoiding redundant objectives while preserving partitions, boundaries, and risks requiring testing.

### 4.3. Coverage Matrix

You can document which value covers which partition and boundary:

| Test data | Equivalence partition | Boundary covered | Expected result |
|---:|---|---|---|
| 17 | Invalid low | Immediately below 18 | Reject |
| 18 | Valid | At lower boundary | Accept |
| 19 | Valid | Immediately above 18 | Accept |
| 59 | Valid | Immediately below 60 | Accept |
| 60 | Valid | At upper boundary | Accept |
| 61 | Invalid high | Immediately above 60 | Reject |

The table shows six values covering all three partitions and both boundaries under the three-point strategy. There is no need to add a test with age 10 just to represent the invalid low partition unless another rule distinguishes age 10 from 17.

## 5. Identifying Duplicate Tests vs. Distinct-Value Tests

Reducing duplicate tests does not mean deleting every test with the same input or expected result. Compare the test objective and evidence each test provides.

### 5.1. When Can Two Tests Be Considered Duplicates?

Two tests are likely duplicates if they share the same:

- Requirement or business rule.
- Data field and operation.
- Equivalence partition or boundary position.
- Initial state and dependent conditions.
- Behavior to observe.
- Expected result and oracle.
- Test layer and impact scope.

Example:

- TC-AGE-001 enters age 17 and verifies rejection.
- TC-AGE-009 enters age 16 and verifies the exact same under-18 rejection rule, with no difference in type, other limit, or impact.

If both merely represent the under-18 partition, one value can serve as representative. If 16 has distinct meaning under another rule or previously caused a defect, keep it with that objective explicitly documented.

### 5.2. When Same Data Does Not Mean Duplicate Tests

Tests with identical input values can still check different behaviors:

- Same age 18, yet one test creates an account while another updates a profile.
- Same amount 500,000 VND, yet one checks promotion eligibility while another checks tax calculation.
- Same empty string, yet one runs through UI while another calls the API directly to check serialization differences.
- Same payload, yet users have different roles.
- Same boundary, yet one checks API response while another checks persisted data and audit events.

Never delete a test solely because input data repeats. Examine objective, code path, and observed attributes.

### 5.3. Using a "Coverage Signature" to Spot Duplicates

A practical method is briefly describing each test with a coverage signature:

~~~text
Requirement: REQ-AGE-01
Condition: age >= 18 AND age <= 60
Partition: invalid-low
Boundary: 18, below
Operation: create-account
Oracle: eligibility-rule-v3
Observation: API response + persisted account
~~~

Two tests with nearly identical signatures are candidates for duplicate review. If operation, oracle, state, or observation differs, they may be testing different aspects.

Coverage signatures do not replace test case content; they aid reviewing and analyzing test suites.

## 6. Avoiding Combinatorial Explosion with Multiple Inputs

When a feature has multiple fields, each field can have its own partitions and boundaries. Combining all values causes test counts to grow as the product of choices across dimensions.

For instance, with three inputs:

- Age: 7 values around two boundaries.
- Amount: 7 values around two boundaries.
- Quantity: 5 values around two boundaries.

Testing all combinations yields 7 × 7 × 5 = 245 tests. Many combinations add no new information if conditions are independent and have no interaction rules.

### 6.1. Varying One Variable at a Time

For independent conditions, hold remaining variables at nominal values and vary one variable across its partitions and boundaries.

Example:

| Test | Age | Amount | Quantity | Objective |
|---|---:|---:|---:|---|
| T1 | 35 | 800,000 | 2 | Nominal baseline set |
| T2 | 17 | 800,000 | 2 | Lower boundary of age |
| T3 | 18 | 800,000 | 2 | At lower boundary of age |
| T4 | 61 | 800,000 | 2 | Upper boundary of age |
| T5 | 35 | 499,999 | 2 | Immediately below amount threshold |
| T6 | 35 | 500,000 | 2 | At amount threshold |
| T7 | 35 | 800,000 | 0 | Lower boundary of quantity |
| T8 | 35 | 800,000 | 1 | Valid boundary of quantity |

This identifies which variable caused an outcome. However, it does not test interactions among age, amount, and quantity.

### 6.2. Using Decision Tables for Meaningful Interactions

If a rule depends on multiple conditions simultaneously, decision tables help identify combinations to retain.

For example, a promotion applies only when:

- Account meets age requirement.
- Order meets amount threshold.
- Item quantity does not exceed limit.

You do not need to test every combination around every boundary if the rule has only a few decision branches. Retain at least combinations demonstrating:

- All conditions satisfied.
- Each key condition failing individually.
- Cases where multiple conditions fail together if error precedence or aggregate behavior matters.
- Identified high-risk combinations.

### 6.3. Pairwise and Combinatorial Techniques

Pairwise testing reduces test counts when you need to check interactions across parameter pairs. However, pairwise does not guarantee coverage of all boundary combinations or defects depending on three or more conditions.

Use pairwise as a combination selector after mandatory boundaries are identified. Do not let combinatorial tools prune cases required by business rules or defect history.

### 6.4. Combining Multiple Boundaries in One Test

A test can place two variables at boundaries simultaneously if the goal is checking interactions or corner states—for example, an order with maximum quantity and an order value right at a threshold. However, if the test fails, pinpointing which condition broke is hard unless the oracle separates them clearly.

How to choose:

- Single-variable tests to isolate defects at each boundary.
- Combined tests for key interactions.
- Separate expected results for each important attribute.
- Observable state and data to pinpoint root cause.

## 7. Applying to Different Data Types

Boundary values are not only for integers. Each data type has its own way of determining boundaries.

### 7.1. Integers and Real Numbers

For a domain from MIN to MAX:

- Test MIN - step, MIN, MIN + step.
- Test MAX - step, MAX, MAX + step.
- Choose step per supported precision and unit.

Example of monetary amounts accepting only whole VND:

| Value | Meaning |
|---:|---|
| -1 | Immediately below lower boundary 0 |
| 0 | At lower boundary |
| 1 | Immediately above lower boundary |
| 499,999 | Immediately below threshold 500,000 |
| 500,000 | At threshold |
| 500,001 | Immediately above threshold |

If the field allows decimals, define scale and rounding rules. For floating-point numbers, do not default to step size 1; use the precision actually supported by UI and API.

### 7.2. String Length

If names may be 1 to 50 characters after normalization:

- 0 content characters.
- 1 character.
- 2 characters.
- 49 characters.
- 50 characters.
- 51 characters.

Clarify whether "character" is measured by bytes, code points, UTF-16 code units, or grapheme clusters. An emoji may span multiple code points or code units while users perceive one character. Tests should include Unicode data if limits apply to multilingual content.

If strings are trimmed before length checking, pick data whose raw length and post-trim length differ to verify processing order.

### 7.3. Dates and Times

For a validity period from start date to end date, test:

- Immediately before start instant.
- Right at start instant.
- Immediately after start instant.
- Immediately before end instant.
- Right at end instant.
- Immediately after end instant.

If the rule uses timestamps, determine timezone, precision, and endpoint inclusivity. For "until end of day" deadlines, outcomes depend on timezone and how end-of-day is defined. Do not test only calendar dates if actual logic compares timestamps.

### 7.4. Collections, Lists, and Pagination

For example, an API accepts a list of at most 100 items:

- Empty list.
- 1 item.
- 2 items.
- 99 items.
- 100 items.
- 101 items.

Beyond count, check duplicate items, null items, wrong-type items, and ordering if significant to the contract.

For pagination, boundaries can include:

- Minimum page size.
- Default page size when omitted.
- Maximum page size.
- Page size exceeding maximum.
- Offset equal to 0.
- Offset at final position.
- Offset beyond total records.
- Empty page after underlying data changes.

### 7.5. Files and Upload Sizes

If the system caps files at 10 MB, clarify whether the unit is 10,000,000 bytes or 10 MiB (10,485,760 bytes), and whether the limit applies before or after decompression.

Points to select:

- 1 byte below limit.
- Exact limit.
- 1 byte above limit.
- Empty file if supported.
- File whose declared size differs from actual size.
- Compressed file whose decompressed size exceeds limit if such a rule exists.

Do not write an ambiguous "10 MB" in test data before the unit is established.

## 8. Comprehensive Example: Free-Shipping Threshold

Suppose the illustrative rule states:

- Urban shipping fee is 30,000 VND.
- Suburban shipping fee is 45,000 VND.
- Orders with item subtotal from 500,000 VND upward get free shipping.
- Gold members get free shipping at any subtotal.
- Subtotal values are non-negative integers.

These rules are purely illustrative for this lesson. Real projects must take thresholds and policies from approved requirements.

### 8.1. Partitioning Inputs

For item subtotal:

| Class ID | Partition | Domain |
|---|---|---|
| EP-AMT-01 | Invalid low | Less than 0 |
| EP-AMT-02 | Valid below threshold | 0 to 499,999 |
| EP-AMT-03 | Valid meeting threshold | 500,000 and above |
| EP-AMT-04 | Wrong type | String, boolean, or decimal if unsupported |

For area:

- Urban.
- Suburban.
- Unsupported or missing area code if required by contract.

For membership:

- Standard.
- Gold.
- Unrecognized tier.

### 8.2. Selecting Amount Boundaries

Business boundaries lie at 0 and 500,000 VND. Suppose the system has an upper limit of 10,000,000 VND:

| Test data | Objective | Expected result |
|---:|---|---|
| -1 | Below lower boundary | Reject |
| 0 | At lower boundary | Valid; apply fee by area if not Gold |
| 1 | Immediately above lower boundary | Valid; apply fee by area if not Gold |
| 499,999 | Immediately below free-shipping threshold | Charge fee by area |
| 500,000 | At free-shipping threshold | Free |
| 500,001 | Immediately above free-shipping threshold | Free |
| 9,999,999 | Immediately below upper limit | Valid and free |
| 10,000,000 | At upper limit | Valid and free |
| 10,000,001 | Immediately above upper limit | Reject |

### 8.3. Eliminating Redundant Representatives

If the test objective is distinguishing urban and suburban fees, there is no need to repeat all nine amount values for both areas if the area rule is independent of the threshold. You can pick:

- One nominal below-threshold test for urban.
- One nominal below-threshold test for suburban.
- Threshold-adjacent points 499,999, 500,000, and 500,001 to verify fee change.
- One Gold test below threshold to verify tier-based free shipping.
- One combined Gold + threshold test if priority rules or simultaneous effects need checking.

Example compact test set:

| Test ID | Membership | Area | Subtotal | Expected fee | Coverage objective |
|---|---|---|---:|---:|---|
| TC-SHIP-001 | Standard | Urban | 300,000 | 30,000 | Below-threshold partition, urban fee |
| TC-SHIP-002 | Standard | Suburban | 300,000 | 45,000 | Below-threshold partition, suburban fee |
| TC-SHIP-003 | Standard | Urban | 499,999 | 30,000 | Immediately below threshold |
| TC-SHIP-004 | Standard | Urban | 500,000 | 0 | At threshold |
| TC-SHIP-005 | Standard | Urban | 500,001 | 0 | Immediately above threshold |
| TC-SHIP-006 | Gold | Suburban | 300,000 | 0 | Gold partition below threshold |
| TC-SHIP-007 | Standard | Urban | -1 | Reject | Lower boundary of amount domain |
| TC-SHIP-008 | Standard | Urban | 10,000,001 | Reject | Upper boundary of supported domain |
| TC-SHIP-009 | Standard | Urban | 0 | 30,000 | At lower boundary of amount domain |
| TC-SHIP-010 | Standard | Urban | 1 | 30,000 | Immediately above lower boundary of amount domain |
| TC-SHIP-011 | Standard | Urban | 9,999,999 | 0 | Immediately below upper limit |
| TC-SHIP-012 | Standard | Urban | 10,000,000 | 0 | At upper limit |

TC-SHIP-001 and TC-SHIP-003 both yield a 30,000 VND fee, yet are not necessarily redundant: one represents the below-threshold partition while the other checks immediately below the boundary. If only one partition representative is needed and a boundary is already covered elsewhere, pruning can be considered. Decisions must rest on a coverage matrix, not merely on comparing expected fees.

### 8.4. Adding Combinations When Interactions Exist

If policy adds a condition "Gold receives free shipping only for urban orders", the combination of membership and area alters the result. In that case, keep Gold tests in both urban and suburban areas. If conditions vary around the threshold, add near-threshold cases for relevant combinations.

Takeaway: before removing a duplicate test, check whether another condition alters the rule or execution path.

## 9. Coverage Matrix to Prove No Gaps Remain

A compact test set needs evidence that key partitions and boundaries remain covered.

### 9.1. Partition and Boundary Matrix

| Partition / boundary | Covering test cases | Status |
|---|---|---|
| Negative amount | TC-SHIP-007 | Covered |
| Amount 0 | TC-SHIP-009 | Covered |
| Immediately above lower boundary 0 | TC-SHIP-010 | Covered |
| Below threshold | TC-SHIP-001, TC-SHIP-002 | Covered |
| Immediately below 500,000 | TC-SHIP-003 | Covered |
| Exact 500,000 | TC-SHIP-004 | Covered |
| Immediately above 500,000 | TC-SHIP-005 | Covered |
| Gold tier | TC-SHIP-006 | Covered |
| Urban | TC-SHIP-001 | Covered |
| Suburban | TC-SHIP-002, TC-SHIP-006 | Covered |
| Immediately below upper limit | TC-SHIP-011 | Covered |
| At upper limit | TC-SHIP-012 | Covered |
| Above upper limit | TC-SHIP-008 | Covered |

If a partition has multiple test cases, note why they differ. If a partition has no tests, document why testing is unnecessary or pending decision.

### 9.2. Test-to-Objective Matrix

A single test case can cover multiple objectives. For instance, TC-SHIP-004 tests:

- Valid amount partition.
- Free-shipping threshold boundary at exact 500,000.
- Free-shipping rule.
- Fee outcome equal to 0.

This leverages one test case across multiple objectives without hurting diagnostic clarity.

However, do not pack too many conditions into one test if a single failure renders the whole outcome ambiguous. An easily diagnosable test typically has distinct expected results per important attribute.

## 10. Rules for Controlled Duplicate Reduction

Use these guidelines when reviewing an existing test list.

### 10.1. Keep One Representative per Partition When Behavior Is Uniform

If multiple values inside a partition yield the same outcome with no special risk, keep one good representative. For example, if all integers below 18 are rejected identically, you can select 17 to represent the partition while also serving as immediately below the boundary.

### 10.2. Keep Meaningful Boundary Points Separate

Do not remove 18 or 60 in the age example merely because another valid value already exists. Exact boundary points verify inclusive vs. exclusive operators. Values 19 or 59 cannot replace that objective.

### 10.3. Merge Tests Only When Objectives and Evidence Match

If two tests differ solely by a value inside the same partition, with identical conditions and expected results, pick one representative value. If they differ in role, endpoint, state, layer, or side effects to inspect, keep them separate or split objectives clearly.

### 10.4. Do Not Merge Distinct Partitions Just Because Outcomes Match

For example, age -1 and age 100 are both rejected, yet belong to two different partitions on opposite sides of the valid domain. Keep at least one representative on each side because comparison defects at the two boundaries can happen independently.

Similarly, missing and null may both be rejected yet carry distinct semantics. If the contract distinguishes them, keep separate tests.

### 10.5. Preserve Valuable Historical-Defect Tests

A value not near a boundary may still be worth keeping if it once caused a defect or exercised a special execution path. Document the defect or incident justifying it so future optimization passes do not prune it.

### 10.6. Record Pruning Decisions

When retiring a test:

- Record old test ID.
- Record retained representative test case.
- Record partition, boundary, or objective covered by the remaining test.
- Record removal rationale.
- Check requirement and defect links before retiring.
- Preserve execution history if needed for traceability.

Never delete a test case without a trace if it has been executed or linked to a defect.

## 11. Risk-Based Prioritization When All Boundaries Cannot Be Tested

A field can have many boundaries: technical limits, business limits, configuration limits, and time boundaries. Not every boundary carries the same risk.

Prioritize by:

- Consequence if mishandled by the system.
- Likelihood of boundary defects.
- Frequency with which users hit the boundary.
- Defect history.
- Extent of recent changes in the component.
- Complexity of calculation or conversion.
- Difficulty of detection and recovery.

For instance, payment amount boundaries carry high priority due to financial impact. Internal note length boundaries may rank lower if defects only affect display without losing critical data. Yet if notes are legal or audit evidence, impact can be high.

### 11.1. Illustrative Priority Table

| Boundary / partition | Defect likelihood | Impact | Priority |
|---|---|---|---|
| Payment amount threshold | Medium | Very high | P0 |
| Inventory quantity limit | High | High | P0/P1 |
| Display name length | Medium | Low | P2 |
| Whitespace in identifier | Medium | High if causing account confusion | P1 |
| Upload file size | Medium | High if exhausting resources | P1 |

Priority levels must follow the scale agreed upon by the project. The table above only illustrates weighting, not a universal rule.

## 12. Common Mistakes When Combining EP and BVA

| Mistake | Consequence | Fix |
|---|---|---|
| Picking only mid-partition values | Misses boundary comparison defects | Add points immediately below, at, and immediately above key boundaries |
| Testing only boundaries without interior representation | Misses special behavior inside partitions | Keep at least one representative value per uncovered partition |
| Treating all values with same output as one partition | Merges opposite sides of a boundary or distinct semantics | Partition by conditions and execution paths, not just final outputs |
| Using wrong adjacent step | Test is not truly near boundary | Clarify data type, precision, and step unit |
| Failing to distinguish inclusive and exclusive boundaries | Wrong expected result right at threshold | State operators explicitly and test right at boundary |
| Putting all variables into every combination | Test count balloons with little new info | Use single-variable tests, decision tables, and risk selection |
| Deleting tests with identical inputs | Loses coverage of different roles, endpoints, or side effects | Compare objectives and evidence before removing |
| Merging two invalid partitions because both reject | Misses defects at individual boundaries or data types | Keep separate representatives for distinct partitions |
| Removing historical-defect tests | Old defects may regress undetected | Retain defect-backed regression tests |
| Not documenting pruning rationale | Cannot explain coverage after optimization | Maintain coverage matrices and decision logs |
| Using unconfirmed expected results | Pass/fail conclusions become unreliable | Use authoritative oracles or flag for clarification |

## 13. Practical Workflow from Requirements to Final Test Set

Apply the following workflow to create a reviewable test suite:

1. **Extract conditions:** write down data types, valid domains, thresholds, limits, and business rules.
2. **Verify sources:** identify requirements, rule IDs, versions, and authoritative owners.
3. **Partition:** group values by valid, invalid, and special-case behavior.
4. **Mark boundaries:** pinpoint lowest, highest, branch-transition points, and adjacent sides.
5. **Choose representatives:** pick one or a few values per partition based on risk.
6. **Choose boundary points:** apply agreed two-point or three-point strategy; record which sides are tested.
7. **Consolidate data:** eliminate duplicates serving identical coverage objectives.
8. **Analyze interactions:** use decision tables or combinatorial techniques for dependent conditions.
9. **Write test cases:** specify preconditions, inputs, steps, expected results, and oracles.
10. **Build coverage matrix:** link tests to partitions, boundaries, rules, and requirements.
11. **Review duplicates:** compare objectives, paths, oracles, layers, and evidence.
12. **Document decisions:** explain why tests were kept, merged, retired, or added.
13. **Assess residual risk:** log untested boundaries or combinations and rationale.

### 13.1. EP + BVA Matrix Template

| Test ID | Input | Equivalence class | Boundary | Expected result | Requirement / Rule |
|---|---|---|---|---|---|
| TC-001 | Representative of class A | EQ-A | None | Outcome per class A | REQ-01 |
| TC-002 | B - 1 | EQ-BELOW | Immediately below B | Reject or lower-side outcome | RULE-01 |
| TC-003 | B | EQ-AT | At B | Per rule operator | RULE-01 |
| TC-004 | B + 1 | EQ-ABOVE | Immediately above B | Upper-side outcome | RULE-01 |

### 13.2. Duplicate Review Template

| Existing Test ID | Retained Test ID | Coverage objective | Difference worth keeping? | Decision |
|---|---|---|---|---|
| TC-AGE-009 | TC-AGE-001 | Age below 18 partition | No, same endpoint and oracle | Merge / retire with trace |
| TC-AGE-010 | TC-AGE-002 | At boundary 18 | Yes, verifies inclusive condition | Keep |
| TC-AGE-011 | TC-AGE-003 | Age 18 in update flow | Yes, different operation | Keep |
| TC-AGE-012 | TC-AGE-004 | Historical defect at age 17 | Yes, reproduces defect | Keep or tag regression |

## 14. Pre-Handoff Checklist

- [ ] Input domains and data types are identified from requirement sources.
- [ ] Valid and invalid equivalence partitions are listed.
- [ ] Every key partition has a representative value.
- [ ] Lower, upper, and branch-transition boundaries are marked.
- [ ] Boundaries are confirmed as inclusive or exclusive.
- [ ] Adjacent step matches data type and precision.
- [ ] Two-point or three-point BVA strategy is selected and documented.
- [ ] Duplicate values are consolidated only when coverage objectives match.
- [ ] Distinct partitions are not merged merely because final outcomes match.
- [ ] Tests with identical data yet different operations, roles, states, or side effects are examined separately.
- [ ] Multi-variable combinations are chosen by rules and risk.
- [ ] Key interactions are covered via decision tables or combined tests.
- [ ] Expected results specify clear oracles and applicability conditions.
- [ ] Test–partition–boundary–requirement matrix is updated.
- [ ] Merge or retirement decisions include history and rationale.
- [ ] Untested boundaries with residual risk are documented.

## Conclusion

Equivalence partitioning identifies input groups needing representation; boundary value analysis focuses on points where processing conditions can change. Combining the two—identifying partitions first, marking boundaries, selecting representative values, and consolidating redundant points—produces a leaner test set that preserves necessary coverage.

Reducing duplicate tests is valid only when merged tests check the same rule, behavior, and evidence. Differences in boundary side, operation, role, state, oracle, or side effect should be preserved when they create distinct test objectives. Coverage matrices and documented decision rationale help teams demonstrate that the optimized suite still reflects system requirements and risks.
