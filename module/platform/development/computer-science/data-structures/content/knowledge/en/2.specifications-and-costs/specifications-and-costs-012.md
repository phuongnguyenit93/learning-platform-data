# Comparison Model, RAM Model, and Machine Word-Size Assumptions

When we say "sorting takes `O(n log n)`" or "hash table lookup averages `O(1)`," we are implicitly assuming which operations execute in constant time. Two algorithms processing the exact same data can have different complexities when the **computation model** or **data item size** changes. Therefore, before analyzing costs, we must specify **which units of work are being counted**.

This lesson belongs to the **Specifications and Costs** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, where we study arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; inspect invariants and operations; and analyze time and memory to choose appropriate structures. This topic lays the groundwork so complexity claims in subsequent lessons have exact meaning.

After this lesson, you will be able to:

- Explain what the comparison model lets an algorithm learn about keys and why comparison-based sorting has an `Ω(n log n)` lower bound.
- Distinguish the unit-cost RAM model from the **word-RAM** model with machine words of width `w` bits.
- Identify conditions under which array access, key comparison, arithmetic, and pointer operations count as `O(1)`.
- Recognize when counting sort, radix sort, or hash tables rely on operations outside the comparison model.
- State assumptions on `n`, `w`, key universe `U`, key length, and input data size before drawing performance conclusions.

## 1. Complexity claims must be paired with a model

Saying "the algorithm runs in `O(n)`" means the number of **computation steps under the chosen model** grows at most linearly in `n`, up to constant factors for large enough `n`. That statement alone leaves unanswered:

1. Is `n` the number of records, vertices, bits, or total input size?
2. Is a key comparison one machine instruction, or must it scan thousands of characters?
3. Does a memory cell hold one 64-bit word or an arbitrarily large integer?
4. May the algorithm use key values directly to index an array or compute a hash?
5. Is the analysis **worst-case**, **average-case over an input distribution**, **expected due to algorithmic randomness**, or **amortized** across operations?

For instance, scanning `n` 32-bit integers and scanning `n` strings of one million characters each are both "scanning `n` items." Yet if processing each item reads the whole key, total cost in the second case also depends on string length.

| Model | What do we typically count? | What is permitted? | Typical applications |
| --- | --- | --- | --- |
| **Comparison model** | Number of order queries between two keys | Comparing two keys by order relation; cannot inspect bits/digits directly to decide order | Comparison-based sorting, order-based searching |
| **Unit-cost RAM** | Number of elementary instructions | Addressable memory reads/writes; arithmetic, logic, and branches designated as elementary | Idealized description of sequential algorithms |
| **Word-RAM** | Operations on words of width `w` bits | Memory accesses and elementary word operations; numbers exceeding one word take multiple operations | Analyzing arrays, hash tables, trees, bit structures, and integer algorithms |

**Note:** The comparison model is typically a **restriction on what information** may be used, whereas RAM is an **execution model**. We can analyze a comparison algorithm on RAM by counting both key comparisons and memory accesses/data moves.

## 2. Comparison model: querying only relative order among keys

In comparison-based sorting, element ordering decisions rely on questions such as:

- "Is key `a` less than key `b`?"
- "Are the two keys equal?"
- "Does `a` come before or after `b` under the defined comparator?"

An algorithm may swap, copy, and store elements; the restriction is that it **cannot directly use a key's numeric representation** to deduce positions. For example, you cannot use an integer key `k` as a direct index into a counting array and still call it a pure comparison algorithm.

Analysis typically assumes each comparison costs constant time, or separates comparison count from per-comparison cost. A comparator must behave consistently; for keys with a total order, transitivity and consistency between equality and less-than underpin correct sorting. For special data like floating-point numbers containing `NaN`, define a valid ordering rule before use.

### 2.1. Decision tree of a sorting algorithm

Consider `n` elements with **pairwise distinct keys** and no prior ordering information. There are `n!` possible input orderings. Each comparison between two distinct keys yields two outcomes: less than or greater than. We represent decision sequences as a **binary tree**:

```text
                  compare a ? b
                    /        \
                 a < b      a > b
                 /            \
           next compare   next compare
               ...            ...
         leaf: identifies one input permutation
```

To always sort correctly, the algorithm must distinguish all `n!` possible input orderings; each leaf of the decision tree corresponds to at least one distinguishable outcome. A binary tree of height `h` has at most `2^h` leaves, so:

```text
2^h >= n!
h   >= log₂(n!)
log₂(n!) = Θ(n log n)

Hence: at least Ω(n log n) comparisons in the worst case.
```

Because algorithms like **merge sort** use `O(n log n)` comparisons in the worst case, upper and lower bounds match: general comparison sorting has **`Θ(n log n)` worst-case comparison complexity for optimal algorithms in this model**.

Intuition for `log₂(n!) = Θ(n log n)`: in the product `1 × 2 × ... × n`, roughly half the factors are at least `n/2`. Thus the logarithm of the product grows at order `n log n`; meanwhile `n! <= n^n` gives the matching upper order.

### 2.2. Where does this bound apply?

The `Ω(n log n)` bound applies to **sorting all permutations of `n` distinct keys using only order comparisons**. It does **not** claim:

- Every sorting algorithm must take `Ω(n log n)`: counting sort and radix sort exploit integer domains or digits of keys.
- Every input must take `Ω(n log n)`: adaptive algorithms can handle special input classes, such as already sorted sequences, faster.
- Comparison count equals actual runtime: if keys are long strings, one comparison may inspect many characters; memory accesses also incur cost.
- Counting comparisons suffices for memory analysis: merge sort, heap sort, and other methods differ in auxiliary space needs.

**Searching** illustrates this as well. Linear search in an unsorted sequence can need `Θ(n)` comparisons in the worst case; binary search on a **sorted array with `O(1)` indexed access** needs `Θ(log n)` comparisons. Yet initial sorting cost is excluded from one search, and array random-access cost cannot be transferred directly to a linked list.

## 3. RAM model: counting elementary instructions on random-access memory

**RAM** stands for *Random Access Machine*. It is an idealized sequential computer: memory cells have addresses, and the processor executes elementary instructions sequentially, reading or writing any cell once its address is known.

In the common unit-cost RAM model, each of the following counts as `O(1)` when operands lie within the model's permitted range:

- Reading or writing a memory cell at a computed address.
- Assigning a value to a register or variable.
- Comparing two values of supported primitive types.
- Addition, subtraction, and arithmetic operations **defined as elementary in the chosen RAM variant**.
- Logical operations, branching, and counter updates.

There is no single universal RAM instruction set across all literature: for example, treating multiplication, division, or bit shifts as `O(1)` must be stated explicitly if bounds depend on them. The RAM model also omits caches, disk I/O, thread contention, and non-uniform memory latency.

### 3.1. Counting RAM instructions in a loop

Suppose array `A` holds `n` integers, each fitting in one machine word:

```text
sum = 0
for i = 0 to n - 1:
    sum = sum + A[i]
return sum
```

Each iteration runs a bounded number of instructions: loop check, address calculation, reading `A[i]`, addition, assignment, and incrementing `i`. If those operations have constant model cost, total time is **`Θ(n)`**. Given the input array already exists, auxiliary space for `sum` and `i` is **`O(1)` machine words**.

Two key assumptions are at work:

1. The address of `A[i]` can be computed and accessed directly in `O(1)`; this holds for indexed arrays in RAM, not for walking `i` nodes in a linked list.
2. Adding into `sum` takes constant time **as long as the running sum stays within the allowed fixed number of machine words**. If exact sums outgrow one word and require arbitrary-precision integers, multi-word arithmetic costs must be added.

### 3.2. Unit-cost RAM can be overly powerful without number bounds

An idealized RAM allowing a single cell to hold arbitrarily huge integers and still add, multiply, or access them in one step hides millions of bit operations behind "`O(1)`."

Two standard ways to tighten the model:

- **Log-cost RAM:** operation cost depends on bit length of operands; exact rules vary by operation.
- **Word-RAM:** each cell/register holds a single word of width `w` bits; only elementary operations on a constant number of machine words count as `O(1)`.

In modern data structures analysis, word-RAM aligns better with real hardware intuition, though it remains a simplified model.

## 4. Word-RAM and machine word-size assumptions `w`

A **machine word** is a `w`-bit block read, written, or processed by one elementary model instruction. Unsigned integers span `0` to `2^w - 1` using all `w` bits; signed integers have ranges determined by representation convention.

In asymptotic analysis, `w` is a **parameter**, not permanently fixed at 32 or 64. Real CPUs commonly use 32- or 64-bit words, whereas theoretical analysis specifies how `w` relates to input size as `n` grows without bound.

### 4.1. Memory addresses need enough bits

If an algorithm must directly address `M` distinct memory cells using a single word, there must be enough address codes:

```text
2^w >= M
or w >= ⌈log₂ M⌉.
```

If an algorithm uses at least `n` distinct addressable cells, we typically require **`w = Ω(log n)`**. A common assumption is `w = Θ(log n)`, appropriate when studying inputs polynomial in `n` where pointers fit in one word and manipulated keys/addresses fit in that bit width. Not every problem permits `w = Θ(log n)`: keys may be far wider and span multiple words.

**Example:** distinguishing one million addresses requires at least `⌈log₂(1,000,000)⌉ = 20` bits. A 64-bit word easily covers those addresses, yet that does not magically shrink a thousand-bit record into "one word" of data.

### 4.2. Keys wider than one word lose primitive cost

Suppose an integer needs `B` bits and a word has `w` bits. Simply storing or reading its representation requires **`Θ(⌈B/w⌉)` machine words** under standard layouts. Adding two `B`-bit numbers with carry propagation across words costs `O(⌈B/w⌉)`. Multiplication, division, or comparison costs depend on the algorithm and input traits; never assume every big-integer operation takes one step.

Similarly:

- Comparing two integer keys fitting in one word: `O(1)` in word-RAM, assuming word comparison is primitive.
- Lexicographically comparing two strings up to `L` characters: can inspect `Θ(L)` characters in the worst case under character-by-character comparison; cannot automatically be replaced with `O(1)`.
- Multi-field records can have **short sort keys**: key comparison cost and full-record copying cost are two separate expenses.
- Allocating or copying `k` words generally takes `Ω(k)` operations when all `k` words must actually be initialized or moved; calling a library `copy` does not erase that work.

### 4.3. Key range and arithmetic operations

Suppose keys are integers in `{0, 1, ..., U-1}`:

- Fitting each key in **one word** requires `w >= ⌈log₂ U⌉` for `U >= 2`.
- Using keys as indices into a size-`U` array requires sufficient memory and valid addressing rules.
- If integers can exceed `w` bits, specify multi-word operations or overflow checks.
- Multiplication, bit shifts, or `w`-bit operations count as `O(1)` only if included in the assumed elementary instruction set; over-width shifts or multi-word products must be accounted for consistently.

**Do not equate `U` with `n`:** `n` is the current element count, whereas `U` is the key universe size. A dataset of 1,000 elements can use 64-bit keys—a vast potential universe—making a `U`-slot counting array infeasible despite small `n`.

### 4.4. Memory in machine words vs. bytes

A structure using `O(n)` machine words uses about `O(nw)` bits at the model level, with constant factors depending on encoding and pointers. If `w` is fixed on a concrete architecture, bytes still scale linearly in `n`, yet `w` must not be dropped when treated as a parameter growing with `n`.

For instance, an array of one million 64-bit integers uses **8,000,000 bytes** (roughly 7.63 MiB) just for values. A linked list needs link storage on top, and real applications incur allocator metadata, alignment padding, or reserved capacity.

## 5. Why integer algorithms can beat the comparison lower bound

Consider sorting `n` integer keys ascending. The comparison model observes only order between key pairs, whereas word-RAM can extract digits, do arithmetic, and index arrays by keys or digits.

### 5.1. Counting sort: exploiting a small key universe

When all keys lie in `0..U-1`, counting sort tallies frequencies of each value and builds the sorted output:

```text
Input: [3, 0, 3, 1, 2], U = 4
Count:
  value: 0  1  2  3
  count: 1  1  1  2
Output: [0, 1, 2, 3, 3]
```

With a sufficiently large counting array and single-word counter updates, time is **`O(n + U)`**, and typical auxiliary space is **`O(n + U)`** for a stable variant outputting a new array, or **`O(U)`** for a variant emitting only sorted keys without satellite records. If `U = O(n)`, time is `O(n)`.

There is no contradiction with the `Ω(n log n)` comparison lower bound: counting sort **uses key values directly as array indices**, which the comparison model forbids. When `U` is huge, counting-array memory and initialization time can make it worse than comparison sorting.

### 5.2. Radix sort: exploiting key digits

Radix sort breaks keys into `d` digits in base `b`, sorting digit by digit with a stable sort such as counting sort (in the LSD variant). When each pass costs `O(n+b)`, total time is:

```text
T(n, b, d) = O(d(n + b)).

For w-bit keys, choosing r-bit digits:
  b = 2^r
  d = ⌈w/r⌉
T = O(⌈w/r⌉ (n + 2^r)).
```

For example, with 32-bit keys and 8-bit digits, `d = 4` passes and `b = 256` digit values. The formula favors cases where pass count and digit table size remain modest. Under word-RAM with `w = Θ(log n)` and picking `b = Θ(n)` appropriately, pass count can be constant, achieving `O(n)` time on single-word integer keys and `O(n)` auxiliary space.

Conditions on `w`, key representation, digit extraction, and auxiliary memory are essential. Never misread the formula as "radix sort is always linear for integers of arbitrary length."

### 5.3. Comparing three options

| Algorithm | Action determining order | Typical time | Notable conditions |
| --- | --- | --- | --- |
| Merge sort | Compare two keys | `O(n log n)` comparisons worst case | Requires consistent comparator; if key comparison costs `C`, comparison time can become `O(Cn log n)` |
| Counting sort | Use key value as count index | `O(n+U)` | Small finite integer universe, `Θ(U)` memory for counts |
| Radix sort | Inspect key digits across passes | `O(d(n+b))` | Must specify digit count `d`, base `b`, and per-pass stable sort |

These bounds reflect the stated operations and assumptions; the same algorithm can exhibit different costs under altered key representations or machine models.

## 6. Impact on data structures analysis

Familiar claims for arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs are typically presented under word-RAM with single-word pointers/indices and primitive keys, plus structure-specific assumptions.

| Structure / operation | Commonly stated cost | Assumptions to verify |
| --- | --- | --- |
| Array: `A[i]` | `O(1)` | Computing and accessing address takes constant word operations; `i` valid and address does not overflow |
| Linked list: find `i`-th node | `O(i)` | Following each link takes `O(1)`; no direct-access index |
| Dynamic-array stack: `push` | `O(1)` **amortized** | Array grows under an appropriate policy; a single reallocation can cost `O(n)` |
| Circular-array queue: `enqueue/dequeue` | `O(1)`, often amortized if resizable | Head/tail indices and modulo or wrap logic take constant word ops |
| Hash-table Map/Set: search/insert/delete | Typically `O(1)` **expected or average** | Hash function cost is suitable; hash distribution and load factor controlled; heavy collisions can cost `O(n)` |
| Balanced-tree Map/Set | `O(log n)` comparisons | Tree maintains balance; pointer updates `O(1)`; keys comparable at assumed cost |
| Binary-heap Priority queue: insert/extract min | `O(log n)` comparisons and swaps | Heap invariant preserved; array access and priority comparison constant |
| Adjacency-list graph: full traversal | `O(V+E)` | Neighbor lists iterate sequentially; each vertex/edge represents a suitably sized unit |
| Adjacency-matrix graph: edge check | `O(1)` | Direct `V × V` matrix; cell address computed in constant time; `Θ(V²)` memory cells |

**Example with string keys:** a balanced search tree has `O(log n)` height, so search performs `O(log n)` key comparisons. If lexicographic comparison has `O(L)` worst-case cost for strings up to `L` characters, search time under character-by-character comparison can be **`O(L log n)`**. Calling time `O(log n)` without specifying what is counted hides string-processing cost.

**Example with hash tables:** if keys are strings of length `L`, computing a hash from scratch typically takes `Θ(L)` characters (in standard designs). Even when bucket probes are constant expected, total lookup still incurs hashing and key comparison costs; caching precomputed hashes can alter that cost breakdown.

**Example with graphs:** an adjacency matrix checks whether an edge exists between two vertices in `O(1)`, yet consumes `Θ(V²)` cells. When `E` is far smaller than `V²`, adjacency lists save significant memory. This comparison uses `V` and `E` for vertex and edge counts; if edge weights are arbitrary-precision integers, add weight storage and processing costs.

## 7. Writing an unambiguous cost claim

When specifying or evaluating a data structure, clearly record:

1. **Input sizes:** e.g., `n` elements, `V` vertices, `E` edges, `L` characters/key, `U` universe size.
2. **Model:** comparison model, unit-cost RAM, or word-RAM; which operations count as one step.
3. **Word width `w`:** do keys and addresses fit in one word; if not, what are multi-word representation and costs?
4. **Guarantee type:** worst-case, expected, average-case, or amortized; if expected, over what randomness; if average, under what distribution?
5. **Time and memory costs:** auxiliary or total memory, measured in words, bits, or bytes; whether input storage is included.

Rather than writing "hash table lookup is `O(1)`," a more informative claim is:

> Given `n` keys fitting in a machine word, an `O(1)`-cost hash function, and appropriate collision resolution and load-factor control, lookup achieves `O(1)` expected time in the word-RAM model. Under adversarial collisions, cost can grow to `O(n)`, depending on implementation.

Rather than "sorting cannot beat `n log n`," write:

> Given `n` pairwise distinct keys where an algorithm can only query relative order via pairwise comparisons, every valid comparison sort on all permutations requires `Ω(n log n)` comparisons in the worst case.

### 7.1. Common incomplete claims and fixes

| Incomplete statement | Required qualification |
| --- | --- |
| "An arithmetic operation is always `O(1)`." | Only when operands fit in a constant number of words and the op is elementary; big integers depend on bit count. |
| "`n` elements means input length is `n`." | Each element can span `L` bits/characters; total input can scale as `nL`. |
| "Sorting is `Ω(n log n)` in all cases." | That is the comparison-model lower bound for general inputs; it does not rule out counting/radix sort. |
| "Binary search on a linked list takes `O(log n)` time." | `O(log n)` comparisons do not yield `O(log n)` time if finding the middle node walks links. |
| "Hash tables are always `O(1)`." | State expected/average, hashing cost, and worst-case collision behavior. |
| "`O(n)` machine words means `O(n)` bits." | When `w` varies, `n` words correspond to `Θ(nw)` bits in standard layouts. |
| "A 64-bit machine executes every operation in one step." | True only for a subset of ops on small-enough operands; multi-word numbers/keys cost more. |

## 8. Applied exercises

**Exercise 1 — Lower bound.** Given `n` records with distinct keys, you may only call `compare(a,b)` to determine order. Why can't you guarantee sorting every input in `O(n)` comparisons? If each comparison takes `Θ(L)` in the worst case, which variable must be added when estimating time?

**Exercise 2 — Addresses and machine words.** A program must directly address roughly `2²⁴` memory cells. What is the minimum word width in bits to encode every address? If each key needs `256` bits and words are `64` bits wide, how many words at minimum are needed to store a key?

**Exercise 3 — Choosing a sorting algorithm.** You have `n = 100,000` integers in `0..999`. Compare applicability and complexity of merge sort vs. counting sort. If the range becomes `0..2⁶⁴-1`, what changes?

**Exercise 4 — Searching string keys.** A balanced tree stores `n` keys; each string comparison up to length `L` can take `O(L)` steps. State an upper bound in `n` and `L` for a single search under character-by-character comparison. Why aren't comparison count and runtime identical?

**Exercise 5 — Checking assumptions.** What is missing from the analysis: "`sum` adds `n` arbitrary-length integers sequentially, each addition is `O(1)` so total is `O(n)`"? Name a model where this counting must be revised.

<details>
<summary>Answer hints</summary>

1. For `n` distinct keys there are `n!` possible orderings; the algorithm's binary decision tree needs at least `n!` leaves, yielding height `Ω(log(n!)) = Ω(n log n)`. Key length `L` must be stated; a single comparison is not necessarily constant-time.
2. At least `24` bits are needed for addresses `0..2²⁴-1`. Each 256-bit key needs at least `⌈256/64⌉ = 4` words to store all bits.
3. Merge sort takes `O(n log n)` comparisons. Counting sort takes `O(n+1000) = O(n)` time if array indexing and counter updates are constant cost, with a size-1000 counting array. A universe of `2⁶⁴` values makes a direct counting array infeasible in practice; counting sort's practicality changes even though keys still fit in 64-bit words.
4. There are `O(log n)` comparisons, giving an `O(L log n)` worst-case time upper bound under the described implementation. Each comparison may scan many characters.
5. With exact addition on arbitrary-length integers, intermediate sums can span multiple words. In word-RAM, adding two `B`-bit integers via carry propagation typically takes `O(⌈B/w⌉)` operations; big-integer addition cannot all be counted as one step.

</details>

## 9. Key takeaways

**Complexity has meaning only after stating the model and cost unit.** The comparison model restricts information to key order, yielding the `Ω(n log n)` lower bound for general comparison sorting. RAM counts elementary instructions and addressable memory accesses; word-RAM adds a `w`-bit word bound, clarifying when operations are `O(1)` versus multi-word.

When choosing arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graph representations, always ask: **which operations are counted, how long are keys, do addresses fit in one word, and under which guarantee type do time and memory bounds hold?** Those assumptions are part of the cost specification, not optional footnotes.
