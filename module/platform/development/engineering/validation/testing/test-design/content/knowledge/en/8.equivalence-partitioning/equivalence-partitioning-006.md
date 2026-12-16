# Distinguishing Per-Partition Coverage from Field-Combination Coverage

When analyzing inputs with equivalence partitioning, testers divide each field's value domain into partitions where values within the same partition are expected to be processed similarly. Selecting at least one representative value for each partition reduces test count compared to trying every value. However, if a feature takes multiple input fields, testing each partition individually does not necessarily verify how fields influence one another.

This is the key distinction when designing coverage: **per-partition coverage** confirms that each partition of each field has been represented in the test suite; **combination coverage** confirms that partitions across multiple fields have appeared together according to a chosen criterion. The two criteria answer different questions. A test suite can achieve per-partition coverage yet still miss a rule that triggers only when multiple conditions hold simultaneously.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with clear inputs, expected results, and traceability. Therefore, coverage criteria must be chosen based on data structure and interaction risk, while explicitly documenting what has been verified. This lesson explains how to distinguish coverage levels, combine them, and avoid over-claiming from test counts.

## 1. Equivalence Partitions of a Single Field

Equivalence partitioning divides the input domain into groups of values. Within a partition, the system is expected to apply the same rule or handling pattern. Partitions should be defined so that:

- **Non-overlapping:** a value does not simultaneously belong to two partitions of the same partitioning.
- **Covers the considered domain:** every value within the input scope is assigned to a partition, including invalid partitions if requirements call for testing bad data.
- **Same expected behavior:** values within a partition can stand in for each other with respect to the rule under test.
- **Business-grounded:** partition boundaries and conditions derive from requirements, rules, or confirmed behavior.

For example, a feature applying a discount tier based on order total may partition the `orderTotal` field into:

| Partition | Illustrative value domain | Expected behavior |
|---|---|---|
| E1 — Below threshold | Less than 500,000 VND | Ineligible for threshold discount |
| E2 — Meets threshold | 500,000 VND and above | Eligible for threshold discount evaluation |
| E3 — Invalid | Negative, empty, or malformed per input contract | Rejected or validation error reported |

E3 should only be a single combined partition if those bad data forms share the same expected behavior. If negative numbers, empty values, and malformed formats produce different errors or handling, split them into separate partitions.

Testers can pick one representative value in each partition, such as 300,000 VND for E1, 700,000 VND for E2, and a negative value for E3. Values near the boundary such as 499,999 VND and 500,000 VND still require separate consideration when the rule risks boundary defects. Equivalence partitioning and boundary value analysis complement each other: one picks representatives for groups, while the other focuses on transition points between groups.

## 2. What Is Per-Partition Coverage of Each Field?

Per-partition coverage (equivalence class coverage, also called 1-way coverage) requires that every defined partition of every input field appears at least once in a test case. For each field, we verify that no partition is left out. This criterion is useful for confirming the basic processing branches of each data domain.

For example, a shipping fee calculation feature takes three fields:

| Field | Partition 1 | Partition 2 |
|---|---|---|
| Customer type | Guest (G) | Member (M) |
| Order total | Below 500,000 VND (L) | 500,000 VND and above (H) |
| Delivery zone | Inner city (I) | Remote area (R) |

Each field has two partitions, so if all partitions can combine freely, the combinatorial space contains `2 × 2 × 2 = 8` partition tuples. However, just two tests below suffice to include every partition of all three fields in the test suite:

| Test | Customer type | Order total | Delivery zone |
|---|---|---|---|
| EP-01 | Guest (G) | Below threshold (L) | Remote area (R) |
| EP-02 | Member (M) | Meets threshold (H) | Inner city (I) |

EP-01 and EP-02 cover both G and M, both L and H, and both I and R. Hence, the test suite achieves per-partition coverage across the three fields. Yet it tests only two of the eight possible partition tuples. The remaining combinations go untested, including `M + H + R` (member, order meets threshold, remote area delivery).

This does not make the per-partition coverage criterion useless. It indicates that every partition has been represented. Its limitation is that it provides no guarantee regarding interactions across fields. If requirements have rules depending on multiple conditions simultaneously, a complementary criterion is needed.

## 3. Combination Coverage Across Multi-Field Partitions

Combination coverage treats each partition of a field as one value in a combinatorial space. A test case represents a tuple consisting of partitions from multiple fields. There are several levels of combination coverage; explicitly state which level is required.

### 3.1. Full Combination Coverage

Full combination coverage (all-combinations or full combination coverage) requires testing every valid tuple of partitions across the selected fields. If there are `k` fields and the `i`-th field has `n_i` partitions, the raw tuple count is:

`N = n_1 × n_2 × ... × n_k`

In the example with three fields of two partitions each, eight partition tuples are needed if there are no exclusion constraints. The full list is:

| Test | Customer | Order total | Zone |
|---|---|---|---|
| FULL-01 | G | L | I |
| FULL-02 | G | L | R |
| FULL-03 | G | H | I |
| FULL-04 | G | H | R |
| FULL-05 | M | L | I |
| FULL-06 | M | L | R |
| FULL-07 | M | H | I |
| FULL-08 | M | H | R |

This coverage level tests all interactions between partitions in the model. It is useful when the number of fields and partitions is small, or when the cost of missing a combination is very high. However, the tuple count grows multiplicatively. For instance, six fields with four partitions each produce `4^6 = 4,096` raw tuples. Adding roles, states, access channels, or environment configurations causes the count to quickly exceed the testing budget.

Note that full combination coverage here means covering all **equivalence partition tuples**, not all concrete data values. Each partition can still hold many values; boundary, format, length, or special-value tests may still need to be added separately.

### 3.2. Pairwise Coverage

Pairwise coverage requires that every valid pair of partitions across every pair of fields appears at least once in the test suite. For example, with the three fields above, we must see all four customer–order total pairs, all four customer–zone pairs, and all four order total–zone pairs. A test suite can use the four rows below:

| Test | Customer | Order total | Zone |
|---|---|---|---|
| PW-01 | G | L | I |
| PW-02 | G | H | R |
| PW-03 | M | L | R |
| PW-04 | M | H | I |

This suite covers every pair of partitions for each pair of fields, yet does not cover all eight triples. Specifically, the combination `M + H + R` does not appear. Therefore, if a rule applies only when the customer is a member, the order meets the threshold, and the address is in a remote area, the pairwise suite above does not directly test that rule.

Pairwise often cuts test counts dramatically when many configurations exist. It is helpful when risk mainly stems from two-factor interactions, yet does not guarantee catching defects that emerge only when three or more factors combine. Do not interpret "achieving 100% pairwise" as "having tested every combination."

### 3.3. t-way Coverage

t-way coverage extends the pairwise concept. Every group of `t` fields must have every valid partition tuple appear at least once:

- 1-way: covers each partition of each field.
- 2-way: covers every pair of partitions between every pair of fields (pairwise).
- 3-way: covers every triple of partitions across every triple of fields.
- t-way: covers partition tuples for every group of `t` fields.

As `t` increases, the ability to detect multi-dimensional interactions grows, yet test count typically increases as well. Choose `t` based on architecture, defect history, business rules, and risk level. If a specific rule depends on three conditions, ensure that combination has a direct test; do not expect a pairwise suite to automatically cover every triple.

## 4. Comparing Coverage Criteria

| Criterion | Passing condition | What can be concluded | What cannot be concluded |
|---|---|---|---|
| Per-partition coverage (1-way) | Each partition of each field appears at least once | Each input partition has been represented | All pairs or multi-field combinations have been tested |
| Pairwise (2-way) | Every valid pair of partitions across every pair of fields appears | Pairwise interactions have been covered | All three-way or higher interactions have been covered |
| t-way | Every valid partition tuple of every group of t fields appears | Interactions up to degree t have been covered per the model | Higher-order interactions or all values inside partitions have been tested |
| Full combination | Every valid partition tuple across all fields appears | All partition combinations in the model have been covered | All concrete values, all state sequences, or all environment conditions have been tested |

A test suite can satisfy multiple criteria at once. For example, full combination coverage of a finite model also includes 1-way, pairwise, and lower t-way levels within that same model. Conversely, achieving 1-way does not imply achieving 2-way; achieving 2-way does not imply achieving 3-way or full combination.

## 5. Cross-Field Rules and Invalid Combinations

Multiplying partition counts only yields the raw tuple count when partitions can combine independently. Real business rules often impose constraints. For example, a shipping method may not serve remote areas; a customer type may not be permitted to use a payment method; a profile state may appear only after a prior step completes.

When constraints exist, distinguish two cases:

**Combinations impossible under the model.** If the system or workflow guarantees that a combination cannot exist, exclude it from the valid combination set and document the constraint. The denominator when computing coverage must be based on valid partition tuples after applying constraints, not the raw product.

**Combinations a user can submit that business rules must reject.** This is a valuable test scenario. For example, a user selects a remote area and a shipping method that does not support remote areas; the system must reject, prompt for another method, or exhibit specified behavior. Do not exclude this case merely because the business outcome is invalid.

Some partitions also depend on values of other fields. For example, the discount threshold may differ by customer tier or region. In that case, a fixed one-dimensional partitioning may no longer fit. Model conditional partitions, decision tables, or cross-field rules, then confirm with the business owner. Do not force partitions to be independent if expected behavior changes with context.

## 6. Selecting Representatives and Adding Boundary Tests

Covering a partition does not mean any arbitrary value inside that partition works for every purpose. The representative value must match the rule under test. If a partition is overly broad or contains multiple internal processing branches, split it smaller or pick multiple representatives.

For an order total field with a 500,000 VND threshold, you can use:

| Objective | Test value | Meaning |
|---|---|---|
| Representative of below-threshold partition | 300,000 VND | Typical representative for below-threshold partition |
| Just below boundary | 499,999 VND | Tests just below the transition point |
| Right on boundary | 500,000 VND | Tests whether the rule is inclusive of the threshold value |
| Representative of meets-threshold partition | 700,000 VND | Typical representative for meets-threshold partition |

If invalid partitions exist, select representatives according to each cause that can alter the response, such as negative numbers, empty values, wrong data types, or exceeding length limits. Do not merge them into a single partition if the system must return different errors or apply different handling rules.

When combining multiple fields, avoid multiplying all boundary values against every configuration without reason. You can test boundaries independently first, then add boundary combinations at points with business interactions or known risks. For example, if the amount threshold varies by membership tier, verify near-boundary values for each relevant membership tier.

## 7. Process for Designing Test Suites Across Coverage Levels

1. **List relevant input fields and states.** Record field names, data types, data sources, default values, and conditions affecting outcomes.
2. **Define equivalence partitions for each field.** Describe membership conditions, representative examples, expected results, and partitioning rationale. Ensure partitions do not overlap and cover the testable domain.
3. **Verify behavior within each partition.** If values inside a partition produce different outcomes, split the partition or record exceptions. Check critical boundaries and invalid data.
4. **Identify cross-field constraints.** List valid combinations, impossible combinations, and combinations users can submit that the system must reject.
5. **Select coverage criterion.** Use 1-way to ensure every partition is represented; pairwise or t-way for interactions; full combination when the space is small or risk demands it.
6. **Generate or select combination sets.** For large spaces, use covering-array generation tools that support constraints. Inspect output to confirm every valid pair or t-way tuple is truly covered.
7. **Supplement with risk-based cases.** Add high-dimensional combinations, boundary values, states, abnormal data, and high-impact integration flows.
8. **Trace and report limitations.** Link tests to requirements, partitions, combinations, and risks; explicitly state achieved criteria, excluded combinations, and remaining gaps.

## 8. Example of an Interaction Rule and Selecting a Test Suite

Suppose the illustrative business rule is: "Members get remote-area shipping surcharge waived when the order total reaches at least 500,000 VND." This rule depends simultaneously on three fields: customer type, order total, and delivery zone. With the partition model above, the combination needing direct verification is `M + H + R`.

| Test | Customer type | Order total | Zone | Expected result per illustrative rule |
|---|---|---|---|---|
| RULE-01 | G | H | R | Not exempted from surcharge under member benefit |
| RULE-02 | M | L | R | Not exempted from surcharge because threshold not met |
| RULE-03 | M | H | I | Remote-area-only benefit does not apply; inner-city fee calculated per separate rule |
| RULE-04 | M | H | R | Exempted from remote-area shipping surcharge |

RULE-04 is a direct test for the condition combining all three factors. If testing only per-partition, or picking a pairwise suite that omits `M + H + R`, this rule may go unverified. The remaining tests check each condition missing one component and distinguish reasons for not receiving the benefit.

When writing actual tests, record exact data values, preconditions, fees before and after benefit, waived fee type, and rule source. Outcomes in the table illustrate logic only; real policy must be confirmed before serving as the expected result.

## 9. Common Mistakes

| Mistake | Why it is problematic | How to handle |
|---|---|---|
| Seeing every partition appear and concluding the feature is covered | Fields may never have appeared in required combinations | Explicitly report 1-way, pairwise, t-way, or full combination |
| Calling pairwise comprehensive testing | Pairwise does not guarantee three-way or higher interactions | Supplement with t-way or direct tests based on risk rules |
| Multiplying all partitions without checking constraints | Counts impossible combinations and distorts coverage denominator | Document constraints and compute over valid space |
| Excluding all business-invalid combinations | Misses scenarios where users submit invalid data and system mishandles it | Also test rejection responses for submittable combinations |
| Picking one representative for an overly broad partition | Values in the same partition may follow different processing branches | Split partitions or add representatives per rules and boundaries |
| Skipping boundary values | Comparison defects `<`, `<=`, `>`, or `>=` may be missed | Combine partitioning with boundary testing |
| Failing to record criteria and limitations | Report readers misunderstand tested scope | Record denominator, constraints, criteria, and uncovered portions |

## 10. Evaluating and Tracing Coverage

Coverage must be tied to a concrete model. When reporting, state the number of fields, partitions per field, constraints, valid partition tuples, and the criterion being measured. For example:

- **1-way:** number of appeared partitions / total partitions needing testing.
- **Pairwise:** number of appeared valid partition pairs / total valid partition pairs across all field pairs.
- **t-way:** number of appeared valid t-way partition tuples / total valid t-way partition tuples.
- **Full combination:** number of executed valid partition tuples / total valid partition tuples in the entire model.

Do not collapse these ratios into a single "coverage" number without stating how it is calculated. A 100% rate is only meaningful with respect to the published criterion, model, constraints, and requirement version. When requirements, partitions, or constraints change, re-evaluate the denominator and related tests.

Each test case should trace to:

- The requirement or business rule the test verifies.
- Input fields and represented equivalence partitions.
- Partition tuples or interactions the test contributes to the coverage criterion.
- Preconditions, concrete values, execution steps, and expected results.
- Mitigated risks and remaining limitations.

Before concluding design, self-check: does each field have sufficient required valid and invalid partitions; are partitions truly uniform in behavior; are cross-field constraints confirmed; does the combination criterion match risk; do critical interactions have direct tests; and does the report clearly separate per-partition coverage from combination coverage?

## 11. Conclusion

Per-partition coverage confirms that each equivalence partition of each field has been represented. Combination coverage confirms that partitions across multiple fields have appeared together at the 2-way, t-way, or full-combination level. Per-partition coverage is a necessary foundation yet does not replace interaction testing. Pairwise reduces test count by focusing on pairs; t-way scales to multi-field groups; full combination checks every valid partition tuple yet can be costly when spaces are large.

Choose criteria based on business rules and risk, apply constraints accurately, combine with boundary values, and add direct tests for critical interactions. Report achieved coverage and remaining gaps honestly so readers understand precisely what the test suite has verified.
