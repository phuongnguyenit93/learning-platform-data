# Verifying That Generated Test Suites Actually Achieve the Selected Coverage Level

When there are many parameters and each parameter has many values, the number of test combinations can grow very rapidly. Exhaustive combinatorial testing (full combination testing) can be prohibitively expensive, so teams often pick a combinatorial coverage level such as pairwise or t-way to reduce test case counts while still checking critical interactions.

However, a tool generating a suite labeled "pairwise" or "3-way" does not by itself prove the suite meets the required coverage level. The suite may miss certain combinations, contain duplicate rows, omit values, or include invalid combinations. Testers must verify generated output against an explicit criterion, a list of feasible combinations, and traceable evidence.

This lesson focuses on post-generation verification: accurately defining the selected coverage level, calculating required combinations, checking covered combinations, handling constraints, detecting gaps, and recording results. The goal is to prove the test suite genuinely satisfies the agreed design criteria.

## 1. Distinguishing Test Case Count from Coverage Level

A suite with many rows does not necessarily have good coverage. Multiple test cases may repeat the exact same parameter combination while other combinations have yet to appear.

For example, a feature has three parameters:

- Browser: Chrome, Firefox.
- Role: Guest, Member.
- Payment method: Card, COD.

If all values can combine, the full combination count is:

\[
2 \times 2 \times 2 = 8
\]

An 8-row suite that repeats a row multiple times can still miss combinations. Conversely, a properly chosen 4-row suite can cover every value pair across parameters.

Distinguish:

| Metric | Meaning | What it proves |
|---|---|---|
| Test case count | Total rows or cases in the test suite | Suite size |
| Parameter-value coverage | Whether each value of every parameter has appeared | No single value omitted |
| t-way combinatorial coverage | Whether value combinations of each t-parameter group appeared | Selected interaction coverage level |
| Full combination coverage | Every feasible combination of all parameters is present | Complete coverage under the parameter model |
| Execution coverage | Cases that have actually been run | Extent of verification performed |
| Pass rate | Executed cases succeeding per expected result | Test outcome, not design coverage |

Never substitute test case count or Pass rate for combinatorial coverage. A Failed test case still executed and covered its parameter combination; a Passed test case does not prove other combinations were tested.

## 2. Defining the Coverage Criterion Before Verification

Before evaluating a suite, state clearly which criterion the team selected. Common criteria include:

- **Full combination:** all feasible value combinations of all parameters.
- **Pairwise (2-way):** all feasible value pairs between every pair of parameters.
- **3-way:** all feasible value combinations of each three-parameter group.
- **t-way:** all feasible value combinations of each t-parameter group.
- **Value coverage:** every value of each parameter appears at least once.
- **Targeted coverage:** specific combinations chosen by risk or business rules.

The coverage level must be specified alongside parameter scope, values, and constraints. For instance, saying "achieves pairwise" is unclear without knowing how many parameters exist, which values were modeled, and which combinations are prohibited.

### 2.1. What Does Pairwise Cover?

Pairwise requires every value pair between every pair of parameters to appear in at least one valid test case.

With three parameters Browser, Role, and Payment, the parameter pairs are:

- Browser – Role.
- Browser – Payment.
- Role – Payment.

For each parameter pair, all possible value pairs must be covered. Pairwise does not merely require each value to appear individually. A Browser value may appear multiple times yet still miss a specific Browser–Payment pair.

### 2.2. What Does t-Way Cover?

With t-way, consider every group of t parameters and all feasible value combinations of that group. As t grows, interaction coverage strengthens, though required combinations typically increase.

- 2-way focuses on interactions between each pair of parameters.
- 3-way additionally verifies simultaneous interactions among three parameters.
- 4-way checks combinations of four parameters.
- Full combination checks all parameters together in a single case.

Pairwise does not guarantee catching bugs that appear only when three or more conditions combine. If business rules or defect history show three-way interactions matter, increase the t-way level or add targeted test cases.

## 3. Defining the Parameter Model and Value Domains

Before verification, establish a stable parameter model. Each parameter must have a clear name, meaning, and value list.

Example:

| Parameter | Values |
|---|---|
| Browser | Chrome, Firefox |
| Role | Guest, Member |
| Payment | Card, COD |

Do not merge multiple independent attributes into one parameter if they can vary separately. Nor should you split a parameter into too many nearly identical values when equivalence partitioning shows they share identical behavior for the test objective.

### 3.1. Values Must Represent Actual Test Data

Values in the model must map to concrete data or configurations. For example, Payment=Card must specify which card type or payment fixture is used; Browser=Chrome must specify version or version group per project scope.

If a value is merely a label impossible to provision in the environment, the suite may achieve paper coverage yet remain unexecutable. Check that:

- Every value has corresponding data or configuration.
- Mutually exclusive values are clearly distinguished.
- Equivalent values were partitioned with justification.
- Boundary or high-risk values are preserved separately when needed.
- The model omits no critical business state or condition.

### 3.2. Avoid Changing Value Domains Post-Generation Without Recomputing

Adding a value to a parameter alters the combination set needing coverage. For instance, adding Safari to Browser increases pairs needing testing between Browser and Role and Payment.

Similarly, changing an equivalence class, removing a value, or splitting a class into two new values requires regenerating or re-verifying the suite under the new model. Coverage reports must record the model version used.

## 4. Calculating Required Combinations

For independent parameters, full-factorial combinations equal the product of each parameter's value count.

If there are \(k\) parameters and the \(i\)-th parameter has \(v_i\) values:

\[
N_{\text{full}} = \prod_{i=1}^{k} v_i
\]

For example, Browser has 2 values, Role has 2 values, and Payment has 2 values:

\[
N_{\text{full}} = 2 \times 2 \times 2 = 8
\]

For pairwise, calculate value pairs for each parameter pair. If unconstrained:

\[
N_{\text{pairs}} =
\sum_{1 \leq i < j \leq k} v_i \times v_j
\]

For the three binary parameters above:

- Browser–Role: \(2 \times 2 = 4\) pairs.
- Browser–Payment: \(2 \times 2 = 4\) pairs.
- Role–Payment: \(2 \times 2 = 4\) pairs.

In total, 12 value pairs require coverage. One test case with three values covers exactly one pair for each parameter pair—that is, three pairs out of 12.

The formula above holds when all values can combine. When constraints apply, count feasible combinations rather than multiplying mechanically.

### 4.1. Calculating t-Way Combinations

For a group of t independent parameters, the number of value combinations is the product of value counts of parameters in that group. Total t-way combinations requiring verification equal the sum of these products across all t-parameter groups.

For example, with four parameters A, B, C, D, each having two values: at 2-way there are six parameter pairs, four value pairs each, totaling 24 pairs to cover. At 3-way there are four parameter groups, eight combinations each, totaling 32 triples to cover.

When constraints exist, identify which combinations are genuinely feasible in each group before setting the denominator.

## 5. Example of Verifying a Pairwise Suite

Consider three binary parameters:

| Parameter | Values |
|---|---|
| Browser | Chrome, Firefox |
| Role | Guest, Member |
| Payment | Card, COD |

The following suite has four rows:

| Test case | Browser | Role | Payment |
|---|---|---|---|
| TC-01 | Chrome | Guest | Card |
| TC-02 | Chrome | Member | COD |
| TC-03 | Firefox | Guest | COD |
| TC-04 | Firefox | Member | Card |

We check each parameter pair.

### 5.1. Browser – Role Matrix

| Value pair | Present in suite? |
|---|---|
| Chrome – Guest | Yes |
| Chrome – Member | Yes |
| Firefox – Guest | Yes |
| Firefox – Member | Yes |

<text>Browser–Role coverage: 4/4.</text>

### 5.2. Browser – Payment Matrix

| Value pair | Present in suite? |
|---|---|
| Chrome – Card | Yes |
| Chrome – COD | Yes |
| Firefox – Card | Yes |
| Firefox – COD | Yes |

<text>Browser–Payment coverage: 4/4.</text>

### 5.3. Role – Payment Matrix

| Value pair | Present in suite? |
|---|---|
| Guest – Card | Yes |
| Guest – COD | Yes |
| Member – Card | Yes |
| Member – COD | Yes |

<text>Role–Payment coverage: 4/4.</text>

This suite covers all 12/12 feasible pairs, achieving 100% pairwise under the stated model. It uses only four test cases whereas full combination requires eight. This demonstrates reducing case counts while still meeting the pairwise criterion.

However, the four-test suite does not cover all eight combinations of all three parameters. For instance, Chrome–Guest–COD does not appear. If a bug occurs only when all three values combine, pairwise may fail to detect it.

## 6. Detecting a Suite Failing the Criterion

Consider another test suite:

| Test case | Browser | Role | Payment |
|---|---|---|---|
| TC-01 | Chrome | Guest | Card |
| TC-02 | Chrome | Member | Card |
| TC-03 | Firefox | Guest | COD |
| TC-04 | Firefox | Member | COD |

This suite contains both values of every parameter. However, checking only the appearance of individual values will fail to spot missing pairs.

### 6.1. Checking Each Pair

| Parameter group | Feasible pairs | Covered pairs | Missing pairs |
|---|---:|---:|---|
| Browser – Role | 4 | 4 | None |
| Browser – Payment | 4 | 2 | Chrome–COD; Firefox–Card |
| Role – Payment | 4 | 4 | None |
| **Total** | **12** | **10** | **2 pairs** |

Pairwise coverage is:

\[
\text{Pairwise coverage} =
\frac{10}{12} \times 100\% \approx 83.33\%
\]

This suite has not reached 100% pairwise, even though every individual value appeared. Conclusions must rest on missing pairs, not row count or individual value presence.

### 6.2. Adding Test Cases to Fill Gaps

Rows can be edited or added to cover missing pairs. For example, changing TC-02 to Chrome–Member–COD and TC-04 to Firefox–Member–Card produces the four-row suite from the previous example, covering all 12 pairs.

When modifying a suite, re-check the entire criterion because a change can drop a previously covered pair. Do not merely add a row to plug one pair while overlooking others. After every change, rerun verification across the whole suite.

## 7. Handling Constraints and Infeasible Combinations

In real business logic, not every value can combine. For example:

- Guest cannot use the saved Wallet payment method.
- Safari is unsupported in a specific integration configuration.
- A role can appear only in certain account states.
- A transaction type does not apply to a product category.

Prohibited combinations must be described via constraints. Otherwise, tools may generate unexecutable test cases or testers may miscalculate coverage.

### 7.1. Constraint Example

Suppose Payment=Wallet is added with the rule:

- Guest cannot use Wallet.
- Member can use Card, COD, or Wallet.

Then the pair Role=Guest and Payment=Wallet is infeasible. When calculating coverage, exclude this pair from the Role–Payment group's denominator. However, confirm the constraint is an official business rule rather than an assumption invented by the designer.

### 7.2. Distinguishing Infeasible Combinations from Untested Combinations

| Status | Meaning | Action |
|---|---|---|
| Feasible and present | At least one valid test case covers it | Mark Covered |
| Feasible yet absent | Suite lacks coverage | Supplement or regenerate |
| Justifiably infeasible | Business constraint prohibits combination | Record Constraint Excluded and reason |
| Feasibility unclear | No decision yet or unconfirmed constraint | Clarify before concluding |
| Present in suite with wrong data | Test row does not truly represent the combination | Fix data or exclude from coverage count |

Never mark a combination infeasible merely because a tool failed to generate it. A tool failing to produce a combination may stem from algorithm, configuration, or modeling errors. Feasibility must rest on business rules and data.

### 7.3. Exclude Only Genuinely Constrained Combinations

A value pair should be excluded from the denominator only if no valid assignment of values to remaining parameters exists to form a feasible test case. If the pair can appear in another context, it still needs coverage.

For complex constraints, use a feasibility checker or independent rule review. Record the constraint expression, confirming stakeholder, and applicable version so others can reproduce the denominator.

## 8. Calculating Coverage Consistently

For a t-way criterion, compute:

\[
\text{Coverage} =
\frac{\text{Unique covered feasible combinations}}
{\text{Total feasible combinations per model}}
\times 100\%
\]

Clearly define:

- Parameter set in scope.
- Values of each parameter.
- Selected t-way strength.
- List of constraints.
- Rules determining whether a combination is feasible.
- Handling of duplicate rows and invalid test cases.
- Which test set is used in the calculation.

A combination counts as covered when at least one valid test case contains the exact values of that combination. Multiple test cases containing the same combination contribute only one unique combination to the numerator.

### 8.1. Do Not Double-Count

Suppose Browser=Chrome and Role=Guest appears in five test cases. For the Browser–Role group, this pair counts only once. Repetition can be useful for repeat or stability testing, but does not increase combinatorial coverage.

Normalize values before comparing. For example, if Chrome, chrome, and CHROME represent the same modeled value, map them to one canonical code. If the system is case-sensitive or version-sensitive, model them as distinct values.

### 8.2. Distinguishing Design Coverage from Execution Coverage

Two separate reports are helpful:

- **Design coverage:** generated suite contains required combinations and test cases are fully defined.
- **Execution coverage:** test cases with valid data actually ran and sent the combination to the system.

A test case blocked because an environment is unavailable may count toward design coverage, yet not toward execution coverage. A test case that ran and Failed can still count as having executed its combination; the Fail outcome must be reported separately.

Do not merge both ratios into a single number if doing so masks execution gaps.

## 9. Using Coverage Matrices to Find Missing Combinations

An easy-to-review verification method is building a matrix for each parameter pair. For t greater than 2, use tables or combination lists per parameter group.

Matrix template:

| Parameter group | Required combination | Covered? | Representative test case |
|---|---|---|---|
| Browser–Role | Chrome–Guest | Yes | TC-01 |
| Browser–Role | Chrome–Member | Yes | TC-02 |
| Browser–Role | Firefox–Guest | Yes | TC-03 |
| Browser–Role | Firefox–Member | Yes | TC-04 |
| Browser–Payment | Chrome–Card | Yes | TC-01 |
| Browser–Payment | Chrome–COD | Yes | TC-02 |
| Browser–Payment | Firefox–Card | Yes | TC-04 |
| Browser–Payment | Firefox–COD | Yes | TC-03 |

Each row must cite an actual test case containing that combination. If none exists, mark Missing and create a gap list.

### 9.1. Creating a Coverage Gaps List

A gap report should identify:

- Which parameter group is incomplete.
- Which value combination is missing.
- Whether that combination is feasible.
- Which constraint affects it.
- Risk level of the gap.
- Which test case must be added or modified.
- Owner and resolution status.

Example:

| Gap ID | Parameter group | Missing combination | Feasible? | Action |
|---|---|---|---|---|
| GAP-01 | Browser–Payment | Chrome–COD | Yes | Add test case |
| GAP-02 | Browser–Payment | Firefox–Card | Yes | Add test case |
| GAP-03 | Role–Payment | Guest–Wallet | No | Record confirmed constraint |

Do not merely report "pairwise coverage 83%" without listing missing pairs. A gap list helps the team fix exact deficiencies and re-verify after edits.

## 10. Verifying the Data of Each Test Row

A suite may look complete on paper yet fail execution if real data diverges from the model. For instance, a row reads Role=Guest while the fixture account actually holds Member permissions; or Payment=Wallet while the wallet is unconfigured.

For each row, verify:

- Parameter values map accurately to data or configuration.
- Preconditions establish the required state.
- Constraints are satisfied.
- Data is not mutated by preceding tests.
- The environment supports selected values.
- The test case is repeatable and yields the same input configuration.
- Expected results correspond to that combination.

If execution data differs from the generated table, do not count that row as covering the corresponding combination. Update fixtures or fix the model.

### 10.1. Duplicate Rows and Invalid Rows

Duplicate rows can stem from generator tools, data-merging steps, or manual edits. Distinguish:

- Full duplication across all parameter values.
- Duplicating a t-way combination while differing on parameters outside that group.
- Distinct rows violating the same constraint.
- Rows with unprovisionable data or wrong preconditions.

Fully duplicate rows add zero combinatorial coverage. Rows duplicating some pairs may still contribute new pairs in other parameter groups, so never delete rows based solely on one pair. Evaluate against the whole criterion before pruning.

## 11. Pairwise Does Not Replace Other Testing Techniques

Pairwise is a combination-reduction technique, not proof that every risk has been tested.

Pairwise can miss:

- Defects occurring only when three or more parameters combine.
- Boundary values of a single parameter.
- Specific state-transition sequences.
- Decision branches dependent on multiple conditions.
- Special business rules.
- Data, authorization, or integration defects omitted from the parameter model.

Therefore, combine with:

- Equivalence partitioning to select representative values.
- Boundary value analysis for thresholds.
- Decision tables for business rules.
- State transition testing for state flows.
- Risk-based testing for high-impact interactions.
- Special test cases for historical defects or rare conditions.

### 11.1. When Should You Raise from 2-Way to 3-Way?

Consider 3-way or higher when:

- Prior defects surfaced only when three conditions combined.
- Three parameters jointly govern a critical action.
- Multi-component integration involves interdependent configurations.
- A three-way combination heavily impacts finances, access rights, or data.
- Business requirements explicitly state a rule with three simultaneous conditions.

There is no need to mechanically raise t for every parameter. Choose coverage level based on risk, architecture, and test objectives. You can use pairwise for most of the parameter domain and add targeted 3-way test cases for high-risk areas.

## 12. Post-Generation Suite Verification Process

Apply the following sequence to confirm a suite meets criteria:

1. **Lock the model:** record version of parameters, values, and constraints.
2. **Lock the coverage level:** define pairwise, t-way, full combination, or targeted criteria.
3. **Compute the denominator:** list feasible combinations requiring coverage for each parameter group.
4. **Normalize the suite:** standardize names and values, check data types, duplicates, and constraints.
5. **Extract actual combinations:** from each test row, derive corresponding value pairs or t-tuples.
6. **Compare:** match observed combinations against the required list.
7. **Build gap list:** record uncovered feasible combinations and justified exclusions.
8. **Check executability:** verify fixtures, configurations, preconditions, and environments.
9. **Supplement or regenerate:** adjust the suite to close gaps without breaking existing coverage.
10. **Rerun independent verification:** recalculate the entire criterion after fixes.
11. **Archive evidence:** save model, tool version, config, seed if any, suite, and coverage report.
12. **Track execution:** report executed, blocked, Passed, and Failed cases separately.

### 12.1. Verifying Independently from the Generator Tool

If possible, use a checker or calculation independent of the test generator. A generator and checker sharing the same logic can share the same bug, allowing flawed coverage reports to pass unnoticed.

Independent checks can include:

- Independently enumerating all feasible pairs or t-way tuples.
- Reading back exported test rows.
- Normalizing and extracting combinations from actual data.
- Cross-checking required lists against observed lists.
- Re-checking constraints and excluded cases.

For small models, spreadsheets or matrix tables suffice. For large models, use dedicated verification scripts or tools, saving versions, configurations, and outputs for reproducibility.

## 13. Recording Evidence and Traceability

A coverage report should show reviewers precisely which model and suite produced the numbers.

Information to store:

| Field | Content |
|---|---|
| Coverage run ID | Identifier of verification run |
| Requirement ID | Source requirement or objective |
| Model version | Parameter model version |
| Parameters | Parameter list and values |
| Constraints | Constraints and justifications |
| Coverage strength | 2-way, 3-way, t-way, or full |
| Generated suite version | Version of suite under check |
| Generator | Generator tool name and version |
| Checker | Verification tool name and version |
| Feasible combinations | Total feasible combinations |
| Covered combinations | Unique combinations present |
| Coverage percentage | Coverage ratio |
| Missing combinations | List of uncovered combinations |
| Excluded combinations | Excluded combinations with rationales |
| Execution status | Not run, executed, blocked, Pass, or Fail |

Each test case should have an ID linking to the combination or combinations it covers. Under pairwise, one test case usually covers multiple pairs; the traceability matrix must reflect that relationship.

### 13.1. Distinguishing Generation Results from Execution Results

Reports should track distinct statuses:

- Generated: test case has been created.
- Validated: data and constraints have been verified.
- Executed: test case has been run.
- Blocked: unable to run due to environment or preconditions.
- Passed/Failed: outcome versus expectation.

A suite may achieve 100% design coverage while reaching only 70% execution due to environment blocks. Report both figures separately and explain the shortfall.

## 14. Coverage Verification Report Template

Use the following template:

| Item | Illustrative result |
|---|---|
| Model | Browser, Role, Payment |
| Parameter count | 3 |
| Coverage level | Pairwise (2-way) |
| Constraints | None |
| Test case count | 4 |
| Feasible pairs | 12 |
| Covered pairs | 12 |
| Missing pairs | 0 |
| Design coverage | 100% |
| Executed tests | 4 |
| Passed tests | 3 |
| Failed tests | 1 |
| Execution coverage | 100% |
| Conclusion | Meets pairwise criterion; one defect requires resolution |

In this example, one Failed test still executed and covered its combination. Pass rate is 75%, while combinatorial execution coverage is 100%. The two metrics answer different questions.

If a test is Blocked, it may remain in the verified design set yet is excluded from execution coverage. Reports must state calculation rules clearly to avoid misinterpretation.

## 15. Common Pitfalls

**Relying on the generator's label:** A tool claiming pairwise does not suffice to conclude 100% coverage. Verify actual pairs.

**Checking only that every value appeared:** Every value can appear while certain value pairs remain missing. Check per parameter group.

**Counting rows instead of unique combinations:** Duplicate rows do not increase coverage. Normalize and deduplicate when computing the numerator.

**Excluding infeasible combinations without justification:** Dropping a combination shrinks the denominator. Exclude only when business constraints are confirmed and documented.

**Failing to recompute after editing the suite:** Adding a row can cover new pairs yet expose other gaps. Rerun full verification.

**Ignoring execution data:** A table stating Browser=Chrome while the actual fixture uses Firefox cannot count as covering Chrome. Verify parameter-to-data mapping.

**Equating pairwise with covering all interaction bugs:** Three-way or boundary bugs can still slip through. Combine other techniques and raise t-way strength when risk demands.

**Merging design coverage, execution coverage, and Pass rate:** Three metrics reflect distinct dimensions. Report them separately.

**Not saving model versions:** When values or constraints change, old reports lose validity. Save model and suite versions together with verification outputs.

## Conclusion

Verifying a generated suite must rely on an agreed parameter model, value domains, constraints, and coverage level. Testers must compute feasible combinations, extract actual combinations from each test case, cross-check for gaps, verify executable data, and recompute after every edit. Pairwise or t-way has value only when backed by evidence that the corresponding combinations appear in valid test cases. Reporting design coverage, execution coverage, and Pass rate separately enables teams to judge verification depth accurately and pinpoint exactly what remains uncovered.
