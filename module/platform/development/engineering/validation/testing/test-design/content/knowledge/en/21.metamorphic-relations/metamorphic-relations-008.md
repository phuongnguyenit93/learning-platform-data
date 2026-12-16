# Combining Partial Oracles with Metamorphic Relations to Increase Defect Detection

In many problems, testers cannot know the exact complete output for every input. A report may aggregate thousands of records; search results may depend on mutating data; a recommender system may use complex models; or a computation service may rely on rules and reference data costly to recompute manually. Without a full expected result, testing solely via a handful of fixed examples leaves wide blind spots.

Defect-detection capability can be strengthened by combining two verification sources:

- **Partial oracle:** verifies output parts known with certainty, such as structure, mandatory fields, bounds, item counts, or select deterministic values.
- **Metamorphic relation:** verifies relationships that must hold across outputs of multiple executions with coupled inputs.

For example, with a paginated API, we might not know the exact full ordering and contents of every record in a massive dataset beforehand. Still, we know that when holding query and data snapshot constant, changing page size must neither drop nor duplicate records in the combined result. At the same time, every response must have valid schema, items per page must not exceed page size, and total counts must stay consistent.

Combining these two techniques verifies both individual output validity and cross-output consistency. They are especially useful when full oracles are difficult, expensive, or infeasible to construct.

After this lesson, learners can:

- Explain full oracles, partial oracles, and the oracle problem.
- Distinguish output portions verifiable directly from portions needing relational checks.
- Construct metamorphic relations comprising source input, transformation, applicability conditions, and expected output relations.
- Combine partial assertions with cross-run relations.
- Design tests for pagination, filtering, aggregation, normalization, and data processing.
- Identify faulty relations, hidden assumptions, and sources of interference.
- Analyze defects when relations are violated and store reproducible evidence.

## 1. The Oracle Problem in Testing

An oracle is a source or mechanism determining whether an actual result matches the expected result. In conventional test cases, the oracle is usually a concrete expected result derived from requirements.

Example:

```text
Input:  subtotal = 200.000, discount = 20.000
Expected: payable = 180.000
```

Here the expected result is trivial to compute and check directly.

However, some systems make computing complete expected outputs far harder:

- Large-scale aggregation reports involving many transformations and rounding rules.
- Search or recommendation engines where ranking depends on numerous signals.
- Machine learning models or heuristic algorithms.
- Complex data conversion systems with multiple formats and compatibility rules.
- External integration services whose full internal algorithms are opaque to the team.

This is a form of the **oracle problem**: determining the exact right output for every input is hard or costly. That does not mean testing is impossible. We can verify known partial output properties alongside relations that must remain preserved under defined input transformations.

### 1.1. Full Oracles vs. Partial Oracles

| Oracle Type | What It Checks | Example |
|---|---|---|
| Full oracle | Entire output must equal expected result | Total amount for a 3-item cart under simple rules |
| Partial oracle | A known subset of properties or fields must hold | Report has required columns, valid currency code, valid row counts |
| Relational oracle | Two or more runs must satisfy an output relation | Changing page size does not alter combined record set |

Partial oracles and relational oracles can work together. For example, verify each page's schema (partial oracle), then concatenate pages to verify zero missing or duplicate records (metamorphic relation).

### 1.2. Partial Oracles Are Not Arbitrary Weak Assertions

Partial oracles must rest on facts guaranteed by contracts or rules. Examples:

- `status` belongs to the published enum.
- `currency` matches the requested currency code.
- Item count per page does not exceed `pageSize`.
- `totalCount` is non-negative and consistent with the snapshot dataset.
- Required identifier fields are non-empty.

Assertions like "response is not null" work at smoke level, yet are usually too weak as functional partial oracles. Select meaningful, well-grounded properties.

## 2. What Is a Metamorphic Relation?

Metamorphic testing checks how outputs change or stay preserved when inputs are transformed by a known rule.

Rather than needing exact `f(x)`, we know a relationship between `f(x)` and `f(T(x))`, where:

- `x` is the source input.
- `T` is the input transformation.
- `f` is the system or function under test.
- `R` is the expected output relation.

General expression:

\[
R\big(f(x),\ f(T(x))\big) = \text{true}
\]

Relations may require equal outputs, one output being a subset of another, an invariant metric, directional growth/shrinkage, or specific mathematical ties.

### 2.1. Simple Example: Order-Independent Summation

Suppose a function sums a list of numbers:

```text
sum([10, 20, 30]) = 60
sum([30, 10, 20]) = 60
```

We do not need to recalculate expected results for every permutation. When `T` solely permutes element order, the relation is:

```text
sum(x) == sum(permutation(x))
```

Applicability conditions: standard summation, no order-dependent logic, no data changes between runs, and no rounding discrepancies causing differing numeric representations. For floating-point values, define proper tolerances or exact numeric types per contract.

### 2.2. Example: Idempotent Normalization

An identifier normalization function may require:

```text
normalize(normalize(value)) == normalize(value)
```

Once data is normalized once, normalizing a second time must not change it further. This catches bugs like broken repeated trimming, duplicate prefix injection, or unstable casing changes.

Applicability conditions: normalization is defined as canonicalization independent of external state or time.

## 3. Components of a Good Metamorphic Relation

Not every input transformation produces a valid relation. Sufficient conditions must be defined to avoid false positives.

A relation should include:

1. **Source input:** initial data used to run the system.
2. **Preconditions:** data domain, state, and required assumptions.
3. **Input transformation:** how related input is created from source input.
4. **Follow-up input:** transformed data.
5. **Output relation:** condition required across outputs.
6. **Partial oracle:** properties verifiable directly on each individual output.
7. **Evidence and limits:** data, snapshot, tolerance, and controlled factors.

### 3.1. Specification Template

```text
MR ID:
Objective:
Source input:
Preconditions:
Input transformation:
Follow-up input:
Partial oracle per output:
Metamorphic relation across outputs:
Factors held constant:
Expected behavior if relation violated:
Evidence/replay data:
```

### 3.2. Relations Must Originate from Grounded Rules

For example, "adding a filter cannot increase results" holds only when the new filter narrows conditions on identical data, permissions, and snapshots with no other result-altering mechanisms. If the filter acts as OR or alters grouping, subset relations fail.

State assumptions explicitly and cross-check specifications. Never elevate plausible intuition into an oracle without verifying the rule.

## 4. Combining Partial Oracles with Metamorphic Relations

These two techniques reinforce each other in two complementary directions:

- Partial oracles verify each individual run satisfies known constraints.
- Metamorphic relations verify runs stay mutually consistent under transformation rules.

### 4.1. Combined Testing Flow

```mermaid
flowchart TD
    A[Select source input x] --> B[Run system with x]
    B --> C[Partial oracle on output y]
    A --> D[Apply transformation T(x)]
    D --> E[Run system with T(x)]
    E --> F[Partial oracle on output y']
    C --> G[Compare via metamorphic relation R]
    F --> G
    G --> H{All assertions pass?}
    H -->|Yes| I[Record evidence for tested relation]
    H -->|No| J[Analyze failure, save replay, and shrink data]
```

### 4.2. Combined Example

Suppose a reporting API returns many fields and complex calculations. We lack an independent oracle for every metric, yet we know:

- Response must include `reportId`, `currency`, `rows`, and `totalCount`.
- `totalCount` must equal the record count across all fetched pages.
- Every row must carry a unique `recordId`.
- Holding snapshot and query fixed, changing page size does not change the final record set.

Partial oracles validate schema, currency, types, non-empty IDs, and intra-page uniqueness. The metamorphic relation verifies concatenated page ID sets match between page size 10 and page size 25.

Even without knowing the entire exact report contents or order beforehand, we catch dropped records, duplicate records, wrong counts, and inconsistent pagination.

## 5. Detailed Example: Pagination Testing

Pagination is a prime fit because precomputing full expected sets for arbitrary datasets is tedious, yet strong relations link equivalent query parameters.

### 5.1. Conditions and Assumptions

Suppose an API supports:

```text
GET /records?page=1&pageSize=10&sort=id
```

Conditions to preserve:

- Identical filter query and access permissions.
- Identical snapshot or static data while pages are fetched.
- Deterministic sort order with a unique tie-breaker key so records do not drift across pages.
- No hidden limits silently truncating large page sizes.

Without snapshot stability or static data, concatenating pages can legitimately differ. Test dedicated consistency contracts in that case.

### 5.2. Metamorphic Relation

Input transformation: change `pageSize` from 10 to 25 while holding filter, sort, permissions, and snapshot constant.

Output relation:

```text
concat(all pages with pageSize=10).recordIds
    == concat(all pages with pageSize=25).recordIds
```

If sort order is deterministic, compare the ordered ID sequences. If the contract guarantees only the same record set without stable order, compare ID sets and verify uniqueness separately.

### 5.3. Partial Oracle per Page

- `items` is an array.
- `items.length <= pageSize`.
- `totalCount` is a non-negative integer.
- Each item has a non-empty `recordId`.
- `page` and `pageSize` in response match the request or published normalization policy.
- No duplicate IDs within a single page.

### 5.4. Sample Test Cases

| ID | Source Input | Transformation | Partial Oracle | Expected Relation |
|---|---|---|---|---|
| MR-PAGE-01 | `pageSize=10` | `pageSize=25` | Valid schema; item count within bounds; non-empty IDs | Concatenated pages share identical ID sequence if sort is stable |
| MR-PAGE-02 | `pageSize=10` | `pageSize=1` | `totalCount` is non-negative integer | Final ID sets match; no missing or duplicate IDs |
| MR-PAGE-03 | `page=1` | Fetch next pages sequentially | Each page has valid metadata | Pages are ID-disjoint if each record appears once |

### 5.5. Detectable Defects

- Dropping records at page boundaries.
- Repeating a record across consecutive pages.
- Wrong offset or cursor calculation when page size changes.
- `totalCount` inconsistent with returned items.
- Unstable sorting causing records to shift or vanish between pages.

Upon mismatch, store snapshot ID, query, sort key, page size, all page tokens/cursors, and ID lists per page. Saving only page one is usually insufficient to reproduce the bug.

## 6. Subset Narrowing Relation When Adding Filters

A common search relation is that adding an AND filter yields a result set smaller than or equal to the initial set.

Let:

- `Q` be the original query.
- `P` be the additional filter condition.
- `Q'` be `Q AND P`.

When data, permissions, and snapshot stay unchanged, the relation is:

\[
Results(Q') \subseteq Results(Q)
\]

Hence:

\[
|Results(Q')| \leq |Results(Q)|
\]

### 6.1. Example

Original query returns all orders for a customer. Transformed query adds `status = PAID`. New results must be a subset of initial results; every returned order must have `status = PAID`.

Partial oracle:

- Every result contains `orderId`.
- `status` belongs to valid enum.
- Every result in the new query has `status=PAID`.
- `totalCount` is non-negative.

Metamorphic relation:

- Filtered ID set is a subset of the original ID set.
- Filtered result count does not exceed initial count.

### 6.2. Conditions Requiring Caution

This holds only if the added filter genuinely narrows via AND. It fails if:

- The query shifts from AND to OR.
- The two queries run on different snapshots.
- Access permissions change between runs.
- A filter triggers a different search mode or broadens related matches.
- Pagination checks only a single page rather than the full result set.

For paginated outputs, compare full result sets or use matching cursors/snapshots; never infer subset inclusion from page one alone.

## 7. Invariance Under Input Data Permutation

Some operations must be independent of input order. This yields simple, effective metamorphic relations.

Example with a data aggregation API:

- Source input is transaction list `x`.
- Transformation permutes transaction order.
- Relation asserts totals per currency and transaction counts stay unchanged.

```text
aggregate(x).count == aggregate(permutation(x)).count
aggregate(x).totals == aggregate(permutation(x)).totals
```

### 7.1. Partial Oracle

- Response conforms to schema.
- Each currency is a supported code.
- Transaction count is non-negative.
- Totals contain no invalid values like NaN or infinity if prohibited by contract.
- Groups carry unique identifier keys.

### 7.2. Cases to Clarify Upfront

- If input order carries business semantics, do not apply order-invariance relations.
- If outputs use floating-point numbers, addition may not commute strictly due to representation error. Use exact decimals, smallest-unit integers, or confirmed tolerances.
- If transactions have duplicate IDs, clarify whether the system deduplicates or sums every row—never guess.
- If processing uses batching or time windows, permutation may alter batch boundaries or event order.

### 7.3. Sample Test Cases

| ID | Source Input | Transformation | Partial Oracle | Relation |
|---|---|---|---|---|
| MR-AGG-01 | 100 fixed transactions | Permute order | Valid schema, currency, and count | Totals per currency unchanged |
| MR-AGG-02 | Multi-group list | Reverse list | Unique group keys | Group set and per-group values unchanged |
| MR-AGG-03 | Single-element list | Add 0-value item if domain permits | Count increments by one | Total unchanged, count +1 |

MR-AGG-03 holds only if zero-value transactions are permitted and counted. Verify that rule before using it.

## 8. Relations with Duplicate and Replicated Inputs

Replicating inputs creates output relations, yet system semantics must be understood clearly.

For summing a list of numbers, appending element `v` must produce the old sum plus `v`:

\[
sum(x \mathbin{+!!+} [v]) = sum(x) + v
\]

For a transaction-ingestion API, this holds only if each row represents a distinct transaction and the system does not deduplicate by ID. If the API enforces idempotency keys or deduplication, resending the same record may have to keep transaction count unchanged.

Therefore, distinguish:

- Adding a new element with a new identifier.
- Resending the same element with the same identifier.
- Resending the same request with an idempotency key.
- Creating a copy with identical content yet distinct identifier.

Partial oracles verify record counts, IDs, statuses, and totals. Metamorphic relations must follow verified duplicate-handling policies.

## 9. Idempotence and Round-Trip Relations

### 9.1. Idempotence

Operation `g` is idempotent if repeated application leaves results unchanged after the first pass:

\[
g(g(x)) = g(x)
\]

Examples:

- Normalizing an identifier.
- Setting a configuration to a specified state.
- Resending a request with an idempotency key under a payment contract.

Not every operation is idempotent. `incrementCounter()` or `appendRecord()` are typically non-idempotent. Never enforce idempotence unless required by contract.

### 9.2. Round-Trip

For encode/decode pairs, the relation may be:

```text
decode(encode(x)) == x
```

This requires data-domain and encoding preconditions. When conversion performs intentional normalization or lossy projection, the right relation may be:

```text
decode(encode(x)) == canonicalize(x)
```

For dates/times, round-trips may normalize to UTC; compare instants or defined timezone rules rather than necessarily comparing initial raw strings.

### 9.3. Partial Oracles for Round-Trips

Even without comparing the entire object, check:

- Data types and schema stay preserved.
- Identifier fields stay unchanged.
- Required fields are not lost.
- Normalized values match published formatting.
- No out-of-contract fields or characters appear.

Round-trip relations check consistency across two conversions; partial oracles check per-step properties.

## 10. Monotonic and Proportional Transformations

Some features exhibit predictable directional or scaling behavior, yet caution is required around thresholds, rounding, and cap policies.

### 10.1. Monotonic Relations

When increasing one input while holding other conditions fixed, outputs may have to be non-decreasing or non-increasing per rule.

Examples:

- Increasing order quantity must not lower pre-discount subtotal if unit price is fixed with no tiered discounts.
- Increasing requested result limit in an API must not yield returned counts exceeding page size limits.
- Adding an AND filter condition must not widen the result set.

Do not apply monotonicity mechanically when tiered discounts, dynamic pricing, caps, progressive taxes, or threshold policies exist.

### 10.2. Proportional Relations

When a function is linear in a parameter over a defined domain, check proportionality. For instance, storage cost by capacity with a fixed unit rate and no minimum fee:

```text
cost(2 * size) == 2 * cost(size)
```

Conditions: no flat fees, tiered rounding, minimums, or caps. If those exist, adapt the relation or skip this MR.

### 10.3. Tolerances and Arithmetic

For floats, relations may use tolerances:

\[
|y_1 - y_2| \leq \epsilon
\]

`epsilon` must reflect contract-permitted precision rather than arbitrary values chosen to pass tests. For currency, prefer smallest currency units or decimal types matching product rounding rules.

## 11. Metamorphic Relations for Search and Ranking

Search rarely has full oracles because hits depend on indexing, ranking, synonyms, personalization, and mutating data. Partial oracles and MRs can check known properties.

Examples:

- Queries with a category filter must return only items in that category.
- Adding a specific AND condition must narrow or maintain the result set.
- Identical queries on identical snapshots must return identical ID sets if the service commits to determinism.
- Changing page size must neither drop nor duplicate IDs.

Partial oracle:

- Every result has ID, name, and required price fields.
- Price is non-negative if business domain requires.
- Result category matches applied filter.
- Ranking scores lie within published bounds, if exposed.

Do not assert ranking order stays invariant when personalization, A/B experiments, or stochastic ranking exist. Pin user, model version, feature flags, and seeds if supported; otherwise test only stable contract-guaranteed properties.

## 12. Metamorphic Relations for Data Conversion and Normalization

Data import/export pipelines can often be tested via partial oracles plus round-trip, idempotence, or preservation relations.

### 12.1. Text Normalization

Example with trimming leading/trailing whitespace:

```text
trim("  hello  ") == trim("hello")
trim(trim(x)) == trim(x)
```

Partial oracle:

- Output is a string.
- No leading/trailing whitespace remains if required by rule.
- Internal content stays untouched outside policy.
- Empty strings are handled per contract.

For Unicode, specify NFC/NFD forms or equivalence rules. Never assume visually identical strings are treated identically in every domain—especially passwords, signatures, or identifiers.

### 12.2. Format Conversions

For CSV → JSON → CSV, output text need not match byte-for-byte because quotes, field order, or line endings may normalize. A sound relation asserts post-round-trip data is equivalent in fields and values per supported dialect.

Partial oracles verify schema, types, and row counts; MRs verify business values survive the conversion chain.

### 12.3. Images or Multimedia Data

In image processing, dimensions or metadata can be checked partially without an exact reference image. For instance, resizing must yield target width/height; format conversion must not strip orientation metadata if contract mandates keeping it; proportional resizing must preserve aspect ratio within tolerance.

Do not assert "identical output image" if compression or processing is lossy. Pick relations aligned with committed quality targets.

## 13. Combining Multiple Relations and Partial Oracles

One input can participate in multiple relations. Combining them checks multiple angles while avoiding redundant or conflicting assertions.

Example with a paginated reporting API:

1. Every response schema is valid.
2. `items.length` never exceeds page size.
3. IDs within each page are unique.
4. Concatenating all pages on the same snapshot yields a unique ID set.
5. Changing page size does not alter the ID set.
6. Adding an AND filter produces a subset.
7. `totalCount` matches the full record count.

These assertions cover structure, single-response consistency, cross-response consistency, and query-transformation behavior.

### 13.1. Chaining Relations Sequentially

If `T1` and `T2` are well-conditioned transformations, test:

```text
x -> T1(x) -> T2(T1(x))
```

For example, normalize text then encode. However, do not assume `T2`'s relation stays intact if `T1` changes the data domain or semantics. Define composed relations and conditions per step.

### 13.2. Avoiding Circular Oracles

Never compute expected relations by invoking the exact function or module under test. For example, testing `normalize(normalize(x)) == normalize(x)` calls the same function twice and can miss bugs if it consistently outputs a stable yet wrong value.

Combine with independent partial oracles, such as verifying canonical outputs match contract regexes, preserve allowed characters, and pass known-answer fixtures.

## 14. Combined Test Design Process

### Step 1: Identify What Has a Full Oracle

List fields, states, or rules verifiable precisely. Do not fabricate expected results for areas lacking clarity or reliable sources.

### Step 2: Identify What Lacks a Full Oracle

Document why outputs are hard to predict: algorithmic complexity, massive data, external models, dynamic ranking, or unclear rules. Distinguish hard-to-compute expected outputs from missing specs; metamorphic testing does not replace clarifying requirements.

### Step 3: Identify Metamorphic Relations

Pick meaningful transformations: permutation, adding/removing elements, changing page size, adding filters, normalizing, encode/decode, scaling, or repeating idempotent calls.

### Step 4: Define Preconditions

Document what must remain constant: snapshot, permissions, locale, configuration, version, seed, or initial state.

### Step 5: Define Partial Oracles

Select fields and invariants with clear expectations: schema, enums, value ranges, IDs, counts, statuses, and absence of side effects.

### Step 6: Define Output Relations

State equality, subset, invariance, monotonicity, proportionality, round-trip, or idempotence. Clarify comparison by sequence vs. set and any tolerances.

### Step 7: Generate Source and Follow-Up Inputs

Pick representative and boundary data. Use generators for broad sources and variants where suitable; save seeds or concrete data.

### Step 8: Execute Both Runs and Verify

Run the system on source and follow-up inputs under equivalent conditions. Apply partial oracles to each output, then check cross-run relations.

### Step 9: Analyze Violations

If an MR fails, do not immediately blame one run. Inspect input data, conditions, state, snapshots, partial outputs, and sources of variance.

### Step 10: Save Regression Tests and Traceability

Store source input, transformation, follow-up input, outputs, failing assertions, and evidence. When a defect is confirmed, turn it into a stable regression test.

## 15. Combined Partial Oracle + MR Test Case Template

| Field | Example |
|---|---|
| Test ID | MR-PAGE-01 |
| Objective | Verify record set is independent of page size |
| Related requirement | Snapshot-consistent paginated API with stable sort |
| Source input | Query Q, pageSize=10, snapshot S |
| Preconditions | Same permissions, filters, sort, snapshot S; static data |
| Transformation | Change pageSize=10 to 25 |
| Follow-up input | Query Q, pageSize=25, snapshot S |
| Partial oracle | Valid schema; page size within limit; non-empty IDs; non-negative totalCount |
| Metamorphic relation | Concatenated ID sequences across all pages must match between both page sizes |
| Expected result | All partial assertions and relation hold |
| Evidence | Snapshot ID, page tokens, per-page ID lists, responses, and timestamps |
| Failure handling | Save both runs, diff first diverging page, and capture replay |

## 16. Common Pitfalls

**Using MRs without stating preconditions.** Differing snapshots or permissions across runs cause legitimate differences. Control conditions before comparing.

**Picking relations by intuition.** Not every transformation leaves outputs unchanged. Ground relations in contracts and semantics.

**Comparing outputs against each other without checking each output.** Both outputs can fail identically. Independent partial oracles catch shared defects.

**Overly weak partial oracles.** Checking only non-empty responses does not prove data validity. Pick meaningful properties.

**Using SUT logic to compute expected relations.** Creates circular oracles. Write independent rules derived from specs.

**Asserting order when contracts do not guarantee order.** Use sets or multisets when order is meaningless; assert sequences only when stable sorting is committed.

**Ignoring arithmetic and tolerances.** Floats, rounding, and timezones create valid differences. Specify precision and normalize prior to comparing.

**Not saving source and transformed inputs.** When relations fail, both datasets and outputs are needed for reproduction.

**Treating MR failure as root-cause identification.** An MR flags only a broken relation; investigate both runs and assumptions.

**Ignoring randomness or personalization.** Ranking, recommendations, and probabilistic models can be non-deterministic. Use statistical relations or pin environments where possible.

## 17. Metamorphic Relation Evaluation Checklist

Before adding an MR to a test suite, verify:

- Are the goals and limits of existing oracles clearly understood?
- Are partial oracles backed by verified contracts or rules?
- Are source and follow-up inputs reproducible?
- Is the transformation meaningful with clear preconditions?
- Are factors requiring invariance held constant?
- Is the output relation semantically accurate and clearly stated?
- Is comparison by order, set, multiset, or tolerance specified?
- Is each output verified individually by a partial oracle?
- Is the relation independent of the implementation logic under test?
- Are nondeterminism, mutating data, caching, and state considered?
- On failure, are source, transformation, follow-up, and both outputs saved?
- Can failing cases be shrunk and converted into regression tests?

## 18. Knowledge Self-Check

1. How does a full oracle differ from a partial oracle?
2. How do metamorphic relations help when exact complete expected outputs are unknown?
3. Why is changing page size a valid transformation only when holding snapshot, filters, and sorting fixed?
4. When adding an AND filter, why must the result set be a subset of the original results?
5. What does `normalize(normalize(x)) == normalize(x)` test, and what partial oracles prevent a circular oracle?
6. If two outputs violate a metamorphic relation, can we immediately conclude the second output is buggy?
7. When should permutation invariance not be applied to input data?

**Suggested Answers:**

1. A full oracle checks the entire output; a partial oracle checks a known subset of properties or fields.
2. It provides expected relations across multiple runs with linked inputs without requiring exact knowledge of every full output.
3. Because mutating data, permissions, or unstable sorting can legitimately change result sets, in which case differences are not necessarily pagination bugs.
4. Because an extra AND condition retains only items satisfying both old and new criteria, so it cannot introduce items outside the original set.
5. It tests normalization idempotence. Partial oracles can verify canonical format matching, zero lost fields, and fixed fixtures with known reference results.
6. No. The source output could be wrong, the follow-up output could be wrong, or preconditions may have been violated. Check each output via partial oracles and inspect conditions.
7. When ordering carries business meaning, affects priority, event processing, batching, or order-dependent algorithms.

## 19. Key Takeaways for Combining Partial Oracles and Metamorphic Relations

- Partial oracles check properties of a single output known with certainty; metamorphic relations check relationships across multiple outputs.
- An MR needs clear source inputs, preconditions, transformations, follow-up inputs, and output relations.
- Keep snapshots, permissions, configurations, state, and other output-affecting factors fixed.
- Choose relations matching semantics: invariance, subset, monotonicity, proportionality, idempotence, or round-trip.
- Validate each output individually to avoid both runs failing identically while satisfying the relation.
- Never use SUT logic as an independent oracle; supplement with fixtures and grounded partial assertions.
- Specify sequence vs. set comparisons, precision, and non-deterministic behavior.
- When an MR fails, save both runs, verify preconditions, and shrink cases before concluding root causes.
- Turn verified relations and bugs into repeatable tests with expected results and traceability.
