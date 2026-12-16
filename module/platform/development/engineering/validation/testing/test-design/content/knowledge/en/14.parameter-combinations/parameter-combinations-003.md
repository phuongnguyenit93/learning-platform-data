# Pairwise Testing and the Meaning of Pairwise Coverage

## Objectives and Scope

A feature often depends on many parameters simultaneously: operating system, browser, user role, payment method, region, account type, configuration, input data, and current state. If every combination is tested, the number of test cases can grow very quickly. With 5 parameters, each having 4 values, exhaustive testing requires 4 × 4 × 4 × 4 × 4 = 1,024 combinations. As parameters or values are added, cost grows exponentially.

**Pairwise testing** is a combinatorial testing technique in which the test suite is chosen so that every valid value pair of every pair of parameters appears at least once. This technique is grounded in the practical observation that many interaction defects arise from combining two factors—for instance, browser and operating system, role and access permission, or payment method and currency. Pairwise helps reduce the number of combinations to execute while maintaining measurable pair coverage.

Within **VALIDATION_TESTING_TEST_DESIGN**, pairwise is a way to select test data and conditions after requirements have been analyzed. The designer must still determine equivalence classes, boundary values, business rules, parameter constraints, and expected results. A pairwise table does not create an oracle by itself; it only specifies which parameter combinations need to appear in the test cases.

After this lesson, learners will be able to:

- Explain pairwise testing and distinguish it from exhaustive combinatorial testing.
- Identify parameters, parameter values, and constraints among them.
- Explain the meaning of a value pair and the pairwise coverage criterion.
- Create a simple pairwise test suite and verify its coverage.
- Distinguish pairwise from higher-strength testing such as 3-way or t-way.
- Handle infeasible combinations, parameter dependencies, and excluded values.
- Combine pairwise with equivalence partitioning, boundary value analysis, and risk-based testing.
- Evaluate the limitations of pairwise and supplement important business combinations.
- Link each test case to requirements, parameters, combinations, and expected results.
- Report design coverage separately from pass/fail execution results.

## 1. What Is Pairwise Testing?

Pairwise testing, also known as all-pairs testing, is a combination-based testing technique. Given a set of input parameters, the technique selects test cases so that every possible value pair for each pair of parameters is covered at least once.

For example, consider a login feature dependent on three parameters:

- Operating system: Windows or macOS.
- Browser: Chrome or Firefox.
- Role: Admin or Member.

With exhaustive testing, we need:

\[
2 \times 2 \times 2 = 8 \text{ combinations}
\]

Pairwise can cover every value pair using 4 test cases:

| Test | Operating System | Browser | Role |
|---|---|---|---|
| T1 | Windows | Chrome | Admin |
| T2 | Windows | Firefox | Member |
| T3 | macOS | Chrome | Member |
| T4 | macOS | Firefox | Admin |

These four tests cover all value pairs between:

- Operating system and browser.
- Operating system and role.
- Browser and role.

For example, the Windows–Chrome pair appears in T1; Windows–Firefox in T2; macOS–Chrome in T3; macOS–Firefox in T4. Similarly, every pair between browser and role appears at least once.

This test suite does not contain all eight three-dimensional combinations. It does not check every operating system–browser–role triple. It ensures that every value pair of each parameter pair has appeared.

### 1.1. What Does "Pairwise" Mean?

Suppose there are parameters A, B, and C:

- A has values A1, A2.
- B has values B1, B2.
- C has values C1, C2.

The parameter pairs to examine are:

- (A, B)
- (A, C)
- (B, C)

For parameter pair (A, B), the value pairs are:

- (A1, B1)
- (A1, B2)
- (A2, B1)
- (A2, B2)

Pairwise requires all of these valid value pairs to appear in at least one test case. The same condition applies to (A, C) and (B, C).

One test case contains one value for A, one value for B, and one value for C. Thus, each test case contributes one value pair for each parameter pair.

### 1.2. Pairwise Does Not Mean Every Pair of Test Cases

Distinguish between:

- **Parameter pair:** e.g., operating system and browser.
- **Value pair:** e.g., Windows and Chrome.
- **Test case:** a row of data containing one value for each parameter.
- **Transition pair:** a different concept in state testing describing two consecutive transitions.

Pairwise concerns value pairs between parameters within the same test case. It is not a technique for pairing test cases with each other.

### 1.3. Why Is Pairwise Useful?

Pairwise helps to:

- Reduce the number of test cases compared to exhaustive combinatorial testing.
- Systematically cover two-parameter interactions.
- Limit arbitrary or unjustified data choices.
- Easily explain and measure combinatorial coverage.
- Serve well when features have many configurations, environments, roles, or input options.
- Create smaller regression suites when many combinations must be checked quickly.

This technique is particularly suitable when the parameter count is large and most interaction defects are expected to surface from pairs of factors. For financial flows, security, or rules with multi-condition dependencies, stronger combinations must be added.

## 2. Parameters and Parameter Values

Before creating a pairwise suite, the input dimensions must be modeled properly.

A **parameter** is a variable element that can change and affect the behavior under test. A **value (level)** is a specific option of a parameter.

Example:

| Parameter | Values |
|---|---|
| Operating System | Windows, macOS, Linux |
| Browser | Chrome, Firefox, Safari |
| Role | Admin, Member, Guest |
| Payment Method | Card, Bank Transfer, E-wallet |
| Region | Urban, Suburban |

This example has 5 parameters with value counts of 3, 3, 3, 3, and 2 respectively.

### 2.1. Selecting Parameters by Requirements and Risk

Do not add every data field into the model simply because it exists. A parameter should be included when it can affect the behavior under test.

Common sources of parameters:

- Environment configuration: OS, browser, device, version.
- User attributes: role, account type, account status.
- Business choices: payment method, delivery type, membership tier.
- Input data: data type, value class, numeric range, format.
- State: order status, transaction status, approval status.
- Integration: provider, API version, callback type.
- Permissions and policies: access rights, supported regions, account limits.

A parameter can be modeled as several values representing equivalence classes instead of listing every concrete value. For example, age can be partitioned into below threshold, at threshold, within valid range, and above threshold. The selection must rely on source rules.

### 2.2. Parameter Values Must Have Testing Meaning

Parameter values should represent distinct behaviors or configurations. Avoid creating values that differ only superficially without producing a difference worth testing.

For instance, if an API normalizes uppercase and lowercase before processing, two text values differing only by case may fall in the same class for a given rule. However, if product codes are case-sensitive, they must be kept as separate values.

Values may include:

- Nominal values.
- Boundary values.
- Valid and invalid classes.
- Default value when a parameter is omitted.
- Special values such as null or empty string if the contract distinguishes them.
- Values tied to risk or defect history.

Pairwise does not replace equivalence partitioning. If a parameter has millions of values, partition the domain into classes first and pick appropriate representatives.

### 2.3. Do Not Confuse Parameters with Execution Steps

A test case may have multiple steps, yet not every step is a parameter. For example, login may involve entering credentials, submitting a form, and receiving a response. The parameters might be role, account status, and authentication type.

The parameter model should focus on elements that vary inputs or conditions. Execution steps belong in the test case's steps section.

## 3. From Exhaustive Combinatorial Testing to Pairwise

### 3.1. Exhaustive Combination

If there are n parameters, each having value counts v1, v2, ..., vn, the total exhaustive combinations are:

\[
N_{\text{all}} = \prod_{i=1}^{n} v_i
\]

For example, with 4 parameters, each having 3 values:

\[
N_{\text{all}} = 3 \times 3 \times 3 \times 3 = 81
\]

With 6 parameters, each having 4 values:

\[
N_{\text{all}} = 4^6 = 4096
\]

Exhaustive testing may be appropriate when combination counts are small or when every combination is mandated by contract, safety, regulation, or risk decisions. For large spaces, execution and maintenance costs may exceed project capacity.

### 3.2. How Does Pairwise Reduce Counts?

Pairwise finds a smaller test set in which every value pair of each parameter pair appears. The required number of tests depends on:

- Number of parameters.
- Number of values per parameter.
- Balance across parameters.
- Constraints among values.
- Required coverage level.
- Generation algorithm or tool.

There is no single simple formula for pairwise test count across all cases. Small configurations can be built manually; with many parameters and constraints, use a covering array generator tool and verify the output.

### 3.3. Illustrative Comparison

For three binary parameters in the login example:

| Method | Test count | What is covered |
|---|---:|---|
| Exhaustive combinations | 8 | All three-parameter combinations |
| Pairwise | 4 | All value pairs of each parameter pair |

Pairwise halves the test count in this example. Savings ratios are not fixed; some configurations yield modest reductions, while others yield dramatic reductions. Never promise a fixed reduction ratio across all projects.

## 4. Verifying Pairwise Coverage

To evaluate whether a test set achieves pairwise coverage, list the parameter pairs and their valid value pairs.

### 4.1. Listing Parameter Pairs

With three parameters A, B, and C, there are three parameter pairs:

| Parameter pair | Value pairs if each parameter has 2 values |
|---|---:|
| A–B | 4 |
| A–C | 4 |
| B–C | 4 |
| Total | 12 |

If all combinations are feasible, there are 12 value pairs to cover.

With n parameters, the number of parameter pairs is:

\[
\frac{n(n-1)}{2}
\]

If parameters have differing numbers of values, the number of value pairs to examine for parameters i and j is:

\[
v_i \times v_j
\]

The total number of value pairs before constraints is:

\[
N_{\text{pairs}} = \sum_{i<j} v_i v_j
\]

This is the number of pairs to check, not the number of test cases to run. One test case covers one pair for each parameter pair.

### 4.2. Example Coverage Matrix

Using the 4-test pairwise table from the beginning, the covered value-pair matrix is:

**Operating System – Browser**

| Value pair | Test |
|---|---|
| Windows – Chrome | T1 |
| Windows – Firefox | T2 |
| macOS – Chrome | T3 |
| macOS – Firefox | T4 |

**Operating System – Role**

| Value pair | Test |
|---|---|
| Windows – Admin | T1 |
| Windows – Member | T2 |
| macOS – Member | T3 |
| macOS – Admin | T4 |

**Browser – Role**

| Value pair | Test |
|---|---|
| Chrome – Admin | T1 |
| Chrome – Member | T3 |
| Firefox – Member | T2 |
| Firefox – Admin | T4 |

Every value pair appears. This is concrete evidence of pairwise coverage for the test suite.

### 4.3. Pairwise Coverage Formula

The ratio can be calculated as:

\[
PairwiseCoverage =
\frac{\text{Number of valid value pairs present}}
{\text{Total number of valid value pairs required}}
\times 100\%
\]

For the example above:

\[
PairwiseCoverage = \frac{12}{12} \times 100\% = 100\%
\]

When constraints exist, the denominator includes only feasible value pairs according to the confirmed model. Do not include impossible combinations in the denominator. If a pair is excluded by a constraint, state the reason and the constraint's source.

### 4.4. Design Coverage Differs from Execution Results

Pairwise coverage measures whether value pairs appear in the test design. It does not indicate:

- Whether tests have been executed.
- Whether tests passed or failed.
- Whether the environment works properly.
- Whether expected results are accurate.
- Whether defects were found.

You can report separately:

| Metric | Meaning |
|---|---|
| Pairwise design coverage | Value pairs included in the designed test suite |
| Execution coverage | Test cases actually executed within scope |
| Pass rate | Ratio of executed tests that passed |
| Failed pair observations | Pairs appearing in tests with failed results |
| Blocked / Not run | Tests lacking results due to execution conditions |

Do not use pass rate as a substitute for pairwise coverage. A suite can have 100% pairwise design coverage before a single test has been run.

## 5. Creating a Pairwise Suite Manually

With small numbers of parameters and values, you can construct the table manually and verify all pairs.

### 5.1. Three Binary Parameters Example

Parameters:

- OS: Windows, macOS.
- Browser: Chrome, Firefox.
- Role: Admin, Member.

Test suite:

| Test ID | OS | Browser | Role |
|---|---|---|---|
| PW-001 | Windows | Chrome | Admin |
| PW-002 | Windows | Firefox | Member |
| PW-003 | macOS | Chrome | Member |
| PW-004 | macOS | Firefox | Admin |

### 5.2. Checking Each Pair

For each parameter pair:

1. List all valid value pairs.
2. Scan the test rows.
3. Mark pairs that appear.
4. Find missing pairs.
5. Add or modify test rows to cover missing pairs.
6. Re-verify all pairs after changes.

Do not just glance at the table and conclude "it looks complete." A pair can be missed even when every individual value has appeared.

### 5.3. Do Not Repeat Values Within the Same Parameter

Each test row should choose exactly one value per parameter. If one test has OS as both Windows and macOS, it is no longer a single input configuration under this model.

If a feature allows multiple simultaneous selections—such as multiple enabled payment methods—model the parameter using an appropriate set structure or configuration state rather than forcing it into a single choice if the contract permits multiple selections.

## 6. Handling Multi-Valued Parameters and Uneven Level Counts

In real projects, parameters often have different numbers of values.

Example:

| Parameter | Values | Level count |
|---|---|---:|
| OS | Windows, macOS, Linux | 3 |
| Browser | Chrome, Firefox, Safari | 3 |
| Role | Admin, Member | 2 |
| Region | North, South, Central | 3 |

You cannot copy the 2 × 2 × 2 table from the earlier example verbatim. The pairwise suite must cover all value pairs between every pair of parameters, even when level counts differ.

### 6.1. Watch Parameters with Many Levels

Parameters with many levels increase the number of value pairs needing coverage. For example, OS with 3 levels and Browser with 3 levels create 9 OS–Browser pairs. Role with 2 levels and Region with 3 levels create 6 Role–Region pairs.

When level counts are uneven:

- Ensure every level of every parameter appears.
- Ensure every feasible value pair between each parameter pair appears.
- Do not merely balance individual value frequencies while missing pairs.
- Re-check pairs after every edit to the table.

### 6.2. Values with Differing Frequencies

A covering array may use some values more often than others. Pairwise requires pair coverage, not that every value appears an equal number of times.

However, if a parameter has a highly skewed real-world usage distribution, the team may need frequency- or risk-based tests to verify common behavior. Pairwise is a combinatorial criterion, not a statistical user model.

### 6.3. Choose Representative Values Before Generating Combinations

If a parameter has hundreds of values, do not feed all of them into a pairwise table. First apply:

- Equivalence partitioning.
- Boundary values.
- Default values.
- Special values.
- Historical defect cases.
- Key configuration levels.

For example, file size can be represented by levels: empty, below limit, at limit, exceeding limit. These are more meaningful classes or boundaries than listing every byte count.

## 7. Constraints Between Parameters

Not every combination is feasible. Some values are permitted only when another parameter has a specific value.

Examples:

- Safari is supported only on macOS within the chosen test scope.
- E-wallet is available only in certain regions.
- Guest accounts cannot access administrative features.
- A payment method supports only certain currencies.
- A device does not support a specific protocol version.

### 7.1. Feasibility Constraints

A feasibility constraint excludes combinations that cannot be set up or do not exist in the environment.

For example, if the test environment has no Safari on Linux, Linux–Safari may be infeasible for UI tests. Record the environment constraint and exclude that pair from the feasible pairs of the corresponding test model.

### 7.2. Business Constraints

A business constraint describes combinations prohibited by product rules. For example, Guest has no permission to access admin functions.

Crucial point: if the system needs to reject that combination, do not exclude it from testing just because it is "invalid." That is precisely an input requiring negative testing.

Distinguish:

- Combinations that cannot be created or are meaningless in the environment: can be excluded from the feasible set, with rationale documented.
- Combinations users can send that the product must reject: retain as negative tests.
- Combinations with unclear rules: flag for confirmation; do not silently exclude or accept.

### 7.3. Constraint Example

| OS | Browser | Feasible in environment? | Notes |
|---|---|---|---|
| Windows | Chrome | Yes | Supported configuration |
| Windows | Firefox | Yes | Supported configuration |
| macOS | Chrome | Yes | Supported configuration |
| macOS | Firefox | Yes | Supported configuration |
| Linux | Chrome | Yes | Supported configuration |
| Linux | Firefox | Yes | Supported configuration |
| Linux | Safari | No | No corresponding execution environment |

If the product can receive a request selecting Safari on Linux via API or configuration, test contract rejection at an appropriate layer. Lacking a browser execution environment does not itself prove the system rejects that configuration properly.

### 7.4. Constraints Can Eliminate Pairs

When a combination is excluded, related value pairs may no longer be feasible. The test generator must know constraints so it does not attempt to produce an unrunnable combination.

However, overly broad constraints can inadvertently eliminate important pairs and lower coverage. Review each constraint with someone familiar with the business domain and environment.

A pair counts as feasible only if it appears in at least one complete configuration satisfying all constraints. Two values that look compatible in isolation may still fail to form a valid configuration when combined with remaining parameters. Therefore, the coverage denominator should be derived from the confirmed set of valid configurations, not merely from checking each constraint locally.

### 7.5. Transparent Constraint Reporting

When reporting pairwise coverage, document:

- List of parameters and values.
- List of constraints.
- Confirmation sources for constraints.
- Value pairs excluded from the denominator.
- Negative combinations tested separately.
- Uncovered pairs and reasons.

Do not report 100% pairwise coverage if pairs were excluded without explanation.

## 8. Combining Pairwise with Equivalence Partitioning and Boundary Value Analysis

Pairwise does not decide which values best represent a parameter. That is the job of other test design techniques.

### 8.1. Equivalence Partitioning First

Suppose a feature applies discounts by membership type:

- Guest.
- Standard.
- Gold.
- Suspended.

These can be treated as separate classes because behavior or benefits may differ. If there are more member statuses sharing the same rule, pick representatives per confirmed class.

Do not pick arbitrary levels and call it pairwise. Ensure the representative level set reflects every distinct behavior the requirement needs verified.

### 8.2. Boundary Values First

Suppose an amount parameter has a free-shipping threshold of 500,000 VND. Representative levels might include:

- Below threshold: 499,999.
- At threshold: 500,000.
- Above threshold: 500,001.

Then combine the amount parameter with region, membership tier, or delivery method using pairwise.

Boundary points still must be retained even if a pairwise tool might select another value within the same class. Do not let test count optimization erase mandatory business boundaries.

### 8.3. Checkout Example

Parameters:

| Parameter | Representative values |
|---|---|
| Membership | Standard, Gold |
| Region | Urban, Suburban |
| Subtotal | 499,999, 500,000, 500,001 |
| Delivery | Standard, Express |

Without constraints, total combinations equal:

\[
2 \times 2 \times 3 \times 2 = 24
\]

Pairwise will choose a smaller set, but the concrete set must be generated and verified using a tool or coverage table. Never claim an arbitrary set of rows is pairwise without verifying all pairs.

After generating the suite, review additional mandatory combinations:

- Gold with an order below threshold.
- Standard at exact threshold.
- Standard just below and just above threshold.
- Regions with different shipping fees.
- Express delivery if surcharges or restrictions apply.
- Combinations that may change the order of applying discounts and shipping fees.

Pairwise provides baseline pair coverage; critical business cases are added based on rules and risk.

## 9. Pairwise and t-Way Coverage

Pairwise is a special case of combinatorial testing with strength 2.

**t-way testing** requires every valid value combination of every group of t parameters to appear at least once.

| Strength | Meaning |
|---|---|
| 1-way | Each value of each parameter appears at least once |
| 2-way | Every value pair between every pair of parameters appears at least once |
| 3-way | Every value combination of every triple of parameters appears at least once |
| 4-way | Every value combination of every quadruple of parameters appears at least once |
| t-way | Covers every valid combination of each group of t parameters |

### 9.1. When Is Pairwise Not Enough?

A defect may surface only when three or more conditions are simultaneously true.

For example:

- Occurs only on macOS.
- Only when using Safari.
- Only when role is Admin.

Each pair among the three factors may work properly, yet the three-factor combination still triggers a bug. Pairwise does not guarantee finding this defect.

Cases where pairwise may fall short:

- Business rules with AND conditions involving three or more parameters.
- Systems with multiple layers of dependent permissions or states.
- Interactions among configuration, version, and data.
- Defects occurring only in a specific multi-dimensional combination.
- Areas with high security or financial risk.
- Defect history showing multi-dimensional interaction bugs.

### 9.2. Increasing Strength by Risk

You do not need to raise the entire test suite to 3-way or 4-way. You can:

- Use pairwise for most parameters.
- Use 3-way for parameter groups with known interactions.
- Use exhaustive testing for small, high-risk rules.
- Add end-to-end scenario tests.
- Keep regression tests reproducing historical defects.

For example, if authentication depends simultaneously on role, account status, and login method, the team can select 3-way for those three parameters while keeping pairwise for other UI parameters.

### 9.3. Strength Does Not Replace Data Quality

Increasing from pairwise to 3-way does not guarantee good tests if:

- Parameter values are poorly chosen.
- Important equivalence classes are missing.
- Boundaries are omitted.
- Constraints are modeled incorrectly.
- Expected results are unclear.
- Tests fail to verify required states or side effects.

Strength is a combinatorial coverage criterion, not a complete measure of test case quality.

## 10. Pairwise for Configuration and Environment Testing

An application may run across many environments:

- Operating system.
- Browser.
- Browser version.
- Device.
- Resolution.
- Language.
- Time zone.

Exhaustive testing across all configurations can be huge.

### 10.1. Choose Meaningful Parameters

Do not put every environment attribute into a single model if it does not affect the feature under test.

Example for a login screen:

- OS: Windows, macOS.
- Browser: Chrome, Firefox, Safari.
- Viewport: Desktop, Mobile.
- Locale: vi-VN, en-US.

Pairwise can choose configurations, while mandatory combinations such as Safari on macOS or mobile viewport for responsive flows must be added if required by the product.

### 10.2. Versions and Compatibility

If a parameter is a version, select representative levels:

- Minimum supported version.
- Common current version.
- Latest supported version.
- Unsupported version if rejection must be verified.

Do not put every release version into the model if they belong to the same compatibility class with no behavioral difference to verify. However, versions with API or behavioral changes must be separated.

### 10.3. Environment Testing Does Not Replace Business Testing

Pairwise across OS, Browser, and Locale can catch display or compatibility bugs. It does not replace tests for access permissions, payments, order states, or business rules.

Separate parameter models by objective so test tables clearly explain whether compatibility or product behavior is being verified.

## 11. Pairwise for APIs and Input Data

Pairwise is also helpful when an API has many optional fields and configurations.

For example, an order creation endpoint has parameters:

- Account type: Standard, Gold.
- Payment method: Card, Bank Transfer, Wallet.
- Region: Local, Remote.
- Delivery type: Standard, Express.
- Promo code: Absent, Valid, Expired.

Total exhaustive combinations:

\[
2 \times 3 \times 2 \times 2 \times 3 = 72
\]

A pairwise suite can reduce test count significantly, but constraints must be modeled:

- Wallet is supported only in certain regions.
- Express may be unavailable for certain address types.
- Expired codes must be tested as negative inputs.
- Gold accounts may have distinct promotional rules.

Do not exclude expired promo codes merely because they do not produce a successful order. That is an input class that can be submitted and must be rejected or handled per contract.

### 11.1. Expected Result per Combination

Not every combination has the same expected result. A test case must specify:

- Does the API accept the combination?
- If accepted, what are the fee, discount, and order status?
- If rejected, what error is returned?
- Is an order or transaction record created?
- Which side effects are permitted?
- Is existing data preserved when the request fails?

If a pairwise generator only outputs a parameter table, the designer must still attach test steps and an oracle to each row.

### 11.2. Distinguishing Input Data from Execution Environment

Some factors like Browser or OS are test execution configurations; others like Payment Method are data sent to the system. They can be combined in one model if their interaction is meaningful, but you must know which factors are controlled by the test runner and which belong in the payload.

If the environment does not support a configuration, that is an execution constraint. If the product receives the configuration and must reject it, that is a business test case.

## 12. Generating Pairwise Suites with Tools

When there are many parameters, levels, or constraints, building tables manually easily misses pairs. A covering array generator tool can produce a compact suite and check strength.

### 12.1. Inputs to Prepare

Before using a tool, prepare:

- List of parameters.
- List of values for each parameter.
- Valid constraints.
- Mandatory combinations that must appear.
- Target strength, typically 2 for pairwise.
- Negative cases to retain.
- Target or limit on test count if the project has one.

Never let a tool guess valid values or business constraints.

### 12.2. What Can Tools Do?

Depending on the tool, it can:

- Generate covering arrays at a given strength.
- Enforce constraints between parameters.
- Minimize row count.
- Export tables to CSV or other formats.
- Report uncovered pairs.
- Produce a seed for deterministic regeneration.

Different tools may yield different test sets that equally achieve pairwise coverage. The smallest set by row count is not always the best choice if it is hard to read, prepare, or maintain.

### 12.3. Do Not Trust Results Simply Because the Tool Reports Success

After generation, review:

1. Do all parameters appear properly?
2. Is every value used?
3. Are all feasible value pairs covered?
4. Were constraints applied too broadly?
5. Are negative combinations needing testing still present?
6. Are any mandatory risk-based tests missing?
7. Are there duplicate rows or rows without an objective?
8. Can an expected result be determined for each row?

If a tool reports only pairwise coverage, it does not confirm requirement quality or expected result correctness.

## 13. Pairwise Design Process from Requirements to Test Cases

The following sequence can be applied:

1. **Identify the feature:** describe the behavior or API under test.
2. **Gather rules:** read requirements, acceptance criteria, and data contracts.
3. **Identify parameters:** select factors that can alter the outcome.
4. **Choose values:** use equivalence classes, boundaries, defaults, and special cases.
5. **Define constraints:** distinguish environment constraints, business constraints, and combinations to reject.
6. **Select strength:** pairwise or higher based on risk.
7. **Generate combination set:** build manually for small examples or use a tool for larger sets.
8. **Verify coverage:** list every value pair and verify all appear.
9. **Add risk combinations:** retain mandatory tests and three-way or higher interactions.
10. **Write test cases:** specify preconditions, inputs, steps, and expected results.
11. **Trace:** link tests to requirements, parameters, values, and constraints.
12. **Review the suite:** remove redundant tests with justification and keep cases with distinct objectives.
13. **Execute and report:** separate design coverage, execution, and pass/fail.
14. **Update:** regenerate or adjust when parameters, values, or requirements change.

### 13.1. Parameter Specification Template

| Parameter ID | Name | Values / Levels | Source | Notes |
|---|---|---|---|---|
| P-OS | Operating System | Windows, macOS | ENV-01 | Supported environment |
| P-BROWSER | Browser | Chrome, Firefox | ENV-02 | Version per compatibility matrix |
| P-ROLE | Role | Admin, Member | REQ-AUTH-01 | Two distinct permission classes |

### 13.2. Constraint Template

| Constraint ID | Condition | Type | Source | Handling |
|---|---|---|---|---|
| C-01 | Safari runs only on provisioned macOS environments | Environment | ENV-03 | Exclude infeasible cases from run set |
| C-02 | Guest cannot invoke admin operations | Business | REQ-AUTH-04 | Keep negative test and verify rejection |
| C-03 | Wallet is available only in supported regions | Business | REQ-PAY-02 | Test both valid combinations and combinations to reject |

### 13.3. Pairwise Table Template

| Test ID | P-OS | P-BROWSER | P-ROLE | Constraint check | Expected result |
|---|---|---|---|---|---|
| PW-001 | Windows | Chrome | Admin | Valid | Result per rule |
| PW-002 | Windows | Firefox | Member | Valid | Result per rule |
| PW-003 | macOS | Chrome | Member | Valid | Result per rule |
| PW-004 | macOS | Firefox | Admin | Valid | Result per rule |

This is an illustrative pairwise suite for three binary parameters. For real projects, replace parameter names, levels, and expected results with content from approved requirements.

### 13.4. Pair Verification Matrix Template

| Pair ID | Parameter pair | Value pair | Test ID | Covered? |
|---|---|---|---|---|
| PAIR-01 | OS–Browser | Windows–Chrome | PW-001 | Yes |
| PAIR-02 | OS–Browser | Windows–Firefox | PW-002 | Yes |
| PAIR-03 | OS–Browser | macOS–Chrome | PW-003 | Yes |
| PAIR-04 | OS–Browser | macOS–Firefox | PW-004 | Yes |
| PAIR-05 | OS–Role | Windows–Admin | PW-001 | Yes |
| PAIR-06 | OS–Role | Windows–Member | PW-002 | Yes |
| PAIR-07 | OS–Role | macOS–Member | PW-003 | Yes |
| PAIR-08 | OS–Role | macOS–Admin | PW-004 | Yes |
| PAIR-09 | Browser–Role | Chrome–Admin | PW-001 | Yes |
| PAIR-10 | Browser–Role | Chrome–Member | PW-003 | Yes |
| PAIR-11 | Browser–Role | Firefox–Member | PW-002 | Yes |
| PAIR-12 | Browser–Role | Firefox–Admin | PW-004 | Yes |

## 14. Prioritizing and Supplementing Tests Beyond Pairwise

A pairwise suite can reach 100% pair coverage yet still miss key risks. Therefore, determine mandatory tests before or after generating pairwise.

### 14.1. When Are Supplemental Tests Needed?

Add tests when:

- Business rules depend simultaneously on three or more parameters.
- There are legal, security, or financial requirements.
- A combination previously caused an incident.
- A value with special meaning is poorly represented.
- Asynchronous events or states alter processing.
- Interactions occur among permissions, data, and actions.
- A specific configuration must be checked per release policy.

### 14.2. Do Not Cram Every Requirement into One Pairwise Table

A well-rounded suite can comprise:

- A pairwise set for general parameters.
- A boundary test set for critical limits.
- A negative test set for prohibited combinations.
- A 3-way set for high-risk interactions.
- Regression tests for historical defects.
- End-to-end tests for core business flows.

Sets may share test cases if a single row genuinely satisfies multiple objectives. However, maintain traceability so you know which test satisfies which requirement.

### 14.3. Prioritizing by Risk

Combinations can be evaluated by:

- Likelihood of failure when parameters combine.
- Impact if a failure occurs.
- Frequency with which users encounter the combination.
- Extent of recent changes.
- Defect history.
- Difficulty of detection or recovery.
- Criticality of the requirement.

For instance, the role–account status pair may be high priority because it affects access permissions. The language–resolution pair may be lower priority if it affects only minor layout, though it still warrants attention if the UI is a core feature.

## 15. Common Limitations and Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming pairwise tests all combinations | Misses three-way or higher interactions | Explicitly record strength = 2 and add t-way by risk |
| Selecting parameters arbitrarily | Misses factors that actually drive behavior | Derive from requirements, architecture, data, and defect history |
| Feeding all raw values into the model | Suite balloons and becomes hard to manage | Apply equivalence partitioning and choose representatives first |
| Failing to define constraints | Tool generates unrunnable or business-invalid combinations | Document sourced constraints and classify clearly |
| Excluding all invalid combinations | Loses needed negative tests | Distinguish impossible combinations from ones the product must reject |
| Checking only individual values | Pair interactions may be missed | Verify every value pair of every parameter pair |
| Confusing pairwise coverage with pass rate | Misleading quality reports | Report design coverage and execution results separately |
| Trusting tool output without verification | Missing pairs or misapplied constraints | Check pair matrix and constraint set |
| Optimizing solely for minimum test count | Tests are hard to understand, prepare, or diagnose | Balance row count, maintainability, and clarity |
| Dropping risk-based tests | Misses critical combinations despite sufficient pairwise | Supplement 3-way, negative, and historical defect tests |
| Failing to update when parameters change | Stale test suite | Re-evaluate levels, constraints, and coverage |
| Leaving expected results undefined | Have data but cannot conclude pass/fail | Attach an oracle to every test case |

## 16. Maintaining a Pairwise Test Suite

Pairwise suites change when the product adds parameters, adds values, alters constraints, or retires configurations.

### 16.1. When Adding a Parameter

For example, adding Locale to the login model. You must identify new pairs between Locale and each existing parameter:

- Locale–OS.
- Locale–Browser.
- Locale–Role.

Do not simply append a column to the existing table and assume coverage remains adequate. New pairs must be checked.

### 16.2. When Adding a Value

If Browser adds Safari, Safari must be covered with every valid value of OS and Role. The current test suite may still cover old pairs while missing pairs involving Safari.

### 16.3. When Changing Constraints

If Safari becomes supported on a new environment, previously infeasible pairs become mandatory. If a payment method is discontinued, related pairs must be evaluated and may be removed from current scope while keeping history.

### 16.4. Versioning the Model

Save:

- Parameter list version.
- Value version.
- Constraint version.
- Selected strength.
- Generation tool or method.
- Generated test set.
- Coverage verification results.
- Reasons for adding or removing tests.

This enables comparing suites across releases and explaining why test counts changed.

## 17. Pre-Handoff Checklist

- [ ] The feature and behavior under test are clearly defined.
- [ ] Parameters are selected from requirements or justified risks.
- [ ] Each parameter has a clear list of representative values.
- [ ] Equivalence partitioning and boundary values were considered before generating combinations.
- [ ] Feasibility constraints and business constraints are distinguished.
- [ ] Combinations that must be rejected are retained as negative tests.
- [ ] Strength is explicitly defined; pairwise corresponds to 2-way.
- [ ] All valid value pairs of each parameter pair have been checked.
- [ ] Pairs excluded from the denominator have reasons and confirmation sources.
- [ ] Supplemental tests by risk, defect history, and multi-dimensional rules were considered.
- [ ] Expected results and oracles are defined for each test case.
- [ ] Pairwise design coverage is reported separately from execution coverage and pass rate.
- [ ] Generation tool and model version are recorded.
- [ ] Duplicate tests are reviewed by objective, not just by input values.
- [ ] Changes to parameters, values, or constraints have a coverage-update process.
- [ ] Test cases link to appropriate requirement, parameter, and constraint IDs.

## Conclusion

Pairwise testing selects a test set such that every valid value pair between every pair of parameters appears at least once. This technique reduces combinations compared to exhaustive testing and provides a verifiable coverage criterion. Its value lies in systematically organizing two-parameter interactions, not in proving every product behavior has been tested.

To use it effectively, derive parameters and representative levels from requirements, clarify constraints, choose strength based on risk, verify the pair matrix, and add important multi-dimensional combinations. Expected results must still be designed for every test case. Reporting pairwise coverage separately from execution results helps the team understand precisely which interactions were built into the design and what remains to be verified.
