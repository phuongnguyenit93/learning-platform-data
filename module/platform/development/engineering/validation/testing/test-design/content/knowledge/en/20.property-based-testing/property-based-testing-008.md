# Avoiding trivially true properties or duplicating product algorithms

Property-based testing (PBT) generates many inputs from a data domain and checks rules that must hold for all valid inputs in that domain. Rather than writing only a few fixed examples, the tester describes what must always hold so the tool can generate data and search for counterexamples.

The value of PBT depends on property quality. An overly weak property can hold even for buggy programs. A property that duplicates the product's algorithm can repeat the same bug or assumption. In both cases, the tool can run thousands of cases without uncovering a problem.

A good property must distinguish correct behavior from at least some meaningful classes of faulty behavior. It should come from contracts, invariants, or mathematical/business relationships independent of the implementation. This lesson focuses on identifying trivial properties, avoiding circular oracles, constructing independent verification relations, and proving that properties genuinely possess fault-detection power.

## Learning objectives

After this lesson, learners can:

- Distinguish meaningful properties from overly weak or trivially true assertions.
- Identify circular oracles and properties that copy product algorithms.
- Write properties grounded in contracts, invariants, and independent business rules.
- Combine multiple complementary properties to verify different aspects.
- Use metamorphic relations when no oracle output exists for individual inputs.
- Choose generators to create diverse, valid, intentional data.
- Use shrinking to minimize counterexamples while preserving the root cause.
- Test property strength using mutation testing and intentionally faulty implementations.
- Distinguish consistency checks from correctness checks.
- Review and maintain property suites when contracts or data domains evolve.

## 1. Properties are oracles, not merely assertions

In example-based testing, the author picks a concrete input and defines the expected output. In PBT, the author describes a rule that must hold across many automatically generated inputs.

For instance, for a function sorting a list of integers, rather than checking one fixed list, you can state:

- The result is in non-decreasing order.
- The result contains the exact input elements, including each element's multiplicity.

These two rules describe the sorting contract without copying the sorting algorithm into the test.

A property typically consists of:

1. **Input domain:** the values to which the rule applies.
2. **Preconditions:** limits or constraints on the data.
3. **Property predicate:** what must hold for all inputs in the domain.
4. **Failure evidence:** a counterexample showing the predicate no longer holds.

Example:

~~~text
For every integer list xs:
    ys = sort(xs)
    ys must be non-decreasing
    ys must contain the exact multiset of elements from xs
~~~

Crucially, the final two assertions follow from the specification of sorting, not from the implementation internals of the `sort` function under test.

### 1.1. Properties must distinguish right from wrong

A useful property must be able to fail when the product violates the rule. If a property passes for every output—including wrong outputs—it provides no evidence of the behavior under test.

Ask:

- If the implementation has a common bug, can this property fail?
- Does any wrong output still satisfy the property?
- Is the property testing requirements or merely data types/shapes?
- Are preconditions overly broad or overly narrow?
- Is the oracle independent of product code?

Not all simple properties are useless. Checking that a result is non-null or size is non-negative may belong to the contract. The problem arises when relying solely on such assertions to conclude a feature is correct.

## 2. Identifying trivially true or overly weak properties

A trivially true (tautological or vacuous) property is an assertion that always holds due to how it is written, its preconditions, or its chosen relation—even when target behavior is buggy. An overly weak property is not necessarily always true, yet lets too many faulty results pass.

### 2.1. Common weak patterns

| Property Pattern | Example | Why Weak |
|---|---|---|
| Comparing an expression to itself | `result equals result` | Constrains no behavior |
| Checking only shape | Result is an array | Empty array or wrong data still passes |
| Checking an overly loose bound | Result count is non-negative | Many wrong outputs are non-negative |
| Checking type tautologies | Value is a string after casting | Verifies neither content nor rules |
| Preconditions drop all hard cases | Test only when input is trivially perfect | Boundary and invalid-data bugs are never tried |
| Self-confirming via same output | `expected` computed from `actual` | Oracle echoes the result under test |
| Checking a tiny fragment of the contract | Sorted list still has same length | Order and elements may still be wrong |

### 2.2. Example: overly weak properties for a sort function

Suppose `sort` takes a list and returns a sorted list.

The following properties look plausible yet are insufficient:

- Result is a list.
- Result length equals input length.
- Calling `sort` twice yields the same result as calling it once.

A buggy implementation that simply returns the input unchanged passes all three assertions. Another could drop one element and duplicate another to keep length unchanged.

Idempotence—`sort(sort(xs))` equals `sort(xs)`—can be useful as a complementary relation, yet does not prove the list is sorted. It must accompany ordering and element-preservation invariants.

### 2.3. Testing with hypothetical buggy implementations

Before accepting a property, try inventing simple broken implementations:

- Always returns an empty list.
- Returns the input verbatim.
- Drops duplicate elements.
- Reverses the list.
- Processes only the first element.

If broken implementations still pass every property, strengthen the property suite. This serves as a fast review step before running the PBT tool.

## 3. Circular oracles and duplicating product algorithms

An oracle is an independent basis for deciding which outputs are acceptable. In PBT, the oracle is typically a predicate or property-checking function. If the oracle uses the same algorithm, helpers, or assumptions as the product, both sides can fail the exact same way.

### 3.1. Duplicating the algorithm

Poor example:

~~~javascript
function expectedSort(values) {
  return values.sort((a, b) => a - b);
}

property(values, () => {
  assertEqual(sortUnderTest(values), expectedSort(values));
});
~~~

If `sortUnderTest` and `expectedSort` rely on the same library, comparator, or edge-case handling, shared bugs can leave the test PASSING. The test compares two runs of the same implementation mechanism rather than checking an independent contract.

Algorithm duplication also adds maintenance risk: when product and test are edited simultaneously under a shared misconception, tests keep accepting faulty behavior.

### 3.2. Circular oracles

A circular oracle uses the result under test to construct the expectation:

~~~javascript
const actual = calculate(input);
const expected = normalize(actual);
assertEqual(actual, expected);
~~~

This assertion is meaningful only if `normalize` independently checks a grounded rule. If `normalize` simply makes `actual` match itself, the test verifies no correctness.

Warning signs:

- The `expected` function calls the product function or the same implementation module.
- Test and product share a complex comparator, parser, or formula.
- Expectations are derived from `actual` without an independent invariant.
- The test merely compares two outputs from the same library.
- Changing the product algorithm forces copying the exact algorithm change into the test even though the contract did not change.

### 3.3. When sharing code can still be reasonable

Not all code sharing between tests and product is wrong. Data types, fixtures, test-data parsers, or utilities unrelated to the logic under test can be shared. However, the oracle's core decision logic must remain independent enough to catch bugs in the target behavior.

If sharing a component is unavoidable, add corroborating evidence such as approved golden examples, domain invariants, integration tests, or an independent reference implementation.

## 4. Building properties from contracts and independent invariants

Instead of asking "what does the current algorithm do?", ask "according to requirements, what must always hold?". Sources for properties include:

- Functional specifications and acceptance criteria.
- Business rules and decision tables.
- Data invariants.
- API or protocol contracts.
- Confirmed mathematical laws.
- Pre- and post-operation state relationships.
- Safety, security, and authorization limits.

### 4.1. Properties from invariants

An invariant is a condition that must hold across all valid states or after all in-scope operations.

Examples:

- Confirmed seats never exceed capacity.
- Account balance is non-negative if business rules forbid negative balances.
- One idempotency key never creates two successful capture transactions.
- Every submission belongs to the right learner and assignment.
- A soft-deleted record does not appear in active listings per contract.

These properties describe business outcomes without needing to know which loops, queries, or data structures the product uses.

### 4.2. Properties must state their applicable domain clearly

Do not apply an invariant outside the scope where it holds.

For instance, "balance is never negative" fails for accounts allowed overdrafts. State the account type, limit, and policy explicitly in the applicable domain.

A good property specifies:

- Object type.
- Applicable states.
- Preconditions.
- Units and precision.
- Defined exceptions.

If the domain is vague, generators may produce data that is type-valid yet business-invalid, triggering false failures or accidentally excluding cases that need testing.

## 5. Complete example: testing a sort function without copying the algorithm

Suppose the contract requires sorting an integer list in ascending order, preserving every element and its occurrence count.

### 5.1. Weak properties

~~~text
For all xs:
    ys = sort(xs)
    length(ys) == length(xs)
    sort(ys) == ys
~~~

These two assertions are insufficient. Returning the input unchanged passes. Dropping one value and duplicating another also preserves length.

### 5.2. Independent properties

~~~text
For every integer list xs:
    ys = sort(xs)

    Property 1:
        ys is non-decreasing

    Property 2:
        each integer appears in ys
        the exact number of times it appears in xs
~~~

Property 1 verifies ordering by comparing adjacent pairs. Property 2 verifies the element multiset via a frequency map. Neither check invokes the product's sorting algorithm.

### 5.3. Pseudocode for the oracle

~~~javascript
function isNonDecreasing(values) {
  for (let i = 1; i < values.length; i++) {
    if (values[i - 1] > values[i]) return false;
  }
  return true;
}

function sameMultiset(left, right) {
  if (left.length !== right.length) return false;

  const counts = new Map();
  for (const value of left) {
    counts.set(value, (counts.get(value) ?? 0) + 1);
  }

  for (const value of right) {
    const count = counts.get(value) ?? 0;
    if (count === 0) return false;
    if (count === 1) counts.delete(value);
    else counts.set(value, count - 1);
  }

  return counts.size === 0;
}

property(integerLists, (input) => {
  const output = sortUnderTest(input);
  assert(isNonDecreasing(output));
  assert(sameMultiset(input, output));
});
~~~

This oracle checks two output invariants. It does not precompute the sorted list with another sorting algorithm. For integer lists, adjacent comparison and frequency tables verify the contract directly.

### 5.4. Bugs caught by each property

| Hypothetical Faulty Implementation | Property That Catches It |
|---|---|
| Returns unsorted input | Non-decreasing |
| Reverses order to descending | Non-decreasing |
| Drops duplicate elements | Multiset preservation |
| Adds spurious elements | Multiset preservation |
| Replaces one value with another | Multiset preservation |
| Sorts correctly while altering element counts | Multiset preservation |

The two properties complement each other. Checking order alone misses dropped elements; checking multiset alone misses wrong ordering.

### 5.5. When the contract adds stability requirements

If the contract requires a stable sort, elements with equal keys must preserve their original relative order. Generate inputs containing equal-key elements tagged with distinct identifiers or source indices.

The oracle can verify that for every pair of input elements sharing the same key, if the first precedes the second in input, they maintain that order in output. Avoid using another stable sort as the oracle if the reference implementation could share the same bug.

If the contract does not require stability, do not assert relative ordering of equal-key elements. Properties must reflect the actual contract.

## 6. Using metamorphic testing when no oracle output exists

In some problems, computing the exact output for each input is very difficult. **Metamorphic testing** checks relationships across multiple runs when inputs are transformed by a defined rule. This relationship is called a metamorphic relation.

For example, instead of knowing the exact output of a complex computation, we may know that a specific input transformation must shift the output in a defined way.

### 6.1. Metamorphic relations for sorting

Usable relations include:

- Permuting input order does not change sorted values when only values matter.
- Adding an element `x` to input produces an output containing one additional `x` while staying non-decreasing.
- Sorting the output again does not change the output.

These relations are useful yet do not replace the two independent invariants above. For instance, a function always returning an empty list satisfies permutation and idempotence relations. Therefore, metamorphic relations must also be evaluated for discriminating power.

### 6.2. Metamorphic relations for discount calculation

Suppose a function computes payable amount from base price and discount rate. The contract specifies rates fall in a valid range, payable amount is non-negative and never exceeds base price, and a higher discount rate must not increase the payable amount under confirmed rounding rules.

Independent properties may include:

- With 0 discount rate, payable equals base price.
- At maximum permitted discount rate, output follows corresponding policy.
- Payable stays within the valid range.
- For the same base price, raising discount rate does not raise payable amount.

Do not duplicate the pricing function's internal formula in the oracle if the goal is testing that formula. Derive invariants from policy, and use business-confirmed golden examples to verify rounding rules.

### 6.3. Caution with metamorphic relations

A metamorphic relation can hold while still being overly weak. For example, "changing input leaves output unchanged" may hold for certain normalizations, yet if applied to the wrong domain or wrong transform, it accepts a constant function.

Before adopting a relation:

- Define applicability conditions.
- Define original input and transformed input.
- State the exact relationship between the two outputs.
- Look for broken implementations that still satisfy the relation.
- Pair with direct properties or golden examples where possible.

## 7. Avoiding testing two implementations sharing the same bug

Differential testing compares outputs of multiple implementations or versions on the same data. This is helpful when an independent reference implementation exists, yet does not automatically guarantee a sound oracle.

### 7.1. Risks of reference implementations

Two implementations can fail identically if they:

- Share a library dependency.
- Derive from the same misunderstood specification.
- Were copied from one another.
- Share a buggy helper.
- Miss the same edge case.

If both return the same wrong answer, the comparison still PASSES.

### 7.2. Evaluating independence

Before trusting a reference implementation, ask:

- Who wrote it and from what source?
- Are the algorithm and libraries independent?
- Do they share comparators, parsers, schemas, or normalization helpers?
- Is there an independently confirmed set of golden examples?
- Are there domain invariants checking results without relying on either implementation?

A small, simple, easily auditable reference model can be better than duplicating full product algorithms. For small domains, exhaustive checks or truth tables can serve as references; for large domains, use invariants and metamorphic relations.

## 8. Generators must produce challenging data

Even a good property has little value if the generator creates only trivial data or never reaches risky regions.

### 8.1. Choosing the input domain

Generators should reflect:

- Typical values.
- Boundary and limit values.
- Empty or minimal data.
- Large data or nested structures.
- Duplicate values.
- Unicode, negative signs, very large numbers, or high precision where relevant.
- Invalid data when testing rejection.

Do not mix valid and invalid inputs in one property with different expectations unless explicitly classified. Use separate generators or controlled preconditions.

### 8.2. Avoiding preconditions that strip hard regions

Example:

~~~text
assume(input.length > 0)
assume(all values are unique)
assume(all values are positive)
~~~

These filters remove empty lists, duplicates, and negative numbers. If those scenarios lie within contract scope, the generator has accidentally created blind spots.

Preconditions should exclude only data outside the property's domain. If rejection of invalid inputs needs testing, write a separate property for rejection behavior.

### 8.3. Data distribution

A generator can produce domain-valid values with an unhelpful distribution. For instance, uniform random integers over a vast range rarely hit 0, 1, or boundary limits.

Increase odds of hitting important cases by:

- Creating dedicated boundary groups.
- Using weighted choices for high-risk data classes.
- Generating structures with controlled depth or size.
- Deliberately generating duplicates, empty values, or symmetric inputs.
- Combining random generators with confirmed fixed examples.

Do not rely on randomness to guarantee critical cases appear. Mandatory cases require deterministic tests or guaranteed generation strategies.

## 9. Shrinking and counterexample quality

When a property fails, PBT tools typically try shrinking inputs to find a simpler counterexample. This process is called shrinking.

For instance, a 500-element list exposes a sorting bug. The shrinker can reduce it to a two- or three-element list that still reproduces the bug. Small counterexamples aid root-cause diagnosis and produce readable regression tests.

### 9.1. A good shrinker

A useful shrinker should:

- Keep inputs within the property's valid domain.
- Reduce size or complexity meaningfully.
- Preserve conditions that reproduce the failure.
- Terminate within reasonable limits.
- Produce understandable counterexamples.

### 9.2. Shrinkers must not break preconditions

If a property applies to non-empty lists, the shrinker must not turn a counterexample into an empty list and report an irrelevant error. If a property applies to monetary amounts in a currency, the shrinker must maintain valid units and precision.

When a shrinker creates out-of-domain data, the original bug may vanish or morph into a different error. Verify that the final counterexample still satisfies preconditions.

### 9.3. Saving counterexamples

When a defect is found, save:

- Seed or random replay mechanism.
- Shrunk input.
- Product version and generator settings.
- Failing property name.
- Actual and expected results.
- Relevant environment and dependencies.

Convert counterexamples into deterministic regression tests if the bug warrants long-term protection. Do not save only the seed when library versions or generation strategies might alter results.

## 10. Verifying property strength with mutation testing

A practical way to evaluate whether properties are strong enough is to deliberately introduce small faulty implementations and check whether properties catch them. This resembles mutation testing.

### 10.1. What is a mutation?

A mutation is an intentional small change simulating a coding mistake, such as:

- Changing `>` to `>=`.
- Dropping a conditional branch.
- Returning the input without processing.
- Dropping duplicates.
- Reversing comparison order.
- Failing to update state after an operation.

If the property suite still PASSES on an in-scope mutant with wrong behavior, either properties are weak or the generator fails to produce data exposing the bug.

### 10.2. Example with sort

| Mutant | Faulty Behavior | Property That Must Catch It |
|---|---|---|
| M1 | Returns input unchanged | Non-decreasing |
| M2 | Reverses list | Non-decreasing |
| M3 | Drops duplicates | Multiset preservation |
| M4 | Replaces elements with 0 | Multiset preservation |
| M5 | Sorts only first half | Non-decreasing or combined multiset invariant |
| M6 | Sorts descending | Non-decreasing |

A mutant may survive because it is behaviorally equivalent within the domain under test, or because the generator did not produce inputs triggering the difference. Analyze before concluding a property is weak.

### 10.3. Mutation score is not the sole goal

Mutant detection rate helps evaluate test strength, but does not replace qualitative analysis:

- Does the mutant represent a meaningful bug?
- Are there equivalent mutants indistinguishable under the contract?
- Did the generator produce enough data to activate the mutant?
- Did the property fail from wrong behavior or a faulty oracle?

Do not chase a mutation score by adding arbitrary assertions or altering product code merely to kill mutants. The goal is catching real defects with grounded oracles.

## 11. Business example: properties for course enrollment

Suppose a course has finite capacity. Eligible learners can enroll when the course is open and seats remain. An enrollment request may be retried due to timeouts.

### 11.1. Weak properties

The following assertions are insufficient on their own:

- Enrollment function throws no exception.
- Response contains a `status` field.
- Enrollment count post-operation is a number.
- Calling the function again returns a valid response.

They prove neither proper authorization, capacity limits, nor absence of duplicate enrollments.

### 11.2. Invariant-based properties

For every valid initial state and every in-scope request sequence:

- Active enrollments never exceed course capacity.
- Ineligible learners hold no active enrollment.
- A single idempotency key never creates two enrollments for the same learner and course.
- When a course is closed, new requests create no enrollment per confirmed policy.
- Every active enrollment belongs to a valid learner and course.

These properties require generators producing varied learners, capacities, course states, prerequisites, and retry sequences.

### 11.3. Do not copy product logic

Do not write `expectedEnrollment` by copying the enrollment service's `if/else` conditions verbatim and comparing outputs. If a condition in the service is wrong, the copy can share the exact same mistake.

Instead:

- Use a small, independent domain model to compute capacity and eligibility.
- Check invariants after each operation.
- Use business-confirmed decision tables for critical rules.
- Use golden examples for precedence rules or exceptions.
- Verify side effects in data stores or event logs via independent queries.

### 11.4. Operation-sequence properties

PBT can generate sequences such as enroll, cancel, retry, and close course. After each operation, check invariants:

~~~text
for each operation in generatedOperations:
    apply operation to system under test
    update independent reference model

    assert activeEnrollments(course) <= course.capacity
    assert no duplicate enrollment key exists
    assert every active enrollment belongs to an eligible learner
~~~

The reference model must stay simple and independent. If it copies the exact processing order or shares the same data queries as the product, it may fail to detect discrepancies.

## 12. Distinguishing properties, golden examples, and regression tests

PBT does not eliminate example tests. Each form plays a distinct role:

| Testing Form | Role | Attention Points |
|---|---|---|
| Property-based | Checks rules across many generated inputs | Properties and generators must be strong enough |
| Example-based | Protects a specific known scenario | Pick valuable examples with clear oracles |
| Golden test | Compares against confirmed reference output | Reference data must be sourced and managed |
| Metamorphic test | Checks relationships across runs | Relations can be weak if used alone |
| Differential test | Compares independent implementations | Check independence and shared bugs |
| Regression test | Guards previously found defects | Save minimal counterexample and reproduction context |

A good test suite combines these forms. Properties give broad coverage; golden examples protect special business scenarios; regressions retain discovered counterexamples.

## 13. Workflow for designing discriminating properties

Use this workflow for a feature:

1. **Read the contract.** Identify inputs, valid domains, outputs, exceptions, and side effects.
2. **List invariants.** Write conditions that must hold before, during, and after operations.
3. **Define property domain.** Document preconditions and allowed exceptions.
4. **Write independent properties.** Avoid calling the algorithm or helpers under test.
5. **Invent broken implementations.** Try returning constants, dropping data, reversing order, duplicating side effects, or skipping branches.
6. **Assess discriminating power.** Check whether each property catches those faults.
7. **Design generators.** Produce typical, boundary, duplicate, empty, and key-state data.
8. **Design shrinkers.** Preserve valid domains and shrink counterexamples.
9. **Add metamorphic relations or reference oracles.** Use only when grounded and sufficiently independent.
10. **Run properties and analyze counterexamples.** Verify bugs, preconditions, and oracles.
11. **Try mutations.** Seed representative bugs into a trial build to gauge property strength.
12. **Save regressions and trace.** Link properties to requirements, invariants, and risks.

## 14. Pre-acceptance property review table

| Review Question | Good Sign | Needs Fix |
|---|---|---|
| Where does the property come from? | Contract, invariant, or independent law | Copies expressions from code |
| Can wrong outputs still pass? | Representative faults are caught | Constant or identity output PASSES |
| Is the oracle independent? | Does not call product algorithm | Shares complex logic |
| Is the applicable domain clear? | Preconditions and exceptions described | `assume` drops key cases |
| Is the generator diverse? | Has boundaries, duplicates, empties, large shapes | Generates only small, easy inputs |
| Do properties complement each other? | Each property checks a distinct needed aspect | Many properties repeat one weak claim |
| Was strength verified? | Representative mutants caught | Unclear which bugs the property catches |
| Are counterexamples reproducible? | Seeds, inputs, and versions saved | Only a random failure message saved |

## 15. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only output type or size | Wrong outputs still pass | Check invariants and content rules |
| Using only one weak property | Misses entire bug classes | Combine complementary properties |
| Writing `expected` with the same algorithm | Shared bugs between product and oracle | Use specs, invariants, or independent models |
| Using `actual` to derive `expected` | Circular oracle | Derive expectations from independent sources |
| Using overly weak metamorphic relations | Broken functions still satisfy relation | Pair with direct invariants and golden examples |
| Generator produces only easy inputs | Fails to hit boundaries or rare states | Tune distributions and build separate data classes |
| `assume` strips hard data | Creates unnoticed blind spots | Review preconditions and add rejection properties |
| Shrinker invalidates data | Counterexample no longer proves original bug | Preserve domain invariants during shrinking |
| Blindly trusting reference implementations | Shared bugs go undetected | Assess independence and add invariants |
| Chasing mutation score alone | Optimizing a number rather than bug detection | Analyze surviving and equivalent mutants |

## 16. Property-based test design checklist

- [ ] Property originates from a contract or clearly sourced invariant.
- [ ] Input domain and preconditions are defined.
- [ ] No precondition accidentally drops important data.
- [ ] Oracle does not duplicate the product algorithm.
- [ ] `actual` is not used circularly to generate `expected`.
- [ ] At least one hypothetical broken implementation tested against property strength.
- [ ] Properties complement one another and cover distinct facets.
- [ ] Generator produces normal, boundary, and unusual in-scope data.
- [ ] Critical scenarios do not rely purely on randomness.
- [ ] Shrinker keeps counterexamples within valid domain.
- [ ] Seeds, shrunk inputs, and versions are saved on failure.
- [ ] Metamorphic relations have clear applicability conditions and discriminating power.
- [ ] Reference implementations are sufficiently independent if used.
- [ ] Mutation testing is used to spot meaningful gaps.
- [ ] Properties trace back to requirements, invariants, and risks.

## Conclusion

PBT is strong only when properties can distinguish correct behavior from wrong behavior. Trivially true assertions, weak shape checks, or oracles duplicating product algorithms let thousands of runs pass without finding defects. Start from independent contracts and invariants, define applicable domains clearly, combine complementary properties, apply grounded metamorphic relations, and test property strength with representative faulty implementations. Generators and shrinkers must yield valuable data and reproducible counterexamples. Only with independent oracles and traceability does property-based testing deliver reliable evidence of system behavior.
