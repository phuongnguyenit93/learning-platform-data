# Constraints to Eliminate Invalid Combinations

In **VALIDATION_TESTING_TEST_DESIGN**, when a test case has multiple parameters, not every value combination is meaningful or permitted by business rules. Some combinations violate dependency conditions, exceed joint limits, or pair mutually exclusive options. Generating test data without accounting for these constraints wastes time running impossible cases, creates incorrect expected results, or inadvertently misses combination-validation bugs.

A constraint describes conditions a parameter combination must satisfy or is prohibited from taking. When designing a test suite, use constraints to define the valid combination domain, eliminate impossible cases from normal test data sets, and build targeted negative tests to verify the system rejects violating inputs. These two objectives differ: data sets testing valid behavior must obey constraints; negative tests intentionally violate a specific constraint or group of constraints to verify protective mechanisms.

After this lesson, learners will be able to:

- Identify types of constraints among parameters.
- Model the valid combination domain using explicit conditions.
- Distinguish valid combinations, infeasible combinations, and invalid combinations that must be rejected.
- Eliminate constraint-violating combinations from data sets used for happy-path testing.
- Build targeted negative tests to verify the system detects violations.
- Apply constraints when selecting pairwise combinations or parameter-coverage techniques.
- Document expected results, exclusion rationales, and traceability for each combination.

## 1. Parameter Combinations and Valid Domains

A test case may take many parameters such as account type, payment method, region, quantity, start date, and end date. If each parameter has multiple values, combinations multiply quickly.

Suppose a service booking request has three parameters:

- **accountType:** BASIC or PREMIUM.
- **deliveryMethod:** STANDARD or EXPRESS.
- **region:** CITY or REMOTE.

Treating parameters as independent yields \(2 \times 2 \times 2 = 8\) combinations. However, if EXPRESS is supported only in CITY, certain combinations must be excluded from the valid domain.

### Cartesian Product and Valid Combination Set

Let each parameter have its own value domain:

~~~text
A = {BASIC, PREMIUM}
M = {STANDARD, EXPRESS}
R = {CITY, REMOTE}
~~~

The Cartesian product contains all combinations formable from the domains:

~~~text
P = A × M × R
~~~

Constraints define the valid subset:

~~~text
Valid = {x in P | Constraint(x) = true}
~~~

With the rule that EXPRESS is allowed only in CITY:

~~~text
deliveryMethod = EXPRESS => region = CITY
~~~

Combinations BASIC/EXPRESS/REMOTE and PREMIUM/EXPRESS/REMOTE do not belong to the valid set. They should not appear in the test suite for valid booking flows. However, they can serve as inputs for negative tests if the API or system can receive these values and must reject them properly.

### Why Distinguish Types of Combinations?

- **Valid combinations:** satisfy all constraints and can test normal business flows.
- **Infeasible combinations:** cannot be constructed within the scope or layer under test, e.g., the UI does not offer the option. Determine whether APIs or other input paths can produce them.
- **Invalid combinations:** can be sent to the system yet violate contracts or rules; the system must reject or handle them per policy.
- **Undefined combinations:** requirements do not specify whether they are allowed; clarify before concluding or defining expected results.

Do not conflate "infeasible" with "invalid." A combination unselectable in the UI may still be submitted directly to an API. If the API is a trust boundary, it must re-validate the constraint.

## 2. Common Types of Constraints

Constraints may apply to a single parameter or span multiple parameters.

### Value Domain Constraints

Restrict a parameter to an allowed set or range:

~~~text
1 <= quantity <= 100
accountType in {BASIC, PREMIUM}
~~~

This constraint excludes out-of-range values. For numbers or dates, specify clearly whether boundaries are inclusive.

### Dependency Constraints

One parameter's value depends on another parameter:

~~~text
deliveryMethod = EXPRESS => region = CITY
customerType = BUSINESS => taxId is present
~~~

When the left-hand condition holds, the right-hand condition must be satisfied. If the left-hand condition is false, the constraint does not necessarily restrict the right-hand side.

### Mutual Exclusion Constraints

Two choices cannot coexist. For example, disallowing simultaneous application of two promo codes from the same exclusive group. For a single-valued field, selecting both CASH and CARD is usually unrepresentable in standard payloads. However, if the system accepts a list of methods or split payments, verify explicitly whether combining them is allowed.

### Sum or Resource Limit Constraints

Multiple parameters jointly consume a shared limit:

~~~text
adultCount + childCount <= capacity
itemA + itemB + itemC <= 100
refundAmount <= capturedAmount
~~~

Each value may be valid individually while their sum exceeds the limit. Therefore, checking each parameter's domain alone is insufficient.

### Ratio or Arithmetic Relationship Constraints

One parameter must align with another via a ratio or formula:

~~~text
childCount <= adultCount * 2
discountAmount <= subtotal
endTime - startTime <= 30 days
~~~

These relationships often create joint boundaries. Tests need to inspect just below, exactly at, and just above the boundary according to data precision and units.

### Conditional Constraints

A parameter is mandatory or meaningful only when another condition holds:

~~~text
deliveryMethod = HOME_DELIVERY => deliveryAddress is present
refundAmount > 1000000 => approvalId is present
accountType = BUSINESS => taxId is present
~~~

If the condition is not triggered, the dependent field may be optional or must be absent per contract. Document expected behavior for both branches.

### State-Based Exclusion Constraints

Certain combinations are valid only in specific states:

~~~text
orderStatus = CANCELLED => deliveryStatus != IN_TRANSIT
paymentStatus = REFUNDED => refundAmount <= capturedAmount
~~~

These constraints often tie to state transition models. Determine whether it is an immediate invariant or must hold only after an asynchronous workflow finishes.

## 3. Writing Clear and Testable Constraints

A good constraint should specify:

1. Which parameters are involved.
2. What condition or expression must hold.
3. Scope of applicability.
4. Boundary values and boundary handling.
5. Behavior upon violation.
6. Requirement or rule source.

Unclear example:

"Express delivery applies only in suitable regions."

Clear example:

"When deliveryMethod = EXPRESS, region must equal CITY. If an EXPRESS request has a region other than CITY, the API rejects it with the contractual error code and creates no shipment."

### Using Readable Expressions

Constraints can be expressed in natural language, tables, logical expressions, or pseudocode. Regardless of format, business and technical team members must share the same interpretation.

Common operators:

| Operator | Meaning | Example |
|---|---|---|
| = | Equal | region = CITY |
| != | Not equal | status != CANCELLED |
| in | Member of set | role in {ADMIN, REVIEWER} |
| and | Simultaneously true | A > 0 and B > 0 |
| or | At least one true | CARD or BANK_TRANSFER |
| => | Implies | EXPRESS => CITY |
| <=, >= | Inclusive bounds | quantity <= 100 |
| xor | Exactly one condition true | Choose one of two sources per policy |

Avoid ambiguous notation unless the project team agrees on its meaning. For instance, "A/B" could mean choosing one of the two or both; spell it out explicitly.

### Constraints Must Have Scope

A rule may apply only to certain order types, API versions, or roles. For example, "EXPRESS supported only in CITY" might hold for standard orders but not internal orders or another service version.

Specify scope to avoid applying rules too broadly and wrongly excluding valid combinations.

## 4. Process for Eliminating Invalid Combinations

### Step 1: List Parameters and Value Domains

For each parameter, record its name, type, valid values or ranges, units, and source. Distinguish user-supplied values from system-computed or derived values.

### Step 2: List All Constraints

Record domain, dependency, exclusion, sum, ratio, conditional, and state constraints. If rules have priority order, document it clearly.

### Step 3: Generate Candidate Combinations

Enumerate all combinations if small in scale. If large, use a combinatorial tool or coverage technique to produce candidate combinations. Do not immediately treat candidates as valid tests.

### Step 4: Evaluate Each Combination Against Constraints

For each combination:

- If it satisfies all constraints, retain it in the valid set.
- If it violates a constraint, classify the reason and decide if a negative test is needed.
- If it cannot occur at the layer under test, document the reason and boundary.
- If requirements are undefined, flag for clarification rather than guessing an outcome.

### Step 5: Build the Valid-Flow Test Suite

Use only combinations satisfying all constraints to test normal behavior, parameter coverage, and valid business flows.

### Step 6: Build Separate Negative Tests

Pick combinations violating key constraints to verify safe rejection. Prefer violating one constraint at a time so you know the system caught the exact cause. Add multi-violation tests when error ordering or aggregation needs verification.

### Step 7: Review Boundaries and Interactions

For arithmetic or time constraints, check just below, at, and just above boundaries. For dependency constraints, check both branches of the condition. When multiple constraints act together, test high-risk intersections.

### Step 8: Attach Traceability

Each constraint gets an identifier linked to test cases. Record which combinations were kept, which were excluded, and why. This facilitates updating the suite when rules change.

## 5. Example: Constraints Across Account Type, Region, and Delivery Method

Suppose a service has parameters:

- accountType: BASIC or PREMIUM.
- region: CITY or REMOTE.
- deliveryMethod: STANDARD or EXPRESS.

Illustrative policy:

- STANDARD is supported in both CITY and REMOTE.
- EXPRESS is supported only in CITY.
- BASIC accounts cannot select EXPRESS.
- PREMIUM accounts may select EXPRESS if region is CITY.

### Expressing Constraints

~~~text
C1: deliveryMethod = STANDARD
    OR (deliveryMethod = EXPRESS AND region = CITY AND accountType = PREMIUM)
~~~

This can be split into readable conditions:

~~~text
deliveryMethod = EXPRESS => region = CITY
deliveryMethod = EXPRESS => accountType = PREMIUM
~~~

### Candidate Combination Set

There are 2 × 2 × 2 = 8 theoretical combinations:

| Rule | accountType | region | deliveryMethod | Valid? | Reason |
|---|---|---|---|---|---|
| CMB-01 | BASIC | CITY | STANDARD | Yes | STANDARD is supported in CITY |
| CMB-02 | BASIC | REMOTE | STANDARD | Yes | STANDARD is supported in REMOTE |
| CMB-03 | PREMIUM | CITY | STANDARD | Yes | STANDARD is supported in CITY |
| CMB-04 | PREMIUM | REMOTE | STANDARD | Yes | STANDARD is supported in REMOTE |
| CMB-05 | BASIC | CITY | EXPRESS | No | BASIC cannot use EXPRESS |
| CMB-06 | BASIC | REMOTE | EXPRESS | No | BASIC cannot use EXPRESS and REMOTE does not support EXPRESS |
| CMB-07 | PREMIUM | CITY | EXPRESS | Yes | Satisfies both EXPRESS conditions |
| CMB-08 | PREMIUM | REMOTE | EXPRESS | No | REMOTE does not support EXPRESS |

The valid set comprises CMB-01, CMB-02, CMB-03, CMB-04, and CMB-07. Remaining combinations are excluded from the valid-flow test suite.

### Test Suite for Valid Combinations

| Test ID | Rule | Input | Expected result |
|---|---|---|---|
| TC-CMB-01 | CMB-01 | BASIC, CITY, STANDARD | Accept request and compute STANDARD fee |
| TC-CMB-02 | CMB-02 | BASIC, REMOTE, STANDARD | Accept if other standard delivery conditions are valid |
| TC-CMB-03 | CMB-03 | PREMIUM, CITY, STANDARD | Accept standard delivery request |
| TC-CMB-04 | CMB-04 | PREMIUM, REMOTE, STANDARD | Accept standard delivery request |
| TC-CMB-05 | CMB-07 | PREMIUM, CITY, EXPRESS | Accept express delivery request |

Expectations for fees and delivery times must come from confirmed rate tables or contracts. Do not infer fees merely from delivery method names.

### Negative Tests for Violating Combinations

| Test ID | Combination | Violated constraint | Expected result |
|---|---|---|---|
| TC-CMB-NEG-01 | BASIC, CITY, EXPRESS | BASIC cannot use EXPRESS | Reject delivery method; do not create express request |
| TC-CMB-NEG-02 | PREMIUM, REMOTE, EXPRESS | EXPRESS supported only in CITY | Reject due to unsupported region |

With BASIC/REMOTE/EXPRESS, two constraints are violated simultaneously. If the goal is to test each cause individually, TC-CMB-NEG-01 and a PREMIUM/REMOTE/EXPRESS test already isolate the two conditions. If the contract requires returning all errors, add a test verifying both violations are reported.

## 6. Example: Sum Limits and Dependencies Among Quantities

Suppose an event allows registering adults and children:

- adultCount is an integer from 1 to 80.
- childCount is an integer from 0 to 60.
- Total headcount cannot exceed 100.
- Children cannot exceed twice the number of adults.

Constraints:

~~~text
1 <= adultCount <= 80
0 <= childCount <= 60
adultCount + childCount <= 100
childCount <= 2 * adultCount
~~~

Selected combinations:

| Test ID | adultCount | childCount | Check | Expected |
|---|---:|---:|---|---|
| TC-CAP-01 | 40 | 30 | Valid interior point | Accept |
| TC-CAP-02 | 50 | 51 | Sum 101 exceeds capacity; individual limits valid | Reject due to exceeding sum |
| TC-CAP-03 | 20 | 41 | Exceeds max child ratio of 40 | Reject due to ratio violation |
| TC-CAP-04 | 80 | 20 | adultCount at boundary 80 and sum at 100 | Accept |
| TC-CAP-05 | 31 | 61 | childCount exceeds individual limit 60; sum and ratio valid | Reject due to childCount domain |
| TC-CAP-06 | 1 | 0 | adultCount and childCount at lower boundaries | Accept |

TC-CAP-02 violates only the sum limit: both adultCount and childCount are within their own domains, and the child ratio holds. TC-CAP-03 violates only the ratio; sum and individual bounds hold. TC-CAP-05 violates only childCount's individual limit; sum and ratio hold. Isolating constraints confirms the system catches the exact cause.

If a test sends adultCount = 81 and childCount = 61, it violates multiple constraints simultaneously. That test can verify error aggregation, but cannot replace tests isolating each condition.

### Testing Joint Boundaries

For adultCount + childCount <= 100, holding childCount = 60 (or adultCount around the threshold):

| Test ID | adultCount | childCount | Sum | Expected |
|---|---:|---:|---:|---|
| TC-CAP-BOUND-01 | 39 | 60 | 99 | Accept |
| TC-CAP-BOUND-02 | 40 | 60 | 100 | Accept at exact boundary |
| TC-CAP-BOUND-03 | 41 | 60 | 101 | Reject due to exceeding capacity |

For childCount <= 2 * adultCount, holding adultCount = 20:

| Test ID | adultCount | childCount | Relation | Expected |
|---|---:|---:|---|---|
| TC-CAP-BOUND-04 | 20 | 39 | 39 < 40 | Accept if other conditions hold |
| TC-CAP-BOUND-05 | 20 | 40 | 40 = 2 × 20 | Accept at exact boundary |
| TC-CAP-03 | 20 | 41 | 41 > 40 | Reject due to exceeding ratio |

These tests verify joint constraints rather than individual field domains alone.

## 7. Conditional Constraints and Conditionally Required Fields

A field may be required only when another parameter holds a certain value. This is common in JSON, XML, APIs, and forms.

Example:

~~~text
deliveryMethod = HOME_DELIVERY => deliveryAddress is present
deliveryMethod = PICKUP => deliveryAddress may be absent
~~~

Cases to check:

| Test ID | deliveryMethod | deliveryAddress | Expected |
|---|---|---|---|
| TC-DEP-01 | HOME_DELIVERY | Valid address | Accept |
| TC-DEP-02 | HOME_DELIVERY | Missing | Reject due to missing conditionally required field |
| TC-DEP-03 | HOME_DELIVERY | Empty | Reject if address must have content |
| TC-DEP-04 | PICKUP | Missing | Accept if address does not apply |
| TC-DEP-05 | PICKUP | Address present | Handle per contract: ignore, store for reference, or reject |

TC-DEP-05 must be clearly specified. Some systems ignore address on pickup; others save an auxiliary address. Do not invent expected behavior when requirements are silent.

### Bidirectional Constraints

Some rules apply in both directions:

~~~text
deliveryMethod = HOME_DELIVERY => address is present
deliveryMethod = PICKUP => pickupLocation is present
~~~

If HOME_DELIVERY is selected while sending pickupLocation, or PICKUP while sending address, the contract must specify whether extraneous fields are permitted. Requiring the right field to be present is not enough to define behavior for superfluous fields.

### Multi-Condition Dependent Fields

For example, approvalId is required when:

- refund amount exceeds 1,000,000 VND; or
- account belongs to a high-control group.

Expressible as:

~~~text
(refundAmount > 1000000 OR accountType = HIGH_CONTROL)
    => approvalId is present
~~~

Tests must cover the amount-exceeding branch, the special-account branch, and the case where neither branch triggers. Add values just below, at, and just above the threshold if the comparison operator is specified.

## 8. Constraints When Generating Pairwise or Combinatorial Suites

Pairwise selects combinations so every value pair between parameters appears at least once. With constraints, not every pair or combination is valid.

### Why Unconstrained Pairwise Fails?

If a pairwise tool generates BASIC/REMOTE/EXPRESS in the delivery example, the suite contains a policy-violating combination. Running it as a valid-flow test leads to inconsistent expectations or false failures.

Proper workflow:

1. Define each parameter's value domain.
2. Model constraints.
3. Generate only constraint-satisfying combinations for the valid test suite.
4. Verify feasible value pairs appearing within the valid domain.
5. Record pairs excluded because they cannot coexist.
6. Add separate negative tests verifying enforcement of critical constraints.

### Constrained Pairwise

In constrained pairwise, the generator chooses only combinations satisfying all constraints. The objective is covering feasible pairs, not forcing impossible pairs to appear.

For instance, if EXPRESS always requires PREMIUM and CITY, the BASIC/EXPRESS pair is not a valid pair needing to appear in the normal-flow suite. Yet it remains a negative test for the API.

### Pairwise Does Not Guarantee All Interaction Defects

Sum constraints, ratios, three-parameter conditions, or prioritized policies can produce bugs appearing only in three- or multi-value combinations. Pairwise does not guarantee finding them.

For high risk, supplement with:

- Three-way combinations or full combinations in a narrow scope.
- Boundaries of multi-parameter relationships.
- Constraint intersections.
- High-impact event or state combinations.
- Negative tests violating each constraint.

### Do Not Use Constraints to Hide System Bugs

Constraints in a data generator only control test data produced. They do not prove the system enforces constraints properly. If all test data is pre-filtered before submission, the system may never be tested with invalid input.

Therefore, maintain two separate target sets:

- Valid suite: uses only constraint-satisfying combinations to verify normal behavior.
- Negative suite: intentionally submits violating combinations to verify safe rejection.

## 9. Constraints in Automatically Generated Test Data

When using data generators, property-based testing, or combinatorial tools, constraints help produce valid data in a controlled manner.

### Valid Data Generator

A generator might:

1. Pick accountType.
2. Pick region.
3. If accountType = BASIC, allow only STANDARD.
4. If accountType = PREMIUM and region = CITY, allow STANDARD or EXPRESS.
5. If accountType = PREMIUM and region = REMOTE, allow only STANDARD.

Conditional generation avoids producing invalid combinations in normal-flow tests.

### Negative Data Generator

Another generator can produce targeted violating inputs:

- Pick BASIC + EXPRESS.
- Pick PREMIUM + REMOTE + EXPRESS.
- Send unsupported enum values.
- Omit conditionally required fields.

Upon submission, verify the system rejects with the proper error and creates no partial data.

### Preserve Seeds and Reproducible Payloads

If data is randomly generated, save the seed or full generated payload on test failure so the bug can be reproduced. Saving only the seed may be insufficient if generator algorithms, library versions, or configurations change; for critical bugs, save the actual payload too.

### Never Let the Generator Determine Expected Results

A generator only creates inputs per constraints. Expected results must still rely on independent rules or oracles. Never treat "the generator accepted this data" as proof the product must accept it.

## 10. Defining Behavior on Constraint Violations

A constraint-violating combination can be handled by a system in several ways:

- Reject the entire request.
- Return an error identifying the violated parameter and constraint.
- Ignore an optional option if the contract permits.
- Adjust or normalize data if rules permit.
- Place the request into a pending verification state.

Tests must follow confirmed behavior. Never assume the system will auto-correct input.

### Safe Rejection

For rejected requests, expected results may include:

- Exact error code or type per contract.
- Field path or violated constraint identifier.
- No order, transaction, or business record created.
- No alteration to existing balance, inventory, or state.
- Logging or audit events per policy.

Not every system exposes constraint details to users. If information could be sensitive, public responses may be generic while internal logs record detailed reasons. Tests must verify the proper information boundary.

### When Multiple Constraints Are Violated Together

If a combination violates multiple constraints, the system may:

- Return the first error by priority order.
- Return a list of all errors.
- Return a generic error.

This is contractual behavior. Include dedicated tests if error order or error set matters. To verify each constraint individually, prefer tests violating one condition at a time.

## 11. Managing Constraints Changing Across Versions

Constraints can evolve across API versions, policies, markets, or customer tiers. When constraints change, both valid and negative suites may be affected.

For example, version 1 allows EXPRESS only in CITY; version 2 adds PREMIUM in SUBURB. Then:

- PREMIUM/SUBURB/EXPRESS transitions from invalid to valid.
- Data generators must be updated.
- Old negative tests must be revised or explicitly scoped to version 1.
- Version 2 valid suite must add the new combination.
- Legacy consumers must be checked for compatibility if still supported.

Each constraint should have a source, applicable version, effective date, and owner. Do not share one constraint set across multiple versions if policies differ.

## 12. Templates for Recording Constraints and Combinations

Use the following table to manage constraints:

| Field | Content |
|---|---|
| Constraint ID | Unique identifier |
| Name | Brief constraint description |
| Involved parameters | Participating fields or choices |
| Expression | Logical or mathematical condition |
| Scope | Transaction type, version, role, or state |
| Source | Requirement ID, Rule ID, and version |
| Behavior on violation | Reject, normalize, hold for review, or other handling |
| Valid tests | Tests using constraint-satisfying combinations |
| Negative tests | Tests intentionally violating the constraint |
| Exclusion rationale | Infeasible or out-of-scope combinations |

Test case template:

~~~text
Test ID:
Name:
Objective:
Constraint ID:
Requirement / Rule / Risk ID:
Contract version:

Parameters:
- Parameter A:
- Parameter B:
- Parameter C:

Combination:
- Values:
- Valid or violating:
- Constraint verified:

Preconditions:
Actions:
1.
2.

Expected result:
- Accept or reject:
- Error code / reason:
- Data state:
- Prohibited side effects:

Notes on seed or data source:
~~~

### Traceability Matrix

| Constraint ID | Valid combination | Valid test | Violating combination | Negative test |
|---|---|---|---|---|
| C-DEL-01: EXPRESS requires CITY | PREMIUM/CITY/EXPRESS | TC-CMB-05 | PREMIUM/REMOTE/EXPRESS | TC-CMB-NEG-02 |
| C-DEL-02: BASIC cannot use EXPRESS | BASIC/CITY/STANDARD | TC-CMB-01 | BASIC/CITY/EXPRESS | TC-CMB-NEG-01 |
| C-CAP-01: Sum not exceeding 100 | 40 + 60 | TC-CAP-BOUND-02 | 41 + 60 | TC-CAP-BOUND-03 |
| C-CAP-02: Children not exceeding 2× adults | 20 + 40 | TC-CAP-BOUND-05 | 20 + 41 | TC-CAP-03 |

A constraint may require multiple tests for boundary values or condition branches. This matrix is a starting point to verify coverage, not a cap on test count.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating all combinations ignoring constraints | Many meaningless tests or wrong expected results | Filter by valid domain before building normal-flow suite |
| Removing violating combinations from all suites | Fails to test whether system rejects properly | Create dedicated negative tests for important constraints |
| Assuming UI-unselectable means API-unsendable | Leaves gaps at service boundaries | Verify constraints at data-ingestion layers |
| Writing constraints as vague prose | Data creators and reviewers interpret differently | Use evaluable expressions or conditions |
| Omitting applicability scope | Wrongly excludes valid combinations in other versions or transaction types | Tie constraints to versions and contexts |
| Testing each parameter individually only | Misses sums, ratios, or dependencies | Verify combined relationships and intersections |
| Using unconstrained pairwise | Suite contains invalid combinations | Generate constrained pairwise over the valid domain |
| Treating constrained pairwise as sufficient | Misses three-way or high-risk defects | Add dedicated tests for constraints and intersections |
| Violating multiple conditions in an isolation test | Cannot tell which condition the system caught | Create tests violating one constraint at a time |
| Not saving generated data when a test fails | Bug cannot be reproduced | Save seed and actual payload |
| Deriving expected results from the data generator | Generator and product may share the same bug | Use independent oracles from requirements |
| Failing to update tests when constraints change | Old tests give false failures or miss new branches | Maintain versioning and bidirectional traceability |

## 14. Checklist Before Finalizing Combination Design

- [ ] Parameters, value domains, types, and units are listed.
- [ ] Domain, dependency, exclusion, sum, ratio, and conditional constraints are identified.
- [ ] Each constraint has a clear expression and applicability scope.
- [ ] Valid combinations are separated from invalid and infeasible combinations.
- [ ] Undefined combinations are turned into clarification questions.
- [ ] Normal-flow test suite uses only constraint-satisfying combinations.
- [ ] Key constraints have negative tests that intentionally violate them.
- [ ] Negative tests prioritize isolating one constraint per test.
- [ ] Boundaries and intersections of multi-parameter constraints are tested.
- [ ] Constrained pairwise covers only feasible pairs in the valid domain.
- [ ] Multi-dimensional risks are not ignored simply because pairwise passes.
- [ ] Expected results verify safe rejection and no unintended data impact.
- [ ] Seeds or actual payloads are saved when auto-generated data triggers failure.
- [ ] Constraints and tests are linked to requirements, versions, and Risk IDs.
- [ ] Suites are reviewed when rules or contract versions change.

## Conclusion

Constraints determine which parameter combinations are valid, which must be rejected, and which fall outside test scope. Removing violating combinations from the normal-flow suite keeps test data meaningful; building dedicated negative tests verifies the system enforces constraints properly. By clearly modeling value domains, dependencies, joint limits, and version scopes, teams can apply constrained pairwise and other coverage techniques while protecting critical interactions.
