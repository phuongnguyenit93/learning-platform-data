# Cost Models and Primitive Operations

**Goal:** Know what assumptions underlie a statement like "the algorithm takes O(n) time"; identify the primitive operations to count; construct cost expressions from loops, conditional branches, and function calls; distinguish theoretical operation counts from actual runtime, especially when using Java.

In algorithm analysis, "fast" or "slow" requires a **unit of measurement and a cost model**. Two programs performing the same task may use vastly different numbers of comparisons, memory accesses, bytes read/written, or operations on large integers. A cost model lets us establish explicit assumptions to compare algorithms on a principled basis.

## 1. What Is a Cost Model?

A **cost model** specifies which operations are counted, the cost of each operation, and how costs add up during execution. Let `x` be a valid input; total cost can be expressed as:

`C(x) = Σ_i c_i · N_i(x)`

Where:

- `N_i(x)` is the number of times the algorithm executes operation type `i` on input `x`, such as a comparison, addition, array read, or disk block access.
- `c_i` is the cost per execution of operation type `i` under the active model. When analyzing primitive operation counts, each `c_i` is typically treated as a positive constant.
- `C(x)` depends on the **specific values and structure of the input**, not solely its length; for instance, linear search may stop at the first element or scan the entire array.

Once a size metric `|x| = n` is fixed, we can examine cost as a function of `n`. To define **worst-case cost**, use:

`T_worst(n) = max { C(x) : x is valid and |x| = n }`.

This is defined across all valid inputs of the same size. If the set of valid inputs at size `n` is empty, the domain must be adjusted; in standard finite problems, the maximum is usually clear.

**Important ordering:** specify the problem and input domain → choose the size parameter → state the operation model → count operations → derive the cost function → state asymptotic bounds. Skipping the model-selection step makes conclusions like "an operation takes O(1)" easy to misinterpret.

## 2. Common Cost Models

| Model | Primary cost unit | Suitable for | Limitations to remember |
|---|---|---|---|
| **RAM / word-RAM** | One basic operation on a machine word, accessing an addressed memory cell | Standard analysis of arrays, indices, loops, in-RAM data structures | Assumes memory access and word operations have constant cost; omits cache, GC, OS details |
| **Comparison model** | Number of comparisons between two keys | Sorting, searching, comparison-based search trees | Does not treat processing huge keys as free; comparison lower bounds do not automatically apply to counting/radix sort |
| **Bit complexity model** | Operations on bits or bounded-size words | Very large integers, encoding, cryptography, arithmetic algorithms | Operations on `B`-bit numbers cannot be assumed O(1) |
| **I/O / external memory model** | Number of block transfers between disk and internal memory, typically `B` elements/bytes per block by definition | External sorting, databases, data exceeding RAM | Two algorithms with identical CPU operation counts can differ dramatically in block reads/writes |
| **Empirical cost model** | Runtime, peak memory, allocations, cache misses... measured in a concrete environment | Implementation tuning, checking execution limits | Results depend on hardware, JVM, JIT, data, profiler, and run count |

### Distinguishing RAM and Word-RAM

In the simple RAM model, additions, comparisons, and memory reads/writes typically have unit cost. **Word-RAM** makes explicit that these operations act on a **machine word** of width `w` bits. Algorithms usually require `w` large enough to store indices of an `n`-element structure, i.e., `w ≥ ⌈log₂ n⌉` in the appropriate model.

You cannot apply the assumption "addition is O(1)" to a `BigInteger` millions of bits long and conclude an entire big-integer algorithm is O(n) in operand count. The **bit length of operands** must be accounted for. For example, adding two integers up to `B` bits runs in O(B) time under the standard bit model; big-integer multiplication has costs depending on the multiplication algorithm used.

Similarly, accessing an array slot is O(1) in RAM yet may be slower or faster on real hardware due to cache behavior and data locality. Models intentionally abstract away those factors to reveal growth rates as `n` increases.

## 3. What Counts as a "Primitive Operation"?

A **primitive operation** is the smallest unit of work an analyst chooses to count in a model. For algorithms operating on machine-sized integers, the following are usually treated as having constant cost:

- Assigning a value to a variable, incrementing or decrementing a counter.
- Adding, subtracting, multiplying, dividing, or taking the remainder of two fixed-width primitive values (not implying all run at identical speed).
- Comparing two primitive values: `<`, `<=`, `==`, `>`...
- Reading or writing an array element at a valid index.
- Checking a branch condition, returning a result, passing a fixed number of arguments.

**Not every expression that looks like "one line" is an O(1) operation.**

Java examples:

| Expression / Operation | Typical RAM cost when length varies | Notes |
|---|---|---|
| `int x = a[i];` | O(1) | Assumes valid index and existing array |
| `long y = p + q;` | O(1) | Two fixed-width `long` values |
| `arr.length` or `list.size()` on `ArrayList` | O(1) | Simply reads a stored size |
| `new int[n]` | O(n) time, O(n) space | Java initializes array elements to default values |
| `Arrays.copyOf(arr, n)` | O(n) time and space for result array | Copies/initializes `n` elements |
| `list.get(i)` on `ArrayList` | O(1) | Positional access |
| `list.add(0, x)` on `ArrayList` | O(n) | Must shift existing elements |
| `list.add(x)` at end of `ArrayList` | O(1) **amortized** | Occasional capacity resize can cost O(n) |
| `s.equals(t)` on two `String`s up to length `L` | O(L) worst case | May stop early on differing lengths or characters |
| `StringBuilder.append(s)` | O(|s|) for appending content, aside from buffer resizes | Multiple appends may have amortized cost |
| `map.get(key)` on `HashMap` | Often analyzed as expected near O(1) under suitable hashing assumptions | No absolute worst-case O(1) guarantee for all key distributions and inputs |
| `System.out.println(s)` | Depends on text length and I/O environment | Cannot print `L` characters without processing that output volume |

The rows above are **analytical models**, not a CPU speed chart or performance guarantee across all JDK versions. In particular, a Java method's name does not reveal its cost; you must look at its internal operations and the size of the data it handles.

### Logical Operators and Short-Circuit Evaluation

Java evaluates `a && b` with **short-circuiting**: if `a` is `false`, `b` is not evaluated. Likewise, `a || b` does not evaluate `b` if `a` is already `true`.

Suppose `a` costs 1 unit and `b` costs `n` units. In `a && b`, a single condition check can cost anywhere from O(1) to O(n), depending on the data. Thus, you cannot count every `if` statement as "one constant-time operation" when the condition expression itself calls a function whose cost scales with `n`.

## 4. Counting the Cost of a Linear Loop

Consider the illustrative Java code below; `a` is an existing `n`-element array:

~~~java
long sum = 0;
for (int i = 0; i < a.length; i++) {
    sum += a[i];
}
~~~

Let `n = a.length`:

- Initializing `sum = 0` executes once.
- Initializing `i = 0` executes once.
- Checking `i < n` executes **`n + 1` times**: `n` times true and once false to exit.
- Reading `a[i]`, adding, and assigning to `sum` execute **`n` times** each.
- Updating `i++` executes **`n` times**.

When the respective operations have constant costs `c_1, c_2, ...`, a cost model takes the form:

`T(n) = c_1 + c_2 + c_3(n+1) + c_4 n + c_5 n = a n + b`,

where `a, b` are constants independent of `n`. When `a > 0` and `n` grows, we conclude **`T(n) = Θ(n)`**.

Common pitfall: the final check, though it does not execute the loop body, must still be counted if analyzing check counts. However, when only assessing growth order, adding 1 check does not change `Θ(n)`.

**Regarding Java:** `sum` in the example is `long`, yet if all `a[i]` are very large and `n` is large enough for the sum to exceed the `long` range, addition can still overflow. When using the RAM model to assert correctness, separate two assumptions: the **cost** of addition and the **value domain** ensuring the addition result has the intended meaning.

## 5. Counting Operations in Nested Loops

Two nested loops do not automatically have O(n²) complexity; you must count **how many times the innermost body executes**.

### 5.1. Traversing All Index Pairs

~~~java
long pairs = 0;
for (int i = 0; i < n; i++) {
    for (int j = i + 1; j < n; j++) {
        pairs++;
    }
}
~~~

For each `i`, the inner loop body runs `n − i − 1` times. The total number of `pairs` increments is:

`(n−1) + (n−2) + ... + 1 + 0 = n(n−1)/2`.

Therefore `T(n) = Θ(n²)` when `n` is large. For `n = 5`, the body executes `4+3+2+1+0 = 10` times. If also counting the condition `j < n`, the inner condition is checked `n(n+1)/2` times because each outer iteration includes one failing inner check. That changes **constants and lower-order terms**, not `Θ(n²)`.

### 5.2. Two Pointers Advancing Forward Together

~~~java
int left = 0;
int right = 0;
while (left < n && right < n) {
    if (shouldMoveLeft(left, right)) {
        left++;
    } else {
        right++;
    }
}
~~~

This is only **illustrative code**; `shouldMoveLeft` must be defined before running standalone. Suppose each call to it takes O(1), each iteration advances **at least one** pointer, and neither pointer decreases. Each pointer increases at most `n` times, so the loop runs at most `2n` iterations and total cost is O(n). This illustrates why **modeling pointer progress** is more informative than mechanically counting variables or loop keywords.

If `shouldMoveLeft` actually scans an O(n) sequence, total time can rise to O(n²). You must include the function call's cost inside the loop body.

### 5.3. Doubling Step Size

~~~java
for (long step = 1; step < n; step *= 2) {
    // O(1) work
}
~~~

For integers `n ≥ 1`, the number of body executions is `⌈log₂ n⌉` (0 when `n=1`). Using `long` for `step` prevents premature overflow when `n` is a large positive `int`. The result is `O(log n)`; if the body performs a positive constant amount of work each time, it is `Θ(log n)` as `n` grows.

## 6. Conditional Statements and Function Calls

Consider the structure:

~~~java
if (condition) {
    doA();
} else {
    doB();
}
~~~

Let `T_cond(n)`, `T_A(n)`, and `T_B(n)` denote the costs of the condition and branches respectively. On a specific input, only the chosen branch runs:

`T(x) = T_cond(x) + [condition(x) ? T_A(x) : T_B(x)] + O(1)`.

If seeking a **worst-case upper bound** by size, we can use:

`T_worst(n) ≤ T_cond,worst(n) + max(T_A,worst(n), T_B,worst(n)) + O(1)`.

This is a **safe upper bound**; it is not necessarily exact because the worst condition and the costliest branch might not occur on the same input.

For function calls, add the actual cost of the called function: a program making `n` calls to `f`, each taking `Θ(n)`, can take `Θ(n²)`, even though the outer loop body has only one call. Conversely, if `f`'s cost varies with parameter `i`, compute the sum `Σ_i T_f(i)` rather than unconditionally multiplying `n · T_f(n)`.

**Recursion** is commonly described via recurrence relations. For instance, an algorithm splitting into two equal-sized subproblems with a linear combine step:

`T(n) = 2 T(n/2) + Θ(n)`,

typically leads to `T(n)=Θ(n log n)` under appropriate size/base-case conditions. The key point in this lesson is that **every term in the recurrence must faithfully represent a piece of the cost**, rather than coming from counting lines of code.

## 7. Exact Operation Counts vs. O, Ω, and Θ Notation

These three common notations describe the **growth rate of a cost function**, not runtime directly in seconds:

- `f(n)=O(g(n))`: `f` is bounded **above** by a constant multiple of `g` from some sufficiently large size onward.
- `f(n)=Ω(g(n))`: `f` is bounded **below** by a positive constant multiple of `g` from some sufficiently large size onward.
- `f(n)=Θ(g(n))`: both the upper and lower bounds above exist, meaning identical growth order.

For example, pair counting executes the body `n(n−1)/2` times, so it lies in `O(n²)`, `Ω(n²)`, and `Θ(n²)` simultaneously. Writing only "`O(n²)`" is right as an upper bound yet does not convey all the information obtained.

When choosing a **primitive operation** to count, analysts often count the most frequently repeated operation in the dominant part, such as comparisons in search. If all other operations cost at most a fixed multiple of the primitive operation per iteration, the counted operations usually suffice to determine growth order. Still, this is an **argument that must be verified**, not a universal rule for every snippet—especially when operations act on long data, large allocations, or I/O.

## 8. Best, Worst, Average, and Amortized Cases

For the same input size `n`, an algorithm may perform different numbers of operations depending on the data.

**Example: linear search** for a key `target` in an `n`-element array:

- **Best case:** key is at the first position, needing 1 key comparison if `n > 0` → `Θ(1)`.
- **Worst case:** key is absent or at the last position, needing `n` comparisons → `Θ(n)`.
- **Average case:** requires specifying an input distribution. If the key is guaranteed to appear once and its position is uniformly distributed over `1..n`, the expected comparison count is `(1+2+...+n)/n = (n+1)/2` → `Θ(n)`. If there is a probability of absence or a nonuniform position distribution, the expected value changes.
- **Amortized:** evaluates the average cost **over a sequence of operations**, including rare expensive ones; not synonymous with probabilistic average. For example, appending to the end of an `ArrayList` is usually cheap, occasionally needing a larger array allocation and copy; appending at the end is analyzed as amortized O(1) across many appends, while an individual call can take O(n).

**Do not swap models:** "average" is an expectation under a stated distribution assumption; "amortized" is a guarantee over total cost across a sequence of operations without assuming random inputs.

## 9. Complete Java 17+ Example: Counting Operations Deliberately

The program below **measures two clearly defined operation types** in linear search: array element reads and key comparisons. It also counts index pairs `(i,j)` with `i < j`.

Save as `CostModelDemo.java`:

~~~java
public final class CostModelDemo {
    record SearchResult(int index, long comparisons, long reads) {}

    static SearchResult linearSearch(int[] data, int target) {
        long comparisons = 0;
        long reads = 0;

        for (int i = 0; i < data.length; i++) {
            int value = data[i];
            reads++;

            comparisons++;
            if (value == target) {
                return new SearchResult(i, comparisons, reads);
            }
        }
        return new SearchResult(-1, comparisons, reads);
    }

    static long countPairs(int n) {
        long pairs = 0;
        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                pairs++;
            }
        }
        return pairs;
    }

    public static void main(String[] args) {
        int[] data = {7, 2, 9, 2, 5};

        SearchResult found = linearSearch(data, 9);
        SearchResult absent = linearSearch(data, 4);

        System.out.printf(
                "Found: index=%d, comparisons=%d, reads=%d%n",
                found.index(), found.comparisons(), found.reads()
        );
        System.out.printf(
                "Missing: index=%d, comparisons=%d, reads=%d%n",
                absent.index(), absent.comparisons(), absent.reads()
        );
        System.out.println("Pairs: " + countPairs(data.length));
    }
}
~~~

Compile and run:

~~~bash
javac CostModelDemo.java
java CostModelDemo
~~~

Exact standard output:

~~~text
Found: index=2, comparisons=3, reads=3
Missing: index=-1, comparisons=5, reads=5
Pairs: 10
~~~

**Output explanation**

- Array `{7,2,9,2,5}` has 5 elements. Key `9` is encountered third at index 2 (0-based), so 3 elements are read and compared.
- Key `4` does not appear, so all 5 elements must be read and compared.
- There are `5·4/2 = 10` distinct index pairs satisfying `i < j`.
- The program **does not count** loop checks `i < data.length`, index increments, creating `SearchResult`, variable assignments, or counter increments. This is a choice defining the observed operations, **not CPU instruction counts**. Inserting counters into code also adds extra runtime operations.
- Linear search has **`O(n)` worst-case time** and `O(1)` auxiliary space; counting pairs with two loops has **`Θ(n²)` time** and `O(1)` auxiliary space. A `long` counter is safe for `countPairs(200_000)`: the result is `19_999_900_000`, exceeding `int` limits.

If you want to count **all loop condition checks**, add a separate counter and explicitly specify counting the final failing checks. On a completely missing linear search over `n` elements, `i < n` is evaluated `n+1` times, whereas `value == target` is evaluated only `n` times.

## 10. Data Scale and Operations on Large Numbers

In common problems, `O(n)` complexity implicitly treats primitive addition, comparison, and indexing as having constant cost. When data consists of numbers `B` bits long, **input size by element count** may be insufficient:

- Reading a `B`-bit or `D`-decimal-digit number requires processing that amount of data; inputting a huge number cannot be treated as O(1).
- Comparing two integers up to `B` bits costs O(B) in the worst case under a natural bit model; it may stop early if signs, lengths, or leading significant parts differ.
- Adding two `B`-bit numbers costs linear O(B) time in standard binary representation; multiplication has algorithms with different costs and cannot be assumed O(1).
- Two algorithms that "both perform `n` additions" do not have the same bit complexity if the bit lengths of their intermediate operands grow differently.

**In Java**, `int` and `long` have fixed width so primitive arithmetic is analyzed as O(1) at the word-RAM level. `BigInteger` stores arbitrary precision, so operand lengths must be considered; each method's cost also depends on its implementation algorithm. Do not confuse "no overflow" with "no growth in cost."

Similarly with text: accessing `s.charAt(i)` on a valid `String` is usually treated as O(1) per UTF-16 code unit; however, comparing two `L`-character strings with `equals` may examine many positions. UTF-16 code-unit count differs from code-point count or grapheme count; pick the right size parameter when a problem says "characters."

## 11. Time Cost and Space Cost Are Two Separate Functions

Aside from `T(n)`, we often analyze `S(n)`, memory usage as a function of `n`. You must state whether counting **total space** or **auxiliary space**, and whether input/output storage is included.

Examples:

| Algorithm / snippet | RAM time | Auxiliary space |
|---|---|---|
| Finding maximum of an existing array | Θ(n) | Θ(1) |
| Copying `n` elements into a new array | Θ(n) | Θ(n) |
| Counting all index pairs without storing results | Θ(n²) | Θ(1) |
| Building a list holding all index pairs | At least Θ(n²) | Θ(n²) to hold the pairs |
| Iterative binary search on a sorted array | O(log n) | Θ(1) |

**An allocation also has a cost.** In Java, `new int[n]` should not be counted as a unit O(1) assignment: space for `n` integers must be allocated and initialized. Recursion also uses the call stack; even if each frame holds only a few variables, depth `n` can require O(n) stack space and hit `StackOverflowError`.

For large files, bytes read/written or block transfers may matter more than additions. A single-pass algorithm often has an I/O advantage over multi-pass scanning, though buffer sizes and actual data formats must be examined.

## 12. From Theoretical Counting to Java Measurement

Operation counting explains **scalability**, whereas benchmarking shows **performance in a concrete environment**. For both measures to be meaningful:

1. Identify the exact metric: key comparisons, element accesses, copied data volume, I/O bytes, wall time, or peak memory. Do not lump them all together as "operation count."
2. Use inputs representing best, worst, and large scales; state `n`, data generation method, and value-domain constraints.
3. With the JVM, account for startup, warmup/JIT, GC, allocations, and clock resolution. `System.nanoTime()` measures relative elapsed time; a single measurement is usually insufficient for conclusions.
4. Prevent optimizations from eliminating the measured work; do not let input generation or output printing overwhelm the compared operation when targeting pure algorithmic cost.
5. For Java microbenchmarks, use a tool designed for that purpose such as JMH and publish the run setup. Measured nanoseconds do not automatically prove a `Θ(...)` expression.

A `Θ(n log n)` algorithm can run faster than a `Θ(n)` algorithm on small data due to constants and environment overhead. For very large `n`, the growth-rate difference becomes more important. Asymptotic notation does not replace performance testing when strict time and memory budgets exist.

## 13. Common Mistakes and Self-Check

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| "One line of code = one O(1) op" | One line can copy, compare strings, or allocate O(n) | Decompose operations and check data sizes |
| "Two nested loops = O(n²)" | Pointers might only advance O(n) times in total | Count actual body and condition executions |
| "Addition is always O(1)" | Arbitrary-precision integers grow in bit length | Specify primitive/word-RAM vs. bit model |
| "An `if` condition is always O(1)" | The condition may call an O(n) function | Include condition evaluation and short-circuiting cost |
| "Exact comparison count equals CPU time" | Counters ignore many instructions and the memory hierarchy | State the counted operation type and model |
| "Worst case, average case, and amortized are the same" | Three distinct cost aggregations based on different definitions | State the corresponding probability distribution or operation sequence |
| "`O(n)` always means good" | Constant factors, I/O, allocations, and memory limits can be huge | Analyze major constants and test empirically |
| "`O(n)` for a problem with `n` very long integers" | Operation cost depends on each number's bit length | Add parameter `B` or measure by total bit length |

**Checklist for analyzing a code snippet:**

1. Is size `n` measured in elements, bytes, bits, or a tuple (`V,E,Q,...`)?
2. Which inputs are valid, and do intermediate values fit the data types?
3. Are we using the RAM, comparison, bit, or I/O model; what is the concrete primitive operation?
4. How many times does each operation execute? Does the loop have a final failing check; do inner function calls scale with `n`?
5. Do we need an exact count, upper bound O, lower bound Ω, or tight bound Θ? Is it best, worst, average, or amortized?
6. Are auxiliary memory, allocations, stack, and I/O costs accounted for separately?
7. If measuring on the JVM, do the data and benchmark methodology support the intended conclusion?

**Conclusion:** Counting operations is meaningful only when you know **which operation is counted, on what kind of data, and under what cost assumptions**. A solid analysis provides a reasoned cost function or asymptotic bound while clearly recognizing the execution costs abstracted away by the model.
