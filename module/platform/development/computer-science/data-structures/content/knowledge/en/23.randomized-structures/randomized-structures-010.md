# Random Seeds, Reproducibility, and Adversarial Inputs

A randomized data structure can run smoothly thousands of times and then suddenly run slowly or return an incorrect result on another run. When a bug depends on how a treap was shaped, skip list level heights, quicksort pivots, or hash table collision chains, saving only the input is often insufficient to reproduce the failure. We need to control and record the source of randomness.

A **random seed** determines the initial state of a pseudorandom number generator. When using the same seed, the same generation algorithm, and the same sequence of calls, a program can reproduce the exact same sequence of random values. This turns a hard-to-repeat bug into a re-runnable test case. However, a seed alone does not guarantee the entire program is deterministic: library versions, RNG call order, runtime environment, parallelism, and other sources of randomness can also affect results.

This lesson explains how to manage seeds and RNG state, how to record a bug in a randomized structure, how to craft adversarial inputs for testing, and the limits of reproducibility. Examples use Python with explicit `random.Random` objects passed into algorithms; each structure thus gets its own isolated, controllable, and replayable random stream.

This lesson belongs to the **Randomized Structures** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to choose suitable structures. This lesson focuses on seeds, bug reproducibility, and adversarial inputs when using structures or algorithms with randomness.

## 1. Learning objectives

After this lesson, you can:

1. Explain the differences between true random numbers, pseudorandom numbers, seeds, and RNG state.
2. Create local generators with `random.Random(seed)` rather than relying on a global RNG.
3. Reproduce a sequence of random operations using the same seed and call order.
4. Explain why the same seed might not reproduce the entire bug across every environment.
5. Record seed, input, operations, versions, and environment details when a bug occurs.
6. Minimize a failing input and turn it into a regression test.
7. Construct adversarial inputs for treaps, skip lists, quicksort, quickselect, and hash tables.
8. Distinguish worst-case complexity from expected time of randomized algorithms.
9. Choose fixed seeds for testing and unpredictable seeds where adversary resistance is needed.
10. Distinguish PRNGs used in algorithms from cryptographic randomness sources.
11. Design reproducible property-based, differential, and fuzz tests.
12. Establish a bug replay workflow that does not rely on luck.

## 2. Randomness sources and seeds

### 2.1. True random numbers vs. pseudorandom numbers

Computers generally cannot produce an absolutely independent sequence of random numbers through ordinary arithmetic alone. A **pseudorandom number generator (PRNG)** starts from an internal state and computes a sequence of values that appears random.

A PRNG can be modeled as:

\[
state_{t+1}=F(state_t)
\]

\[
output_t=G(state_t).
\]

Function F updates the state; function G maps the state to an output value. Given the same initial state and the same calls, the output sequence is identical.

OS entropy sources can be used to initialize a generator, yet after initialization, a PRNG continues producing values via a deterministic algorithm.

### 2.2. What is a seed?

A seed is data used to initialize a PRNG's starting state. Given the same PRNG type and initialization rule:

- The same seed generally produces the same initial state.
- The same state and call sequence produce the same output sequence.
- Different seeds generally produce different sequences, though this does not mean every seed maps uniquely to an infinite sequence.

A seed is not the random number sequence itself. It is the input that initializes the generator.

### 2.3. Python example

~~~python
import random

rng_a = random.Random(20261130)
rng_b = random.Random(20261130)

sequence_a = [rng_a.randrange(100) for _ in range(5)]
sequence_b = [rng_b.randrange(100) for _ in range(5)]

assert sequence_a == sequence_b
~~~

Two independent RNG objects are initialized with the same seed. Because they receive the same call types in the same order, the two resulting sequences match.

### 2.4. Default seed

If no seed is passed, Python typically initializes the generator from an OS entropy source or an appropriate fallback. Two separate runs therefore generally produce different sequences.

~~~python
import random

rng = random.Random()
print(rng.randrange(1_000_000))
~~~

This is useful when run-to-run variety is desired. It is unsuitable if you need to reproduce a bug without having saved the seed or state.

### 2.5. A seed does not guarantee good randomness

A seed only picks the starting state. A poor-quality PRNG can still generate sequences with correlations, short periods, or unsuitable distributions even with a well-chosen seed.

For ordinary randomized algorithms, use a reliable library PRNG and purpose-built APIs. Do not invent your own generator by taking system time, adding a constant, or applying modulo operations without understanding its statistical properties.

## 3. RNG state and replayability

### 3.1. Seed and state are two different concepts

The seed initializes the generator. The RNG state is the complete internal information needed to continue generating from the exact current point.

~~~python
import random

rng = random.Random(314159)

first = [rng.randrange(10) for _ in range(3)]
saved_state = rng.getstate()

next_values = [rng.randrange(10) for _ in range(4)]

rng.setstate(saved_state)
replayed = [rng.randrange(10) for _ in range(4)]

assert replayed == next_values
~~~

`getstate()` captures the current state; `setstate()` restores that state. This is helpful when replaying from the middle of a run without re-executing every preceding operation.

State is typically tied to the library's implementation and version. For long-term storage, record the runtime version as well; do not assume a state object is portable across all Python versions unchanged.

### 3.2. Why can the same seed produce different results?

Suppose two versions of a program use the same seed:

~~~python
import random

rng = random.Random(12345)
pivot = rng.randrange(100)
~~~

If a newer version adds a random call before picking the pivot, the pivot value shifts to the next position in the RNG stream.

Common causes:

- Adding or removing a `random` call.
- Replacing `randrange` with `choice`, `shuffle`, or another API.
- Changing data traversal order.
- Running multiple threads sharing one RNG.
- Changing the algorithm or library version.
- Another library also calling the global RNG.
- Input being generated differently, altering the number of random calls.
- Results depending on hash randomization, `set` iteration order, or parallel scheduling.

Therefore, a seed reproduces the random stream when related conditions are also kept fixed; it is not a complete recording of the program.

### 3.3. Passing RNG explicitly

A function that calls the global RNG is harder to control:

~~~python
import random

def random_priority():
    return random.randrange(1 << 30)
~~~

A version accepting an external RNG is easier to test:

~~~python
def random_priority(rng):
    return rng.randrange(1 << 30)
~~~

The caller controls the seed, lifetime, and scope of the generator. One structure can receive its own dedicated RNG without inadvertently consuming random numbers from another structure.

### 3.4. Separate RNG per component

~~~python
import random

seed = 20261130
treap_rng = random.Random(seed)
test_data_rng = random.Random(seed + 1)
skip_list_rng = random.Random(seed + 2)
~~~

If the treap adds an extra random call, the skip list stream stays unchanged. Using separate seeds also helps pinpoint which component triggered a bug.

Do not just arbitrarily add integers to a seed in large systems if statistical independence between streams is required. For complex applications, use stream/substream mechanisms designed for the PRNG library in use, or manage separate seeds under clear conventions.

## 4. Reproducing bugs in randomized data structures

### 4.1. Bugs can depend on structural shape

A treap uses random priorities to decide tree shape. The same key set can produce different trees across runs.

A skip list chooses each node's level height via random flips. One run might produce well-spaced upper levels; another might produce a very skewed structure.

Randomized quicksort chooses different pivots. One pivot sequence yields balanced partitions; another yields heavily lopsided partitions.

When a bug surfaces, record both the data and the relevant random choices.

### 4.2. Building a treap with an injected RNG

The example below only illustrates generating seed-stable priorities; it is not a full treap implementation.

~~~python
class PrioritySource:
    def __init__(self, seed):
        import random
        self.rng = random.Random(seed)

    def next_priority(self):
        return self.rng.getrandbits(64)


source = PrioritySource(seed=424242)
priorities = [source.next_priority() for _ in range(5)]
~~~

When replaying, recreate `PrioritySource` with that seed and call `next_priority()` in the exact same order.

### 4.3. Recording operations, not just final data

For mutable data structures, bugs can depend on operation ordering:

~~~text
insert(8)
insert(3)
erase(8)
insert(12)
find(3)
range_query(0, 10)
~~~

Recording only the final set of keys can lose the root cause. Save the operation sequence, including deletions, queries, and reinitializations of the structure.

A good trace should include:

- Seed and RNG name.
- Initial input data.
- Ordered sequence of operations.
- Code version or commit hash.
- Language and library versions.
- Configuration parameters affecting randomness.
- Expected and actual outputs.
- RNG state at checkpoints if replaying from mid-run.

### 4.4. Example logging seed alongside trace

~~~python
import random

def make_operations(seed, count, limit):
    rng = random.Random(seed)
    operations = []

    for _ in range(count):
        kind = rng.choice(("insert", "erase", "find"))
        key = rng.randrange(limit)
        operations.append((kind, key))

    return operations


seed = 918273
operations = make_operations(seed, count=20, limit=50)

print("seed:", seed)
print("operations:", operations)
~~~

If a test fails, save both the seed and the `operations` list. When replaying, you can execute the saved trace directly rather than relying on the generator continuing to emit the exact same sequence.

## 5. Workflow for handling a randomized bug

### 5.1. Step 1: Freeze the failure

As soon as a bug is detected:

1. Save the seed.
2. Save the input.
3. Save the operation sequence.
4. Save version and configuration details.
5. Save the error message, stack trace, or output discrepancy.

Do not merely log "bug happened with seed 123". A seed alone does not tell which operations the structure received if the program has multiple RNGs or call order changes.

### 5.2. Step 2: Replay accurately

Write a small test running only the failing trace. If the test fails to reproduce, check:

- Is the same seed used at the exact same initialization point?
- Is any component calling the global RNG?
- Were extra random calls added during setup?
- Did operation order or traversal order change?
- Did hash seed, library version, or parallel scheduling differ?

### 5.3. Step 3: Minimize the input

A trace with millions of operations is usually hard to understand. Try removing subsets of operations and checking whether the bug still triggers. Repeat to find the shortest or small enough trace to explain.

You can shrink:

- Number of elements.
- Number of distinct keys.
- Number of operations.
- Value range.
- String lengths.
- Number of edges or vertices.
- Number of queries.

While shrinking, keep the same seed or save the generated random decisions. If changing the input alters the number of RNG calls, the structure shape may shift and the bug can vanish.

### 5.4. Step 4: Convert into a regression test

Once a minimal case is found:

- Record the minimal trace as a fixture.
- Preserve the seed if the bug depends on the RNG stream.
- Add assertions for the violated invariant.
- Run the test on every code change.
- Keep the test isolated from other randomized tests.

A good regression test does not merely confirm the bug disappeared; it clearly documents which invariant must be protected.

## 6. What is adversarial input?

**Adversarial input** is data deliberately chosen to expose weaknesses in a structure or algorithm: bad running time, rapid memory growth, excessive collisions, unbalanced trees, or boundary bugs.

Adversarial input is not necessarily malicious data. In testing, we proactively craft extreme cases to evaluate design limits.

### 6.1. Categories of data worth testing

- Data sorted ascending.
- Data sorted descending.
- All elements equal.
- Heavy duplicates.
- Extremely small and extremely large values.
- Negative keys, zero keys, and keys near domain boundaries.
- Empty input and single-element input.
- Sizes just below, at, and just above powers of two.
- Strings with long repeated characters.
- Path, star, or clique graphs.
- Many keys sharing the same hash in a custom hash table.
- Alternating insert/erase/query sequences causing continuous structural churn.

There is no single universal adversarial dataset for all structures. Choose cases matching the invariants and randomization mechanism the structure relies on.

## 7. Adversarial inputs for randomized structures

### 7.1. Treap

A treap combines key search order with priority heap order. If priorities are generated independently and properly distributed, expected treap height for a fixed key set is O(log n).

Cases to test:

- Ascending keys.
- Descending keys.
- Keys inserted in random order.
- Many duplicate keys if the API permits them.
- Colliding priorities if the priority domain is finite.
- Seeds producing unusually tall trees.

Ascending keys do not automatically unbalance a randomized treap if priorities are independent of keys. Even so, it remains a good case to catch comparison bugs, boundary handling, and wrong assumptions about insertion order.

If priorities are predictable and an adversary can choose keys after learning priorities, the independence assumption between data and randomness can break down. For systems facing active adversaries, consider predictability, seed rotation, and resource limits.

### 7.2. Skip list

A skip list uses random node heights to build search levels. Height is typically generated from a geometric distribution with probability p of advancing to the next level.

Test:

- Single element only.
- Ascending and descending sequences.
- Heavy duplicate keys per API policy.
- Seeds generating many low-height nodes.
- A few nodes with unusually large heights.
- Consecutive deletions of tall-level nodes.
- Alternating insertions and deletions at the same key.

Search complexity is expected O(log n) assuming heights are sampled properly; worst-case can still be O(n).

### 7.3. Randomized quicksort and quickselect

Randomized quicksort picks pivots randomly. For a fixed input and independent pivot choices, expected time is O(n log n). Worst-case remains O(n²) if partitions are repeatedly skewed to the extreme.

Test:

- Ascending array.
- Descending array.
- All elements equal.
- Many duplicate elements.
- Nearly sorted array.
- Array with one extreme minimum or maximum element.
- Seeds causing pivot sequences that produce bad partitions.

Quicksort using three-way partitioning or dedicated handling for pivot-equal regions is generally better when duplicates are common. For quickselect, test finding the minimum, maximum, and median; expected time is O(n), yet worst-case can still be O(n²).

### 7.4. Hash table

A hash table can degrade when many keys fall into the same bucket or probe cluster. Cases to test:

- Keys with identical hashes.
- Sequential keys.
- Keys sharing similar bit patterns.
- Table load near resize thresholds.
- Repeated insertions and deletions.
- Distinct key objects treated as equal by `__eq__`; check the equality-and-hash contract.
- Custom hash functions with poor distribution.

Randomized hashing or keyed hashing makes deliberate collisions harder for an adversary to craft, yet does not replace testing hash quality, resizing, and resource limits.

### 7.5. Summary table

| Structure | Random component | Data/traces to test | Metrics to observe |
| --- | --- | --- | --- |
| Treap | Priority | Ascending/descending keys, varied seeds, colliding priorities | Height, comparison count |
| Skip list | Level height | Insertion orders, deleting tall nodes, seeds | Level count, search steps |
| Randomized quicksort | Pivot | Sorted, reversed, many equal elements | Comparison count, recursion depth |
| Quickselect | Pivot | k at endpoints, k in middle, many duplicates | Partition count |
| Hash table | Hash seed or salt | Collisions, probe clusters, high load | Probe count, bucket length |

## 8. Expected time is not a worst-case guarantee

### 8.1. Three bounds to distinguish

- **Worst-case:** maximum time across all inputs and all possible random choices.
- **Expected time:** average over the algorithm's random distribution, with input held fixed in the analysis model.
- **Amortized time:** average over an operation sequence via cost analysis, not necessarily using probability.

For example, randomized quicksort has O(n log n) expected time, yet still has O(n²) worst-case. A treap with random priorities has O(log n) expected height, yet trees of height O(n) still exist.

### 8.2. Fixed input vs. adaptive adversary

Many expected-time proofs assume the input is fixed before the algorithm draws random values. If an adversary observes random choices before choosing the next input, that assumption can break.

For example, if treap priorities leak before an adversary picks keys, they can choose keys correlated with priorities to force a bad shape. With a secret seed and key-independent priorities, crafting adversarial inputs is harder, yet resource limits and testing are still necessary.

### 8.3. A fixed seed can expose a bad configuration

A fixed seed is great for testing and reproduction. Yet if a production deployment uses a known fixed seed, the exact same sequence of choices repeats on every run.

This can create a stable target for an adversary who knows the algorithm. For structures in untrusted environments, consider unpredictable seed sources and appropriately protected hash algorithms; do not rely on a secret seed as the sole defense.

## 9. Managing seeds in testing

### 9.1. Fixed seed for regression tests

~~~python
import random

def build_test_data(seed, size):
    rng = random.Random(seed)
    return [rng.randrange(-1000, 1001) for _ in range(size)]


def test_repeatable_input():
    first = build_test_data(2026, 100)
    second = build_test_data(2026, 100)

    assert first == second
~~~

Fixed tests keep outcomes stable across runs in compatible environments. When libraries or algorithms change, if a specific sequence differs, tests may need updating; what matters is checking properties and correct outputs.

### 9.2. Multiple fixed seeds for broader coverage

~~~python
import random

SEEDS = [7, 19, 101, 2026, 918273]

def test_many_seeds():
    for seed in SEEDS:
        rng = random.Random(seed)
        values = [rng.randrange(1000) for _ in range(200)]

        assert all(0 <= value < 1000 for value in values)
~~~

In data structure tests, replace illustrative assertions with real invariants: traversal order, query results, element count, heap property, or inorder sequence.

### 9.3. Reproducible fuzz testing

~~~python
import random

def run_random_trace(seed, operation_count):
    rng = random.Random(seed)
    operations = []

    for _ in range(operation_count):
        operation = rng.choice(("insert", "erase", "query"))
        key = rng.randrange(-20, 21)
        operations.append((operation, key))

    return operations


seed = 13579
trace = run_random_trace(seed, 500)

# If the test fails, save this seed and trace as a regression fixture.
~~~

Fuzz tests should combine:

- A seeded generator.
- A simple, trustworthy oracle.
- Invariant checks after every operation or at checkpoints.
- Size bounds so failures can be minimized.
- Saving the trace upon failure.

### 9.4. Differential testing

Compare the optimized structure against a simple reference model. For example, a treap can be compared against a sorted Python list or a list-simulated multiset; a custom hash table can be compared against `dict`.

~~~python
def check_sorted_structure(structure, reference):
    actual = list(structure.inorder())
    expected = sorted(reference)

    assert actual == expected
~~~

After each random operation, update both the structure and the reference model, then compare results. If a mismatch occurs, the seed and trace enable reproduction.

## 10. Recording environment and other non-deterministic sources

### 10.1. Information worth saving

A bug report should contain at minimum:

| Field | Example |
| --- | --- |
| Seed | 20261130 |
| RNG | Python random.Random |
| Language version | Python 3.x.y |
| Library versions | Relevant package names and versions |
| Commit | Commit hash or build version |
| Input | Minimal file or data |
| Operation trace | Ordered list of operations |
| Hash seed | PYTHONHASHSEED value if relevant |
| Parallelism | Worker/thread count and work partitioning |
| Outcome | Expected and actual |
| Checkpoint | RNG state if replaying mid-run |

Do not clutter every log with irrelevant details. Record enough so another person can reconstruct the same execution conditions.

### 10.2. Hash randomization in Python

Python may apply hash randomization to types such as strings and bytes. A process's hash seed can affect hash values and iteration order of certain hash-based structures.

`PYTHONHASHSEED` is set before launching the process. It is not the `random.Random` seed and cannot be changed by assigning a variable inside the program once the interpreter has started.

If a bug depends on `set` iteration order or string key hashes, record the hash seed and rerun with the same setting. However, never rely on `set` iteration order as a stable program contract.

### 10.3. Parallelism

When multiple threads share one RNG, the order in which threads draw numbers can depend on scheduling. Even with the same seed, one thread may draw first in one run and second in another.

Ways to reduce dependency:

- Use a separate RNG per worker.
- Assign seeds/substreams by stable worker ID.
- Log work assignments and traces.
- Avoid making pass/fail outcomes depend on task completion order.
- When strict reproducibility is required, save the generated random choices or trace.

## 11. Seeds for testing vs. seeds for security

### 11.1. Ordinary PRNGs

Python's `random.Random` suits simulations, randomized algorithms, and reproducible tests. It is not designed to protect secrets against an active observer.

Do not use it to generate:

- Temporary passwords.
- Login tokens.
- Encryption keys.
- Nonces requiring unpredictability.
- Security seeds for protocols.

### 11.2. Cryptographic randomness sources

When unpredictable values are needed, use `secrets` or the OS CSPRNG source.

~~~python
import secrets

token = secrets.token_urlsafe(32)
random_value = secrets.randbits(128)
~~~

If a structure requires unpredictable random choices in an adversarial environment, directly use an appropriate CSPRNG source such as `random.SystemRandom()` or the corresponding `secrets` API. Do not pick a secret seed and pass it to `random.Random(seed)` expecting the generator to become cryptographically secure; `random.Random` is a deterministic PRNG and is not designed for that purpose.

Distinguish goals:

- Reproducible tests: fixed seed, stored in fixtures.
- Unpredictable production: use a CSPRNG for choices requiring unpredictability; if only using a seed to initialize an algorithm, separately evaluate the predictability of the chosen PRNG.
- Production debugging: save safe traces/inputs and loggable metadata; avoid writing sensitive secrets into logs.

An unpredictable seed does not replace secure structure design, input size limits, timeouts, and collision handling.

### 11.3. Do not turn secret seeds into leaked log data

If a seed is used to defend against adversaries, logging the seed can forfeit unpredictability. Consider:

- Test environments can log seeds in plaintext.
- Production can log event IDs, sanitized traces, or protected state.
- If internal replay is required, store seeds in an access-controlled log store.
- Never include sensitive seeds in public error messages.

## 12. A replayable bug report template

The template below is short enough to attach to an issue or regression test:

~~~text
Bug title:
Structure/algorithm:
Seed:
RNG and version:
Language version:
Commit:
Hash seed (if relevant):
Parallel config:
Minimal input:
Operation sequence:
Expected result:
Actual result:
Violated invariant:
Command or test to replay:
~~~

Illustrative example:

~~~text
Bug title: Treap inorder missing key after erase/insert sequence
Structure: Randomized treap
Seed: 424242
RNG: random.Random
Input: keys = [8, 3, 12, 5]
Operation sequence:
  insert(8), insert(3), insert(12), erase(8), insert(5)
Expected result: [3, 5, 12]
Actual result: [3, 12]
Invariant: inorder must contain exact active key multiset
~~~

This example illustrates the report format and does not assert that a specific seed triggers a bug in any particular treap implementation.

## 13. Common pitfalls

**Pitfall 1 — Recording only the seed without the input.** Same seed with different data can make the algorithm invoke the RNG a different number of times or in a different order.

**Pitfall 2 — Recording input without the operation sequence.** For mutable structures, the order of insert, erase, and query can determine shape and error state.

**Pitfall 3 — Using a global RNG across multiple components.** One component adding a random call shifts the random sequence of another component.

**Pitfall 4 — Assuming a seed guarantees identical results across all versions.** APIs, internal algorithms, or call order may change; record runtime and library versions.

**Pitfall 5 — Testing with only a single seed.** One stream does not represent all structural shapes; use multiple seeds and boundary data.

**Pitfall 6 — Shrinking input without preserving the random stream.** Dropping operations can shift RNG positions and make the bug disappear; save the trace or checkpoint state.

**Pitfall 7 — Measuring only average running time.** Good expected time does not rule out worst-case; measure high percentiles, tree height, comparisons, and probes.

**Pitfall 8 — Thinking sorted data always breaks randomized structures.** With independent pivots or priorities, fixed sorted data does not automatically trigger worst-case; consider the randomization mechanism and adaptive adversaries.

**Pitfall 9 — Using `random.Random` for secrets.** This PRNG is for simulation and testing, not cryptographic use.

**Pitfall 10 — Confusing `PYTHONHASHSEED` with the `random` module seed.** The two mechanisms are independent and configured differently.

**Pitfall 11 — Sharing one RNG across threads and expecting identical traces.** Thread scheduling can alter consumption order.

**Pitfall 12 — Not recording version and commit.** A bug can vanish or change after upgrading algorithms, dependencies, or runtimes.

**Pitfall 13 — Not checking invariants after every operation.** Checking only the final result leaves long traces and makes locating the first corrupting operation difficult.

**Pitfall 14 — Treating a secret seed as the sole defense.** Systems still need proper hashing, resource limits, input validation, and resilience.

## 14. Practice exercises with answers

### Exercise 1 — Two RNGs with the same seed

Two `random.Random(42)` objects receive the exact same five `randrange(100)` calls. What is expected in the same compatible environment?

**Answer:** Both output sequences match because initial state and call order are identical.

### Exercise 2 — Adding one call

A program adds one extra RNG call before generating treap priorities. Why can the tree shape change even though the seed is unchanged?

**Answer:** The new call consumes one value from the stream, shifting subsequent calls to later values.

### Exercise 3 — Seed and state

How does a seed differ from the state returned by `getstate()`?

**Answer:** A seed initializes the RNG; state describes the current internal state to continue or replay from a checkpoint.

### Exercise 4 — Regression testing

A bug only appears with seed 918273. What should be saved besides the seed?

**Answer:** Input, operation sequence, RNG, runtime/dependency versions, commit, and expected/actual results.

### Exercise 5 — Treap

If priorities are independent of keys, does inserting ascending keys automatically skew a treap like an ordinary BST?

**Answer:** No. Shape also depends on random priorities; ascending keys should still be tested to verify logic and assumptions.

### Exercise 6 — Skip list

Does a skip list have O(log n) worst-case for search?

**Answer:** No. O(log n) is expected under the height distribution; worst-case can still be O(n).

### Exercise 7 — Quicksort

Does randomized quicksort have O(n log n) worst-case?

**Answer:** No. Expected time is O(n log n), worst-case is O(n²).

### Exercise 8 — Hash table

Why craft colliding keys when testing a custom hash table?

**Answer:** To test bucket/probing handling, performance degradation, resizing, and correctness when many keys share hashes.

### Exercise 9 — Dedicated RNG

Why pass an RNG into a treap's constructor?

**Answer:** To control the seed, isolate the random stream, and reproduce bugs without depending on the global RNG.

### Exercise 10 — Fuzz testing

A fuzz test runs 1,000 operations and fails. What information enables replay?

**Answer:** Seed plus the operation trace; if other non-deterministic sources exist, also log state/checkpoints and environment.

### Exercise 11 — Bug minimization

Why can removing operations make a bug disappear even when keeping the same seed?

**Answer:** The number of RNG calls or structural state changes, so the priority/pivot/level stream no longer aligns.

### Exercise 12 — Security

Should `random.Random` be used to generate password reset tokens?

**Answer:** No. Use `secrets` or the OS CSPRNG source.

### Exercise 13 — Hash seed

Is `PYTHONHASHSEED` the seed of `random.Random`?

**Answer:** No. It controls process-level hash randomization for applicable data types.

### Exercise 14 — Adaptive adversary

Why may an expected-time proof on fixed inputs not apply directly when an adversary can observe random choices?

**Answer:** The adversary can select subsequent inputs based on leaked random information, breaking the independence assumption between input and random choices.

## 15. Testing and bug-reproduction workflow

When testing a randomized data structure, follow this sequence:

1. **Choose RNG:** use a suitable generator and create a dedicated RNG instance per component.
2. **Choose seeds:** use fixed seeds for regression tests; use multiple seeds for fuzz/property tests.
3. **Record trace:** save input data and all operations in order.
4. **Verify invariants:** check the structure after each operation or checkpoint.
5. **Compare against oracle:** use a simple structure as a reference model.
6. **Monitor metrics:** log tree height, comparison counts, probe counts, partition counts, or level counts.
7. **Save environment:** runtime version, dependencies, commit, hash seed, and parallelism configuration where relevant.
8. **Replay:** rerun using the saved seed and trace; if needed, restore RNG state at a checkpoint.
9. **Minimize:** strip unnecessary operations and data while preserving the bug-triggering condition.
10. **Regression:** add the minimal test to the fixed test suite.
11. **Expand seeds:** run additional fixed seeds and boundary data to catch similar bugs.
12. **Assess adversaries:** if input is untrusted, evaluate seed predictability, collision crafting, and worst-case exploitation.

A strong test suite combines deterministic tests with reproducible randomized tests. Deterministic tests guard known bugs; fuzz tests uncover new cases; traces and seeds turn new discoveries into regression tests.

## 16. Summary

A **seed** initializes a PRNG's state; **RNG state** allows continuing or replaying from a specific point. The same seed only reproduces the same sequence of choices when the generation algorithm, call order, and related conditions stay compatible. A good bug report must therefore store inputs, operation trace, versions, and environment configuration.

For treaps, skip lists, randomized quicksort, quickselect, and hash tables, adversarial inputs should target each structure's specific mechanism. Test ascending/descending data, duplicates, collisions, boundary sizes, and multiple seeds; and track invariants and performance metrics rather than measuring only average running time.

Use fixed seeds to reproduce bugs and build regression tests. Use dedicated RNGs to isolate components. When unpredictability is needed, use appropriate cryptographic randomness sources and layered defenses. **Reproducibility helps fix bugs; adversarial testing reveals limits; both must go hand in hand with expected and worst-case analysis.**
