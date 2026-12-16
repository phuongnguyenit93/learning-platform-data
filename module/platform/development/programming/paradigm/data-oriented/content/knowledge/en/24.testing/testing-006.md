# Comparing Data Layouts Against a Single Golden Result Set

## Learning Objectives

After this lesson, you can:

1. Explain why changing from **Array of Structures (AoS)** to **Structure of Arrays (SoA)**, sparse sets, chunk/archetype ECS, or other memory layouts must be verified for **observable equivalence**, not just measured for speed.
2. Distinguish **business specification**, **fixed test data (fixture)**, **golden expected result**, **reference implementation (oracle)**, and **optimized implementation**.
3. Build a shared test suite for multiple layouts without coupling test code to slot positions or internal array structures.
4. Compare **IDs, values, counts, ordering, errors, versions, post-update state, snapshot retention**, and ownership contracts accurately.
5. Design a Java 17 example comprising an **immutable reference model, `RowStore`, and `ColumnStore`**, all producing the exact hand-computed results, including failed updates due to overflow.
6. Use **differential testing**, **property-based testing**, **metamorphic testing**, and **mutation testing** to expand coverage beyond a few fixed examples.
7. Choose comparators for **integers, floats, ordered/unordered data, multisets, JSON, and serialization**; avoid masking bugs via overly wide tolerances or over-normalization.
8. Test boundary cases of **SIMD tails, batch boundaries, ECS swap-remove, synchronized maps/indices, parallel execution, and execution-order changes**.
9. Distinguish **correctness tests** from **benchmarks**; performance conclusions are meaningful only when all candidates do the same work and pass the same contract.
10. Plan repeatable layout-migration testing in CI with explicit seeds/versions and diagnostics by ID, field, and processing step.

---

## 1. The Problem: Optimizing Layout Without Changing the Answer

In a simulation system, each entity has:

- A persistent identifier ID.
- Position `x, y`.
- Velocity `vx, vy`.
- `enabled` status.

The system must update positions of enabled entities, compute statistics, and support lookup by ID. When entity counts reach millions, a team wants to change the representation:

```text
Before (AoS):
  entities = [
    { id, x, y, vx, vy, enabled },
    { id, x, y, vx, vy, enabled },
    ...
  ]

After (SoA):
  ids[]     x[]     y[]     vx[]     vy[]     enabled[]
   |        |       |       |        |          |
   +--------+-------+-------+--------+----------+
                 same logical slot
```

SoA can enable linear scans, reduce pointer chasing, or leverage cache/SIMD. At the same time, it introduces new risks:

- `x[i]` accidentally pairs with `vy[i+1]`.
- One column is reordered while another is not.
- `idToSlot` is not updated after `swap-remove`.
- An update writes halfway and hits an exception.
- A SIMD loop reads/writes past the last element.
- A parallel version changes reduction order, breaking deterministic results.
- Old snapshots suddenly mutate when internal columns are reused.

**Testing requirement:** given the same inputs and command sequence, all implementations must produce **the exact contracted results**.

This lesson **"Comparing Data Layouts Against a Single Golden Result Set"** belongs to the **Testing** chapter of the **DATA_ORIENTED_PROGRAMMING** module. In Data-Oriented Programming thinking, we define **contracts and data transformations** first, then let Data-Oriented Design adapt layouts to access patterns and performance. **Optimization is not a license to change business truth.**

### 1.1. Try an Example Before Optimizing

Sample data:

| ID | x | y | vx | vy | enabled |
|---:|---:|---:|---:|---:|---|
| 30 | 5 | −2 | 3 | 0 | true |
| 10 | −10 | 4 | −2 | 1 | true |
| 40 | 9 | 9 | 9 | 9 | false |
| 20 | 0 | 0 | 0 | 0 | true |

**Specification** rule: with `ticks = 2`, if `enabled=true` then:

\[
x'=x+vx\cdot ticks,\qquad
y'=y+vy\cdot ticks.
\]

If `enabled=false`, keep position unchanged. `id`, `vx`, `vy`, and `enabled` never change. Arithmetic uses `long` integers and **errors on overflow**, never wrapping silently.

**Hand-computed** results, sorted by ID for readability:

| ID | x' | y' | Why? |
|---:|---:|---:|---|
| 10 | −14 | 6 | −10 + (−2)×2, 4 + 1×2 |
| 20 | 0 | 0 | Velocity is 0 |
| 30 | 11 | −2 | 5 + 3×2, −2 + 0×2 |
| 40 | 9 | 9 | Disabled, not updated |

Statistics include only `enabled` entities:

\[
count=3,\qquad \sum x=-3,\qquad \sum y=4.
\]

This is the first **golden fixture**. If both `RowStore` and `ColumnStore` produce `sumX=-2`, comparing them against each other still PASSES if they share the same bug; **golden expected** catches the error.

### 1.2. Why Not Check Only a Checksum?

A checksum/hash spots differences quickly when comparing large data, yet:

- Collisions are possible.
- It can hide swapped elements if hashing ignores order.
- It does not tell which field or ID failed.
- It can change due to serialization canonicalization.

Use checksums for **fast filtering**, paired with concrete value comparisons and diagnostics by ID/field. For small or medium result sets, direct comparison is clearest.

## 2. "Equal" Must Be Defined Before Writing Assertions

Two representations can lay out data differently while carrying the same meaning. Distinguish **what is observable** from **internal details**.

| Property | Usually Part of Contract? | What to Check |
|---|---|---|
| ID and per-ID values | **Yes** | `find(id)` and fields match |
| Record count | **Yes** | No dropped or duplicated entities |
| Aggregated values | **Yes** | Count, sum, min/max match |
| `snapshot()` API order | Depends on contract | If order is promised, compare lists directly |
| Internal slot order | Usually **no** | Permitted to change if mappings are right |
| Array capacity/size | Usually no | Measure only for performance/resources |
| Thread task assignment | Usually no | Never assume execution order |
| Overflow policy | **Yes** | Exact error, no partial updates |
| Missing/null/duplicate | **Yes** | Accurate error classification |
| Version and atomicity | When promised by API | Successful batch bumps version; error leaves it unchanged |
| Old snapshots | When API promises immutable snapshots | Unchanged after later updates |
| Concurrency/visibility | When API promises thread safety | Never observe half-committed batches |
| Resource limits | When published by API | Max batch/depth/bytes/timeout |
| Serialization and schema | For external consumers | Compatible schema/units/encoding |

If an API returns records in **creation order**, replacing them with hash-map iteration order is a bug. If the API **does not promise order**, tests must not accidentally enforce internal ordering, while still verifying **result multisets** and identities.

### 2.1. Minimal Contract for the Example

- IDs are positive and unique integers.
- `Particle` contains `x, y, vx, vy` as `long`; `enabled` is boolean.
- When creating a Store, inputs are checked for duplicate IDs and null values.
- `step(ticks)` with `ticks >= 0` updates enabled entities using exact arithmetic in the `long` domain.
- `step(0)` is a no-op and does not increment version.
- Successful `step(ticks > 0)` increments version **once**, even if velocities are 0.
- If any multiplication/addition overflows, the entire batch **is not written**, and version stays unchanged.
- `find(id)` returns `Optional.empty()` when not found; `id <= 0` is invalid input.
- `snapshot()` returns a list in **creation order**, containing immutable values at that version.
- `statistics()` computes count, `sumX`, `sumY` for enabled entities; if sums overflow `long`, throw rather than wrap.
- Adding/removing entities after creation is disallowed in this demo; ECS structural changes are discussed separately.
- Public calls on a single Store are synchronized under one owner; cross-Store/cross-process transactions are not promised.

This is an **intentional specification** for testing. Not every game engine or ECS must use this exact version semantics.

### 2.2. Error Contracts Are Also Outputs

In testing, "output" is not only the `Particle` list. It can be:

```text
OperationResult =
  Success(value, version)
  | InvalidInput(reason)
  | DuplicateId(id)
  | NotFound(id)
  | ArithmeticOverflow
  | ResourceLimitExceeded
```

The Java example below uses exceptions and `Optional` instead of the union above. Regardless of representation, all implementations must **match the same error policy**. Never let an optimized version return an "approximate result" when the standard rejects the input.

### 2.3. Keep Physical Layout Private

A good test calls:

```java
store.step(2);
List<Particle> actual = store.snapshot();
```

not:

```java
// Anti-pattern in contract tests:
assertEquals(expectedX, columnStore.positionsX()[2]);
```

If a test depends on slot 2 or private arrays, a valid layout change can break the test even though behavior stayed intact. Use two test layers:

1. **Black-box contract tests**: use API/IDs, runnable across multiple implementations.
2. **White-box representation invariant tests**: verify internal mapping/length/capacity/slots per implementation when genuinely needed.

Never use private-slot tests as a substitute for testing business outputs.

## 3. Four Kinds of "Standards" to Distinguish

### 3.1. Golden Fixture: Independently Computed Inputs and Expected Outputs

```text
Fixture:
  IDs 10,20,30,40; position, velocity, enabled
Action:
  step(ticks=2)
Golden:
  ID 10 -> (-14, 6)
  ID 20 -> (0, 0)
  ID 30 -> (11, -2)
  ID 40 -> (9, 9)
  enabled count=3, sumX=-3, sumY=4
```

Expected values should be **explicitly written in tests**, never generated by calling the implementation under test. If you write:

```java
var expected = new OptimizedStore(input)
    .stepAndSnapshot(2);
var actual = new OptimizedStore(input)
    .stepAndSnapshot(2);
```

two calls sharing the same bug still PASS. Goldens must come from an independent source: hand calculation, mathematical spec, or verified historical data.

### 3.2. Reference Model: An Implementation Prioritizing Clarity

A reference model is typically:

- Short, direct, easy to review.
- Unoptimized for SIMD, caches, or parallelism when unnecessary.
- Built on simple data structures.
- Representing errors/overflows accurately per contract.
- Backed by golden tests so the reference itself does not hide bugs.

A reference model **is not automatically truth**: if it shares the same buggy helper as the optimized version or misses an edge case, differential testing still misses it.

### 3.3. Differential Testing: Comparing Two or More Implementations

```mermaid
flowchart TD
    I["Shared input + command sequence"] --> R["Reference model"]
    I --> A["AoS / RowStore"]
    I --> B["SoA / ColumnStore"]
    I --> C["Future ECS / chunk store"]
    R --> N["Normalize per contract"]
    A --> N
    B --> N
    C --> N
    N --> Q["Compare outputs, errors, versions, snapshots"]
    Q --> D["Mismatch => diagnose ID/field/step"]
```

Strength: with multiple backends, a single test suite can check equivalence across thousands of inputs/command traces.

Weakness: if all backends call the same broken calculation helper, tests still PASS. **Place golden fixtures and independent properties alongside differential testing.**

### 3.4. Metamorphic Testing: Checking Relations Between Runs

When computing expected outputs for millions of inputs is hard, a **metamorphic relation** may be known upfront.

For example, when there is no overflow and no intermediate side effects:

\[
step(a+b)(s) = step(b)(step(a)(s))
\]

for **Particle positions and attributes**, given `a,b >= 0` and constant velocity formulas.

**Version warning:** calling `step(a)` then `step(b)` can increment version **twice**, whereas one `step(a+b)` increments **once**. The relation applies to **entity values**, not to version if the contract counts commits.

Other useful relations:

- `step(0)` changes neither state nor version.
- A disabled entity keeps its position across steps.
- Looking up the same ID after changing physical storage order returns the same entity.
- Adding a disabled entity does not affect enabled-group statistics (except total entity count if exposed by the API).
- Splitting an exact sum scan into chunks and merging yields the same result when the numeric domain permits.
- Serialization round-trips preserve values, units, and versions per schema.

**Never invent invalid relations**: with floats, multi-step updates can differ bitwise from single-step updates due to rounding; in collision/physics with state-dependent forces, `step(a+b)` may not hold.

## 4. Golden Result Sets Need Clear Provenance and Lifecycles

A trustworthy test suite manages expected data as a **versioned contract**.

### 4.1. What Should Metadata Describe?

A golden dataset can attach:

```yaml
fixtureId: movement-small-v1
specVersion: movement-contract-1
unit: integer-position-per-tick
operation: step
ticks: 2
expected:
  enabledCount: 3
  sumX: -3
  sumY: 4
```

This is an illustrative fixture snippet **within the lesson**, not a request to create a YAML file in the workspace.

Useful information:

- Version of rules and schema.
- Measurement/arithmetic units, overflow policy.
- Input order, ID space, null/duplicate policy.
- Applied transformations.
- Expected results and how they were manually verified.
- Tool/language details if special serialization rules apply.
- Rationale whenever expected values change due to a contract update.

### 4.2. Goldens Must Never Auto-Update on Every Test Failure

A common mistake: snapshot tests fail and a developer clicks "update snapshots" to make everything green without inspecting the diff. If optimized code has a bug, the new golden **legitimizes the bug**.

Workflow:

1. Test detects a difference.
2. Diagnose whether the contract changed or the implementation is buggy.
3. If a contract change was intentional, document the version/migration.
4. Review diffs of expected outputs by ID/field.
5. Only then approve the new golden.

Never use "expected outputs were regenerated" as sufficient condition to declare correctness.

### 4.3. Test Data Is Not Real Personal Data

Golden fixtures should be small, safe to publish in the repository, and free of tokens, real customer IDs, private documents, or sensitive data. If realistic distributions are needed for benchmarking, use authorized data and sanitize it per policy.

## 5. Result Normalization: When Appropriate, When Dangerous?

### 5.1. Sort by ID If Order Is **Not** in the Contract

If an API returns an unordered set of entities, two backends might return:

```text
Backend A: [ID 30, ID 10, ID 20]
Backend B: [ID 10, ID 20, ID 30]
```

Values can still be identical. In that case, normalizing by ID before comparing is reasonable:

```java
List<Particle> canonical = particles.stream()
    .sorted(Comparator.comparingInt(Particle::id))
    .toList();
```

However, you must still check **ID uniqueness**. If a backend returns two records with `ID=10` and drops `ID=30`, converting to `Map<ID,Particle>` with last-wins can mask the bug:

```java
// Do not use for normalization before checking duplicates:
map.put(particle.id(), particle); // Can overwrite duplicate IDs.
```

### 5.2. Compare Lists Directly If Order **Is** in the Contract

In this lesson's Java example, `snapshot()` **promises insertion order**. Therefore compare:

```java
assertEquals(expectedInInputOrder, actualSnapshot);
```

If you blindly sort expected and actual before comparing, an implementation returning the wrong order still PASSES. The same suite can additionally check canonical-by-ID for content, yet must never drop order checks when the API promises order.

### 5.3. Distinguish Set, Multiset, and List

- **Set:** order does not matter; duplicate elements are meaningless or disallowed.
- **Multiset:** order does not matter, yet **multiplicity** matters.
- **List:** both order and multiplicity usually matter.

For example, `SELECT amount_cents FROM orders` without `ORDER BY` can return multiple rows with the same amount. Converting results to `Set<Long>` drops multiplicity and invalidates the test. Use a canonical multiset (value → count) or bag comparison, with accurate NULL and numeric-type policies.

### 5.4. Never Break Ownership Boundaries When Canonicalizing

A result holding mutable objects can be modified by a writer while tests sort/compare, causing false failures or false passes. Capture a **stable snapshot**, then canonicalize immutable values. Never treat a live mutable view as a golden.

## 6. Arithmetic Comparisons: Exact, Tolerance, and Domain Invariants

### 6.1. Integers and Fixed-Point

For integer tick positions and cent amounts:

- Expect exactness in the `long` domain.
- Use `Math.multiplyExact`, `Math.addExact` when the contract requires failing on overflow.
- Compare with direct equality.
- Never use epsilon/tolerance to hide a one-unit error.

```java
long xNext = Math.addExact(
    x,
    Math.multiplyExact(vx, ticks)
);
```

If an optimized version uses silently wrapping `long` addition while the reference uses exact arithmetic, they diverge near `Long.MAX_VALUE`. Tests must include overflow cases and **post-error state**.

### 6.2. Float64: Why Two Valid Results Can Differ Bitwise

In floating-point, `(a+b)+c` does not always equal `a+(b+c)` bit for bit. When changing:

- Traversal order.
- Batch splitting.
- Parallel stream reduction trees.
- SIMD instructions, FMA, and compiler flags.

results can change in the last digits. Before picking a tolerance, ask **what kind of correctness the business requires**:

1. **Bitwise reproducibility:** exact bit equality, including appropriate NaN/signed-zero rules.
2. **Absolute tolerance:** \(|a-b|\le\epsilon_{abs}\).
3. **Relative tolerance:** \(|a-b|\le\epsilon_{rel}\cdot\max(|a|,|b|)\).
4. **Combined absolute + relative:** useful when mixing near-zero and large values.
5. **ULP bound:** comparing by float representation distance, when backed by numerical analysis.

Never pick an arbitrarily huge epsilon and "wave through" business discrepancies.

### 6.3. Common Tolerance Formula

\[
|actual-expected|
\le \epsilon_{abs}
+\epsilon_{rel}\cdot\max(|actual|,|expected|).
\]

Example Java helper:

```java
static boolean nearlyEqual(
    double actual,
    double expected,
    double absoluteEpsilon,
    double relativeEpsilon
) {
    if (!Double.isFinite(actual)
        || !Double.isFinite(expected)
        || !Double.isFinite(absoluteEpsilon)
        || !Double.isFinite(relativeEpsilon)
        || absoluteEpsilon < 0
        || relativeEpsilon < 0) {
        return false;
    }

    // Under this example policy, +0.0 and -0.0 are considered close.
    if (actual == expected) {
        return true;
    }

    double scale = Math.max(
        Math.abs(actual),
        Math.abs(expected)
    );
    double difference = Math.abs(actual - expected);
    double allowance = absoluteEpsilon
        + relativeEpsilon * scale;

    // Reject infinite differences or tolerances that overflow to Infinity.
    return Double.isFinite(difference)
        && Double.isFinite(allowance)
        && difference <= allowance;
}
```

**Note:** this helper rejects `NaN`/`Infinity` and non-finite epsilons, treats `+0.0` and `-0.0` as close, and rejects cases where difference/allowance overflows to `Infinity`. This is still only an example: decide separately on signed-zero policies, precision, overly wide epsilons, and domain arithmetic rules. "Approximately equal" is **not transitive**: A close to B and B close to C does not guarantee A close to C; never use a tolerance comparator directly as `equals/hashCode` for maps/sets.

### 6.4. Relational Tests Differ from Single-Value Tests

For vector movement, beyond concrete expected outputs, verify:

- Disabled entities do not change positions.
- IDs, velocities, and `enabled` flags stay unchanged during `step`.
- Enabled entities receive the exact addition in domain.
- No entities are created or dropped.
- Statistics equal sums computed directly from the snapshot.
- Version changes only according to rules.

These invariants catch bugs that a total sum misses: two entities with opposite-signed errors still yield the right sum.

## 7. Boundary Cases That Determine Layout Optimization Reliability

### 7.1. Data Sizes

At minimum, test \(N\) values:

- `N=0`, empty store.
- `N=1`, single record.
- `N=W-1`, `N=W`, `N=W+1` where `W` is vector/chunk width.
- `N=2W-1`, `N=2W`, `N=2W+1`.
- Several random `N` values not divisible by `W`.
- `N` large enough to exceed caches and match production memory when benchmarking.

Specifically for vector width 8, test `0,1,7,8,9,15,16,17`. Never test only one million elements, because a large array divisible by `W` can hide tail bugs.

### 7.2. Update Parameters

- `ticks=0`.
- `ticks=1`.
- Large `ticks` without overflow.
- `ticks<0` per error contract.
- Zero velocity.
- Negative velocity, negative position.
- Values near `Long.MAX_VALUE`/`Long.MIN_VALUE`.
- A disabled entity with huge velocity — **must not falsely trigger overflow** if rules update only enabled entities.

### 7.3. Identity and Indexing

- Sparse IDs: `1, 10007, 9000001`.
- Non-ascending IDs.
- Reversed input order.
- Duplicate IDs.
- Missing IDs.
- Reordering/chunk compaction, sparse-set swap-remove.
- Entity deleted and ID/slot reused under generation policy.

### 7.4. Ownership and State

- Caller mutates input list after Store creation.
- Caller holds an old snapshot across multiple steps.
- A writer fails mid-batch.
- Reader calls before/after commit.
- Two workers write disjoint data.
- Two workers accidentally write the same field/component.
- Store shared after construction via safe publication.

Golden result sets should include **before/after states** across multiple commands, not just one `step` response.

## 8. Test Architecture: One Specification, Many Adapters

To avoid duplicating tests per layout, create a **contract interface** and factory.

```mermaid
flowchart TD
    C["Contract fixtures + operation traces"] --> H["Test harness"]
    H --> R["ReferenceModel"]
    H --> A["RowStore / AoS"]
    H --> B["ColumnStore / SoA"]
    H --> E["Future Chunked/ECS store"]
    R --> V["Value snapshots"]
    A --> V
    B --> V
    E --> V
    V --> K["Compare expected, errors, state, version"]
```

Test model:

```text
Input fixture
    |
    +--> oracle/reference
    +--> row-oriented implementation
    +--> column-oriented implementation
    +--> future implementation
    |
Sequence:
    assert initial view
    step(2)
    assert golden fixture
    step(0)
    assert no-op version
    step(invalid)
    assert exception + no mutation
    getById/missing
    assert old snapshot unchanged
```

**Important:** never let the harness call `positionsX[]` directly just because the SoA backend has that array. Only each backend's adapter knows how to retrieve components by ID or build typed snapshots.

### 8.1. Base Tests and Specialized Tests

A sensible structure:

| Test Layer | Purpose |
|---|---|
| Contract suite | Every implementation returns identical business results |
| Oracle/golden suite | Verifies the reference model is free of implementation bugs |
| Representation invariant suite | ID→slot map, array lengths, archetype membership |
| Property/metamorphic suite | Generates diverse inputs and operation sequences |
| Concurrency stress suite | Ownership, visibility, atomicity per contract |
| Serialization compatibility suite | Schema/version/encoding and round-trips |
| Benchmark suite | Compares costs once correctness PASSES |

Never use benchmark tests to replace correctness suites; a faster backend that computes the wrong answer is still **FAILED**.

## 9. Java 17 Example: One Golden Set for Three Implementations

The next example uses:

- **ReferenceStore**: reference model prioritizing clarity, using a value list and linear lookup.
- **RowStore**: uses `Particle[]`, looking up IDs via a Map.
- **ColumnStore**: stores each attribute in primitive arrays behind the same interface.

All three appear only behind the **`Store` interface**, tested against the **hand-computed golden expectations** from section 1.

The Java snippets in sections 10 through 13 are **concatenated in order into a single file `LayoutContractDemo.java`**. They form one public class; only the last snippet has the closing `}` for the entire class.

### 9.1. Why Use Integers for Position and Velocity?

Using `long` immediately establishes:

- Exact update formulas.
- Integer expected outputs.
- Concrete overflow policy via `Math.multiplyExact` and `Math.addExact`.
- Equality checks using `equals`, avoiding arbitrary epsilons.

These are **illustrative position-and-velocity-per-tick units**. If a product uses meters/second and floating-point delta-time, the golden suite must specify rounding/integration rules separately.

### 9.2. Distinguishing Two Kinds of Changes

**Preserves the same contract:**

- `Particle[]` → primitive columns.
- Linear lookup → ID→slot Map.
- Different chunk traversal orders if output contract stays unchanged.
- SIMD/scalar tails producing exact contracted results.

**May be a contract change:**

- Switching `long` exact to approximate `double`.
- Returning snapshots in arbitrary slot order instead of input order.
- Dropping overflow checks.
- Making `step(0)` increment version.
- Failing to distinguish duplicate IDs from not-found IDs.
- Allowing partial batch commits on error.

Never call items in the second group "merely layout optimizations".

## 10. Declaring the Contract and Data Types

Create the opening section of `LayoutContractDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class LayoutContractDemo {
    private LayoutContractDemo() {}

    public record Particle(
        int id,
        long x,
        long y,
        long vx,
        long vy,
        boolean enabled
    ) {
        public Particle {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Particle ID must be positive"
                );
            }
        }
    }

    public record Stats(
        long version,
        long enabledCount,
        long sumX,
        long sumY
    ) {}

    public interface Store {
        void step(long ticks);
        Optional<Particle> find(int id);
        List<Particle> snapshot();
        Stats statistics();
        long version();
    }

    // Serves only Store construction boundaries, not as a math oracle.
    private static List<Particle> checkedInput(
        List<Particle> input
    ) {
        Objects.requireNonNull(input, "input");
        List<Particle> copy = List.copyOf(input);

        Set<Integer> seenIds = new HashSet<>();
        for (Particle particle : copy) {
            if (!seenIds.add(particle.id())) {
                throw new IllegalArgumentException(
                    "Duplicate ID: " + particle.id()
                );
            }
        }
        return copy;
    }

    private static void checkStepArguments(
        long ticks,
        long version
    ) {
        if (ticks < 0) {
            throw new IllegalArgumentException(
                "ticks must be non-negative"
            );
        }
        if (ticks > 0 && version == Long.MAX_VALUE) {
            throw new IllegalStateException(
                "Version exceeds long range"
            );
        }
    }

    private static int requirePositiveId(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException(
                "find requires a positive ID"
            );
        }
        return id;
    }
```

### 10.1. Characteristics of the Domain Types

- `Particle` is a primitive-only record, exposing no mutable arrays or objects.
- Two `Particle`s with matching fields satisfy value-semantic `equals` via `record`.
- `Stats` carries `version` to detect queries based on mismatched states.
- `Optional.empty()` means a valid ID that does not exist.
- `checkedInput` rejects lists containing nulls via `List.copyOf` and duplicate IDs via `Set`.
- `Store` hides `x[]`, `rows[]`, capacity, slots, and thread scheduling.

### 10.2. Shared Helpers and Oracle Independence

Helpers validating **input/ID/version syntax** can be shared to keep the contract uniform. Yet if both oracle and optimized implementation call the same `advancePosition(...)` helper to compute values, a bug in that helper **propagates to all results**, weakening differential tests.

Therefore in this example:

- `ReferenceStore` has its own arithmetic loop.
- `RowStore` has its own direct calculation.
- `ColumnStore` has its own column-wise calculation.
- Golden expected values are **written independently from hand calculation**.

A bit of intentional duplication in test code helps **prevent common-mode failures**. In production code, you need not duplicate every business rule; here the goal is proving equivalence across data paths.

## 11. `ReferenceStore`: Simple, Snapshot-Immutable Reference Model

`ReferenceStore` holds an immutable `List<Particle>`. Each `step`:

1. Validates arguments.
2. Allocates a new result list without mutating the old list.
3. Computes all enabled particles using exact arithmetic.
4. **Replaces `state` only after all calculations succeed**.
5. Increments version once per contract.

This model prioritizes clarity; it does not optimize for speed, cache locality, or avoiding allocations.

```java
    private static final class ReferenceStore
        implements Store {

        private List<Particle> state;
        private long currentVersion;

        ReferenceStore(List<Particle> input) {
            state = checkedInput(input);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            List<Particle> next = new ArrayList<>(state.size());

            for (Particle old : state) {
                if (!old.enabled()) {
                    next.add(old);
                    continue;
                }

                // Compute directly per spec, layout-agnostic.
                long dx = Math.multiplyExact(
                    old.vx(), ticks
                );
                long dy = Math.multiplyExact(
                    old.vy(), ticks
                );
                long xNext = Math.addExact(old.x(), dx);
                long yNext = Math.addExact(old.y(), dy);

                next.add(new Particle(
                    old.id(),
                    xNext,
                    yNext,
                    old.vx(),
                    old.vy(),
                    old.enabled()
                ));
            }

            // Commit only after every element succeeds.
            state = List.copyOf(next);
            currentVersion++;
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);

            // Intentionally linear, no optimized index.
            for (Particle particle : state) {
                if (particle.id() == id) {
                    return Optional.of(particle);
                }
            }
            return Optional.empty();
        }

        @Override
        public synchronized List<Particle> snapshot() {
            // Particle is immutable, and state is also unmodifiable.
            return state;
        }

        @Override
        public synchronized Stats statistics() {
            long count = 0;
            long sumX = 0;
            long sumY = 0;

            for (Particle particle : state) {
                if (!particle.enabled()) continue;

                count = Math.addExact(count, 1L);
                sumX = Math.addExact(
                    sumX, particle.x()
                );
                sumY = Math.addExact(
                    sumY, particle.y()
                );
            }

            return new Stats(
                currentVersion,
                count,
                sumX,
                sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 11.1. Why Is This a Useful Oracle?

- No ID→slot Map to misalign mappings.
- No separate columns to misalign.
- Never mutates the input object after store creation.
- All changes are computed before replacing `state`.
- `snapshot()` keeps a reference to an immutable historical list across updates.
- Logic closely mirrors the spec formulas, making it easy to review.

**However:** `ReferenceStore` is still human-written code and can have bugs. The golden test from section 1 provides an external verification layer for the reference model. In production, a reference is typically used only on small datasets and tests, not on hot paths.

### 11.2. Atomicity Within What Scope?

`synchronized` keeps calls on **the same Store instance** from interleaving when going through the API. Before commit, the loop operates solely on an unpublished `next`. On overflow, the exception aborts the loop and `state`/`currentVersion` remain intact.

This is atomicity **in RAM of a single instance**, not across processes, databases, or event publishing.

### 11.3. Snapshots and Ownership

`ReferenceStore` returns a `List.copyOf` whose membership is unmodifiable; `Particle` is a primitive-only record. When `step` succeeds, `state` is replaced with a new list, and old snapshots are untouched.

However, if records later hold `double[]`, `Map`, or mutable objects, `List.copyOf` is only a shallow copy of references; you will need defensive copies/ownership or deeply immutable values per contract.

## 12. `RowStore`: AoS with Record Array and ID Lookup Map

`RowStore` uses `Particle[]` to preserve creation order. Each element is a record value. `ID→slot` is built once at construction; since the demo has no create/delete, the mapping never changes.

```java
    private static final class RowStore implements Store {
        private Particle[] rows;
        private final Map<Integer, Integer> indexById;
        private long currentVersion;

        RowStore(List<Particle> input) {
            List<Particle> checked = checkedInput(input);
            rows = checked.toArray(Particle[]::new);

            Map<Integer, Integer> map = new HashMap<>();
            for (int i = 0; i < rows.length; i++) {
                map.put(rows[i].id(), i);
            }
            indexById = Map.copyOf(map);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            Particle[] candidate = rows.clone();

            for (int i = 0; i < rows.length; i++) {
                Particle p = rows[i];
                if (!p.enabled()) continue;

                long nextX = Math.addExact(
                    p.x(),
                    Math.multiplyExact(p.vx(), ticks)
                );
                long nextY = Math.addExact(
                    p.y(),
                    Math.multiplyExact(p.vy(), ticks)
                );

                candidate[i] = new Particle(
                    p.id(),
                    nextX,
                    nextY,
                    p.vx(),
                    p.vy(),
                    p.enabled()
                );
            }

            // Publish candidate only after all calculations succeed.
            rows = candidate;
            currentVersion++;
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);
            Integer slot = indexById.get(id);

            return slot == null
                ? Optional.empty()
                : Optional.of(rows[slot]);
        }

        @Override
        public synchronized List<Particle> snapshot() {
            // Never expose the internal mutable array.
            return List.copyOf(Arrays.asList(rows));
        }

        @Override
        public synchronized Stats statistics() {
            long enabledCount = 0;
            long sumX = 0;
            long sumY = 0;

            for (Particle particle : rows) {
                if (particle.enabled()) {
                    enabledCount =
                        Math.addExact(enabledCount, 1);
                    sumX = Math.addExact(
                        sumX, particle.x()
                    );
                    sumY = Math.addExact(
                        sumY, particle.y()
                    );
                }
            }

            return new Stats(
                currentVersion,
                enabledCount,
                sumX,
                sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 12.1. Comparison with the Oracle

- `RowStore` has `Map<Integer,Integer>` whereas the reference uses linear lookup.
- `RowStore` stores `Particle[]` instead of `List<Particle>`.
- On `step`, `RowStore` clones the array then replaces enabled elements.
- Each lookup by ID must return **the exact `Particle` for that ID**.
- `snapshot` creates an independent list from the array to avoid exposing array mutation.

Despite the different layout, users of `Store` cannot tell them apart from returned values when the contract holds.

### 12.2. Weakness of Updating In Place on the Old Array

Counterexample:

```java
for (int i = 0; i < rows.length; i++) {
    rows[i] = computeNext(rows[i], ticks);
    // If a later element overflows, earlier ones were already overwritten!
}
```

`synchronized` does not solve **partial commit after an exception**: no other thread enters during the method, yet when the exception exits the method, state stays half-mutated.

The example's solution is **compute into a candidate, then commit**. In large engines, cloning the whole array may be costly; you can use two-phase validate/apply, snapshots, command buffers, or proven rollback strategies. Still, tests must verify **the all-or-nothing contract** on errors.

### 12.3. Snapshot Copies Do Not Deep-Copy Arbitrary Objects

Because `Particle` is immutable, `List.copyOf(Arrays.asList(rows))` safely reuses `Particle` values without exposing mutation. If `Particle` contained a reference to a mutable buffer, the list copy would still retain an alias — old-snapshot tests would need to be expanded.

## 13. `ColumnStore`: SoA with Columns Synchronized by Position

`ColumnStore` has `ids[]`, `x[]`, `y[]`, `vx[]`, `vy[]`, and `enabled[]`. It implements the same `Store` interface, yet its representation has **more invariants**:

\[
|ids|=|x|=|y|=|vx|=|vy|=|enabled|.
\]

For every `i`:

\[
indexById.get(ids[i])=i.
\]

A valid update must keep all columns aligned with the **same entity**.

```java
    private static final class ColumnStore implements Store {
        private final int[] ids;
        private long[] xs;
        private long[] ys;
        private final long[] vxs;
        private final long[] vys;
        private final boolean[] enabled;
        private final Map<Integer, Integer> indexById;
        private long currentVersion;

        ColumnStore(List<Particle> input) {
            List<Particle> checked = checkedInput(input);
            int size = checked.size();

            ids = new int[size];
            xs = new long[size];
            ys = new long[size];
            vxs = new long[size];
            vys = new long[size];
            enabled = new boolean[size];

            Map<Integer, Integer> map = new HashMap<>();
            for (int i = 0; i < size; i++) {
                Particle particle = checked.get(i);

                ids[i] = particle.id();
                xs[i] = particle.x();
                ys[i] = particle.y();
                vxs[i] = particle.vx();
                vys[i] = particle.vy();
                enabled[i] = particle.enabled();

                map.put(particle.id(), i);
            }
            indexById = Map.copyOf(map);
        }

        @Override
        public synchronized void step(long ticks) {
            checkStepArguments(ticks, currentVersion);
            if (ticks == 0) return;

            // Two mutable columns are updated in candidates.
            long[] candidateX = xs.clone();
            long[] candidateY = ys.clone();

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) continue;

                long dx = Math.multiplyExact(
                    vxs[i], ticks
                );
                long dy = Math.multiplyExact(
                    vys[i], ticks
                );

                candidateX[i] = Math.addExact(
                    xs[i], dx
                );
                candidateY[i] = Math.addExact(
                    ys[i], dy
                );
            }

            // Commit under monitor after all validation succeeds.
            xs = candidateX;
            ys = candidateY;
            currentVersion++;
        }

        private Particle particleAt(int i) {
            return new Particle(
                ids[i],
                xs[i],
                ys[i],
                vxs[i],
                vys[i],
                enabled[i]
            );
        }

        @Override
        public synchronized Optional<Particle> find(int id) {
            requirePositiveId(id);
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }
            return Optional.of(particleAt(slot));
        }

        @Override
        public synchronized List<Particle> snapshot() {
            List<Particle> output =
                new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                output.add(particleAt(i));
            }
            return List.copyOf(output);
        }

        @Override
        public synchronized Stats statistics() {
            long count = 0;
            long sumX = 0;
            long sumY = 0;

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) continue;

                count = Math.addExact(count, 1L);
                sumX = Math.addExact(sumX, xs[i]);
                sumY = Math.addExact(sumY, ys[i]);
            }

            return new Stats(
                currentVersion, count, sumX, sumY
            );
        }

        @Override
        public synchronized long version() {
            return currentVersion;
        }
    }
```

### 13.1. What Can Go Wrong in SoA Code

**Bug 1: Index mismatch**

```java
// Counterexample: reads another entity's velocity.
candidateX[i] = Math.addExact(
    xs[i],
    Math.multiplyExact(vxs[i + 1], ticks)
);
```

A test comparing only **sums** can accidentally miss this if discrepancies cancel out. Check **every ID and every field**.

**Bug 2: Forgetting `enabled` status**

```java
// Counterexample: every entity is updated, even disabled ones.
candidateX[i] += vxs[i] * ticks;
```

It also uses addition/multiplication that can overflow silently. Golden ID=40 (disabled with non-zero velocity) catches this.

**Bug 3: Committing one column before failing**

```java
// Counterexample:
xs = candidateX;
ys = computeYThatMayThrow(); // Fails => xs already changed!
```

The correct version **computes both x and y completely first**, then publishes under a consistent owner/lock/snapshot mechanism.

**Bug 4: Exposing internal buffers**

```java
// Counterexample:
public long[] positionsX() {
    return xs;
}
```

Callers can mutate `xs` outside the contract, breaking versions and snapshots. The demo returns only immutable `Particle` records.

### 13.2. Limits of Copy-on-Update Design

On every `step`, `ColumnStore` clones two position columns: with millions of entities and high frame rates, this **can be too expensive**. We use it here to clearly express all-or-nothing semantics.

A real optimized engine might:

- Plan updates and check overflow upfront, then write in-place under an owner.
- Use double buffering and publish after a barrier.
- Partition into chunks with explicit versions/ownership.
- Use transaction logs and bounded rollback.
- Use immutable snapshots/copy-on-write with reuse policies.

Never alter the test contract when optimizing the implementation; if a strategy does not guarantee all-or-nothing, that is a **semantics change** requiring approval/versioning, not merely swapping arrays.

### 13.3. Synchronization and Safe Publication

Public methods are `synchronized` on the same instance. After proper construction and safe publication to other threads, readers using the API never observe half-committed states.

This **does not** permit callers to grab arrays via reflection/native aliases and mutate them outside the monitor. Nor does it turn a collection of multiple Stores into a single shared transaction.

## 14. The Test Harness: One Expected Set Run Across All Three Stores

The final part of `LayoutContractDemo.java` contains:

- An input fixture intentionally not ordered by ascending ID.
- Golden results after `step(2)` and after an additional `step(3)`.
- Full snapshot checks preserving **input order**.
- Comparisons for `Stats`, `find(ID)`, and `version`.
- Old snapshots unchanged after subsequent steps.
- `step(0)` and `step(-1)`.
- Duplicate IDs and unchanged state after mid-batch overflow.

This is a **contract test runnable without JUnit**; in production, assertions can be adapted into JUnit tests.

### 14.1. Assertion and Exception-Expecting Helpers

```java
    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void equal(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                + "\nExpected: " + expected
                + "\nActual:   " + actual
            );
        }
    }

    private static void expectException(
        Class<? extends RuntimeException> type,
        Runnable operation
    ) {
        try {
            operation.run();
        } catch (RuntimeException thrown) {
            if (type.isInstance(thrown)) {
                return;
            }
            throw new AssertionError(
                "Wrong exception type: " + thrown,
                thrown
            );
        }
        throw new AssertionError(
            "Missing exception: " + type.getSimpleName()
        );
    }

    private static Store createStore(
        String implementation,
        List<Particle> input
    ) {
        return switch (implementation) {
            case "reference" -> new ReferenceStore(input);
            case "row" -> new RowStore(input);
            case "column" -> new ColumnStore(input);
            default -> throw new IllegalArgumentException(
                "Unsupported store: " + implementation
            );
        };
    }
```

### 14.2. Fixture and Independent Hand-Computed Results

```java
    private static List<Particle> initialFixture() {
        return List.of(
            new Particle(30, 5, -2, 3, 0, true),
            new Particle(10, -10, 4, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }

    // Golden after step(2), same order as original fixture.
    private static List<Particle> expectedAfterTwo() {
        return List.of(
            new Particle(30, 11, -2, 3, 0, true),
            new Particle(10, -14, 6, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }

    // Golden after step(2) then step(3).
    private static List<Particle> expectedAfterFive() {
        return List.of(
            new Particle(30, 20, -2, 3, 0, true),
            new Particle(10, -20, 9, -2, 1, true),
            new Particle(40, 9, 9, 9, 9, false),
            new Particle(20, 0, 0, 0, 0, true)
        );
    }
```

Here expected values are **written directly from manual calculation**, never by calling `ReferenceStore.step(...)` to self-generate expectations. If all implementations share a bug that updates disabled entities, ID=40 in expected still stays put.

### 14.3. Checking Goldens, Errors, and Snapshots

```java
    private static void checkGolden(
        String name,
        Store store
    ) {
        List<Particle> initial = initialFixture();
        List<Particle> afterTwo = expectedAfterTwo();
        List<Particle> afterFive = expectedAfterFive();

        equal(initial, store.snapshot(),
            name + ": initial snapshot");
        equal(0L, store.version(),
            name + ": initial version");

        store.step(2);

        equal(afterTwo, store.snapshot(),
            name + ": after step(2)");
        equal(new Stats(1, 3, -3, 4),
            store.statistics(),
            name + ": statistics after step(2)");
        equal(1L, store.version(),
            name + ": version after step(2)");

        for (Particle expected : afterTwo) {
            equal(Optional.of(expected),
                store.find(expected.id()),
                name + ": find ID=" + expected.id());
        }

        equal(Optional.empty(), store.find(999),
            name + ": missing ID");

        List<Particle> oldSnapshot = store.snapshot();

        store.step(0);
        equal(1L, store.version(),
            name + ": step(0) must not increment version");
        equal(afterTwo, store.snapshot(),
            name + ": step(0) must not change state");

        expectException(
            IllegalArgumentException.class,
            () -> store.step(-1)
        );
        equal(afterTwo, store.snapshot(),
            name + ": invalid ticks must not change state");
        equal(1L, store.version(),
            name + ": invalid ticks must not change version");

        store.step(3);
        equal(afterFive, store.snapshot(),
            name + ": after step(2)+step(3)");
        equal(new Stats(2, 3, 0, 7),
            store.statistics(),
            name + ": statistics after step(5)");

        equal(afterTwo, oldSnapshot,
            name + ": old snapshot was mutated");

        expectException(
            IllegalArgumentException.class,
            () -> store.find(0)
        );

        // API snapshot must not be mutable via List.
        expectException(
            UnsupportedOperationException.class,
            () -> store.snapshot().clear()
        );
    }
```

**Why test `oldSnapshot`?** A backend can return right values right after computing yet hold a list backed by **live mutable references**; a subsequent update step then changes the old snapshot's values. Capture a snapshot earlier and re-check it after more commands.

**Why test invalid ticks before the next step?** If the failing call corrupts part of the state, later expected checks will catch a discrepancy—yet checking **immediately after the error** pinpoints the fault accurately.

### 14.4. Testing Overflow, Duplicates, and Empty Store

```java
    private static void checkEdgeCases(String name) {
        // First element succeeds before second element overflows:
        // used to catch partial commits.
        List<Particle> dangerous = List.of(
            new Particle(1, 0, 0, 1, 1, true),
            new Particle(
                2, Long.MAX_VALUE, 0, 1, 0, true
            )
        );

        Store overflowStore = createStore(name, dangerous);
        List<Particle> before = overflowStore.snapshot();

        expectException(
            ArithmeticException.class,
            () -> overflowStore.step(1)
        );
        equal(before, overflowStore.snapshot(),
            name + ": overflow caused partial mutation");
        equal(0L, overflowStore.version(),
            name + ": overflow still incremented version");

        List<Particle> duplicate = List.of(
            new Particle(7, 1, 1, 0, 0, true),
            new Particle(7, 2, 2, 0, 0, true)
        );
        expectException(
            IllegalArgumentException.class,
            () -> createStore(name, duplicate)
        );

        Store empty = createStore(name, List.of());
        equal(List.of(), empty.snapshot(),
            name + ": empty snapshot");
        equal(new Stats(0, 0, 0, 0),
            empty.statistics(),
            name + ": empty statistics");

        empty.step(0);
        equal(0L, empty.version(),
            name + ": empty step(0)");

        empty.step(1);
        equal(1L, empty.version(),
            name + ": empty positive step commit");
        equal(new Stats(1, 0, 0, 0),
            empty.statistics(),
            name + ": empty after commit");

        Store sumOverflow = createStore(name, List.of(
            new Particle(
                1, Long.MAX_VALUE, 0, 0, 0, true
            ),
            new Particle(2, 1, 0, 0, 0, true)
        ));

        expectException(
            ArithmeticException.class,
            () -> sumOverflow.statistics()
        );
    }

    public static void main(String[] args) {
        for (String name : List.of(
            "reference", "row", "column"
        )) {
            Store store = createStore(
                name, initialFixture()
            );
            checkGolden(name, store);
            checkEdgeCases(name);
            System.out.println(name + ": PASS");
        }

        System.out.println(
            "All layout contract tests: PASS"
        );
    }
}
```

### 14.5. Running the Tests on JDK 17+

Concatenate sections 10–14 into one file in order, using the imports at the start of section 10:

```bash
javac --release 17 LayoutContractDemo.java
java LayoutContractDemo
```

When all assertions pass, the program is expected to print:

```text
reference: PASS
row: PASS
column: PASS
All layout contract tests: PASS
```

**Verification scope:** the lines above are **expected output**, not logs from a compilation executed in this lesson. Do not assume the example has already been run on the reader's machine or CI. If code fails to compile on the target JDK, fix any errors before adding it to a production test suite.

### 14.6. Why Golden Tests Alone Are Not Full QA

Four entities and a few steps catch many classic bugs, yet still omit:

- Randomized traces and large-scale stress tests.
- Entity add/remove/swap-remove.
- Multi-reader/writer concurrency.
- Serialization/backward compatibility.
- SIMD vector tails and masked loads.
- Storage-engine constraints outside the JVM.
- Performance/GC/load tests on real hardware.

The golden suite is an **anchor of correctness**, not all the evidence required.

## 15. Differential Testing Across Reproducible Randomized Inputs

Golden fixtures anchor algorithm semantics, yet index/capacity/tail bugs may surface only at particular sizes or orderings. **Differential testing** expands coverage by running the same command sequence on multiple implementations and comparing observable outputs.

### 15.1. Bounded Generation and Fixed Seeds

The Java method below can be **placed inside `LayoutContractDemo` before `main`**, adding `import java.util.SplittableRandom;` and calling `runRandomDifferential(20261213L)` in `main`. This is an optional extension to the demo, not an executed file/command.

```java
    private static void runRandomDifferential(long seed) {
        java.util.SplittableRandom random =
            new java.util.SplittableRandom(seed);

        for (int trial = 0; trial < 100; trial++) {
            int n = random.nextInt(0, 251);
            List<Particle> source = new ArrayList<>(n);

            for (int i = 0; i < n; i++) {
                source.add(new Particle(
                    101 + 13 * i, // Sparse yet unique IDs.
                    random.nextLong(-10_000, 10_001),
                    random.nextLong(-10_000, 10_001),
                    random.nextLong(-20, 21),
                    random.nextLong(-20, 21),
                    random.nextBoolean()
                ));
            }

            Store reference = new ReferenceStore(source);
            Store rows = new RowStore(source);
            Store columns = new ColumnStore(source);

            for (int stepIndex = 0; stepIndex < 100;
                 stepIndex++) {
                long ticks = random.nextLong(0, 101);

                reference.step(ticks);
                rows.step(ticks);
                columns.step(ticks);

                equal(reference.snapshot(), rows.snapshot(),
                    "seed=" + seed + " trial=" + trial
                        + " step=" + stepIndex + " Row");
                equal(reference.snapshot(), columns.snapshot(),
                    "seed=" + seed + " trial=" + trial
                        + " step=" + stepIndex + " Column");

                equal(reference.statistics(), rows.statistics(),
                    "Row stats mismatch");
                equal(reference.statistics(), columns.statistics(),
                    "Column stats mismatch");

                equal(reference.version(), rows.version(),
                    "Row version mismatch");
                equal(reference.version(), columns.version(),
                    "Column version mismatch");
            }
        }
    }
```

**Why is this test repeatable?**

- Fixed seed.
- Value ranges small enough not to trigger unexpected overflow across 100 demo steps.
- Generated IDs are unique, independent of Map iteration order.
- Data and `ticks` sequences are identical across all three backends.
- Mismatches print seed, trial, and step for reproduction.

**However:** running one fixed seed forever does not explore the whole space. CI can run a few stable seeds plus random seeds during fuzz/soak runs; every failure must **save the seed and operation sequence**.

### 15.2. Do Not Generate Only "Clean" Inputs

The generator above intentionally keeps numbers small to test normal updates. Also add specialized generators for:

- Values near `Long.MAX_VALUE`/`Long.MIN_VALUE` to force overflow.
- Duplicate IDs, nulls, missing entries.
- `N` just below/above chunk size / SIMD width.
- `enabled` all false, all true, or alternating.
- Sparse/huge yet valid IDs.
- Different sort orders / physical layouts.
- Create/remove/swap-remove sequences with generations (if supported by the engine).
- Large group cardinalities, empty groups, and duplicate values.

A generator that never produces invalid inputs **cannot prove error policies** are right.

### 15.3. Shrinking: Minimizing Failing Cases

If a test uncovers a bug with 10,000 entities and 50 steps, the input is too big to debug. Property-based frameworks can help **shrink**:

1. Reduce entity count while still reproducing the failure.
2. Reduce step count before failure.
3. Move values toward 0 or the failing boundary.
4. Reduce chunk/archetype depth.
5. Keep seed and generator version in the report.

For example, an initial failure "wrong after 8,192 entities, 37 ticks" may shrink to **9 entities with W=8 and one tail element**, revealing a loop skipping the last element.

Never discard a failure when a generator changes after a refactor. Save the **minimal reproducer** as a standalone regression test.

## 16. Metamorphic Properties When You Don't Want to Write Goldens for Everything

You can test properties derived from the **specification**, instead of computing long expected outputs per input.

### 16.1. Identity of `step(0)`

\[
step(0,s)=s
\]

for snapshot, version, and statistics under this example's contract.

Test:

```java
var before = store.snapshot();
long versionBefore = store.version();
store.step(0);

equal(before, store.snapshot(), "step(0) changed data");
equal(versionBefore, store.version(),
      "step(0) changed version");
```

### 16.2. Composition Property, Under Explicit Conditions

For enabled particles with constant velocity and valid operations:

\[
value(step(a+b,s))=
value(step(b,step(a,s))).
\]

Yet `version` **differs** between one commit and two commits. Moreover, when arithmetic uses `long` exact with intermediate overflow possible, two sequences can have **different failure points** even when the unbounded-integer mathematical answer matches. Apply the property only in overflow-free domains or define specific error behavior.

### 16.3. Permutation Invariance by Identity

If order does **not** affect computation and the API is observed by ID:

1. Generate input.
2. Permute input order.
3. Create another store.
4. Apply the same `step` sequence.
5. Compare canonically by ID.

Because `snapshot()` in this example **promises creation order**, the two output lists may differ in order; valid relations compare only **ID→Particle mappings** or statistics, without forcing list equality.

### 16.4. Chunk-Independence Property

For entity-independent operations:

- Split input into chunks of size 3, 8, 32.
- Apply the same transformation to each chunk.
- Merge per output contract.
- Compare against unchunked sequential execution.

Check partial trailing chunks and `N=0`. For reductions, also account for **associativity and overflow/float policies**.

### 16.5. Preserving Disabled Entities

An entity with `enabled=false` must retain `x,y,vx,vy,enabled,id` across any number of valid steps. This is a narrow, easy-to-check property; it catches bugs that enabled-only statistics miss.

### 16.6. Conservation Properties in Other Systems

In a model redistributing inventory across warehouses, total quantity can be conserved when there are no inflows/outflows:

\[
\sum_i inventory_i' = \sum_i inventory_i.
\]

That is a **business invariant** more valuable than comparing two layouts' outputs. Apply it only when the model genuinely conserves quantity; never impose conservation on problems involving loss or fees.

## 17. Mutation Testing: A Strong Test Suite Must Catch Deliberate Bugs

A key question: "If an operator is changed wrongly, do tests turn red?"

Examples of intentional mutations:

| Mutation | Simulated Bug | Tests That Should Catch It |
|---|---|---|
| `i < N` → `i < N-1` | Drops last element | Enabled last fixture, `N=1`/`W±1` |
| `enabled[i]` → `true` | Updates disabled entity | Golden ID=40 |
| `vxs[i]` → `vxs[i+1]` | Column misalignment | Per-ID golden, boundaries |
| `+` → `-` in `x` | Wrong transform | Golden `x` of ID=30/10 |
| `version++` in `step(0)` | Wrong no-op semantics | Version golden |
| Assign `xs` before computing `ys` | Partial commit | Overflow on later element |
| Remove duplicate-ID check | Wrong mapping | Duplicate fixture |
| Remove `Math.addExact` | Silent overflow wrap | Overflow test |
| Return live mutable view | Old snapshot changes | Snapshot lifetime test |
| Skip a chunk tail | Dropped rows | `N=W±1`, random `N` |
| Convert `List` to `Set` | Drops duplicate rows | Multiset/output contract tests |

**Mutation testing** can automatically mutate operators/statements in production code and measure the rate of mutants caught by tests. Yet a "high mutation score" does not guarantee every bug is caught; mutants do not represent the entire real bug space, and equivalent mutants cannot be killed.

### 17.1. A Mutation Must Never Become the Expected Output

If a mutation causes a wrong result, tests must fail. Never "fix" expected values to follow a mutated implementation. Update goldens only when the **business specification genuinely changes** and is reviewed.

## 18. ECS: Testing ID Mappings, Sparse Sets, and Structural Changes

In ECS, entities may be stored in:

- Sparse sets mapping ID→dense index.
- Archetypes holding chunks with the same component set.
- SoA columns for `Position`, `Velocity`, `Health`.
- Structural command buffers committed at end of frame.

These structures can have unstable physical order. Therefore compare **by entity identity and component schema**, not by post-compaction index.

### 18.1. Swap-Remove Is a Classic Bug Source

Before removing B:

```text
denseIds:  [A, B, C, D]
posX:      [1, 2, 3, 4]
velX:      [5, 6, 7, 8]
index:     A→0, B→1, C→2, D→3
```

Remove B by moving D into slot 1:

```text
denseIds:  [A, D, C]
posX:      [1, 4, 3]
velX:      [5, 8, 7]
index:     A→0, D→1, C→2
```

If `posX` moved while `velX` did not, the system can return entity D with the right position yet B's velocity. If D's index still points to slot 3, lookups can go out of bounds.

### 18.2. Tests to Perform

After every add/remove/archetype move:

1. Entity ID set matches the reference model.
2. No duplicate or dropped IDs outside valid commands.
3. Each ID has the right component set and schema values.
4. Lookups by ID/generation never return the wrong entity.
5. Bidirectional dense/sparse maps stay consistent.
6. No out-of-bounds entries or forgotten tombstones.
7. Stale handles under generation policy **never** point to new entities.
8. Old iterators/views are invalidated or hold snapshots per engine contract.
9. Structural changes never occur mid-iteration if forbidden by the scheduler.

### 18.3. Structural Command Buffers

Example:

```text
Read phase:
    detect entities to remove
    emit Remove(id) commands

Barrier:
    validate and deduplicate commands

Commit phase:
    apply remove/swap mapping for all columns
    publish new component layout/version
```

Tests must not check only "entity count dropped by one". Compare **component values of remaining entities**, especially the entity moved from the last slot.

### 18.4. IDs, Handles, and Generations

An `EntityHandle(slot,generation)` becomes invalid when the slot is reused. **Domain IDs** like `OrderId` or `PlayerId` have different semantics. Tests must distinguish:

- Temporary ECS handles.
- Internal entity indices.
- Persistent domain identities.
- Snapshot versions.
- Deleting and recreating in the same slot.

Golden suites keyed by ID must not use `slot` alone if slots can be recycled.

## 19. SIMD and Tails: Test Every Lane Before Measuring Speed

When turning a scalar loop into SIMD:

```text
N=19, W=8
Vector 1:  0..7
Vector 2:  8..15
Tail:     16..18
```

Never compare only a final sum; if lane 17 writes to index 18 and another lane is skipped, the sum might match by coincidence.

### 19.1. Size Matrix to Test

For vector width `W`, test:

| N | Purpose |
|---:|---|
| 0 | Must not read buffers |
| 1 | Scalar/short input |
| W−1 | Tail has `W−1` elements |
| W | One full vector |
| W+1 | One vector + 1 tail |
| 2W−1 | Nearly two vectors |
| 2W | Two full vectors |
| 2W+1 | Two vectors + tail |
| 3W+5 | Multiple iterations + uneven tail |

If unrolling by `U` vectors, also test `U×W-1`, `U×W`, and `U×W+1`.

### 19.2. Memory Guards and Masked Loads/Stores

A C/C++ or native-buffer test technique places canaries before/after the output region:

```text
[GUARD][output values 0..N-1][GUARD]
```

After the kernel runs, guards must remain intact. With Java primitive arrays, out-of-bounds reads/writes normally throw exceptions before touching other memory, yet tests still must verify **no trailing elements are skipped** and elements after `N` in an over-provisioned buffer stay untouched.

When using masked SIMD, verify lane masks stay valid. Never assume a "masked store" protects other unmasked **loads or gathers**.

### 19.3. Padding and Dummy Data

If the implementation allocates buffers rounded up to a multiple of `W`:

- Separate `logicalCount` from `capacity`.
- Never include padding in counts, sums, or serialization.
- In reductions, zero padding is not harmless for all operations (`min`/`max`, `NaN`, products, strict ordered comparisons).
- Never assume padding is initialized unless guaranteed by the allocator/runtime.

Tests must compare **exactly `N` logical elements** and verify tails, never letting the implementation "compute across full capacity".

### 19.4. SIMD and Floating-Point

Scalar and SIMD kernels can use FMA or different reduction orders. If bitwise equality is required, test strict equality; if the contract permits tolerance, use bounds grounded in error analysis and data domains.

**Never raise tolerance until tests turn green** without understanding why they diverged.

## 20. Parallel/Chunk Layouts: Testing Final State and Failure Histories

When multiple workers process chunks:

- Every output slot must have a single writer or an explicit reduce/atomic protocol.
- Varying chunk splits must never drop or duplicate records.
- Synchronize at barriers before consumers read results.
- If a task fails, an all-or-nothing contract needs staging/rollback.
- Snapshots and versions need clear semantics.
- Never use worker completion order as input order unless permitted by the API.

### 20.1. Parameters to Vary

- Worker counts: 1, 2, 4, 8 depending on environment.
- Chunk sizes: 1, 3, `W`, `W+1`, 1024, larger than `N`.
- `N` not divisible by chunk size.
- Uniform vs. heavy-tail workload distributions.
- Failures in first, middle, and last chunks.
- Worker cancellation/timeouts between compute and commit phases.
- Hot shared outputs/counters vs. thread-local accumulators.

Never just launch multiple threads and hope a race triggers. Stress tests help, yet pair them with **clear invariants and deterministic interleaving tests** where feasible.

### 20.2. Linearizability and Snapshot Consistency

If `step` is published as an atomic operation on a single Store, a `statistics()` call executing before or after commit may see **either valid state**, never a sum mixing half-old/half-new data.

However, if a test calls:

```java
List<Particle> s = store.snapshot();
long version = store.version();
```

while another thread updates, two **separate** calls can observe two different versions even when each call is individually linearizable. Never write tests assuming these two calls always observe **the same point in time**.

If consumers need an atomic snapshot + version, the API should expose a typed operation such as:

```java
record VersionedSnapshot(
    long version,
    List<Particle> particles
) {}
```

fetching both under the same lock/snapshot protocol. This is a **suggested interface extension**, not a method present in the demo `Store`.

### 20.3. Happens-Before and Visibility

If workers write arrays and the caller reads before tasks finish, tests can see stale or partial states. Completion barriers like Java's `Future.get()` provide proper memory-consistency guarantees; alternatively use locks, volatile publication, atomic references, and proper synchronization primitives.

Never use `Thread.sleep(50)` as "long enough to synchronize". Time delays do not define happens-before relationships.

### 20.4. False Sharing Is a Performance Bug, Not Necessarily a Value Bug

Two threads writing distinct positions on the same cache line can suffer contention even when results remain correct. Contract tests can PASS while benchmarks look poor. This is why **correctness** is separated from **performance characteristics**: identical outputs do not mean all layouts perform equally well.

## 21. Serialization and Schemas: Same Data Does Not Mean Same Bytes

One backend may hold `Particle[]`, another primitive columns. When public output is JSON or binary files, equivalence must evaluate **schema and semantics**, not raw bytes of internal representations.

### 21.1. Canonical Output at API Boundaries

Example JSON response contract:

```json
{
  "schemaVersion": 1,
  "particles": [
    {
      "id": 10,
      "x": -14,
      "y": 6,
      "vx": -2,
      "vy": 1,
      "enabled": true
    }
  ]
}
```

When comparing, decide:

- Is **JSON object key order** part of the contract? Standard JSON objects treat key order as insignificant.
- Is **array element order** part of the contract? In our `snapshot()` example, yes.
- Are integers serialized accurately or converted through floats with precision loss?
- Do missing vs. `null` differ in meaning?
- What are the policies for schema versions, defaults, and unknown fields?
- Are there string normalization/case/encoding contracts?
- Are field names, units, and ID types stable?

Use a **typed DTO/schema adapter** to decouple public formats from `rows[]`/`xs[]`. Never serialize a private storage layout and treat it implicitly as the API.

### 21.2. Byte Equality Is Valid Only for Canonical Formats

Two JSON payloads can have keys in different orders yet identical logical content. If tests require byte-for-byte equality, define a canonical format specifying key ordering, whitespace, encoding, and number formatting.

Conversely, for a binary protocol with checksums/magic bytes/versions and strict wire canonicalization, **byte equality** can be part of the contract. Never over-normalize to the point where a wrong field gets stripped out of the comparison.

### 21.3. Round-Trips Do Not Prove Schema Correctness Alone

```text
encode_A(decode_A(bytes)) == bytes
```

does not prove the decoder is right. Encoder and decoder can both misread the format and still round-trip. Include:

- Independently generated/verified golden bytes.
- Cross-implementation decoding.
- Invalid/truncated input tests.
- Schema evolution tests (old reader/new writer and vice versa if supported).
- Byte, nesting, length, and checksum limit policies.

### 21.4. Projections and Intentional Information Loss

If a query returns only `id, x, y`, it drops `vx, vy, enabled`. Do not mechanically compare projected output against full snapshots. Instead:

\[
project(fullExpected) = projectedActual.
\]

Yet before projection, verify fields used for **authorization, validation, identity, and filtering** were handled properly. A projection dropping `tenantId` can leak unauthorized rows even if coordinates match accurately.

## 22. Row/Column Storage and Queries: Comparing Bags, NULLs, Groups, and Snapshots

The **golden result set** concept also applies when moving queries from row-oriented databases to column-oriented storage or analytical read models.

### 22.1. Goldens Must Specify SQL Semantics

Suppose three orders:

| id | country | status | amount_cents |
|---:|---|---|---:|
| 1 | VN | paid | 10 |
| 2 | VN | paid | NULL |
| 3 | VN | pending | 20 |

Query:

```sql
SELECT COUNT(*) AS row_count,
       COUNT(amount_cents) AS nonnull_count,
       SUM(amount_cents) AS sum_cents
FROM orders
WHERE country = 'VN';
```

Results under standard SQL semantics:

```text
row_count     = 3
nonnull_count = 2
sum_cents     = 30
```

A columnar backend ignoring null bitmaps and treating NULL as 0 might still return `SUM=30`, yet get `COUNT(amount_cents)` wrong. Thus testing only totals is **insufficient**.

### 22.2. What About Queries Without `ORDER BY`?

A SQL query lacking `ORDER BY` usually promises no output row order. Two engines may return different orders. In that case:

- Compare **bags/multisets** of rows, never sorting and dropping duplicates.
- Preserve duplicate row counts and NULL semantics.
- If `ORDER BY` is present, verify order under the specified keys and tie-breakers.
- If sorting by a non-unique key, order among tied rows may be unspecified unless a tie-breaker is added.

Never use `Set<Row>` as an oracle for a query that legitimately returns duplicate rows.

### 22.3. Predicates and Collations

When moving from a SQL engine to a Java loop over string columns, comparing:

```java
"VN".equals(country)
```

is not automatically equivalent to all SQL collations (case-insensitivity, locales, Unicode normalization). Also verify timezones, timestamp types, decimal precision, and three-valued `NULL` logic.

A valid benchmark requires **identical predicate semantics**, not merely identical column names.

### 22.4. Snapshot Versions and Replica Lag

An analytical replica may lag behind a transactional source. Comparing two queries at different points in time does not prove a layout is wrong. You need to:

- Record source offset/version/watermark.
- Read at **the same logical snapshot** or apply the same change set.
- Define an eventual-consistency window if permitted.
- Compare aggregates and identities once the replica catches up to the target version.

If a business query demands read-after-write that the replica cannot satisfy, that is a **different contract**—never "widen a time tolerance" to ignore it.

## 23. Benchmarks Must Run Only After Reaching Correctness

A very common evaluation mistake:

> "ColumnStore runs 3x faster than RowStore, so let's ship it."

If `ColumnStore` skips tails, omits overflow checks, or drops fields, the measurement compares **two different tasks**.

### 23.1. Separate the Two Verification Gates

```mermaid
flowchart TD
    A["Implementations sharing contract"] --> B["Golden + property + differential tests"]
    B --> C{"Correctness PASS?"}
    C -->|No| D["Fix bugs, draw no performance conclusions"]
    C -->|Yes| E["Microbenchmarks + load tests"]
    E --> F["CPU / bytes / GC / memory / latency"]
    F --> G["Decide based on workload & SLA"]
```

A backend enters **performance evaluation** only after passing the appropriate contract tests.

### 23.2. Measure Layout Conversion Time Too

Suppose initial data is `List<Particle>`:

- `RowStore` allocates `Particle[]`.
- `ColumnStore` allocates and populates six primitive arrays.
- For a single query, conversion cost can outweigh scan gains.
- Across thousands of queries, conversion cost can be amortized.

Simple model:

\[
T_{\mathrm{total}}
= T_{\mathrm{build}}
+ Q\cdot T_{\mathrm{query}}
+ U\cdot T_{\mathrm{update}}
+ T_{\mathrm{output}}
+ T_{\mathrm{GC}}.
\]

Here \(Q,U\) are query/update counts; terms can interact and are not true constants.

### 23.3. What Makes a Microbenchmark Meaningful?

| Measurement | Must Match On |
|---|---|
| `snapshot()` | Same record count, order, and immutability |
| `statistics()` | Same filter, numeric/overflow semantics |
| `find(id)` | Same hit/miss ratio, ID types, index policy |
| `step(ticks)` | Same all-or-nothing, version, and output |
| Build Store | Same input, validation, and memory constraints |
| Serialize output | Same schema, fields, encoding |
| ECS remove | Same ID/component/generation invariants |
| SIMD transform | Same logical length, tails, numeric policy |
| Batch pipeline | Same counts, errors, ownership, commit |
| Parallel processing | Same results, resource limits, ordering |

### 23.4. Never Measure While Printing Inside Every Iteration

```java
// Benchmark anti-pattern:
long start = System.nanoTime();
for (int i = 0; i < 10_000; i++) {
    System.out.println(store.statistics());
}
long elapsed = System.nanoTime() - start;
```

Timings can be dominated by terminal I/O, synchronization, and scheduling rather than layout. On the JVM, use **JMH** for microbenchmarks and end-to-end load tests for production, with warm-up, multiple forks, and representative inputs.

### 23.5. Metrics to Record

- Time/op, throughput, and measurement variance.
- CPU cycles, cache misses, memory stalls, and memory bandwidth when tools allow.
- Allocation bytes/op, GC rate, pauses, and peak heap/RSS.
- Build/conversion time and peak memory during conversion.
- Cold/warm cache and footprints exceeding RAM.
- p50/p95/p99 under multi-request workloads.
- Output/exception/version divergences against golden.
- Error rates, queue depths, and write amplification when storage is involved.

A layout with faster `statistics()` that slows `find(id)` or `step` enough to break SLAs may not be the best choice.

### 23.6. Differences Between In-Memory Java and a DBMS

Java AoS/SoA benchmarks measure primitive-array locality versus object references. They **do not fully simulate** row/column database query engines:

- DBs have pages, indices, WAL, MVCC, and compression.
- They have storage I/O, networking, buffer caches, optimizers, and concurrency.
- Data layout alone does not determine query plans.
- A suitable index can beat a full column scan when selectivity is high.

If deciding to change database/Parquet engines, test **the real DBMS and real queries**, never treating Java microbenchmarks as final proof.

## 24. When Is Expected Output an Acceptance Interval Instead of a Single Value?

Sometimes business requirements need **quantitative bounds** rather than bitwise determinism.

For instance, an approximate position predictor or signal filter. The contract might specify:

```text
abs(error_x) <= 0.001 meter
abs(error_y) <= 0.001 meter
latency <= budget
NaN/Infinity: forbidden
all IDs and counts: exact
```

Key details apply:

- Tolerances derive from **units** and domain, not intuition.
- Counts, IDs, and state-machine transitions usually must be **exact**, even when coordinates are approximate.
- Classification decisions at threshold boundaries must not flip unless policy permits.
- Single-point tolerance does not guarantee multi-step cumulative error bounds over time.
- Results across cores/compilers can differ with floating-point/FMA.
- Long-term error accumulation requires multi-step testing, not just one tick.

### 24.1. Example of Rounding Breaking a Binary Decision

An entity is at distance exactly `100.0000` from a threshold. Two layouts yield `99.9999` and `100.0001`, both within epsilon `0.001`. Yet if collision logic is:

```text
collides = distance <= 100
```

they produce **two different business decisions**. Tests must verify **both error bounds and collision decisions**, not just `nearlyEqual(distance)`.

### 24.2. Precision and Overflow Are Contracts, Not Optimizations

If a vectorized version switches from `float64` to `float32`, or from exact integer addition to saturating addition, that may be a **change in algorithm/numeric domain**, not merely layout. To adopt it:

1. Define acceptable quality.
2. Update specifications/versions if needed.
3. Build suitable goldens/references.
4. Run regressions and benchmarks.
5. Ship only after meeting acceptance criteria.

## 25. CI, Versioning, and Mismatch Diagnostics

### 25.1. Layered Test Pipeline

A CI pipeline might run:

1. **Build/type checks** across implementations.
2. **Golden smoke**: small, deterministic fixtures running fast.
3. **Contract suite** across all backends/adapters.
4. **Property/differential tests** with fixed seeds and time budgets.
5. **Regression fixtures** from previously discovered bugs.
6. **Serialization/schema compatibility**.
7. **Dedicated concurrency/model tests**.
8. **Performance baselines** in controlled environments or scheduled runs.
9. **Production canary/observability** when migrations touch real storage.

You need not run 30-minute fuzzing/benchmarks on every commit when costs are high; yet keep clear schedules and release gates for deep checks.

### 25.2. Every Failure Needs a Reproducible Report

A useful report:

```text
Spec: movement-contract-v1
Implementation: ColumnStore
Seed: 20261213
Trial: 37
Operation index: 12
Command: step(3)
Entity ID: 1027
Field: x
Expected: -47
Actual: -44
Before state: (x=-50, vx=1, enabled=true)
After state: ...
N: 17
Chunk width: 8
JDK: 17.x
Relevant code revision: ...
```

These values are **only an example report**, not an actual failure observed. What matters is retaining enough data for someone else to replay the failure, rather than just logging "assert false".

### 25.3. Test Names Should Describe the Contract

Instead of:

```text
testStore1()
testStore2()
```

use:

```text
step_zero_does_not_increment_version
step_overflow_preserves_all_entities
snapshot_keeps_insertion_order
snapshot_is_immutable_across_updates
lookup_by_id_survives_dense_reordering
simd_tail_updates_exactly_logical_length
```

Test names explain **why a failure matters**, helping catch someone accidentally editing expected values to fit a new layout.

### 25.4. Release Gates and Rollback

When rolling out an optimized SoA/ECS path:

- Enable behind a feature flag for a small share if architecture supports it.
- Compare against golden/reference in test environments.
- Optionally shadow-run both paths on a sample without side effects or with isolation.
- Compare outputs/metrics by version and ID; never compare snapshots from different points in time.
- Halt rollout and roll back if mismatches appear or budgets are exceeded.
- Save minimal reproducers without leaking sensitive data.

Never run two production paths that both create payments/DB writes just to "compare" without preventing double side effects.

## 26. Case Study: Migrating a Movement System from Object Graph to ECS Chunks

### 26.1. Before Optimization

A game server stores:

```text
Map<EntityId, EntityObject>
  EntityObject:
    Position
    Velocity
    Health
    Inventory
    RenderingMetadata
```

The Movement System runs every tick and needs only `Position`/`Velocity`/`Enabled`. Profiling reveals heavy pointer chasing, GC, or cache misses on the scan path.

### 26.2. New Proposal

Store `Position` and `Velocity` as chunked columns:

```text
Chunk 0:
  entityIds[0..C)
  posX[0..C)    posY[0..C)
  velX[0..C)    velY[0..C)
  enabled[0..C)

Chunk 1:
  ...
```

Chunks enable batch processing and potentially SIMD if compiler/engine and semantics allow. Rendering/Inventory can move off the hot scan path.

### 26.3. Phased Golden Suite

**Phase 1 — Golden fixtures.** Verify a handful of entities with varying positions/velocities/disabled flags; every chunk size and scalar/SIMD route must produce identical values.

**Phase 2 — Differential traces.** Generate diverse sequences of spawn, move, disable, destroy per policy; compare the reference model against ECS by entity ID/generation.

**Phase 3 — Structural invariants.** After swap-remove and archetype moves, verify sparse↔dense mappings, component alignment, and entity membership.

**Phase 4 — Concurrency.** Verify the scheduler prevents two systems from writing `Position` illegally, places barriers before publication, and never serves half-frame snapshots.

**Phase 5 — Performance.** Measure p95/p99 frame times, throughput, allocations, GC, bandwidth, and impact on other systems.

### 26.4. A Subtle Mistake

A test checking only:

```text
totalPosX_before == totalPosX_after
```

can PASS even when two entities swap `Position`: the sum stays unchanged while gameplay breaks. Compare **entityId → component values mappings**, not just aggregates.

### 26.5. Acceptance Criteria

- Movement outputs match by ID on golden, random, and metamorphic tests.
- No destroyed entity is ever returned via a stale handle.
- No duplicate/missing entities after structural changes.
- Query versions/snapshots stay consistent.
- Failure/overflow policies cause no partial commits.
- SIMD tails / last chunks handle the exact logical count.
- Real workload performance improves within acceptable memory/CPU budgets.

If a new layout is faster yet fails the golden suite, **do not ship it** just for attractive benchmark numbers.

## 27. Common Anti-Patterns When Comparing Layouts

| Anti-Pattern | Why Wrong or Weak | How to Improve |
|---|---|---|
| Using optimized code to generate expected values | Shared bugs still PASS | Hand-computed goldens / independent spec |
| Comparing only `RowStore` with `ColumnStore` | Both can share the same bug | Add goldens and invariants |
| Comparing only sums of values | Mapping errors cancel out | Compare every ID/field and count |
| Converting outputs to `Set` before comparing | Loses multiplicity and order | Use lists, bags, or maps per contract |
| Sorting snapshots even when API promises order | Hides ordering regressions | Compare lists directly |
| Comparing slot indices instead of IDs | Valid compaction triggers false failures or swaps entities | Use proper domain identity/handles |
| Testing only happy paths | Misses boundaries and overflows | `N=0/1/W±1`, invalid input, mid-batch errors |
| Checking only exception class | Misses half-mutated state | Compare state and version before/after errors |
| Using `Math.abs(actual-expected) < 1` for money | Hides one-cent errors | Exact integer/fixed-point policy |
| Overly wide float tolerances | Hides algorithm bugs | Precision spec and domain invariants |
| Assuming records/lists are deep immutable | Aliases mutate old snapshots | Ownership/defensive-copy tests |
| Running only single-threaded tests | Misses races/visibility bugs | Deterministic concurrency + stress |
| Using `Thread.sleep` as a barrier | Creates no happens-before | Proper synchronization primitives |
| Using only `N` divisible by `W` | Misses vector tails | Test around `W` and logical capacity |
| Using only contiguous unique IDs | Misses sparse-index bugs | Sparse IDs, reordering, reuse |
| Auto-updating goldens on test failures | Legitimizes bugs | Review diffs against spec version |
| Using hashes alone as proof | Collisions, hides which field failed | Compare exact values on mismatch |
| Using one RNG seed and forgetting | Limited coverage | Multiple seeds, save reproducers, shrinking |
| Coupling tests to private implementation fields | Valid refactors break tests | Contract API + separate invariant tests |
| Benchmarking a new backend first | May be faster by skipping work | Correctness gate first |
| Comparing row and column snapshots from different times | False mismatches from data lag | Match versions/watermarks and inputs |
| Reparsing/reserializing while dropping nulls/duplicates | Changes data semantics | Schema + compatibility fixtures |
| Running shadow paths with real side effects | Can double-write or double-charge | Isolated read-only/shadow outputs |
| Treating microbenchmarks as production SLAs | Ignores GC/concurrency/I/O | End-to-end load tests |
| Changing expected outputs when compiler/CPU changes | Can mask precision regressions | Explicit numeric contract and review |

### 27.1. Sign of a Weak Test Suite

If you intentionally inject an obvious bug like "skip updating the last entity" and every test still PASSES, the issue is first **test coverage**, not the JIT or compiler.

A useful evaluation check:

- Flip an operator in a transformation.
- Swap an ID/slot.
- Skip a tail element.
- Drop a field in serialization.
- Increment version wrongly.
- Force overflow to wrap silently.

Every mutation must have at least one test capable of **catching it**. If not, add tests before optimizing further.

## 28. Practice Exercises

### Exercise 1 — Hand-Computing Goldens

Given this fixture:

```text
ID=1: x=7, y=-3, vx=2, vy=1, enabled=true
ID=2: x=9, y=4,  vx=7, vy=7, enabled=false
ID=3: x=-2,y=5,  vx=-1,vy=0, enabled=true
```

**Task:** compute `step(3)`, build the golden table by ID, and compute statistics for enabled entities only.

**Hint:** ID 1 → (13,0); ID 2 stays (9,4); ID 3 → (−5,5). Enabled count=2, sumX=8, sumY=5.

### Exercise 2 — Direct vs. Canonical Comparison?

A `snapshot()` API promises insertion order, whereas `allEntitiesAsSet()` promises no order.

**Task:** choose the comparator for each API and explain why sorting both outputs can mask bugs.

**Hint:** `snapshot` requires list equality; `set` can be canonicalized by ID after verifying uniqueness.

### Exercise 3 — Duplicates Hidden by a Map

Output A has `[(10, x=1), (20, x=2)]`; output B has `[(10, x=1), (10, x=1)]`.

**Task:** show the flaw when converting both outputs into a Map with last-wins and comparing present values. Propose a comparator that catches missing/duplicate rows.

**Hint:** check size, uniqueness, and ID sets before comparing each field.

### Exercise 4 — Update Failing on the Last Element

A Store has two enabled entities. The first updates cleanly; the second has `x=Long.MAX_VALUE`, `vx=1`, `ticks=1`.

**Task:** write tests verifying exception, snapshot, and version after failure. Why is `synchronized` alone not enough?

**Hint:** in-place mutations before throwing persist after the method exits.

### Exercise 5 — Snapshot Lifecycle

Capture `old = store.snapshot()`, execute `step(1)` 10 times, then inspect `old`.

**Task:** how do you catch an implementation returning a live view over a mutable array/list?

**Hint:** compare `old` against the expected old-version state after all updates.

### Exercise 6 — Boolean `disabled`

A SoA implementation updates all positions regardless of `enabled`.

**Task:** what fixture characteristic catches this bug? Why is a disabled entity with `velocity=0` a weak test?

**Hint:** give disabled entities non-zero velocity and check ID/position.

### Exercise 7 — Vector Tails

Suppose `W=8`. A kernel processes only `(N/W)*W` elements and skips the tail.

**Task:** pick at least eight `N` values to catch it. How do you use canaries to check out-of-bounds stores?

**Hint:** 0,1,7,8,9,15,16,17; guard memory past output; separate logical length from capacity.

### Exercise 8 — Non-Associative Reduction

A parallel engine uses `reduce(0, (a,b)->a-b)`.

**Task:** explain why chunked results can differ from sequential execution. Propose tests and a sound merge operation.

**Hint:** subtraction is not associative; if business requires totals, use addition with an overflow policy.

### Exercise 9 — Float Tolerance

Two backends return distances `99.9999` and `100.0001`, with collision threshold `100`.

**Task:** why is epsilon `0.001` insufficient to prove equivalent behavior? What else must be checked?

**Hint:** the `distance <= 100` decision can flip.

### Exercise 10 — Same Sum Yet Wrong Identity

After one step, two entities swap `Position` values; total `x` stays unchanged.

**Task:** design tests to catch this. How can `Map<ID,Position>` serve as an oracle without masking duplicates?

**Hint:** verify count and ID uniqueness before building the Map, then compare per ID.

### Exercise 11 — Step-Splitting Property

With constant velocity, compare `step(2)` then `step(3)` against `step(5)`.

**Task:** which quantities should match and which may differ under this lesson's contract?

**Hint:** Position/Velocity/Enabled match when overflow-free, yet version increments twice vs. once.

### Exercise 12 — Input Permutation Property

Same set of `Particle`s initialized in different orders.

**Task:** how do you compare by ID and statistics without conflating it with `snapshot()` preserving insertion order?

**Hint:** canonicalize by ID for value properties, while testing order separately per input.

### Exercise 13 — Shrinking a Random Bug

A seed generates `N=3000`, 70 steps, and finds `ColumnStore` wrong on the last tick.

**Task:** outline a strategy to reduce `N`, shorten the trace, and narrow values into a minimal reproducer.

**Hint:** preserve the failing step, binary-search prefixes or delta-debug, test `N` near chunk boundaries.

### Exercise 14 — ECS Swap-Remove

`denseIds=[A,B,C,D]`, `posX=[1,2,3,4]`, `velX=[5,6,7,8]`. Remove B by swapping D.

**Task:** write expected arrays and indices, and test stale handles.

**Hint:** `denseIds=[A,D,C]`, `posX=[1,4,3]`, `velX=[5,8,7]`, D's index→1.

### Exercise 15 — Batch All-or-Nothing and Ownership

One worker writes directly into an output array while another worker calls `snapshot()`.

**Task:** propose a compute/commit/barrier protocol and three assertions on published data.

**Hint:** stage first, finish all tasks, validate, then publish version/snapshot under synchronization.

### Exercise 16 — SQL Bag Semantics

A query without `ORDER BY` returns `[10,10,20]` from a row store and `[10,20,20]` from a column store.

**Task:** would a `Set` comparator catch the bug? Build a suitable multiset comparator.

**Hint:** frequency map `10→2, 20→1` differs from `10→1, 20→2`.

### Exercise 17 — SQL NULL

Three rows have amounts `10, NULL, 20`.

**Task:** determine `SUM`, `COUNT(*)`, and `COUNT(amount)`; describe the bug if SoA lacks a validity bitmap.

**Hint:** 30, 3, 2. An amount column storing only numbers with no null indicator is an incomplete representation.

### Exercise 18 — Schema Compatibility

One backend serializes `amountCents` as an integer; another outputs `amount` as a double.

**Task:** identify compatibility layers broken and schema tests required.

**Hint:** field names, units, precision, nullability, consumer compatibility.

### Exercise 19 — Row Replica vs. Column Replica

The row source is at version 900; the column read model is at version 892.

**Task:** should you compare results directly and flag a layout bug? Design a watermark/checkpoint test.

**Hint:** align on the same logical snapshot or wait for the replica to catch up before comparing.

### Exercise 20 — Fair Microbenchmarks

`RowStore` benchmarks `find` for 1 ID; `ColumnStore` benchmarks `statistics` for 1 million entities.

**Task:** list at least five benchmark conditions that must match before drawing conclusions.

**Hint:** same operation, input/size, result, validation, cold/warm cache, build cost, and concurrency.

### Exercise 21 — Mutation Testing

Intentionally change `i < N` to `i < N-1` in a SoA loop. Does a test using only `N=16` and `W=8` catch it?

**Task:** design `N` values and independent expectations that catch skipping the last element.

**Hint:** `N=1,7,8,9,17`; last input enabled with non-zero velocity.

### Exercise 22 — Testing at Group Boundaries

Batch size=64, `N=130`. The engine processes two full batches without flushing the trailing remainder.

**Task:** determine how many records are missing and propose tests around multiples of 64.

**Hint:** 2 records missing; test `N=0,1,63,64,65,127,128,129,130`.

### Exercise 23 — Concurrency and Versions

Thread A calls `snapshot()`, thread B runs `step(1)`, then A calls `version()`.

**Task:** why can't you assume A's two results belong to the same version even when every method is `synchronized`?

**Hint:** two separate calls can straddle a commit; an atomic `VersionedSnapshot` API is needed.

### Exercise 24 — Test Resources

A property test creates 100,000 entities, each with 10 KiB of metadata, and retains 100 old snapshots.

**Task:** estimate RAM retained if snapshots share nothing, and propose a memory-bounded testing strategy.

**Hint:** huge payload (roughly 100 GB decimal) if fully copied; use small fixtures, chunks, bounded retained snapshots, and lifecycle tests.

### Exercise 25 — Golden Wrong from the Start

Reference, `RowStore`, and `ColumnStore` all return the same result, yet a hand-computed golden fixture says one ID has the wrong coordinate.

**Task:** what investigation workflow proves whether the bug is in the spec, reference, or shared code? When may a golden be updated?

**Hint:** check formulas, independent expectations, minimal reproducer; update goldens only when the spec changes intentionally and is reviewed.

## 29. Checklist for a Trustworthy Golden Result Suite

- [ ] Business specification and measurement units are clearly written.
- [ ] Public API/contract is separated from physical storage/indices.
- [ ] At least one small golden fixture exists, **computed independently** from optimized code.
- [ ] Reference model correctness is verified against goldens.
- [ ] Every backend receives **the same inputs and operation traces**.
- [ ] IDs, fields, counts, aggregates, and errors are compared per contract.
- [ ] Ordering is explicitly defined as required or arbitrary.
- [ ] Lists, sets, and multisets are distinguished; duplicates are never dropped silently.
- [ ] Duplicate IDs and ID→slot mappings are guarded.
- [ ] State and version are compared **after exceptions** to catch partial commits.
- [ ] `step(0)`, no-ops, invalid inputs, and overflows are tested.
- [ ] Old snapshots remain unchanged across updates.
- [ ] `N=0/1`, `N` near vector width/chunk size, and tails are tested.
- [ ] Disabled/enabled entities, negative velocities, and boundary values are tested.
- [ ] Swap-remove, stale handles, and generations are tested if using ECS.
- [ ] Atomicity/ownership, safe publication, and schedulers are tested under concurrency.
- [ ] Numeric equality is defined: exact/tolerance/bitwise, `NaN`/`Infinity`/signed zero.
- [ ] Serialized schemas, nullability, and versions are tested when I/O is involved.
- [ ] Randomized/differential tests run with saved seeds.
- [ ] Metamorphic properties derive from the spec rather than wishful assumptions.
- [ ] Minimal reproducers are saved for randomized failures.
- [ ] Mutations are tested to verify tests catch deliberate bugs.
- [ ] Reference/goldens are isolated from optimized-path helpers to avoid common-mode bugs.
- [ ] Test resources are bounded: `N`, memory, timeouts, worker counts, and logs free of sensitive data.
- [ ] Correctness gates run **before** microbenchmarks.
- [ ] Benchmarks do identical work, accounting for build/convert/output costs when relevant.
- [ ] p95/p99, GC, caches, memory bandwidth, and concurrent workloads are evaluated.
- [ ] Production layout migrations have feature flags/rollbacks or equivalent safety strategies.
- [ ] Every golden change is reviewed with a spec/version rationale.

## 30. Takeaways

- **Comparing layouts means comparing contracts, not physical positions.** AoS, SoA, ECS, row/column storage, or SIMD may lay out bytes differently while preserving business values by ID.
- **Independently computed golden fixtures** prevent reference and optimized implementations from sharing a bug while differential tests still PASS.
- **Reference models prioritize clarity**, combined with differential, property-based, and metamorphic testing to cover far more inputs/traces than fixed examples.
- **Normalize for the right purpose:** compare lists directly if order matters; canonicalize by ID or multiset if order does not matter yet multiplicity must hold.
- **Test both errors and post-error state:** overflow, duplicates, and invalid inputs must cause no partial commits under all-or-nothing contracts.
- **Snapshots, versions, and ownership** are part of correctness: right current values with mutated old snapshots are still a bug.
- **Layout bugs hide at boundaries:** ID→slot, swap-remove, last chunks, vector tails, padding, null bitmaps, serialization, and concurrent split/merge.
- **Floats need principled comparison policies**, never using epsilons to mask flipped decisions/thresholds or lost money.
- **A strong test suite kills typical bugs**, rather than auto-updating goldens whenever code changes.
- **Optimization matters only after correctness PASSES**, followed by measuring CPU, bytes, allocations, memory, throughput, and p99 under representative workloads.

When building software with Data-Oriented Programming, **pin down everything users of the system are allowed to observe**—per-ID data, transformations, aggregate results, errors, versions, and snapshots—then let representations evolve behind that contract. A clear golden result suite with independent oracles, boundary coverage, and reproducible failure reports lets you migrate from object graphs to SoA, rows to columns, scalar to SIMD, or into ECS chunks **without trading correctness for performance**.
