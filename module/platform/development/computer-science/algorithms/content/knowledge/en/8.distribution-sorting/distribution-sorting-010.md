# Choosing Between Distribution Sorting and Comparison Sorting

**Comparison sorting** determines order by comparing keys against one another. **Distribution sorting** leverages key structure—such as integer value ranges, digits, or distribution assumptions—to count, classify, or scatter elements into groups before emitting sorted output. Neither family always wins: speed, memory, stability, key type, and problem constraints decide the right choice.

This lesson focuses on **how to make the decision**, not merely memorizing each algorithm's complexity. Representative algorithms are *counting sort*, *radix sort*, *bucket sort*, and comparison-based sorts such as merge sort, heap sort, quicksort, or Java's sorting APIs.

**Goals:** explain why the `Ω(n log n)` lower bound applies only to the comparison-based sorting model; compute key-domain size and `O(n+k)` cost for counting sort; state accurately the `O(d(n+b))` assumptions of radix sort and expected cost of bucket sort; compare stability, memory, and generality requirements; and apply reasoned decision-making using Java 17+ examples.

## 1. Clarifying the Problem Before Choosing an Algorithm

Suppose there are `n` records to sort by a key. Before selecting an algorithm, distinguish:

- **Key type:** bounded integers, real numbers, strings, composite keys, or objects with a `Comparator`? Can keys be negative, duplicated, or variable in size?
- **Key domain:** for integers in `[min,max]`, the number of possible values is `k=max−min+1`. This `k` is completely different from the element count `n`.
- **Output shape:** do we only need sorted numbers, or intact records preserving the relative order of equal-key records?
- **Static vs. streaming data:** one-shot sorting, or maintaining order under ongoing insertions/deletions?
- **Budget:** how much RAM, time, and I/O; are auxiliary arrays of length `n` or counters of length `k` permitted?
- **Near-sorted inputs:** many comparison algorithms exploit pre-sorted runs; never assume every input is uniformly random.

**Correctness always comes first:** if an algorithm assumes integer keys in a small domain yet actual data violates that assumption, output or memory allocation can fail even if the Big-O formula looks appealing.

## 2. Comparison Sorting: Generality and Lower Bound

A sorting algorithm **relying solely on comparisons between keys** uses outcomes like `a<b`, `a==b`, or `compare(a,b)` to decide order. Examples:

- **Merge sort:** splits the sequence, sorts, and merges; `Θ(n log n)` worst-case time, can be made stable, typically uses `Θ(n)` auxiliary space.
- **Heap sort:** leverages a heap; `Θ(n log n)` worst-case time, can run in `O(1)` auxiliary space on arrays, though standard versions are unstable.
- **Quicksort:** chooses pivots and partitions; `O(n log n)` average under suitable assumptions, while naive versions have `Θ(n²)` worst case. Variants and pivot strategies affect practical guarantees.
- **Optimized library sorts:** can exploit data traits and use specialized implementations for primitives vs. objects. Never assume a library API uses strictly one of the three textbook algorithms above across all versions.

### Why Does Ω(n log n) Appear So Often?

For `n` **distinct** keys, there are `n!` possible input orderings. In a decision-tree model where each comparison has at most a fixed finite number of outcomes (typically binary comparisons for distinct keys), to identify the correct order in the worst case, the tree must distinguish at least `n!` cases. The required depth is bounded by:

`Ω(log₂(n!)) = Ω(n log n)`.

Therefore every **general, purely comparison-based sorting** algorithm has an `Ω(n log n)` worst-case lower bound on comparisons. This is not a claim that “nothing can sort faster than `O(n log n)`”. Distribution sorting can use information about **key representation and domain**, not merely pairwise greater/less relations, and so is not bound by the same model's lower bound.

Nor does the lower bound mean every input requires `Ω(n log n)` comparisons: already-sorted data, bounded domains, or other structural assumptions can allow faster execution. Always distinguish **worst-case lower bounds for the general problem** from **costs on a structured input class**.

## 3. Counting Sort: Choose When the Value Domain Is Small Enough

**Counting sort** fits when keys are integers or map cleanly to **discrete integer indices** over an allocatable domain.

Let `min` be the minimum key, `max` the maximum key, and `k=max−min+1`. Use `count[0..k−1]`, where key `x` maps to position:

`index(x)=x−min`.

Two distinct needs must be separated.

**If sorting only integer values**, you can count frequencies and emit each value the corresponding number of times. Original objects need not be retained. If only numbers are needed, this is simple.

**If sorting records with payloads**, records must be preserved and **stability** may be needed. Stable counting sort builds prefix-sum end positions and scans input **from right to left** to place each record into its slot in the output array. Equal-key records then retain their initial relative order.

### Example with Negative Keys and Duplicate-Key Records

Given records `(key,id)`:

`[(3,A),(-1,B),(3,C),(0,D),(-1,E),(2,F)]`.

Here `min=-1`, `max=3`, `k=5`. Counts for keys `[-1,0,1,2,3]` are:

`count=[2,1,0,1,2]`.

Prefix sums of elements with key `≤` each key are:

`end=[2,3,3,4,6]`.

Scanning backwards and placing records at `output[--end[index(key)]]` produces:

`[(-1,B),(-1,E),(0,D),(2,F),(3,A),(3,C)]`.

The two key-`-1` records stay `B` before `E`; key `3` stays `A` before `C`. That is **stability**. Comparing only numeric keys without IDs hides equal-key ordering, making `(key,id)` pairs ideal for verification.

### Complexity and Trade-Offs

- Scanning input for `min`/`max`: `O(n)` if needed.
- Initializing the `k`-element count array: `Θ(k)`.
- Counting keys: `Θ(n)`.
- Computing prefix sums: `Θ(k)` when stable output is needed.
- Placing `n` records into output: `Θ(n)`.

Total time **Θ(n+k)**, auxiliary space **Θ(n+k)** for the stable record version. If only counting and writing **key values** back into the input array, auxiliary space can be **O(k)**, without guaranteeing payload order preservation in the stability sense.

**Key takeaway:** counting sort is not unconditionally `O(n)`. When `k=Θ(n)` or smaller, `Θ(n+k)=Θ(n)`. When `k≫n`, allocating and initializing `count` can dominate or exhaust memory.

Examples:

| Scale | Key Domain | `k` | Initial Assessment |
|---|---|---:|---|
| `n=200,000`, scores in `0..1000` | `0..1000` | 1,001 | Counting sort is a strong candidate |
| `n=1,000`, keys in `-1,000,000..1,000,000` | `-1,000,000..1,000,000` | 2,000,001 | Domain large relative to `n`; likely not worth allocating `count` |
| `n=10`, keys from `Integer.MIN_VALUE` to `Integer.MAX_VALUE` | Full signed `int` domain | 4,294,967,296 | Impossible to allocate one array slot per value in Java |

When there are few **distinct values** yet a huge gap between `min` and `max`, never assume direct counting sort is cheap just because distinct keys are few; `k` still equals the **domain width**. You might consider coordinate compression or key mapping, while accounting for the extra sorting or key-processing cost of compression.

### Watch Out for Overflow and Memory in Java

The following expression can overflow `int` before allocation:

~~~java
int width = maxKey - minKey + 1; // Can overflow int.
~~~

Compute in `long` first:

~~~java
long width = (long) maxKey - minKey + 1L;
if (width <= 0 || width > 1_000_000L) {
    throw new IllegalArgumentException("Range too wide");
}
int[] count = new int[(int) width];
~~~

The limit `1_000_000` here is merely an **illustrative memory policy**, not a rule of counting sort. Real systems must also consider the output array, count array, record structures, JVM heap, and other temporary data.

## 4. Radix Sort: Keys Decomposable into Digits or Bit Groups

**Radix sort** does not require a small contiguous integer domain like counting sort. Instead, it processes **`d` digits** per key in base **`b`** across multiple distribution passes. For 32-bit integers with base 256, each digit is one byte, requiring at most 4 passes for 4 bytes.

In **LSD (least significant digit first)**, processing runs from the least significant digit to the most significant digit. **Every pass must be stable** so the ordering established by lower digits is not destroyed by higher-digit passes.

With `d` passes and `b` digit values, if each pass runs stable counting sort on `n` elements:

**`T(n,d,b)=O(d(n+b))`**, auxiliary space typically **O(n+b)**.

This is a bound in terms of **pass count and radix**, not a promise that “all data types sort in `O(n)`”. When `d` or `b` grows with key length, runtime grows too. A larger radix lowers passes yet enlarges counters and memory cost; a smaller radix shrinks counters yet needs more passes.

**Example:** for 32-bit `int`, `b=256, d=4` achieves `O(4(n+256))` time and `O(n+256)` auxiliary space in a word-operation model. Still, bit manipulation, multi-pass reads/writes, and intermediate buffers have real costs. For tiny `n`, a simple comparison sort can be faster despite a worse asymptotic curve.

### Handling Negative Integers

Sorting signed integers cannot naively take bytes and treat unsigned order as signed order. For Java signed `int`, a useful byte-radix mapping is:

`transformed = key ^ Integer.MIN_VALUE`.

When **comparing `transformed` in 32-bit unsigned order**, signed `int` keys sort into exact ascending order after mapping. For each byte:

~~~java
// Illustrative step extracting digit 0..255; shift is 0, 8, 16, or 24.
int digit = ((key ^ Integer.MIN_VALUE) >>> shift) & 0xFF;
~~~

Note: XOR **does not** keep regular signed `int` comparison intact; it transforms the representation to sort by **unsigned bit-group order**. In LSD, run passes from low byte to high byte and keep every distribution pass stable.

For **variable-length strings**, radix sort needs rules for missing characters, digits, Unicode comparison, and lexicographic order. Never treat the pass count as constant if key length is unbounded.

### When Is Radix a Good Choice?

Radix is worth considering when keys are numerous, have fixed width (e.g., many `int`s or `long`s) or convenient digit structure, and sufficient memory exists for distribution passes. If objects require complex custom comparators or lack clean digit encodings, comparison sorting is usually easier to prove correct and maintain.

## 5. Bucket Sort: Advantage from Distribution, Not Range Alone

**Bucket sort** scatters elements into **buckets** by value or interval, sorts within each bucket, and concatenates buckets in order. It is particularly useful when data is fairly uniformly distributed over a known domain.

Given `n` real numbers in `[0,1)` and `b` buckets, a simple mapping is:

`bucketIndex(x) = floor(b·x)`.

When `0≤x<1`, indices lie in `0..b−1`. The condition **`x<1`** is critical: at `x=1`, the formula yields `b`, out of range. If the domain includes the right endpoint, adjust the rule or clamp the index intentionally.

Assuming independent, nearly uniform elements, `b=Θ(n)`, and an appropriate in-bucket sorter (such as insertion sort for tiny buckets), bucket sort can achieve **expected `O(n+b)=O(n)` time**. If many elements land in one bucket sorted with insertion sort, the worst case can be **`Θ(n²)`**.

**Crucial point:** bucket sort **does not guarantee `O(n)` worst case** merely because data lies in `[0,1)`. Value domain and probability distribution are distinct assumptions. Clustered data, heavy duplicates, or poorly chosen bucket mappings cause imbalance. Using an `O(s log s)` comparison sort inside a bucket of size `s` changes the worst-case bound while still incurring bucket-sorting cost.

Bucket sort must also guarantee **ordering across buckets**: every value in a lower bucket must be no greater than every value in a higher bucket under the output comparator. If bucketing criteria conflict with the desired sort order, concatenating buckets will not yield sorted output.

## 6. Direct Comparison of Three Distribution Methods vs. Comparison Sorting

| Criterion | Counting Sort | LSD Radix Sort | Bucket Sort | General Comparison Sort |
|---|---|---|---|---|
| Key precondition | Integers / sufficiently small discrete domain `k` | Decomposable into `d` digits, `b` values per digit | Mappable to ordered buckets; fast expectation usually requires favorable distribution | Consistent comparison order |
| Commonly analyzed cost | `Θ(n+k)` | `O(d(n+b))` | Expected `O(n+b)` under suitable assumptions | `O(n log n)` with guaranteed algorithms; naive quicksort has `Θ(n²)` worst |
| Auxiliary space | `Θ(n+k)` if stable on records | `O(n+b)` for typical setups | `O(n+b)` or depends on bucket storage/handling | Algorithm-dependent: `O(1)` for heap sort, `O(n)` for typical merge sort |
| Stability | Can be designed stable | LSD requires every pass stable | Depends on bucket handling and equal-key ordering | Algorithm-dependent; merge sort can be stable |
| Strength | Small key domain `k` vs. `n` | Fixed-width numeric/digit keys, large `n` | Data with favorable distribution | Flexible for arbitrary keys and comparators |
| Risk | Huge `k`, allocation/index overflow | Multiple passes, negative signs, buffers | Unbalanced buckets, wrong distribution assumptions | `Ω(n log n)` worst-case comparison bound for general problem |

**Read the table carefully:** “O(n log n)” does not describe every Java API on every data type; it is the typical bound when picking a comparison sort with that guarantee. Know the runtime version, element type, and contract. Big-O expressions do not automatically capture I/O, boxing, disk access, or output formatting.

## 7. Stability and How It Shapes Your Choice

A **stable** sorting algorithm preserves the relative order of equal-key records. For example, the sequence:

`[(2,A),(1,B),(2,C)]`

sorted stably in ascending order by key becomes:

`[(1,B),(2,A),(2,C)]`.

If an algorithm swaps `(2,A)` and `(2,C)` into reverse order, it is unstable even though keys are ascending.

Stability matters when:

- Data was pre-sorted by a secondary criterion and is now sorted by a primary criterion. A stable sort preserves secondary order inside equal primary groups.
- Records have an arrival/priority order that must be kept across ties.
- Using LSD radix sort: ordering from lower-digit passes must survive within groups sharing a higher digit.

**Do not confuse stability with “unique output”:** if sorting only an `int[]` array, equal values carry no distinct IDs to observe order; stability has little practical visibility. When sorting `Item(key,id)`, however, reordering equal-key records violates the contract.

In Java, `Arrays.sort(T[], Comparator)` on **object arrays** is documented as stable. That differs from assuming every `Arrays.sort` overload on primitives preserves record identity. Primitives carry no IDs to track equal-key records. When sorting objects by key while preserving tie order, use an appropriate comparator with a stable API, or implement stable counting/radix sort.

## 8. RAM Cost, Write Volume, and Scalability

Operation-count Big-O can hide major memory differences:

- `int[k]` reserves roughly `4k` bytes for **counter elements** (aside from Java array headers and alignment). At `k=1,000,000`, counters alone take about 4 MB.
- An output array of `n` record references adds roughly `n×` reference width, plus the objects themselves. For `Item[]`, the factor depends on JVM and compressed-oops settings.
- LSD radix sort writes to an intermediate output buffer across multiple passes; even with small `b`, it reads/writes all `n` elements `d` times. Memory bandwidth and locality often dominate runtime.
- Bucket sort may store bucket structures and per-bucket lists; allocating many small objects can increase allocation and GC cost.
- Comparison sorts can work in-place with minimal extra memory (e.g., heap sort), or use `O(n)` auxiliary space to gain stability and speed.

**Data larger than RAM:** if full data or counters cannot fit in memory, consider **external sorting**—such as external merge sort with block I/O. An algorithm linear in CPU operations may perform poorly if it requires huge counting arrays or unfriendly memory/disk access patterns.

**Numeric type limits:** counting sort must compute domain width from `min`/`max` in a wider type and validate before casting to `int` or allocating. When checking thresholds like `4*n` with `int` `n`, use `4L*n` to avoid overflow before comparison. A theoretically sound algorithm can still fail completely due to Java index overflow.

## 9. Step-by-Step Selection Process

A reliable decision workflow:

1. **Specify the ordering contract:** ascending/descending, which key, duplicates allowed, stability needed, comparator complexity?
2. **Determine scale:** `n`, time/RAM limits, sort frequency; primitives or objects?
3. **Analyze key domain:** if integer keys, compute `k=(long)max-(long)min+1` without overflow. If `k` is small and RAM suffices, consider counting sort.
4. **Analyze digit structure:** if keys have fixed width and `n` is large, consider radix sort with sensible `b` and `d`; verify negative handling and stability.
5. **Analyze distribution:** consider bucket sort's expected-time claims only with evidence/specs on distribution; plan for worst-case skew.
6. **If no clear structural advantage exists:** use a guaranteed comparison sort—typically a tested Java library API—rather than writing an error-prone custom distribution sort.
7. **Evaluate total cost:** include preprocessing, allocations, read/write passes, worst cases, stability, and maintenance effort.
8. **Benchmark on realistic data:** measure under a representative JVM and memory limit with proper warmup for short benchmarks, never concluding from a single run. Asymptotics guide analysis; they do not replace measurement.

### Typical Scenarios

| Data / Requirement | Candidate Choice | Primary Rationale |
|---|---|---|
| 200,000 exams, integer scores `0..1000`, sort by score | Counting sort | `k=1001` is tiny compared to `n`, `O(n+k)` |
| 1,000 integers spanning `-10⁹..10⁹` | Comparison sort | `k` nears `2×10⁹`, impractical for `count` |
| Millions of 32-bit integers, ample RAM, high throughput | Radix sort, benchmarked against standard sort | 4 byte passes give linear cost in `n` |
| User list sorted by name with custom locale rules | Stable object comparison sort | Comparator and stability matter more than arithmetic mapping |
| Nearly uniform reals on `[0,1)`, large `n` | Bucket sort if distribution holds | Can deliver linear expectation; test skewed buckets |
| Nearly sorted integer keys, moderate size | Run-exploiting comparison API | Avoid unnecessary preprocessing; measure in practice |
| Tight memory, huge `k` | Avoid direct counting | Counting array infeasible even if `n` is small |
| Must sort stably and preserve IDs | Stable counting, stable radix, or stable object sort | Sorting keys alone and losing ID order violates requirements |

**Do not choose by slogans:** “Counting sort is `O(n)` so it beats `O(n log n)`” ignores `k`, memory, and initialization overhead. “Bucket sort is always `O(n)`” ignores distribution assumptions. “Quicksort is always `O(n log n)`” ignores naive worst cases. And “4-pass radix is guaranteed fast” ignores per-pass cost and memory traffic.

## 10. Complete Java 17+: Automatically Choosing Stable Counting vs. Comparison Sort

The example below does not try to build a general sorting library. It illustrates a **controlled selection policy** between:

- **Stable counting sort** when integer keys have a sufficiently small domain.
- **`Arrays.sort(T[], Comparator)`** when the key domain is too wide relative to `n` or exceeds an allocation threshold.

Each record is `Item(key,id)`, making equal-key order directly visible. The method does not modify the input array, returning results via `SortResult`.

**Illustrative policy:** use counting sort only when `k≤1,000,000` and `k≤4n`. This is a simple threshold to demonstrate selection; it is **not a universal optimum**, nor does it guarantee counting sort is faster in every run or fits RAM in every environment. Production systems with concrete memory budgets should base thresholds on real limits.

Save as **`SortChoiceDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Comparator;

public final class SortChoiceDemo {
    record Item(int key, String id) {}
    enum Strategy { COUNTING, COMPARISON }
    record SortResult(Item[] items, Strategy strategy) {}

    private static final int MAX_RANGE = 1_000_000;

    static SortResult sort(Item[] input) {
        if (input == null) {
            throw new IllegalArgumentException("Input must not be null");
        }

        for (Item item : input) {
            if (item == null) {
                throw new IllegalArgumentException("Null item");
            }
        }

        if (input.length == 0) {
            return new SortResult(new Item[0], Strategy.COMPARISON);
        }

        int min = input[0].key();
        int max = min;

        for (Item item : input) {
            if (item.key() < min) {
                min = item.key();
            }
            if (item.key() > max) {
                max = item.key();
            }
        }

        long width = (long) max - min + 1L;
        if (width <= MAX_RANGE && width <= 4L * input.length) {
            return new SortResult(
                    stableCountingSort(input, min, (int) width),
                    Strategy.COUNTING);
        }

        Item[] copy = input.clone();
        Arrays.sort(copy, Comparator.comparingInt(Item::key));
        return new SortResult(copy, Strategy.COMPARISON);
    }

    private static Item[] stableCountingSort(
            Item[] input, int min, int width) {
        int[] end = new int[width];

        for (Item item : input) {
            int index = (int) ((long) item.key() - min);
            end[index]++;
        }

        // end[i] is the number of records with key <= (min+i).
        for (int i = 1; i < width; i++) {
            end[i] += end[i - 1];
        }

        Item[] output = new Item[input.length];

        // Backward scan preserves relative order when keys tie.
        for (int i = input.length - 1; i >= 0; i--) {
            Item item = input[i];
            int index = (int) ((long) item.key() - min);
            output[--end[index]] = item;
        }

        return output;
    }

    private static String display(Item[] input) {
        StringBuilder result = new StringBuilder("[");
        for (int i = 0; i < input.length; i++) {
            if (i > 0) {
                result.append(", ");
            }
            result.append(input[i].key())
                  .append(":")
                  .append(input[i].id());
        }
        return result.append("]").toString();
    }

    public static void main(String[] args) {
        Item[] narrow = {
            new Item(3, "A"),
            new Item(-1, "B"),
            new Item(3, "C"),
            new Item(0, "D"),
            new Item(-1, "E"),
            new Item(2, "F")
        };

        Item[] wide = {
            new Item(-1_000_000, "X"),
            new Item(5, "Y"),
            new Item(-1_000_000, "Z")
        };

        SortResult first = sort(narrow);
        SortResult second = sort(wide);

        System.out.println("Narrow strategy: " + first.strategy());
        System.out.println("Narrow result: " + display(first.items()));
        System.out.println("Wide strategy: " + second.strategy());
        System.out.println("Wide result: " + display(second.items()));
        System.out.println("Input preserved: " + display(narrow));
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac SortChoiceDemo.java
java SortChoiceDemo
~~~

Expected stdout:

~~~text
Narrow strategy: COUNTING
Narrow result: [-1:B, -1:E, 0:D, 2:F, 3:A, 3:C]
Wide strategy: COMPARISON
Wide result: [-1000000:X, -1000000:Z, 5:Y]
Input preserved: [3:A, -1:B, 3:C, 0:D, -1:E, 2:F]
~~~

**Explanation:**

- `narrow` has `n=6`, `min=-1`, `max=3`, so `k=5`; `k≤1,000,000` and `k≤24`. The program selects stable counting sort, preserving `B` before `E` and `A` before `C`.
- `wide` has `n=3`, `min=-1,000,000`, `max=5`, so `k=1,000,006`. The counting array exceeds `MAX_RANGE=1_000_000` as well as `4n=12`, triggering the comparison branch. `Arrays.sort` on `Item[]` keeps `X` before `Z` since both share key `-1,000,000`.
- The original `narrow` array keeps its exact order, because counting creates a new `output[]` and the comparison branch sorts `clone()`.
- In stable counting, `end[]` initially counts records with key no greater than each value. Placing a record at `output[--end[index]]` decrements that group's end pointer by one. Going right to left places later occurrences at higher indices.
- Using `long width=(long)max-min+1L` avoids overflow across the full `int` domain; casting to `int` happens only after passing the threshold check. Computing `4L*input.length` likewise prevents multiplication overflow.
- On empty input, the method returns an empty array labeled `COMPARISON` by default policy; nothing needs sorting.

**Complexity:** selecting the strategy scans `n` elements for `min`/`max` in `O(n)`. In the counting branch, total time is **Θ(n+k)** and auxiliary space is `Θ(n+k)`. In the comparison branch, cloning takes `Θ(n)`, while sorting objects via the API has comparison-sort bounds and costs; with a constant-time integer comparator and a stable comparison sort guaranteed at `O(n log n)`, total time is `O(n log n)` for large `n`, with `O(n)` auxiliary space possible. The example intentionally omits bucket/radix from the automatic switcher because choosing them depends on additional data structures and assumptions.

**Limitations of the example:** `Item` uses objects, adding overhead compared to `int[]`. The heuristic threshold only prevents allocating overly wide count tables under a simple rule, without bounding total heap for output arrays or records. Never drop this directly into production as an automatic optimizer for multi-billion-element data or severely RAM-constrained environments.

## 11. Examples of Bad Decisions and How to Fix Them

### 11.1. Mistaking “Small k” for Few Distinct Elements

Suppose `a=[-1_000_000_000, 0, 1_000_000_000]`. Only three distinct values appear, yet `k=2,000,000,001`. Allocating `count[k]` over the contiguous domain would take over 8 GB just for the `int` counters, before considering other objects or Java's array allocation limits.

**Fix:** compute `k` from **`max−min+1`** in `long`; when `k` is huge, choose comparison sorting or a mapping/compression strategy accounting for full cost.

### 11.2. “Four-Pass Radix Is Guaranteed O(n) for All Numbers”

For fixed 32-bit `int`, exactly 4 byte passes can run, making runtime linear in `n` under appropriate word operations. For arbitrary-precision integers spanning millions of bits, however, pass count `d` grows with bit length; `d=4` no longer holds. Operations on `BigInteger` also depend on operand length.

**Fix:** state key width, radix `b`, pass count `d`, sign handling, and intermediate buffer space explicitly.

### 11.3. “Bucket Sort Runs in Linear Time Regardless of Data”

If all `n` elements land in a single bucket, the algorithm loses all benefit of uniform spread. With internal insertion sort on that bucket, cost can hit `Θ(n²)`.

**Fix:** cite expected-time bounds only when distribution assumptions hold; if a strong worst-case bound is required, pick an appropriate per-bucket algorithm or a guaranteed comparison sort.

### 11.4. “Sorted Is Good Enough—Stability Doesn't Matter”

Given `[(2,A),(1,B),(2,C)]` where equal-key order must be preserved, outputting just `[1,2,2]` drops IDs and is not record sorting. An unstable algorithm could place `C` before `A`.

**Fix:** define precisely what objects are sorted, verify algorithm/API stability, and test with multiple records sharing keys but having distinct IDs.

### 11.5. “Any Java Sorting API Behaves the Same”

`Arrays.sort(int[])` operates on primitives, whereas `Arrays.sort(Item[], Comparator)` sorts object references under a comparator with a stability guarantee. `Collections.sort(List)` and `List.sort(Comparator)` operate on lists. Overheads like boxing, comparator calls, temporary buffers, and locality differ; Big-O tables cannot substitute for knowing the API.

**Fix:** verify element types, API contracts, sort frequency, and realistic data before drawing conclusions.

## 12. Testing Selection Quality and Correctness

**Edge cases to test:**

1. **Empty sequence:** returns empty array without reading nonexistent first element or computing `min`/`max`.
2. **Single element:** output unchanged; should not trigger unnecessary distribution passes.
3. **All keys equal:** counting sort has `k=1`; stable output must preserve exact ID order.
4. **Negative keys and 0:** verify `key−min` shift in `long`, never indexing directly by `key`.
5. **`int` domain endpoints:** `Integer.MIN_VALUE` and `Integer.MAX_VALUE` give `k=4,294,967,296`; counting branch must be rejected before allocation.
6. **Wide domain with small `n`:** verify fallback to `Arrays.sort` avoids giant count tables.
7. **Many duplicate keys with distinct IDs:** confirm equal-key records retain input order.
8. **Ascending, descending, random, and nearly sorted keys:** test correctness and performance across distributions.
9. **Skewed input into one group:** never claim bucket sort is expected-linear if data violates its distribution assumption.
10. **Large data near RAM limits:** include counts, output, record references, and GC overhead.
11. **Multi-pass radix:** check per-pass stability as well as negative and extreme values.
12. **Comparator with secondary keys or custom order:** distribution by integer key alone is wrong if the comparator specifies another order.

### Differential Testing

For small arrays, you can:

1. Generate many `Item(key,id)` inputs containing negative/positive keys and heavy duplicates.
2. Produce reference output using a **stable** comparison API with `Comparator.comparingInt(Item::key)`.
3. Run stable counting sort on arrays within the bounded key domain.
4. Compare the **entire sequence of records**, not just keys, to verify stability.
5. Run inputs exceeding thresholds to verify the fallback uses comparison sorting and allocates no count table.
6. Test ultra-wide `int` ranges to catch `width` overflow bugs.

### Pre-Submission Selection Checklist

- What is `n`, and is key domain `k` computed in a sufficiently wide type?
- Are we sorting **objects with IDs** or plain primitive values?
- Must relative order between equal keys be preserved?
- Can keys be split into `d` base-`b` digits for radix sort; how are negatives handled?
- For bucket sort, are distribution assumptions stated explicitly, and what is the worst case when elements pile into one bucket?
- Do we need a worst-case guarantee or average/expected performance?
- Are `O(k)`, `O(n+k)`, or `O(n+b)` auxiliary arrays actually allocatable?
- Does total cost include preprocessing, allocations, copying, I/O, and pass counts?
- Is there a reliable, stable comparison sort as the default when the specification offers no distribution advantage?

**Conclusion:** Choose distribution sorting when **key domain or digit structure provides a genuine advantage** and memory costs are acceptable. Choose comparison sorting when you need **generality, flexible comparators, clear worst-case/memory guarantees, or a dependable default**. What decides the choice is not merely `O(n)` vs. `O(n log n)`, but the **proven set of assumptions and total cost on actual data**.
