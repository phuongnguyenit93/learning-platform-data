# Value Domains, Input Size, and Resource Constraints

When specifying an algorithm, asking "what is the input?" is not enough. You need to know **what range of values each value can lie in**, **how large the input can be**, and **how much time, memory, and stack space the program is allowed to use**. These three groups of information determine the data types, correctness, data structures, and feasible algorithmic approaches.

## 1. Distinguishing Problem Statement, Valid Domain, and Execution Limits

A useful specification consists of four interrelated parts:

1. **Data and semantics:** what the input contains (array of numbers, string, graph, matrix...), what the elements represent, and what conditions the output must satisfy.
2. **Value domain:** which values each variable is allowed to take, for example `1 ≤ n ≤ 200_000`, `−10^9 ≤ a[i] ≤ 10^9`, whether edge weights can be negative, and whether strings contain Unicode characters or only ASCII.
3. **Input size:** number of elements, vertices, edges, queries, test cases, total characters, or number of bits to process. These are the parameters that govern complexity.
4. **Resource constraints:** running time, maximum memory, stack limit, I/O limits, or output size.

For example, the requirement "find the maximum sum of a nonempty contiguous subarray" defines **the answer to compute**. The conditions `1 ≤ n ≤ 200_000` and `−10^9 ≤ a[i] ≤ 10^9` define **the data the algorithm must handle correctly**. The time or memory limits of the runtime environment determine **whether an implementation is feasible**. Do not mix these three kinds of constraints together.

In problems where inputs are guaranteed to be valid, the algorithm is allowed to rely on that guarantee. When building an API or system that receives untrusted data, you must validate and handle inputs outside the published domain. This is a difference in **input contract**, not a reason to assume every problem must parse malformed data by default.

## 2. Describing Value Domains Precisely

A numeric interval is only part of a valid domain. When reading or writing a specification, clarify:

- **Type and bounds:** integer/floating-point; whether negative numbers or 0 are allowed; whether lower/upper bounds are inclusive; signed or unsigned types.
- **Structure:** whether an array is sorted; whether duplicate elements are allowed; whether a graph is directed or undirected; whether self-loops, multi-edges, or cycles exist; whether a matrix can be empty.
- **Relationships between variables:** `0 ≤ m ≤ n(n−1)/2` holds only for simple undirected graphs without self-loops; for other graph types, the bound on `m` can differ.
- **Aggregate constraints:** `Σ n_i ≤ 200_000` across all tests is very different from each test having `n_i ≤ 200_000` without an unbounded sum cap.
- **Output semantics:** whether one or multiple solutions may be returned; what to return if no solution exists; whether order stability, exact precision, or an error tolerance is required.

For example, "two pointers on a sorted array" requires guaranteeing **nondecreasing order**. If the input is unsorted, you must sort it or change the algorithm. "Sliding window to find a subarray with sum at most `S`" typically relies on monotonicity when elements are **nonnegative**; if negative numbers appear, expanding the window can decrease the sum, so the old proof and algorithm may no longer be valid.

In string problems, "length" must also be defined: UTF-8 byte count, UTF-16 code unit count, Unicode code point count, or user-perceived characters are different quantities. In Java, `String.length()` returns the number of **UTF-16 code units**, not necessarily the number of code points.

## 3. Input Size Is a Set of Parameters

Notation should match the actual structure:

| Data | Useful Parameters | Meaning |
|---|---|---|
| Array/list | `n` | Number of elements, not the magnitude of each element |
| Matrix/grid | `r, c` | Number of cells `r·c`; storing the full grid typically takes `O(r·c)` |
| Graph | `V, E` | Number of vertices and edges; `O(V+E)` differs from `O(V²)` |
| Multiple queries | `n, Q` | Preprocessing cost and total cost of `Q` queries |
| Multiple test cases | `T, Σn_i, Σm_i` | Total work across all datasets |
| String/file | `L` | Number of specified units: bytes, code points, characters... |
| Very large integers | `B` | Number of bits per operand; addition/multiplication is no longer `O(1)` by default on arbitrary-length numbers |

**Value domain and input size are two distinct axes.** An array with `n = 10^5` elements where `a[i]` is only in `0..100` may suit a counting table. An array with only `n = 10^3` elements where each number has thousands of digits requires accounting for big-integer operation costs.

For sparse graphs (`E` roughly of the same order as `V`), an adjacency list usually saves more memory than an adjacency matrix. For dense graphs, the choice may differ. Also consider the primary operations: looking up an edge, iterating neighbors, adding/removing edges, or running a path algorithm.

## 4. Deriving Arithmetic Bounds Before Choosing Data Types

A common mistake is checking only the domain of **a single element** while ignoring the domain of **intermediate expressions and results**.

Suppose `1 ≤ n ≤ 200_000` and `−10^9 ≤ a[i] ≤ 10^9`. Each element fits in a Java `int`, yet the sum of `n` elements can reach absolute value `200_000 × 10^9 = 2 × 10^14`. Therefore, the sum variable and intermediate sum values require `long`.

| Type in Java | Integer Domain | Scenario |
|---|---|---|
| `int` (32-bit, signed) | `−2^31 .. 2^31−1` | Indices, counts/values within range |
| `long` (64-bit, signed) | `−2^63 .. 2^63−1` | Sums, products, or accumulated weights larger than `int` |
| `BigInteger` | Arbitrary-precision integers, bounded by resources | Results that may exceed even `long` |

Practical rules:

- Determine bounds for **every addition, subtraction, multiplication, prefix sum, and pair count**. For instance, the number of pairs among `n` elements is `n(n−1)/2`; with `n = 100_000`, the result is `4_999_950_000`, exceeding `int`.
- **Widen types before operations:** use `(long) a * b`, not `(long) (a * b)` when `a` and `b` are `int`; the parenthesized expression in the latter can already overflow before casting.
- `long total = 0; total += x;` is safe once you have proved the sum bound fits in `long`. Switching to `long` does not automatically solve every problem; `long` can still overflow.
- When you need overflow detection instead of proving bounds manually, Java provides `Math.addExact`, `Math.multiplyExact`, and `Math.subtractExact`; these throw `ArithmeticException` on overflow.
- `Math.abs(Integer.MIN_VALUE)` still returns a negative value because there is no corresponding positive number in `int`. For an `int` operand, you can convert to `long` before taking the absolute value; `Long.MIN_VALUE` still requires special handling.
- For monetary calculations, do not automatically choose `double` if exact decimal representation is needed; consider integers in the smallest currency unit or `BigDecimal` according to the problem contract.

The domain also determines operation validity: division must avoid a zero divisor; real square roots require nonnegative arguments; array indices must belong to `0..n−1`; the remainder operator in Java with negative numbers can yield negative results (`−5 % 3 == −2`). If a nonnegative remainder for a positive modulus is needed, use `Math.floorMod` where appropriate.

## 5. Reading Time Constraints as a Complexity Problem

There is no universal threshold for "how many operations fit in one second": speed depends on hardware, language, object allocation, CPU cache, I/O, and the nature of operations. However, comparing **step growth at maximum input size** helps rule out infeasible approaches early.

| Assumed Size | `O(n)` | `O(n log₂n)` (approx.) | `O(n²)` |
|---|---:|---:|---:|
| `n = 2_000` | 2,000 | approx. 21,932 | 4,000,000 |
| `n = 200_000` | 200,000 | approx. 3,521,928 | 40,000,000,000 |

These numbers only illustrate **growth rates**, not machine operation counts, running times, or guarantees of meeting limits.

Evaluation process:

1. Record the parameters and maximum limits, including totals across multiple tests.
2. Compute the **worst-case** complexity of each approach; distinguish expected, average, and amortized complexity if data structures offer different guarantees.
3. Estimate practical operations: array scans, sorting, `HashMap` lookups, string copying, and allocating many objects have different costs.
4. Add preprocessing, per-query, and output costs. With `Q` queries, for example `O(n log n + Q log n)` can be more reasonable than `O(nQ)` despite extra preprocessing cost.
5. Test near-limit cases in the actual target runtime environment if execution limits are tight.

With nested loops, do not simply see "two loops" and conclude `O(n²)`: two nested loops may advance pointers monotonically so each element is visited a constant number of times, yielding `O(n)`. Conversely, iterating over all pairs `(i,j)` genuinely takes `Θ(n²)`.

When applying binary search on a value range, the iteration count is typically proportional to `log₂(R)` for a range of `R` distinct values, rather than necessarily the element count `n`. The prerequisites are that the check predicate is monotonic and the midpoint computation does not overflow.

## 6. Checking Memory, Stack, and I/O

Space complexity `O(n)` does not tell you the exact byte count, but you can make an initial estimate:

- `int[n]` holds about `4n` bytes of **element data**, `long[n]` about `8n` bytes; plus object headers, alignment, and related objects depending on the JVM.
- `int[200_000]` has about 800,000 bytes of data (roughly 0.76 MiB), excluding header. An `int[200_000][200_000]` array requires roughly **160 GB** in decimal units for element data alone, not counting the many subarrays. This representation cannot be chosen under most typical memory limits.
- `ArrayList<Integer>` and `HashMap<Integer, Integer>` typically consume much more memory than equivalent primitive arrays due to references, boxing, and table structures; do not infer exact bytes from `O(n)` notation.
- An undirected graph with `E` edges usually stores **two adjacency entries per edge**. The memory size of an adjacency list representation remains proportional to `O(V+E)`, but constant factors and storage types matter greatly.
- Recursion of depth `O(n)` can cause `StackOverflowError` even with plenty of heap memory; for long paths or chain-like graphs, consider iterative DFS/BFS with an explicit stack/queue.
- Inputs with many numbers/strings should be read using buffered I/O; avoid reading an entire file into a single string if file size can be large. Huge outputs also have a minimum cost proportional to the amount of data to print.

Distinguish between **auxiliary space** and total memory: an algorithm processing each element as it is read can use `O(1)` auxiliary space, whereas if required to store and return the entire input array, the storage cost for input/output still exists.

## 7. Value Domains Can Completely Change the Algorithm

| Condition in Specification | Design Consequence |
|---|---|
| Small `n`, e.g., a few thousand | `O(n²)` pair iteration may be worth considering if per-pair work is cheap and limits allow |
| `n` up to hundreds of thousands | Lean toward `O(n)` or `O(n log n)`; must prove if using quadratic loops |
| Integer values in small range `0..U` | Can use a counting/marking array of size `U+1`; must check `U` and memory |
| Values in a very wide range | Do not allocate an array of size `max − min + 1` when the range is large; consider sorting, hashing, or coordinate compression |
| Data is already sorted | Binary search / two pointers may fit; must preserve the ordering invariant |
| Negative numbers are permitted | Many sliding-window arguments based on monotonically increasing sums no longer apply |
| Graph edges have negative weights | Do not default to Dijkstra; path algorithm must handle weight domain and negative cycles |
| `E` small relative to `V²` | Adjacency list is usually better suited than a `V×V` matrix |
| Very many queries on rarely changing data | Consider preprocessing or data structures to reduce per-query cost |

An algorithmic decision can simultaneously depend on **data domain, operation count, and resources**. For example, a counting table has good time complexity for a small key domain, but `O(U)` memory becomes infeasible when `U` is huge even if `n` is small.

## 8. Complete Example: Maximum Contiguous Subarray Sum

**Specification**

- Input: integer `n` with `1 ≤ n ≤ 200_000`; followed by `n` integers `a[i]` with `−10^9 ≤ a[i] ≤ 10^9`, which may be negative, positive, or zero.
- Output: the maximum sum of **a nonempty contiguous subarray**. Choosing an empty subarray with sum 0 is not allowed.
- Element order must be preserved; do not assume the sequence is sorted.
- Assume one input dataset and that inputs conform to the bounds above.

**Deductions from constraints**

- Iterating all subarrays and recomputing sums from scratch can take `O(n³)`; iterating all endpoint pairs with prefix sums takes `O(n²)`. With `n = 200_000`, `n² = 4 × 10^10` is the reason to seek a linear approach.
- The absolute sum of at most `200_000` elements does not exceed `2 × 10^14`, so use `long` for sums; `int` is insufficient.
- Elements can be processed one by one as read, without storing the entire array, using `O(1)` auxiliary space.

**Invariant of Kadane's algorithm**

After processing `a[i]`, let `ending` be the maximum sum of a **nonempty contiguous subarray ending exactly at `i`**. Such a subarray either consists solely of `a[i]`, or appends `a[i]` to the best subarray ending at `i−1`:

`ending = max(a[i], previous_ending + a[i])`.

Variable `best` stores the maximum among all `ending` values considered so far. This invariant is maintained at each step, so upon finishing the array `best` is the required answer. Initializing `best = Long.MIN_VALUE` ensures all-negative sequences are handled correctly.

**Complete Java 17+ code**

Save the program as `MaxSubarray.java`:

~~~java
import java.io.BufferedInputStream;
import java.io.EOFException;
import java.io.IOException;

public class MaxSubarray {
    private static final class FastInput {
        private final BufferedInputStream input =
                new BufferedInputStream(System.in);
        private final byte[] buffer = new byte[1 << 16];
        private int position = 0;
        private int length = 0;

        private int readByte() throws IOException {
            if (position >= length) {
                length = input.read(buffer);
                position = 0;
                if (length < 0) return -1;
            }
            return buffer[position++];
        }

        long nextLong() throws IOException {
            int ch;
            do {
                ch = readByte();
            } while (ch >= 0 && ch <= 32);

            if (ch == -1) throw new EOFException("Missing input");
            int sign = 1;
            if (ch == '-') {
                sign = -1;
                ch = readByte();
            }
            if (ch < '0' || ch > '9') {
                throw new NumberFormatException("Invalid integer");
            }

            long value = 0;
            while (ch >= '0' && ch <= '9') {
                value = value * 10 + (ch - '0');
                ch = readByte();
            }
            return sign * value;
        }
    }

    public static void main(String[] args) throws Exception {
        FastInput input = new FastInput();
        long rawN = input.nextLong();
        if (rawN < 1 || rawN > 200_000) {
            throw new IllegalArgumentException("n out of domain");
        }
        int n = (int) rawN;

        long best = Long.MIN_VALUE;
        long ending = 0;
        for (int i = 0; i < n; i++) {
            long x = input.nextLong();
            if (x < -1_000_000_000L || x > 1_000_000_000L) {
                throw new IllegalArgumentException("a[i] out of domain");
            }
            ending = Math.max(x, ending + x);
            best = Math.max(best, ending);
        }
        System.out.println(best);
    }
}
~~~

Compile and run:

~~~bash
javac MaxSubarray.java
java MaxSubarray
~~~

Sample input:

~~~text
8
-2 1 -3 4 -1 2 1 -5
~~~

Standard output:

~~~text
6
~~~

The subarray achieving sum 6 is `4, −1, 2, 1`. If given `3` then `-4 -2 -7`, the result is `-2`, **not 0**, because the subarray must be nonempty.

Each element is processed once with a constant number of operations per iteration: **`O(n)` time, `O(1)` auxiliary space in `n`** (the input buffer has fixed size). The bound `|sum| ≤ 2 × 10^14` ensures every intermediate sum stays within `long`. The input bound checks clearly enforce the contract; in an environment guaranteeing valid data, those checks may be omitted.

## 9. Testing at the Boundaries, Not Just Typical Examples

When a specification has clear value domains and sizes, your test suite should follow them:

| Scenario | Suggested Data | What to Verify |
|---|---|---|
| Minimum size | `n=1, a=[−7]` | Returns `−7`; does not pick empty subarray |
| All negative | `[−4,−2,−7]` | Returns `−2` |
| All positive | `[1,2,3]` | Returns `6` |
| Contains 0 | `[0,−3,0]` | Returns `0` |
| Sum larger than `int` | `[10^9,10^9,10^9]` | Returns `3_000_000_000` using `long` |
| Maximum size | `200_000` elements all equal to `10^9` | Returns `200_000_000_000_000`; check time and memory |
| Multiple sign changes | `[−2,1,−3,4,−1,2,1,−5]` | Returns `6`; verify update invariant |

For another algorithm, build tests from that problem's own domain: empty array if valid; duplicates; min/max values; disconnected graphs; cycles; multiple queries; total size across all tests; inputs triggering worst-case behavior of the algorithm or data structure. You can randomly compare small inputs against a slow but easily proved solution to find counterexamples.

## 10. Common Mistakes and How to Avoid Them

1. **Choosing types by element size, forgetting sum expressions:** before coding, bound sums, products, differences, and combination counts; cast to `long` **before** the necessary operation.
2. **Relying on example numbers instead of maximum bounds:** analyze `n_max`, `E_max`, `Σn_i`, and maximum query count; small examples do not represent the problem.
3. **Applying a trick when its premises fail:** two pointers, sliding window, Dijkstra, counting tables, and binary search all have requirements on order, sign, domain, weights, or monotonicity.
4. **Checking only time while ignoring memory and stack:** `O(n)` with many objects can be heavy, `O(n²)` arrays can exceed memory, and deep recursion can overflow the stack.
5. **Treating `O(...)` as measured runtime:** complexity is a growth model; consider constant factors, JDK/JVM, I/O, and benchmark near the bounds in the real runtime environment.
6. **Ambiguous boundary specifications:** write explicitly `≤` vs `<`, whether empty/duplicates/negative/0 are allowed, the no-answer value, and exact output format.

**Pre-finalization checklist:** Are input domains and relationships between variables clear? Are empty, negative, duplicate, and extreme cases covered? Are size parameters and sums across multiple tests defined? Do numeric types hold all intermediate results? Can time, memory, and stack complexity withstand upper bounds? Are the assumptions needed by the algorithm genuinely guaranteed by the specification? Have cases near each bound been tested?

An algorithm is considered suitable only when it is **correct across the entire valid input domain** and **feasible within the given size and resource constraints**.
