# Parameterizing Cases with the Same Behavioral Structure

> **Test Structure** — Lesson in module **VALIDATION_TESTING_FUNDAMENTALS**. When multiple test cases pass through the same flow and are evaluated by the same rule, we can keep the test structure fixed and vary input data, initial state, or expected result. This organization is called **parameterized testing**. This lesson guides identifying cases suitable for parameterization, designing parameter sets, defining expected results per case, organizing execution outputs, and avoiding turning one large unreadable test into a meaningless list of data.

## Learning Objectives

After this lesson, you can:

1. Explain parameterized tests and the benefits of separating test structure from data.
2. Identify cases that share the same behavioral structure and qualify for parameterization.
3. Distinguish parameterized tests from hand-written loops, data-driven testing, test generators, and property-based testing.
4. Define inputs, preconditions, expected results, and distinct identifiers for each case.
5. Design datasets covering valid, invalid, boundary values, and different states.
6. Choose data representations using tables, objects, fixtures, or data providers.
7. Structure tests so each parameter set produces independent, readable, and traceable results.
8. Apply parameterization to unit, API, component, and UI tests when appropriate.
9. Control setup, cleanup, execution order, and parallel execution across cases.
10. Evaluate benefits, limitations, and risks of parameterized testing in test suite maintenance.

## 1. Opening Scenario: Many Inputs, One Rule

A shipping fee calculation feature applies these rules:

- Orders valued at 500,000 VND or more receive free shipping.
- Orders below the threshold pay a 30,000 VND shipping fee.
- Order value is calculated after applying discounts.

The tester needs to verify these cases:

| Order value after discount | Expected shipping fee |
| ---: | ---: |
| 100,000 VND | 30,000 VND |
| 499,999 VND | 30,000 VND |
| 500,000 VND | 0 VND |
| 650,000 VND | 0 VND |

If written as four separate tests, each test repeats the same steps: create order, pass order value, call the fee calculation function, and compare results. The main difference lies only in input data and expected result.

We can describe one shared test structure:

1. Prepare order value.
2. Call shipping fee calculation rule.
3. Compare actual fee with expected fee.

Then supply four parameter sets. Each dataset forms an individual execution case within the same structure.

This is the core idea of parameterized testing: **one behavioral structure can execute with multiple independent parameter sets**.

However, not every test belongs in one shared structure. If a case requires a different workflow, different permissions, or an expected result based on a different rule, forcing them into the same test can make content hard to understand. Before parameterizing, identify what is genuinely identical.

## 2. What Is Parameterized Testing?

**Parameterized testing** is a test design approach where the test structure is written once and executed multiple times with different parameter sets.

A parameter set may contain:

- Input data.
- Preconditions.
- Initial state.
- Configuration or variants.
- Expected result.
- Case identifier and descriptive label.

Conceptual example:

~~~text
test_calculate_shipping_fee(input_amount, expected_fee):
    actual_fee = calculate_shipping_fee(input_amount)
    assert actual_fee == expected_fee

data:
    (100000, 30000)
    (499999, 30000)
    (500000, 0)
    (650000, 0)
~~~

This is pseudocode illustrating the concept, not syntax of a specific framework.

### 2.1. Test Structure and Test Data

A parameterized test has two parts:

- **Test structure:** the fixed part describing Arrange, Act, and Assert.
- **Parameter set:** the values that vary across executions.

The structure must be clear enough to apply to every parameter set in the dataset. If each parameter set demands a significantly different sequence of operations, you may need to split into separate tests or create separate parameter groups.

### 2.2. Each Parameter Set Is an Execution Case

A parameterized test should not produce just one combined verdict for the entire list. Each dataset needs its own result:

- Able to tell which case Passed.
- Able to tell which case Failed.
- Able to re-run a single case individually.
- Able to link defects to a specific dataset.
- Able to compare results across versions.

If the framework only reports one aggregate test failure without showing which parameter set caused the error, improve case identifiers or organization.

### 2.3. Parameterization Does Not Lower Test Quality Requirements

Writing a test once does not automatically verify all data properly. You still need:

- Justified expected results.
- Data representing the conditions under test.
- Clear identifiers for each case.
- Appropriate setup and cleanup.
- Sufficient evidence to draw conclusions.

Parameterization reduces code duplication and clarifies case sets; it does not automatically create good coverage.

## 3. When Do Cases Share the Same Behavioral Structure?

Before putting multiple datasets into one parameterized test, determine whether they share the same structure.

### 3.1. Same Main Action

Cases are usually suitable when they:

- Call the same function or endpoint.
- Follow the same sequence of operations.
- Have the same type of preconditions.
- Are evaluated under the same rule.
- Differ only in data, state, or expected result.

Example testing a phone number normalization API:
- Number with country code.
- Number with spaces.
- Number with hyphens.
- Number already in standard format.

If all call the same API and output rules are consistently defined, they can be parameterized.

### 3.2. Same Type of Expected Result

Cases may return different results yet need a shared oracle or evaluation method.

Example:
- Valid data must be accepted.
- Invalid data must be rejected with an error code per contract.

Parameters `expected_status` and `expected_error_code` can be used per dataset, provided every case verifies the same API contract.

If one group verifies HTTP responses, another verifies emails, and another verifies refund workflows, the behavioral structure has diverged and should be split.

### 3.3. Same Test Boundary

Tests at the same boundary are easier to parameterize:

- Same calculation function.
- Same API endpoint.
- Same component.
- Same UI page and flow.
- Same adapter or service contract.

Do not force a unit test and an end-to-end test into the same structure just because they share a few input values. Their costs, setups, oracles, and evidence types differ.

### 3.4. When to Split?

Split if:
- One case involves an extra significant business step.
- Preconditions differ radically from the rest.
- One group needs different mocks or dependencies.
- Expected results cannot be expressed clearly with the same structure.
- One case has special side effects or cleanup.
- The test name becomes generic and hard to understand.
- One error causes the whole group of independent cases to be skipped.

You can parameterize within smaller groups instead of building one single test for every situation.

## 4. Distinguishing Parameterized Tests from Related Approaches

| Approach | Characteristics | Example |
| --- | --- | --- |
| Parameterized test | One test structure run with multiple explicit parameter sets | Same shipping fee test with four values |
| Hand-written loop | Test loops through data inside one single execution | `for` loop over amount list then assert |
| Data-driven testing | Test data managed separately from logic, often loaded from tables or external sources | Reading cases from CSV or JSON |
| Test generator | Generates data or cases according to rules | Generating random strings of defined length |
| Property-based testing | Generates many inputs to verify a general property | For all non-negative quantities, total amount is non-negative |
| Combinatorial testing | Selects parameter combinations to cover interactions between factors | Pairwise across browser, OS, and locale |

These approaches can be combined. A data provider can feed a parameterized test; a generator can build parameter sets; a property-based test can use a framework for automated data generation.

### 4.1. Parameterized Test vs. Hand-Written Loop

Hand-written loop:

~~~text
for each case in cases:
    actual = calculate(case.input)
    assert actual == case.expected
~~~

Parameterized tests usually let the framework treat each parameter set as a separate execution. This enables:
- Reporting per case.
- Re-running an individual case.
- Integrating with test filters.
- Displaying case names.
- Collecting timing and logs per case.

Loops can still suit an aggregate check, yet when one value fails, a loop may abort early or report unclear errors unless each element is handled explicitly.

### 4.2. Parameterized Test vs. Data-Driven Testing

Data-driven testing emphasizes separating data from logic. Data sources may be:
- Inline tables in code.
- CSV/JSON files.
- Fixtures.
- Test databases.
- Data management APIs.
- Framework data providers.

Parameterized testing emphasizes executing one test structure with multiple datasets. Thus the two concepts often go together without being strictly identical.

### 4.3. Parameterized Test vs. Property-Based Testing

Parameterized tests usually use a pre-selected set of cases written by the author. Property-based testing describes properties and lets a tool generate many inputs.

Example:
- Parameterized: test addition with `0`, `1`, `10`, and `-1`.
- Property-based: for all integers `a` and `b` within safe domain, `add(a, b)` must satisfy the defined property.

Property-based testing can uncover edge cases that explicit datasets missed. When a failure is found, save the seed or shrunk example to reproduce it.

## 5. Designing Parameter Sets

A parameter set should contain all information needed to run and evaluate a case.

### 5.1. Commonly Used Fields

| Field | Purpose | Example |
| --- | --- | --- |
| Case ID | Stable identifier | SHIP-BOUNDARY-03 |
| Name/description | Brief explanation of situation | At free-shipping threshold |
| Input | Input value | 500000 |
| Preconditions | Required state | Valid cart, products in stock |
| Configuration | Relevant config | Currency = VND |
| Expected result | Expected outcome | Shipping fee = 0 |
| Tags | Categorization and filtering | boundary, checkout |
| Risk/priority | Priority level | High |
| Evidence hint | Evidence to capture | Response and order total |

Not every dataset needs all fields. Yet for tests with many conditions or high risk, explicit metadata aids management and traceability.

### 5.2. Each Row Must Be Self-Describing

Avoid datasets containing cryptic bare values:

~~~text
(1, 0)
(2, 30000)
(3, 30000)
~~~

Readers cannot tell what 1, 2, 3 represent.

Use named fields or case names:

~~~text
case_id: "SHIP-01"
description: "Order below threshold"
order_total: 100000
expected_fee: 30000
~~~

Named data makes reports readable and reduces mistakes when adding or reordering cases.

### 5.3. Do Not Hide Key Data Inside Helpers

A helper can populate default values, yet attributes directly affecting the expected result should be explicitly visible.

For example, a free-shipping test needs to show:
- Whether total is calculated before or after discount.
- Currency.
- Delivery region.
- Free-shipping threshold.
- Base fee.

If these values are hidden in a factory, reviewers struggle to see why the case expects free shipping.

### 5.4. Use Clear Data Types and Units

Do not reuse one field for values in different units without notes.

Examples:
- `amount_minor_units = 500000` could mean VND or minor units depending on the system.
- `timeout_ms = 3000` is milliseconds.
- `age_years = 18` is years.
- `discount_rate = 0.1` is a 10% rate.

Field names and schemas must clarify units, nullability, numeric types, and formats.

## 6. Selecting High-Value Test Data

### 6.1. Valid Paths

Datasets need at least one case representing accepted behavior.

Examples:
- Active account.
- Quantity within valid domain.
- Unexpired discount code.
- API request with all required fields.

### 6.2. Invalid Paths

Add cases for:
- Missing required data.
- Wrong format.
- Out-of-bounds values.
- Insufficient permissions.
- State disallowing the operation.
- Non-existent reference values.

Expected results must follow the contract, not assume every error returns the same code.

### 6.3. Boundary Values

With a free-shipping threshold of 500,000 VND, useful datasets include:
- 499,999: just below threshold.
- 500,000: right on threshold.
- 500,001: just above threshold.

Add `0`, maximum value, and negative values if the data domain allows them or requires testing rejection.

### 6.4. Equivalence Partitioning

Divide data into groups expected to behave similarly, then pick representatives.

Example quantity field from 1 to 99:
- Less than 1.
- From 1 to 99.
- Greater than 99.
- Non-numeric.
- Blank.

Parameterized tests run each representative through the same verification structure.

### 6.5. Decision Tables and Multiple Conditions

When outcomes depend on multiple conditions, parameter sets can represent rows of a decision table.

Example free shipping when region is supported and order meets threshold:

| Case | Supported region | Meets threshold | Expected |
| --- | --- | --- | --- |
| SHIP-01 | Yes | Yes | Free |
| SHIP-02 | Yes | No | Charged |
| SHIP-03 | No | Yes | Charged |
| SHIP-04 | No | No | Charged |

Each row is a parameter set. Adding factors like customer tier, shipping method, or promo codes rapidly grows combinations. Scope by risk or use pairwise/combinatorial techniques.

## 7. Determining Expected Results for Each Parameter Set

Parameterized tests are reliable only when each dataset has a proper oracle.

### 7.1. Expected Results Need Not Be Identical

One test structure can have different expected results.

Examples:
- Valid input → status 200.
- Malformed input → status 400 and specific error code.
- User lacks permission → status 403.
- Resource not found → status 404.

A test can accept `expected_status` and `expected_error_code` as parameters, provided every case verifies the same API contract.

### 7.2. Do Not Compute Expected Results Using the Logic Under Test

If a test calls the same fee calculation function to produce the expected value, and calls it again for the actual value, the test can always Pass even when the logic is broken.

Expected results should come from:
- Confirmed business rules.
- Independently reviewed data tables.
- Hand-calculated values for key cases.
- An independent oracle.
- Another verified reference model.

For example, with the 500,000 VND threshold, the expected fee table must come from specifications rather than calling the production function to auto-fill values.

### 7.3. Verify Multiple Aspects Without Blurring the Objective

A parameter set may contain:
- Expected status.
- Expected body fields.
- Expected side effects.
- Expected error code.

If assertions serve one API objective, this makes sense. If the test begins checking multiple independent behaviors, split into separate test structures.

### 7.4. When Expected Results Depend on Data

Example order total:
- `subtotal = unit_price × quantity`
- `discount` varies by code.
- `shipping_fee` varies by region and threshold.
- `total = subtotal - discount + shipping_fee`.

Pass each component and an explicit `expected_total`. For rounding or currency rules, use numeric types and calculation rules per spec, avoiding floating-point numbers where unsuitable.

## 8. Organizing Data in Code

Exact syntax depends on the framework, yet several common representations apply broadly.

### 8.1. Inline Data Tables

~~~text
cases = [
    { id: "SHIP-01", total: 100000, expected_fee: 30000 },
    { id: "SHIP-02", total: 499999, expected_fee: 30000 },
    { id: "SHIP-03", total: 500000, expected_fee: 0 },
    { id: "SHIP-04", total: 650000, expected_fee: 0 }
]

parameterized_test(cases):
    actual = calculate_shipping_fee(case.total)
    assert actual == case.expected_fee
~~~

Pros:
- Data sits next to the test.
- Easy to review for small case sets.
- Few external file dependencies.

Limits:
- Test file can grow long for large datasets.
- Avoid mixing data logic with test logic.

### 8.2. Data Providers or Method Sources

A data provider is a function supplying parameter sets to a test.

~~~text
shipping_fee_cases():
    return [
        case("below threshold", 499999, 30000),
        case("at threshold", 500000, 0),
        case("above threshold", 500001, 0)
    ]

test_shipping_fee(case):
    assert calculate_shipping_fee(case.total) == case.expected_fee
~~~

Pros:
- Reusable data.
- Can construct structured data.
- Separates preparation from assertions.

Avoid providers with side effects or global state dependencies. Providers should be readable, stable, and determine data before tests run.

### 8.3. CSV or JSON Files

External sources fit when:
- Data is large.
- Non-coders need to review.
- The same dataset is used across multiple tools.
- Data changes independently of test code.

Control:
- Schema.
- Encoding.
- Data types.
- File versioning.
- Rules for blank lines.
- Date, number, and locale formats.
- Protection of sensitive data.

Do not store real passwords, tokens, or personal data in CSV files without appropriate protection and access control.

### 8.4. Fixtures and Factories

When each case requires complex state, use fixtures or factories to build preconditions from parameters.

Examples:
- `account_status` is ACTIVE or LOCKED.
- `order_state` is PENDING_PAYMENT or DELIVERED.
- Different `tenant_id`.
- `inventory_quantity` set per case.

Factories must create valid data with clear relationships. If one parameter mutates multiple related states, document that in the dataset or clearly named helper.

## 9. Identifying and Reporting Each Case

### 9.1. Test Names Must Display Meaningful Data

A report saying `test_calculate_shipping_fee[case3]` is less useful than:

- `shipping_fee_below_threshold`
- `shipping_fee_at_threshold`
- `shipping_fee_above_threshold`

Case names can include a stable ID and short description. Avoid stuffing full payloads or sensitive data into test names.

### 9.2. Stable Case IDs

IDs should be:
- Unique within the suite or domain.
- Independent of row order in a file.
- Easy to link to requirements and defects.
- Stable when reordering data.
- Free of personal information.

Example: `SHIP-BOUNDARY-03`.

### 9.3. Independent Per-Case Reporting

For each parameter set, record:
- Case ID.
- Test name.
- Input or fixture reference.
- Expected result.
- Actual result.
- Execution status.
- Build and environment.
- Logs or evidence.
- Defect link if Failed.

If the framework does not report individually by default, split into test instances or configure per-case display names.

### 9.4. Preserve History When Data Changes

When updating datasets:
- Version the data source if needed.
- Log changes to case IDs or expected results.
- Keep test run history.
- Link results to dataset version.
- Review impacts on old reports and defects.

## 10. Complete Example: Parameterizing Password Validation API Testing

### 10.1. Assumed Rules

Suppose the registration API specifies:
- Password must be 12 to 64 characters long.
- Must contain at least one uppercase letter, one lowercase letter, and one digit.
- Whitespace-only strings are rejected.
- API returns validation error per contract when invalid.

Specific rules in real projects must come from approved product specs. The example below merely illustrates parameter organization.

### 10.2. Dataset

| Case ID | Test password | Expected |
| --- | --- | --- |
| PWD-01 | `Abcdefgh1234` | Valid |
| PWD-02 | `Abc123` | Invalid: too short |
| PWD-03 | `abcdefghijkl` | Invalid: missing uppercase and digit |
| PWD-04 | `ABCDEFGHIJKL` | Invalid: missing lowercase and digit |
| PWD-05 | `Abcdefghijkl` | Invalid: missing digit |
| PWD-06 | String longer than 64 chars | Invalid if exceeding limit |
| PWD-07 | Whitespace-only string | Invalid: whitespace only |

In real tests, do not store real passwords. Use synthetic test values and avoid logging secrets.

### 10.3. Test Structure

~~~text
test_password_validation(case):
    response = register_api(
        username = unique_test_username(case.id),
        password = case.password
    )

    assert response.status == case.expected_http_status
    assert response.error_code == case.expected_error_code
~~~

Valid cases need appropriate expected status and body; invalid cases need specific error codes per API contract. Split into two groups if success and failure flows differ significantly in side effects or cleanup.

### 10.4. Controls Required

- Each case uses a unique username to avoid data collisions.
- Prevent duplicate account creation across tests.
- Clean up accounts if the API creates a record before returning an error.
- Never log passwords.
- Clarify length rules by Unicode characters vs. bytes.
- Clarify leading/trailing whitespace handling.
- Record contract version.

This example shows parameterization requires data and expected-result management; changing only passwords while sharing one username causes cases to interfere with one another.

## 11. Parameterizing for APIs and Response Validation

Parameterized API tests commonly fit:
- Multiple valid request variants.
- Multiple validation cases.
- Status codes and error codes.
- Roles or access permissions.
- Query parameters.
- Contract versions.
- Boundary values.

### 11.1. Request Validation Example

A product creation API requires:
- `name` non-empty.
- `price` greater than 0.
- `currency` in supported set.
- `quantity` is a non-negative integer.

Cases can be defined:

| Case | Name | Price | Currency | Quantity | Expected |
| --- | --- | ---: | --- | ---: | --- |
| API-01 | Product A | 100000 | VND | 1 | Accepted |
| API-02 | Empty | 100000 | VND | 1 | Rejected |
| API-03 | Product B | 0 | VND | 1 | Rejected |
| API-04 | Product C | -10 | VND | 1 | Rejected |
| API-05 | Product D | 100000 | XYZ | 1 | Rejected |
| API-06 | Product E | 100000 | VND | -1 | Rejected |

If the API returns distinct errors per field, the dataset should include `expected_error_code` and possibly `expected_field`.

### 11.2. Do Not Check Only Status Codes

An API may return 400 for every error while specifying the failing field in the body. If the contract specifies error codes, messages, or field paths, verify those fields.

However, avoid exact message string matching if messages may be localized or tweaked without breaking the contract. Prefer stable error codes and field paths.

### 11.3. Group by Outcome Category

If valid and invalid data have different setups or side effects, use two parameterized tests:
- `create_product_accepts_valid_input`
- `create_product_rejects_invalid_input`

This naming makes reports clearer than a catch-all `test_create_product_all_cases`.

## 12. Parameterizing for UI and User Journeys

Parameterized tests work for UI when multiple cases execute the same interaction sequence.

Example registration form:
- Blank email.
- Invalid email format.
- Valid email.
- Name too long.
- Terms agreement unchecked.

### 12.1. Keep Interaction Structure Clear

A UI test can:
1. Open registration page.
2. Fill data from parameter set.
3. Submit form.
4. Observe message or navigation.
5. Verify state.

Do not parameterize every form field in one test if fields follow different rules and error displays. Group by validations sharing similar feedback behavior.

### 12.2. Isolate UI Data

- Use a unique email per case.
- Reset form before each execution.
- Do not share sessions if tests alter login state.
- Delete test accounts created successfully.
- Wait for specific UI conditions instead of fixed sleeps.

### 12.3. Watch Ordering and Shared Data

Parameterized tests must not depend on a previous case creating or deleting data. Each case must prepare its own state or reference immutable fixtures. If the framework runs in parallel, data and accounts need separate namespaces.

## 13. Multiple Parameters and Data Combinations

A test can have multiple parameters:
- User role.
- Account status.
- Order type.
- Payment method.
- Platform.
- Locale.

When each parameter has several values, combinations grow quickly.

Example:
- 3 roles.
- 4 account statuses.
- 3 payment methods.
- 2 locales.

Total full combinations:

\[
3 \times 4 \times 3 \times 2 = 72
\]

72 cases can be time-consuming and hard to maintain.

### 13.1. Full Cartesian Product

Running all combinations makes sense when:
- Input domain is small.
- Every combination is meaningful.
- High risk requires exhaustive checks.
- Time and resources allow.

Do not generate all combinations just because the framework allows it. Some combinations may be invalid or inapplicable.

### 13.2. Pairwise and Combinatorial Selection

Pairwise testing selects a case set so every pair of parameter values appears at least once, shrinking count compared to a full Cartesian product.

Pairwise helps when bugs arise from two-factor interactions, yet it does not guarantee catching bugs depending on three or more factors. For high risk, higher-order combinations or risk-selected cases may be needed.

### 13.3. Exclude Invalid Combinations

Examples:
- A LOCKED account cannot hold a valid new session.
- COD payment method does not use a payment gateway.
- Unsupported locales are out of scope.
- DELIVERED order status cannot pair with PENDING shipping status in standard data models.

Document constraints explicitly rather than generating nonsense combinations and silently skipping them.

### 13.4. Naming Combinations

Case names should describe key factors without getting overly long.

Examples:
- `customer_active_card_vi`
- `customer_locked_card_vi`
- `admin_active_cod_en`

Use short IDs and metadata in reports to keep names concise.

## 14. Controlling Setup, Cleanup, and Parallel Execution

### 14.1. Per-Parameter-Set Setup

Each case needs independent preparation when data can mutate.

Examples:
- Create account by case ID.
- Create dedicated order.
- Attach correlation ID.
- Load appropriate fixture.
- Verify preconditions before Act.

Do not create a single account and let cases mutate its state sequentially if the framework might run in parallel.

### 14.2. Per-Case Cleanup

After each case:
- Revoke sessions.
- Delete test accounts or orders.
- Clean messages and files by owner ID.
- Reset mocks/spies.
- Restore fixtures if the test had side effects.
- Log cleanup status.

If cleanup runs only once after the entire suite, one failing case can pollute state for all remaining cases.

### 14.3. Parallel Execution

Parameterized tests are easily distributed in parallel by frameworks. Verify:
- Unique data names and IDs.
- No shared mutable accounts.
- Not consuming the same single-use codes.
- Not resetting shared resources.
- No shared mock state.
- No dependency on case order.
- Not writing to the same file or mailbox without isolation.

### 14.4. Order-Dependent Tests Should Be Expressed Separately

If one case requires data created by the previous case, it may be a workflow test or state transition test. Do not pretend cases are independent just by placing them inside one parameterized test.

Create fixtures for initial states or split transition-chain tests into a dedicated structure.

## 15. Evaluating and Maintaining Parameterized Tests

### 15.1. When Adding a Parameter Set

Before adding a case, ask:
- Which condition or risk does this case represent?
- What behavioral difference does it verify?
- Is the expected result justified?
- Does it duplicate an existing case?
- Does it need separate setup or cleanup?
- Do name and ID support traceability?

Do not add data merely to inflate test counts.

### 15.2. When Requirements Change

If the free-shipping threshold changes from 500,000 to 600,000:
- Update boundary cases.
- Verify expected results.
- Review cases just below, at, and above the new threshold.
- Check requirement traceability.
- Update fixtures or data sources.
- Preserve history of prior runs.

### 15.3. When One Case Fails

- Identify the specific Case ID and data.
- Save actual/expected values.
- Verify setup and environment.
- Re-run that single case if possible and safe.
- Check whether the defect depends on one value or a combination.
- Do not re-run the entire list if only one case needs investigation.

### 15.4. When Tests Become Hard to Read

Signs:
- Dataset has too many optional fields.
- Many `if` branches in the test body.
- Expected results computed with confusing conditions.
- Some cases skip most of the structure.
- Test name does not describe the situation.
- Setup/cleanup has many exceptions.

How to improve:
- Split into test groups by behavior.
- Create dedicated data types per group.
- Separate expected-result calculation logic.
- Use business-named helpers.
- Keep each test structure to one clear objective.

## 16. Common Mistakes in Parameterization

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Combining different behaviors in one test | Branch-heavy, hard-to-read test body | Group by structure and oracle |
| Using unnamed data | Hard-to-read and untraceable reports | Add Case ID and description |
| Taking expected result from logic under test | Test may always Pass | Use an independent oracle |
| Reporting only one aggregate result for entire list | Hard to identify failing case | Give each parameter set its own result |
| Sharing mutable data | Cases interfere with one another | Create per-case fixtures |
| Ignoring boundary values | Misses bugs at thresholds | Add below/at/above boundary cases |
| Generating all combinations mechanically | Huge suite with meaningless cases | Select combinations by risk |
| Ignoring constraints | Creates impossible states | Document and apply exclusion constraints |
| Using loops that hide failures | One error stops or obscures cases | Use parameterized execution/reporting |
| Running parallel with shared resources | Race conditions and flakiness | Dedicated namespaces, IDs, and cleanup |
| Not versioning datasets | Cannot reproduce history | Tag dataset version or commit |
| Adding cases solely for coverage count | Duplicate tests with low value | Link each case to a condition/risk |

## 17. Practice Exercise: Parameterizing Transfer Limit Tests

### Context

An internal transfer API has assumed rules:

- Amount must be greater than 0.
- Each transaction must not exceed 100,000,000 VND.
- Source account must be ACTIVE.
- Source account must have sufficient balance.
- Destination account must exist and be eligible to receive funds.
- When accepted, the system creates a transaction reference.
- Invalid requests must not alter balances.

Exact rules in real projects must come from approved specifications.

### Tasks

1. Identify cases sharing the same behavioral structure to parameterize.
2. Create a dataset for amounts `0`, `1`, `100,000,000`, and `100,000,001` VND.
3. Add cases for insufficient balance and locked source account.
4. Define expected status and error codes against a clear assumed API contract.
5. Design how to create separate accounts and balances per case.
6. Specify before/after balance assertions.
7. State how to isolate when the framework runs cases in parallel.
8. Identify which cases should split into separate test structures.

### Analysis Hints

**1. Group by structure**

There can be an amount-validation test group:
- Calls the same endpoint.
- Same request shape.
- Expected result is accept or reject by amount.

There can be a separate group for account status and balance if preconditions or data creation differ significantly.

**2. Amount dataset**

| Case ID | Amount | Expected |
| --- | ---: | --- |
| TRF-01 | 0 | Reject |
| TRF-02 | 1 | Accept if other conditions hold |
| TRF-03 | 100,000,000 | Accept if other conditions hold |
| TRF-04 | 100,000,001 | Reject |

**3. Expected results**

Example assumed contract:
- Invalid input amount: HTTP 400, `INVALID_AMOUNT`.
- Exceeds limit: HTTP 422, `TRANSFER_LIMIT_EXCEEDED`.
- Locked source: HTTP 403, `ACCOUNT_NOT_ACTIVE`.
- Insufficient balance: HTTP 409, `INSUFFICIENT_FUNDS`.
- Success: HTTP 201 and transaction reference.

Do not use these sample codes if the real API specifies otherwise.

**4. Setup**

Each case creates:
- Dedicated source account.
- Dedicated destination account.
- Balance per condition.
- Appropriate tenant/owner.
- Dedicated correlation ID and idempotency key.

**5. Assertions**

- Valid cases: source balance decreases properly, destination balance increases properly, one transaction reference exists.
- Invalid cases: both balances unchanged, no successful transaction created.
- Check audit/event per contract if within scope.

**6. Parallel execution**

Use separate accounts and keys per Case ID; do not share funding sources. Clean up by test run ID, avoiding resetting shared test accounts.

**7. Splitting tests**

If the LOCKED account test requires a special account-locking sequence or special permissions, consider a separate test. If it only checks the endpoint rejects when source is already LOCKED, fixtures can be used and parameterized by status if structure matches.

## 18. Knowledge Self-Check

**Question 1.** What is parameterized testing?

**Answer:** Running the same test structure with multiple parameter sets, where each dataset forms a separate execution case with its own outcome.

**Question 2.** When are two cases suitable for parameterization?

**Answer:** When they share the same main action, same kind of preconditions, same test boundary, and same evaluation method; differences lie mainly in data or expected results expressible clearly via parameters.

**Question 3.** How does parameterized testing differ from data-driven testing?

**Answer:** Parameterized testing focuses on running one test structure with multiple parameter sets; data-driven testing emphasizes separating data from logic and may use various data-supply mechanisms.

**Question 4.** Why does each parameter set need a Case ID?

**Answer:** So reporting, re-running, defect tracking, and requirement linking do not depend on row order or list position.

**Question 5.** Should expected results be generated using the production function under test?

**Answer:** No. That can cause the test to repeat the implementation's own bugs. Expected results must come from an independent oracle or verified data.

**Question 6.** When should a parameterized test be split into multiple groups?

**Answer:** When cases differ significantly in behavioral structure, preconditions, dependencies, side effects, or evaluation methods.

**Question 7.** Does pairwise guarantee catching every combinatorial bug?

**Answer:** No. Pairwise guarantees pair coverage per design, while bugs depending on three or more factors may need higher-order combinations or risk-based tests.

**Question 8.** Why is dedicated data needed when running parameterized tests in parallel?

**Answer:** To avoid race conditions, mutual state mutation, ID collisions, and accidentally cleaning up another case's resources.

## 19. Summary

Parameterization helps organize cases sharing the same behavioral structure into one test executable across multiple datasets:

- **Test structure** describes the action and evaluation; **parameter set** provides input, preconditions, and expected result for each run.
- Each parameter set should have a Case ID, clear name, explicit types/units, and a justified expected result.
- Combine only cases sharing the same structure, boundary, and compatible evaluation; split groups when behaviors or setups differ significantly.
- Parameterized tests can combine with data providers, CSV/JSON, fixtures, factories, or generators.
- Datasets should include valid paths, invalid paths, boundary values, equivalence partitions, and risk-based condition combinations.
- Expected results must come from an independent oracle, never directly from the logic under test.
- Reports need per-case outcomes so individual cases can be re-run and traced to defects.
- Setup, cleanup, unique IDs, and dedicated namespaces keep cases independent, especially in parallel runs.
- Pairwise reduces combination counts but does not replace risk analysis or higher-order combination testing where needed.
- Parameterization is not an end in itself; a readable, valuable, maintainable test matters more than how many cases are crammed into one structure.

**Practical rule:** before parameterizing, prove that cases genuinely share the same behavioral structure and a clear evaluation method. Then name each dataset, establish independent expected results, and ensure every execution can be reported, re-run, and traced individually.