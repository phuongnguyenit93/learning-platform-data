# Multi-Dimensional Boundaries When Inputs Have Related Constraints

In **VALIDATION_TESTING_TEST_DESIGN**, boundary value testing helps uncover defects at limits where a system accepts or rejects data. For an independent input field, testing immediately below, right at, and immediately above the limit is fairly direct. However, many business rules depend simultaneously on two or more fields. In those cases, a value may be valid on its own yet become invalid when combined with another value.

For example, a request might be accepted when quantity A does not exceed 80, quantity B does not exceed 60, and the sum A plus B does not exceed 100. Testing individual boundaries of A and B alone is insufficient to verify the total limit. The team must test individual boundaries, combined relational boundaries, and intersection points among constraints.

After this lesson, learners will be able to:

- Explain multi-dimensional boundaries and distinguish them from single-field boundaries.
- Model valid input domains using per-variable limits and inter-variable relationships.
- Identify edges, boundary faces, intersection points, and infeasible input combinations.
- Select near-boundary cases that still isolate each constraint.
- Design tests for individual boundaries, combined boundaries, and multi-constraint intersections.
- Reduce combination count by picking representative points based on rules and risk.
- Document expected results, data, and traceability for each case.

## 1. What Are Multi-Dimensional Boundaries?

A multi-dimensional input consists of multiple variables that jointly affect a system decision. Inputs can be represented as a vector:

~~~text
X = (x1, x2, ..., xn)
~~~

Each variable can have its own value domain while variables are also subject to combined constraints. The set of all permitted combinations forms the **valid input domain**.

With two variables A and B, the valid domain can be defined by:

- A's individual limit.
- B's individual limit.
- A relationship between A and B, such as A + B not exceeding a threshold.

Multi-dimensional boundaries form the border of that valid domain. That border can consist of segments, edges, faces, or intersection points across multiple conditions. A test varying only A while holding B fixed may test A's individual boundary, yet fail to test the boundary created by the relationship between A and B.

### Individual Boundaries vs. Combined Boundaries

Suppose a system accepts two integers A and B with rules:

- 0 ≤ A ≤ 80.
- 0 ≤ B ≤ 60.
- A + B ≤ 100.

Three conditions define the valid domain:

~~~text
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

Individual boundaries include A = 0, A = 80, B = 0, and B = 60. The combined boundary is A + B = 100. Testing only A = 80 and B = 60 separately can miss defects in the total limit.

For example, A = 70 and B = 30 are both within individual limits and sum to 100, so they are accepted. A = 71 and B = 30 still satisfy individual limits yet sum to 101, so they must be rejected.

### Multi-Dimensional Boundaries Are Not Just Extreme Combinations

Setting every variable to its minimum or maximum value does not constitute complete boundary testing. Individual variable extremes may not lie on the same combined boundary, or they may violate multiple conditions simultaneously, making it unclear which rule is being tested.

Designers need to understand the shape of the valid domain and select points:

- Inside the domain, as a baseline for comparison.
- Near one individual boundary while other variables stay in safe regions.
- Near boundaries formed by relationships between variables.
- At intersections of two or more boundaries.
- Immediately outside the valid domain, intentionally violating one constraint.

## 2. Identifying Constraint Types Between Inputs

Before choosing test values, classify the constraints acting on the data.

### Per-Variable Individual Limits

Each field has an independent limit:

- Quantity A between 0 and 80.
- Quantity B between 0 and 60.
- Applicant age within the policy-allowed range.
- Image width and height each have their own limits.

These are one-dimensional boundaries inside a multi-dimensional problem. Each variable can be tested by holding remaining variables at a valid baseline point.

### Shared Total or Budget Constraints

Multiple values consume a shared resource:

- Total people in a group does not exceed capacity.
- Total order quantity does not exceed quota.
- Sum of allocations does not exceed budget.
- Total uploaded file size does not exceed request limit.

Example: A + B + C ≤ 100. The boundary is no longer one variable's limit; it is the set of combinations summing to exactly 100.

### Dependency or Ratio Constraints

One variable depends on another variable:

- Number of children must not exceed accompanying adults.
- Refund amount must not exceed paid amount.
- Approved quantity must not exceed requested quantity.
- Minimum height depends on width or product category.

For constraint A ≤ B, the combined boundary is A = B. Cases A = B, A = B - 1, and A = B + 1 test both sides of the boundary when data is discrete.

### Interval or Time Ordering Constraints

Two or more timestamps often have relational rules:

- End date must not precede start date.
- Span between start date and end date does not exceed a limit.
- Delivery date must fall within the allowed window from order date.
- Reservation hold time cannot exceed policy duration.

A pair of dates may be individually valid yet invalid in ordering or span length. Hence, check both individual marks and relationships between them.

### Conditional Constraints

A limit may apply only when another condition holds:

- Gold tier has a different limit than Silver tier.
- Express delivery is available only in certain regions.
- Withdrawal limit varies by account type.
- Certain file formats are allowed larger sizes.

In such cases, the boundary depends on a decision branch. Test boundaries on both sides of the triggering condition, not merely numeric values.

## 3. Representing the Valid Domain Before Selecting Tests

Do not start by listing random numbers. Write down the exact conditions defining the valid domain.

### Modeling with Inequalities

For numeric inputs, use mathematical conditions:

~~~text
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

A point inside the valid domain must satisfy all conditions simultaneously. A point lies outside if it violates at least one condition.

### Modeling with Temporal Relations

For example, start time S and end time E must satisfy:

~~~text
E >= S
E - S <= 30 days
~~~

Two conditions create two distinct boundaries:

- E = S: zero-length interval.
- E - S = 30 days: exact maximum duration.

Tests must clarify whether a 0-day interval is valid, whether 30 days is inclusive, and whether days are counted as elapsed time or calendar days.

### Modeling with Condition Tables

For categorical choices combined with numbers, tables can be clearer than formulas:

| Account type | Per-day limit | Total daily usage |
|---|---:|---:|
| Basic | 5,000,000 VND | Must not exceed 5,000,000 VND |
| Advanced | 20,000,000 VND | Must not exceed 20,000,000 VND |

If per-transaction limits, monthly limits, or identity verification conditions also exist, incorporate all of them into the model before selecting boundary points.

### Distinguishing Valid Domain from Enterable Domain

A UI may allow typing negative or huge numbers even though business rules allow only a narrower range. The domain enterable in the UI need not match the business-valid domain. Tests must clarify whether they are testing:

- Data entry or transmission capability.
- UI-level validation.
- API or service validation.
- Integrity constraints at storage level.

If multiple layers validate data, you may need tests confirming constraints cannot be bypassed via direct API calls or when UI checks are circumvented.

## 4. Selecting Test Points in Multi-Dimensional Space

### Selecting an Interior Baseline Point

Choose a valid combination far enough from all boundaries to serve as a baseline. This baseline confirms the normal flow and acts as a reference when varying one variable.

For the A, B example above, you can pick (A = 40, B = 30). This point satisfies all limits with margin to spare.

Avoid choosing a baseline lying right next to another boundary if the goal is isolating one condition's effect.

### Testing Each Individual Boundary

When testing A's boundary, hold B at an interior value and choose A immediately below, right at, and immediately above its limit. Do the same for B.

For integers, the standard pattern is:

~~~text
min - 1, min, min + 1
max - 1, max, max + 1
~~~

For continuous numbers, vary by the smallest supported precision. For dates/times, use the time unit specified by requirements.

### Testing Boundaries Created by Combined Relations

For A + B ≤ 100, hold one variable at a valid value and vary the other so the sum lies below, right at, and above 100.

For example, holding B = 30:

- (A = 69, B = 30): sum 99, valid.
- (A = 70, B = 30): sum 100, right at boundary.
- (A = 71, B = 30): sum 101, invalid.

Both variables stay within their individual limits in all three cases. Thus, the out-of-boundary case genuinely tests the sum constraint.

### Testing Boundary Intersections

An intersection occurs when two or more conditions reach their boundaries simultaneously. With A + B ≤ 100 and B ≤ 60, point (40, 60) lies on two boundaries at once:

- B = 60.
- A + B = 100.

Points (39, 60), (40, 60), and (41, 60) yield sums 99, 100, and 101 respectively. The last case still satisfies individual limits of A and B yet violates the sum.

Intersections matter because defects can occur only when multiple conditions hit limits together—for example, when individual field checks pass but the sum check or constraint evaluation order is flawed.

### Testing Immediately Outside the Valid Domain

To verify rejection, construct cases that intentionally violate one constraint while keeping all other constraints valid. This confirms the system enforces that specific condition.

If you deliberately violate multiple constraints simultaneously, the system may return whichever error comes first in check order. That can be useful for testing error-priority order, though it does not substitute for isolating each constraint.

## 5. Complete Example: Sum Limit of Two Quantity Types

Suppose a booking form accepts two participant types:

- A is number of adults, from 0 to 80.
- B is number of children, from 0 to 60.
- Total A + B must not exceed capacity of 100 people.
- Values must be integers.

This is an illustrative rule. In real products, policies may add minimum limits, adult-to-child ratios, or guardian requirements.

### Valid Domain Model

~~~text
A, B are integers
0 <= A <= 80
0 <= B <= 60
A + B <= 100
~~~

Valid points must satisfy all three inequalities and the integer condition. For example, (40, 30) is valid because 40 is in 0–80, 30 is in 0–60, and their sum is 70.

### Test Suite for Individual and Combined Boundaries

| Test ID | A | B | Condition under test | Expected result |
|---|---:|---:|---|---|
| TC-MB-01 | 40 | 30 | Interior baseline point | Accept |
| TC-MB-02 | -1 | 10 | A immediately below lower boundary | Reject as A less than 0 |
| TC-MB-03 | 0 | 10 | A right at lower boundary | Accept |
| TC-MB-04 | 1 | 10 | A immediately above lower boundary | Accept |
| TC-MB-05 | 79 | 10 | A immediately below upper boundary | Accept |
| TC-MB-06 | 80 | 10 | A right at upper boundary | Accept |
| TC-MB-07 | 81 | 10 | A immediately above upper boundary | Reject as A exceeds 80 |
| TC-MB-08 | 10 | 59 | B immediately below upper boundary | Accept |
| TC-MB-09 | 10 | 60 | B right at upper boundary | Accept |
| TC-MB-10 | 10 | 61 | B immediately above upper boundary | Reject as B exceeds 60 |
| TC-MB-11 | 69 | 30 | Sum immediately below 100 | Accept |
| TC-MB-12 | 70 | 30 | Sum right at 100 | Accept |
| TC-MB-13 | 71 | 30 | Sum immediately above 100 | Reject as sum exceeds 100 |
| TC-MB-14 | 39 | 60 | Near intersection, sum 99 | Accept |
| TC-MB-15 | 40 | 60 | Intersection B = 60 and A + B = 100 | Accept |
| TC-MB-16 | 41 | 60 | Exceeds sum right past intersection | Reject as sum exceeds 100 |
| TC-MB-20 | 10 | -1 | B immediately below lower boundary | Reject as B less than 0 |
| TC-MB-21 | 10 | 0 | B right at lower boundary | Accept |
| TC-MB-22 | 10 | 1 | B immediately above lower boundary | Accept |

Cases TC-MB-02 through TC-MB-10 and TC-MB-20 through TC-MB-22 test individual limits of A and B. TC-MB-11 through TC-MB-13 test the sum boundary while both variables stay in their individual domains. TC-MB-14 through TC-MB-16 test interaction at the intersection.

### Why Test Each Constraint Separately?

If you only run (81, 61), the system might reject because A exceeds 80 without ever evaluating B or the sum. That test cannot tell you whether the remaining two conditions work properly.

If the goal is testing A + B, keep A and B inside their individual limits and violate only the sum, like (71, 30). If the goal is testing B's limit, keep A low enough that the sum does not exceed 100, like (10, 61).

### Additional Data-Type Checks

The integer condition introduces extra input partitions to check:

| Test ID | A | B | Expected result |
|---|---|---|---|
| TC-MB-17 | 10.5 | 20 | Reject because A is not an integer |
| TC-MB-18 | 10 | "twenty" | Reject because B has wrong data type |
| TC-MB-19 | Missing | 20 | Handle per confirmed required-field rule |

If the system coerces decimals or strings to integers, expected results must reflect the exact coercion contract. Never assume the system will round or truncate fractional parts.

## 6. Example: Dependent Boundaries Between Start Date and End Date

Suppose a scheduling requirement specifies:

- End date must not precede start date.
- Booking span must not exceed 30 days.
- Start and end dates are evaluated as calendar dates in the same business timezone.

Let S be start date and E be end date:

~~~text
E >= S
E - S <= 30 days
~~~

Two boundaries to test are E = S and E - S = 30 days. Confirm whether a 0-day booking is permitted; this example assumes the rule only requires E not preceding S.

| Test ID | Start date | End date | Relation | Expected result |
|---|---|---|---|---|
| TC-DATE-01 | 10/12 | 10/12 | 0-day span | Accept per stated assumption |
| TC-DATE-02 | 10/12 | 09/12 | E before S | Reject |
| TC-DATE-03 | 10/12 | 09/01 | 30-day span | Accept |
| TC-DATE-04 | 10/12 | 10/01 | 31-day span | Reject |
| TC-DATE-05 | 11/12 | 10/01 | 30-day span | Accept |

This example assumes dates fall within the same non-leap year cycle and use calendar date format. When designing real tests, record the year, timezone, inclusive or exclusive start-date counting rule, and handling of months with varying day counts.

A test checking only E after S cannot verify the 30-day limit. Conversely, checking only the 30-day span can miss E preceding S.

## 7. Conditional Boundaries and Multi-Tier Decisions

In many systems, valid domains vary with a categorical attribute. For instance, transfer limits vary by account type or verification status.

Suppose:

- Basic accounts can transfer up to 5,000,000 VND per transaction.
- Advanced accounts can transfer up to 20,000,000 VND per transaction.
- All accounts must have available balance at least equal to transfer amount.

The valid domain depends simultaneously on account type and balance:

~~~text
amount > 0
amount <= limit(accountType)
amount <= availableBalance
~~~

Boundaries to examine:

- Immediately below, right at, and immediately above each account type's limit.
- Immediately below, right at, and immediately above available balance.
- The intersection where available balance equals account limit.
- Unknown or unverified account types.

For example, a Basic account with balance 8,000,000 VND:

| Transfer amount | Account limit | Balance | Expected result |
|---:|---:|---:|---|
| 4,999,999 | 5,000,000 | 8,000,000 | Accept |
| 5,000,000 | 5,000,000 | 8,000,000 | Accept right at limit |
| 5,000,001 | 5,000,000 | 8,000,000 | Reject due to exceeding limit |

For Advanced accounts, re-test around the 20,000,000 VND threshold. Do not apply a single boundary value across all account types.

If remaining balance is only 4,000,000 VND, even though the account limit is 5,000,000 VND, a request for 4,000,001 VND must be rejected for insufficient balance. This is a data-dependent boundary.

## 8. Distinguishing Feasible Points from Infeasible Combinations

In multi-dimensional space, not every combination of values can or may occur. Some combinations violate preconditions or cannot be produced through the business workflow.

For example, a system allows express shipping only in urban zones. The combination "remote zone + express shipping" may be an invalid input needing testing if the API accepts such payloads, even if it cannot be selected in the UI. Clarify the test layer and responsibility boundaries.

Classify clearly:

- **Valid point:** satisfies all constraints and can be processed.
- **Out-of-domain point:** violates at least one constraint requiring verification.
- **UI-unreachable point:** users cannot select it in the UI, though API or imported data might still supply it.
- **Business-meaningless point:** does not represent a realistic situation; test only if technical contracts explicitly require rejection.

Do not skip an out-of-domain input merely because the UI prevents creating it. If the API boundary must guard data integrity, test directly at the API or service layer.

Conversely, do not create tests for infeasible combinations if there is no requirement to handle them, they cannot reach the component under test, and they carry no meaningful risk. Document scope and rationale.

## 9. Reducing Test Count While Covering Key Intersections

With n variables, each having multiple partitions and boundary values, combinations can explode. You do not need to test every combination. Select tests by constraint structure and defect impact.

### Vary One Variable When Isolating Individual Boundaries

To test limit A, hold other variables at a valid baseline point. This lets you conclude a defect belongs to limit A.

### Select Paired Points for Combined Boundaries

For A + B ≤ 100, choose pairs summing immediately below, right at, and immediately above the threshold. Do not test only A and B independently.

### Cover Meaningful Intersections

Prioritize intersections where:

- Multiple constraints hit thresholds simultaneously.
- Precedence rules or check order can alter outcomes.
- Defects carry major financial, authorization, or data consequences.
- Defect history points to interactions between conditions.

You do not need to test every mathematical intersection if some are impossible or meaningless in the domain.

### Apply Pairwise Selectively

Pairwise testing ensures value pairs appear in at least one combination, yet does not guarantee coverage of all multi-variable relations. For sum, ratio, date-ordering, or three-variable constraints, design dedicated tests for combined boundaries.

For example, a defect occurring only when A is near its upper limit, B is right at its upper limit, and their sum exceeds the threshold may not appear in a standard pairwise suite. Known constraints should be represented directly in tests.

### Prioritize by Risk

Testing depth should scale with risk:

- Low risk: test baseline representatives and main boundaries.
- Medium risk: add key intersections and malformed data.
- High risk: test all independent constraints, meaningful intersections, precedence order, concurrency, and data impacts.

If the system handles money, inventory, quotas, or access control, do not cut intersection tests solely because test count grows.

## 10. Multi-Dimensional Boundary Test Design Process

### Step 1: List Input Variables

Record variable name, type, unit, precision, min/max values, and data source. Distinguish required, optional, and derived fields.

### Step 2: Document All Constraints

Write down individual limits, sums, ratios, ordering relations, role conditions, and time conditions. Specify inclusive or exclusive boundary operators.

### Step 3: Model the Valid Domain

Use inequalities, decision tables, or diagrams to define which combinations are valid. Check whether conditions conflict or create gaps.

### Step 4: Choose a Baseline Point

Pick at least one valid combination inside the domain well away from major boundaries. Use it as the reference when varying individual variables.

### Step 5: Test Individual Boundaries

For each variable, select immediately below, right at, and immediately above limits while keeping other variables valid. Try to violate only one condition per negative case.

### Step 6: Test Combined Boundaries

For each inter-variable relationship, select combinations whose relational value lies immediately below, right at, and immediately above the boundary. Keep individual limits unviolated when isolating the combined relationship.

### Step 7: Test Intersections

Identify intersections among important constraints. Select points immediately inside the domain, right at the intersection, and immediately outside if meaningful.

### Step 8: Test Conditions and Precedence

If boundaries vary by role, account type, region, or state, repeat key boundaries per condition branch. Verify which rule takes precedence when multiple conditions fail together.

### Step 9: Document Expected Results and Traceability

Each test must record concrete inputs, condition under test, expected outcome, and rule source. For rejected cases, state expected error and verify no unintended data effects.

### Step 10: Review Feasibility and Scope

Remove impossible combinations if outside the contract under test. Add API or integration tests if the UI blocks creating data yet backend components must still enforce the constraint.

## 11. Multi-Dimensional Boundary Documentation Template

Use the following table to manage constraints and tests:

| Field | Content |
|---|---|
| Constraint ID | Unique constraint identifier |
| Related variables | List of participating inputs |
| Expression or condition | E.g., A + B ≤ 100 or E - S ≤ 30 days |
| Lower/upper boundary | Values and inclusive/exclusive operators |
| Applicability condition | Role, account type, state, or configuration |
| Baseline point | Valid combination used as reference |
| Immediately below point | Combination immediately inside or outside boundary per objective |
| At-boundary point | Combination right on the border |
| Immediately above point | Combination on the opposite side of the border |
| Test ID | Tests covering constraint and intersections |
| Expected result | Accept/reject, state, and effects |
| Source | Requirement ID, Rule ID, version, and Risk ID |

Test case template:

~~~text
Test ID:
Title:
Objective:
Constraint ID:
Requirement / Rule ID / Risk ID:

Preconditions:

Input data:
- A:
- B:
- Other related variables:

Constraint under test:

Steps:
1.
2.

Expected result:
- Accept or reject outcome:
- Values/state:
- Data to remain unchanged or be updated:
- Effects that must not occur:

Postconditions:
Notes on intersection or limits:
~~~

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only individual field boundaries | Misses sum limits or inter-field relations | Model and test combined boundaries |
| Using only extreme maxima of all variables | Multiple constraints fail at once, hiding which rule was tested | Isolate each constraint, then test intersections separately |
| Lacking an interior baseline point | Lacks reference point and misses normal-flow regressions | Choose a valid combination well away from boundaries |
| Failing to specify boundary operators | Wrong conclusions right at threshold | Explicitly note `<`, `<=`, `>`, or `>=` |
| Using only pairwise for multi-variable relations | Misses defects at intersections or combined conditions | Design direct tests per constraint |
| Ignoring units or precision | Picks wrong boundary-adjacent values | Record smallest unit and rounding rules |
| Testing infeasible combinations without purpose | Wastes effort and produces baseless expectations | Clarify test layer and input contract |
| Ignoring post-rejection state | Data may still be mutated wrongly | Verify state and side effects |
| Lacking constraint traceability | Hard to know which tests protect which conditions | Link Constraint ID, Rule ID, and Test ID |

## 13. Checklist Before Finalizing Multi-Dimensional Boundary Design

- [ ] All input variables and data types are listed.
- [ ] Individual limits of each variable are identified.
- [ ] Sum, ratio, ordering, and dependency relationships are documented.
- [ ] Operators and boundary inclusivity are clarified.
- [ ] Valid domain is clearly modeled via conditions or tables.
- [ ] A valid interior baseline point exists.
- [ ] Each individual boundary has appropriate below, at, and above cases.
- [ ] Each combined boundary has dedicated test combinations.
- [ ] Key intersections are tested.
- [ ] Out-of-domain cases are designed to isolate the constraint being verified.
- [ ] Categorical conditions that alter boundaries are considered.
- [ ] Infeasible combinations are classified by test layer and scope.
- [ ] Expected results are grounded and check key side effects.
- [ ] Each test links to Constraint ID, requirements, and risks.
- [ ] Test count is chosen based on complexity and defect impact.

## Conclusion

Multi-dimensional boundaries appear whenever multiple inputs jointly determine an outcome under individual or combined constraints. Sound design requires modeling the valid domain and testing individual boundaries, relational boundaries, and meaningful intersections. By selecting a baseline, isolating conditions, recording clear expected results, and prioritizing by risk, teams catch interaction defects that single-field testing readily misses.
