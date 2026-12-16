# Invariance Under Permutation, Extension, or Conditional Representation Changes

## Objective and Scope

Metamorphic testing helps verify systems when it is hard to determine the exact right output for each individual input. Rather than needing to know a single run's output upfront, the tester defines a relation that must hold between the output of the initial input and the output of an input transformed by a controlled rule.

Common metamorphic relations include:

- **Permutation:** changing the order of input elements while semantic output remains unchanged.
- **Extension or reduction:** adding or removing data and verifying that the output changes according to a defined relation.
- **Representation change:** expressing the same value in another format while business output remains equivalent after normalization.
- **Preserving transformation:** modifying part of an input via a transformation proven not to affect the tested property.
- **Conditional transformation:** a relation that holds only when preconditions, assumptions, and data ranges are satisfied.

These relations do not hold unconditionally. List permutation may not preserve results if order indicates priority. Adding an element can alter ranking, pagination, progressive taxes, or discount policies. Two strings representing the same content can differ semantically if the system is sensitive to letter casing, Unicode normalization, or whitespace.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson focuses on formulating invariants and conditional metamorphic relations, defining preconditions for valid relations, designing source–transformed test pairs, and evaluating exception cases. Every relation must trace to a requirement, business rule, data contract, or confirmed decision. Never assume an operation is commutative, an extension is monotonic, or two representations are equivalent merely because they look alike.

After this lesson, learners can:

- Explain the role of metamorphic testing when direct oracles are hard to determine.
- Distinguish between metamorphic relation, invariant, precondition, and expected result.
- Identify source inputs, transformations, and output relations.
- State conditions under which input permutation preserves results.
- Analyze when extending data keeps outputs unchanged, increases them, decreases them, or changes them by a rule.
- Verify equivalence across representations after normalization.
- Recognize priority ordering, non-commutative arithmetic, rounding, and side effects that break relations.
- Design tests for lists, search, aggregation, pagination, date/time data, and APIs.
- Avoid using ungrounded metamorphic relations as false oracles.
- Check generator and transformation independence.
- Document test cases, applicability conditions, and traceability to requirements.
- Analyze counterexamples to pinpoint bugs in the system, the relation, or test assumptions.

## 1. Metamorphic Testing and Metamorphic Relations

### 1.1. The Oracle Problem in Testing

In conventional testing, tests supply inputs and compare actual outputs against expected outputs. This works well when expected results can be computed or known in advance. For some systems, however, expected outputs are hard to determine:

- Machine learning models can yield complex outputs.
- Simulations involve numerous variables and states.
- Large-data queries produce outputs costly to calculate independently.
- Search or ranking systems depend on multiple signals.
- Results depend on external services or volatile data.
- Optimization algorithms have multiple valid solutions.

Metamorphic testing partially solves this by checking relations across multiple executions. Even without knowing each individual output precisely, we know how the output must change when inputs undergo a grounded transformation.

### 1.2. Components of a Metamorphic Relation

A metamorphic relation (MR) typically comprises:

1. **Source input (x):** initial input data.
2. **Transformation (T):** rule for creating a new input from x.
3. **Transformed input (T(x)):** data after applying the transformation.
4. **Function or system under test (F):** component executed on both inputs.
5. **Output relation (R):** condition that must hold between F(x) and F(T(x)).
6. **Precondition (P):** scope and conditions under which relation R is valid.

Generally expressed as:

\[
P(x) \Rightarrow R(F(x), F(T(x)))
\]

Here P(x) must hold before drawing conclusions from the output relation. If preconditions are not satisfied, the test cannot use that MR to conclude the system is buggy.

Example with an ascending sort function:

- x is a list of numbers.
- T reverses the order of elements.
- F is the sort function.
- R requires both outputs to be identical.
- P requires sorting to be independent of input order and free of order-dependent side effects.

If the function tie-breaks by initial position, this relation may need to compare primary keys instead of the entire output sequence.

### 1.3. A Metamorphic Relation Is Not a Fixed Expected Output

For instance, we do not need to precompute a sorted list of 10,000 elements. We can run F(x), run F(T(x)), and compare both outputs per the defined relation. If results differ while preconditions hold, that is a counterexample warranting investigation.

Still, the output relation must be sufficiently precise. "Two outputs are equivalent" must be defined: element-by-element equality, identical set, identical sum, identical key order, or identical normalized content.

### 1.4. One Execution Is Not Enough to Check an MR

An MR usually requires at least two related executions:

- Run with the source input.
- Run with the transformed input.
- Store both outputs.
- Verify relation R.
- Record applied transformation and preconditions.

Some relations require more than two inputs. For example, additivity may compare F(A ∪ B) against F(A) + F(B), requiring executions on A, B, and A ∪ B.

## 2. Distinguishing Invariants and Metamorphic Relations

These two concepts often appear together, yet they are not identical.

- **Invariant:** a property that must hold within a single state, a single execution, or across operations in a defined scope.
- **Metamorphic relation:** a relationship across outputs of multiple executions or multiple inputs linked by a transformation.

Examples:

- Invariant: account total balance must never change after a read operation.
- Metamorphic relation: reordering independent transactions does not change the final balance.
- Invariant: record count is non-negative.
- Metamorphic relation: adding a new record matching the filter increases result count by one when there are no limits, pagination, or deduplication.

An MR can be expressed as an invariant over a transformation: after transforming input under condition P, output relation R must hold.

### 2.1. Comparison Example

| Aspect | Invariant | Metamorphic Relation |
|---|---|---|
| Scope | One state or sequence of operations | Multiple executions or related inputs |
| Question | What must always stay true? | How does output change when input is transformed? |
| Example | Debit and credit totals balance | Permuting independent transactions preserves final sum |
| Oracle | Checks a property | Compares related results |
| Preconditions | State or data conditions | Conditions under which transformation preserves the relation |

### 2.2. Do Not Confuse MR with Repeatability Testing

Running the exact same input multiple times to check stability tests determinism or reliability. Metamorphic testing requires a meaningful transformation and a predetermined output relation.

For example, running the same search query twice only tests repeatability. Swapping the order of equivalent filters and checking whether result sets match is an MR, provided the contract confirms filter order carries no semantic impact.

## 3. Defining Preconditions for Metamorphic Relations

The easiest mistake is generalizing a relation true in some cases into a rule assumed true everywhere.

### 3.1. Preconditions to Document Explicitly

For each MR, specify:

- Applicable data types.
- System state.
- Fields allowed to change.
- Fields that must remain fixed.
- Relevant business rules.
- Configuration and version.
- Whether side effects fall within comparison scope.
- Exception cases.
- Approval source of the relation.

For instance, list permutation may require:

- Set processing does not depend on position.
- No priority rules based on order.
- Processing elements causes no order-dependent side effects.
- Input position is not used as a tie-breaker.
- No cap causes elements to be dropped based on order.

If any condition fails to hold, the MR may not apply.

### 3.2. Classifying Relations

Labels that can be used:

- **Unconditional:** holds across the entire defined domain.
- **Conditional:** holds only when preconditions are satisfied.
- **Approximate:** outputs match within defined error or tolerance.
- **Partial:** compares only part of the output or one attribute.
- **State-dependent:** depends on initial state or history.
- **Environment-dependent:** depends on configuration, version, locale, or external services.

Do not apply the "unconditional" label unless the scope has been proven.

### 3.3. When Preconditions Are Not Met

If a transformation produces an input outside scope P:

- Do not use the MR to declare pass/fail.
- Record why it does not apply.
- If that input belongs to a business class needing coverage, move it to a separate test.
- Never silently drop cases without recording the reason.

For example, permuting transactions with mandatory chronological ordering can yield an invalid sequence. That case cannot test the "order does not matter" MR; it can serve as a negative test for ordering rules.

## 4. Invariance Under Permutation

Permutation alters element order while preserving the exact elements. Permutation relations are often useful for set operations, aggregations, or algorithms where order carries no meaning.

### 4.1. Basic Relation

Given list x and a permutation π(x):

\[
F(x) = F(\pi(x))
\]

This holds only when F is independent of input order or outputs are compared in an order-agnostic way.

Examples of operations potentially invariant under permutation:

- Summing numbers, ignoring floating-point rounding or summation order.
- Counting elements matching a condition.
- Finding the set of unique IDs.
- Evaluating a permission set, if permissions have no precedence.
- Computing a histogram.
- Checking whether all elements satisfy a predicate.

### 4.2. Aggregation Example

Input:

~~~json
{
  "items": [
    {"id": "A", "amount": 100},
    {"id": "B", "amount": 250},
    {"id": "C", "amount": 150}
  ]
}
~~~

Transformed input by reversing order:

~~~json
{
  "items": [
    {"id": "C", "amount": 150},
    {"id": "A", "amount": 100},
    {"id": "B", "amount": 250}
  ]
}
~~~

If the system sums item amounts with no order-dependent rules, totals must be equal.

Tests can verify:

- Totals before and after match.
- Processed item counts match.
- No dropped or duplicated IDs.
- No extra side effects caused by ordering.

### 4.3. Permutations with Duplicate Elements

If a list contains duplicates, semantics must be defined:

- Sequence preserves occurrence counts and order.
- Set eliminates duplicates.
- Multiset preserves occurrence counts without order.

For example, [A, A, B] and [B, A, A] are two permutations of the same multiset. However, [A, B] is not equivalent if multiplicity matters.

Do not use set comparison when requirements demand preserving occurrence counts. Converting a list to a set in the oracle can mask bugs where the system drops duplicate records.

### 4.4. When Permutation Does Not Preserve Results

Do not apply permutation relations if:

- Order denotes priority.
- The system processes FIFO or LIFO.
- The first element is picked.
- Tie-breaking uses position.
- Transactions or side effects depend on order.
- Operations are non-commutative.
- Data carries timestamps where chronological order is a business rule.
- Algorithms limit processed items by order.

For example, a budget-allocation system processes requests in arrival order. Reordering requests changes who receives funds. That is not a bug if the FIFO rule is approved.

### 4.5. Floating-Point Addition and Order

Mathematically, real addition is commutative and associative. Computers use finite representations, so addition order can produce rounding differences.

Example:

~~~text
(large + small) + small
large + (small + small)
~~~

These two expressions can yield different floating-point results. Therefore, the MR must specify:

- Use integers in smallest units if currency business rules require.
- Or compare within an approved tolerance.
- Or specify the official aggregation order.
- Never pick an arbitrary epsilon just to make the test pass.

## 5. Invariance Under Data Extension or Reduction

Extension creates a new input by adding data. Reduction removes part of the data. Outputs may stay unchanged, increase, decrease, or change by a formula.

There is no universal rule that "adding data must increase results". Function type and conditions must be clearly defined.

### 5.1. Preservation When Adding Unrelated Data

Some systems preserve outputs if data irrelevant to the query is added.

For instance, in a search with query Q, adding a record that does not match the filter criteria. Without top-N caps or global ranking effects, the result set must remain unchanged:

\[
F(D, Q) = F(D \cup \{r\}, Q)
\]

provided record r does not satisfy Q and does not affect metadata or ranking.

### 5.2. Monotonicity

Function F is monotonically non-decreasing over datasets if:

\[
A \subseteq B \Rightarrow F(A) \leq F(B)
\]

This definition requires an appropriate ordering on results. For counting, F(A) <= F(B) may hold when adding items and no filters are impacted. For non-negative amounts, adding an item with amount >= 0 keeps the sum non-decreasing.

Adding negative items can lower the sum. Adding records that alter grouping or deduplication may change the relation.

### 5.3. Additivity

For independent aggregation over elements:

\[
F(A \cup B) = F(A) + F(B)
\]

This relation requires A and B to be disjoint or duplicate-handling rules to be defined. It also requires no limits, thresholds, order-level discounts, progressive taxes, or cross-element interactions altering the outcome.

For example, summing item quantities can be additive. Calculating shipping fees by total weight may not be additive if tiered rate brackets apply.

### 5.4. Item-Count Relation

For a counting function:

\[
count(A \cup \{x\}) = count(A) + 1
\]

Conditions:

- x is added exactly once.
- x matches filter criteria.
- x does not already exist in the set under deduplication logic.
- No pagination or cap truncates displayed result count.
- No permissions or tenant scope exclude x.

If x fails the filter, the count may stay unchanged. If x duplicates an existing record and the system deduplicates, count may also remain unchanged.

### 5.5. When Extension Changes Outputs Non-Monotonically

Common cases:

- Top-N ranking: adding a stronger candidate can push another item off the list.
- Median: adding a value can shift the median up or down.
- Threshold discounts: adding an item can change the discount rate across the entire order.
- Pagination: adding a record can shift items onto another page.
- Resource allocation: adding requests can shrink each recipient's share.
- Deduplication: adding a duplicate record does not raise result count.
- Capacity limits: adding data may cause the system to reject the entire request.

In these cases, the MR must describe the exact relation or select a different transformation.

## 6. Invariance Under Representation Changes

Representation transformation produces an input differing in form yet treated as the same value or meaning per contract.

### 6.1. Whitespace Normalization

For example, a search system trims leading and trailing spaces from queries. Then strings with outer spaces and trimmed strings yield the same results after normalization.

However, never assume the system strips internal spaces, because `"New York"` and `"NewYork"` may differ in meaning.

### 6.2. Letter Casing

If an identifier is specified as case-insensitive, representations like:

- user@example.com
- USER@example.com

may be equivalent after normalization.

However, some systems treat casing sensitively in usernames, identifiers, or data fields. Check the contract for every field.

Do not apply case normalization to passwords if the system enforces case sensitivity.

### 6.3. Unicode Normalization

Two Unicode strings can look identical while having distinct encodings, such as accented characters represented by:

- A precomposed code point.
- A base character plus combining mark.

If the contract mandates Unicode normalization, equivalent forms must be handled consistently. Specify NFC, NFD, NFKC, or exact rules. Do not blindly use NFKC if it collapses meaningful distinctions in identifiers or security contexts.

### 6.4. Date and Time Formatting

The same instant can be expressed with different offsets:

- 2026-04-01T10:00:00+07:00
- 2026-04-01T03:00:00Z

If the system handles timestamps as instants, both representations may be equivalent. If the system handles local time, business calendars, or calendar dates, they may not be equivalent.

Specify:

- Instant or local datetime?
- Which timezone is authoritative?
- Is it normalized to UTC?
- Is the input offset preserved?
- Does Daylight Saving Time (DST) apply?
- Is precision in seconds, milliseconds, or microseconds?

### 6.5. Number and Currency Formats

Representations `"1,000"`, `"1000"`, or `"1.000"` can be parsed differently across locales. They cannot be treated as equivalent if parsers apply different locale rules.

For monetary values:

- 1000 VND and 10.00 USD do not have equal value just because digits look close.
- Decimals may be rounded to currency scale.
- Commas can act as decimal separators or thousands separators.
- Numeric strings and numeric primitives may have distinct parsing rules.

The MR must specify currency, locale, scale, and rounding rules.

### 6.6. Encoding or Serialization

A JSON payload may have different key ordering while carrying the same data structure. If an API processes JSON by object semantics, key order usually does not matter. However, digital signatures over byte sequences may depend strictly on order or canonicalization.

Distinguish among:

- Data structure equivalence.
- Byte sequence equivalence.
- Post-canonicalization equivalence.
- Business behavior equivalence.

Do not use an MR like "reordering JSON keys produces the same result" on signature-verification systems without defining the canonicalization procedure.

## 7. Constructing Conditional Metamorphic Relations

A good MR must be stated clearly enough for others to execute and evaluate.

### 7.1. Specification Template

Use the following structure:

- **MR ID:** relation identifier.
- **Objective:** property or rule to verify.
- **Input domain:** valid input domain.
- **Precondition:** mandatory conditions.
- **Transformation:** input transformation rule.
- **Expected relation:** relation between results.
- **Excluded cases:** inapplicable cases.
- **Requirement source:** approval source.
- **Comparison rule:** how outputs are compared.
- **Side effects:** side effects to compare or explicitly ignore with justification.

### 7.2. Permutation MR Example

| Field | Specification |
|---|---|
| MR ID | MR-ORDER-01 |
| Objective | Verify item subtotal summation |
| Input domain | List of items with non-negative amounts |
| Precondition | No position-based priority; no order-dependent thresholds |
| Transformation | Reverse item order |
| Expected relation | Total amount and item counts remain unchanged |
| Excluded cases | FIFO rules or positional tie-breakers |
| Source | REQ-PRICE-01 |
| Comparison | Compare total and multiset of item IDs |

### 7.3. Extension MR Example

| Field | Specification |
|---|---|
| MR ID | MR-SEARCH-02 |
| Objective | Verify conditional search |
| Input domain | Dataset and query with fixed filters |
| Precondition | Added record does not match filters; no top-N |
| Transformation | Add one record failing filters |
| Expected relation | Result set remains unchanged |
| Excluded cases | Dataset-wide ranking or facet counts |
| Source | REQ-SEARCH-03 |
| Comparison | Compare result ID sets |

### 7.4. Representation MR Example

| Field | Specification |
|---|---|
| MR ID | MR-DATE-01 |
| Objective | Verify timestamp parser |
| Input domain | Timestamp with valid offset |
| Precondition | Contract compares by instant |
| Transformation | Convert the same instant to UTC |
| Expected relation | Stored instant and processing outcome stay unchanged |
| Excluded cases | Flows driven by local calendar dates |
| Source | API-DATE-02 |
| Comparison | Compare epoch instant and processing state |

## 8. Designing Permutation Tests

### 8.1. Choose Entities with Order-Independent Semantics

Common candidates:

- Permission sets.
- Lists of independent conditions.
- Data rows intended for aggregation.
- Records without priority relationships.
- Filters combined with AND when the contract treats filter order as insignificant.
- Input elements eligible for parallel processing.

Avoid data carrying business ordering such as queues, transaction histories, event streams, or multi-step approval workflows.

### 8.2. Generate Multiple Permutations

For small lists, try:

- Original list.
- Reversed list.
- Cyclic left/right shifts.
- Swapping two positions.
- A seeded random permutation.
- Permutations containing duplicate elements.

Testing every permutation is unnecessary for large lists. Pick representative transformations while saving seeds and generation logic for reproducibility.

### 8.3. Check the Right Result Type

Depending on the contract:

- Set outputs: compare ID sets.
- Multiset outputs: compare occurrence counts per ID.
- Canonical ordered lists: compare both content and canonical order.
- Numeric outputs: compare exact values or within tolerance.
- State outputs: compare state and side effects.

Do not sort both outputs before comparing if output order itself is the behavior under test. Overly aggressive oracle normalization can mask defects.

### 8.4. Sample Test Cases

| Test ID | Source Input | Transformation | Preserved Result |
|---|---|---|---|
| TC-PERM-01 | Items A, B, C | C, B, A | Total and ID multiset |
| TC-PERM-02 | Permissions READ, WRITE | WRITE, READ | Effective permission set |
| TC-PERM-03 | Filters status, region | Swap filter order | Result record set |
| TC-PERM-04 | Non-negative integers | Multiple permutations | Exact sum |
| TC-PERM-05 | Items A, A, B | B, A, A | Multiset preserving counts |

Each test must document preconditions. For example, TC-PERM-03 is valid only if the API defines filters as independent with no precedence.

## 9. Designing Extension and Reduction Tests

### 9.1. Adding an Element That Does Not Affect Results

A useful transformation adds data that fails the query criteria. Search results must remain unchanged if the system has no dataset-wide ranking or statistics.

Example:

- Dataset D has 100 records.
- Query Q filters for status ACTIVE.
- Create new record r with status = ARCHIVED.
- Run search on D and D ∪ {r}.
- Compare result ID sets.

If the API also returns total counts, facets, or metadata, specify which parts must stay fixed and which may change.

### 9.2. Adding a Matching Element

Adding one new element matching the criteria increases result count by one when:

- No deduplication applies.
- No top-N cap exists.
- No result limits trigger.
- The record does not overwrite or update an old record.
- Access permissions do not hide the record.
- Dataset and query remain pinned.

If results are sorted and paginated, the first page may change even though total result count rises by one. Comparing the full ID set is safer than checking a single page.

### 9.3. Removing an Element

Deleting a matching record from a dataset may decrease the global result count by one. If the record does not exist or fails the filter, results must remain unchanged under preconditions.

Distinguish hard deletion, soft deletion, deactivation, and permission-based hiding. Each can behave differently.

### 9.4. Dataset Growth and Pagination

Adding data can shift page boundaries. MRs should check relations such as:

- Total count grows by the number of new matching records.
- No IDs are dropped or duplicated across pages.
- Union of pages covers the snapshot result set.
- Sort order remains valid per defined keys.
- Cursors continue from a consistent position.

If the API does not guarantee snapshot consistency across pages, adding data mid-pagination can alter results. Tests must control snapshots or document assumptions explicitly.

### 9.5. Summation Example

For summing non-negative numbers:

\[
sum(A \cup \{x\}) = sum(A) + x
\]

Conditions:

- x >= 0 if requiring monotonic non-decreasing behavior.
- No item count limits or arithmetic overflow.
- No discounts, caps, or thresholds altering the formula.
- Operations use identical units and rounding rules.

For monetary data, use smallest currency units or verified decimal types rather than arbitrary floating-point arithmetic.

## 10. Designing Representation-Change Tests

### 10.1. Choosing Contract-Equivalent Representations

Examples:

- Email letter casing if policy specifies case-insensitivity.
- Leading/trailing whitespace if trimmed.
- Unicode NFC/NFD if normalized.
- Timestamps with different offsets representing the same instant.
- JSON key ordering if processed as an object structure.
- Equivalent decimal formats under a specified locale.

Each pair of representations needs an authoritative source. Never rely solely on "looks the same to a human reader".

### 10.2. Comparing After Normalization

Some systems normalize inputs before storing rather than keeping the original form. Determine the comparison point:

- Parsed value.
- Normalized value.
- Stored value.
- Business outcome.
- API response.

For example, input email addresses may be trimmed and lowercased prior to storage. The MR can require resolving the same account after normalization. If the system preserves display names as typed, do not require the entire response to match verbatim.

### 10.3. Separating Normalized Fields from Preserved Fields

An object may contain fields governed by different rules:

| Field | Rule |
|---|---|
| Login email | May be lowercased per policy |
| Password | Remains case-sensitive |
| Display name | May preserve original casing |
| Search query | May be trimmed or normalized per contract |
| Signed payload | May require exact canonicalization |
| Local date | Do not auto-convert timezone if it is a calendar date |

The MR should transform only permitted fields, keep remaining fields intact, and compare the exact affected output projection.

### 10.4. Timestamp Example

Input A:

~~~text
2026-04-01T10:00:00+07:00
~~~

Input B:

~~~text
2026-04-01T03:00:00Z
~~~

If the API defines the field as an instant, both inputs represent the same point in time. Tests can check:

- Epoch timestamps match.
- Stored instants match.
- Instant-range filters return identical results.
- No off-by-one-day error occurs due to timezone conversion.
- Local display fields still render in the requested timezone.

If the API defines `delivery_date` as a local calendar date, do not apply this relation without identifying the business timezone.

### 10.5. Additional Boundaries to Cover

- Just before local midnight.
- Exactly at midnight.
- Just after midnight.
- Positive and negative offsets.
- Timestamps with and without milliseconds.
- DST transition dates where applicable.
- Values missing timezone if the contract specifies handling.

## 11. Common Metamorphic Relation Categories

Beyond permutation, extension, and representation changes, the following relation categories are widely used.

### 11.1. Transformation Invariance

Transformation T leaves observed properties unchanged:

\[
F(T(x)) = F(x)
\]

Examples: permuting independent conditions, adding whitespace where normalized, converting timestamps to equivalent offsets, or reordering JSON keys.

### 11.2. Additivity

\[
F(A \cup B) = F(A) + F(B)
\]

Examples: total quantities or total values over disjoint sets when no cross-item rules apply.

### 11.3. Monotonicity

\[
A \subseteq B \Rightarrow F(A) \preceq F(B)
\]

The symbol \(\preceq\) must be defined per output type. For instance, record counts do not decrease when adding matching records; permission sets do not shrink when adding permissions if merge policy is set union.

### 11.4. Symmetry

Renaming or swapping roles changes the output according to the same transformation.

For example, if a system computes distance between two points under a symmetric metric:

\[
distance(a,b) = distance(b,a)
\]

Condition: the metric is defined as symmetric; not all routing or travel-cost functions share this property.

### 11.5. Inverse Relation

If T2 reverses T1, you may expect:

\[
F(T_2(T_1(x))) \equiv F(x)
\]

For example, encrypting and decrypting with the same algorithm and key must restore the original data per contract. For lossy compression, exact inverse relations do not apply.

### 11.6. Decomposition and Composition Relations

Data can be partitioned, processed separately, and combined:

\[
F(A \cup B) = combine(F(A), F(B))
\]

Conditions depend on `combine` properties, partition boundaries, state, and interaction rules. For instance, counts decompose cleanly; global ranking usually cannot simply merge partial results.

### 11.7. Scaling Relation

A transformation changes output by a known multiplier:

\[
F(kx) = kF(x)
\]

Example: linear calculations with no flat fees or thresholds. If flat fees, rounding, caps, or progressive taxes apply, the relation ceases to hold.

## 12. Relation-Breaking Cases and How to Handle Them

### 12.1. Side Effects and Accumulated State

Two runs may not be independent if the first modifies the database, cache, quota, or account state.

For example, creating an order with x and then running with π(x) may create two separate orders and consume inventory. Comparing outputs without resetting or isolating state can yield wrong conclusions.

Mitigations:

- Use independent fixtures or reset state.
- Use transaction rollbacks where appropriate.
- Run against fixed data snapshots.
- Compare necessary side effects as well.
- Document side effects outside the MR's scope.

### 12.2. Nondeterminism

Outputs may depend on time, random seeds, parallel execution order, or external data. Two runs can differ even when the business MR holds.

Mitigations:

- Pin the clock if time is not the tested variable.
- Pin random seeds or stochastic configs where suitable.
- Stub external services.
- Compare via statistical relations or tolerances if requirements permit.
- Separate intentional randomness from sources of noise.

Never widen tolerances merely to hide deviations.

### 12.3. Caching and Asynchronous Indexing

Inserting data into a database may not immediately change search results due to indexing lag. Data-extension MRs must specify:

- Is read-after-write guaranteed?
- Is there an eventual consistency window?
- What condition must be awaited before comparing?
- Does cache invalidation apply?
- Are results pinned to a version or snapshot?

Without clarifying sync state, tests may produce false failures.

### 12.4. Limits and Thresholds

Limits that alter relations include:

- Top-N.
- Max page size.
- Quota.
- Capacity limits.
- Discount thresholds.
- Classification thresholds.
- Rate limits.

Extensions can apply only prior to hitting limits, or post-limit behavior must be modeled separately.

### 12.5. Lossy Transformations

Normalization may be irreversible:

- Lowercasing loses case distinctions.
- Trimming removes meaningful whitespace.
- NFKC may merge compatibility characters.
- Rounding discards fractional digits.
- Timezone conversion can lose original local offset if not stored.

Use such transformations only when the contract explicitly defines equivalence.

## 13. Validating the Metamorphic Relation Itself

An MR itself can be wrong or overly broad. Review an MR just like a test requirement.

### 13.1. Sources for MRs

MRs can derive from:

- Requirements.
- Acceptance criteria.
- API contracts.
- Verified mathematical laws.
- Data invariants.
- Normalization policies.
- Published algorithm properties.
- Business decisions.

Record the source and version. If a relation rests only on tester assumptions, flag it as needing confirmation.

### 13.2. Counterexample Checks for MRs

Before broad adoption, test cases likely to break the relation:

- Empty lists.
- Single elements.
- Duplicate elements.
- Boundary values.
- Negative or null data.
- Special states.
- Threshold-crossing combinations.
- Side effects.
- Meaningful ordering.
- Data mutating between executions.

If a counterexample appears, determine whether:

- The MR is wrong.
- Preconditions are missing.
- The transformation pushed inputs out of domain.
- The wrong output projection is being compared.
- The system violated requirements.

Never silently tweak the MR to exclude a counterexample without understanding the root cause.

### 13.3. Avoiding Circular MRs

If both the transformation and the comparison share the implementation's buggy logic, the test can become self-confirming.

For example, a system normalizes emails wrongly using the same function called by both the generator and the oracle. Both inputs get transformed with the same bug, so the MR still passes.

Best practices:

- Use simple, independent transformations.
- Use sourced reference oracles or normalizers.
- Keep fixed examples to verify the transformer.
- Independently review equivalence conditions.
- Save source input, transformed input, and full outputs.

## 14. Practical Example: Search with Permutation and Extension

Suppose a search API receives a dataset, status filter, and region filter. Assumed requirements specify:

- Status and region filters combine via AND.
- Filter ordering does not impact results.
- The API returns all matching IDs within query scope.
- No top-N or ranking applies.
- The dataset is read from the same snapshot.

### 14.1. Filter Permutation MR

Source input:

~~~json
{
  "filters": [
    {"field": "status", "value": "ACTIVE"},
    {"field": "region", "value": "NORTH"}
  ]
}
~~~

Transformed input:

~~~json
{
  "filters": [
    {"field": "region", "value": "NORTH"},
    {"field": "status", "value": "ACTIVE"}
  ]
}
~~~

Relations:

- Result ID sets must match.
- Total counts must match.
- Order-independent metadata must match.
- Internal logs or traces may show different processing order, yet observable contract behavior must be equivalent.

Preconditions:
- No filter priority rules.
- No duplicate filters with special semantics.
- Same snapshot and access permissions.

### 14.2. Extension MR with Non-Matching Record

Original dataset records:

| ID | Status | Region |
|---|---|---|
| A | ACTIVE | NORTH |
| B | ACTIVE | SOUTH |
| C | ARCHIVED | NORTH |

Query: `status = ACTIVE AND region = NORTH`.

Add record D with `status = ARCHIVED, region = NORTH`. D fails the status filter. Under the stated conditions, the result set must remain unchanged.

### 14.3. Extension MR with Matching Record

Add record E with `status = ACTIVE, region = NORTH`. If ID E is new, not deduplicated, and the API has no caps, the new result set must equal the old set plus E; total count increases by one.

### 14.4. Test Cases

| Test ID | Transformation | Preconditions | Expected Relation |
|---|---|---|---|
| TC-MR-01 | Reverse filter order | Independent filters, same snapshot | ID set and count unchanged |
| TC-MR-02 | Add non-matching record | No ranking/top-N | ID set unchanged |
| TC-MR-03 | Add new matching record | No dedup, no limit | ID set gains one ID, count +1 |
| TC-MR-04 | Add duplicate-ID record | Clear uniqueness/dedup rules | Result matches contract, no guessing |
| TC-MR-05 | Add matching record with top-N active | Ranking present | Do not use count +1 MR; test top-N relation separately |

## 15. Practical Example: Date/Time Representation Changes

Suppose an API accepts `created_at`, and requirements confirm the value represents an instant stored normalized to UTC.

### 15.1. Input Pair

~~~text
Input A: 2026-04-01T10:00:00+07:00
Input B: 2026-04-01T03:00:00Z
~~~

Both representations designate the exact same instant. Tests send both requests in independent fixtures and verify:

- Normalized instants match.
- Instant-range filters yield identical results.
- No off-by-one-day timezone shift occurs.
- Data is persisted per UTC rules.
- Local display fields remain rendered in the requested timezone.

### 15.2. Inapplicable Case

If the API accepts `delivery_date` as a local calendar date, the two timestamps above are not necessarily equivalent. Do not convert to UTC and compare as instants when requirements refer to local dates.

## 16. Metamorphic Test Design Workflow

1. **Select target behavior:** identify functions or rules lacking an easy direct oracle.
2. **Identify sources:** requirements, contracts, invariants, or mathematical rules.
3. **Choose source inputs:** create representative and reproducible data.
4. **Define transformations:** permutation, addition/removal, normalization, representation change, or other transforms.
5. **Write preconditions:** define when the MR holds.
6. **Write output relations:** state fields, sets, order, counts, or tolerances to compare.
7. **Specify exclusions:** limits, duplicates, business order, side effects, timezones, and state.
8. **Generate transformed inputs:** modify only allowed dimensions; hold all other factors fixed.
9. **Isolate state:** use fixtures, snapshots, or resets so earlier runs do not pollute later ones.
10. **Execute both sides:** store outputs, states, and side effects.
11. **Evaluate the MR:** verify the relation across runs, not just each output individually.
12. **Analyze counterexamples:** determine system defects, missing preconditions, or faulty MRs.
13. **Trace:** link MR, test cases, and requirements.
14. **Maintain:** re-evaluate whenever rules, data, or configurations change.

## 17. Practical Templates

### 17.1. Metamorphic Relation Registry Template

| Field | Content |
|---|---|
| MR ID | MR-001 |
| Name | Relation name |
| Requirement ID | REQ-001 |
| Target function | API or feature |
| Input domain | Valid input domain |
| Preconditions | Applicability conditions |
| Transformation | Transformation rule |
| Expected relation | Output relation |
| Comparison rule | Exact / Set / Multiset / Tolerance |
| Excluded cases | Inapplicable cases |
| Side effects | Side effects to inspect |
| Approval | Reviewer and status |

### 17.2. Source–Transformed Test Case Template

| Field | Original Run | Transformed Run |
|---|---|---|
| Test ID | TC-MR-001-A | TC-MR-001-B |
| Input ID | INPUT-001 | INPUT-001-T |
| Transformation | None | Permute items |
| Preconditions | P-01, P-02 | P-01, P-02 |
| Input | Original data | Transformed data |
| Output | Output A | Output B |
| Relation | Outputs must match per MR-001 | Outputs must match per MR-001 |
| Result | Pass / Fail / Not applicable | Pass / Fail / Not applicable |

In test management tools, you can store one parent test case and two child runs so the relation remains explicit.

### 17.3. Applicability Conditions and Exclusions Template

| Condition ID | Condition | Apply MR | Evidence |
|---|---|---|---|
| PRE-01 | No priority ordering | Yes | REQ-ORDER-01 |
| PRE-02 | Same data snapshot | Yes | Test setup |
| PRE-03 | Top-N enabled | Do not apply set-invariance MR | API contract |
| PRE-04 | Data contains duplicates | Define multiset/dedup semantics | Data policy |

### 17.4. Counterexample Analysis Template

| Field | Content |
|---|---|
| Counterexample ID | CE-001 |
| MR ID | MR-001 |
| Original input | Original data |
| Transformed input | Transformed data |
| Original output | Original output |
| Transformed output | Transformed output |
| Failed relation | Violated part of relation |
| Preconditions satisfied? | Yes / No / Unknown |
| Suspected cause | Product defect / MR defect / Setup issue |
| Requirement reference | REQ or Rule ID |
| Reproduction seed | Seed or fixture |
| Resolution | Defect / Update MR / Clarify requirement |

### 17.5. Traceability Template

| Requirement | Metamorphic Relation | Test Cases | Evidence |
|---|---|---|---|
| REQ-SEARCH-01 | MR-SEARCH-01 | TC-MR-01, TC-MR-02 | Output pair and snapshot |
| REQ-PRICE-02 | MR-PRICE-01 | TC-MR-03 | Pre/post totals |
| API-DATE-02 | MR-DATE-01 | TC-MR-04 | Normalized instants |

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming permutation always preserves results | Ignores FIFO, priority, or tie-breakers | Verify order semantics first |
| Assuming adding data always increases outputs | Fails with top-N, median, quotas, and ranking | State relations per function class |
| Treating visually similar forms as equivalent | Breaks on Unicode, timezones, locales, or security | Rely on normalization contracts |
| Omitting preconditions | Applies MR out of scope | Document preconditions and excluded cases |
| Comparing the wrong output type | Set comparison masks duplicates or order bugs | Choose exact, set, multiset, or tolerance properly |
| Ignoring side effects | Outputs match while records get duplicated | Compare states and required side effects |
| Not isolating runs | Prior run pollutes subsequent run | Reset or use independent snapshots |
| Using arbitrary tolerances | Masks genuine discrepancies | Derive tolerances from requirements and precision |
| Sharing buggy implementation logic in transformer | Self-confirming tests | Use independent transformations and review |
| Not saving seeds and input pairs | Hard to reproduce counterexamples | Store original, transformed, seed, and outputs |
| Applying MR to out-of-domain inputs | False test failures | Validate domain and preconditions |
| Lacking negative tests | Misses how forbidden transforms are handled | Separate negative tests per contract |

## 19. Pre-Handover Checklist

- [ ] Target behavior and requirement sources are identified.
- [ ] Every metamorphic relation has an ID and clear description.
- [ ] Source and transformed inputs are persisted.
- [ ] Transformations are defined reproducibly.
- [ ] Preconditions and applicability domains are clearly documented.
- [ ] Output relations identify exact compared fields or properties.
- [ ] Permutation is used only when order is contractually non-semantic.
- [ ] Duplicates are handled via list, set, or multiset matching true semantics.
- [ ] Data extensions specify concrete relations rather than assuming unconditional monotonicity.
- [ ] Top-N, pagination, deduplication, quotas, and thresholds are accounted for.
- [ ] Representation changes have authoritative normalization sources.
- [ ] Timezones, locales, Unicode, and rounding are evaluated where relevant.
- [ ] Side effects, state, and snapshots are controlled.
- [ ] Tolerances are grounded whenever exact comparison is inapplicable.
- [ ] Generators, transformers, and oracles do not circularly validate each other.
- [ ] Tests exist for unsatisfied preconditions when within scope.
- [ ] Counterexamples are stored along with both inputs and both outputs.
- [ ] Test cases trace to MRs and requirements.
- [ ] Relations are re-reviewed whenever requirements or contracts change.

## Conclusion

Metamorphic testing evaluates relationships across outputs of multiple executions when single-input oracles are hard to construct. Permutation, data extension, and representation changes are powerful transformations, yet each yields valid relations only within defined conditions.

To design trustworthy tests, document source inputs, transformations, preconditions, output relations, exclusions, and requirement sources explicitly. Permutation preserves results only when order carries no meaning; extensions are monotonic or additive only without thresholds and interactions breaking the relation; representation changes are equivalent only when contracts define normalization. Comparing the right output types, isolating state between runs, and saving counterexamples turns metamorphic relations into traceable testing evidence.
