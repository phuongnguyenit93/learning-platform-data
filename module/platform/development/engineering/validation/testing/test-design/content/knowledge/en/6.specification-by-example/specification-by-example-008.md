# Keeping Scenarios Readable and Avoiding Mini Programming Languages

Specification by Example uses concrete situations to clarify business rules and confirm how the system must respond. A good scenario lets business stakeholders, developers, and testers understand one behavior in the exact same way. When automated, it also becomes repeatable evidence and living documentation for the product.

However, adding too many variables, conditionals, loops, and technical steps can turn a scenario into a hard-to-read program. Readers end up decoding syntax before understanding the rule. This lesson focuses on keeping examples concise, rich in business meaning, concrete enough to test, and structurally stable for automation.

## 1. Starting from Concrete Business Examples

Specification by Example works best when a team explores a rule together through real cases. Instead of writing "the system applies the discount properly," describe a concrete order, applicability conditions, and expected amounts.

Example requirement:

> Customers with a valid discount code receive 10% off item value when the order reaches at least 300,000 VND.

A concrete example:

```text
Order item value: 400,000 VND
Discount code: SAVE10 (active)
Customer: eligible to use the code

Outcome:
Discount amount: 40,000 VND
Item value after discount: 360,000 VND
```

This example helps the team discuss unclear points: does the threshold include exactly 300,000 VND, is there a maximum discount cap, are shipping fees discounted, does the code apply to all products, and how are amounts rounded?

Create additional examples to clarify boundaries and exceptions:

| Item Value | Discount Code | Expected Result |
|---:|---|---|
| 299,999 VND | Active SAVE10 | Rejected because threshold is not met |
| 300,000 VND | Active SAVE10 | Accepted; discount 30,000 VND |
| 300,001 VND | Active SAVE10 | Accepted; discounted per 10% rule |
| 400,000 VND | Expired code | Rejected because code is no longer valid |

Values and outcomes in these examples assume a 10% discount across all item value, no maximum cap, and a pre-discount minimum threshold. If the product uses different rules, revise examples to match confirmed policies.

### Examples Must Clarify Rules, Not Just Illustrate UI

Screenshots or click instructions can help, yet alone they cannot specify logic. An example must show:

- Relevant initial conditions.
- Triggering action or event.
- Observable outcome.
- The business rule being clarified.

An example saying "click Apply and see a success banner" does not show whether the order qualified or whether the discount amount was calculated right. Scenarios must state order data, promo code, customer eligibility, and monetary results.

## 2. Using Domain Language

Scenarios should use concepts recognizable to business stakeholders and users. If the business calls them "order", "discount code", and "eligible customer", use those exact terms in titles and test steps.

Avoid letting scenarios be dominated by implementation details like database table names, UI selectors, internal function names, or specific endpoints unless those details belong to the contract under test.

| Hard to Read for Business | Written in Domain Language |
|---|---|
| Set `coupon_status = 1` in `discount_codes` table | The discount code is active |
| POST `/v2/cart/apply` with payload X | Customer applies discount code to order |
| Assert `discount_total == 40000` | Discount amount is 40,000 VND |
| Click `#submit-order` | Customer confirms the order |
| Set `user_role = 3` | Staff member has order-confirmation permission |

Technical details are still needed in the test implementation layer, but should stay hidden behind business-meaningful steps. When APIs or UI change while business rules remain unchanged, scenarios should continue expressing the same behavior accurately.

### Aligning Vocabulary

The team should agree on one term per concept. If the same entity is variously called "order", "purchase slip", and "transaction", readers may assume three distinct concepts exist.

Maintain a small glossary if needed:

| Term | Agreed Meaning | Avoid Confusing With |
|---|---|---|
| Order | Customer's purchase request | Payment transaction |
| Payment transaction | Payment record at gateway or internal ledger | Order |
| Discount code | Code entered by customer to receive promotion | Promotion campaign, if the two differ |
| First order | Order meeting the policy definition of first order | New customer, if not equivalent |

When business terms are ambiguous, confirm meanings before naming steps or writing assertions.

## 3. Structuring Scenarios with Given, When, Then

A standard structure is **Given – When – Then**:

- **Given:** relevant context and initial conditions.
- **When:** action or event being tested.
- **Then:** observable and verifiable outcomes.

Example:

```gherkin
Feature: Apply discount code

  Scenario: Eligible-threshold order receives discount
    Given the customer is eligible to use code SAVE10
    And code SAVE10 is active
    And the order has an item value of 400000 VND
    When the customer applies code SAVE10
    Then the discount code is accepted
    And the discount amount is 40000 VND
    And the item value after discount is 360000 VND
```

This scenario focuses on one behavior: an eligible order gets the code applied. Early steps set business data; final steps specify verifiable outcomes.

### Keep Each Scenario Focused on One Goal

A scenario should have one primary test objective. It may verify multiple outcomes tied to that goal—such as code acceptance, discount amount, and post-discount subtotal. However, do not bundle unrelated rules into one long scenario.

Overloaded scenario:

```gherkin
Scenario: Test all discount code behaviors
  Given the customer logs in
  And creates three different orders
  When applying code, canceling order, logging into another account,
       changing address, and retrying the code
  Then the code may be accepted or rejected
  And data is updated properly
```

This scenario does not indicate which outcome maps to which rule. When it fails, diagnosing which step broke is hard. Split into dedicated scenarios for value threshold, expired code, per-customer limits, order cancellation, or other independent rules.

### Given Contains Only Necessary Conditions

Do not dump every attribute of a customer or order into Given. Keep only conditions affecting the behavior under test.

For instance, if a test checks only the discount threshold, there is no need to mention UI theme colors, delivery address, or the creating agent's name unless they affect the rule. Unrelated data bloats scenarios and obscures key conditions.

## 4. Scenario Titles Must Express Behavior

The title is usually what readers see first when scanning a specification suite. It should state the key condition and main outcome.

| Weak Title | Clearer Title |
|---|---|
| Test discount code | Order meeting threshold receives discount code |
| Test error | Expired code is rejected |
| Check payment | Success callback transitions order to paid status |
| Check permission | Unauthorized staff cannot confirm large group order |
| Test data | Guest count exceeding limit is rejected |

Avoid titles containing only test IDs, screen names, or phrases like "test feature." Keep IDs in metadata or alongside the scenario name if required by convention, while keeping the description readable.

## 5. Using Scenario Outline and Examples Selectively

When the same rule needs checking across multiple datasets, *Scenario Outline* prevents prose duplication. Each row in the `Examples` table represents one concrete case.

Boundary-testing example:

```gherkin
Feature: Minimum order value condition for discount code

  Scenario Outline: Determine code eligibility by order value
    Given code SAVE10 is active
    And the customer is eligible to use the code
    And the item value is <value> VND
    When the customer applies code SAVE10
    Then the code application result is <result>

    Examples:
      | value  | result   |
      | 299999 | rejected |
      | 300000 | accepted |
      | 300001 | accepted |
```

An Outline fits because all cases check one rule and vary only input data. Readers can spot the three boundary values right inside the table.

### When Not to Use an Outline

Do not force cases into one Outline if each row needs different flows, preconditions, or outcomes to the point that the title and shared steps become hard to understand.

For example, expired code, ineligible customer, and below-threshold order may have different messages, precedence order, and data setup. If an Examples table accumulates control columns like `is_expired`, `customer_eligible`, `amount_valid`, `expected_message`, `expected_status`, `should_notify`, and `should_reserve`, the scenario degrades into an unreadable logic control table.

Split scenarios when:

- Cases represent different business rules.
- Given or When must vary significantly across rows.
- Expected outcomes carry fundamentally different meanings.
- The Examples table needs multiple Boolean flags to steer execution flow.
- Readers must decode data schemas before understanding the scenario.

A good Outline highlights variants of a single rule; it is not a way to compress every test case into one block.

## 6. Using Data Tables to Express Examples, Not Encode Logic

Data tables are useful when a business action takes a structured group of records, such as order line items.

```gherkin
Scenario: Order total equals sum of line items
  Given the order has the following line items:
    | product | quantity | unit_price |
    | Book A  | 2        | 50000      |
    | Book B  | 1        | 80000      |
  When the system calculates the item subtotal
  Then the item subtotal is 180000 VND
```

This table describes business data readers can visually verify. It contains no control expressions, internal variable names, or query syntax.

If a table grows huge, has many technical columns, or spans hundreds of rows, store test data in a separate fixture and have the scenario describe its purpose, scale, and data source. The scenario should still provide enough context for readers to know what case the data represents.

### Do Not Put Algorithms Inside Examples

An Examples table should list concrete inputs and outcomes. Avoid formulas, conditional expressions, or executable code in cells.

Hard-to-read example:

```gherkin
Examples:
  | amount | expected_discount |
  | 400000 | amount * 0.1      |
```

Clearer example:

```gherkin
Examples:
  | amount | expected_discount |
  | 400000 | 40000             |
```

To verify a formula, rely on an independent oracle or dedicated unit checks for calculation rules. Using the exact formula from source code inside tests risks repeating the same implementation bug.

## 7. Avoiding Turning Scenarios into Mini Programming Languages

A specification should describe product behavior, not become a place to write test algorithms. Warning signs that scenarios have become overly programmatic include:

- Loops, `if/else` conditionals, or nested expressions inside scenario text.
- Temporary variables, assignments, or long inline calculations inside steps.
- Steps taking numerous cryptic technical parameters.
- Function names, classes, selectors, SQL, or internal payload structures on every line.
- Scenarios depending on the execution order of other scenarios.
- Overly broad steps like "execute entire workflow" hiding many unobservable actions.

### Example of a Scenario Turned into Pseudocode

```gherkin
Scenario: Calculate discount
  Given amount = 400000
  And rate = 0.1
  And threshold = 300000
  And expired = false
  And eligible = true
  When if amount >= threshold and not expired and eligible
       then discount = amount * rate else discount = 0
  Then assert discount == 40000
```

This scenario forces readers to parse conditionals and variables before grasping policy. It also re-implements the discount algorithm right inside the specification.

### Rewriting in Business Language

```gherkin
Scenario: Eligible order receives 10 percent discount
  Given code SAVE10 is active
  And the customer is eligible to use the code
  And the order has an item value of 400000 VND
  When the customer applies code SAVE10
  Then the code is accepted
  And the discount amount is 40000 VND
```

Calculation logic belongs in implementation and detailed unit checks. The specification states the rules and observable outcomes the product must satisfy.

### Pushing Technical Details into the Support Layer

This does not mean automation uses no code. Code is still required to create data, call APIs, drive UIs, and verify outcomes. Place those details inside step definitions, fixtures, page objects, API clients, or appropriate helpers.

Mapping example:

| Business Step | What the Automation Layer Does |
|---|---|
| Customer is eligible to use code SAVE10 | Creates or selects an account authorized for the code |
| Code SAVE10 is active | Prepares code configuration in the test environment |
| Order has an item value of 400000 VND | Creates a cart with matching item subtotal |
| Customer applies code SAVE10 | Calls API or drives UI to apply the code |
| Discount amount is 40000 VND | Reads result field and compares with expected value |

Support layers should have clear names and responsibilities. A helper `apply_coupon` can handle API mechanics while the scenario still reads "the customer applies the discount code."

## 8. Avoiding Steps That Are Too Generic or Too Granular

A good step is meaningful to readers and verifiable. Avoid two extremes.

**Too generic:**

```gherkin
When the system processes the order
Then everything works correctly
```

Readers cannot tell what specific action happened or what defines pass/fail.

**Too granular and UI-coupled:**

```gherkin
When the user clicks button X
And clicks the second tab
And types text into the box with id coupon-input
And clicks the button with class btn-primary
```

The scenario is tightly coupled to layout and selectors. A minor UI tweak forces edits across many specifications even when business behavior has not changed.

**Appropriate level:**

```gherkin
When the customer enters code SAVE10 and applies it to the order
Then the code is accepted
And the discount amount updates to 40000 VND
```

The scenario states the business-level action, while exact input mechanics stay in the automation layer.

For certain UI tests, interaction mechanics themselves are the target—such as keyboard navigation or accessibility. In those cases, state the UI testing goal explicitly in the title and steps instead of accidentally coupling every scenario to selectors.

## 9. Designing Background and Shared Data Carefully

In Gherkin, `Background` expresses shared context across scenarios in a feature. Include only conditions that are genuinely common and meaningful.

Appropriate example:

```gherkin
Feature: Apply discount code

  Background:
    Given the customer is signed in

  Scenario: Order meeting threshold receives discount
    Given code SAVE10 is active
    And the order has an item value of 400000 VND
    When the customer applies code SAVE10
    Then the discount amount is 40000 VND
```

Do not put conditions into Background that hold only for some scenarios. If one scenario tests an unauthenticated customer, a signed-in Background creates a contradiction or forces steps to silently undo state.

### Avoiding Hidden Dependencies Between Scenarios

Every scenario should run independently. A scenario must not depend on data created by an earlier scenario, run order, leftover UI state, or shared global variables.

Poor example:

```gherkin
Scenario: Create discount code
  When the administrator creates code SAVE10
  Then the code is saved

Scenario: Customer uses the newly created code
  When the customer applies SAVE10
  Then the code is accepted
```

The second scenario depends on the first having run and created data. Running it alone or in parallel can fail.

Better: each scenario prepares its own required data or uses deterministic pre-built fixtures:

```gherkin
Scenario: Customer uses active code SAVE10
  Given code SAVE10 has been prepared and is active
  And the customer is eligible to use the code
  And the order has an item value of 400000 VND
  When the customer applies code SAVE10
  Then the code is accepted
```

If creating codes is itself a business behavior under test, keep a dedicated code-creation scenario for permissions, validation, and persistence. Data for code-usage scenarios can be seeded by an independent setup step.

## 10. Setting Boundaries Between Specifications and Detailed Tests

Not every check needs to be written as a business scenario. Specification by Example fits key behaviors that multiple roles need to understand. Technical checks are often better suited to unit tests, contract tests, or specialized integration tests.

| Check Type | Where It Should Live |
|---|---|
| Business rules | Readable scenario in domain language |
| Business-critical boundary values | Scenario or Scenario Outline with concrete examples |
| Detailed API schemas and data types | Contract tests or dedicated API checks; link to rules if needed |
| Internal algorithms and minor branches | Unit tests |
| Selectors, element waits, browser handling | Page objects and automation layer |
| External service integrations | Integration/contract tests paired with relevant business scenarios |
| Performance and load | Performance test suites with dedicated thresholds |

Specification by Example does not replace every test type. It aligns the team on behavior and supplies meaningful examples for lower-level test suites to implement.

## 11. Keeping Scenarios Stable as the Product Evolves

A good specification should change when business rules change. It should not break merely because a button label, selector, or internal structure was refactored.

To maintain stability:

- Use business terms instead of UI component names.
- State conditions and outcomes explicitly, avoiding reliance on hidden state.
- Keep example data concise and purposeful.
- Organize scenarios by business rule, not page by page.
- Share step definitions while keeping step phrasing concrete.
- Remove duplicate or obsolete steps after impact checks.
- Link scenarios to source requirements or rules so update triggers are clear.

### Avoiding Overly Generic Step Definitions

A step library becomes cryptic when every step uses generic templates such as:

```gherkin
When I set "field" to "value"
Then I should see "expected" at "path"
```

This pattern can work for narrow technical checks, but when overused, readers have to decode `field`, `path`, and string conventions to tell what the scenario does. Excessive parameterization also allows steps to perform unrelated actions.

Domain-language steps are clearer:

```gherkin
When the customer applies code SAVE10
Then the order discount is 40000 VND
```

Step definitions can share underlying helpers. Code reuse must never strip away the readability of the specification.

## 12. Reviewing Scenario Quality

Before automating a scenario or promoting it into the official specification suite, review:

| Criterion | Question |
|---|---|
| Business meaning | Can business stakeholders understand the scenario without reading code? |
| Focus | Does the scenario focus on one primary behavior or rule? |
| Given | Are initial conditions sufficient without redundant data? |
| When | Is the triggering action or event concrete and meaningful? |
| Then | Are outcomes observable and measurable? |
| Data | Do example values represent the rules, boundaries, or exceptions under test? |
| Language | Is terminology consistent and aligned with the business domain? |
| Independence | Can the scenario run standalone in any order? |
| Maintainability | Will UI or internal refactors avoid forcing unnecessary scenario edits? |
| Traceability | Does the scenario link to a source requirement or rule? |

A useful review technique is reading the scenario aloud during a business-development-testing session. If the reader must explain syntax, variable names, or technical mechanics before the behavior makes sense, rewrite it at the business level.

## 13. End-to-End Example: Specifying Discount Code Rules

Suppose the confirmed policy is:

- Code `SAVE10` gives 10% off item value.
- Order must have a minimum item value of 300,000 VND.
- Customer must belong to an authorized group.
- Code must be within its validity window.
- Shipping fees are not discounted.

### Success Scenario

```gherkin
Feature: Apply discount code to order

  Scenario: Eligible customer receives 10 percent off item value
    Given the customer belongs to a group authorized to use SAVE10
    And code SAVE10 is within its validity window
    And the order has an item value of 400000 VND
    And the shipping fee is 20000 VND
    When the customer applies code SAVE10
    Then code SAVE10 is accepted
    And the discount amount is 40000 VND
    And the shipping fee remains 20000 VND
    And the total payable is 380000 VND
```

### Below-Threshold Scenario

```gherkin
Scenario: Order below threshold cannot apply code
  Given the customer belongs to a group authorized to use SAVE10
  And code SAVE10 is within its validity window
  And the order has an item value of 299999 VND
  When the customer applies code SAVE10
  Then code SAVE10 is rejected for not meeting the minimum value
  And the discount amount is 0 VND
```

### Expired-Code Scenario

```gherkin
Scenario: Expired code is rejected
  Given the customer belongs to a group authorized to use SAVE10
  And code SAVE10 has expired
  And the order has an item value of 400000 VND
  When the customer applies code SAVE10
  Then code SAVE10 is rejected because it has expired
  And the discount amount is 0 VND
```

These three scenarios express three distinct behaviors cleanly. Each has dedicated data, conditions, and outcomes. Readers do not need to decode a chain of booleans to see why a code is accepted or rejected.

### Example Traceability Table

| Rule | Scenario | Coverage Objective |
|---|---|---|
| BR-CPN-01: 10% off item value | Eligible customer receives 10 percent off item value | Discount amount and excluded shipping fee |
| BR-CPN-02: Minimum 300,000 VND order | Order below threshold cannot apply code | Below-threshold partition and rejection message |
| BR-CPN-03: Active code validity | Expired code is rejected | Code validity-window condition |

If checking exact-threshold and immediately-above-threshold values is also needed, add a dedicated Scenario Outline just for the threshold rule. Do not merge expiration state, customer groups, and every other condition into one table unless they are variants of a single rule.

## 14. Practical Workflow

When turning a requirement into a Specification by Example, follow these steps:

1. Identify business rules and the authorized owner for confirmation.
2. Discuss success, failure, boundary, and exception examples.
3. Log ambiguities and align on business-domain terminology.
4. Choose representative examples for each rule or behavioral partition.
5. Write scenario titles expressing the key condition and outcome.
6. Use Given – When – Then to separate context, action, and observable outcomes.
7. Use Scenario Outline when multiple cases differ only in data for the same rule.
8. Split scenarios when conditions, actions, or outcomes belong to different rules.
9. Push technical mechanics into step definitions, fixtures, and helpers; keep scenarios in domain language.
10. Review independence, readability, measurable outcomes, and traceability links before automating.

Specification by Example delivers value when readers understand rules through concrete situations and teams can re-run those situations to verify behavior. Keeping scenarios short, using consistent vocabulary, and placing execution logic in support layers keeps documentation discussable, maintainable, and accurate as the product grows.
