# Building Properties and Generators for Collections or Transformations

Testing a collection or a data transformation often becomes difficult when the input space is large and expected outputs are hard to enumerate. A sorting function can receive lists of any length, duplicate elements, boundary values, and arbitrary orders. A transformer can receive multiple equivalent representations, data with missing fields, or nested structures. Writing individual manual examples tests important cases, yet struggles to uncover edge-case input combinations.

Property-based testing (PBT) addresses this by specifying properties that must hold across many automatically generated inputs. Generators construct data within a defined domain; properties express invariants or output relationships; the framework executes many cases and searches for inputs that violate a property. When a failure occurs, shrinking simplifies the input into an understandable counterexample that can become a regression test.

This lesson guides building properties and generators for collections or transformations. The focus is on defining data domains, constraining generators, distributing cases, writing properties with clear oracles, testing collection structures, verifying transformations, and managing counterexamples. This approach pairs with equivalence partitioning, boundary value analysis, model-based testing, and requirement traceability so automated data generation yields meaningful evidence.

## 1. When Should You Use Property-Based Testing?

PBT verifies a general property across many inputs rather than comparing a few fixed inputs against pre-written outputs.

For example, for a function that removes duplicate elements from a list:

- The result contains no duplicates under the chosen equality rule.
- Every value appearing in the result existed in the input.
- Each valid value in the input is retained per policy.
- Calling the function twice does not change the result if the transformation is defined as idempotent.

Example-based tests might check a specific list like [3, 1, 3, 2]. PBT can generate empty lists, single-element lists, many duplicates, negative numbers, Unicode strings, or long lists to test those same properties.

### 1.1. Suitable Problems

PBT is particularly useful when:

- The input domain is large or practically infinite.
- Correctness rules can be expressed as invariants.
- There are many data structures and value combinations.
- Expected output is hard to hardcode, yet verifiable relationships exist.
- You want to discover counterexamples beyond those the test author imagined.
- Failing inputs can be shrunk to small cases.

Suitable examples:

- Sorting, filtering, mapping, merging, and deduplicating collections.
- Converting between JSON, DTOs, domain objects, and database records.
- Normalizing strings, dates, or identifiers.
- Pagination, grouping, aggregation, and classification.
- Parsers and serializers.
- Algorithms over trees, graphs, or nested structures.
- Computations with count, order, or data-conservation invariants.

### 1.2. When Are Example-Based Tests Still Needed?

PBT does not completely replace example-based testing. Example tests remain valuable when:

- An acceptance criterion specifies an exact concrete output.
- A known bug must be preserved as a regression test.
- A specific error code or message must be verified.
- An approved boundary value must be tested explicitly.
- Sample data helps readers understand a business rule.
- A generator struggles to produce a rare yet critical state.

A strong combination keeps key example tests and uses PBT to broaden input coverage within the same domain.

### 1.3. Properties Must Derive from Contracts

Do not invent a property merely because it looks mathematically elegant. Properties must match requirements, data models, or contracts.

For example, a deduplication function may keep the first occurrence, keep the last occurrence, or make no ordering guarantee. Any ordering property must follow the contract. If the API does not guarantee order, tests must not enforce a specific output order.

## 2. Defining the Data Domain Before Writing Generators

A generator produces inputs. PBT quality depends on generators creating valid domain data with enough diversity to exercise the rules under test.

Before writing a generator, define:

- Collection type: list, array, set, map, queue, tree, or graph.
- Element types.
- Value domain of each field.
- Relationships among elements.
- Size and structural constraints.
- Valid, invalid, and boundary values.
- Equality, ordering, and identity semantics.
- Null, missing, and duplicate rules.
- Maximum size permitted in tests.
- Invariants that must hold before and after transformation.

### 2.1. Collection Data Domain

For example, an Enrollment collection might contain:

- learnerId: learner identifier.
- courseId: course identifier.
- status: pending, active, cancelled, or completed.
- createdAt: creation timestamp.
- score: optional score.
- metadata: additional details.

Constraints might include:

- Every enrollment has valid learnerId and courseId.
- A learner has at most one active enrollment per course.
- Score is present only when status allows it.
- createdAt lies within an accepted time window.
- status belongs to the defined enum.

If a generator creates data violating constraints assumed by a valid-domain property, the test fails due to out-of-domain input. Separate valid generators from generators intentionally producing invalid data to test validation.

### 2.2. Valid and Invalid Domains

You can maintain two separate generators:

- validEnrollmentGenerator: always produces valid enrollments per the model.
- rawEnrollmentGenerator: can generate missing fields, unknown enums, boundary values, or broken relationships.

Avoid using an unconstrained generator followed by heavy post-generation filtering. That approach can discard most samples and leave far fewer actual test runs than expected.

### 2.3. Cross-Field Constraints

An object can have dependent conditions:

- status = completed requires completedAt to have a value.
- status = pending has no completedAt.
- score falls within 0 to 100 when present.
- currency determines amount precision.
- parentId must point to an existing node if required by the model.

Generators should build objects respecting those dependencies, or generate base data first and derive dependent fields. Avoid generating fields independently if doing so frequently creates impossible objects.

### 2.4. Defining Equality and Ordering

Collections can compare elements by:

- Full object value.
- An identifying key.
- Selected fields.
- Case-sensitive or case-insensitive comparison.
- Custom comparator.
- In-memory object identity.

For example, do two enrollments with the same learnerId and courseId but different createdAt count as duplicates? Generators and properties must use the exact equality semantics promised by the product.

## 3. Designing Intentional Generators

Good generators create diverse yet meaningful inputs. A generator sampling uniformly over a broad range may rarely produce needed shapes like empty lists, duplicates, boundaries, or skewed distributions.

### 3.1. Generators for Primitives

Start with generators for:

- Integers and decimals.
- Booleans.
- Strings.
- Enums.
- Dates, times, and instants.
- Optional/null values.
- IDs or keys.
- Byte arrays.

Specify valid ranges and invalid input generation clearly. For instance, scoreGenerator can produce scores from 0 to 100; invalidScoreGenerator can produce negative numbers, values above 100, strings, or null if disallowed by schema.

### 3.2. Generators for Collections

A list generator should control:

- Length.
- Element values.
- Duplicate rate.
- Special-element rate.
- Ordering.
- Distribution patterns.

Useful size classes:

| Group | Example Length | Purpose |
|---|---:|---|
| Empty | 0 | Test empty collections |
| Singleton | 1 | Test single element |
| Small | 2–5 | Easy to shrink and test interactions |
| Medium | 6–50 | Test multiple elements |
| Large | Per test limit | Test large-size handling |

Not every test needs huge lists. Large sizes increase runtime and shrinking overhead. Use weighted distributions so small and boundary sizes appear frequently while still including a share of large inputs.

### 3.3. Generating Duplicates Intentionally

Sampling randomly over a wide domain makes collisions rare. To test deduplication or grouping, generators should include strategies:

- Generate completely independent elements.
- Pick a small base pool and sample repeatedly.
- Create groups sharing keys with differing payloads.
- Create collections where all elements are identical.
- Create collections with strictly unique items.

This prevents tests from relying on lucky random duplicate collisions.

### 3.4. Generating Structured Orders

For sorting or merging algorithms, include shapes:

- Already ascending.
- Already descending.
- Nearly sorted.
- Random order.
- Many elements sharing the same key.
- Alternating low and high values.

A generator can pick a structural shape first and then populate appropriate values. This covers scenarios pure random shuffling may hit too infrequently.

### 3.5. Generating Unicode and Special Strings

For string transformations, generators should consider:

- Empty strings.
- Leading/trailing whitespace.
- Different whitespace characters.
- ASCII characters.
- Accented characters.
- Emoji.
- Combining marks.
- RTL characters.
- Control characters when permitted for testing.
- Long strings and near-limit strings.

If limits are measured by bytes, code points, or grapheme clusters, generators must produce strings distinguishing those counting methods.

## 4. Controlling Generator Distribution and Representativeness

A generator can stay inside the valid domain yet remain skewed. If 99% of samples are medium-length lists, empty or singleton cases may rarely execute.

### 4.1. Weighted Distributions

Partition the generator into shapes and select with weights:

~~~text
collectionGenerator:
    choose weighted:
        15% empty
        20% singleton
        35% small collection
        20% medium collection
        10% large collection
~~~

These percentages are illustrative. Actual weights should reflect risk, product domain, and runtime budgets.

### 4.2. Input Coverage Classification

Beyond iteration counts, the framework or test harness can tag which input classes occurred:

- Empty.
- Singleton.
- Contains duplicates.
- All elements equal.
- Contains null.
- Contains boundary value.
- Already sorted.
- Reverse sorted.
- Contains unknown enum.
- Maximum size.

This shows whether the generator actually produced the target categories.

### 4.3. Avoid Generating Excessive Out-of-Scope Invalid Inputs

If a property tests sorting over valid integer lists, the generator should not continually emit nulls or malformed objects. Conversely, if testing a parser, invalid inputs may be the focus.

Each property needs a clear input domain. If multiple domains must be tested, write separate generators and properties so results stay interpretable.

### 4.4. Use Assumptions Sparingly

Some frameworks provide assumptions or filters to discard inputs violating a predicate. Heavy filtering causes the framework to generate and discard many samples, falling short of target sample counts.

Prefer generators that construct constraint-satisfying data directly. Reserve assumptions for conditions hard to construct upfront and monitor rejection rates.

## 5. Writing Verifiable Properties

A property is a proposition true for all inputs in the defined domain. Properties need strong oracles capable of detecting bugs rather than mirroring implementation logic.

### 5.1. Common Property Patterns

- Invariant: a condition that always holds.
- Preservation: attributes or data are conserved.
- Idempotence: applying multiple times matches applying once.
- Round-trip: encoding then decoding preserves information per contract.
- Monotonicity: moving input in one direction never reverses output direction.
- Ordering: output satisfies ordering rules.
- Uniqueness: keys or elements do not duplicate.
- Conservation: sums or counts are preserved.
- Metamorphic relation: outputs for related inputs obey a known relationship.

### 5.2. Properties Should Not Just Re-Call Implementation

Example with no value:

~~~text
property:
    assert transform(input) == transform(input)
~~~

This almost always holds and barely tests behavior.

Strong oracles can rely on:

- Independent invariants.
- Simple reference implementations.
- Mathematical models.
- Approved contracts.
- Outcomes of inverse transformations.
- Input–output relationships.

### 5.3. Avoid Overly Weak Properties

For a sort function, asserting only that output length equals input length is insufficient. A buggy function could repeat one element multiple times and preserve length.

Combine multiple properties:

- Output is non-decreasing under comparator.
- Output is a permutation of input.
- Element count is conserved.
- Frequency of each value is conserved.
- If stable sort is promised, relative order of equal-key elements is preserved.

### 5.4. Conditional Properties

Some properties hold only when inputs satisfy preconditions.

For instance, reverse(reverse(xs)) = xs holds for ordered lists where reverse flips element order. For unordered sets, this property makes no sense.

Document preconditions in the property or use generators matching the collection type. Never apply a property to a type lacking the corresponding semantics.

## 6. Properties for Collections: List, Array, Set, and Map

Each collection type has distinct semantics. Properties must match the data type.

### 6.1. Lists and Arrays

Lists are generally ordered and may hold duplicates.

Checkable properties:

- Length is non-negative.
- Valid indices retrieve corresponding elements.
- Slices remain within bounds.
- Concatenation preserves order of both lists.
- Reversing twice restores the original list.
- Mapping preserves element count when not filtering.
- Filtering retains only predicate-matching elements.
- Sorting preserves the element multiset.

Example for concatenation:

~~~text
concat(xs, ys):
    length(concat(xs, ys)) = length(xs) + length(ys)
    prefix(concat(xs, ys), length(xs)) = xs
    suffix(concat(xs, ys), length(ys)) = ys
~~~

### 6.2. Sets

Sets normally disallow duplicates and do not guarantee order unless a specific type specifies ordering.

Properties:

- Adding an existing element does not increase cardinality.
- Union is commutative: A ∪ B = B ∪ A.
- Union is associative: (A ∪ B) ∪ C = A ∪ (B ∪ C).
- Intersection of A and B is a subset of both A and B.
- Difference A-B contains no elements from B.
- Converting a list to a set removes duplicates under equality semantics.

Never compare iteration order when the collection does not guarantee ordering.

### 6.3. Maps or Dictionaries

Maps associate keys with values. Properties must account for duplicate-key semantics:

- Inserting a new key increases entry count.
- Updating an existing key changes the value per contract.
- Looking up a newly written key returns its value.
- Deleting a key causes lookup to miss.
- Keys in a map are unique under equality semantics.
- Serialization/deserialization preserves mappings.
- Iteration order is checked only if the map guarantees ordering.

Map generators should produce both unique keys and input pairs with colliding keys if testing overwrite or rejection policies.

### 6.4. Queues and Deques

Queues follow a processing order policy, typically FIFO. Properties can check:

- Push then pop returns elements in expected order.
- Element count increments/decrements accurately.
- Empty queue reports empty state per contract.
- Capacity holds for bounded queues.
- Deques support both ends per defined semantics.

If queues involve concurrency or delivery semantics, add properties for ordering, duplicates, and acknowledgements.

## 7. Properties for Collection Transformations

Transformations take a collection and produce another collection or derived result. Check content, order, counts, and side effects.

### 7.1. Map

For a one-to-one map where f returns one output per input:

- Output length equals input length.
- The i-th output element equals f(input[i]).
- Element order is preserved.
- Input is not mutated if the API promises a pure transformation.

Do not enforce length preservation if map can drop elements or return nested collections under another contract.

### 7.2. Filter

For filtering by predicate p:

- Every output element satisfies p.
- Every matching input element is kept with its multiplicity.
- Relative order is preserved if filter is stable.
- Output is no longer than input.
- Filtering with an always-true predicate returns input contents.
- Filtering with an always-false predicate returns an empty collection.

Check duplicates: if input contains a value three times and the predicate is true, the output list usually retains all three occurrences.

### 7.3. Sort

For sorting with a comparator:

- Output is ordered per comparator.
- Output is a permutation of input.
- Multiplicity is preserved.
- Sorting twice does not change the result if the comparator is deterministic and total per contract.
- Stable ordering holds if stability is promised.

An inconsistent comparator can prevent deterministic sorting. Comparator or data generators should satisfy required ordering axioms, or separate tests should verify invalid-comparator handling.

### 7.4. Deduplicate

For deduplication:

- Output has no duplicates under defined equality.
- Every representative in output originates from input.
- Output value set equals input value set if the function only removes duplicates.
- Output cardinality is at most input cardinality.
- Applying again does not change output if idempotent.
- Keeps first or last occurrence if promised by contract.

Ordering properties should be written separately rather than inferred from uniqueness.

### 7.5. Group By

For grouping by key:

- Every input item appears in exactly one group if grouping does not filter.
- Each group's key matches the key function of its elements.
- Sum of group sizes equals input length.
- No elements are dropped or duplicated.
- Order within each group is preserved if required by contract.

If the key function returns null or complex keys, clarify null grouping and key equality.

### 7.6. Flatten

For flattening nested lists:

- Element order matches traversal order.
- Total output element count equals sum of sub-list lengths.
- Element values are unchanged.
- Flattening an already flat list preserves content if semantics specify so.

If bounded depth is supported, generators should construct depths just below, at, and above the limit.

### 7.7. Reduce or Aggregate

For aggregation, properties depend on the operation:

- Total count of processed items.
- Sum of money or scores following rounding rules.
- Result on empty collection matches specified identity value or error.
- Associativity applies only if the operation is truly associative within the domain and precision.
- Order can matter for non-commutative operations.

Never assume floating-point addition is strictly associative due to rounding error. For money, use decimals or minor units per contract.

## 8. Properties for Data Transformations

Transformations convert one representation to another: object to JSON, API data to domain model, CSV to records, or old schema to new schema.

### 8.1. Round-Trip Property

For encode and decode:

~~~text
decode(encode(x)) = x
~~~

This holds when encoding is lossless and equality is defined appropriately.

If a serializer omits default fields, normalizes timezones, or drops map key order, exact raw object comparison may be too strict. Compare the semantics guaranteed by the contract.

### 8.2. Canonicalization

A canonicalize function can have an idempotence property:

~~~text
canonicalize(canonicalize(x)) = canonicalize(x)
~~~

Examples:

- Whitespace normalization.
- Code format normalization.
- Sorting keys in a canonical representation.
- Unicode normalization to the chosen form.

Define the exact canonical form. Never strip or alter meaningful characters solely to make a property pass.

### 8.3. Schema Migration

For migrating from schema V1 to V2, properties can include:

- Preserved fields keep their semantics.
- Transformed values follow defined mappings.
- Defaults apply only when fields are missing per policy.
- Invalid data is rejected or quarantined.
- Re-running migration does not duplicate records if designed to be idempotent.
- Total record count is conserved if migration does not filter or merge.

If migration intentionally drops or merges records, properties must describe the actual transformation rather than demanding equal counts.

### 8.4. Date and Time Conversions

Properties to consider:

- Instants are preserved across encode/decode.
- Offsets or timezones are preserved if required by contract.
- Date-only values do not shift calendar days due to timezones.
- Any precision loss stays within allowed bounds.
- Ambiguous or nonexistent DST local times follow policy.

Never compare local date-time and instant as the same data type.

### 8.5. Currency and Decimal Conversions

Properties can verify:

- Values do not overflow.
- Precision and scale are preserved or rounded per policy.
- Currency codes are preserved.
- Ledger totals match after conversion.
- Major/minor units are never confused.
- Round-trips create no discrepancy beyond allowed tolerance.

Avoid arbitrary approximate comparisons. Any allowed error must come from the arithmetic contract.

## 9. Building Generators for Complex Structures

Real collections often contain nested objects, parent–child relationships, or cross-element invariants. Generators must create both structure and relationships.

### 9.1. Generators for Nested Objects

A generator can compose child generators:

~~~text
enrollmentGenerator:
    learner = learnerGenerator()
    course = courseGenerator()
    status = statusGenerator()
    createdAt = instantGenerator()
    return Enrollment(learner, course, status, createdAt)
~~~

If constraints like status = completed require completedAt, the generator must construct fields consistently per status or use a builder enforcing invariants.

### 9.2. Generators for Trees

For trees:

- Has a root node or empty tree if allowed by contract.
- Child nodes belong to the right parent.
- No cycles if the structure is a tree.
- Each node stays within maximum child count.
- Depth stays within limits.
- IDs are unique if required.

Recursive generators must bound depth and size to prevent stack overflows or oversized inputs. Shrinkers should be able to prune subtrees while keeping the tree valid.

### 9.3. Generators for Graphs

For graphs:

- Nodes and edges are defined.
- Edges point only to existing nodes.
- Are self-loops permitted?
- Are duplicate edges permitted?
- Is the graph directed or undirected?
- Is connectedness or acyclicity required?

Do not generate arbitrary graphs if properties assume a connected graph or DAG. Build specialized generators per graph class so test domains stay explicit.

### 9.4. Generators for Relational Data

Example order collection:

- Each line item references an existing product.
- Positive quantities.
- Unit prices match currency.
- Totals compute from line items per rounding policy.
- Order status constrains valid payment status.

You can generate a product catalog first, then generate orders referencing it. This avoids generating dangling IDs without matching records.

## 10. Shrinking and Minimal Counterexamples

When a property fails, frameworks typically try to find a smaller input that still violates the property. This process is called shrinking.

### 10.1. Why Is Shrinking Needed?

A 200-element input is hard to read. Shrunk to 2 elements, the bug becomes obvious:

~~~text
Input: [A, B]
Expected order: [A, B]
Actual order:   [B, A]
~~~

A large object can be stripped down to the exact field causing divergence. Small counterexamples help:

- Understand root cause.
- Pinpoint trigger conditions.
- Create regression tests.
- Communicate with developers.
- Avoid depending on large random blobs.

### 10.2. Structural Shrinking

For lists:

- Reduce element count.
- Drop slices.
- Shrink values toward 0 or simple defaults.
- Shorten strings.
- Drop optional fields.

For trees:

- Drop subtrees.
- Reduce node counts.
- Reduce depth.
- Simplify node values.

For objects:

- Remove unnecessary fields.
- Replace values with defaults.
- Shrink nested collections.
- Preserve required relationships.

### 10.3. Shrinking Must Preserve Required Preconditions

If the initial input is a connected graph, shrinking by dropping edges can disconnect the graph. If a property applies only to trees, shrinking must continue producing valid trees.

Options:

- Use custom shrinkers preserving invariants.
- Generate data from a structure the shrinker understands.
- Shrink only fields that do not break preconditions.
- Record clearly if the minimal counterexample falls outside the valid domain.

### 10.4. Counterexamples After Shrinking

Save both the original input and the shrunk input. Occasionally a shrinker discovers another failing input that violates the same property for a different reason than the original run. Keep the seed and trace to replay the failure.

## 11. Designing Properties for Collection Edge Cases

Generators should proactively construct shapes that commonly trigger bugs.

### 11.1. Empty Collections

Verify:

- Does the function return a valid result?
- Does accessing first/last elements crash?
- Does aggregation return an identity value or an error?
- Do filter/map/sort preserve an empty collection?
- Does serialization encode an empty collection into the expected representation?

Never assume null equals an empty collection. They are typically two distinct data classes.

### 11.2. Singletons

A single element helps test:

- Index 0 handling.
- Reversing leaves content unchanged.
- Sorting leaves elements unchanged.
- Deduplicating retains exactly one element.
- Reducing returns the element or identity per contract.

### 11.3. All Elements Identical

This shape is critical for deduplication, counting, grouping, and sort stability.

Properties can check:

- Deduplicating produces exactly one representative if equality treats them as equal.
- Count matches initial element count.
- Grouping produces one group if keys match.
- Sorting preserves multiplicity.

### 11.4. All Elements Distinct

Verify:

- Deduplication does not drop distinct items.
- Map preserves count.
- Sort keeps all elements.
- Set cardinality equals list length when equality has no collisions.

### 11.5. Null or Missing Elements

If the type allows nulls, determine:

- Are nulls kept, stripped, or rejected?
- Do nulls sort first or last?
- Are nulls grouped into one bucket or rejected?
- Does map skip nulls?
- Does serialization distinguish null from absent?

If the type forbids nulls, valid generators must not emit nulls; invalid generators should test validation separately.

### 11.6. Near-Limit Sizes

For a collection capped at N elements:

- N-1.
- N.
- N+1.
- Size 0.
- Size 1.
- Large size within resource budgets.

Properties should check both outcomes and limit-exceeded handling: reject, truncate, paginate, or stream per contract.

## 12. Metamorphic Properties for Collections and Transformations

Metamorphic relations test relationships across multiple calls without needing known exact outputs for every input.

### 12.1. Reversing Twice

For ordered lists:

~~~text
reverse(reverse(xs)) = xs
~~~

This checks that order and multiplicity are restored.

### 12.2. Sorting Twice

With a deterministic comparator and identical configuration:

~~~text
sort(sort(xs)) = sort(xs)
~~~

This verifies sort idempotence. Use suitable equality; if sort is unstable and the comparator treats multiple items as equal, their relative order may not be guaranteed.

### 12.3. Consecutive Filtering

For predicate p:

~~~text
filter(p, filter(p, xs)) = filter(p, xs)
~~~

This holds if filter is pure and the predicate does not depend on external state.

For two predicates p and q, consecutive filtering matches filtering by the AND condition when predicate semantics and evaluation have no side effects.

### 12.4. Map Identity

~~~text
map(identity, xs) = xs
~~~

Holds only when map preserves order, multiplicity, and applies no extra conversions.

### 12.5. Map Composition

For pure functions f and g:

~~~text
map(g, map(f, xs)) = map(g after f, xs)
~~~

Properties can check composition. Ensure both evaluation paths share identical error, null, and side-effect semantics.

### 12.6. Partition and Recombine

If partition(p, xs) returns two collections holding elements matching and not matching p:

- Every input element appears in exactly one output with preserved multiplicity.
- The two groups are disjoint per predicate.
- Concatenating both groups may not preserve global order; if order must be kept, the contract must specify how to recombine.

### 12.7. Choosing Valid Metamorphic Relations

Do not apply properties such as commutativity to all aggregations. String concatenation is not commutative; subtraction is not associative; floating-point addition suffers order-dependent rounding drift. Relations must match actual mathematical and implementation semantics.

## 13. Properties for Data Conservation

Many transformations must guarantee no unintended data loss, addition, or corruption.

### 13.1. Multiset Preservation

For sorting or permutation, output must preserve element frequencies from input. Set comparison is insufficient because sets ignore duplicates.

For example, input [A, A, B] and output [A, B, B] have the same set {A, B} yet different multiplicities. Properties must use multisets/count maps or equivalent checks.

### 13.2. Count Conservation

For non-filtering groupBy:

~~~text
sum(length(group) for group in groupBy(key, xs)) = length(xs)
~~~

For one-to-one map:

~~~text
length(map(f, xs)) = length(xs)
~~~

For filter:

~~~text
length(filter(p, xs)) <= length(xs)
~~~

Clarify whether the transformation is permitted to drop or duplicate items.

### 13.3. Key Preservation

When transforming records:

- IDs must be preserved.
- Tenant or owner must not change.
- Foreign keys still point to valid records.
- Fields outside transformation scope are not lost.
- Derived fields are recomputed accurately per rule.

A property checking only total record count fails to catch swapped IDs or misassigned owners.

### 13.4. Business Invariants

Example enrollment collection:

- No two active enrollments share the same learnerId and courseId.
- Completed enrollments have completedAt.
- Cancelled enrollments do not consume capacity if ruled so.
- Total active enrollments never exceed capacity.
- Each enrollment belongs to an existing learner and course.

Valid generators must produce inputs satisfying initial invariants. Transformations must preserve invariants if required by contract.

## 14. Properties for Data Normalization and Cleansing

Normalization functions typically need idempotence, preservation, and consistency properties.

### 14.1. String Normalization

Properties can include:

- Result has no leading/trailing whitespace if ruled so.
- Normalizing twice does not alter the result.
- Allowed characters are not stripped.
- Equivalent Unicode forms follow the chosen normalization form.
- Empty and whitespace-only strings follow contract handling.

Do not enforce lowercase output if the system normalizes only certain fields or preserves original case for display.

### 14.2. Identifier Normalization

For example, course codes might strip hyphens and convert to lowercase. Properties should clarify:

- Which characters are allowed?
- Is whitespace trimmed?
- Is Unicode normalized?
- Can two distinct codes map to the same canonical key?
- Are collisions detected?

Generators should produce distinct inputs that canonicalize to the same key to test collision and uniqueness handling.

### 14.3. Object Normalization

An object normalizer might:

- Sort keys.
- Drop default fields.
- Coerce numeric types.
- Normalize timestamps.
- Merge alias fields.

Properties must check which fields are retained, which are transformed, and which are dropped per schema. Avoid comparing only against an opaque snapshot that fails to explain semantics.

## 15. Properties for Serialization and Deserialization

Serialization is commonly tested via round-trip, schema validity, and preservation.

### 15.1. Object Round-Trip

~~~text
decode(encode(x)) ≈ x
~~~

The equivalence symbol indicates contract semantics rather than strict byte equality. For instance, map key order may change while key–value mappings remain equivalent.

### 15.2. Canonical Serialization

When systems sign or hash serialized representations, canonicalization matters:

- Field or key order.
- UTF-8 encoding.
- Number formatting.
- Null versus absent.
- Escape sequences.
- Whitespace.
- Unicode normalization.

Properties can check that identical objects yield identical canonical bytes. If map order is unspecified yet canonical serialization must be deterministic, generators should construct maps with different insertion orders to verify canonicalization.

### 15.3. Unknown Fields and Versioning

For schema evolution:

- Newer readers handle older fields.
- Older readers handle unknown fields per contract.
- Defaults apply properly when fields are absent.
- Null is not confused with absent.
- Unknown enum values are rejected, preserved, or mapped to fallback per policy.

Generators can produce payloads with extra fields, missing fields, or unknown enums. Separate properties for valid schemas from compatibility behavior.

## 16. Properties for Error-Prone Transformations

Transformations do not always succeed. Verify errors and side effects.

### 16.1. Atomicity

If a transformation fails midway, outputs must not be left in a partial state if contract requires atomicity.

Example importing 100 records:

- In all-or-nothing mode, one failing record must roll back the entire batch.
- In partial-success mode, each record gets an outcome and reports accurately reflect success/failure counts.

Properties must match the exact mode.

### 16.2. Error Mapping

For invalid inputs:

- Errors carry codes or structures per contract.
- No stack traces or secrets are leaked.
- No partial data persisted outside policy.
- Failing inputs are identified clearly enough to fix.
- One failing item does not corrupt other items when independent processing is promised.

### 16.3. Batch Transformations

For batches:

- Total inputs equal successes plus failures unless other filtering applies.
- Each input has a corresponding outcome.
- No duplicate outputs outside policy.
- Output order is preserved if required by contract.
- Retrying a batch does not repeat side effects.
- One bad record does not halt the batch if policy allows continuing.

## 17. Properties for Ordered Transformations and Stability

Some transformations depend on input order. Clarify when order is data and when it is merely presentation.

### 17.1. Stable Transformations

If an API guarantees order preservation:

- Map preserves input order.
- Filter preserves relative order of kept items.
- Stable sort preserves relative order of items equal under comparator.
- Grouping preserves item order inside each group if specified by contract.

Generators should create multiple items sharing keys but having distinct IDs to catch order inversions.

### 17.2. Unordered Transformations

If output is an unordered set or map:

- Compare by membership or key–value mapping.
- Do not sort output in tests if sorting hides duplicate or multiplicity bugs.
- Use multisets when duplicates matter.
- Check order separately only when guaranteed by contract.

### 17.3. Determinism

For deterministic transformations, identical inputs and configurations must yield identical output semantics.

If outputs contain timestamps, random IDs, or varying metadata, separate non-deterministic fields and assert the remainder. Do not skip asserting the whole output simply because one field varies.

## 18. Pseudocode for Generators and Properties

The following examples show general test structure; actual syntax varies by framework.

### 18.1. Integer List Generator with Duplicates

~~~text
integerListGenerator:
    choose length from 0..100
    choose values from -1000..1000
    sometimes:
        choose a small pool of 1..4 values
        build list by sampling repeatedly from that pool
    return list
~~~

The generator produces both unique lists and duplicate-heavy lists. It can be split into two generators for tighter distribution control.

### 18.2. Sort Property

~~~text
property sort_preserves_elements(xs):
    result = sort(xs)

    assert is_sorted(result)
    assert multiset(result) == multiset(xs)
    assert sort(result) == result
~~~

is_sorted and multiset should be independent oracles, never calling the production sort implementation. If comparators have ties, stability properties need secondary IDs to verify relative order.

### 18.3. Filter Property

~~~text
property filter_keeps_exactly_matching_items(xs, predicate):
    result = filter(predicate, xs)

    assert every(item in result, predicate(item))
    assert multiset(result) ==
           multiset(items in xs where predicate(item))
~~~

If filter guarantees stability, add an assertion on relative order.

### 18.4. Round-Trip Property

~~~text
property serialization_round_trip(value):
    encoded = encode(value)
    decoded = decode(encoded)

    assert semantically_equal(decoded, value)
~~~

Generators must emit only values within supported schemas. A separate property can generate invalid payloads to test error handling.

### 18.5. Normalization Property

~~~text
property normalization_is_idempotent(value):
    once = normalize(value)
    twice = normalize(once)

    assert twice == once
~~~

If normalize generates fresh timestamps or metadata each run, clarify whether they belong to semantics or must be excluded from comparison.

## 19. Organizing Properties into Traceable Groups

Each property should have an ID and link to its source requirement or invariant. Avoid generic names like property_1.

### 19.1. Property Register

| Field | Example |
|---|---|
| Property ID | PROP-SORT-ORDER-01 |
| Requirement ID | REQ-COLLECTION-SORT-01 |
| Subject | List of Enrollment |
| Generator | enrollmentListGenerator |
| Precondition | Every item has a valid sort key |
| Property | Output is non-decreasing per comparator |
| Oracle | Independent ordering predicate |
| Shrinker | List shrinker preserving item schema |
| Coverage | Empty, singleton, duplicate key, large |
| Evidence | Seed, input, output, run ID |
| Regression | Test case created from counterexample |

### 19.2. One Requirement Can Have Multiple Properties

For example, the requirement "filter enrollments by status" can yield:

- Property that every output has the selected status.
- Property that every matching input is retained.
- Property that relative order is unchanged if stable.
- Property that filtering with false predicate returns empty list.
- Property that filtering with true predicate keeps entire list.
- Property that filtering twice with the same predicate equals once.

There is no need to write a separate property for every ordinary value if they produce no behavioral difference.

### 19.3. One Property Can Cover Multiple Items

A sort property can examine multiple size classes, duplicates, and initial orders. Yet reports must record input classifications to show which groups were generated. Running a property 1,000 times on small unique lists does not prove duplicates or large lists were covered.

## 20. Measuring Generator and Property Coverage

Iteration counts measure only sample volume, not full coverage. Track which input groups generators produced and which properties were verified.

### 20.1. Generator Coverage

Measure input proportions across groups:

- Empty.
- Singleton.
- Contains duplicate.
- All equal.
- Already sorted.
- Reverse sorted.
- Contains boundary.
- Contains null.
- Maximum size.
- Deep nesting.
- Invalid schema.

Frameworks may support label/classify/cover. Otherwise, record classifications in the test harness.

### 20.2. Property Execution

Record:

- Number of property runs.
- Number of valid inputs generated.
- Number of inputs discarded by assumptions.
- Seed.
- Runtime.
- Shrink count.
- Failing property.
- Minimal input.
- Coverage across data categories.

Do not endlessly increase sample counts to compensate for a weak generator. Improve distributions or add dedicated generators.

### 20.3. Distinguishing Generator Coverage from Code Coverage

Generator coverage describes the input domain generated. Code coverage describes code structure executed. Property coverage describes properties verified.

The three metrics complement one another without replacing each other.

For instance, a generator might emit an empty list where the implementation crashes and the property catches the bug. That input class was executed; the property was checked yet failed. Reports must distinguish execution from passing.

## 21. Managing Seeds, Replay, and Regressions

A PBT failure must be reproducible whenever possible.

### 21.1. Recording Failure Details

- Property ID.
- Test run ID.
- Seed.
- Framework and version.
- Generator version.
- Original input.
- Shrunk input.
- Size configuration.
- Environment.
- Expected property.
- Actual result.
- Stack trace and logs.

### 21.2. Replaying the Same Seed

The same seed guarantees the same sequence only if algorithms, versions, and call order remain unchanged. When frameworks or generators update, the same seed may produce different inputs.

Therefore, save both the seed and the shrunk counterexample. Replaying the counterexample directly avoids generator drift.

### 21.3. Turning Counterexamples into Regressions

When a bug is found:

1. Confirm the counterexample belongs to the valid or invalid domain under test.
2. Identify the violated property and invariant.
3. Save the minimal input.
4. Create an example-based regression test if appropriate.
5. Keep the general property to continue exploring.
6. Link the regression test to the defect and requirement.
7. Verify the bug no longer reproduces after fixing.

Do not delete the failing seed after creating the regression test. It remains useful for validating generators or future implementation changes.

## 22. Combining PBT with Other Test Design Techniques

PBT broadens input space yet still relies on other techniques to define domains and criteria.

### 22.1. Equivalence Partitioning

Use equivalence partitioning to define input groups. Generators sample from each partition and log classifications.

Example amount:

- Valid.
- Negative.
- Exceeds max.
- Wrong type.
- Null.
- Scale exceeds limit.

Dedicated generators per partition guarantee each group appears.

### 22.2. Boundary Value Analysis

Build generators focused around min, max, size limits, or expiry boundaries. Do not rely purely on uniform random generation across the whole domain, as hitting exact boundary points is unlikely.

### 22.3. Decision Tables

Generate condition combinations per decision table rules. Exclude impossible combinations per constraints and verify each action.

PBT can supply varied payloads for a rule while still ensuring every critical rule is triggered.

### 22.4. State Transitions

Generate valid and invalid event sequences per state model. Properties can assert state invariants after every event rather than only at the end.

### 22.5. Risk-Based Testing

Increase weights or frequency for high-risk inputs:

- Empty and maximum size.
- Duplicate keys.
- Monetary values near rounding boundaries.
- Unicode.
- Data migrations.
- Terminal states.
- Permission and tenant combinations.
- Inputs risking resource exhaustion.

Do not leave high-risk coverage to random chance.

## 23. Controlling Side Effects Across Many Property Runs

Properties can run hundreds or thousands of times. Creating real records, sending emails, or calling payment providers on every iteration would be costly and disruptive.

### 23.1. Prefer Pure Transformations

For unit-level PBT, prefer pure functions:

- Inputs are passed explicitly.
- Outputs are returned directly.
- No global clock reads.
- No network calls.
- No real database writes.
- No shared mutable state changes.

This keeps properties deterministic and easy to shrink.

### 23.2. When Side Effects Must Be Tested

Use fake repositories, in-memory stores, sandboxes, or isolated test environments. Give each run its own cleanup and namespace.

Testable properties include:

- Each logical input creates at most one side effect.
- Invalid inputs create no side effects.
- Retries do not duplicate effects.
- Written data reads back identically.
- Mid-execution failures preserve atomicity per contract.

### 23.3. Never Share Mutable State Across Parallel Tests

If the framework runs properties in parallel, generators or fixtures must never share one mutable object. Each case needs isolated data or appropriate synchronization.

Shared random generators can also hinder replay if thread scheduling shifts. Use per-case seeds or scoped RNGs if supported by the framework.

## 24. Integrated Example: Properties for an Enrollment Collection

Suppose the system manages an enrollment list. activeEnrollments filters active enrollments; groupByCourse groups by courseId; sortByCreatedAt sorts by creation timestamp.

### 24.1. Data Model

- Enrollment has id, learnerId, courseId, status, createdAt.
- Unique ID.
- status belongs to enum.
- Each enrollment has valid learnerId and courseId.
- Multiple historical enrollments may exist for a learner/course pair, yet at most one active enrollment per invariant.

### 24.2. Generators

Build a valid enrollment generator:

- Pick count from 0 to test limit.
- Generate learner and course IDs from a controlled pool.
- Sample status using a weighted distribution.
- Generate createdAt within a defined time window.
- Intentionally generate enrollments sharing course, sharing learner, and duplicating sort keys.
- Uphold the active-enrollment invariant if properties assume valid data.

Build a separate invalid generator to test duplicate active enrollments, unknown statuses, or missing keys.

### 24.3. Properties for activeEnrollments

- Every output has status = active.
- Every active input appears in output with exact multiplicity.
- No non-active input appears in output.
- Relative order is preserved if filter is stable.
- Input is not mutated.

### 24.4. Properties for groupByCourse

- Every enrollment appears in the group keyed by its courseId.
- Total item count across groups equals input length.
- No enrollments are dropped or duplicated.
- Each item resides in only one group if each enrollment has one courseId.
- Order inside groups is preserved if promised by contract.

### 24.5. Properties for sortByCreatedAt

- Output is non-decreasing by createdAt.
- Output is a permutation of input.
- Sorting twice leaves result unchanged.
- If stable, enrollments with identical createdAt retain original order.

### 24.6. Properties for Business Invariants

With the valid generator:

- No two active enrollments share learnerId and courseId.
- All completed statuses have completedAt if required by schema.
- Active count per course never exceeds capacity if capacity is part of the input model.

With the invalid generator, validation properties verify violating data is rejected or quarantined per contract.

## 25. Integrated Example: Properties for JSON-to-Domain Transformation

Suppose an API receives JSON Enrollment and transforms it into a domain object.

### 25.1. Valid Payload Generator

Generate payloads with:

- Validly formatted IDs.
- learnerId and courseId existing in fixtures.
- status within supported enum.
- createdAt in ISO-8601 format.
- Optional fields either present or absent.
- Metadata containing Unicode strings and allowed special values.

### 25.2. Properties

- Deserializing valid payloads raises no errors.
- Serializing the domain object and deserializing again preserves semantics.
- ID, learnerId, courseId, and status are preserved.
- Timestamps preserve the same instant.
- Absent optional fields receive schema defaults.
- Null fields are handled distinctly from absent if the contract differentiates them.
- Unknown fields are ignored or rejected per policy.

### 25.3. Invalid Generator

Generate separately:

- Malformed JSON.
- Missing required fields.
- Wrong types.
- Unknown enums.
- Invalid timestamps.
- Out-of-range values.
- Schema-invalid nested objects.

Properties verify the parser returns structured errors, does not crash, persists no data, and leaks no internal details.

### 25.4. Shrinking

If a payload fails:

- Strip irrelevant metadata.
- Shorten strings.
- Drop optional fields.
- Shrink nested item arrays.
- Keep required fields.
- Preserve the failing value.

Minimal counterexamples can pinpoint a specific enum value or timestamp format where the parser fails.

## 26. Integrated Example: Properties for Monetary Data Conversion

Suppose the system converts amounts from API decimals into minor units for ledger storage.

### 26.1. Data Domain

- Non-negative amount.
- Supported currency.
- Precision per currency.
- Values within bounds.
- Defined rounding rules.

### 26.2. Properties

- Converting decimal to minor units never overflows bounds.
- Converting back to decimal yields an equivalent value per currency precision.
- Identical amount and currency yield identical minor units if conversion is deterministic.
- Excess-scale values are rejected or rounded per policy.
- Total amount before and after conversion matches per rounding rules.
- Currency is never altered or dropped.

### 26.3. Boundary-Focused Generator

Generate values:

- 0.
- One minor unit.
- Just below and above rounding midpoints.
- Maximum amount.
- Maximum amount plus one precision unit.
- Numbers with valid scale.
- Numbers exceeding scale limits.
- Currencies with differing precisions.

Do not sample decimals uniformly over a huge range and hope to hit exact midpoints. Write targeted generators for boundary points.

## 27. Criteria for Reviewing Property and Generator Quality

Before promoting properties into the suite, review:

### 27.1. Property Quality

- Does it originate from a requirement or invariant?
- Does it hold across the entire input domain?
- Are preconditions clear?
- Does it have an independent oracle?
- Is it strong enough to detect discrepancies?
- Does it avoid depending on implementation details?
- Does it handle duplicates and ordering per semantics?
- Does it separate valid from invalid inputs?

### 27.2. Generator Quality

- Does it emit the right data domain?
- Does it produce empty, singleton, and size boundaries?
- Does it produce duplicates when needed?
- Does it generate equivalence classes?
- Is the distribution balanced?
- Are size and depth bounded?
- Does it preserve input invariants?
- Does it avoid excessive assumptions/filtering?
- Does it support seeds and replay?
- Is an appropriate shrinker available?

### 27.3. Evidence Quality

- Are Property ID and requirement links clear?
- Are seed, generator version, and inputs saved?
- Are counterexamples retained?
- Is replay possible?
- Are regression tests created when bugs are found?
- Do reports distinguish executed, failed, and passed?

## 28. Common Pitfalls

**Generator emits purely uniform random data:** May rarely hit empty, duplicate, or boundary cases. Design intentional distributions and dedicated generators.

**Generator creates invariant-violating data inside valid properties:** Test failures may stem from invalid inputs. Separate valid and invalid generators.

**Property mirrors implementation:** If the oracle invokes the same logic as the function under test, the same bug appears in both. Use independent invariants or models.

**Property is too weak:** Checking only length misses swaps or duplicates. Verify content, multiplicity, ordering, and relationships.

**Assuming every collection is ordered:** Sets or maps may not promise iteration order. Compare using the type's actual semantics.

**Using sets to test permutations:** Sets ignore occurrence counts. Use multisets or count maps.

**Ignoring equality semantics:** Two objects may match on key while differing in payload. Define equality before writing dedup properties.

**Assuming associativity for floating point:** Rounding drift makes summation order change results. Use decimals or contract tolerances.

**Unbounded sizes:** Generators may produce huge inputs, slowing suites or exhausting resources. Set size budgets and size classes.

**Excessive assumptions:** Frameworks discard many inputs and fall short of sample counts. Construct constraint-valid inputs upfront.

**Shrinker breaks preconditions:** Shrunk counterexamples fall outside the domain. Use structure-preserving shrinkers or document domains explicitly.

**Saving only the seed:** Generator or framework version updates can make seeds replay differently. Save shrunk inputs too.

**Not converting counterexamples into regressions:** Discovered bugs can reappear without pinned tests. Keep example-based regressions alongside general properties.

**Running PBT against live dependencies without limits:** Can incur real costs, duplicate records, or real-world effects. Use fakes, sandboxes, and namespaces.

**Equating run counts with coverage:** Many samples do not prove all classes appeared. Log classifications and property coverage.

**Writing properties from unconfirmed assumptions:** A mathematical property may not belong to the contract. Verify semantics before turning it into an oracle.

## 29. Workflow for Building Properties and Generators

Apply the following sequence:

1. Identify the requirement, transformation, or collection under test.
2. Define input domain and data types.
3. Document invariants and cross-field constraints.
4. Clarify equality, ordering, null, and duplicate semantics.
5. Partition the domain into equivalence classes and boundaries.
6. Build separate valid and invalid generators.
7. Design distributions for size, duplicates, and special values.
8. Write properties from contracts or independent invariants.
9. Sanity-check properties with small examples first.
10. Add classifications to observe generator coverage.
11. Configure seeds, replay, and shrinking.
12. Bound sizes, runtime, and side effects.
13. Execute properties with an appropriate sample count.
14. Analyze counterexamples and confirm bugs.
15. Create regression tests from counterexamples.
16. Link properties, generators, requirements, test runs, and defects.
17. Track Failing, Blocked properties and ungenerated input groups.

### 29.1. Property Description Template

| Field | Content |
|---|---|
| Property ID | Property identifier |
| Requirement ID | Source requirement |
| Subject | Collection or transformation |
| Input domain | Data domain |
| Preconditions | Input invariants |
| Generator | Name and version |
| Distribution | Size and value groups |
| Property | Proposition that must hold |
| Oracle | Independent evaluation method |
| Shrinker | Reduction rules |
| Evidence | Seed, input, output, and run ID |
| Regression link | Fixed test from counterexample |

### 29.2. Failure Report Template

~~~text
Property: PROP-ENROLL-GROUP-COUNT-01
Requirement: REQ-ENROLL-GROUPING-02
Run: RUN-2027-0184
Seed: 48152
Generator: enrollment-list-v3
Classification: contains-duplicate-course-id
Input size: 7
Shrunk input size: 2
Failure: grouped item count != input item count
Counterexample: [E-01(course-A), E-02(course-A)]
Expected: 2 items across groups
Actual: 1 item
Regression: TC-ENROLL-GROUP-COUNT-REG-01
~~~

Data in this example is illustrative. Real reports must store sufficient input or artifacts for replay while stripping sensitive data.

## 30. Acceptance Checklist

- Have source requirements or invariants been identified?
- Is the input domain clearly defined?
- Are collection types and ordering/equality semantics clear?
- Are valid and invalid generators separated where needed?
- Do generators uphold preconditions?
- Are empty, singleton, and size boundaries generated?
- Are duplicates, all-equal, and all-distinct cases generated when needed?
- Are Unicode, null, missing, and malformed inputs covered as appropriate?
- Are generator distributions intentional and observed?
- Do properties have independent and sufficiently strong oracles?
- Do properties check multiplicity, ordering, and preservation as needed?
- Do transformations have appropriate round-trip, idempotence, or metamorphic properties?
- Do properties match the data type's semantics?
- Do shrinkers preserve preconditions and valid structures?
- Are seeds, framework versions, and generator versions saved?
- Are shrunk counterexamples kept for replay?
- Do discovered bugs have regression tests?
- Is generator coverage distinguished from code coverage?
- Are tests bounded in size, runtime, and side effects?
- Are real dependencies isolated or sandboxed where needed?
- Are properties and tests traceable to requirements?
- Do reports distinguish Pass, Fail, Blocked, and ungenerated inputs?

## Conclusion

Building properties and generators starts by accurately defining data domains and collection or transformation semantics. Generators must intentionally produce sizes, equivalence classes, boundaries, duplicates, and special structures; properties must state invariants, preservation, ordering, round-trip, or metamorphic relations per contract. Shrinking turns failing inputs into readable counterexamples, while seeds and regression tests preserve reproducibility. When properties, generators, data, and evidence trace back to requirements, PBT dramatically expands test coverage while keeping results explainable and maintainable.
