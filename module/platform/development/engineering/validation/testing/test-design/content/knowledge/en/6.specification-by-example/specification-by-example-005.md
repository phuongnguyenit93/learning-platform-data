# Scenario Outline and Data Tables for a Single Behavior

## Objectives and Scope

When multiple test cases exercise the same behavior with different input data, the team can describe the behavior once and supply multiple datasets to verify it. In Specification by Example, two common structures are **Scenario Outline with an Examples table** and a **Data Table attached to a step**.

Both present test data clearly, yet serve two different purposes:

- **Scenario Outline** describes a parameterized scenario template. Each row in the Examples table generates one scenario execution with the corresponding values.
- **Data Table** passes a structured dataset into a single step within a scenario. The table may represent multiple line items, multiple rules, multiple fields, or a set of results to compare in one execution.

Both are useful when describing a single behavior, but they are not interchangeable in every situation. Data Tables should not turn into lists of unrelated scenarios, and Scenario Outlines should not be used to hide steps that execute noticeably different flows.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on choosing the right structure, designing columns and data rows, determining expected results, managing boundary cases, and maintaining traceability. Examples use standard Gherkin syntax; exact implementation may vary depending on BDD tools and project conventions.

After this lesson, learners will be able to:

- Distinguish Scenario, Scenario Outline, Examples, and Data Table.
- Determine when multiple cases truly represent the same behavior.
- Substitute parameter values consistently across steps and expected results.
- Use a Data Table to pass structured data to a step.
- Design readable data tables with clear data types and verifiable outcomes.
- Combine Scenario Outline and Data Table when one behavior needs multiple parameter sets and a nested dataset.
- Avoid duplication, redundant combinations, and hard-to-maintain tables.
- Link each example to its corresponding requirement, rule, and test case.

## 1. Describing One Behavior with Multiple Examples

A requirement often has multiple examples to represent different input cases. For instance, a shipping fee calculation rule may depend on region, item subtotal, and membership tier. The team wants to verify that the same fee calculation operation obeys the rule across all these cases.

Writing each case as a separate scenario would repeat the same prose:

- The user creates a cart.
- The user selects a delivery address.
- The system calculates the shipping fee.
- The user views the fee and order total.

Only the region, subtotal, membership tier, and expected fee differ. Scenario Outline lets us describe the shared behavior once, then use Examples rows to supply varying data.

For example, suppose the learning rules are:

- Urban areas have a base shipping fee of 30,000 VND.
- Suburban areas have a base fee of 45,000 VND.
- Gold members receive free shipping.
- Orders of 500,000 VND or more receive free shipping.
- If multiple free-shipping conditions apply simultaneously, the fee remains 0.

These rules are illustrative data; real projects must use approved policies. The goal of the example is to show how one calculation behavior can be checked with multiple datasets.

## 2. Distinguishing Scenario, Scenario Outline, Examples, and Data Table

### 2.1. Scenario

A Scenario describes one specific case with concrete data and outcomes. Use it when a behavior needs only one dedicated example or when that case's steps differ significantly.

~~~gherkin
Scenario: Gold member receives free shipping
  Given the customer has membership tier "Gold"
  And the cart subtotal is 300000 VND
  And the delivery address is in area "Urban"
  When the customer requests shipping fee calculation
  Then the shipping fee is 0 VND
~~~

This Scenario describes one fixed situation. Data is embedded directly in the steps, so no Examples table is needed.

### 2.2. Scenario Outline

A Scenario Outline is a parameterized scenario template. Values inside angle brackets, such as `<membership>`, are replaced by data from the Examples table.

~~~gherkin
Scenario Outline: Calculate shipping fee by membership tier and area
  Given the customer has membership tier "<membership>"
  And the cart subtotal is <subtotal> VND
  And the delivery address is in area "<area>"
  When the customer requests shipping fee calculation
  Then the shipping fee is <shipping_fee> VND

  Examples:
    | membership | subtotal | area     | shipping_fee |
    | Standard   | 300000   | Urban    | 30000        |
    | Standard   | 300000   | Suburban | 45000        |
    | Gold       | 300000   | Urban    | 0            |
    | Standard   | 500000   | Suburban | 0            |
~~~

Each row in Examples is an independent dataset for the same scenario template. With four rows, standard BDD tools create four test runs. The steps remain identical; only parameter values change.

### 2.3. Examples

Examples is the table holding data used to populate placeholders in a Scenario Outline. Ensure that:

- Column names match the scenario placeholders exactly.
- Every row has the exact number of values in the right column order.
- Values follow a format the step definition can parse.
- Each row represents a case with a clear testing objective.
- Expected results can be derived from confirmed rules or oracles.

Multiple Examples tables can be used to group cases, such as success flows and rejection flows. Depending on the tool, each Examples table can have its own title or tags for filtering and reporting.

### 2.4. Data Table

A Data Table is a table attached to a single step inside a Scenario or Scenario Outline. The table is passed as an argument to that step. It typically describes a collection of items or a structured record the step must process.

For example, calculating a cart subtotal with multiple product lines:

~~~gherkin
Scenario: Calculate total for a cart with multiple products
  Given the cart contains the following items:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
    | Bag      | 1        | 200000     |
  When the system calculates the item subtotal
  Then the item subtotal is 330000 VND
~~~

This table is input data for the Given step. A single Scenario receives the entire table and executes one subtotal calculation. Rows do not automatically generate separate independent runs like Examples do.

### 2.5. Quick Comparison

| Criterion | Scenario Outline + Examples | Data Table |
|---|---|---|
| Role | Repeats one scenario template with multiple parameter sets. | Passes one structured dataset into a single step. |
| Iteration unit | Each Examples row is a separate scenario execution. | The entire table is processed in one scenario execution. |
| Placement | Examples appears after the Scenario Outline. | Attached immediately after a Given, When, or Then step. |
| Access pattern | Placeholders are replaced by the current row's values. | The step definition receives the table as an argument. |
| Suitable data | Variants of the same behavior: account types, amounts, outcomes. | Lists of line items, multiple rules, multiple records, or related fields. |
| Outcome | Can be a placeholder in each Examples row. | Can verify an entire output table or an aggregate result. |
| Common mistake | Grouping different behaviors into one outline. | Treating the table as independent scenarios without defining the meaning of the whole set. |

A helpful mnemonic: Examples answers "which parameter sets should run this same scenario?", while Data Table answers "what structured data does this step need during the current run?"

## 3. Determining When Cases Share the Same Behavior

Do not group cases merely because they belong to the same feature. Before creating a Scenario Outline, compare their behavioral structures.

Cases well-suited for a Scenario Outline usually have:

- The same business objective.
- The same sequence of actions or the same Given/When/Then structure.
- The same type of outcome to verify.
- Differences primarily in input values, initial states, or corresponding results.
- The ability to be expressed as one template without adding special conditional step branches.

For example, checking shipping fees for Standard and Gold tiers is the same behavior if both invoke fee calculation and check the resulting fee. Membership tier is simply a parameter.

Conversely, the following pairs usually need separate Scenarios:

- One case where a customer cancels an order vs. another where an admin forces cancellation.
- One flow authenticating via password vs. another authenticating via biometrics with different steps and risks.
- One synchronous payment success vs. another handling an asynchronous webhook with different states and observation points.
- One case verifying UI display only vs. another verifying an external system transaction.

If an outline requires conditionals like "if type A do this step, if type B skip that step," it has likely merged distinct behaviors. Consider splitting Scenarios so readers can follow objectives and outcomes more easily.

### 3.1. Decision Tables Can Feed Examples

When behavior depends on multiple conditions, a decision table helps identify the required rules before writing Examples.

Shipping fee example:

| Rule | Gold Member | Order Meets Threshold | Outcome |
|---|---|---|---|
| R1 | Yes | No | Free shipping |
| R2 | No | Yes | Free shipping |
| R3 | No | No | Charge by area |
| R4 | Yes | Yes | Free shipping |

After removing redundant-outcome combinations or ones unnecessary for the test goal, choose representative Examples rows. If priority rules, messages, or separate branches must be tested, keep those cases even when final outcomes look identical.

## 4. Designing a Scenario Outline

### 4.1. Name Scenarios After Behavior

The title should state the goal or rule being tested, not merely say that data varies.

Unclear titles:

- Calculate fee with multiple inputs.
- Check cases.
- Scenario Outline 1.

Clearer titles:

- Calculate shipping fee by membership tier, order threshold, and area.
- Reject discount code when order does not meet threshold.
- Determine order status after each payment result.

Clear titles help readers understand the objective even before looking at the Examples table.

### 4.2. Choose Meaningful Placeholders

Placeholders should carry business-meaningful names:

~~~gherkin
Given the customer has membership tier "<membership>"
And the cart subtotal is <subtotal> VND
When the customer requests shipping fee calculation
Then the shipping fee is <shipping_fee> VND
~~~

Avoid generic names like `<value1>`, `<x>`, `<data>`, or `<result>` if they do not explain the data. When there are multiple output values, use distinguishing names such as `<expected_fee>`, `<expected_status>`, or `<error_code>`.

### 4.3. Keep Common Conditions Inside the Scenario

Preconditions identical across all rows belong in Background or in the Scenario Outline's Given steps, depending on reuse and clarity.

For instance, if every test uses a preconfigured shipping fee schedule, describe it in Background. If a condition holds only for some Examples rows, parameterize it or split the case groups.

Do not move varying data into Background if doing so hides what each test case uses. Readers need to see what each Examples row alters.

### 4.4. Put Expected Results in Examples When Outcomes Vary with Inputs

Example:

~~~gherkin
Scenario Outline: Calculate shipping fee by area
  Given the delivery address is in area "<area>"
  When the system calculates the shipping fee
  Then the shipping fee is <expected_fee> VND

  Examples:
    | area     | expected_fee |
    | Urban    | 30000        |
    | Suburban | 45000        |
~~~

Placing expected results directly in the table lets readers compare inputs and outputs side by side. However, expected values must be derived independently from an oracle, not copied unverified from the system under test's output.

### 4.5. Use Multiple Examples Tables to Group Cases

Examples can be grouped by purpose:

~~~gherkin
Scenario Outline: Calculate shipping fee by policy
  Given the customer has tier "<membership>"
  And the item subtotal is <subtotal> VND
  And the delivery area is "<area>"
  When the system calculates the shipping fee
  Then the shipping fee is <expected_fee> VND

  Examples: Base fees
    | membership | subtotal | area     | expected_fee |
    | Standard   | 300000   | Urban    | 30000        |
    | Standard   | 300000   | Suburban | 45000        |

  Examples: Free shipping
    | membership | subtotal | area     | expected_fee |
    | Gold       | 300000   | Urban    | 0            |
    | Standard   | 500000   | Suburban | 0            |
~~~

Table titles clarify rule groups. Support for tagging, report naming, and filtering across multiple Examples tables varies by BDD tool; check how your framework handles them.

## 5. Designing High-Quality Examples Tables

A good Examples table helps readers see immediately what each row verifies.

### 5.1. Every Row Has a Purpose

Do not add rows just to inflate counts. Each row should verify an identified variant, boundary, rule, or risk.

For example, with a 500,000 VND minimum threshold, these rows have clear purposes:

| subtotal | expected_eligibility | Purpose |
|---:|---|---|
| 499999 | Rejected | Immediately below threshold. |
| 500000 | Accepted | Exact threshold. |
| 500001 | Accepted | Immediately above threshold. |

Three rows express boundary value analysis. Using only 300,000 and 900,000 VND would miss testing comparison-operator defects directly at the boundary.

### 5.2. Covering Equivalence Partitions and Boundary Cases

Examples can be built from equivalence partitions:

- Valid inputs.
- Invalid inputs.
- Missing inputs.
- Wrong type or format inputs.
- Minimum and maximum values.
- Values immediately below, at, and immediately above boundaries.
- Valid and invalid states.

Not every boundary always requires three points. Choose points based on the technique applied, data type, and risk. With multiple input dimensions, identify boundaries for each dimension plus critical combinations.

### 5.3. Separate Input Variables and Expected Results

Column names should clearly distinguish inputs from expected results. Example:

| customer_type | order_total | expected_discount | expected_status |
|---|---:|---:|---|
| Standard | 800000 | 80000 | Applied |
| Gold | 800000 | 80000 | Applied |
| Standard | 300000 | 0 | Rejected |

Avoid a single result column that mixes monetary amounts, statuses, and messages. When there are multiple output attributes, split columns so assertions stay explicit.

### 5.4. Use Consistent Data Types

For instance, a monetary column should use plain numbers like 800000 instead of mixing `800.000đ`, `800000 VND`, `0`, and "free" in the same column. Units and formats can be stated in column names or Given steps.

Similarly:

- Booleans use one consistent convention such as `true` and `false`.
- Dates and times use an agreed format, including time zones if needed.
- Enums use exact values defined by the specification.
- Empty values must be distinguished from empty strings, null, or omitted fields.

Data parsing depends on step definitions and frameworks. A table is clear only when how each value is interpreted is agreed upon.

### 5.5. Do Not Overload a Single Cell

A cell containing `"Gold, 800000, Urban, no error"` mixes multiple fields, making it hard to parse and error-prone to edit. Each column should represent one attribute.

If a field holds long content or nested structures, consider using a Data Table on the relevant step or creating data via a clearly named, documented fixture.

### 5.6. Naming and Identifying Examples for Traceability

Some frameworks allow descriptive columns such as `case_id` or `description`:

~~~gherkin
Examples:
  | case_id  | description              | subtotal | expected_fee |
  | SHIP-001 | Below free threshold     | 499999   | 30000        |
  | SHIP-002 | At free threshold        | 500000   | 0            |
~~~

`case_id` can appear in logs or reports if supported by the framework. Otherwise, use Examples table titles, tags, or test management conventions to link execution outcomes to test IDs.

## 6. Using Data Tables for Structured Data in a Single Run

A Data Table fits when one step needs multiple rows of data together. The rows relate to each other or jointly form a composite input.

### 6.1. Tables with Headers

For example, testing cart subtotal calculation:

~~~gherkin
Scenario: Calculate total for a cart with multiple products
  Given the cart contains the following items:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
    | Bag      | 1        | 200000     |
  When the system calculates the item subtotal
  Then the item subtotal is 330000 VND
~~~

The step definition receives the table, parses each row into a line item, and sets up the entire cart. Expected result is the sum across all rows: 2 × 50,000 + 3 × 10,000 + 1 × 200,000 = 330,000 VND.

Here, three product rows do not produce three test runs. They are three items inside one cart.

### 6.2. Headerless Tables

A headerless table fits when rows share a fixed structure and the column's meaning is already clear from the step phrasing.

~~~gherkin
Given the list of product codes to check:
  | SKU-001 |
  | SKU-002 |
  | SKU-003 |
~~~

Make sure the step definition expects a single value per row. If there are multiple columns, use headers to avoid relying on positional memory.

### 6.3. Data Tables Representing Expected Outcomes

A table can express an entire expected result set to compare:

~~~gherkin
Then the inventory result by warehouse is:
  | warehouse | available |
  | HCM-01    | 12        |
  | HN-01     | 8         |
~~~

This step must define clearly whether exact row order is required or comparison matches by the `warehouse` key. If ordering is not part of the contract, compare by key so tests do not depend on unspecified sorting.

### 6.4. Data Tables Passing Rule Schedules

For example, a step may receive multiple condition rows to configure rules:

~~~gherkin
Given the shipping fee schedule is configured as:
  | area     | base_fee |
  | Urban    | 30000    |
  | Suburban | 45000    |
~~~

This is configuration input for a single run. Distinguish configuration used to set up fixtures from data the test case is verifying. If both expected results and configuration data come from the same unverified source, tests can miss configuration defects.

### 6.5. Parsing and Verifying Data Tables

Depending on the tool, a Data Table may convert to a list of rows, key-value map, or objects keyed by headers. Whichever representation is used, define:

- Are headers mandatory?
- Are column names case-sensitive?
- Which columns are required vs. optional?
- How are values parsed into numbers, dates, or booleans?
- Are duplicate rows allowed?
- Does row order matter?
- How is an empty table handled?
- How are missing or extra columns reported?

If a Data Table holds expected outcomes, define the comparison method and which fields are checked. Never compare only row counts when contents and field relationships matter.

## 7. Combining Scenario Outline and Data Table

Sometimes a behavior needs multiple runs across primary parameters, while each run also needs a structured dataset. In those situations, Scenario Outline and Data Table can be combined.

For example, the same order-total calculation runs for two cart types. Each Examples row selects a named dataset; the Given step uses that name to load the corresponding Data Table or fixture.

~~~gherkin
Scenario Outline: Calculate cart subtotal
  Given sample cart "<cart_fixture>"
  When the system calculates the item subtotal
  Then the item subtotal is <expected_total> VND

  Examples:
    | cart_fixture | expected_total |
    | CART-SMALL   | 130000         |
    | CART-MIXED   | 330000         |
~~~

In this case, the Examples table provides parameters and expected results; fixtures store each cart's line items. Manage fixtures so readers can easily locate and inspect the underlying data.

If a tool supports passing a Data Table directly alongside each example, that option can be used, but weigh readability, reporting, and maintenance. Deeply nested tables often make specifications harder to follow; well-named fixtures can be easier to manage.

### 7.1. Direct Combination Example

Some tools or step conventions allow Scenario Outline to vary one parameter while a step-level Data Table supplies the same list of items across all rows:

~~~gherkin
Scenario Outline: Calculate order total by customer group
  Given the customer belongs to group "<customer_type>"
  And the cart contains the following items:
    | product  | quantity | unit_price |
    | Notebook | 2        | 50000      |
    | Pen      | 3        | 10000      |
  When the system calculates the order total
  Then the item subtotal is 130000 VND
  And the customer group is recorded as "<customer_type>"

  Examples:
    | customer_type |
    | Standard      |
    | Gold          |
~~~

In this example, the Data Table is a fixed structured input; Examples creates two runs for the two customer groups. If customer group changes pricing or discounts, the expected result must also vary per row and appear explicitly in Examples or an independent oracle.

### 7.2. When Not to Combine

Do not combine merely to reduce the number of Scenarios. If each customer group has different steps, permissions, or fundamentally different outcomes, split the Scenarios. If a Data Table holds only a single simple value, a placeholder in Scenario Outline is easier to read.

## 8. From Requirements to Examples and Data Tables

You can follow this process:

1. **Identify the behavior:** state a single operation or rule to verify.
2. **Identify fixed parts:** find steps and conditions identical across all cases.
3. **Identify variables:** list changing inputs, states, and outcomes.
4. **Select the structure:** use Scenario Outline for repeated parameter sets; use Data Table for structured data within one run.
5. **Determine the oracle:** obtain outcomes from requirements, rules, formulas, or approved sources.
6. **Pick representative examples:** cover equivalence partitions, boundary values, condition combinations, and key exceptions.
7. **Name columns:** distinguish inputs, expected results, and case identifiers.
8. **Review consistency:** verify placeholders, headers, data types, and outcomes.
9. **Link traceability:** connect each row or example group to requirement IDs, rule IDs, and test case IDs.
10. **Execute and maintain:** inspect per-example reports and update data when rules change.

### 8.1. Design Review Template

| Question | Scenario Outline | Data Table |
|---|---|---|
| Does each row create a separate run? | Yes. | No, the whole table belongs to one run. |
| Do varying values share the same behavioral goal? | Required. | Rows must share structure and meaning within the step. |
| Can expected results be determined for each case? | Needed per row or attribute. | Needed for the dataset or aggregate outcome. |
| Are headers and data types clear? | Headers must match placeholders. | Headers must match how the step parses data. |
| Is there redundant data? | Remove rows adding no meaningful coverage. | Remove duplicate or purposeless rows. |
| Is it traceable? | Use example IDs, tags, or per-row reporting. | Link via the test case containing the step. |

## 9. Managing Example Count and Avoiding Combinatorial Explosion

Scenario Outline reduces text duplication, but does not automatically make a test suite efficient. When many parameters exist, combinations multiply quickly.

For example, given:

- 3 membership tiers.
- 4 delivery areas.
- 5 subtotal tiers.
- 2 promotion states.

The Cartesian product produces 3 × 4 × 5 × 2 = 120 combinations. Not all combinations carry equal value.

To select a sensible set of examples:

- Use equivalence partitioning to choose representatives.
- Use boundary values for key thresholds.
- Use decision tables to identify condition combinations that change behavior.
- Use pairwise or suitable combinatorial techniques when parameter interactions pose risks.
- Add high-risk cases, historical bug scenarios, and business exceptions.
- Avoid repeating rows with identical conditions and expected outcomes that add no testing value.

Pairwise reduces run counts, yet does not guarantee catching defects triggered by three or more simultaneous conditions. If a business rule involves a specific multi-way interaction, keep that combination explicitly even if a reduction technique omits it.

### 9.1. Distinguishing Coverage from Row Count

A 100-row table can still miss critical boundaries. An 8-row table can cover primary rules well if each row is chosen intentionally.

Evaluate quality based on:

- Which rules are checked.
- Which input partitions are represented.
- Which boundaries are verified.
- Which combinations influence outcomes.
- Which success and rejection branches are verified.
- Which risks still lack examples.
- Whether every row's purpose can be explained.

## 10. Writing Clear Steps and Avoiding Hidden Data

Scenario Outlines and Data Tables help only when steps describe behavior at the business level.

### 10.1. Avoid Implementation Details in Steps

Poor step:

~~~gherkin
When sending POST to /api/v2/shipping/calculate with JSON body
Then response has status 200
~~~

Clearer step:

~~~gherkin
When the customer requests shipping fee calculation
Then the shipping fee is calculated per current policy
~~~

HTTP details may be needed in dedicated API tests, whereas in business-behavior specifications, describe actions in user or business language. Regardless of style, expected results must still specify the exact properties to verify.

### 10.2. Avoid Hidden Data in Step Definitions

If a step silently creates a Gold account, adds products, and configures fees without showing them in the Scenario, readers struggle to understand the input conditions. Surface key conditions in Given, Background, or clearly named and documented fixtures.

Technical data can be generated inside helper steps, but should never conceal business rules that affect outcomes.

### 10.3. Do Not Turn Tables into a Programming Language

A Data Table stuffed with control flags like `skip_step_a`, `run_step_b`, `if_status_x`, and `use_flow_y` turns a specification into complex control configuration. When rows require different behaviors, split Scenarios.

Similarly, avoid a Scenario Outline with dozens of placeholders whose relationships readers cannot follow. Keep only the parameters truly necessary for the scenario's objective.

## 11. Complete Example: Applying a Promo Code with Scenario Outline and Data Table

Suppose the illustrative rules are confirmed:

- Code `SAVE10` is active and unexpired.
- The account has not yet used the code.
- Item subtotal is 500,000 VND or higher.
- Discount is 10%, capped at 150,000 VND.
- Only one code may be applied per order.

### 11.1. Scenario Outline for Subtotal Tiers

~~~gherkin
Scenario Outline: Apply promo code across threshold and cap
  Given promo code "SAVE10" is active
  And the account has not used the code
  And the order item subtotal is <subtotal> VND
  And no other promo code is applied to the order
  When the customer applies code "SAVE10"
  Then the code application result is "<expected_status>"
  And the discount amount is <expected_discount> VND
  And the total after discount is <expected_total> VND

  Examples:
    | subtotal | expected_status | expected_discount | expected_total |
    | 499999   | Rejected        | 0                 | 499999         |
    | 500000   | Applied         | 50000             | 450000         |
    | 800000   | Applied         | 80000             | 720000         |
    | 1500000  | Applied         | 150000            | 1350000        |
    | 2000000  | Applied         | 150000            | 1850000        |
~~~

These rows check immediately below the threshold, at the threshold, above the threshold, at the cap inflection point, and above the cap. Each row creates a separate run while sharing common conditions in the same template.

### 11.2. Data Table for a Multi-Item Cart

~~~gherkin
Scenario: Apply promo code to a multi-item cart
  Given promo code "SAVE10" is active
  And the account has not used the code
  And the cart contains the following items:
    | product  | quantity | unit_price |
    | Notebook | 2        | 200000     |
    | Pen      | 5        | 10000      |
    | Bag      | 1        | 250000     |
  When the customer applies code "SAVE10"
  Then the item subtotal is 700000 VND
  And the discount amount is 70000 VND
  And the total after discount is 630000 VND
~~~

The Data Table represents a single cart with three lines. The system sums across the entire cart once. With an item subtotal of 700,000 VND, the discount is 70,000 VND and the discounted total is 630,000 VND per the illustrative rules.

### 11.3. When to Split into Multiple Scenarios?

If the code is expired, the account already used it, or the order already has another code, input conditions and rejection goals differ. You may create separate Scenarios or one Scenario Outline grouping rejection causes if the action and error verification share the exact same structure.

Example:

~~~gherkin
Scenario Outline: Reject promo code when ineligible
  Given the promo code has status "<coupon_state>"
  And the account code usage status is "<usage_state>"
  And the order item subtotal is <subtotal> VND
  When the customer applies the promo code
  Then the code is rejected with reason "<expected_reason>"

  Examples:
    | coupon_state | usage_state | subtotal | expected_reason |
    | Expired      | Unused      | 800000   | CouponExpired   |
    | Active       | Used        | 800000   | AlreadyUsed     |
    | Active       | Unused      | 499999   | BelowMinimum    |
~~~

This Outline fits if the exact same operation and error-checking mechanism apply to all three cases. If each cause requires different setup steps or observation mechanisms, split into separate Scenarios to avoid hidden conditions.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing each Data Table row with a Scenario run. | Misunderstanding execution counts and how data is processed. | Remember each Examples row generates a run; a Data Table passes the whole table to one step. |
| Using Scenario Outline for distinct behaviors. | Scenarios grow branch-heavy, hard to read, and hard to maintain. | Split Scenarios when objectives or action sequences differ. |
| Placeholders do not match headers. | Framework fails to substitute parameters or passes wrong data. | Verify placeholder names, headers, and case-sensitivity rules. |
| Omitting expected results for each example. | Cannot determine pass/fail for each run cleanly. | Add expected columns or verifiable result properties. |
| Packing multiple data types into one column. | Hard to parse, compare, and read tables. | Split columns by attribute and use consistent data types. |
| Generating too many combinations. | Slow test suite, hard maintenance, many low-value rows. | Use partitioning, boundaries, decision tables, and risk-based selection. |
| Hiding data inside step definitions. | Readers cannot see actual scenario conditions. | Surface key conditions in Given or named fixtures. |
| Using Data Tables to control execution flow. | Specifications start looking like program configuration. | Separate different behaviors into distinct Scenarios. |
| Ignoring row ordering semantics in Data Tables. | Tests may depend on unspecified ordering. | Clarify whether order is part of the contract and compare accordingly. |
| Not tracing individual examples. | Hard to tell which row covers which rule during changes. | Attach case IDs, group Examples, or link in test management. |

## 13. Pre-Handoff Review Checklist

Before using a Scenario Outline and Data Table as a basis for execution, confirm:

- [ ] Each Scenario Outline describes one consistent behavior and test goal.
- [ ] Cases share the same action structure and verification pattern.
- [ ] Placeholders have clear names matching Examples headers exactly.
- [ ] Every Examples row is a purposeful dataset with clear expected results.
- [ ] Examples cover equivalence partitions, boundaries, and key combinations.
- [ ] Data Tables are attached to the right step and represent one run's data cleanly.
- [ ] Headers, data types, empty values, and ordering rules are defined.
- [ ] No important preconditions are hidden inside step definitions.
- [ ] Tables are not used to branch across different behavioral flows.
- [ ] Example count aligns with risk and coverage goals.
- [ ] Expected results come from authoritative oracles.
- [ ] Every example or example group links to requirements and test case IDs.
- [ ] Execution reports clearly identify which data rows pass or fail.

## Conclusion

Scenario Outline and Examples work well when multiple cases test one behavior across different parameter sets. Data Table works well when a single step receives a structured dataset in one run. The two structures can be combined to express variants of one behavior while preserving detailed per-run data.

Good design starts by identifying the shared behavior, isolating varying data, grounding expected results in an oracle, and choosing examples with strong coverage value. When every placeholder, Examples row, and Data Table carries clear meaning and traceability links, specifications stay readable, executable, and easy to maintain.
