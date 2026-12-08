# Property-Based Testing, Metamorphic Testing, and Randomized Testing

In software testing, the familiar approach is supplying a specific input and comparing the actual result against an expected result. For instance, testing a sorting function with input `[3, 1, 2]` and expected output `[1, 2, 3]`. This approach is necessary but insufficient: a program can pass dozens of hand-picked examples yet fail on duplicate values, empty lists, negative numbers, Unicode characters, or oversized inputs.

Three complementary approaches are **property-based testing**, **metamorphic testing**, and **randomized/fuzz testing**. They help explore large input spaces, uncover edge cases, and verify general laws of a program. They are especially powerful when combining knowledge of **logic, algorithms, data structures, data representation, databases, and networking** to state what must always hold true.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish example-based testing, property-based testing, metamorphic testing, and fuzzing.
- Write **invariants, preconditions, and postconditions** that can be automatically checked for a feature.
- Build representative data generators covering typical cases, boundaries, and invalid data.
- Understand **counterexample shrinking**, seed storage, and bug reproduction.
- Design metamorphic relations when exact expected outputs for individual inputs are hard to compute.
- Use randomized data to test parsers or APIs without accidentally hiding bugs.
- Evaluate the limits of these techniques and combine them with unit, integration, performance, and security testing.

## 2. The problem with example-based testing: a huge input space

Suppose a function `sort_numbers(xs)` must sort a list of integers in ascending order and **preserve all elements, including duplicates**.

An example-based test:

```python
assert sort_numbers([3, 1, 2]) == [1, 2, 3]
```

shows that the program handles **one case** correctly. Yet the function could still fail by:

- Dropping duplicate elements if the programmer accidentally converts the list into a `set`.
- Returning wrong results for empty or single-element lists.
- Misordering negative numbers due to string comparison instead of numeric comparison.
- Working on small inputs while exhausting memory or time on large inputs.
- Mutating the input list in place even though the contract forbids direct mutation.

If elements are integers and list length is unbounded, possible inputs are infinite. Even when bounded, exhaustive combinations are usually infeasible.

**The test oracle problem:** For each new input, how do we know the right result? Some functions have easily computed answers, such as adding two small numbers. For route-optimization algorithms, ML models, schedulers, or distributed systems, computing exact answers for thousands of cases can be costly or have no unique output. That is where techniques based on **laws that must hold** become essential.

### 2.1. Quick overview of techniques

| Technique | What do we generate? | What do we check? | Notable use cases |
| --- | --- | --- | --- |
| **Example-based** | A specific input and known expected result | Output matches the example exactly | Business rules and confirmed regression bugs |
| **Property-based** | Many inputs within the valid domain | Invariants/postconditions hold for all tried inputs | Algorithms, data structures, general constraints |
| **Metamorphic** | Original input and rule-transformed input | Relationship between outputs holds | When independent exact answers are hard to know |
| **Randomized/fuzzing** | Many randomly generated, mutated, or feedback-guided inputs | Crashes, invariants, safe failure, and/or coverage | Parsers, protocols, decoders, edge-heavy APIs |

These approaches are **not mutually exclusive**. A property-based test can use randomized generators; a fuzzer can check metamorphic relations; and any discovered bug should be saved as a fixed regression test.

## 3. Property-based testing: expressing laws instead of a few outputs

**Property-based testing (PBT)** selects or generates many inputs and verifies that a general statement about program behavior holds. A property typically takes the form:

```text
For all x satisfying precondition P(x):
    result y = f(x) must satisfy postcondition Q(x, y)
```

Distinguish:

- **Precondition:** what may be assumed about the input, e.g., "the list contains only integers."
- **Postcondition:** what must hold after execution, e.g., "output is sorted and preserves element counts."
- **Invariant:** a rule maintained across states or operations, e.g., "inventory count is non-negative" under allowed system conditions.

Properties must come from **business or algorithmic specifications**. A wrong property triggers false alarms; an overly weak property lets real bugs slip through.

### 3.1. Example: three properties of a sorting algorithm

A correct integer list sorting function must be:

1. **Ordered:** each element is no greater than the next.
2. **Multiset-preserving:** each value appears the exact same number of times as in the input.
3. **Non-mutating:** if part of the function's contract.

Note: checking only that the output is ordered **is not enough**. A function that always returns `[]` also yields an ordered result, yet loses all data.

Example using Python and **Hypothesis** (installed separately, e.g., `pip install hypothesis`):

```python
from collections import Counter
from hypothesis import given, strategies as st

# Replace this function with the project's algorithm under test.
def sort_numbers(values):
    return sorted(values)

@given(st.lists(st.integers(min_value=-100_000,
                            max_value=100_000), max_size=200))
def test_sort_numbers_properties(values):
    before = values.copy()
    result = sort_numbers(values)

    # 1. Ascending order is never violated.
    assert all(a <= b for a, b in zip(result, result[1:]))

    # 2. No elements lost, added, or changed in multiplicity.
    assert Counter(result) == Counter(before)

    # 3. Function does not mutate the input.
    assert values == before
```

`Counter` counts occurrences of each value. Using `set` for comparison would miss duplicate-dropping bugs. The `st.lists(st.integers(...))` generator creates lists of varied lengths and values, potentially including empty lists, duplicates, negative numbers, and boundary values.

### 3.2. Small counterexamples expose real bugs

Consider an intentionally buggy version:

```python
def sort_numbers(values):
    return sorted(set(values))  # Bug: removes duplicate elements.
```

Testing `[3, 1, 2]` still passes, whereas `[2, 2]` should yield `[2, 2]`, not `[2]`. The multiset-preservation property catches the bug. PBT tools like Hypothesis then try to **shrink the failing case** to a simpler example, such as a two-element list of identical numbers.

**Shrinking does not guarantee every run produces the exact same counterexample.** The final example depends on generation strategies, library versions, checks, and constraints. What matters is that a small input helps humans pinpoint the cause faster.

### 3.3. Common categories of properties

| Category | Example | Note |
| --- | --- | --- |
| **Range bounds** | Completion ratio lies in `[0, 1]` | Applies only when business rules define the ratio in that interval. |
| **Conservation** | Sorting neither adds nor removes elements | With duplicates, use a multiset instead of a set. |
| **Idempotency** | `normalize(normalize(x)) == normalize(x)` | Valid only if normalization is genuinely idempotent. |
| **Round trip** | `decode(encode(x)) == x` | Clarify data types and preservation rules. |
| **Monotonicity** | Adding a correct answer never lowers total score | Valid only without penalties, caps, or score-reducing rules. |
| **Structural invariants** | Every BST node satisfies key-ordering invariants | Define policies for duplicate keys and comparators. |
| **Reference model** | Optimized algorithm matches simple algorithm on small inputs | Both implementations may fail identically if sharing a wrong assumption. |

#### Example: encoding and decoding

A natural property for an encoder is:

```python
from hypothesis import given, strategies as st

@given(st.text())
def test_utf8_round_trip(text):
    data = text.encode("utf-8")
    assert data.decode("utf-8") == text
```

This tests the UTF-8 round-trip contract for Python strings that can be validly encoded. However, Python's `st.text()` can generate surrogate characters unless the alphabet is constrained; lone surrogates cannot be strictly UTF-8 encoded. **Generators must match preconditions.** A more accurate version for this test restricts to valid scalar characters:

```python
from hypothesis import given, strategies as st

valid_scalar = st.characters(
    blacklist_categories=("Cs",)  # Exclude surrogate code points.
)

@given(st.text(alphabet=valid_scalar))
def test_utf8_round_trip(text):
    assert text.encode("utf-8").decode("utf-8") == text
```

This shows that **input-domain design** matters just as much as writing `assert` statements. In an API that accepts untrusted input, surrogate cases should be tested separately with explicit error expectations rather than silently filtered out of all tests.

### 3.4. Effective data generation

A good generator covers both ordinary conditions and error-prone parts of the program:

- **Boundaries:** empty, single element, min/max, near length limits, zero, negative numbers.
- **Repetitions:** duplicate keys, duplicate values, replayed events.
- **Valid structures:** trees, graphs, JSON, schema-compliant API messages.
- **Invalid inputs:** missing required fields, wrong types, truncated strings, bad encodings, out-of-range numbers.
- **Correlated fields:** total equals quantity times unit price, `start <= end`, foreign keys pointing to real records.

If `assume(...)` discards too many samples, most generated cases are wasted, slowing down tests and reducing exploration. Build constraints directly into the generation strategy whenever possible.

### 3.5. Guarding against weak or self-referential properties

For instance, `assert sort_numbers(xs) == sort_numbers(xs)` always passes for pure deterministic functions and proves nothing about sorting. Similarly, comparing two approaches that share the same buggy helper misses defects. Combine multiple **independent** properties: ordering, multiset preservation, and input non-mutation.

PBT proves that **the sampled inputs** satisfy the properties, not automatically that "every mathematical input" is right. Unless paired with formal proofs or exhaustive finite-domain checks, passing tests remain empirical evidence.

## 4. Metamorphic testing: when exact answers are not known beforehand

**Metamorphic testing** applies one or more **input transformations** and verifies an **expected relationship between outputs**. We need not know the exact value of `f(x)`; we only need to know how changing `x` deterministically must affect the output.

Expressed generally:

```text
Given transformation T and expected relation R.
From valid x, construct x' = T(x).
The system yields y = f(x), y' = f(x').
Verify R(x, x', y, y') holds.
```

**Metamorphic relations must come from specifications**, not intuition alone. If a program has side effects, time-varying state, or nondeterministic outputs, specify exact state and test conditions.

### 4.1. Example 1: Reordering input does not change occurrence counts

Suppose `count_occurrences(items, target)` returns how many times `target` appears in a list. The count must not depend on list ordering.

```python
from hypothesis import given, strategies as st

def count_occurrences(items, target):
    return sum(item == target for item in items)

@given(st.lists(st.integers(), max_size=100), st.integers())
def test_count_ignores_input_order(items, target):
    original = count_occurrences(items, target)
    reversed_order = count_occurrences(list(reversed(items)), target)

    assert reversed_order == original
```

We do not have to precompute the exact number; we only check **reversing input order → count stays unchanged**. To strengthen it, combine another relation: appending an element equal to `target` must increment the count by exactly one.

```python
@given(st.lists(st.integers(), max_size=100), st.integers())
def test_adding_match_adds_one(items, target):
    before = count_occurrences(items, target)
    after = count_occurrences(items + [target], target)

    assert after == before + 1
```

Both relations catch different bugs, though neither guarantees catching every possible defect.

### 4.2. Example 2: Scaling graph weights in shortest-path problems

Suppose a graph has **non-negative** edge weights and the algorithm returns the total weight of the shortest path from `s` to `t`. Multiplying **all weights** by the same positive factor `k > 0` scales the shortest-path distance by `k`:

```text
distance(scale_all_edges(G, k), s, t)
    == k * distance(G, s, t)
```

This holds because every path's total weight is multiplied by `k`, preserving path-length comparisons. Using integer weights and positive integer factors avoids floating-point comparison issues. With floats, account for rounding error; if no path exists, handle the "unreachable" representation separately.

We do not need to know the exact shortest path of a large graph beforehand to check this relation. However, **do not require the returned vertex sequence to be identical**, since multiple tied shortest paths may exist and the algorithm may break ties differently.

### 4.3. Example 3: Image processing, text, and business logic

Other metamorphic relations, **used only when guaranteed by contract**:

| System | Input transformation | Checkable output relation | Condition |
| --- | --- | --- | --- |
| Sorting | Reverse input order | Output list unchanged | Same comparator; returns value list |
| Normalization | Re-normalize already normalized data | Output unchanged | Spec defines normalization as idempotent |
| Unit conversion | Meters → centimeters → meters | Result close to initial value | Tolerance allowed for floats |
| Sum statistics | Permute dataset | Mathematical sum unchanged | For floats, summation order can introduce error |
| Filtered count | Add records failing the filter | Matching record count unchanged | No pagination caps or concurrent writes |
| Text search | Change query letter case | Result set unchanged | Only when search is specified as case-insensitive |

A transformation **does not have to keep outputs equal**: many relations state that output must increase, decrease, or transform by a formula. Recording applicability bounds prevents false alarms—for example, "adding an item never decreases the total" breaks if cart-level discounts apply.

### 4.4. How to design metamorphic tests

1. Pick a **systematic behavior** from requirements or mathematics.
2. Define the valid input domain and state assumptions.
3. Choose a transformation `T` that keeps inputs inside the valid domain.
4. Write the checkable relation `R` between pre- and post-transformation outputs.
5. Try input variations; save both original and transformed samples when a bug appears.
6. Combine with exact-output tests on small examples to catch bugs relations alone might miss.

A broken program can still satisfy a single relation: a function that always returns `0` satisfies permutation invariance yet counts wrongly. Therefore, use **multiple distinct relations alongside cases with known answers**.

## 5. Randomized testing and fuzzing

**Randomized testing** uses randomness to choose inputs, operation sequences, or execution conditions. **Fuzzing** usually focuses on sending large volumes of generated or mutated inputs to uncover bugs—especially crashes, parser flaws, unexpected behaviors, and security issues. Fuzzing can combine multiple strategies rather than relying only on random byte streams.

### 5.1. Three input-generation strategies

| Strategy | How it works | Strengths and limitations |
| --- | --- | --- |
| **Generation-based** | Builds inputs from a grammar, schema, or generation rules | Reaches deep valid processing easily; requires a good domain model |
| **Mutation-based** | Takes known valid inputs and deletes, repeats, swaps bytes/fields, or truncates | Close to real data; depends on seed corpus quality |
| **Coverage-guided** | Prioritizes inputs triggering unseen branches/paths | Discovers hard-to-reach code; requires coverage instrumentation |

For example, fuzzing a JSON API solely with completely random strings rejects most inputs at syntax parsing. That helps find parser bugs, yet **rarely exercises deeper business rules**. Combine valid edge-case JSON generation, mutated near-valid messages, and completely invalid inputs.

### 5.2. Example: fuzzing a learning-progress message parser

Suppose an API accepts a JSON string expecting an object with positive integer `lesson_id` and boolean `completed`. The program must:

- Return the valid pair when input matches the contract.
- Reject invalid input with an explicitly defined `InvalidPayload` exception.
- Never let unexpected programming errors (like `TypeError`, `KeyError`, or `AttributeError`) escape on malformed messages.

A simple illustrative handler:

```python
import json

class InvalidPayload(Exception):
    pass

def parse_progress(raw):
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise InvalidPayload("Invalid JSON") from exc

    if not isinstance(value, dict):
        raise InvalidPayload("JSON object required")

    lesson_id = value.get("lesson_id")
    completed = value.get("completed")

    # type(x) is int rejects True/False since bool subclasses int.
    if type(lesson_id) is not int or lesson_id <= 0:
        raise InvalidPayload("Invalid lesson_id")
    if type(completed) is not bool:
        raise InvalidPayload("Invalid completed")

    return lesson_id, completed
```

A random fuzz loop can use a pseudo-random generator with a **fixed seed** for reproducibility:

```python
import random

rng = random.Random(20261129)
alphabet = '{}[]:,"\\ abcXYZ0123456789'

for _ in range(5_000):
    size = rng.randrange(0, 120)
    raw = "".join(rng.choice(alphabet) for _ in range(size))

    try:
        lesson_id, completed = parse_progress(raw)
    except InvalidPayload:
        continue  # Expected input rejection per contract.

    assert type(lesson_id) is int and lesson_id > 0
    assert type(completed) is bool
```

This test partially protects the property "junk inputs neither return bad data nor trigger unexpected errors." **Do not catch and ignore every exception**: if `IndexError` or an unexpected error occurs, the test must fail for investigation.

Because most strings in this loop are invalid JSON, add a generator producing **valid JSON objects** and mutating `lesson_id`, `completed`, missing fields, `null` types, huge integers, or nested structures. That reaches deeper validation branches.

### 5.3. Controlled randomness vs. uncontrolled testing

Pseudo-random numbers generate inputs from a seed. Pinning seeds and tool versions aids reproducibility, though sequences also depend on generator code, strategies, and environments. When a bug surfaces, save the **specific failing input**, seed, app version, generation parameters, and run conditions; never report merely "random error."

A well-run suite typically includes:

- **Fixed regression corpus:** every discovered failure becomes a repeatable case.
- **Execution budgets:** sample counts, size caps, fast runs in CI, and longer fuzzing outside CI.
- **Failure classification:** crashes, timeouts, invariant violations, logic errors, rejecting valid inputs, and accepting invalid ones.
- **Resource limits:** prevent oversized generated inputs from exhausting RAM, CPU, or disk.
- **Reproducible reporting:** print or store minimal inputs, seeds, and needed context without logging secrets.

### 5.4. Fuzzing does not equal comprehensive security testing

Fuzzers catch crashes and certain memory bugs, yet a program that **does not crash** can still return wrong answers, leak data, violate authorization, or permit illegal actions. Access-control systems need dedicated properties and checks—such as "learner A cannot update B's progress without permission."

Fuzzing also does not automatically expose race conditions or network failures. Design operation sequences, fault injection, controlled schedules, or integration tests accordingly.

## 6. Comparison: how properties, metamorphic relations, and fuzzing connect

The three techniques often combine within a single test workflow:

```mermaid
flowchart TD
    A[Specifications and invariants] --> B[Select input domain]
    B --> C[Generate structured or random data]
    C --> D[Run system under test]
    D --> E{What to check?}
    E --> F[Output properties]
    E --> G[Cross-run relations]
    E --> H[Crashes, timeouts, unexpected errors]
    F --> I{Violation detected?}
    G --> I
    H --> I
    I -- Yes --> J[Shrink and reproduce input]
    J --> K[Fix bug and save regression test]
    I -- No --> L[Expand generators or test conditions]
```

Consider a system taking a list of lessons and counting completed ones:

- **Property:** completed count is non-negative and never exceeds total lessons *if each lesson has a single completion state*.
- **Metamorphic relation:** reordering the lesson list leaves completed count unchanged; adding an incomplete lesson does not increase completed count.
- **Fuzzing:** generate long lists, duplicate IDs, strange statuses, missing fields, malformed JSON, or unusual update sequences to uncover crashes and property violations.
- **Example-based:** with three lessons and two completed, the result must equal 2.

Avoid treating one technique as "superior" and discarding the others. Strong testing relies on **accurate specs, representative data, and observable failure signals**.

## 7. Extending to computer science problems

### 7.1. Data structures: queues and stacks

For a `push`/`pop` stack, test generated operation sequences against a simple list model. Immediately executing `push(x)` then `pop()` must yield `x` with no intervening operations. However, checking "push then pop restores the entire old state" must account for side effects such as operation counters, logs, or version numbers; apply it only to the **logical state** described in the contract.

For a FIFO queue, generate enqueue/dequeue sequences while handling empty-queue behavior. **Stateful/model-based** testing usually works better than generating a single flat input list.

### 7.2. Algorithms: prefix sums

Given an integer array `a`, define `prefix[0] = 0` and `prefix[i+1] = prefix[i] + a[i]`. Properties are:

- Output length equals input length plus one.
- First element equals 0.
- For all valid `i`, `prefix[i+1] - prefix[i] == a[i]`.
- Last element equals the sum of all input elements.

**Never add "prefix array is non-decreasing"** when inputs can contain negative numbers: that property only holds if every `a[i] >= 0`. Mathematical conditions are part of the test specification.

### 7.3. Databases: invariants, constraints, and transactions

A progress tracker may require each `(learner_id, lesson_id)` pair to appear at most once. Generate repeated save operations and verify the **uniqueness constraint** holds after each transaction. If retries are supported, verify business-semantic idempotency.

Pure in-memory PBT **is insufficient** to prove transaction behavior under concurrent processes. Add integration tests against a real database or representative environment with contention, rollbacks, and connection failures.

### 7.4. Networking and distributed systems: ordering, duplicates, and timing

A networked event service may encounter duplicate deliveries, delays, reordering, or disconnects. Stateful generators can build sequences `create → update → retry → delete` and check invariants such as "never confirm progress belonging to another account" and "resending with the same idempotency key does not create two business operations."

Some outcomes intentionally depend on order or timing. Therefore, **never assume permuting every event preserves state**. Only use reordering relations when operations truly commute or the specification permits it.

### 7.5. Floating-point numbers and information representation

For binary floating-point numbers, associativity may not hold exactly:
`(a + b) + c` can differ from `a + (b + c)` due to rounding. When testing formulas, specify absolute/relative tolerances, numeric bounds, `NaN`, infinity, and `-0.0` handling. Never apply `math.isclose` loosely to money when business rules require fixed decimals and explicit rounding modes.

## 8. Practical workflow from specification to regression test

A team can structure the workflow as follows:

**Step 1 — Pick a critical contract.** E.g., "output preserves elements," "encoder/decoder round-trips valid data," "API denies unauthorized resource access."

**Step 2 — Partition the input domain.** Document valid inputs, invalid inputs, edge cases, and system states. Distinguish expected rejection errors from undefined behavior per spec.

**Step 3 — Write properties and metamorphic relations.** Use formulas, small examples, and explanations of why they hold. Identify at least one hypothetical bug each `assert` can catch.

**Step 4 — Design generators.** Mix random data, structured inputs, and fixed boundary cases; preserve correlated fields and stateful history.

**Step 5 — Run at multiple scales.** Short runs during local development; larger sample counts or timed fuzzing in dedicated pipelines. Bound resources, capture reproduction metadata, and protect test environments.

**Step 6 — Investigate failures.** Shrink inputs, reproduce on the exact version, and distinguish code defects from misstated properties or relations. For external-state bugs, record action sequences and configurations.

**Step 7 — Fix and save regressions.** Add minimal cases to the fixed test suite; keep property tests to guard against similar variants. Only increase sample counts when generators and checks actually help surface bugs.

### 8.1. Metrics worth tracking

| Metric | Useful to know | Does not prove |
| --- | --- | --- |
| Samples executed | How much test budget was spent | That all cases were explored |
| Line/branch coverage | Which code executed | That outputs in that code are right |
| Distinct bugs found | How many bug classes were caught | Zero bugs remain when count hits 0 |
| Valid-input acceptance rate | Whether generators reach deep business logic | That deep branches are logically right |
| Reproduction time and minimal input size | Ease of bug investigation | That the fix covers all variants |
| Flaky failure rate | Repeatability of the test suite | That intermittent bugs are harmless |

A fuzzer generating millions of invalid strings that only hit an early rejection branch is not necessarily more valuable than a structured generator reaching deep checks. Always tie metrics to **the system component and risk under test**.

## 9. Common pitfalls

| Pitfall | Why it is harmful | How to improve |
| --- | --- | --- |
| Checking overly trivial properties | Buggy functions easily pass | Combine independent properties and known exact outputs |
| Properties lacking preconditions | False failures on out-of-spec inputs | State valid domain; generate constraint-satisfying data |
| Purely random data generation | Most samples never reach deep logic | Combine structured generation, mutation, and boundaries |
| Catching all exceptions with `pass` | Masks crashes and logic defects | Catch only spec-defined rejections; fail on unexpected errors |
| Failing to save seeds or failing inputs | Bugs become hard to reproduce | Record failing data, seed, version, and environment |
| Increasing sample count instead of improving oracles | Long runs that still miss wrong answers | Strengthen checkable properties and relations |
| Using `==` on floats ignoring rounding | False failures or platform dependence | Use domain-appropriate error tolerances |
| Treating high coverage as proof of correctness | Every branch can run without verifying behavior | Pair coverage with invariants and exact answers |
| Skipping duplicates, Unicode, and limits | Misses very common defects | Deliberately declare and generate boundary classes |
| Ignoring state and side effects | Relations break due to operation history | Specify initial state, order, and retry semantics |

## 10. Practice exercises

### Exercise A — Lesson list processor

A function `unique_lessons(ids)` takes a list of positive integer lesson IDs and returns a list **without duplicates while preserving first-appearance order**.

1. Write at least four fixed examples: empty list, single ID, two identical IDs, multiple distinct IDs mixed with duplicates.
2. Propose at least three properties to run across many generated lists. Think about uniqueness, element set, and first-appearance order.
3. Propose a metamorphic relation when appending an ID **already present in the list**. When does that relation hold?
4. Try writing a buggy version by converting to a `set` and back to a list: which property catches the ordering bug?

**Hint:** If `ids = [4, 7, 4, 3]`, the result must be `[4, 7, 3]`. Checking only length and element set misses ordering bugs.

### Exercise B — Message decoder

An API accepts JSON with positive integer `student_id`, positive integer `lesson_id`, and boolean `completed`.

1. Partition inputs into valid, missing fields, wrong types, boundary values, and malformed JSON.
2. Write a fixed-seed fuzz loop; ignore only **intentional input-rejection exceptions**.
3. Design a structured generator to reach deep validation branches instead of generating only junk strings.
4. Explain how to save a minimal failing sample and add it to the regression suite.
5. Separate the two statements: "does not crash on invalid data" and "does not accept invalid data"; explain why both matter.

### Exercise C — Shortest-path problem

Given a shortest-path algorithm on graphs with non-negative integer edge weights:

1. Design a metamorphic relation when multiplying all edge weights by a positive integer.
2. State how to handle the case where no path exists.
3. Why should you not compare exact **vertex sequences** when two paths tie in length?
4. On very small graphs, compare outputs with an independent reference algorithm as an additional check.

## 11. Pre-completion checklist

- [ ] Properties, metamorphic relations, and input conditions are derived from specifications.
- [ ] Fixed examples exist to confirm key behaviors.
- [ ] Generators cover normal values, boundaries, duplicates, and invalid inputs.
- [ ] Generated data satisfies cross-field constraints or intentionally tests violations.
- [ ] Multiple independent properties exist; not merely checking self-consistency.
- [ ] On failure, tooling reports the input, seed, or operation sequence for reproduction.
- [ ] Only contract-defined exceptions are accepted.
- [ ] State, access control, and correctness are tested where required.
- [ ] Dedicated tests cover behaviors that in-memory PBT or fuzzing cannot reach.
- [ ] Minimized counterexamples become regression tests after fixing bugs.

**Key takeaway:** Property-based testing asks **"what must hold across vast inputs?"**; metamorphic testing asks **"when transforming inputs systematically, how must outputs relate?"**; fuzzing asks **"which inputs or action sequences can break the system?"** Combining all three with clear specs and example-based tests uncovers subtle bugs while keeping test outcomes explainable and reproducible.
