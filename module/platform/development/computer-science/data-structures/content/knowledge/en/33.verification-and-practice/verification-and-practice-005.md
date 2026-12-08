# Random Operation Sequence Generation and Minimal Failing Case Discovery

> **Chapter:** Verification and Practice
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

A data structure may pass simple examples yet still fail after a long sequence of operations: inserting and removing many elements, updating duplicate keys, reading in an empty state, resizing multiple times, or interleaving operations at capacity boundaries. Hand-writing every case cannot cover all those combinations.

**Operation-sequence-based testing** (*stateful/property-based testing*) generates ordered commands, executes them on the structure under test, and compares against a simple reference model. When a discrepancy is found, **shrinking** or **delta debugging** shortens the sequence and simplifies arguments to find a small case that still reproduces the exact failure.

This lesson covers generating reproducible sequences, checking invariants after each command, comparing against a reference model, shrinking failing cases, and preserving evidence for debugging. Examples use a stack because its contract is concise; the exact same methodology applies to dynamic arrays, queues, hash tables, trees, heaps, and graphs.

Module description: Build data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learn invariants, operations, and time and memory complexity to select the right structure for each problem. Operation-sequence testing verifies those invariants and operation contracts across many changing states.

## 1. Why Generate Operation Sequences?

A unit test usually calls a single operation with a few fixed inputs. That helps check specific cases, yet many bugs appear only when state has already been mutated beforehand.

For example, a stack might work when only pushing or only popping, yet fail when:

1. Pushing an element.
2. Popping until the stack returns to empty.
3. Popping one more time.

The bug might sit in a counter, top pointer, reused memory slot, or stale leftover value. Testing only `push(5)` followed by `pop()` will never expose it.

Generating operation sequences produces histories such as:

```text
push(8) -> push(3) -> peek() -> pop()
   -> push(-2) -> pop() -> pop() -> pop()
```

Each command mutates or observes the current state. The outcome of a later command depends on earlier commands, so command ordering itself is part of the test input.

### 1.1. Stateful Testing and Property-Based Testing

- **Property-based testing:** automatically generates diverse inputs and checks one or more general properties.
- **Stateful testing:** generates a command sequence where each command operates on the state produced by preceding commands.
- **Differential testing:** runs the same command sequence on two implementations or on the structure under test and a reference model, comparing results.
- **Fuzzing:** automatically generates diverse inputs, often with randomness or mutation, to uncover bugs the test author never anticipated.

These techniques complement one another. A state-machine test frequently combines random command generation, per-step property checks, and comparison against an oracle.

### 1.2. Why Are Long Sequences Useful?

Long sequences traverse rare state transitions:

- A structure transitions from empty to single-element and back to empty.
- Size crosses resize or shrink thresholds.
- A hash table hits collisions, deletes an entry mid-probe-cluster, and re-inserts.
- A tree receives ascending, descending, or repeated keys.
- A heap handles many duplicate keys or empties down to the last element.
- A circular queue wraps `head`/`tail` past the buffer end back to the start.
- A persistent structure creates multiple versions and branches back to an older version.

A bug may take hundreds of commands to surface. Shrinking aims to turn that long history into a short, readable example easily converted into a regression test.

## 2. Reference Models and Invariants

Before generating commands, define the data structure's contract. A *reference model* is a simple, trustworthy implementation specifying correct behavior.

### 2.1. Choosing an Independent Oracle

For a stack, a Python list serves as the model:

- `push(x)` corresponds to `list.append(x)`.
- `pop()` removes the last element; if empty, returns `None` per our example contract.
- `peek()` reads the last element without removing it; if empty, returns `None`.
- Size is `len(model)`.
- Contents from bottom to top are the list itself.

The reference model should be simple and independent of the implementation under test. If both share the same complex algorithm or buggy helper, they may fail identically and miss the bug.

### 2.2. Checking More Than Return Values

After each command, check observable aspects:

1. Does the return value match the model?
2. Is the size accurate?
3. Are element contents and order accurate?
4. Are internal invariants preserved?
5. Does the operation throw the right exception type under the right conditions?

For a stack, core invariants include:

- Size is non-negative.
- Size equals the number of stored nodes or elements.
- If empty, there is no top element.
- If non-empty, `peek()` returns the last pushed-and-unpopped element.
- Popping neither drops nor duplicates remaining elements.

If the structure hides its contents, inspect via public APIs, iterators, snapshots, or a test-only invariant checker. Avoid coupling to non-contract implementation details when the goal is verifying external behavior.

### 2.3. Oracles for Other Structures

| Structure Under Test | Simple Reference Model | Properties to Compare |
|---|---|---|
| Dynamic array | Python list | length, index, insert/delete, order |
| Stack | Python list | LIFO, peek, empty, size |
| Queue/deque | `collections.deque` | FIFO, both ends, empty, size |
| Set | Python set | membership, add/remove, size |
| Map/hash table | `dict` | get/put/delete, key/value, size |
| Min-heap | sorted list or `heapq` | min, pop order, multiset |
| BST | set/dict and sorted key list | search, inorder, min/max, invariants |
| Graph | edge set and adjacency map | edges, degrees, reachability, paths |
| Persistent map | independent `dict` snapshots | old versions unchanged, per-version contents |

A reference model may be slower than the real structure. That is fine: it runs in tests on small or medium data as an oracle.

## 3. Designing a Command Generator

A good generator creates meaningful states rather than picking operations uniformly at random with equal probabilities.

### 3.1. Defining the Command Language

For the stack in this lesson, each command is one of three kinds:

- `push(value)`: pushes an integer onto the top.
- `pop()`: removes and returns the top element, or `None` if empty.
- `peek()`: reads the top element without changing the stack, or `None` if empty.

A command can be represented as `(kind, value)`. For argument-free commands, `value` is ignored.

### 3.2. State-Aware Command Generation

If `pop` is chosen too often while the stack is empty, most of the sequence just tests one empty branch. The generator can track the model's expected depth to balance commands:

- When empty, favor `push` while retaining some probability for empty `pop`/`peek`.
- When non-empty, distribute `push`/`pop`/`peek` to exercise diverse transitions.
- Values should include negative numbers, 0, positive numbers, repeated values, and values near type boundaries.

Python example (using built-in generic syntax from Python 3.9+):

```python
from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Op:
    kind: str
    value: int = 0


def generate_trace(seed: int, length: int) -> list[Op]:
    rng = random.Random(seed)
    depth = 0
    trace: list[Op] = []

    for _ in range(length):
        if depth == 0:
            kind = rng.choices(
                ("push", "pop", "peek"),
                weights=(7, 2, 1),
                k=1,
            )[0]
        else:
            kind = rng.choices(
                ("push", "pop", "peek"),
                weights=(4, 4, 2),
                k=1,
            )[0]

        if kind == "push":
            value = rng.choice((rng.randint(-100, 100), 0, -1, 1))
            trace.append(Op("push", value))
            depth += 1
        else:
            trace.append(Op(kind))
            if kind == "pop" and depth > 0:
                depth -= 1

    return trace
```

The `depth` variable tracks only the expected contract state, never inspecting internal state of the structure under test. This lets the generator produce valid sequences while still intentionally probing empty `pop`/`peek`.

### 3.3. Intentional Boundary Data Generation

Uniform randomness rarely hits exact boundary values. Increase probability for critical cases:

- `0`, `1`, `-1`.
- Minimum/maximum values of the numeric type in use.
- Duplicate keys and distinct keys sharing the same hash.
- Indices `0`, `size - 1`, `size`, `-1`.
- Sizes just below, right at, and just above resize thresholds.
- Capacities that are powers of two and values adjacent to them.
- Ascending, descending, and alternating large/small sequences.
- Consecutive pushes/pops or repeating the exact same operation.

Hand-crafted patterns can be mixed into random traces. Randomness discovers novel combinations; boundary patterns ensure fragile zones are always tested.

### 3.4. State-Aware Does Not Mean Valid-Only Commands

Test both groups:

- **State-valid commands:** push when space exists, pop when elements exist, access valid indices.
- **Boundary or invalid commands:** pop when empty, delete missing keys, access out-of-range indices, enqueue into a full bounded queue.

The contract must clearly state whether the second group returns an error, returns a sentinel, or throws an exception. A generator can verify correctness only when expected behavior is known.

## 4. Replay and Differential Testing

Each trace must execute from a fresh state for reproducible results. Never reuse a structure mutated by a previous test run.

The example below assumes the stack under test exposes `push`, `pop`, `peek`, `len`, and an iterator traversing bottom-to-top. In the code, `sut` is the *system under test*—the structure being verified.

```python
class ReplayFailure(AssertionError):
    def __init__(self, kind: str, detail: str):
        self.kind = kind
        super().__init__(detail)


def replay(make_stack, trace: list[Op]) -> None:
    sut = make_stack()
    model: list[int] = []

    for index, op in enumerate(trace):
        if op.kind == "push":
            sut.push(op.value)
            model.append(op.value)

        elif op.kind == "pop":
            expected = model.pop() if model else None
            actual = sut.pop()

            if actual != expected:
                raise ReplayFailure(
                    "pop-result",
                    f"step={index}, op={op}, expected={expected}, actual={actual}",
                )

        elif op.kind == "peek":
            expected = model[-1] if model else None
            actual = sut.peek()

            if actual != expected:
                raise ReplayFailure(
                    "peek-result",
                    f"step={index}, op={op}, expected={expected}, actual={actual}",
                )

        else:
            raise ValueError(f"unknown operation: {op.kind}")

        if len(sut) != len(model):
            raise ReplayFailure(
                "size",
                f"step={index}, expected size={len(model)}, actual size={len(sut)}",
            )

        if list(sut) != model:
            raise ReplayFailure(
                "contents",
                f"step={index}, expected={model}, actual={list(sut)}",
            )
```

After each command, the harness compares the return value, size, and entire element order. If the structure lacks an iterator, replace the final check with a snapshot or sufficient public queries to verify the contract.

### 4.1. Preserving Failure Evidence

When a test fails, record:

- Seed and generator version.
- The full ordered trace.
- Index of the first failing command.
- Failure kind: wrong pop result, wrong size, wrong contents, or exception.
- Pre- and post-command states if safely obtainable.
- Code version, compiler/runtime, and relevant configuration.

Saving only the seed is insufficient. If the generator algorithm evolves, the same seed may produce a different trace. Save the concrete trace as well for stable replay.

### 4.2. Failure Signature

A shrinker must know whether a candidate still reproduces the **same bug**. Checking only "any exception occurred" can morph the original bug into a different one, e.g., deleting a setup operation so a constructor or API throws an unrelated error.

A simple approach is computing a failure signature:

```python
def failure_signature(make_stack, trace):
    try:
        replay(make_stack, trace)
    except ReplayFailure as exc:
        return ("replay", exc.kind)
    except Exception as exc:
        return ("exception", type(exc).__name__)
    return None
```

This signature preserves the violated invariant kind or exception type. For complex systems, extend the signature with error codes, invariant names, logical locations, or stable message fragments. Avoid putting the step index in the signature since indices shift as commands are deleted.

## 5. Finding Bugs Across Multiple Seeds

Each seed produces an independent trace. When a trace fails, stop or save it for shrinking rather than merely printing "test failed".

```python
def find_failure(make_stack, seed_count: int, length: int):
    for seed in range(seed_count):
        trace = generate_trace(seed, length)
        signature = failure_signature(make_stack, trace)

        if signature is not None:
            return seed, signature, trace

    return None
```

In real runs, use multiple seed ranges, varying trace lengths, and time budgets. For example, run hundreds of seeds with short traces first to catch common bugs, then run some seeds with longer traces to uncover rare interactions.

Finding no failures means only that no bug was triggered in the tested traces. It does not prove the data structure is correct for all operation sequences.

## 6. Delta Debugging: Shortening Operation Sequences

A failing trace may hold thousands of commands when only a handful are needed to trigger the bug. **Delta debugging** finds a smaller subset that preserves the failure condition.

Core idea:

1. Split the trace into chunks.
2. Try dropping each chunk and re-running from a fresh state.
3. If the target failure still occurs, keep the shortened trace.
4. Otherwise, increase granularity and test smaller chunks.
5. Stop when no chunk can be dropped under the current strategy while keeping the failure.

### 6.1. The ddmin Algorithm

The helper `same_failure(candidate)` returns `True` when `candidate` reproduces the same failure signature as the original trace.

```text
DDMIN(trace):
    current = trace
    granularity = 2

    while current is not empty:
        split current into granularity roughly equal chunks

        for each chunk:
            candidate = current without chunk

            if same_failure(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                restart loop

        if no chunk could be removed:
            if granularity >= len(current):
                stop
            granularity = min(len(current), 2 * granularity)

    return current
```

Illustrative Python implementation:

```python
def ddmin(trace, same_failure):
    current = list(trace)
    granularity = 2

    while current:
        chunk_size = (len(current) + granularity - 1) // granularity
        reduced = False

        for start in range(0, len(current), chunk_size):
            candidate = current[:start] + current[start + chunk_size:]

            if same_failure(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        if granularity >= len(current):
            break

        granularity = min(len(current), granularity * 2)

    return current
```

Each candidate must be replayed from scratch using a fresh instance. Reusing an instance from an earlier candidate leaves stale state that invalidates shrinking results.

### 6.2. 1-Minimal vs. Globally Shortest

A **1-minimal** result under command deletion means no single remaining command can be deleted individually while still reproducing the same bug. It is not necessarily the absolute shortest trace among all possible sequences.

For example, a shrinker may yield a 4-command trace where no individual command can be removed, whereas a completely different sequence needs only 3 commands. Finding the global minimum generally requires broader search and many more runs.

The outcome also depends on allowed transformations: if the shrinker only deletes commands without modifying arguments, it cannot discover smaller argument values that still trigger the bug.

## 7. Shrinking Arguments and Simplifying Commands

After reducing command count, simplify arguments:

- Large integers → `0`, `1`, `-1`, then progressively smaller magnitudes.
- Indices → `0`, `1`, `size - 1`, `size`.
- Strings → empty string, single character, shorter prefixes.
- Arrays → drop elements, shrink length.
- Keys → small values or keys chosen to preserve collisions.
- Capacities → smaller values still preserving the failure condition.

Example function generating simpler integers:

```python
def smaller_ints(value: int) -> list[int]:
    candidates: list[int] = []

    if value != 0:
        candidates.append(0)
    if value > 1:
        candidates.append(1)
    if value < -1:
        candidates.append(-1)

    current = value
    while abs(current) > 1:
        if current > 0:
            current = current // 2
        else:
            current = -((-current) // 2)

        if current not in candidates and current != value:
            candidates.append(current)

    return candidates


def shrink_values(trace, same_failure):
    current = list(trace)
    index = 0

    while index < len(current):
        op = current[index]
        changed = False

        if op.kind == "push":
            for value in smaller_ints(op.value):
                candidate = current.copy()
                candidate[index] = Op("push", value)

                if same_failure(candidate):
                    current = ddmin(candidate, same_failure)
                    changed = True
                    break

        if changed:
            index = 0
        else:
            index += 1

    return current
```

This function prioritizes simple values like 0 and ±1, then tries halving magnitudes. Whenever a simpler value still reproduces the same bug, it accepts that value and re-runs `ddmin` because some commands may have become redundant.

For other data types, write shrinkers respecting value domains and contracts. Never replace a key with another value if doing so destroys the hash collision causing the failure.

### 7.1. Combining Steps into a Complete Shrinker

```python
def minimize_trace(make_stack, trace):
    target = failure_signature(make_stack, trace)

    if target is None:
        raise ValueError("trace does not fail")

    def same_failure(candidate):
        return failure_signature(make_stack, candidate) == target

    current = ddmin(trace, same_failure)
    current = shrink_values(current, same_failure)
    current = ddmin(current, same_failure)
    return current
```

This illustrates a shrinker for `push`/`pop`/`peek`. For other structures, adapt argument simplification and preserve inter-command dependencies.

## 8. Example: Shrinking a Stack Bug to Three Commands

Suppose a stack has a bug: after popping the last element, a subsequent pop on the empty stack returns the previously popped value instead of `None`.

Intentionally buggy code:

```python
class BuggyStack:
    def __init__(self):
        self.items = []
        self.last_popped = None

    def push(self, value):
        self.items.append(value)

    def pop(self):
        if self.items:
            self.last_popped = self.items.pop()
            return self.last_popped

        return self.last_popped  # BUG: empty stack should return None

    def peek(self):
        return self.items[-1] if self.items else None

    def __len__(self):
        return len(self.items)

    def __iter__(self):
        return iter(self.items)
```

Suppose a fuzzer generates a long trace, such as:

```text
push(41), peek(), push(-8), pop(), push(12),
pop(), pop(), push(6), pop(), pop(), ...
```

After shrinking commands and arguments, the failure can condense to:

```text
1. push(0)
2. pop()
3. pop()
```

Execution trace:

| Step | Command | Expected Result | Buggy Result |
|---:|---|---|---|
| 1 | `push(0)` | Stack contains [0] | Stack contains [0] |
| 2 | `pop()` | Returns 0, stack empty | Returns 0, stack empty |
| 3 | `pop()` | Returns None | Returns 0 again |

No single command in this three-command trace can be deleted while still triggering the stale-value bug:

- Drop `push(0)`: no prior value exists to be returned again.
- Drop the first `pop()`: the element remains in the stack on the last pop.
- Drop the second `pop()`: no operation reads the empty stack.

This is an example of **1-minimal under command deletion**. The original 41, -8, or 12 values do not matter; the shrinker reduces them to 0 to strip away irrelevant details.

A regression test added after fixing the bug should retain this small trace. The fuzzer discovered the bug; the regression test ensures it never returns in future code changes.

## 9. Keeping Bugs Reproducible and Avoiding Bad Shrinks

Shrinking only works when every candidate is evaluated under reproducible conditions.

### 9.1. Always Reset State

Each candidate must start from the exact same initial state. Never run a subsequent candidate on an instance modified by an earlier candidate. If the structure depends on an initialization seed, record that seed separately.

### 9.2. Preserve the Exact Failure Signature

If the original bug is `pop-result`, do not accept a candidate merely because it triggers `IndexError` on a different command. Preserving the violated invariant or error kind keeps the shrinker focused on the same target.

### 9.3. Respect Preconditions and Dependencies

Some commands are valid only after setup commands. For instance, `delete(key)` may require a prior `put(key, value)` to test the existing-key deletion path. Arbitrarily deleting setup commands can turn the test into a different precondition error.

Handle this by:

- Generating commands with explicit preconditions.
- Using dependency-aware shrinkers.
- Checking whether candidates remain valid for the target scenario.
- Allowing invalid commands while preserving the specific failure kind under test.

### 9.4. Non-Deterministic Failures

Bugs depending on races, timing, or thread scheduling may vanish when the shrinker re-runs. In those cases, record schedules or yield points, not just logical command lists.

If a failure does not reproduce reliably, you can:

- Re-run each candidate multiple times.
- Use a controlled scheduler or systematic concurrency testing.
- Record an event log with timestamps/sequence numbers.
- Narrow execution conditions, thread counts, and workloads.
- Distinguish low-probability failures from confirmed fixes.

Never claim a candidate eliminated a bug just because a single run passed.

## 10. Extending to Other Data Structures

Each structure requires a command language, a reference model, and a state-aware generator.

### 10.1. Dynamic Array

Commands: `append`, `insert(index, value)`, `delete(index)`, `get(index)`, `set(index, value)`.

The reference model is a list. Check size, element order, valid indices, boundary behavior, and capacity crossings. Shrinkers should try index 0, end of array, just out of bounds, and small values.

### 10.2. Queue and Deque

Commands: `enqueue`, `dequeue`, `push_front`, `push_back`, `pop_front`, `pop_back`.

The reference model is `deque`. Focus on empty/full, alternating both ends, ring-buffer wraparound, small capacities, and sequences driving `head`/`tail` past the array end.

### 10.3. Hash Table and Map

Commands: `put`, `get`, `delete`, `contains`, `clear`.

The reference model is `dict`. Generate duplicate keys, delete missing keys, update values, colliding keys, load factors near resize thresholds, and insert/delete sequences accumulating tombstones.

Beyond API outcomes, check element count, key uniqueness, and reachability of all live keys. To test collisions, use key types with controlled hashes.

### 10.4. Search Trees and Balanced Trees

Commands: `insert`, `delete`, `find`, `min`, `max`, `range`.

The reference model can be a set or dict, producing a sorted key list to compare against inorder traversal. Check BST ordering, parent pointers, height, balance factors, or colors depending on tree type.

Generate ascending, descending, alternating min/max, duplicate sequences, and root/leaf/two-child deletions. Shrinkers should preserve parent-child relationships needed to reproduce rotation or rebalancing bugs.

### 10.5. Heaps and Priority Queues

Commands: `push`, `peek_min`, `pop_min`, `replace`, `clear`.

The reference model can be a sorted list or `heapq`. Check minimum element, element multiset, pop order, and parent-child heap invariants.

Generate many duplicate keys, negative values, interleaved push/pop sequences, and sorted/reverse-sorted inputs.

### 10.6. Graphs

Commands: `add_vertex`, `remove_vertex`, `add_edge`, `remove_edge`, `neighbors`, `reachable`.

The reference model can be a vertex set and edge set. Check symmetry for undirected graphs, absence of edges to deleted vertices, degrees, reachability, and BFS/DFS outputs.

Generate self-loops, duplicate edges, isolated vertices, connected components, cycles, and edges to non-existent vertices per contract.

### 10.7. Persistent and Versioned Structures

Commands must carry versions: `set(version, key, value)`, `get(version, key)`, `delete(version, key)`, `fork(version)`.

The reference model is independent `dict` snapshots. Verify updating a new version does not alter old versions, branches do not leak state, and queries target the right version.

Shrinkers must preserve commands creating versions referenced by later commands; version names can be renamed and unrelated branches removed.

## 11. Generating Interleavings for Concurrent Structures

For concurrent structures, generating a single sequential list of operations is not enough. You need multiple threads and execution schedules to test different interleavings.

For example, two threads operating on a queue:

```text
Thread A: enqueue(1) -------- dequeue()
Thread B:          enqueue(2) -------- dequeue()

The scheduler can interleave internal steps of operations,
not merely reorder two complete calls.
```

A controlled testing approach:

1. Generate commands per thread.
2. Insert yield points at sensitive steps: after atomic loads, before CAS, after reading pointers, and before publishing nodes.
3. Use a seed or controlled scheduler to choose which thread runs next.
4. Record invocations/responses and the execution step schedule.
5. Check whether the history is linearizable against a sequential model.
6. Shrink both commands and the schedule while preserving causal constraints.

For lock-free structures, test pausing a thread right after reading state before CAS. For lock-based structures, test pausing a thread while holding a mutex. For wait-free structures, verify per-operation step bounds under scheduler and platform assumptions.

Concurrency shrinking is harder than sequential trace shrinking because deleting a step can break happens-before relations or yield an invalid schedule. Shrink schedules with awareness of event pairs, lock ownership, atomic events, and dependencies.

## 12. Effective Test Execution Strategies

Fuzzing can generate millions of commands yet miss a branch if the generator lacks state awareness or boundary bias. Test quality hinges on generator and oracle design.

### 12.1. Combining Multiple Input Sources

- Fixed examples for core scenarios.
- Property-based random traces for broad combinations.
- Saved seeds from previous runs to reproduce regressions.
- A regression corpus holding every minimal trace that ever exposed a bug.
- A boundary corpus for capacity, indices, duplicates, and empty/full.
- Mutations of known-good traces by inserting, deleting, or altering commands.

### 12.2. Tracking Coverage

Beyond line/branch coverage, stateful tests should track:

- Command kinds executed.
- State transition pairs, e.g., `empty → one element → empty`.
- Minimum/maximum sizes reached.
- Counts of resizes, rehashes, rotations, or wraparounds.
- Ratios of invalid vs. valid commands.
- Counts of collisions, duplicates, root deletions, or empty/full states.

Coverage reveals which regions the generator is exploring. It does not prove correctness, but it highlights blind spots in command generation.

### 12.3. Managing Cost

If each trace has k commands, one replay runs up to k operations. Shrinking evaluates many candidates, so total cost can be many times the initial fuzzing run.

Ways to reduce cost:

- Use short traces in fast feedback loops and long traces in background runs.
- Stop immediately at the first failure to preserve the failure index.
- Cache results for already-tested candidates.
- Shrink by chunks first, then shrink arguments.
- Set timeouts or replay caps.
- Maintain a corpus and re-run only new traces or known failing traces quickly.

Never optimize a shrinker by skipping oracle checks or reusing state across candidates; that invalidates results.

## 13. Workflow from Random Failure to Regression Test

A practical workflow applicable to any structure:

1. Write operation contracts and invariants.
2. Choose an independent reference model.
3. Build a state-aware, boundary-biased generator.
4. Run traces with reproducible seeds.
5. Stop at the first discrepancy and save the failure signature.
6. Shrink command count via delta debugging.
7. Shrink values, indices, and arguments.
8. Replay the minimal trace on the updated build to confirm.
9. Convert the minimal trace into a permanent regression test.
10. Keep seeds/traces in a corpus for future runs.

Bug reports should include the command sequence, seed, expected/actual values, first failing step, configuration, and code version. A minimal trace is far more valuable than a thousand-line log because it isolates the exact operation relationship needed to trigger the bug.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| Random tests replace unit tests | Keep unit tests for core cases; random tests explore combinations |
| Saving the seed alone suffices to reproduce | Save the trace too because generators can change |
| Only return values need comparison | Check size, contents, and invariants after every command |
| Reference models must be fast | Models can be slow as long as they are simple and trustworthy |
| Removing one chunk yields the shortest trace | Usually achieves only 1-minimal under tried transformations |
| Any failure counts as the same bug | Shrinkers must preserve the target failure signature |
| Deleting any command is always safe | Commands may depend on prior state or setup |
| No bugs found means the structure is correct | It only means the current tests found no bugs |
| Stress tests prove lock-free/wait-free progress | Progress guarantees require reasoning; tests only aid bug hunting |
| Concurrency shrinking just deletes events | Must preserve invocation/response pairs and schedule causality |

## 15. Practice Exercises and Hints

**Exercise 1 — Reference Model.** Why use a list as an oracle for a stack instead of another stack with the same implementation?

*Hint:* A simple, independent model prevents two implementations from sharing the same algorithmic bug.

**Exercise 2 — Stateful Test.** Why are `push(5)`, `pop()` insufficient to test popping an empty stack?

*Hint:* You need another `pop` after the stack has returned to empty.

**Exercise 3 — State-Aware Generator.** When a stack is empty, how should the generator adjust command probabilities?

*Hint:** Increase `push` probability while keeping some `pop`/`peek` probability to test the empty contract.

**Exercise 4 — Boundary Values.** Name four value groups to prioritize in random tests.

*Hint:* `0`, `±1`, type extremes, duplicates, and boundary indices are strong choices.

**Exercise 5 — Differential Testing.** If the SUT returns the right `pop` value yet has the wrong `size`, will the harness catch it?

*Hint:* Yes, if it checks `size` after every command.

**Exercise 6 — Seed.** Why save the trace in addition to the seed?

*Hint:* Changes to the generator can cause the same seed to emit a different command sequence.

**Exercise 7 — Failure Signature.** Why not accept any exception when shrinking a wrong-result bug?

*Hint:* A candidate might trigger an unrelated new error; preserve the original invariant violation or exception type.

**Exercise 8 — Delta Debugging.** What does `ddmin` do when removing a chunk still reproduces the failure?

*Hint:* Keeps the shorter candidate and continues shrinking on the reduced trace.

**Exercise 9 — 1-Minimal.** Is a 1-minimal trace guaranteed to be globally shortest?

*Hint:* No; it only means no single command can be deleted under the current deletion rule.

**Exercise 10 — Argument Shrinking.** Why is `0` often a useful shrink candidate?

*Hint:* It is simple, readable, and usually preserves bugs independent of value magnitude.

**Exercise 11 — Preconditions.** The shrinker removes `push(7)` before `pop()` and hits a new empty-pop error. How should this be handled?

*Hint:* Preserve the original failure signature or constrain candidates to scenario preconditions.

**Exercise 12 — Hash Table.** What kinds of keys should be generated to test collisions and deletions?

*Hint:* Duplicate keys, distinct keys sharing a hash, deleting keys mid-probe-cluster, and re-inserting.

**Exercise 13 — Balanced Trees.** Which key sequences expose rotation/rebalance bugs easily?

*Hint:* Ascending, descending, alternating min/max, duplicates, and deleting roots or two-child nodes.

**Exercise 14 — Graph.** What simple reference model works for an undirected graph?

*Hint:* A vertex set and a canonicalized edge-pair set; also verify adjacency symmetry.

**Exercise 15 — Concurrent Schedule.** Why is randomizing call order alone insufficient to test a lock-free stack?

*Hint:* Bugs can appear between internal steps like loads, reading `next`, and CAS; interleavings must be controlled.

**Exercise 16 — Regression.** After shrinking a bug down to three commands, what should be done with that trace?

*Hint:* Turn it into a permanent regression test and keep it in the corpus.

---

**Key Takeaways:** Operation-sequence generation tests data structures across changing states. Reference models supply expected outcomes; state-aware, boundary-biased generators explore many paths. When a failure occurs, save the seed, trace, and failure signature, then use delta debugging to drop unnecessary chunks and shrink arguments. A 1-minimal result may not be globally shortest, yet is usually compact enough to understand and reproduce. Convert minimal traces into regression tests to stop bugs from returning; for concurrent structures, also record and shrink interleaving schedules and causal relations.
