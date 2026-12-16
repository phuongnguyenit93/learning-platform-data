# Discovering Business Rules Through Concrete Examples

## Learning Objectives

After completing this lesson, you will be able to use concrete examples to discover, express, and confirm business rules; collaborate with business, development, and testing roles to build a shared understanding; turn confirmed examples into testable specifications; and maintain traceability from rules to test cases and execution results.

## 1. What Is Specification by Example?

**Specification by Example** is a practice for clarifying requirements using concrete examples that show how a system must behave in different situations. Instead of describing rules only in abstract prose, the team works together to propose input data, conditions, and expected results to verify whether everyone understands the same rule.

A statement like "eligible orders qualify for free shipping" sounds clear, yet leaves many questions open: is eligibility based on item value or the order total? Does it apply to every region? Does an order at the exact threshold qualify? Is the value calculated before or after discounts? Concrete examples bring those questions into discussion.

For example, the team might propose a situation: "An order in region A has an item value of 500,000 VND. What is the standard shipping fee?" When a business representative answers, the team has a basis to verify whether the threshold rule includes 500,000 VND. A follow-up example at 499,999 VND clarifies the other side of the boundary.

Examples do more than illustrate an already-known rule. They also expose missing rules, ambiguous terminology, exceptions, contradictions, and condition combinations that a general description fails to capture.

In test design, confirmed examples can become:

- Readable business specifications that can be cross-checked.
- Datasets paired with expected results for test cases.
- A foundation for creating decision tables, scenarios, or automated test suites.
- Traceability evidence from requirements to rules and execution results.

## 2. Why Do Concrete Examples Help Discover Rules?

Natural language often compresses many assumptions into a single sentence. Different stakeholders may use the same term while meaning different things. Examples force participants to state data, conditions, and outcomes explicitly, exposing differences in understanding.

There are four main benefits:

1. **Clarifying terminology:** replacing a vague phrase like "large order" with a verifiable value and threshold.
2. **Discovering boundaries:** comparing cases below, equal to, and above a limit.
3. **Exploring interactions:** combining multiple conditions to see which rule applies when they occur together.
4. **Creating verifiable criteria:** an outcome such as "shipping fee is 0 VND" is clearer than "free shipping".

Examples also keep discussions among business, development, and testing focused on actual system behavior. Business representatives confirm intent and policy; developers point out technical conditions and impacts; testers look for boundary cases, exceptions, and ways to verify outcomes. Each role contributes a perspective to the same specification.

## 3. Distinguishing Examples, Rules, Scenarios, and Test Cases

These concepts are closely related but serve different purposes.

| Element | Role | Example |
|---|---|---|
| Business rule | States the principle governing behavior. | Orders in region A with an item value of 500,000 VND or more receive free standard shipping. |
| Concrete example | Data and outcome that illustrate or test a rule. | Region A, item value 500,000 VND, expected shipping fee 0 VND. |
| Test scenario | High-level business situation to be tested. | A customer places an order in region A with an item value right at the free-shipping threshold. |
| Test case | Executable specification with preconditions, data, actions, and expected results. | Order already has a region A address, item value 500,000 VND, standard shipping selected; after fee calculation, the shipping fee is 0 VND. |
| Test procedure | Ordered instructions for execution and evidence collection. | Prepare the cart, select the address, choose the shipping method, calculate the fee, and record the result. |

An agreed example can be used directly as data for a test case. However, to become a repeatable executable test case, the team still needs to specify preconditions, complete data, execution steps, expected results, and traceability links.

## 4. Process for Discovering Rules with Examples

A short workshop can be organized following the steps below. The team should record decisions during the discussion so the agreed understanding is not lost.

### Step 1: Select a Rule or Decision to Clarify

Start from a requirement, business rule, or behavior that is open to debate. Choose a scope small enough for the team to confirm with concrete examples.

For example: "The standard shipping fee depends on the delivery region and the item value of the order."

Do not start with the entire checkout workflow if the goal of the session is only to determine how shipping fees are calculated.

### Step 2: Identify Influencing Factors

List the data or conditions that may change the outcome. For the shipping fee rule, the factors might include:

- Delivery region.
- Item value used to evaluate the threshold.
- Shipping method.
- Discounts that affect the item value.
- Order timestamp or status, if relevant to the rule.

Distinguish data that actually participates in the rule from data that merely appears on screen. If it is not yet known whether a factor has an effect, record it as a question for confirmation.

### Step 3: Provide a Normal Example First

Start with a common, easy-to-understand situation. A normal example helps everyone agree on the data structure and how outcomes are expressed before moving into exceptions.

For example: an order in region A has an item value of 600,000 VND and selects standard shipping. The team asks what fee applies and why.

### Step 4: Vary One Factor at a Time to Explore the Rule

Keep the other factors fixed and change a single factor. This helps identify which factor changes the outcome.

For example, keeping region A and standard shipping fixed, change the item value in turn to 400,000, 499,999, 500,000, and 500,001 VND. If the outcome changes at 500,000 VND, the team needs to confirm explicitly whether the condition is strictly greater than or greater than or equal to the threshold.

Next, keep the item value fixed and change the region to check whether the threshold or fee depends on the delivery zone.

### Step 5: Add Boundary, Exception, and Combination Examples

Once the normal example is clear, check additional cases:

- Values immediately below, equal to, and immediately above the threshold.
- Missing, invalid, or out-of-range data.
- Two or more conditions occurring at the same time.
- State changes between steps.
- Cutoff timing or situations where requests may be retried.
- Cases with severe impact if handled incorrectly by the system.

There is no need to generate every possible combination. Choose combinations likely to change which rule applies or carrying significant risk.

### Step 6: Cross-Check and Resolve Differences

Review each example together with its predicted outcome. If participants propose different outcomes, pinpoint the part of the rule causing the discrepancy and ask specific questions. Do not pick an answer simply because it is easier to implement or easier to test.

If no authorized decision-maker is present, mark the example as unconfirmed, record the question, and flag dependent test cases.

### Step 7: Finalize the Specification and Traceability

Once the rule is confirmed, record:

- Source requirement ID and version.
- Agreed business rule.
- Examples with expected results.
- Approver and confirmation timestamp.
- Related test conditions, scenarios, and test cases.
- Cases not yet covered or awaiting a decision.

The specification should be stored where the team can easily find and update it when rules change.

## 5. End-to-End Example: Discovering the Shipping Fee Calculation Rule

Suppose the team is clarifying requirements for standard shipping fee calculation. In this learning example, the business owner confirms the following rules:

1. The value used to evaluate the threshold is the total item value after item-level discounts, before shipping fees.
2. Region A qualifies for free standard shipping when the item value is 500,000 VND or more. If lower, the fee is 25,000 VND.
3. Region B qualifies for free standard shipping when the item value is 700,000 VND or more. If lower, the fee is 40,000 VND.
4. The shipping fee is not added to the item value when evaluating the threshold.
5. The example considers only the standard shipping method.

These are hypothetical rules confirmed for this illustrative scenario, not default policies for every system.

### 5.1. Writing Rules as Testable Statements

These can be restated as:

- For region A, if the item value is less than 500,000 VND, the shipping fee is 25,000 VND; if the item value is greater than or equal to 500,000 VND, the fee is 0 VND.
- For region B, if the item value is less than 700,000 VND, the shipping fee is 40,000 VND; if the item value is greater than or equal to 700,000 VND, the fee is 0 VND.
- Item value is calculated after item-level discounts and excludes the shipping fee.

This wording clarifies comparison operators, thresholds, fee amounts, and the calculation basis.

### 5.2. Creating Examples to Test Each Rule

| Example ID | Region | Item Value | Expected Shipping Fee | Purpose |
|---|---|---:|---:|---|
| EX-01 | A | 400,000 VND | 25,000 VND | Value below threshold A |
| EX-02 | A | 499,999 VND | 25,000 VND | Immediately below threshold A |
| EX-03 | A | 500,000 VND | 0 VND | Exact threshold A |
| EX-04 | A | 500,001 VND | 0 VND | Immediately above threshold A |
| EX-05 | B | 699,999 VND | 40,000 VND | Immediately below threshold B |
| EX-06 | B | 700,000 VND | 0 VND | Exact threshold B |
| EX-07 | B | 700,001 VND | 0 VND | Immediately above threshold B |

Each example has a clear purpose. EX-02 and EX-03 confirm the boundary for region A; EX-05 and EX-06 do the same for region B. EX-01 adds a representative value below the threshold to verify the standard fee rate.

### 5.3. Using Examples to Verify the Calculation Basis

Suppose an order in region A has an initial item value of 550,000 VND and receives a 60,000 VND item-level discount. The item value after the discount is 490,000 VND. The expected standard shipping fee is 25,000 VND because the threshold evaluation value is 490,000 VND.

If the system evaluated the pre-discount value, it could mistakenly grant free shipping. This example helps the team realize that the phrase "order value" is not precise enough unless the timing of calculation and the included monetary components are explicitly stated.

Another example: the item value is 480,000 VND, and the expected shipping fee is 25,000 VND. The combined total is 505,000 VND, yet the shipping fee remains 25,000 VND because the shipping fee is not added back into the value used to evaluate the threshold. This example helps detect circular calculation bugs or using the wrong total field.

### 5.4. Creating a Decision Table

The key conditions can be represented in a decision table:

| Region | Item Value Condition | Standard Shipping Fee |
|---|---|---:|
| A | Less than 500,000 VND | 25,000 VND |
| A | 500,000 VND or more | 0 VND |
| B | Less than 700,000 VND | 40,000 VND |
| B | 700,000 VND or more | 0 VND |

A decision table helps the team review whether every relevant combination of region and value class has a rule. If a region C appears, the table exposes a gap because no corresponding rule exists yet. The team must ask the business owner before designing an expected result for that region.

### 5.5. Turning Examples into Scenarios and Test Cases

A scenario can be written as follows:

**SCN-SHIPPING-THRESHOLD-A:** A customer places a standard-shipping order to region A with an item value at the free-shipping boundary.

From this scenario, create two test cases:

| Element | TC-SHIP-A-499999 | TC-SHIP-A-500000 |
|---|---|---|
| Preconditions | Delivery address is in region A; standard shipping is available. | Same as left. |
| Input data | Item value after discount: 499,999 VND. | Item value after discount: 500,000 VND. |
| Action | Request the system to calculate the shipping fee. | Request the system to calculate the shipping fee. |
| Expected result | Shipping fee is 25,000 VND. | Shipping fee is 0 VND. |
| Traceability | Region A threshold rule; EX-02. | Region A threshold rule; EX-03. |

A shared test procedure can instruct preparing the cart with the given value, selecting an address in region A, choosing standard shipping, requesting fee calculation, and recording the returned fee. When executing each test case, the tester loads the corresponding dataset and compares the actual outcome against the expected result.

## 6. Using Given–When–Then to Express Examples

A common way to write examples is the **Given–When–Then** structure:

- **Given:** initial context and preconditions.
- **When:** triggering action or event.
- **Then:** observable outcome.

Example:

**Scenario: Free shipping at exact region A threshold**

- **Given:** Delivery address is in region A; item value after discount is 500,000 VND; standard shipping is selected.
- **When:** The system calculates the shipping fee for the order.
- **Then:** The returned shipping fee is 0 VND.

This example focuses on the business rule. It does not need to describe which button the user clicks, which tab is opened, or how the mouse moves. Those details belong to the execution procedure and may change with the UI.

### 6.1. Scenario Outline and Examples Table

When multiple examples share the same structure and differ only in data, they can be expressed using a scenario template and an examples table:

**Scenario Outline: Calculate standard shipping fee by region and item value**

- **Given:** The order has delivery region <region> and item value after discount <value>.
- **When:** The system calculates the standard shipping fee.
- **Then:** The shipping fee is <expected_fee>.

| region | value | expected_fee |
|---|---:|---:|
| A | 499,999 VND | 25,000 VND |
| A | 500,000 VND | 0 VND |
| B | 699,999 VND | 40,000 VND |
| B | 700,000 VND | 0 VND |

An examples table can drive multiple test runs using the same structure. Each row must have clear data and a confirmed expected result. Avoid adding too many unrelated columns that make the table hard to read or obscure the rule.

## 7. Selecting High-Value Examples for Testing

A good set of examples does not need to be large. Its value lies in clarifying the rule and distinguishing valid behavior from invalid behavior.

### 7.1. Normal Examples

Represent common flows and a typical data class. Normal examples verify that the basic rule has been understood correctly.

### 7.2. Boundary Examples

Focus on values near limits, state-transition moments, or minimum/maximum conditions. For a 500,000 VND threshold, 499,999, 500,000, and 500,001 VND are usually more informative than three values far from the threshold.

### 7.3. Invalid or Rejected Examples

Use data or states that fail conditions to clarify behavior when eligibility is not met—for instance, an unsupported delivery region or a missing input value. Expected results must be based on confirmed rules.

### 7.4. Condition-Combination Examples

When multiple conditions interact, select examples that clarify precedence or interaction between them. For instance, an item value that meets the threshold before discounts but falls below it after discounts clarifies which calculation basis the system uses.

### 7.5. State-Transition Examples

If rules change with state, record the initial state, event, and expected state. For example, an order changing from "unpaid" to "paid" may trigger confirmation or lock in a promotion, if specified by the business rules.

### 7.6. High-Risk Examples

Prioritize examples where errors could cause incorrect billing, improper permissions, data loss, or widespread impact. An example checking a fee miscalculation at a boundary can matter far more than multiple low-impact UI examples.

## 8. From Examples to Test Design Techniques

Specification by Example supports other test design techniques. Confirmed examples provide the input data and rules needed to select test cases.

### Equivalence Partitioning

From the region A rule, two value partitions can be identified:

- Less than 500,000 VND: applies a 25,000 VND fee.
- Greater than or equal to 500,000 VND: applies a 0 VND fee.

Select one or more representative values from each partition, then use boundary values to check the edges. If another rule subdivides the same partition, split it further so that values within a partition truly share the same expected behavior.

### Boundary Value Analysis

Use examples immediately below, equal to, and immediately above the threshold. For integer VND amounts, 499,999, 500,000, and 500,001 verify comparison operators. For decimals, dates/times, or quantities, determine precision and units before selecting boundary values.

### Decision Tables

When outcomes depend on multiple conditions, a decision table shows combinations of conditions and actions—for example, region A/B combined with below-threshold/at-or-above-threshold values. Each rule in the table should have at least one representative example or test case.

### State Transition Testing

When behavior depends on an entity's lifecycle, examples should state the initial state, event, and resulting state. Do not test states only in isolation; test both allowed transitions and forbidden transitions according to the rules.

### Risk-Based Testing

Use examples to test scenarios with high defect probability or severe consequences. Prioritize monetary calculations, access control, sensitive data, duplicate transactions, and critical state changes. Document the prioritization rationale so the test plan is well-founded.

## 9. Automating Specifications by Example

Once examples stabilize and can be expressed with unambiguous data, the team can automate them as acceptance tests or rule checks.

Common approaches include:

- Writing Given–When–Then scenarios and binding them to step definitions in a BDD framework.
- Using data tables to execute the same rule across multiple input sets.
- Using unit tests or API tests to check business rules directly.
- Using acceptance tests to verify behavior from a user or business-process perspective.
- Generating reports showing which examples are automated and which still require manual verification.

Automation is only useful when the examples and expected results have been confirmed. A stable automated test built on wrong assumptions only reinforces a flawed specification.

### 9.1. Keep Examples Independent of UI Details Where Possible

Specifications should describe business behavior, such as "the system calculates a shipping fee of 0 VND." Step definitions can drive the UI, call an API, or prepare data as appropriate. When the UI changes, the business rule remains intact.

### 9.2. Avoid Testing Solely Against Implementation Data

If the same configuration table is used both as the runtime calculation source and to derive expected results, a configuration error can cause the test to validate its own incorrect output. Maintain an independent confirmed source for expected results, or verify configuration against the authoritative source rules.

### 9.3. Preserve Readability of the Specification

Business stakeholders should be able to understand examples without reading automation code. Scenario names, data, and outcomes should use clear language. Technical details belong in the test implementation layer linked to the specification.

## 10. Common Mistakes When Using Examples

- **Only having happy-path examples:** the team overlooks boundaries, exceptions, and rejections. Add purposeful examples for key partitions and risks.
- **Examples missing expected results:** readers see the data but not the behavior to confirm. State concrete, evidence-backed outcomes.
- **Examples containing hidden assumptions:** a value or state is chosen without explaining why. Document the source and confirm all influencing rules.
- **Changing multiple factors at once:** the outcome changes, but the team cannot tell which factor caused it. Start with single-factor variations before checking interactions.
- **Overly large example tables:** too many combinations obscure the rule. Split by rule or condition group, then select a risk-based representative set.
- **Mixing business rules with UI interactions:** specifications quickly become brittle when the UI changes. Describe behavior and leave detailed interactions to procedures.
- **Treating unconfirmed examples as official criteria:** the team may build wrong tests and argue over unfounded results. Mark open questions and wait for a decision.
- **Failing to update examples when requirements change:** documentation and automated tests drift apart. Trace impacts and update affected examples, test cases, and results.

## 11. Traceability and Change Management

Each example should have an identifier and a link to its source requirement or rule. A chain like this can be used:

**Requirement → Business rule → Example → Test condition / Scenario → Test case → Automated check or execution result**

For example, the region A threshold rule links to EX-02 and EX-03; those examples link to the boundary-check scenario and the two corresponding test cases. Execution results record the application version, environment, data, pass/fail status, and evidence.

When a rule changes, the team needs to determine:

- Which examples are affected by the change?
- Which expected results need updating?
- Which test cases or automated checks need modification?
- Do related regression tests need to be re-run?
- Who approved the new rule and when does it take effect?

Do not modify a confirmed example without recording a decision trail. Change history explains why expected results differ across versions.

## 12. Checklist for Reviewing a Specification by Example

Before handing off a specification or adding examples to a test suite, check:

- Rules and source requirements are clearly identified.
- Terms, data, units, scope, and applicability conditions are defined.
- Each example has specific input data and expected results.
- Normal, boundary, exception, and key combination examples have been considered.
- Assumptions and unconfirmed questions are marked separately.
- Stakeholders agree on outcomes and an authorized owner has confirmed the rules.
- Examples can be turned into repeatable, executable test cases.
- Data used to determine expected results has an independent basis to avoid self-confirming errors.
- Each example has an ID and traceability links.
- Requirement changes can be traced to affected examples and test cases.

## 13. Practical Principles

Use examples to turn broad statements into concrete situations everyone can examine together. Start with a small rule, choose representative data, check boundaries and exceptions, and confirm outcomes with an authorized owner. Once examples are agreed upon, organize them into readable specifications, link them to test cases, and automate where appropriate.

A good specification by example helps business, development, and testing understand behavior in the exact same way. It clarifies what the system must do, grounds expected results in evidence, and ensures test coverage reflects the rules that truly matter.
