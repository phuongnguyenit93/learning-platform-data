# Metamorphic Testing When Expected Output for Individual Inputs Is Hard to Determine

In many systems, a tester can provide a specific input and know the exact expected output. For example, passing 2 and 3 into an addition function must produce 5. However, for some features, computing the right output in advance is difficult or expensive: optimal route-finding systems, image-classification machine learning models, scheduling algorithms, big data analytics tools, or complex search services.

When there is no easily determinable reference answer for each individual input, testers can still verify the relationship between the results of multiple executions. **Metamorphic testing** applies an intentional transformation to an input and checks a known relationship between the original output and the post-transformation output. Rather than needing to know every output value precisely, we check whether the expected relation holds.

For example, it can be difficult to determine the complete correct ranking order of a complex search engine. However, if we only change the ordering of input records without altering their contents, the matching result set for the same search criteria may have to remain unchanged. This is a checkable relation that does not require manually recalculating every result.

This lesson explains the test oracle problem, how to define transformations and metamorphic relations, how to build test cases from multiple executions, practical examples, applicability conditions, and how to trace results. The goal is to add a well-grounded verification method when the absolute answer for each individual input is difficult to determine.

## 1. The Test Oracle Problem

A test oracle is a source or rule used to determine whether an actual result is correct. An oracle can be:

- Precomputed output values.
- A specification or business rule.
- A verified reference data table.
- A trustworthy independent implementation.
- Mathematical invariants or relations.
- Data state that must be preserved.
- A relationship across multiple executions of the same system.

For simple problems, oracles are usually easy to create. For complex problems, an **oracle problem** may arise: we know the inputs and can run the system, yet it is hard to know the exact right output for every case.

Examples:

| Feature Type | Why an Exact Oracle Is Hard | Checkable Relation |
|---|---|---|
| Optimal pathfinding | Many valid routes exist, road data changes, and algorithms are complex | When all edge weights are multiplied by the same positive number, the optimal route may remain the same if there are no tie-breaking changes |
| Image classification model | Difficult to assign ground-truth labels to every image and variant | Small, meaning-preserving image transformations may keep the predicted label within a validated range |
| Job scheduling | Multiple schedules can be equally optimal | Adding an independent job may not change the relative order of existing jobs if constraints do not interact |
| Data aggregation | Large datasets make manual recalculation expensive | Permuting inputs does not change the sum; adding a value changes the sum by that exact amount |
| Search and pagination | Difficult to manually determine all results over a large data store | Fetching pages and concatenating them must be equivalent to the full result on the same snapshot |
| Data conversion systems | Many formats and mapping rules exist | Round-trip conversion must preserve the committed fields |

Not every complex feature lacks an oracle. Small sample datasets can be used to compute reference results, or an independent oracle can cover part of the output. Metamorphic testing typically complements those approaches rather than replacing them entirely.

### 1.1. When Should Metamorphic Testing Be Considered?

This approach is especially useful when:

- Outputs have large or complex structures, making manual expected values hard to construct.
- Multiple valid results exist and cannot be compared against a single fixed sequence.
- The system involves randomness or uses approximation algorithms.
- Machine learning models produce predictions that are difficult to evaluate case by case.
- A stable relationship between inputs or outputs can be described.
- Datasets are large and building ground-truth results for every record is too costly.
- You want to verify consistency across multiple API calls or across system versions.

The critical requirement is having a valid relation derived from requirements, mathematical properties, or the system contract. You cannot arbitrarily transform data and simply expect identical outputs.

## 2. Components of Metamorphic Testing

A metamorphic test typically has four components:

1. **Source input:** the initial data fed into the system.
2. **Transformation:** the rule for generating a new input from the source input.
3. **Follow-up input:** the data after applying the transformation.
4. **Metamorphic relation:** the relationship that must hold between the outputs of the two executions.

Suppose the system is a function \(f\), the source input is \(x\), and the transformation is \(T\). We execute:

\[
y = f(x)
\]

\[
y' = f(T(x))
\]

The metamorphic relation defines the condition that must hold among \(x\), \(T(x)\), \(y\), and \(y'\):

\[
R(x, T(x), y, y') = \text{true}
\]

In simple cases, the relation may be invariance:

\[
f(T(x)) = f(x)
\]

However, outputs do not always have to be equal. The relation can describe how the output changes according to a known rule, such as:

\[
f(x + c) = f(x) + c
\]

This expression only holds for specific functions and data domains. The test designer must prove or verify the relation before using it as an oracle.

### 2.1. Distinguishing Transformation from Expected Relation

These two components are often confused:

- The transformation states **what changed in the input**.
- The metamorphic relation states **how the output must change or be preserved**.

Example with a sum function:

- Source input: list [2, 5, 7].
- Transformation: permute into [7, 2, 5].
- Follow-up input: the permuted list.
- Relation: the sums of both results must be equal.

Do not write generically "the output must be correct" because that does not specify which relation is being tested.

### 2.2. Source Test and Follow-Up Test

A metamorphic test typically consists of at least two related runs:

| Execution | Input | Role |
|---|---|---|
| Source test | \(x\) | Produces the source result \(y\) |
| Follow-up test | \(T(x)\) | Produces the new result \(y'\) for relational comparison |

Multiple follow-up inputs can be generated from the same source input. For example, from an initial list, you can create multiple permutations, add an element, remove an element, or alter ordering in different ways.

Each execution must be logged together with its data and configuration so it is reproducible. If the system has state that changes between runs, state must be controlled or suitable independent data must be used.

## 3. Building a Grounded Metamorphic Relation

A metamorphic relation must originate from a verified property. Possible sources include:

- Business rules.
- API specifications or data contracts.
- Mathematical laws applicable to the function.
- Data structure invariants.
- Algorithmic properties.
- Committed properties of the model or service.
- Compatibility rules between two versions.

Before using a relation, explicitly document the input domain, applicability conditions, and exceptions.

### 3.1. Examples of Invariant Relations

An invariant relation requires an output property to remain unchanged after a transformation.

Examples:

- Permuting an input list does not change the final sorted result.
- Reordering records does not change the total count.
- Changing query letter casing does not change results if search is specified as case-insensitive.
- Changing the display format of the same date does not change the business date after parsing with the proper timezone and format.

Conditions must be noted carefully. For instance, if sorting has a rule preserving the relative order of equal elements, input order may affect the order among tied elements. The relation must accurately reflect the contract regarding algorithm stability.

### 3.2. Examples of Predictable Transformative Relations

Outputs can change according to another known formula or relation.

Example with a sum function:

\[
sum(L \mathbin{+\!\!+} [a]) = sum(L) + a
\]

Where \(L\) is a list of numbers and \(a\) is the appended value. This relation applies when there is no overflow, rounding, or special filtering rule that alters the calculation.

Another example is unit conversion: if two features represent the same quantity in kilometers and meters, converted results must be consistent according to the specified unit rules and precision.

### 3.3. One-Way and Conditional Relations

Some relations hold in only one direction. For example, if search criteria are tightened, the new result set may be a subset of the old result set. The converse is not true.

Suppose \(P_2\) is a stricter condition than \(P_1\), meaning every record satisfying \(P_2\) also satisfies \(P_1\). Then:

\[
Results(P_2) \subseteq Results(P_1)
\]

This relation only holds if both queries use the same data, permissions, snapshot, and pagination behavior. If data changes between the two executions, the comparison may be skewed.

## 4. Example 1: Testing a Sorting Feature

Suppose an API accepts a list of products and returns them sorted by ascending price. With large datasets, manually checking the entire order can be difficult. However, several relations can be tested.

### 4.1. Input Permutation Relation

**Property:** Sorting must be based on values and sorting rules, independent of the initial order of elements, except for tie-breaking rules if specified.

- Source input: list of products A, B, C, D.
- Transformation: permute input order.
- Follow-up input: list D, B, A, C.
- Relation: outputs of both runs must have the same order by price key, or the same price groups according to the contract.

Example:

| Run | Input | Expected Output by Price |
|---|---|---|
| Source | [A: 30, B: 10, C: 20] | [B: 10, C: 20, A: 30] |
| Follow-up | [C: 20, A: 30, B: 10] | [B: 10, C: 20, A: 30] |

Here we can assert that the outputs are the same without writing a separate expected list for every permutation.

### 4.2. Element Preservation Relation

A valid sorted result must contain the exact input elements:

- No lost elements.
- No fabricated elements.
- No duplicated elements.
- Each output element must correspond to one input element.

This is a critical invariant. If the API only returns product IDs, you can compare a set or multiset of IDs, depending on whether duplicate IDs are allowed in the input.

### 4.3. Sample Test Case

**TC-SORT-MR-01 — Input permutation does not change sort order**

- **Objective:** Verify that sort results do not depend on input order.
- **Preconditions:** Ascending price sorting rule is verified; product data does not change between runs.
- **Source input:** List [A:30, B:10, C:20].
- **Transformation:** Permute into [C:20, A:30, B:10].
- **Execution steps:** Send both requests with the same sorting criteria.
- **Expected relation:** Both results share the same price-key order; both preserve the exact input IDs.
- **Evidence:** Payloads of both requests, responses, and normalized ID lists.

If multiple products have the same price and the contract specifies no tie-breaker, do not require identical ID order. Compare the price order and groups of tied elements instead of comparing the entire sequence.

## 5. Example 2: Testing Data Aggregation

A reporting system may calculate total orders, total revenue, or grouped counts. With large datasets, manually computing expected results for every filter can be expensive.

Metamorphic relations can help verify consistency.

### 5.1. Record Permutation Does Not Change Sum

If aggregation does not depend on record order:

\[
Aggregate(L) = Aggregate(permute(L))
\]

The test creates a set of records, changes their order, and compares the totals. If results differ, there may be an order-dependent processing bug, lost data, or shared state corruption.

### 5.2. Adding One Record Changes Total by That Exact Amount

Suppose total revenue only sums the `amount` field of valid orders. If a valid order with value \(a\) is added, the expected relation is:

\[
Revenue(L \cup \{r\}) = Revenue(L) + amount(r)
\]

This relation holds only if the new order falls within the same filter scope, has no duplicate ID, is not excluded by status or anti-fraud rules, and does not alter grouping conditions.

If a canceled order is added, revenue may remain unchanged. This can also be a useful relation if the contract specifies that canceled orders are excluded.

### 5.3. Sample Test Case

**TC-REPORT-MR-02 — Adding a valid order increases revenue by the exact order amount**

- **Objective:** Verify revenue aggregation over the same data scope.
- **Source input:** Valid order set L.
- **Transformation:** Add a new order r with a revenue-eligible status and amount equal to 250,000 VND.
- **Follow-up input:** L plus r.
- **Execution steps:** Run the report with L, then run with L plus r under the same filter criteria.
- **Expected relation:** Second run's total revenue equals the first run's total plus 250,000 VND.
- **Additional assertion:** Order count increases by one; the new order is counted only once.
- **Evidence:** Dataset ID, filter criteria, both report outputs, and details of order r.

If reporting uses caching or asynchronous data, identify when data is reflected and wait using a supported synchronization mechanism. Do not compare two results from different snapshots and conclude the relation was violated.

## 6. Example 3: Testing Search and Pagination

Searching over a large data store rarely has a precomputed reference result list for every query. Still, relations across queries, filters, and pagination can be tested.

### 6.1. Tightening Filters Produces a Subset

Suppose query Q1 returns all active products. Q2 adds a price filter below 500,000 VND. Every result in Q2 must belong to Q1 and satisfy the price condition.

\[
Results(Q2) \subseteq Results(Q1)
\]

The test must use the same data snapshot, same permissions, and same sorting criteria. If the system uses pagination, compare the full result set or use controlled pagination; comparing only the first page can lead to false conclusions.

### 6.2. Concatenating Pages Must Match Full Results

If an API supports pagination over a stable snapshot, fetching all pages and concatenating them must yield a result set equivalent to an unpaginated query:

\[
Concat(Page_1, Page_2, \ldots, Page_n) \equiv FullResult
\]

The equivalence relation must specify:

- Is order preserved?
- Are duplicate items allowed across pages?
- Is zero omission guaranteed?
- Is data pinned by a snapshot or cursor?

If data mutates while pages are fetched, results may drift. Use a snapshot token or cursor if supported by the contract, or explicitly document immutable-data conditions in the test.

### 6.3. Sample Test Case

**TC-SEARCH-MR-01 — Pagination neither drops nor duplicates results**

- **Objective:** Verify that splitting results into pages preserves the list within a snapshot.
- **Preconditions:** Stable dataset; query spans at least three pages; sorting includes a unique tie-breaker key or stable cursor.
- **Source input:** Full query Q with fixed filters.
- **Transformation:** Execute Q with page size 10 and fetch pages sequentially.
- **Follow-up input:** Requests using cursor or page index from previous responses.
- **Expected relation:** Concatenating pages produces the same ID list and order as the full result; no missing or duplicate IDs.
- **Evidence:** Snapshot/cursor, item count per page, concatenated ID list, and reference full result.

## 7. Example 4: Testing Mathematical Functions and Numerical Precision

Mathematical relations can yield useful oracles, but domain definitions, numeric types, rounding, and floating-point precision errors must be accounted for.

### 7.1. Properties of the Square Root Function

For \(x \ge 0\) and \(k \ge 0\):

\[
\sqrt{k^2x} = k\sqrt{x}
\]

You can test a square root function by running input x and input \(k^2x\), then checking that the new output is approximately k times the old output.

For example, with \(x=9\), \(k=2\):

- Source input: 9, expected output is 3.
- Follow-up input: 36.
- Expected new output relation to old output: \(6 = 2 \times 3\).

In real-world problems, you might not know the exact output for every real number, yet you can still check the relation within an acceptable error tolerance.

### 7.2. Comparing Floating-Point Numbers with Tolerance

Avoid comparing floating-point numbers with exact equality if the algorithm has floating-point rounding error.

You can use the condition:

\[
|y' - k y| \le \epsilon
\]

Where \(\epsilon\) is the tolerance determined from required precision, value magnitude, and algorithm characteristics. Do not pick an arbitrary epsilon just to make the test pass.

For quantities spanning vastly different scales, a combined absolute and relative tolerance may be needed:

\[
|a-b| \le \epsilon_{abs} + \epsilon_{rel}\cdot \max(|a|,|b|)
\]

The comparison method and tolerance must align with the system's numerical contract.

### 7.3. Checking the Applicability Domain

The square root relation above does not apply if x is negative in the real domain; NaN, infinity, overflow, and data type limits must also be considered. Each transformation must keep inputs within the valid domain if the goal is to test the function's relation.

## 8. Example 5: Testing Machine Learning Models

Machine learning models typically lack easy-to-compute answers for every input. Metamorphic testing can verify stability or consistency when inputs are transformed in ways whose meaning is expected to remain unchanged or vary predictably.

Example with image classification:

- Source input: photo of a car under normal lighting conditions.
- Transformation: slight brightness adjustment within a validated range that preserves information.
- Follow-up input: brightness-adjusted photo.
- Relation: predicted label must remain unchanged or confidence must not drop below a defined threshold.

However, do not assume every minor change preserves semantics. Cropping can remove the object; rotation can change meaning in some tasks; blurring can erase decisive details. Transformations must be validated for the data domain and model objective.

### 8.1. Invariant Relations for Models

Some examples:

| Domain | Transformation | Checkable Relation | Condition |
|---|---|---|---|
| Image classification | Slight brightness adjustment | Predicted label unchanged | Recognizable content stays clear and change is within allowed bounds |
| Text recognition | Non-semantic whitespace change | Normalized content stays identical | Normalization spec clearly defined |
| Text classification | Domain-neutral punctuation change | Label unchanged or prediction distribution within tolerance | Use only when data rules confirm |
| Speech recognition | Volume change within valid range | Recognized transcript equivalent | Causes no clipping or signal loss |
| Tabular data classification | Permute input field order | Prediction unchanged | Model and feature pipeline are order-independent |

Do not turn these expectations into universal rules for all models. A system may be designed to be sensitive to position, punctuation, or order. Derive relations from requirements, model documentation, or transformation-domain validation studies.

### 8.2. Monotonic Relations

Some models or functions have monotonic rules: when an input increases, the output must not decrease or vice versa. For example, if a fee is linear in quantity with no tiered discount, increasing quantity should not reduce the total price.

A monotonic relation usually takes the form:

\[
x_1 \le x_2 \Rightarrow f(x_1) \le f(x_2)
\]

This holds only when the function and business rules commit to monotonicity. If volume discounts, fee caps, or promotions exist, adjust or do not apply it.

### 8.3. Checking Multiple Model Outputs

For classification models, comparing only labels can be too weak. Two outputs might share the same label while their probability distributions shift drastically. Depending on the goal, you can verify:

- Predicted label.
- Target class probability.
- Top-k ranking.
- Distance between embedding vectors.
- Change below a threshold.
- Consistency among related classes.

Metrics and tolerances must be defined upfront. Never choose them after inspecting results merely to justify a discrepancy.

## 9. Example 6: Testing Data Conversion and Migration

A data conversion service may accept records in a legacy format and output a new format. Manually creating expected outputs for every record can be time-consuming, yet preservation relations can be verified.

### 9.1. Round-Trip Relation

If inverse conversions exist—encode and decode—you can require:

\[
decode(encode(x)) = x
\]

This holds only for data within the supported domain without intentional information loss by design. If the target format omits optional fields or rounds numbers, specify what is permitted to change.

Example:

- Source input: learner record with ID, name, date of birth, and status.
- Transformation: encode into transport format.
- Follow-up input: decode the encoded data.
- Relation: fields committed to preservation must match the original record.

### 9.2. Cross-Version Equivalence

When upgrading a service version, you can run the same input on the old and new versions and compare behavior against the contract:

\[
Contract(f_{old}(x)) \equiv Contract(f_{new}(x))
\]

Byte-for-byte output comparison is not always necessary. You can compare business fields, statuses, error codes, and data effects committed to remain compatible.

If the new version intentionally changes behavior, the relation must reflect the approved change. Do not use a metamorphic relation to force a new version to keep superseded behavior.

## 10. Example 7: Testing API Idempotency

Idempotency is the property that repeating an operation under defined conditions produces no additional unintended side effects. This is a useful relation for APIs creating transactions, enrollments, or processing requests.

Suppose an enrollment API supports an idempotency key. When sending the same request with the same key within the supported window, the system must return a consistent result and create only one enrollment.

You can check:

- Source input: enrollment creation request with key K.
- Transformation: resend the same request with the same key K.
- Follow-up input: duplicate request.
- Relation: the number of created enrollments does not increase; the result refers to the same operation per contract.

Do not assume every POST API is idempotent. Apply the relation only when committed by the API or requirements. Using a different key, changing payload, or exceeding the idempotency window may change the relation.

## 11. Designing a Complete Metamorphic Test Case

A metamorphic test case must describe both executions and how to verify the relation. Field template:

| Field | Content |
|---|---|
| Test ID | Unique test identifier |
| Requirement / Rule ID | Source requirement or rule |
| Objective | Behavior or invariant to verify |
| Source input | Initial input data |
| Transformation | Transformation rule and applicability conditions |
| Follow-up input | Transformed data |
| Source output | Result of the initial run |
| Follow-up output | Result of the post-transformation run |
| Metamorphic relation | Relation between the two results |
| Preconditions | State, snapshot, configuration, and data domain |
| Tolerance | Allowable error margin, if any |
| Assertions | Specific checks evaluating the relation |
| Evidence | Payloads, responses, logs, and comparison data |
| Cleanup | How to restore data or state |

Not every field needs to live directly inside a single test file. However, the team needs enough information to reproduce the transformation and verify the relation.

### 11.1. Complete Test Case Example

**TC-SUM-MR-01 — List permutation does not change sum**

- **Requirement ID:** REQ-REPORT-AGG-01.
- **Objective:** Verify that total amount aggregation does not depend on record order.
- **Preconditions:** Function sums only valid records; data does not change between runs; no numeric overflow.
- **Source input:** List of values [120, 80, 50, 250].
- **Transformation:** Permute list into [50, 250, 120, 80].
- **Source output:** Total returned from the first run.
- **Follow-up output:** Total returned from the post-transformation run.
- **Metamorphic relation:** Both totals are equal.
- **Assertion:** Source total equals follow-up total according to specified data type and precision.
- **Defects detectable:** Dropped elements due to order handling, inter-element state dependency, or aggregation bugs.
- **Evidence:** Both payloads, both outputs, and function version identifier.

This example does not require the tester to write down the exact sum beforehand. Still, a small dataset with precomputed expected values can be added as an independent oracle check.

### 11.2. Example Test with a Non-Invariant Relation

**TC-REPORT-MR-02 — Adding a valid record increases total by its exact value**

- **Objective:** Verify the relation between input data and total revenue.
- **Source input:** Order set L.
- **Transformation:** Add order r valued at 250,000 VND with a revenue-eligible status.
- **Follow-up input:** L plus r.
- **Metamorphic relation:** Revenue of L plus r equals revenue of L plus 250,000 VND.
- **Preconditions:** No duplicate ID; both runs share filters, baseline snapshot, and revenue calculation policy.
- **Assertion:** Difference between the two totals equals the exact value of order r.
- **Evidence:** Order r data, filter criteria, and report results from both runs.

If adding order r changes grouping, taxes, discounts, or threshold eligibility, those effects must be factored into the relation. Do not use a simple additive formula when business rules do not guarantee linearity.

## 12. Workflow for Finding and Verifying Metamorphic Relations

You can apply the following workflow:

1. **Identify hard-to-oracle areas:** pinpoint which output parts are hard to precompute or lack reference data.
2. **Understand the contract:** read requirements, schemas, business rules, and data domains.
3. **Find stable properties:** identify grounded invariants, monotonicity, additivity, equivalence, or idempotency.
4. **Choose a transformation:** apply a controlled change keeping inputs within the valid domain.
5. **Write the relation:** state clearly what must match, differ, or stay within tolerance.
6. **Verify assumptions:** validate the relation with requirement owners or domain experts.
7. **Create source inputs:** select reproducible, representative data with evidence.
8. **Generate follow-up inputs:** apply the transformation deterministically.
9. **Execute the system:** keep environment, configuration, version, and state comparable.
10. **Compare:** evaluate the relation across outputs.
11. **Analyze violations:** distinguish system bugs, changed data, random noise, or wrong relations.
12. **Record traceability:** link the test to requirements, relation, transformation, and risk.

### 12.1. Verifying a Relation Before Adding It to a Suite

A plausible-sounding relation can still fail in a real domain. Check:

- Is the relation backed by a requirement or mathematical property?
- Is the input domain clearly defined?
- Are there exceptions where the relation stops holding?
- Does the transformation keep data valid?
- Does state or time change between the two runs?
- Is the relation strong enough to catch relevant defects?
- Can a small test validate the relation before running it on large data?

If a relation cannot be proven, record it as an exploratory hypothesis rather than using it as a formal expected result.

## 13. Selecting Source Inputs and Transformations

Source inputs must be rich enough for the transformation to produce a meaningful case. If the input is too trivial, the relation may pass trivially and miss bugs.

For example, testing sorting on a single-element list fails to uncover many ordering bugs. A list containing out-of-order items, duplicates, boundary values, and secondary keys carries much higher value.

### 13.1. Characteristics of Useful Source Inputs

- Contains enough data to trigger the target behavior.
- Representative of the data class under test.
- Includes boundary values or special cases when needed.
- Reproducible and storable.
- Does not violate relation preconditions.
- Not so huge that debugging a failure becomes impractical.

You can start from a known-valid seed input and generate multiple follow-up inputs using different transformations.

### 13.2. Common Transformation Categories

| Transformation Group | Example | Checkable Relation |
|---|---|---|
| Permutation | Reorder elements in a list | Output invariant to order |
| Addition or removal | Add a valid record | Sum or count changes by added amount |
| Scaling or unit change | Multiply weights by positive constant | Optimal output preserves order or scales per spec |
| Representation normalization | Change letter case, whitespace, or format | Normalized results are equivalent |
| Splitting or merging | Split dataset into chunks then aggregate | Combined result matches whole-set processing |
| Operation repetition | Resend same request with same key | Side effects do not increase unexpectedly |
| Round-trip conversion | Encode then decode | Committed information preserved |
| Semantics-preserving edits | Minor image or text tweaks | Committed labels or properties stay stable |

Each transformation must specify which fields may change, which must remain fixed, and how follow-up data is generated.

## 14. Combining Multiple Metamorphic Relations

One source input can support multiple relations. For example, for an aggregation feature:

- Permuting records does not change the sum.
- Splitting data into two groups and summing both equals the overall total.
- Adding a valid record increases the sum by its exact value.
- Adding a record excluded by status leaves the sum unchanged.

These can be organized as a test group sharing a fixture. However, each relation needs its own assertion and clear applicability conditions.

### 14.1. Combined and Chained Relations

Transformations can be applied sequentially:

\[
x \rightarrow T_1(x) \rightarrow T_2(T_1(x))
\]

If permitted by the relation, check outputs after each step or compare the final output directly against the source output. For example, permuting a list and then changing display formatting may still preserve the ID set after normalization.

Do not assume chained relations automatically. If \(T_1\) or \(T_2\) alters a relation's applicability conditions, re-verify them.

### 14.2. Avoid Masking Bugs Across Transformations

If a single follow-up input simultaneously changes ordering, drops elements, and alters formatting, a relation failure makes it hard to tell which transformation triggered the bug. During initial design and investigation, vary one factor at a time. Combine them only when testing interactions intentionally and outcomes remain explainable.

## 15. Controlling Randomness and Noise

Some systems yield different results across runs even with identical inputs. Examples:

- Machine learning models using sampling.
- Search or optimization algorithms with stochastic steps.
- Distributed systems processing events under varying schedules.
- Real-time data changing between two queries.

Without controlling these factors, a valid relation can be misjudged.

### 15.1. Fix Seeds and Configurations When Possible

For algorithms with a random seed, pin the seed if the goal is testing a deterministic relation. Record:

- Seed.
- Model or algorithm version.
- Runtime configuration.
- Dependent data.
- Environment and timestamp.
- Sampling or threshold parameters.

If a product is intentionally stochastic, do not force identical outputs. Define appropriate statistical relations, such as keeping result distributions within bounds or keeping change rates below an agreed threshold.

### 15.2. Statistical Relations

For stochastic systems, repeated executions may be needed to compare distributions rather than a single pair of outputs. For example, two semantically equivalent input groups may need similar classification rates or score distributions within a defined confidence interval.

When using this approach, specify:

- Number of runs.
- Sampling method.
- Comparison metric.
- Confidence level or acceptance threshold.
- Outlier handling.
- Environment and seed conditions.

Never set statistical thresholds arbitrarily after seeing results. Thresholds must derive from quality requirements or be agreed upfront.

### 15.3. Snapshots and Shared State

Two executions must be compared under comparable conditions. If data mutates between the source and follow-up runs, the relation can fail even when the system works correctly.

Controls:

- Use a fixed data snapshot.
- Create isolated fixtures and reset between runs.
- Use the same configuration version.
- Control cache behavior or clarify cache refresh timing.
- Record timestamps and system state.
- Avoid running other tests concurrently that mutate the same data.

## 16. Evaluating Results When a Relation Is Violated

When a metamorphic relation fails, do not immediately blame the algorithm. Several causes are possible:

- Software defect.
- Invalid transformation or out-of-domain input.
- Incorrectly defined relation.
- Data or state changed between runs.
- Random noise exceeded tolerance.
- Different environments or configurations.
- Cache, eventual consistency, or event ordering effects.
- Assertion compared the wrong property.

### 16.1. Investigation Workflow

1. Save both source input and follow-up input.
2. Save both raw outputs prior to normalization.
3. Verify the transformation was applied properly.
4. Verify preconditions and data domain.
5. Check versions, configuration, snapshot, and state.
6. Independently recompute the relation with a script or small calculation if appropriate.
7. Re-run under controlled conditions.
8. Confirm reproducibility and actual impact of the violation.
9. File a bug or update the hypothesis.
10. If the relation was wrong, fix the test spec and document the rationale.

### 16.2. Distinguishing Relation Bugs from Valid Differences

For example, two search runs might return items of equal relevance in different orders. If the contract does not commit to stable ordering, this may be a valid variation. If the contract commits to sorting by score and secondary ID, differing order may be a bug.

The test oracle must specify exactly which property to compare: element set, order, count, scores, or content. Do not compare the entire response if only part of the output is guaranteed to stay invariant.

## 17. Limitations of Metamorphic Testing

Metamorphic testing reduces reliance on absolute expected outputs, yet it does not prove a program is correct in every case.

Key limitations:

- A buggy program can still satisfy the chosen relation.
- Overly weak relations can miss real defects.
- Wrong relations or missing conditions can create false positives.
- Transformations can push data outside the valid domain.
- Multiple runs increase cost and execution time.
- Stochastic or distributed systems require noise control.
- One relation does not cover all requirements or all bug classes.
- Tolerances or statistical thresholds are hard to set when specs are vague.

### 17.1. A Buggy Program Can Still Satisfy a Relation

Suppose a sum function always returns 0. When permuting the input, the output stays unchanged. An invariance-under-permutation test will pass even though the sum function is completely broken.

This is why metamorphic testing should be combined with:

- Some tests having accurately calculated expected outputs.
- Multiple independent relations with distinct bug-finding power.
- Data invariant and contract checks.
- Regression tests for known defects.
- Equivalence partitioning and boundary value analysis.
- Risk assessment and real-world output checks.

Never conclude a system is correct merely because one metamorphic relation passes.

### 17.2. Relations That Are Too Strong or Too Weak

- **Too strong:** demanding identical outputs when the system permits differing order or scores.
- **Too weak:** checking only that output is non-empty, missing data loss or wrong content.
- **Missing conditions:** omitting snapshot, state, or value domain so the relation holds only sometimes.
- **No oracle:** choosing a transformation without grounded basis for the relation.

Refine relations to compare the exact committed properties and remain strong enough to detect targeted defects.

## 18. Tracing Metamorphic Tests to Requirements and Risks

A metamorphic test must trace back to the requirement or property it protects. A traceability matrix can record:

| Requirement / Rule ID | Metamorphic Relation | Transformation | Test ID | Risk |
|---|---|---|---|---|
| REQ-SORT-01 | Input permutation preserves key-based output order | Permute list | TC-SORT-MR-01 | Unstable sorting |
| REQ-REPORT-01 | Record permutation preserves sum | Permute records | TC-SUM-MR-01 | Dropped items or order dependency |
| REQ-REPORT-02 | Adding valid order increases sum by exact amount | Add valid record | TC-REPORT-MR-02 | Wrong sum or double counting |
| REQ-SEARCH-03 | Concatenated pages equal full result | Paginate snapshot | TC-SEARCH-MR-01 | Missing or duplicated records |
| REQ-API-04 | Repeated request with same key creates no extra effects | Repeat request | TC-IDEMP-MR-01 | Duplicate transactions |

IDs in this table are examples. Real projects must use existing requirement and rule IDs. If a relation comes from a technical property rather than a product requirement, link it to the corresponding component contract, standard, or design decision.

### 18.1. Versioning Relations and Transformations

When rules change, a relation may stop holding. Therefore, store:

- Requirement or contract version.
- Metamorphic relation description.
- Transformation or data-generation code version.
- Applicability domain and exceptions.
- Tolerance or statistical threshold.
- Version of the system under test.
- Source and follow-up results.
- Rationale for updating or retiring a relation.

This helps others understand why the test was created and reproduce results in the future.

## 19. Metamorphic Test Design Checklist

Before adding tests to a suite, check:

- Have the oracle problem areas of the feature been identified?
- Is the relation derived from a requirement, contract, or grounded property?
- Are the input domain and preconditions clear?
- Does the transformation keep data valid?
- Are source and follow-up inputs reproducible?
- Does the relation clearly specify how outputs must match, differ, or stay within tolerance?
- Are snapshots, state, seeds, and configurations controlled?
- Are assertions strong enough to catch target bugs?
- Are exceptions such as tie-breakers, rounding, caching, and concurrent data considered?
- Are traditional oracle tests included for selected cases?
- Does the test link to requirements, rules, or risks?
- Is evidence from both executions preserved?

If critical questions remain unanswered, keep the relation as a hypothesis and clarify before treating it as a Pass/Fail criterion.

## 20. Common Mistakes

**Assuming metamorphic testing needs no oracle:** This method still needs an oracle, which is the relation across multiple runs. Define a grounded relation.

**Confusing transformation with expected relation:** Transforming input does not automatically define the outcome. Document transformation and output relation separately.

**Expecting identical outputs every time:** Some features only guarantee a result set, partial ordering, or values within tolerance. Compare the exact committed property.

**Applying transformations outside the valid domain:** Relations can break when data exceeds domain bounds. Define applicability conditions.

**Ignoring data changes between two runs:** Differing snapshots can cause false relation failures. Use stable fixtures or snapshots.

**Setting arbitrary tolerances:** Overly wide thresholds mask defects; overly narrow thresholds cause false positives. Base tolerances on accuracy requirements and system behavior.

**Using only one relation:** A broken program can satisfy a weak invariant. Combine multiple relations with tests having specific expected values.

**Failing to check duplicate or dropped items:** Two sums can match even when lists are wrong. Add count and identity preservation relations where appropriate.

**Ignoring randomness and asynchrony:** Results can legitimately vary across runs. Fix seeds, pin snapshots, or use agreed statistical criteria.

**Failing to save source and follow-up inputs:** A failed relation cannot be reproduced if either input is missing. Save both along with configurations and outputs.

**Equating relation Pass with whole-system correctness:** One relation protects only one property. Report coverage scope and remaining risks.

## Conclusion

Metamorphic testing enables testing systems where exact expected outputs for individual inputs are hard to obtain by specifying relations across multiple executions' outputs. Designers must select controlled source inputs, transformations, and follow-up inputs; derive output relations from grounded requirements or properties; and verify applicability conditions, tolerances, state, and evidence. When combined with traditional test oracles, equivalence partitioning, boundary value analysis, risk-based testing, and requirement traceability, this technique expands defect detection without needing to precompute every complex result.
