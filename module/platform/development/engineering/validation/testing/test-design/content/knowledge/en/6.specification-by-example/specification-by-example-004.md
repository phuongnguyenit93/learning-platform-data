# Choosing Examples That Express Rules Rather Than Over-Detailed UI Actions

## Objectives

A good specification helps readers understand what the system must do in specific situations. Concrete examples generally communicate rules far better than vague statements like "apply the appropriate promotional policy." However, if an example only lists every click, button location, or UI layout detail, the team can end up with lengthy documents that fail to clarify business logic.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, Specification by Example uses concrete examples agreed upon by business, development, and testing to clarify rules and convert them into test cases with inputs, expected results, and traceability. A valuable example should highlight decision conditions, relevant data, and observable outcomes. It must be specific enough to verify without locking into how a user interacts with a particular interface unless the UI itself is the test target.

This lesson explains how to select meaningful examples, separate business rules from UI click scripts, organize examples by rule groups, use tables and Gherkin, handle boundary and exception examples, and maintain links from examples to test cases.

## 1. What Is Specification by Example?

Specification by Example clarifies requirements through concrete examples of input data, conditions, and expected results. Examples are discussed and agreed upon before becoming the basis for design, development, and testing.

Instead of only writing:

> Eligible orders will receive free shipping.

The team proposes a concrete data example:

> A domestic delivery order has an eligible item value of 350,000 VND, the free-shipping code is active, and the customer belongs to an eligible group. When the code is applied, the order's shipping fee becomes 0.

Concrete examples force the team to clarify what "eligible" means, which value is compared, whether the code has time limits, and what outcome must be observed. If the team cannot agree on the result, it signals that the requirement is incomplete or ambiguous.

### 1.1. Examples Are More Than Sample Data

A sample dataset only shows what data the system was executed with. A specification example also states why that data matters and what outcome must occur under the rule.

| Element | Ordinary Sample Data | Specification Example |
|---|---|---|
| Input | Order value is 350,000 VND | Eligible item value after discounts is 350,000 VND; address in range; customer eligible |
| Rule | Not stated | Free-shipping code applies when all conditions are met |
| Action | Run the feature | Apply code to the order |
| Outcome | Save screenshot or note screen display | Code is accepted, shipping fee is 0, and total is recalculated per rules |
| Meaning | Shows what data a single run used | Illustrates and tests a traceable rule |

### 1.2. Examples Express Verifiable Rules

A good example typically demonstrates one or more of the following:

- Conditions that activate the rule.
- Values or states that determine the processing branch.
- Business outcomes accepted or rejected.
- Data or state that must change.
- Data or effects that must remain unchanged.
- Exceptions, limits, or interactions with other rules.

An example does not need to narrate the entire user journey. If a rule depends only on order value, delivery zone, and code status, those three factors should stand out in the example.

## 2. Choosing Examples That Express Rules Without Locking Into the UI

### 2.1. Describe Business Behavior First

A rule-focused description highlights conditions, decisions, and outcomes:

> When eligible item value reaches the minimum threshold and the delivery address is within the supported zone, the system accepts the free-shipping code if the code is valid and the customer is eligible. The order's shipping fee is set to 0.

This description can be tested via a web UI, mobile app, API, or service-level test. Its meaning holds steady even when UI presentation changes.

### 2.2. Avoid Describing Step-by-Step Actions Unrelated to the Rule

An overly UI-centric script might read:

> Open the home page, click the cart icon at the top right, scroll down, click the promo code box, enter `SHIPFREE`, click the green button, wait for the toast at the top right, and check the shipping fee line.

This may help UI testing or user guides, yet it fails to explain why the code is accepted, which conditions reject it, or how the order value is calculated. Moving a button forces edits to the script even though the business rule has not changed.

It can be written much more cleanly in behavioral terms:

> Given a domestic order with an eligible item value of 350,000 VND, an active `SHIPFREE` code, and an eligible customer. When the customer applies the code. Then the code is accepted, the shipping fee is 0, and the total is recalculated according to checkout rules.

If button position, color, accessibility, or display states need verification, create separate UI test cases and link them to corresponding UI requirements.

### 2.3. When Are UI Details Necessary?

UI details remain important when the UI itself is the behavior requiring verification, such as:

- A message must appear in a specific region or display approved wording.
- A field must be marked required and support keyboard or screen-reader navigation.
- A button must be disabled when conditions are not met.
- Users must clearly perceive processing, success, or error states.
- An interaction flow has explicit usability requirements, such as confirmation before deleting data.

In these cases, the UI is part of the requirement. Keep the verifiable details in UI examples without letting them obscure the underlying business rules.

## 3. Starting from Rules and Decision Questions

Before writing examples, identify which rule needs clarification. A helpful question is: "What causes the outcome to change?"

For a free-shipping code, the outcome may depend on:

- Eligible item value.
- Delivery address.
- Code validity period.
- Permitted customer group.
- Usage count of the code, if capped.

These factors are decision variables. Where the input box sits or what color the apply button is does not change acceptance rules, so exclude them from business examples unless UI requirements specify otherwise.

### 3.1. Splitting Compound Rules into Discussable Clauses

A sentence linking multiple conditions with "and", "or", and "if" can hide undefined branches. Split it into clauses:

1. Eligible item value must reach the threshold.
2. Delivery address must be within the supported zone.
3. Code must be active at the time of application.
4. Customer must belong to an authorized group.
5. Only when all mandatory conditions pass is the code accepted.
6. If any condition fails, the code is rejected according to confirmed messaging rules.

After splitting, check whether any condition depends on another or has exceptions. For example, some codes apply only to specific customer tiers with different order thresholds; in that case, separate examples are needed for each branch.

### 3.2. Defining Domain Terms

Align on terminology before writing many examples. "Order value", "item value", "total payable", and "eligible value" can be distinct quantities.

| Term | Meaning to Align On |
|---|---|
| Eligible item value | Portion of value used to evaluate the threshold per rules |
| Total discount | Sum of discounts in the confirmed application order |
| Shipping fee | Delivery charge before or after promotions—must be explicitly stated |
| Total payable | Final amount the customer must pay per billing rules |
| Active code | Code used within its defined time window and conditions |

Never use one term for multiple concepts. If the team has not yet defined how a quantity is computed, log a question for confirmation instead of picking an interpretation unilaterally.

## 4. Building an Example Set with Meaningful Coverage

One success example is not enough to specify a multi-condition rule. The example set must cover key decision branches, boundaries, and justifiable exceptions.

Suppose the illustrative rules are confirmed as follows:

- Code `SHIPFREE` applies to domestic delivery addresses.
- Eligible item value after item-level discounts must be at least 300,000 VND.
- The code must be active and the customer must belong to an authorized group.
- When all conditions are met, the shipping fee is 0.
- If any condition fails, the code is rejected and the existing shipping fee remains unchanged.

The examples below use these assumptions to illustrate the technique. Real projects must use approved business rules.

### 4.1. Representative Example for the Success Flow

| Address | Eligible Value | Code Active | Eligible Customer | Outcome |
|---|---:|---|---|---|
| Domestic | 350,000 VND | Yes | Yes | Code accepted; shipping fee is 0 |

This example proves a combination satisfying all conditions. It is a starting point, not the entire example suite.

### 4.2. Examples for Each Rejection Reason

| Example | Address | Eligible Value | Code Active | Eligible Customer | Outcome |
|---|---|---:|---|---|---|
| E-01 | Domestic | 250,000 VND | Yes | Yes | Rejected because threshold is not met |
| E-02 | Out of range | 350,000 VND | Yes | Yes | Rejected because address is out of range |
| E-03 | Domestic | 350,000 VND | No | Yes | Rejected because code is expired |
| E-04 | Domestic | 350,000 VND | Yes | No | Rejected because customer is not in an authorized group |

These examples isolate each rejection cause. When messages or handling differ by cause, separating examples helps verify clearly which branch executed.

### 4.3. Examples at Boundary Values

If the threshold is 300,000 VND and the comparison is greater than or equal to, the key examples are:

| Eligible Item Value | Outcome |
|---:|---|
| 299,999 VND | Rejected for being below threshold |
| 300,000 VND | Accepted if other conditions pass |
| 300,001 VND | Accepted if other conditions pass |

These three examples clarify the transition point between two value partitions. If the system supports fractional amounts or multiple currencies, confirm the smallest unit, precision, and rounding rules before choosing boundary data.

### 4.4. Examples for Multi-Condition Interactions

Testing each cause in isolation can miss interactions across conditions. A decision table identifies which combinations need examples:

| Condition | E-05 | E-06 | E-07 | E-08 |
|---|---|---|---|---|
| Domestic address | Yes | No | Yes | Yes |
| Value meets threshold | Yes | Yes | No | Yes |
| Code active | Yes | Yes | Yes | No |
| Eligible customer | Yes | Yes | Yes | Yes |
| Outcome | Accept | Reject out-of-range | Reject threshold | Reject expired |

Examples E-05 through E-08 show how each condition can decide the outcome. If the rules include message precedence, an example E-09 can deliberately fail multiple conditions simultaneously to verify which reason is displayed. Add such an example only when error precedence is part of the requirements.

### 4.5. Examples for State and Timing

For promo codes, state can vary over time or usage counts. Examples should pinpoint application timing:

- Code is valid immediately before expiration.
- Code at the exact moment of expiration.
- Code immediately after expiration.
- Code has reached its usage limit.
- Code is applied before expiration, but the order is confirmed afterward, if the rules distinguish those two timestamps.

Do not guess behavior at the exact expiration moment. Specifications must clearly state whether the interval includes endpoints, which time zone applies, and which timestamp governs the decision.

## 5. Writing Examples with Given–When–Then

Given–When–Then presents context, action, and outcome in a consistent structure.

- **Given:** required preconditions, data, and state.
- **When:** business-meaningful event or action.
- **Then:** observable outcomes and invariants that must hold.

Example:

```gherkin
Feature: Apply free-shipping code

  Scenario: Accept code when all conditions are met
    Given a domestic delivery order
    And the eligible item value is 350000 VND
    And code SHIPFREE is active
    And the customer belongs to an authorized group
    When the customer applies code SHIPFREE to the order
    Then the code is accepted
    And the order shipping fee is 0 VND
    And total payable is recalculated per rules
```

Rejection example:

```gherkin
  Scenario: Reject code when item value is below threshold
    Given a domestic delivery order
    And the eligible item value is 299999 VND
    And code SHIPFREE is active
    And the customer belongs to an authorized group
    When the customer applies code SHIPFREE to the order
    Then the code is rejected for not meeting the item value threshold
    And the shipping fee remains unchanged
```

The steps above describe the business action "apply code." How the code is typed on a web page or sent in an API request belongs in the corresponding automation layer. That allows the same example to execute across multiple interfaces or test layers while preserving its meaning.

### 5.1. Avoid Turning Given–When–Then into Click Scripts

Given–When–Then does not automatically make a scenario a good specification. Writing "Given on home page, When click button X, Then click button Y" still describes only UI interactions.

Use business-language action names such as "confirm order", "reserve stock", "apply promotion", "approve request", or "issue refund." Include UI interactions in examples only when the UI itself is the required test target.

### 5.2. Each Scenario Should Have One Clear Purpose

One scenario should illustrate a single rule or a single decision branch with a consistent outcome. Avoid cramming multiple unrelated actions into a long scenario. When a scenario verifies multiple independent outcomes, root-cause analysis and requirement linking become harder.

You can use `Scenario Outline` when multiple datasets verify the same rule and differ only in input values:

```gherkin
  Scenario Outline: Decide code eligibility by item value
    Given the order has an eligible item value of <item_value> VND
    And all other code conditions are met
    When the customer applies code SHIPFREE
    Then the code application result is <result>

    Examples:
      | item_value | result   |
      | 299999     | Rejected |
      | 300000     | Accepted |
      | 300001     | Accepted |
```

An Outline fits when the same behavioral structure is checked with varying data. If each row represents a branch with different preconditions or side effects, use separate scenarios for readability and traceability.

## 6. Using Example Tables with Multiple Input Variables

When a rule depends on multiple variables, an example table is often easier to read than repeated scenarios. A good table has clear column names, concrete values, and verifiable outcomes.

### 6.1. Decision Tables

A decision table represents combinations of conditions and outcomes. It is especially useful when conditions combine with "and", "or", or precedence rules.

For example, suppose a request is approved when the submitter has permission, documentation is complete, and the amount is within the limit:

| Rule | Has Permission? | Docs Complete? | Within Limit? | Outcome |
|---|---|---|---|---|
| D-01 | Yes | Yes | Yes | Approve |
| D-02 | No | Yes | Yes | Reject for missing permission |
| D-03 | Yes | No | Yes | Request additional documents |
| D-04 | Yes | Yes | No | Escalate approval level |
| D-05 | No | No | No | Reject per confirmed priority rule |

Rule D-05 has a specific expected result only if the product defines priority order when multiple conditions fail. If not yet defined, it becomes an open business question to resolve.

### 6.2. Input and Output Tables

For calculation rules, tables can display inputs and outcomes directly:

| Quantity | Unit Price | Confirmed Discount | Expected Pre-Tax Total |
|---:|---:|---:|---:|
| 1 | 100,000 | 0% | 100,000 |
| 2 | 100,000 | 0% | 200,000 |
| 5 | 100,000 | 10% | 450,000 |

This is an illustrative formatting example. In real projects, specify discount order, taxes, fees, currency units, and rounding rules. Do not put calculated outcomes into a table without a source formula.

### 6.3. Keep Tables Concise and Meaningful

Do not put every possible data combination into a massive table. Select rows that clarify:

- Each significant input partition.
- Threshold boundary points.
- Each decision branch.
- High-risk interactions.
- Confirmed exceptions.

If a table has too many variables, split it into tables by rule or condition group. Name columns using business-domain terms rather than generic names like `input1`, `flag2`, or `resultX`.

## 7. Selecting Good Examples: Evaluation Criteria

A useful example has the following characteristics:

1. **Concrete:** uses specific data, states, and conditions.
2. **Representative:** clarifies a meaningful rule or branch.
3. **Discriminating:** changing a key condition changes the outcome per the rule.
4. **Observable:** the outcome can be verified through an appropriate UI, API, data store, or event.
5. **Sourced:** links back to a confirmed requirement or rule.
6. **Concise:** retains only the details needed to understand and verify the rule.
7. **Consistent:** aligns with other examples and rules.
8. **Maintainable:** avoids coupling to volatile implementation details that are not part of requirements.

### 7.1. Overly Generic Example

> When an order is valid, the system processes it successfully.

Problem: neither "valid" nor "successfully" has a verifiable definition.

### 7.2. Overly UI-Detailed Example

> The user clicks the green button in the bottom corner, waits three seconds, and clicks the confirm icon.

Problem: describes position and wait times without stating business conditions, data, or guaranteed outcomes.

### 7.3. Rule-Expressive Example

> When available inventory for the SKU is 5 and a request asks to reserve 6 units, the system rejects the request and the reserved quantity remains unchanged.

Strengths: includes initial state, decisive input, processing branch, and observable outcome.

### 7.4. Invariant-Checking Example

> When two concurrent requests try to reserve the last remaining seat, at most one request is accepted and that seat cannot be linked to two active reservations.

Strengths: tests an invariant across concurrent interactions without depending on which request receives the response first if the specification defines no ordering.

## 8. Collaborative Process to Align on Examples

Specification by Example works when people who understand the business, builders, and testers examine examples together. The goal is to catch divergent interpretations before they become bugs in code or test cases.

### Step 1: Select a Rule to Clarify

Choose a rule with multiple possible interpretations, significant business impact, or frequent defects. Do not start by writing dozens of examples for an entire feature.

### Step 2: Propose Success and Failure Examples

Business experts provide normal cases and exceptions. Developers highlight technical conditions or relevant states. Testers probe boundary values, invalid data, and side effects.

### Step 3: Discuss Discrepancies

Focus on examples where participants predict different outcomes. These usually signal unclear rules. Log open questions and who is authorized to decide.

### Step 4: Finalize Terms and Outcomes

Agree on data, conditions, actions, expected results, and source rules. Do not finalize an example while participants still interpret terms or decision conditions differently.

### Step 5: Convert Examples into Test Cases

Attach example IDs, requirement IDs, data, preconditions, actions, and expected results. Determine the appropriate execution layer: unit, component, API, integration, or UI.

### Step 6: Maintain Examples When Rules Change

When requirements change, locate impacted examples and update expected results. If an example is no longer valid, mark it superseded or retired per document control; never leave two conflicting examples both treated as current specifications.

## 9. From Examples to Test Cases and Automation

An example can become a manual test case, an automated test, or both. However, keep the example separate from its execution mechanism to avoid locking the specification into a tool.

### 9.1. Test Case Structure Derived from an Example

| Field | Content |
|---|---|
| Example ID | Stable example identifier |
| Requirement ID | Source acceptance criterion or rule ID |
| Objective | Rule or branch to verify |
| Given | Initial data and state |
| When | Business action |
| Then | Outcomes and invariants to check |
| Test layer | Unit, component, API, integration, or UI |
| Evidence | Appropriate response, data record, event, or screenshot |

### 9.2. Keeping the Automation Layer Separate from Examples

A business example may say "the customer applies a code." Web automation can execute this by typing into the input box, clicking a button, and reading the result. An API test suite can send a request. Both implementations verify the same business example.

If the button moves, only the UI automation layer needs updating. If the order-value threshold changes, the example and test cases built on that rule must be reviewed.

### 9.3. Choosing Test Layers Based on the Question

| Question to Verify | Typical Suitable Layer |
|---|---|
| Does the pricing formula work correctly at boundary values? | Unit or component |
| Does the code-application API comply with its contract? | API or contract test |
| Do data and state update consistently across services? | Integration |
| Do users receive the right message and state in the interface? | UI or end-to-end |

There is no need to run every example through the UI if the goal is only to check calculation rules. Testing at the right layer is typically faster and pinpoints defect causes more clearly. Cross-system flows still need integration or end-to-end tests to verify components connect properly.

## 10. Managing Examples, Changes, and Traceability

Examples are part of the specification, so manage them as lifecycle artifacts.

### 10.1. Assigning IDs and Sources

Give examples stable IDs and link them to source rules. For example:

| Example ID | Requirement / Rule ID | Description |
|---|---|---|
| EX-SHIP-01 | AC-SHIP-01 | Code accepted when all conditions pass |
| EX-SHIP-02 | BR-SHIP-02 | Rejected when value is below threshold |
| EX-SHIP-03 | BR-SHIP-03 | Rejected when address is out of range |
| EX-SHIP-04 | BR-SHIP-04 | Rejected when code is expired |
| EX-SHIP-05 | BR-SHIP-05 | Exact threshold value is accepted |

These IDs are illustrative. Follow project conventions and record source versions.

### 10.2. Assessing Impact When Changes Occur

When the free-shipping threshold rises from 300,000 to 350,000 VND, the team needs to locate:

- Examples with values 299,999, 300,000, and 300,001 VND.
- Success examples currently using 350,000 VND or higher.
- Related test cases and automation data.
- Documents or decision tables describing the threshold.

Examples below the new threshold may change outcomes. Examples at 350,000 VND or above may retain their previous outcomes if other conditions remain unchanged. Traceability lets the team pinpoint the exact update scope.

### 10.3. Avoiding Duplicates and Obsolete Examples

Multiple examples may test the same rule without adding coverage. Before adding a new example, identify which uncovered data partition, branch, or risk it represents. If there is no difference in conditions or outcomes, consider reusing existing examples or tabular data.

When rules change, record the status of old examples and link to replacement examples. Do not erase historical trails if the team needs to know which rules past test cases were based on.

## 11. Common Mistakes When Writing Specifications by Example

| Mistake | Consequence | Fix |
|---|---|---|
| Only success examples | Fails to clarify rejection conditions and exceptions | Add negative examples and key decision branches |
| Examples describing only UI clicks | Fragile on layout changes; rules stay ambiguous | Describe conditions, business actions, and outcomes first |
| Using generic data | Cannot calculate or determine outcomes | Use concrete values, states, and timestamps |
| Combining multiple rules in one scenario | Hard to tell which rule caused a failure | Split by branch or verification objective |
| Missing boundary examples | Misses off-by-one defects at condition transitions | Select values just below, at, and just above boundaries |
| Inconsistent terminology | Readers interpret the same quantity differently | Build a business-domain glossary |
| Guessing unspecified behavior | Examples become unapproved requirements | Log questions and wait for owner confirmation |
| Scenarios tied to selectors or button positions | Specification locked into one interface | Move execution details to automation or separate UI tests |
| Not linking examples to requirements | Hard to update when rules change | Attach Example ID, Requirement ID, and version |
| Overly large example tables | Hard to follow branches and maintain | Split by rule and keep only meaningful combinations |

## 12. Checklist Before Finalizing an Example Set

- [ ] Each example clarifies a specific rule or decision branch.
- [ ] Conditions, data, actions, and outcomes are stated clearly.
- [ ] Business terminology is used consistently.
- [ ] Success, rejection, and key exception examples are included.
- [ ] Boundary values and time states are considered where relevant.
- [ ] Multi-condition interactions are clarified via examples or decision tables.
- [ ] Expected results are observable and independently verifiable.
- [ ] UI details appear only when the UI is part of the requirement.
- [ ] Each example links to a source requirement or rule.
- [ ] Ambiguities, assumptions, and conflicts are documented.
- [ ] Examples can be converted into test cases at the right test layer.
- [ ] Duplicate or obsolete examples are identified and managed.

A well-crafted set of examples makes rules concrete and discussable. Readers can inspect data and outcomes to see which conditions drive behavior, while the team can turn examples into test cases without having to guess business intent later.
