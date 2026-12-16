# Testing Discount, Fee, or Authorization Policies with Decision Tables

In **VALIDATION_TESTING_TEST_DESIGN**, many behaviors depend simultaneously on several business conditions. An order may be discounted based on membership tier, promo code, and product category. A shipping fee may depend on zone, weight, and shipping method. Refund permission may depend on identity, role, transaction status, and processing deadline. Writing each condition as separate isolated tests can miss how conditions interact with each other.

A decision table organizes conditions and actions into clear rules. Each rule column describes a combination of conditions and the corresponding actions. From the table, designers can identify cases to test, detect missing or conflicting combinations, and link test cases to source rules.

After this lesson, learners will be able to:

- Distinguish conditions, actions, and rules in a decision table.
- Turn discount, fee, or authorization policies into structured tables.
- List condition combinations and identify infeasible combinations.
- Use Yes/No and "don't care" notation properly.
- Simplify tables while retaining full behavior and traceability.
- Convert each meaningful rule into test cases with concrete inputs and expected results.
- Detect missing, overlapping, conflicting rules or unclear precedence order.

## 1. What is a decision table?

A decision table is a way of representing a set of business rules through input conditions and corresponding actions. A table typically has four parts:

| Part | Content | Role |
|---|---|---|
| Condition stub | List of conditions | States factors that can affect the decision |
| Condition entries | Value of each condition in each rule | Defines the condition combination |
| Action stub | List of actions or outcomes | States what the system must do |
| Action entries | Actions applied in each rule | Defines the outcome for that combination |

Each column is a rule. A rule states which actions the system must execute when the conditions in the column are satisfied together.

Simple example:

| Condition / Action | R1 | R2 |
|---|---|---|
| Is customer a Gold member? | Yes | No |
| Does order value meet minimum? | Yes | Yes |
| Apply member discount? | Yes | No |

R1 and R2 are two different rules. If one only states "members get a discount", readers do not know whether the order value condition has any effect. A decision table forces conditions and outcomes to be presented together.

### When should decision tables be used?

Decision tables are suitable when:

- Outcomes depend on multiple Boolean conditions or data partitions.
- There are multiple valid combinations to distinguish.
- Policies contain exceptions, combined conditions, or precedence order.
- The team needs to demonstrate all important combinations were considered.
- Rules can be converted directly into test cases.

Typical examples include applying promotions, calculating fees, determining permissions, approving applications, warranty conditions, setting limits, and handling statuses based on multiple criteria.

### When is a decision table not the primary tool?

- If behavior is primarily a sequence of steps and loops, a flow model may be easier to understand.
- If the goal is to test state transitions over time, a state model is better suited.
- If there is only one numeric field with one limit, equivalence partitioning and boundary values may be simpler.
- If behavior depends on multiple concurrent events or complex timing, combine tables with flow or state models.

A decision table can still complement these models to describe conditions at a specific decision point.

## 2. Distinguishing conditions and actions

Before building a table, classify information properly.

**Conditions** are factors evaluated to select a rule:

- Does the customer have Gold tier?
- Is the promo code still valid?
- Does the product belong to the eligible list?
- Has the transaction been paid?
- Does the user have refund permission?
- Is the delivery address inside the supported zone?

**Actions** are outcomes the system must perform:

- Apply a discount amount.
- Calculate shipping fee.
- Allow or reject an operation.
- Update status.
- Create or not create a record.
- Send a notification or record a rejection reason.

Do not put actions into the condition section. For example, "order receives discount" is an action or outcome, not a condition. "Order meets minimum" is the condition.

### Writing evaluable conditions

Conditions should have clear values, such as Yes/No, True/False, or a defined partition. Avoid phrases without criteria:

- "Good customer?"
- "Large enough order?"
- "Valid transaction?"

Replace them with determinable conditions:

- "Does customer have Gold tier?"
- "Is merchandise value greater than or equal to 500,000 VND?"
- "Is transaction in Paid status?"

If a condition has multiple levels such as Basic/Advanced/Enterprise account types, use mutually exclusive partitions or build separate tables by account type. Do not force multi-value conditions into Yes/No if doing so loses business differences.

### Writing verifiable actions

Actions should describe concrete outcomes. "Process order" is too broad. It can be split into:

- Calculate discount per policy.
- Update total payable amount.
- Create a discount line item.
- Keep shipping fee unchanged.

Each action needs a corresponding expected result in a test case. If policy requires not modifying data when rejected, "keep order state unchanged" is also an action/outcome to record.

## 3. Notation and rule structure

For Boolean conditions, commonly used symbols are:

- **Yes / Y / T:** condition is true.
- **No / N / F:** condition is false.
- **–:** condition does not matter for that rule.

The "–" symbol is usually called *don't care*. It means the condition's value does not affect the action in the rule under consideration. It does not mean missing data, undefined data, or that the designer does not know the value.

For example, if the user is not logged in, a refund request is always rejected without needing to check role or transaction status to decide whether to allow it. In that case, post-login conditions can be written as "–" in the rejection rule for unauthenticated users.

### Each column is a rule

Assign IDs R1, R2, R3... to columns. These IDs should remain stable for referencing in test cases, coverage reports, and requirement traceability.

If a rule has multiple actions, record all relevant actions. Do not record only the primary action while omitting side effects like status updates, record creation, or notification emission.

### Distinguishing "No" from "don't care"

Suppose the condition is "Does user have refund permission?":

- **No:** it is established that the user lacks permission.
- **–:** permission does not need checking to decide the outcome in that rule, such as when the user is unauthenticated.

These two values carry different meanings. Confusing them can cause test cases to miss an important authorization branch.

## 4. Process for building a decision table

### Step 1: Define the decision scope

Choose a policy or decision point with clear inputs and outcomes. State scope, subject, and rule version. Avoid merging multiple independent decisions into an oversized table.

Example: this table decides the discount amount for a cart; promo-code validation and shipping-fee calculation can be described in other tables or tests if they have their own rules.

### Step 2: List conditions

Read requirements, business rules, and acceptance criteria. Record every condition that can alter the outcome. For each condition, determine:

- Data source.
- Type or value set.
- How true/false is evaluated.
- Relationships with other conditions.
- Which cases cannot occur.

### Step 3: List actions

Record outcomes the system can produce. Include primary actions, secondary actions, and prohibited effects when they fall within policy scope.

### Step 4: List condition combinations

With n independent Boolean conditions, the theoretical number of combinations is \(2^n\). For example, 3 conditions yield 8 combinations; 4 conditions yield 16 combinations.

This is the theoretical number of combinations before applying business constraints. Some combinations may be infeasible, or multiple combinations may share the same actions and can be reduced using "–".

### Step 5: Determine actions for each combination

For each column, determine what the system must do. If actions are unknown because requirements are unclear, record a clarification question. Never fill cells by guessing.

### Step 6: Check completeness and consistency

Ensure every valid combination in scope has a rule. Verify no two rules match simultaneously with conflicting actions, unless a defined precedence mechanism exists.

### Step 7: Simplify in a controlled manner

Merge columns when actions are identical and differences in conditions do not affect outcomes within the scope under consideration. Use "–" for don't care conditions. Retain rule IDs and trails so original combinations can be traced back.

### Step 8: Convert rules into test cases

Every rule with distinct actions must be covered by at least one appropriate test. Choose representative data, preconditions, operations, and expected results. Add boundary value tests for numeric or date conditions when thresholds exist.

## 5. Primary example: decision table for a discount policy

Suppose a store has a confirmed illustrative policy:

- Gold customers receive 10% off eligible merchandise value, capped at 100,000 VND.
- Valid promo codes give 5% off eligible merchandise value.
- If both membership discount and promo code apply, only the larger discount is used; they do not stack.
- If merchandise is ineligible for promotions, neither discount applies.
- Shipping fee is excluded from the discount base and is not discounted.

To focus on the discount-application decision, the condition "valid promo code entered" means the code has passed validation and can be applied. Invalid or expired codes are tested separately in the code-validation flow.

### Identifying conditions and actions

Conditions:

- C1: Does customer have Gold tier?
- C2: Is a valid promo code entered?
- C3: Is merchandise in cart eligible for promotion?

Actions:

- A1: Apply 10% member discount, capped at 100,000 VND.
- A2: Apply 5% promo code discount.
- A3: If both discounts apply, choose the larger amount, do not stack.
- A4: Apply no discount when merchandise is ineligible.
- A5: Do not discount shipping fee.

### Reduced decision table

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| **Conditions** | | | | | |
| C1. Gold customer? | Yes | Yes | No | No | – |
| C2. Valid promo code? | Yes | No | Yes | No | – |
| C3. Eligible merchandise? | Yes | Yes | Yes | Yes | No |
| **Actions** | | | | | |
| A1. Calculate 10% member discount, max 100,000 | Yes | Yes | No | No | No |
| A2. Calculate 5% promo code discount | Yes | No | Yes | No | No |
| A3. Pick larger if both present | Yes | No | No | No | No |
| A4. Apply no discount | No | No | No | Yes | Yes |
| A5. Keep shipping fee unchanged | Yes | Yes | Yes | Yes | Yes |

R1 covers the case where both discounts are valid. The system computes each amount and picks the larger one. R2 has only member discount. R3 has only promo code discount. R4 applies no promotion. R5 merges all cases where merchandise is ineligible, because membership tier and valid code do not alter the discount decision then.

The "–" symbol in R5 is intentional: when merchandise is ineligible, Gold status and promo code do not affect the discount outcome. This does not replace testing separately whether an entered code is valid.

### Calculating expected results for each rule

Suppose eligible merchandise value is 800,000 VND and shipping fee is 40,000 VND:

| Rule | Conditions | Calculation | Expected result |
|---|---|---|---|
| R1 | Gold, valid code, eligible items | Member: 80,000; code: 40,000; pick 80,000 | Total payable 760,000 VND |
| R2 | Gold, no valid code, eligible items | 10% × 800,000 = 80,000 | Total payable 760,000 VND |
| R3 | Not Gold, valid code, eligible items | 5% × 800,000 = 40,000 | Total payable 800,000 VND |
| R4 | Not Gold, no valid code, eligible items | No discount | Total payable 840,000 VND |
| R5 | Ineligible items | No discount applied | Total payable 840,000 VND |

In R1, the 80,000 VND discount is chosen rather than stacking 80,000 and 40,000. The 40,000 VND shipping fee is added intact to total payable.

Checking the discount cap as well: if merchandise value is 1,500,000 VND, the raw member discount is 150,000 VND, yet the applied amount is capped at 100,000 VND. If the promo code gives 5%, equivalent to 75,000 VND, R1 still picks the 100,000 VND member discount. This test checks the formula inside action A1, complementing combination coverage.

### Converting rules into test cases

| Test ID | Rule | Key inputs | Expected result |
|---|---|---|---|
| TC-DT-DIS-01 | R1 | Gold; valid code; eligible items; item value 800,000; shipping 40,000 | Discount 80,000, do not stack 40,000 from code; total 760,000 VND |
| TC-DT-DIS-02 | R2 | Gold; no valid code; eligible items; item value 800,000 | Discount 80,000; total 760,000 VND |
| TC-DT-DIS-03 | R3 | Not Gold; valid code; eligible items; item value 800,000 | Discount 40,000; total 800,000 VND |
| TC-DT-DIS-04 | R4 | Not Gold; no valid code; eligible items; item value 800,000; shipping 40,000 | No discount; total 840,000 VND |
| TC-DT-DIS-05 | R5 | Gold or not Gold; with or without code; ineligible items | No discount; shipping fee unchanged |
| TC-DT-DIS-06 | R1, action A1 cap | Gold; valid code; eligible items; item value 1,500,000; shipping 40,000 | Member discount capped at 100,000; compared with 75,000 code and 100,000 chosen |

TC-DT-DIS-06 is an additional test for the cap of the discount formula, not a new combination rule. It can be linked simultaneously to R1 and the requirement defining the cap.

## 6. Example: decision table for refund permissions

Decision tables are especially useful for authorization policies because outcomes often depend on multiple conditions. Suppose the illustrative rules are:

- The user must be authenticated.
- Only roles with refund permission may execute it.
- The transaction must be in Paid status.
- The request must be within the refund time limit.

Conditions:

- C1: Is user authenticated?
- C2: Does user have refund permission?
- C3: Is transaction paid?
- C4: Is request still within time limit?

Actions:

- A1: Allow refund request.
- A2: Reject request.
- A3: Do not modify balance or transaction state.
- A4: Record rejection reason per policy.

### Reduced decision table by blocking conditions

| Condition / Action | R1 | R2 | R3 | R4 | R5 |
|---|---:|---:|---:|---:|---:|
| **Conditions** | | | | | |
| C1. User authenticated? | No | Yes | Yes | Yes | Yes |
| C2. Has refund permission? | – | No | Yes | Yes | Yes |
| C3. Transaction paid? | – | – | No | Yes | Yes |
| C4. Within time limit? | – | – | – | No | Yes |
| **Actions** | | | | | |
| A1. Allow refund | No | No | No | No | Yes |
| A2. Reject request | Yes | Yes | Yes | Yes | No |
| A3. Keep state/balance unchanged | Yes | Yes | Yes | Yes | No |
| A4. Record rejection reason | Unauthenticated | Missing permission | Unpaid | Expired | – |

R1 checks authentication. Since the user is unauthenticated, role and transaction status do not need evaluation to decide whether to permit. R2 checks permission after authentication. R3 checks transaction status. R4 checks time limit. Only R5 satisfies all conditions and is allowed to refund.

Using "–" relies on the policy that the system rejects immediately upon hitting the first blocking condition. If the product must return all rejection reasons simultaneously, later conditions cannot be skipped; the table must be expanded to represent those combinations and corresponding reason sets.

### Representative test cases

| Test ID | Rule | Setup | Operation | Expected result |
|---|---|---|---|---|
| TC-DT-REF-01 | R1 | Unauthenticated session | Submit refund request | Reject authentication; do not alter transaction or balance |
| TC-DT-REF-02 | R2 | Authenticated, lacks permission; transaction paid and within limit | Submit refund request | Reject due to missing permission; do not refund |
| TC-DT-REF-03 | R3 | Authenticated, has permission; transaction unpaid | Submit refund request | Reject due to transaction status; do not alter balance |
| TC-DT-REF-04 | R4 | Authenticated, has permission; transaction paid but past deadline | Submit refund request | Reject due to expired deadline; do not create refund transaction |
| TC-DT-REF-05 | R5 | Authenticated, has permission; transaction paid and within limit | Submit valid refund request | Allow refund per specified amount and status |

R5 needs additional concrete expectations for amount, refund transaction ID, final state, and audit event if specified by requirements. The decision table defines the branch; the test case details data and observable results.

## 7. Applying decision tables to fee calculation policies

Fees often depend on multiple factors such as zone, weight, dimensions, shipping method, and service type. A decision table helps separate fee-calculation conditions from actions applying a fee rate or rejecting service.

For example, suppose:

- Express shipping is supported only in the inner city.
- Standard shipping is supported in both inner-city and suburban zones.
- Packages must weigh no more than 20 kg.
- Exact fees are looked up from an approved rate card.

A policy-level decision table might look like:

| Condition / Action | R1 | R2 | R3 | R4 | R5 | R6 |
|---|---:|---:|---:|---:|---:|---:|
| Zone is inner city? | Yes | Yes | No | No | No | No |
| Zone is suburban? | – | – | Yes | Yes | No | No |
| Express shipping selected? | Yes | No | Yes | No | Yes | No |
| Weight does not exceed 20 kg? | Yes | Yes | Yes | Yes | Yes | Yes |
| **Actions** | | | | | | |
| Allow shipping method | Express | Standard | Reject express | Standard | Reject zone | Reject zone |
| Calculate fee | Per express rate card | Per standard rate card | No express fee charged | Per standard rate card | No fee charged | No fee charged |

R1 and R2 are the two options in the inner city; R3 and R4 are the two options in the suburban zone. R5 and R6 describe unsupported zones. Cases where weight exceeds 20 kg form a separate rejection rule, applying regardless of zone and shipping method if policy states so. A blocking rule can be represented with weight-exceeds-limit and other conditions set to "–".

When writing tests, use specific price data from the approved rate card. Do not invent fee amounts if requirements have not supplied them. Besides the fee amount, verify allowed methods, estimated delivery time, and that no order is created when a request is rejected.

## 8. Completeness, consistency, and table reduction

A useful decision table needs to cover possible in-scope combinations and must not produce conflicting actions.

### Checking completeness

Completeness means every valid combination in scope is handled by at least one rule. For a Boolean table with n independent conditions, there are \(2^n\) theoretical combinations. Compare existing columns with that set of combinations after excluding business-infeasible combinations.

If combinations remain without rules, the system may have unspecified behavior. Log a question or add rules after the business owner confirms.

### Checking consistency

Consistency means one combination does not simultaneously match two rules with conflicting actions, unless a clear priority order exists.

For example, the same combination having both "allow refund" and "reject due to expired deadline" is a conflict if there is no priority rule. Define mutual-exclusion conditions or evaluation order.

### Identifying infeasible combinations

Some conditions cannot be true together due to data constraints:

- Transaction is unpaid yet already successfully refunded.
- Account has not been created yet already has a transaction balance.
- Product is discontinued yet marked eligible for a campaign restricted to active products.

There is no need to create functional tests for every unoccurred combination if the system cannot receive them and no contract requires handling them. However, if an API can receive inconsistent data or stored data can be corrupted, test rejection and integrity protection.

### Reducing with "don't care"

Multiple columns can be replaced by one rule with "–" when omitted conditions do not alter actions.

For example, if all unauthenticated users are denied refunds, there is no need to list every role and transaction status separately for this branch. R1 in the authorization table reduced those combinations.

Reduce only when:

- Actions are identical across all merged values.
- There are no messages, logs, or side effects needing distinction.
- Priority order requirements are not obscured.
- The reduced rule can be traced back to the source combinations.

### Checking precedence and application order

Some policies have multiple true conditions where actions are ordered:

- Apply member discount first or promo code first?
- Check permissions first or transaction status first?
- If multiple fees apply, which fee is waived or capped?

If outcomes depend on order, state it explicitly in rules and the table. Do not infer order from row ordering. If the system must return only one rejection reason, priority rules must be confirmed. If the system returns all reasons, the table needs to represent the set of reasons rather than just one.

## 9. From decision tables to test cases

Every rule with distinct actions must be covered by test cases. One rule may need multiple tests if there are boundary values, formulas, states, or additional risks.

Conversion workflow:

1. Select a rule column.
2. Translate condition values into preconditions and input data.
3. Identify the operation triggering the decision.
4. Translate each action into observable expected results.
5. Check both side effects and prohibited effects.
6. Tag Rule ID, Requirement ID, and Risk ID on the test case.
7. Add boundary cases for numeric, date, or threshold conditions.

### Test case template from a rule

~~~text
Test ID:
Rule ID:
Test name:
Objective:
Source requirement:

Preconditions:
- Condition 1:
- Condition 2:
- Initial state:

Input data:
- Value:
- Unit / format:

Steps:
1.
2.

Expected result:
- Primary action:
- Value or fee:
- State:
- Created/updated data:
- Effects that must not occur:
~~~

Not every rule needs a separate test if merged rules share identical behavior and the "–" conditions have been verified. However, retain evidence that the merged combinations are genuinely equivalent within scope.

## 10. Decision table coverage

Coverage can be evaluated at multiple levels:

- **Rule coverage:** each necessary rule column has at least one executed test.
- **Condition coverage:** each condition has been tested at both Yes and No values when feasible.
- **Action coverage:** each important action has been triggered at least once.
- **Combination coverage:** important condition combinations have been tested, including high-risk interacting combinations.
- **Exception coverage:** rejection, non-applicable, data-preservation, or error-handling rules have been tested.

Rule coverage does not automatically guarantee every value in each partition was tested. If a condition contains thresholds, combine boundary values. If there are multiple categorical values, verify appropriate equivalence partitions.

### Traceability matrix example

| Rule ID | Key conditions | Test ID | Required evidence |
|---|---|---|---|
| R1 | Gold + valid code + eligible items | TC-DT-DIS-01 | Larger discount chosen, not stacked |
| R2 | Gold + no code + eligible items | TC-DT-DIS-02 | Member discount correct |
| R3 | Not Gold + valid code + eligible items | TC-DT-DIS-03 | Code discount correct |
| R4 | Not Gold + no code + eligible items | TC-DT-DIS-04 | No discount |
| R5 | Ineligible items | TC-DT-DIS-05 | No discount, shipping fee unchanged |

When a rule changes, related test cases can be found directly via Rule ID. If conditions are added or removed, re-review combination counts and affected columns.

## 11. Common mistakes when using decision tables

| Mistake | Consequence | Improvement |
|---|---|---|
| Omitting a condition affecting the decision | Table does not fully cover the policy | Cross-check requirements, rules, and exceptions |
| Placing actions in the condition section | Unclear what triggers outcomes | Separate condition stub and action stub |
| Using "–" as an unknown value | Hides undetermined data | Use only when the condition truly has no impact |
| Grouping combinations with different actions | Misses business branches | Split rules by outcome |
| Simplifying too early | Loses trace back to original combinations | Build full table before simplifying |
| Not documenting priority rules | Two actions may conflict | Confirm order or define combined outcome |
| Failing to exclude infeasible combinations | Creates meaningless tests or wrong expectations | Document constraints and exclusion reasons |
| Testing only the primary action | Misses state, data, and side effects | Add expectations for relevant effects |
| Not linking Rule IDs to tests | Hard to prove coverage | Maintain a traceability matrix |
| Treating decision tables as enough for boundary values | Misses bugs right at numeric or date thresholds | Combine partitioning and boundary value testing |

## 12. Checklist before approving a decision table

- [ ] Decision scope and rule sources are defined.
- [ ] Conditions are separated from actions.
- [ ] Each condition has evaluable values or partitions.
- [ ] Each action describes a verifiable outcome.
- [ ] Feasible condition combinations are listed or explained.
- [ ] Each rule has a stable identifier.
- [ ] Yes/No and "–" symbols are used with accurate meaning.
- [ ] No valid combination is left blank.
- [ ] No two conflicting rules apply together without clear precedence.
- [ ] Infeasible combinations have exclusion reasons.
- [ ] Simplification does not lose behavior or traceability trails.
- [ ] Boundary values of numeric/date conditions have additional tests.
- [ ] Each important rule links to test cases and expected results.
- [ ] Side effects, states, and unchanged data are tested when relevant.

## Conclusion

Decision tables help convert multi-condition policies into rules that can be read, reviewed, and tested. By clearly separating conditions and actions, checking completeness and consistency, using "don't care" in a controlled manner, and linking Rule IDs to test cases, teams can detect missed or conflicting combinations. Combining decision tables with boundary values and risk-based testing increases meaningful coverage for discount, fee calculation, and authorization policies.