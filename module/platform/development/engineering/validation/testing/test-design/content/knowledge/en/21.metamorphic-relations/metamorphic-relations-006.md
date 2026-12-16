# Choosing Source Data for Meaningful Metamorphic Relations

Within **VALIDATION_TESTING_TEST_DESIGN**, metamorphic testing is helpful when determining exact outputs for individual inputs is hard, yet we know how results must change or stay preserved when inputs undergo a defined transformation. This approach does not eliminate the need for an oracle; it uses a relationship across multiple executions as the oracle.

Test quality depends heavily on source data. If data is too trivial, the transformation changes nothing substantive, or relation preconditions are violated, a test can PASS despite a buggy implementation. Conversely, picking out-of-domain data can cause false failures because the relation was never guaranteed for that case.

This lesson guides how to select source data and follow-up data so metamorphic relations carry real testing value: defining valid domains, preconditions, defect exposure targets, degenerate cases, boundary values, data state, and cross-run assertions.

## 1. What Data Does a Metamorphic Relation Require?

A metamorphic test typically has four components:

1. **Source input:** initial input within the data domain supported by the feature.
2. **Transformation:** rule generating a new input from the source data.
3. **Follow-up input:** data produced after applying the transformation.
4. **Metamorphic relation:** rule describing the relationship between outputs across executions.

Given function under test \(f\), source data \(x\), and transformation \(T\), we execute:

\[
y_1 = f(x), \qquad y_2 = f(T(x))
\]

The metamorphic relation specifies what must hold between \(y_1\) and \(y_2\). Examples:

- **Invariance:** \(y_2 = y_1\).
- **Equivariance:** new output transforms correspondingly with input, \(y_2 = U(y_1)\).
- **Monotonicity:** when an input quantity increases, an output quantity must not move against the specified direction.
- **Conservation:** a sum or quantity remains conserved across the transformation.

Not every transformation requires outputs to match. Write the exact relation before selecting data.

## 2. Selecting Data Within the Relation's Applicability Domain

Every metamorphic relation holds only when its assumptions are satisfied. Before generating data, identify:

- The valid input domain of the feature.
- Specific conditions allowing the transformation to apply.
- Conditions keeping the transformed input valid.
- Which attributes are permitted to change.
- Which attributes must remain unchanged.
- The output domain over which the relation is defined.

For instance, the relation "reversing a list does not change sort results" is meaningful only if both initial and reversed lists contain the exact same elements and the comparator has deterministic rules. If reversal accidentally drops an element or mutates types, the test no longer verifies that relation.

### Applicability Matrix

| Question | Example for a Sort Feature |
|---|---|
| What is a valid input? | List of numbers of supported type and range |
| What is the transformation? | Reverse element order |
| What must stay unchanged? | Element set and occurrence counts |
| What may change? | Input ordering |
| Is transformed input valid? | Yes, still a list with identical elements |
| What is the output relation? | Sorted outputs must match |

If these questions cannot be answered clearly, the relation is not concrete enough to serve as an oracle.

## 3. Source Data Must Expose Target Behaviors

Good source data is not merely valid. It must also distinguish a correct implementation from a buggy one.

Ask yourself:

- Does the data trigger the logic the relation intends to test?
- Does the transformation genuinely change the relevant attribute?
- If the implementation ignores or mishandles the transformation, will assertions catch it?
- Could outputs match purely by coincidence despite a bug?
- Does the data include enough elements or states to reveal defects?

For example, when testing permutation invariance of sorting, a single-element list is degenerate data: reversing order leaves the input unchanged. A broken implementation returning inputs untouched would pass that test. You should have at least two elements initially out of sorted order.

Still, single-element lists remain valuable as boundary cases. They simply must not be the sole source data for relations testing multi-element sorting.

## 4. Avoiding Degenerate Data and Identity Transformations

Degenerate data makes relations trivially true or incapable of distinguishing defects. Identity transformations generate follow-up inputs identical to source inputs, so the two runs fail to exercise the intended change.

Examples:

- Reversing an empty list stays empty.
- Reversing a one-element list does not change order.
- Multiplying every value by 1 fails to test non-unit scaling logic.
- Translating coordinates by vector (0, 0) fails to test translation invariance.
- Adding a supposedly unrelated record that actually matches search filters can break search relations.

### Degeneracy Detection Checklist

- [ ] Does the transformation actually modify at least one relevant attribute?
- [ ] Does the data have sufficient size or item count?
- [ ] Are there distinct elements capable of exposing ordering or comparison bugs?
- [ ] Do values avoid forcing every branch into the same trivial result?
- [ ] Does transformed input avoid collapsing to the same value due to rounding or caps?
- [ ] Does the relation remain meaningful on the chosen case?

Do not purge all degenerate data from the suite. Retain them as dedicated boundary tests alongside data with strong defect-detection power.

## 5. Partitioning Source Data by Key Characteristics

Do not blindly generate random values across the whole domain without controlling structure. Partition data along dimensions impacting the relation:

| Data Dimension | Classes to Consider |
|---|---|
| Size | Empty, single-element, small, large, near limit |
| Value | Negative, zero, positive, extremes, near boundary |
| Diversity | All identical, unique elements, duplicates, mixed |
| Ordering | Sorted, reversed, nearly sorted, random |
| Missingness | Missing fields, null, empty, complete |
| Structure | Flat, nested, multi-level, relational links |
| State | Newly created, in progress, completed, canceled |
| Source | UI, API, file import, external integration |

Tie each class to concrete assumptions or risks. For instance, if a relation relies on addition associativity, consider negative numbers, very large numbers, floats, and element ordering because numeric types affect results.

## 6. Choosing Data for Invariant Relations

Invariance states the output remains unchanged under a valid transformation:

\[
f(T(x)) = f(x)
\]

Examples:

- Sorting does not depend on initial ordering of the same element multiset.
- List sum does not depend on element order.
- Distance between two points stays unchanged when both are translated by the same vector.
- A search query keeps the same results when adding a guaranteed irrelevant record, if the contract does not depend on total corpus size.

To choose data:

1. Pick a source within the valid domain.
2. Pick a transformation allowed by specification.
3. Ensure the transformation preserves attributes required by the relation.
4. Ensure the follow-up input differs from the source along the tested dimension.
5. Pick data capable of exposing implementations that ignore or mishandle the transform.
6. Compare the exact output portion guaranteed by the relation, excluding out-of-scope metadata.

For list sums, permutation must preserve all values and multiplicities. You cannot permute while dropping elements and still expect an invariant sum.

## 7. Choosing Data for Equivariant Relations

Equivariance states the output transforms correspondingly with the input:

\[
f(T(x)) = U(f(x))
\]

For example, a coordinate transform function must shift output coordinates by the same vector when all input points shift. In image classification, a transform may keep labels when semantics stay intact; in object detection, output bounding-box coordinates must transform accordingly.

When selecting data:

- Choose sources with clear, unambiguous outputs to compare.
- Choose transformations producing predictable output shifts.
- Define the exact output transformation U.
- Hold other conditions constant.
- Avoid symmetric inputs or special values where U(y) coincidentally equals y, unless intentionally testing a boundary case.

For instance, to test coordinate translation, pick non-origin points and a non-zero translation vector. Picking point (0, 0) and vector (0, 0) cannot prove translation works.

## 8. Choosing Data for Monotonic Relations

Monotonicity describes the direction of output change when inputs grow or shrink per rule:

\[
x_1 \leq x_2 \Rightarrow f(x_1) \leq f(x_2)
\]

Or non-increasing:

\[
x_1 \leq x_2 \Rightarrow f(x_1) \geq f(x_2)
\]

Examples:

- Weight-based fees do not decrease as weight increases within the same zone and policy.
- Remaining stock does not increase after additional sales.
- Consumed quota does not decrease when recording another usage event.

Pick clearly ordered pairs varying only the designated variable. Hold zone, customer tier, policy version, and other output-affecting factors constant.

Do not apply monotonicity when specs permit tiered fee drops, threshold discounts, or non-linear rules changing direction. When thresholds exist, pick pairs within the same policy region or write separate relations per bracket.

## 9. Choosing Data for Conservation Relations

Conservation states that an aggregate or conserved quantity stays intact across transformations:

- Splitting a total across multiple line items preserves the sum.
- Partitioning a list into groups and re-merging keeps all elements.
- Sharding data and merging results preserves record counts and contents.
- Unit conversion preserves the underlying physical quantity.

To make source data meaningful:

- Include multiple components so splitting/merging genuinely exercises logic.
- Include varied values rather than all zeros or identical numbers.
- Include odd numbers or remainders when division can round.
- Include unique identifiers to catch dropped or duplicated elements.
- Include volume and magnitude boundary data.

For instance, when testing pagination splitting and re-concatenation, pick lists spanning more than one page with identifiable start, middle, and end elements. Empty lists and exact one-page lists still merit separate tests.

## 10. Full Example: Choosing Source Data for Sorting

Suppose `sort` must sort ascending without dropping or duplicating elements. Chosen metamorphic relation:

**Permuting input does not alter the sorted result.**

### Applicability Conditions

- Input is a list of values supported by the comparator.
- Comparator defines a consistent ordering.
- Permutation alters ordering only, neither adding nor removing elements or changing multiplicities.
- Outputs are compared according to duplicate-handling rules.

### Source Data to Select

| Class | Example | Purpose |
|---|---|---|
| Unordered multiple elements | [7, 2, 9, 1] | Exposes failure to sort |
| Already ascending | [1, 2, 7, 9] | Checks already-ordered input |
| Descending | [9, 7, 2, 1] | Checks reversed input |
| Contains duplicates | [4, 2, 4, 1] | Catches dropped or duplicated elements |
| Negative, zero, positive | [-3, 0, 5, -1] | Checks cross-sign comparisons |
| Single element | [5] | Boundary case |
| Empty | [] | Boundary case |

For permutation invariance, high-discriminating tests need at least one non-empty, multi-element, unsorted list. Empty and single-element cases provide complementary boundary coverage.

### Test Definition

~~~text
Source input:
  [7, 2, 9, 1, 2]

Transformation:
  Reverse the list

Follow-up input:
  [2, 1, 9, 2, 7]

Metamorphic relation:
  sort(source) == sort(follow-up)

Additional properties:
  - output is non-decreasing
  - output multiset equals input multiset
~~~

The first assertion checks the cross-run relation. The two additional assertions check sortedness and element conservation. Comparing only the two outputs would let two identically broken runs pass; combine metamorphic relations with independent properties wherever possible.

## 11. Example: List Sum and Permutation Relation

For summation:

\[
sum(permutation(x)) = sum(x)
\]

The transformation permutes the list. Source data needs:

- At least two elements so order can actually change.
- Distinct values to avoid trivial degeneracy.
- Negative, zero, and positive numbers if supported by the domain.
- Sum within representation bounds unless explicitly testing overflow.

Example:

~~~text
Source:
  [12, -5, 0, 8]

Transformation:
  [8, 0, 12, -5]

Expected relation:
  sum(source) == sum(transformed)
  both totals equal 15
~~~

With floating-point numbers, addition may not be strictly associative due to rounding error. Use numeric types or tolerances matching the contract; never assume two summation orders yield bitwise-identical floats.

## 12. Example: Geometric Translation and Non-Symmetric Data

Suppose a function calculates Euclidean distance between two planar points:

\[
d(P,Q) = \sqrt{(x_P-x_Q)^2 + (y_P-y_Q)^2}
\]

Relation: translating both P and Q by the same vector V preserves distance.

### Selecting Data

- Pick two distinct points so distance does not collapse to 0.
- Pick a non-zero translation vector (not (0, 0)).
- Translated coordinates must remain inside supported bounds.
- Pick coordinates small enough not to overflow squaring if implementation has bounds.
- Include points across different quadrants to verify signs.

~~~text
P = (2, 3)
Q = (8, 7)
V = (5, -2)

P' = P + V = (7, 1)
Q' = Q + V = (13, 5)

Expected:
  distance(P, Q) == distance(P', Q')
~~~

Choosing V = (0, 0) fails to modify input, testing nothing about translation invariance. Choosing P = Q gives distance 0 before and after—useful as a boundary case, yet insufficient to prove general behavior on distinct points.

## 13. Example: Search and Adding Unrelated Data

Suppose a document search system searches by keyword. You can form a relation:

**Adding a document guaranteed not to match the query must not drop previously matching results**, within contracts free of top-N caps or global corpus-wide scoring.

This condition is vital: if an API returns only top 10 hits, adding a higher-scoring document can push an old result off page one. "Results stay unchanged" would then fail legitimately.

### Selecting Source Data

- Query must match at least one existing document so result preservation is tested.
- Include multiple matching documents with varied content.
- Added document must demonstrably fail the system's analyzer/tokenizer rules.
- Hold user, permissions, filters, index version, and ranking configuration fixed.
- If pagination or top-N exists, define the relation over the full match set or contract-guaranteed subset.

### Write the Relation Clearly

~~~text
Source dataset D:
  contains documents matching query q

Transformation:
  D' = D + one document that cannot match q

Expected:
  every previously matching document remains in the full matching set
  no newly added document appears in the matching set
~~~

Checking only result count could miss an old document being swapped out for another. Compare result identifiers and contract-guaranteed attributes.

## 14. Source Data for Machine Learning Systems

Metamorphic testing helps when ML model outputs are hard to predict precisely. Yet relations depend heavily on the task and data assumptions.

Examples:

- In image classification, horizontal flipping may keep labels for certain object classes, though not for classes or orientations carrying directional meaning.
- In object detection, flipping an image requires transforming bounding-box coordinates correspondingly.
- In speech recognition, moderate volume scaling may preserve transcripts, whereas excessive attenuation or clipping alters output.
- In translation models, whitespace formatting tweaks may preserve meaning, whereas changing punctuation or synonyms does not always preserve semantics.

### Source Selection Criteria

1. Pick samples with verified labels or ground-truth semantics.
2. Pick transformations genuinely preserving semantics within task scope.
3. Avoid overly simple or symmetric samples where transformation creates no observable distinction.
4. Keep other characteristics fixed.
5. Define output transformations when the task is equivariant.
6. Include invalid-transform cases as separate negative controls rather than applying false relations to them.

Never assert an image, audio, or text transformation universally preserves labels. Validate that assumption for the specific data class and domain.

## 15. Controlled Generation of Source and Follow-Up Pairs

In metamorphic testing, the two inputs are coupled. Do not generate both independently hoping they happen to satisfy the transformation.

Proper workflow:

1. Generate source input from a constrained generator.
2. Verify source input falls inside the valid domain.
3. Apply the defined transformation.
4. Verify follow-up input stays within the applicability domain.
5. Run the SUT on both inputs under equivalent conditions.
6. Compare outputs via the metamorphic relation.

Pseudocode example:

~~~ts
for (const source of generatedSources) {
  assert(isValidSource(source));

  const followUp = transform(source);
  assert(isValidFollowUp(followUp));

  const first = systemUnderTest(source);
  const second = systemUnderTest(followUp);

  assertMetamorphicRelation(first, second, source, followUp);
}
~~~

This is pseudocode. Real tests must log source, follow-up, transformation, and outputs so failures can be reproduced.

### Constrained Data Generation

Generators should emit source data obeying:

- Data types and schemas.
- Business constraints.
- Metamorphic relation preconditions.
- Target partitions to cover.
- Size and resource limits.

Transformations should have dedicated checks or contracts. Never silently patch follow-up data to force validity if patching changes the transformation's meaning.

## 16. Controlling Factors Outside the Transformation

When comparing two runs, vary only what the transformation permits. Hold all other factors fixed or controlled:

- Data and configuration versions.
- Users, permissions, and tenants.
- Timestamps or clock.
- Locale and timezone.
- Feature flags.
- SUT random seeds if deterministic output is expected.
- Database and cache state.
- Model or policy versions.
- External services.

If two runs read different data snapshots, the relation may fail due to environmental drift rather than the transformation. For stateful systems, spin up two isolated environments from identical initial state or reset deterministically.

## 17. Choosing Data for Stateful Systems

For state-dependent features, source data includes not only payload but also initial state and relevant history.

For instance, testing "adding an unrelated item does not change account balance" requires controlling:

- Identical initial account state.
- Identical permissions and tenant.
- Identical fee policy.
- Identical evaluation timestamp.
- Runs not sharing state mutated by the prior run.

Running sequentially on the same account feeds mutated state into the second run, invalidating the comparison.

### Ways to Create Two Independent Runs

- Create two equivalent fixtures from the same snapshot.
- Use two isolated namespaces or test accounts.
- Restore state before each execution.
- Reuse a single entity only when the operation is proven read-only with respect to relevant state.

Never reset by deleting data outside test permissions. Use fixtures or sandboxes designed for testing.

## 18. Selecting Boundary Values and Data Sizes

Metamorphic relations should be checked across scales and near limits:

| Dimension | Example Values |
|---|---|
| Size | 0, 1, 2, many elements, maximum limit |
| Numeric threshold | L−1, L, L+1 |
| Numeric values | Negative, 0, positive, extremes |
| String length | Empty, 1 char, limit, over limit |
| Coordinates/time | Domain boundary, near boundary, out of domain |
| Record count | Zero, one, many, duplicate IDs |
| Transform scale | Unchanged, tiny shift, large valid shift |

Do not pick L−1, L, and L+1 out of blind habit. First determine units and thresholds from requirements, then choose boundary values capable of changing or invalidating the relation.

For example, non-decreasing weight fees may hold inside one rate tier yet cannot compare two values evaluated under different policy versions. Pick pairs under the same policy version and verify threshold rules explicitly.

## 19. Transformations Must Be Strong Enough Yet Valid

Transformations must introduce changes strong enough to catch defects without breaking relation assumptions.

| Transformation Type | Example | What to Control |
|---|---|---|
| Permutation | Reorder elements | Preserve multiset |
| Element addition | Add irrelevant record | Prove new record is genuinely irrelevant |
| Scaling | Multiply all numbers by k | Verify k and overflow bounds |
| Translation | Add vector to coordinates | Stay within coordinate domain |
| Unit conversion | kg to g | Use exact conversion factor |
| Split/merge | Paginate list then merge | Neither drop nor duplicate elements |
| Format normalization | Switch to equivalent syntax | Preserve semantics and significant chars |

If a transformation is too weak, tests fail to distinguish bugs. If too strong, tests generate out-of-domain follow-ups or vary multiple factors simultaneously, obscuring root causes.

### Trying Multiple Transformation Magnitudes

For parameterized transformations, pick:

- Smallest non-identity value.
- Typical value.
- Near-limit value.
- Value causing substantial yet valid output shifts.

For multipliers, k = 1 is the identity; keep it as a boundary case alongside k ≠ 1, such as 2 or a domain-valid fraction.

## 20. Negative Controls: When Does the Relation Not Apply?

Good test suites also probe relation limits. A negative control is data intentionally chosen to violate an assumption, verifying that the test harness or rules do not blindly apply the relation.

Examples:

- Permutation sum invariance does not apply if the transform also drops an element.
- Horizontal-flip label invariance does not apply to classes where left/right direction carries meaning.
- Search result invariance does not apply when APIs return top-N and the new document outranks old hits.
- Shipping fee monotonicity may need separation by rate bracket or policy version.

A negative control is not merely a test asserting failure. It verifies applicability conditions are modeled accurately so tests avoid false conclusions when assumptions break.

## 21. Combining Metamorphic Relations with Other Test Selection Techniques

Metamorphic testing does not replace equivalence partitioning, boundary value analysis, or state testing. Combine them:

- **Equivalence partitioning:** select representative source inputs per partition where the relation applies.
- **Boundary value analysis:** select source/follow-up pairs near thresholds.
- **Decision tables:** pick condition combinations determining whether the relation applies.
- **State transition testing:** pick initial state and operation sequence prior to transformation.
- **Risk-based testing:** prioritize high-impact relations such as money, permissions, inventory, and data integrity.
- **Property-based generation:** generate diverse source inputs within constrained classes.

For currency conversion, choose:

- Currency pairs with supported rates.
- Amounts of 0, small, large, and near limits.
- Source and follow-up pairs converting back and forth.
- Rounding error verification per policy.

Never assume converting A to B and B back to A recovers exact initial amounts when rounding occurs. Relations must account for published precision and rounding rules.

## 22. Assertions for Metamorphic Relations

Assertions must compare the exact output portion committed by the relation:

- Exact equality for integers or identifiers.
- Specified tolerances for floating-point values.
- Set comparison when order carries no meaning.
- Sequence comparison when contract mandates order.
- Business fields rather than irrelevant metadata.
- Both cross-run relations and standalone output invariants.

Sort example:

~~~text
assert sort(x) == sort(permutation(x))
assert isNonDecreasing(sort(x))
assert multiset(sort(x)) == multiset(x)
~~~

Translation example:

~~~text
assertApproximatelyEqual(
  distance(P, Q),
  distance(translate(P, V), translate(Q, V)),
  toleranceFromContract
)
~~~

Never widen tolerances just to make tests pass. Tolerances must derive from precision, numeric types, and product requirements.

### Avoiding Identical Defects on Both Sides

If both runs invoke the same buggy implementation, the relation can still hold. For instance, a `sort` function mistakenly sorts lexicographically instead of numerically; two permuted inputs yield the exact same wrong output.

Add independent assertions wherever possible:

- Output increases per specified comparator.
- Element preservation.
- Totals or counts match simple oracles.
- Output domain constraints.

Metamorphic relations provide strong oracles, yet should not stand as sole proof for every requirement.

## 23. Investigating When a Metamorphic Relation Fails

When two runs violate a relation, capture:

- Original source input.
- Transformation and parameters.
- Transformed follow-up input.
- Outputs from both first and second runs.
- Expected relation and comparison details.
- Initial system state, if stateful.
- Seed and generator metadata if generated.
- SUT, policy, and configuration versions.
- Trace or correlation IDs for async systems.

Then investigate in order:

1. Was the source input valid?
2. Was the transformation implemented as defined?
3. Was the follow-up input still inside the applicability domain?
4. Were factors outside the transformation held fixed?
5. Does the expected relation match the specification?
6. Is the root cause a SUT bug, test harness bug, generator flaw, or environment issue?

Do not rush to blame the SUT if the transformation generated invalid data. Conversely, never dismiss a surprise counterexample without verifying every assumption with data and evidence.

## 24. Metamorphic Test Specification Template

~~~text
Test ID: MT-SORT-001
Requirement: REQ-SORT-01

Function under test:
  sortAscending(items)

Source input domain:
  List of supported finite numeric values
  Length >= 2 for the non-degenerate case

Source data:
  [7, 2, 9, 1, 2]

Preconditions:
  - Comparator is the specified numeric comparator.
  - Input values are within supported range.

Transformation:
  Reverse the source list.

Follow-up input:
  [2, 1, 9, 2, 7]

Expected metamorphic relation:
  sort(source) == sort(follow-up)

Additional assertions:
  - Output is non-decreasing.
  - Output multiset equals source multiset.

Controlled factors:
  Same comparator, runtime and configuration.

Evidence:
  Source, transformed input, both outputs and assertion results.
~~~

This template clarifies why data was selected, what the transformation alters, and which assertions prove the relation.

## 25. Common Mistakes When Selecting Source Data

1. **Picking out-of-domain data.** Relation gets tested where the specification guarantees nothing.
2. **Using only degenerate data.** Transformations fail to alter data or outputs.
3. **Transformation is identity.** Both runs essentially execute the exact same input.
4. **Varying multiple uncontrolled factors.** Impossible to tell which change broke the relation.
5. **Invalid follow-up input.** Transformation breaks schemas or business constraints.
6. **Ignoring thresholds.** Relation holds inside one partition yet breaks across policy boundaries.
7. **Data lacks defect-discriminating power.** Buggy implementations accidentally produce matching outputs.
8. **Ignoring initial state.** Sequential stateful runs cannot be compared fairly.
9. **Assuming transformations preserve semantics.** Especially risky for images, text, audio, and ML data.
10. **Comparing the wrong output projection.** Asserting over volatile metadata or missing key fields.
11. **No independent assertions.** Shared defects pass cross-run comparison.
12. **Not saving source and follow-up inputs.** Impossible to reproduce failures.

## 26. Checklist Before Locking Source Data

- [ ] Metamorphic relation is written clearly as a formula or verifiable rule.
- [ ] Valid source input domain is defined.
- [ ] Applicability conditions for the transformation are documented.
- [ ] Follow-up input remains inside the relation's valid domain.
- [ ] Exactly which properties change and which stay fixed is known.
- [ ] Source data does not consist solely of degenerate cases.
- [ ] Boundary cases and key data classes are represented.
- [ ] Transformation differs from identity in tests evaluating real changes.
- [ ] Data can distinguish correct implementations from buggy ones.
- [ ] Environmental and state factors outside the transformation are controlled.
- [ ] For stateful systems, both runs start from equivalent initial state.
- [ ] Negative controls verify relation bounds where appropriate.
- [ ] Assertions check the exact output relation plus relevant standalone checks.
- [ ] Source, transformation, follow-up, and outputs are saved for reproduction.

## 27. Applied Exercise

A shipping-fee service accepts weight, zone, customer tier, and policy version. Requirements state that within the same zone, customer tier, and policy version, fees do not decrease as weight increases.

Complete the following:

1. Define the valid domain and applicability conditions for monotonicity.
2. Pick a source input and follow-up input differing solely in weight.
3. Pick weight pairs within one bracket, across a threshold, and near max limits.
4. Identify cases excluded from direct comparison due to differing policy versions or customer tiers.
5. Create a negative control where one input lies outside the valid weight domain.
6. Define the non-decreasing assertion plus independent assertions on non-negative fee, currency, and response status.
7. Design a constrained pair generator rather than generating two independent inputs.
8. Identify data and metadata to preserve on relation failure for reproduction.

**Self-assessment criteria:** Both source and follow-up are valid; only the permitted variable changes; relation applies within proper scope; data exposes defects; thresholds are tested; assertions rely strictly on specification rather than unverified assumptions.

Metamorphic relations produce strong evidence only when source data matches the domain, transformations preserve assumptions, and follow-ups remain in scope. When teams actively select discriminating data, control state, and verify both cross-run relations and standalone properties, metamorphic testing catches defects even without single-input oracles.
