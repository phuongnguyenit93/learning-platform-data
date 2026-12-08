# Optimal Merge Pattern and Huffman Coding

## Learning Objectives

Two seemingly different problems — **merging multiple files with minimum total cost** and **assigning binary codes with minimum average code length** — share the exact same greedy structure: **take the two smallest weights, merge them, and push the combined weight back into the priority queue**.

After this lesson, you can:

1. Model the **optimal merge pattern** with non-negative weights where each merge's cost equals the sum of the two weights.
2. Use a **min-heap / priority queue** to build a merge plan with minimum total cost, and analyze its time and space complexity.
3. Construct a **Huffman tree** from symbol frequencies to obtain a **prefix-free** code (no codeword is a prefix of another).
4. Prove the greedy choice using **the two lightest leaves at maximum depth**, an exchange argument, and optimal substructure.
5. Recognize two equivalent formulas: **sum of internal merge node weights** and **sum of leaf weight × depth**.
6. Implement Java 17+ code for optimal merging, Huffman code generation, encoding/decoding, and edge-case testing.
7. Distinguish **mathematical-model optimality** from practical constraints such as codebook metadata, alphabet size, I/O costs, multi-way merging, and ordering requirements.

## 1. The Optimal Merge Problem: Exact Model

Given `n` files or data blocks with sizes:

\[
w_1,w_2,\ldots,w_n,\qquad w_i\ge0.
\]

At each step, we may pick **any two** currently available blocks of sizes `x` and `y` and merge them into a new block of size `x+y`. The cost of that merge is **exactly `x+y`**. The two old blocks are replaced by the new block, and the process repeats until one single block remains.

**Objective:** choose a merge order such that the **total cost across all merges is minimized**.

Given `n≥1` initial blocks, exactly `n-1` binary merges are needed. For `n=0` or `n=1`, nothing needs merging and merge cost is **0**.

Example with four files of sizes:

```text
A=4, B=6, C=8, D=12
```

A good plan:

```text
Step 1:  4 + 6 = 10      Cost 10
Step 2:  8 +10 = 18      Cost 18
Step 3: 12 +18 = 30      Cost 30

Total cost = 10 + 18 + 30 = 58
```

A worse plan:

```text
Step 1: 12 + 8 = 20      Cost 20
Step 2: 20 + 6 = 26      Cost 26
Step 3: 26 + 4 = 30      Cost 30

Total cost = 20 + 26 + 30 = 76
```

Both plans produce a final block of size 30. Yet the **total volume of data passing through the merges** differs. In the second plan, large blocks get merged repeatedly, inflating cost.

**Essence of the problem:** we do not only care about the final size; we must minimize the **sum of sizes of all intermediate results**.

### 1.1. Assumptions Defining This Problem

The "two smallest first" greedy strategy is proved optimal when:

- Each merge combines **exactly two** blocks.
- **Any pair** of remaining blocks can be picked; there is no constraint requiring adjacent blocks.
- The new block's size equals the **sum** of the two old blocks' sizes.
- Each merge's cost equals the **sum** of those two sizes, with no extra costs depending on order, disk, machine, latency, or invocation count.
- All weights are **non-negative**, with no resource limit restricting pair selection.

If a system allows merging only **adjacent blocks in a fixed sequence**, merges **three or more blocks at once**, or has costs differing from `x+y`, the problem must be re-examined. Never reuse the same proof to claim optimality for every data-merging system.

## 2. Greedy Choice: Always Merge the Two Smallest

Rule:

> At each step, take the **two blocks with the smallest current weights**, merge them, add the new block's weight to the total cost, and put the new block back into the remaining set.

On `[4,6,8,12]`, the first two smallest are `4` and `6`, forming 10. The current set becomes `[8,10,12]`; next two smallest are `8` and `10`, forming 18; finally merge `12` and `18`, forming 30. Total 58.

**Important detail:** after each merge, put the **new weight** back into the set and **re-find the two smallest**. Simply sorting the original data once and merging consecutive pairs in the initial order is wrong. A newly created weight may still be smaller than some remaining original blocks and must continue competing in comparisons.

### 2.1. Why Is a Min-Heap the Right Structure?

We repeatedly perform three operations:

1. Extract the smallest weight.
2. Extract the next smallest weight.
3. Insert the newly formed sum weight.

A **min-heap** supports extract-min and insert in `O(log n)` time, with `O(1)` top peek. In Java, `PriorityQueue<Long>` with natural ordering is a min-heap.

Pseudocode:

```text
OPTIMAL_MERGE(weights):
    require: every weight is nonnegative
    heap <- min-heap containing all weights
    total <- 0

    while heap.size() > 1:
        x <- heap.removeMin()
        y <- heap.removeMin()
        merged <- x + y
        total <- total + merged
        heap.insert(merged)

    return total
```

**Loop invariant after each iteration:**

- The heap holds exactly the blocks **not yet merged further**, without spurious additions or removals.
- `total` equals the sum of costs of all merges performed so far.
- Each step reduces the count of available blocks by exactly 1.

When the heap has one element left, all blocks have been merged into one; `total` is the plan's total cost. **Optimality** of always picking the two smallest will be proved separately in Section 7.

### 2.2. Complexity

For `n` blocks:

- Inserting each weight into `PriorityQueue`: at most `O(n log(n+1))`; with a linear-time heapify from an array, building the heap can take `O(n)`.
- There are `n-1` merges; each does two extract-mins and one insert, at most `O(log(n+1))`.
- **Total time:** `O(n log(n+1))`.
- **Auxiliary space:** `O(n)` for the queue.
- For `n=0` or `n=1`, the merge loop does not run and returns 0.

Numbers can grow very large. Using `int` for sizes and total cost risks overflow; Java should use `long` and consider `Math.addExact` to detect sums exceeding `long` range.

## 3. Merge Tree: A Model Revealing Optimal Structure

Every binary merge plan can be drawn as a **full binary tree**:

- **Leaves** represent original blocks.
- **Internal nodes** represent a merge of two child blocks.
- **Weight of an internal node** equals the sum of weights of the leaves beneath it.
- The **root** represents the block containing all merged data.

For `[4,6,8,12]`, the greedy plan looks like:

```text
                 (30)
                /    \
             D:12    (18)
                    /    \
                  C:8    (10)
                        /    \
                      A:4    B:6
```

Internal node costs are `10`, `18`, and `30`, totaling **58**.

Observe each original block:

- A of size 4 is counted in 3 ancestor merge nodes: 10, 18, 30.
- B of size 6 is also counted 3 times.
- C of size 8 is counted 2 times.
- D of size 12 is counted 1 time.

Sum across leaves:

\[
4\cdot3+6\cdot3+8\cdot2+12\cdot1
=12+18+16+12
=58.
\]

**Fundamental identity**:

\[
\boxed{\text{Total merge cost}
 =\sum_{\text{internal node }v}weight(v)
 =\sum_{\text{leaf }i}w_i\cdot depth(i)}
\]

where `depth(i)` is the number of edges from the root to leaf i, which is also how many merges block i participates in.

The identity holds because each leaf i contributes `w_i` to the weight of **every ancestor internal node**, totaling exactly `depth(i)` times. Changing summation order from "by internal node" to "by leaf" makes both sides equal.

This suggests the greedy intuition: **large weights should sit at small depth, while small weights can afford greater depth**. It is not guaranteed that the single largest weight always sits at the uniquely shallowest depth (due to tree-shape constraints), yet placing the two smallest as deep siblings is a provably safe structure.

## 4. Huffman Coding: Also a Weighted Tree Selection Problem

In data compression, each symbol has a **frequency** or probability of occurrence. A **variable-length binary code** assigns each symbol a bitstring (e.g., `0`, `1100`, `111`).

If codes are assigned carelessly, concatenating codewords in a bitstream may **fail to decode uniquely**.

Example codebook:

```text
A -> 0
B -> 01
```

Bits `01` leave a decoder ambiguous when reading left to right, because `0` is already a complete code for A while also being a prefix of B's code. For instantaneous decoding, we use a **prefix-free code**:

> No symbol's codeword is a prefix of any other symbol's codeword.

Huffman coding builds a **binary prefix-free code with minimum weighted total length** in the binary code-tree model, given symbol frequencies.

### 4.1. Code Tree

In a binary Huffman tree:

- Every **leaf** is labeled with a symbol.
- Every **internal node** has two branches.
- Assign `0` to the left edge and `1` to the right edge.
- A symbol's codeword is the sequence of bits on the path from root to that leaf.

Because symbols reside only at **leaves**, the path to one leaf can never be a prefix of the path to another leaf. Hence the resulting code is always prefix-free.

Let `f_i` be the frequency of symbol i and `l_i` be its codeword length. If a file contains `f_i` occurrences of symbol i, total **payload** bits are:

\[
B=\sum_i f_i\,l_i.
\]

Huffman minimizes this quantity; it does **not** automatically optimize other transmission/storage overheads like the codebook table, file header, trailing bit padding, checksums, or multi-symbol compression.

### 4.2. Why Merge the Two Smallest Frequencies?

Initially, every positive-frequency symbol is a leaf node. Using a min-heap, repeat:

1. Extract the two nodes with the smallest frequencies/weights.
2. Create a parent node whose weight is the **sum** of the two child weights.
3. Attach one node as left child and the other as right child.
4. Insert the parent node back into the heap.
5. When one node remains, it is the Huffman tree root.

This is **the exact same optimal merge structure**. The difference lies in the required output: optimal merge only needs total cost or merge sequence; Huffman keeps the **tree and bit paths** to construct the codebook.

## 5. Classic Six-Symbol Huffman Example

Given frequencies:

| Symbol | a | b | c | d | e | f | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frequency | 5 | 9 | 12 | 13 | 16 | 45 | 100 |

Using a min-heap:

| Step | Two smallest weights | New node | Weights left in heap (sorted) |
| ---: | --- | ---: | --- |
| Initial | — | — | `[5,9,12,13,16,45]` |
| 1 | `5+9` | `14` | `[12,13,14,16,45]` |
| 2 | `12+13` | `25` | `[14,16,25,45]` |
| 3 | `14+16` | `30` | `[25,30,45]` |
| 4 | `25+30` | `55` | `[45,55]` |
| 5 | `45+55` | `100` | `[100]` |

Total merge cost:

\[
14+25+30+55+100=\boxed{224}.
\]

Following the convention left child gets bit `0`, right child gets bit `1` in the extraction order of the two smallest elements, we get the tree:

```text
                      (100)
                     /     \
                 0 /         \ 1
                 f:45        (55)
                            /    \
                          0/      \1
                         (25)     (30)
                        /   \     /   \
                      0/    1\   0/   1\
                    c:12  d:13  (14)  e:16
                               /    \
                             0/      \1
                            a:5      b:9
```

Corresponding codebook:

| Symbol | Frequency | Huffman code | Length | Bit contribution |
| --- | ---: | --- | ---: | ---: |
| a | 5 | `1100` | 4 | 20 |
| b | 9 | `1101` | 4 | 36 |
| c | 12 | `100` | 3 | 36 |
| d | 13 | `101` | 3 | 39 |
| e | 16 | `111` | 3 | 48 |
| f | 45 | `0` | 1 | 45 |
| **Total** | **100** | — | — | **224** |

Verifying by formula:

\[
B=5\cdot4+9\cdot4+12\cdot3+13\cdot3+
16\cdot3+45\cdot1=\boxed{224}.
\]

**Key result:** total merge cost `224` **equals** total weighted bits `224` because both use the **same binary tree** and the same objective function `sum weight×depth`.

Assigning a **fixed 3-bit binary code** to each of the 6 symbols would require `100×3=300` bits for a 100-symbol payload. Huffman uses 224 bits, saving 76 bits, or about `25.33%` of the 300-bit payload.

**Warning on compression comparisons:** this counts only the symbol payload bits. A real file also carries information telling the decoder the tree/codebook (unless pre-agreed), plus possibly length info, padding bytes, and container format overhead. On short files, final size can exceed payload size.

### 5.1. Encoding Example

Using the codebook above:

```text
"face"
f -> 0
a -> 1100
c -> 100
e -> 111

Concatenated bits: 0 1100 100 111
Result:            01100100111
```

Decode by walking the tree from the root:

- Read `0`, reach leaf f → emit `f`, return to root.
- Read `1100`, reach leaf a → emit `a`.
- Read `100`, reach leaf c → emit `c`.
- Read `111`, reach leaf e → emit `e`.

We recover `"face"` without delimiters between codewords because the code is **prefix-free**.

### 5.2. Huffman Codes Need Not Be Unique

If multiple nodes tie in weight, the order in which tied nodes are extracted or attached left/right can differ. Even without ties, swapping 0 and 1 labels on some nodes produces another codebook of identical lengths. Therefore:

- **Optimal weighted length stays identical** while concrete bitstrings differ.
- For exact reproducible output in tests, specify **tie-breaking rules** and left/right orientation.
- The demo program's Huffman builder compares by: ascending weight, ascending smallest symbol in subtree, then node creation order. This is a deterministic rule, not the only valid rule.
- Real compression formats often use **canonical Huffman** to encode the codebook more compactly from code lengths alone; that is a separate representation step that preserves code-length optimality.

If a problem asks only for **optimal total bits** rather than exact bitstrings, do not mark a different codebook wrong merely for flipping 0/1 branches, as long as it is prefix-free and achieves the same optimal cost.

## 6. Deep Connection Between Optimal Merge and Huffman

This is the theoretical core of the lesson.

In file merging, each leaf holds a block of size `w_i`. Every time that block participates in an ancestor merge, the full `w_i` is added to the cost once.

In Huffman coding, each leaf holds a symbol of frequency `f_i`. Every edge from root to leaf adds one bit to the codeword length, and that bit appears `f_i` times in the payload. Thus each level of depth contributes `f_i` bits.

For the **same tree**:

\[
\begin{aligned}
\operatorname{mergeCost}(T)
 &= \sum_{v\text{ internal node}}weight(v)\\
 &= \sum_{i\text{ leaf}}w_i\,depth_T(i)\\
 &= \operatorname{weightedPathLength}(T).
\end{aligned}
\]

Setting `w_i=f_i` gives the exact Huffman bit cost.

Thus optimizing a **merge plan** and optimizing a **prefix-free code tree** for the same positive weights are **the exact same full-binary-tree optimization problem** (aside from the single-symbol convention discussed in Section 9.4).

**Algorithmic thinking takeaway:** the same mathematical model can appear in distinct contexts like data merging, information compression, and trees. Recognizing the objective function and optimal substructure lets you reuse the proof, not just source code.

## 7. Proving Greedy Merging of the Two Smallest Is Optimal

A plausible-sounding strategy is **not enough** for greedy correctness. We must prove the **greedy-choice property** and **optimal substructure**.

Assume at least two **positive** weights `w_1,\ldots,w_n`. The proof for non-negative blocks handles zero weights analogously; in Huffman coding, zero-frequency symbols are typically omitted since they never appear in the data to encode.

### 7.1. Greedy-Choice Lemma

**Lemma:** there exists an optimal tree in which **two leaves with the smallest weights** are **siblings** at maximum depth.

**Exchange argument:**

1. Take any optimal full binary tree. Pick a leaf at maximum depth. Because the tree is full, this leaf's sibling must also be a **leaf** at the same depth: if the sibling were an internal node, it would have deeper descendants, contradicting that the first leaf is deepest.
2. Call two deepest sibling leaves `x` and `y`. Let the two smallest weights be `a≤b`.
3. Swap leaf labels/weights so `a` and `b` occupy positions `x` and `y`. Since `depth(x)` and `depth(y)` are maximal, placing smaller weights at greater depth **cannot increase** `sum_i w_i depth(i)`. This can be carried out via pairwise swaps between leaves of matching weights and depths.
4. We obtain a still-optimal tree where the two smallest weights sit as a pair of deepest sibling leaves.

Since an optimal tree exists with the two smallest as siblings, we can **merge the two smallest right away** without eliminating all optimal solutions.

### 7.2. Optimal Substructure

Suppose the two smallest weights `a` and `b` are sibling leaves in an optimal tree. Contract these two leaves and their parent into **one new leaf** of weight `a+b`. The remaining tree is a merge tree on the weight set:

\[
W'=(W\setminus\{a,b\})\cup\{a+b\}.
\]

Comparing the two costs:

\[
\operatorname{cost}(T)=
(a+b)+\operatorname{cost}(T'),
\]

because splitting leaf `a+b` into leaves `a`, `b` increases the weighted path length by exactly `a+b`.

If `T'` were not optimal for `W'`, we could replace it with a better tree, then split leaf `a+b` to construct a better tree for the original problem. That contradicts the optimality of `T`. Hence `T'` is also optimal.

### 7.3. Induction and Conclusion

- With one block, merge cost is 0.
- With at least two blocks, an optimal plan exists that merges the two smallest first.
- After merging, the remaining problem has the exact same form with one fewer block.
- Applying the argument repeatedly, at **every step** we can pick the two smallest while preserving an optimal solution.

Therefore, using a min-heap to **repeatedly merge the two smallest weights is optimal** for the stated binary merge model. The same proof applies to Huffman prefix-free code length.

### 7.4. What the Proof Does Not Claim

The proof above does **not** assert:

- The two smallest weights must be siblings in **every** optimal tree (multiple optimal trees may exist).
- The assignment of 0/1 bits or ordering among tied-weight symbols is unique.
- Greedy works when two merged elements are required to be adjacent in the original list.
- Greedy remains optimal if each merge's cost no longer equals the sum of weights.
- Huffman beats **every possible data compression method**; it is optimal within the class of binary prefix-free codes under the specified objective.

A greedy proof always goes hand in hand with the **problem's assumptions**; one cannot merely say "greedy works because smallest is best."

## 8. Java 17+ — Optimal Merge and Huffman Builder in One Program

The complete file below is named **`OptimalMergeHuffmanDemo.java`** and runs on **JDK 17 or newer**. It:

1. Computes optimal merge cost using `PriorityQueue<Long>`.
2. Builds a Huffman tree from symbols and frequencies with deterministic tie-breaking.
3. Records the sequence of merge steps.
4. Traverses the tree to extract each symbol's code.
5. Computes total weighted bits and verifies it matches total merge cost.
6. Encodes and decodes a message using the codebook.
7. Rejects negative weights, duplicate symbols in the frequency table, and `long` overflow on checked additions/multiplications.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;

public class OptimalMergeHuffmanDemo {

    static long optimalMergeCost(long[] weights) {
        Objects.requireNonNull(weights, "weights");

        PriorityQueue<Long> heap = new PriorityQueue<>();
        for (long weight : weights) {
            if (weight < 0) {
                throw new IllegalArgumentException("negative weight");
            }
            heap.offer(weight);
        }

        long total = 0;

        while (heap.size() > 1) {
            long first = heap.remove();
            long second = heap.remove();
            long combined = Math.addExact(first, second);

            total = Math.addExact(total, combined);
            heap.offer(combined);
        }

        return total;
    }

    static final class Node {
        final long weight;
        final Character symbol; // null means internal node
        final char smallestSymbol;
        final long serial;
        final Node left;
        final Node right;

        Node(long weight, Character symbol, char smallestSymbol,
             long serial, Node left, Node right) {
            this.weight = weight;
            this.symbol = symbol;
            this.smallestSymbol = smallestSymbol;
            this.serial = serial;
            this.left = left;
            this.right = right;
        }

        static Node leaf(char symbol, long weight, long serial) {
            return new Node(weight, symbol, symbol,
                    serial, null, null);
        }

        static Node parent(Node left, Node right, long serial) {
            return new Node(
                    Math.addExact(left.weight, right.weight),
                    null,
                    (char) Math.min(left.smallestSymbol,
                                    right.smallestSymbol),
                    serial,
                    left,
                    right);
        }
    }

    record HuffmanResult(
            Node root,
            Map<Character, String> codes,
            List<String> steps,
            long mergeCost,
            long weightedBits) {
    }

    static HuffmanResult buildHuffman(
            char[] symbols, long[] frequencies) {

        Objects.requireNonNull(symbols, "symbols");
        Objects.requireNonNull(frequencies, "frequencies");

        if (symbols.length != frequencies.length) {
            throw new IllegalArgumentException(
                    "symbols/frequencies length mismatch");
        }

        PriorityQueue<Node> heap = new PriorityQueue<>(
                Comparator.comparingLong((Node n) -> n.weight)
                        .thenComparingInt(n -> n.smallestSymbol)
                        .thenComparingLong(n -> n.serial));

        Set<Character> seen = new HashSet<>();
        long nextSerial = 0;

        for (int i = 0; i < symbols.length; i++) {
            if (!seen.add(symbols[i])) {
                throw new IllegalArgumentException(
                        "duplicate symbol: " + symbols[i]);
            }
            if (frequencies[i] < 0) {
                throw new IllegalArgumentException(
                        "negative frequency");
            }

            // Symbols that never occur need no payload code.
            if (frequencies[i] > 0) {
                heap.offer(Node.leaf(
                        symbols[i], frequencies[i], nextSerial++));
            }
        }

        Map<Character, String> codes = new TreeMap<>();
        List<String> steps = new ArrayList<>();
        long mergeCost = 0;

        if (heap.isEmpty()) {
            return new HuffmanResult(
                    null, codes, steps, 0, 0);
        }

        while (heap.size() > 1) {
            Node first = heap.remove();
            Node second = heap.remove();
            Node parent = Node.parent(
                    first, second, nextSerial++);

            mergeCost = Math.addExact(mergeCost, parent.weight);
            steps.add("Merge " + first.weight + " + "
                    + second.weight + " = " + parent.weight);
            heap.offer(parent);
        }

        Node root = heap.remove();
        assignCodes(root, new StringBuilder(), codes);

        long weightedBits = 0;
        for (int i = 0; i < symbols.length; i++) {
            if (frequencies[i] > 0) {
                int length = codes.get(symbols[i]).length();
                long contribution = Math.multiplyExact(
                        frequencies[i], (long) length);

                weightedBits = Math.addExact(
                        weightedBits, contribution);
            }
        }

        return new HuffmanResult(
                root, codes, steps, mergeCost, weightedBits);
    }

    // DFS: left edge = 0; right edge = 1.
    private static void assignCodes(
            Node node, StringBuilder path,
            Map<Character, String> output) {

        if (node.symbol != null) {
            // Practical convention for one distinct symbol.
            output.put(node.symbol,
                    path.length() == 0 ? "0" : path.toString());
            return;
        }

        path.append('0');
        assignCodes(node.left, path, output);
        path.setLength(path.length() - 1);

        path.append('1');
        assignCodes(node.right, path, output);
        path.setLength(path.length() - 1);
    }

    static String encode(
            String message, Map<Character, String> codes) {

        Objects.requireNonNull(message, "message");
        Objects.requireNonNull(codes, "codes");

        StringBuilder bits = new StringBuilder();

        for (int i = 0; i < message.length(); i++) {
            char symbol = message.charAt(i);
            String code = codes.get(symbol);

            if (code == null) {
                throw new IllegalArgumentException(
                        "symbol absent from codebook: " + symbol);
            }

            bits.append(code);
        }

        return bits.toString();
    }

    static String decode(String bits, Node root) {
        Objects.requireNonNull(bits, "bits");

        if (root == null) {
            if (!bits.isEmpty()) {
                throw new IllegalArgumentException(
                        "non-empty bits with empty tree");
            }
            return "";
        }

        StringBuilder output = new StringBuilder();

        // One symbol: we chose code "0" for each occurrence.
        if (root.symbol != null) {
            for (int i = 0; i < bits.length(); i++) {
                if (bits.charAt(i) != '0') {
                    throw new IllegalArgumentException(
                            "invalid bit for one-symbol code");
                }
                output.append(root.symbol.charValue());
            }
            return output.toString();
        }

        Node current = root;
        for (int i = 0; i < bits.length(); i++) {
            char bit = bits.charAt(i);

            if (bit == '0') {
                current = current.left;
            } else if (bit == '1') {
                current = current.right;
            } else {
                throw new IllegalArgumentException(
                        "bits must contain only 0 or 1");
            }

            if (current.symbol != null) {
                output.append(current.symbol.charValue());
                current = root;
            }
        }

        if (current != root) {
            throw new IllegalArgumentException(
                    "incomplete last codeword");
        }

        return output.toString();
    }

    public static void main(String[] args) {
        long[] sizes = {4, 6, 8, 12};
        System.out.println("Optimal merge [4, 6, 8, 12]: "
                + optimalMergeCost(sizes));

        char[] symbols = {'a', 'b', 'c', 'd', 'e', 'f'};
        long[] frequencies = {5, 9, 12, 13, 16, 45};
        HuffmanResult result = buildHuffman(
                symbols, frequencies);

        System.out.println("Huffman merge steps:");
        for (String step : result.steps()) {
            System.out.println(step);
        }

        System.out.println("Codes:");
        for (char symbol : symbols) {
            System.out.println(symbol + ": "
                    + result.codes().get(symbol));
        }

        System.out.println("Huffman merge cost: "
                + result.mergeCost());
        System.out.println("Weighted encoded bits: "
                + result.weightedBits());
        System.out.println("Fixed 3-bit payload: 300");

        String message = "face";
        String bits = encode(message, result.codes());
        System.out.println("Encode face: " + bits);
        System.out.println("Decode: "
                + decode(bits, result.root()));
    }
}
```

Compile and run:

```bash
javac OptimalMergeHuffmanDemo.java
java OptimalMergeHuffmanDemo
```

**Exact standard output** of the example above:

```text
Optimal merge [4, 6, 8, 12]: 58
Huffman merge steps:
Merge 5 + 9 = 14
Merge 12 + 13 = 25
Merge 14 + 16 = 30
Merge 25 + 30 = 55
Merge 45 + 55 = 100
Codes:
a: 1100
b: 1101
c: 100
d: 101
e: 111
f: 0
Huffman merge cost: 224
Weighted encoded bits: 224
Fixed 3-bit payload: 300
Encode face: 01100100111
Decode: face
```

### 8.1. Reading Key Parts of the Code

- `PriorityQueue<Long>` stores the sizes of current blocks. Each merge removes the two smallest, computes `combined`, and offers it back to the heap.
- `Math.addExact` detects overflow when adding two sizes or adding into the total cost. Instead of silently wrapping to a wrong value, Java throws `ArithmeticException`.
- Each `Node` holds weight, symbol if a leaf, left/right subtrees, smallest symbol in subtree, and creation serial. Smallest symbol and `serial` exist solely for **deterministic tie-breaking**.
- In `buildHuffman`, negative frequencies and duplicate symbols in the input list are rejected. Symbols with frequency 0 need no payload code and are omitted from the heap.
- Priority order is **weight → smallest symbol → creation order**. When popping `first` and `second`, placing them as left and right children respectively makes the example's bit output predictable.
- `assignCodes` performs DFS. It recurses left with bit 0 and right with bit 1, using `StringBuilder` and trimming the appended bit on backtrack.
- `encode` concatenates bitstrings from the codebook. If a message symbol is absent from the codebook, it throws an error instead of inventing a code.
- `decode` takes the **exact payload bitstring** and **exact code tree**. It follows 0/1, emits a symbol at leaves, and returns to root. If input ends mid-path, the program reports an incomplete codeword error.
- The program uses Java `char`, fitting symbols `a..f` and single UTF-16 code units. To encode full Unicode including non-BMP characters, represent symbols as **Unicode code points** (`int`) or bytes of a specified encoding rather than assuming every visible character is one `char`.
- `Fixed 3-bit payload: 300` is the baseline for **100 symbols across 6 types**, not a full compressor; codebook transmission overhead is excluded.

### 8.2. Program Cost Analysis

Let `n` be the number of blocks to merge and `m` be the number of **positive-frequency** symbols to encode.

| Component | Time | Auxiliary memory |
| --- | --- | --- |
| `optimalMergeCost` on n weights | `O(n log(n+1))` | `O(n)` |
| Building Huffman tree from m leaves with heap | `O(m log(m+1))` | `O(m)` nodes and heap |
| Tree traversal recording codebook | `O(\sum_i l_i)` to emit codewords | `O(\sum_i l_i)` to store bitstrings, plus DFS stack |
| Encoding a message | Proportional to looked-up symbols plus generated bits | `O(\text{output bits})` |
| Decoding payload | `O(\text{bits read})` | `O(\text{output symbols})` to build string |

For a binary Huffman tree with m leaves and `m≥2`, there are `m-1` internal nodes and `2m-1` total nodes. The longest codeword can be up to `m-1` bits long; thus **the list of all codeword strings** can occupy more than `O(m)` space. When only **optimal total cost** is needed, building/storing all codewords is unnecessary; merging weights in a heap suffices.

In the Java program, the number of symbols passed in `symbols` can exceed m if some have frequency 0. Validating input and summing after building the tree also incurs linear work in the **total declared symbol count**; `O(m log m)` tree analysis covers only positive-frequency symbols.

Recursive DFS uses call-stack depth proportional to **tree height**. For very skewed trees and huge alphabets, consider iterative traversal instead of recursion if stack limits could be exceeded.

## 9. Properties of Huffman Codes and Compression Limits

### 9.1. Prefix-Free Guarantees Unambiguous Decoding

With Huffman codes:

- Every codeword is assigned to a **leaf**, never an internal node.
- No codeword is a prefix of another.
- A decoder can read bits left to right and **emit a symbol immediately upon reaching a leaf**.

The prefix-free property is a **sufficient** condition for instantaneous and uniquely decodable codes, not the only condition among all uniquely decodable codes. Non-prefix-free codes can still be uniquely decodable; Huffman picks prefix-free structure for clean encoding/decoding algorithms and optimality within that class.

### 9.2. Frequencies and Probabilities

If positive frequencies are `f_i` and total symbol count is:

\[
N=\sum_i f_i,
\qquad p_i=\frac{f_i}{N},
\]

then average code length is:

\[
\bar L=\sum_i p_i l_i
=\frac{\sum_i f_i l_i}{N}.
\]

For the six-symbol example:

\[
\bar L=\frac{224}{100}=2.24\ \text{bits/symbol}.
\]

A fixed 3-bit code for 6 symbols averages 3 bits/symbol. Improvement occurs because `f` has a high 45% frequency and receives the shortest 1-bit code.

**Huffman optimizes average length within binary prefix-free codes for the given probabilities.** It does not necessarily beat encoding techniques that exploit **whole strings, context models, or multi-symbol blocks**. If the frequency distribution shifts heavily over time, a static Huffman table built from old statistics may no longer fit well.

### 9.3. Storing or Sharing the Codebook

Having just the bitstring `01100100111` is insufficient for decoding unless the receiver knows the corresponding tree. In practice, one can:

- Transmit the code tree or equivalent structure alongside the data.
- Transmit codeword lengths and reconstruct a canonical Huffman code by shared convention.
- Use a pre-agreed standard codebook.
- Use an adaptive model where encoder and decoder update state in lockstep.

One also needs a way to know **when the payload ends**: exact bit length, expected symbol count, an end-of-stream symbol, or a framing format. When a bitstream is packed into bytes, trailing padding bits **must not** be decoded as unintended symbols.

### 9.4. Single-Symbol Case

If the frequency table has only one symbol `A` with frequency 7:

- No merge occurs, so **merge cost = 0**.
- The Huffman tree has a single leaf at depth 0. In a purely theoretical model where symbol count is known, every occurrence could use the **empty bitstring**, since the symbol is deduced from metadata.
- In many practical implementations, `A` is given the 1-bit codeword **`0`** so per-symbol encoding and payload decoding remain straightforward. Then 7 occurrences produce **7 bits**, not matching merge cost 0.

**This is an exception that must be stated** when saying "merge cost equals weighted code length": the identity holds directly for binary trees with at least **two positive leaves** where code length equals depth; for one symbol, the practical choice `0` has length 1 rather than depth 0.

The Java program uses the practical convention `A→0`, so `buildHuffman` on one symbol returns `mergeCost=0` and `weightedBits=7`. That is **not a bug**, just a single-symbol encoding contract difference.

### 9.5. Zero-Frequency Symbols

If a symbol **never appears**, it needs no codeword in the current payload. The sample code skips zero frequencies so leaves represent only active symbols. If a protocol requires codewords for **all alphabet symbols**, including frequency 0, define how to include them in the tree; that is a format requirement separate from optimizing the positive-frequency payload.

Never assume a code learned from a sample containing only `a..f` can encode symbol `g` without rebuilding or updating the codebook.

## 10. Two-Way vs. Multi-Way Merging: Do Not Confuse the Problems

The algorithm above solves **order-unrestricted binary merging**. Real systems have variants:

### 10.1. k-Way Merging

If one operation merges **d blocks at once** with cost equal to the sum of the d weights, the problem belongs to **d-ary optimal merge / d-ary Huffman**, rather than applying "pick two smallest" directly.

A full d-ary tree with n leaves requires:

\[
n\equiv1\pmod{d-1}.
\]

When the leaf count fails this condition, pad with dummy 0-weight leaves to satisfy the congruence, then run the appropriate d-ary greedy algorithm. Changing the merge arity changes the tree and total merge count.

**Note:** practical merge arity also depends on RAM limits, buffers, disks, I/O patterns, and parallelism. A cost model using only total size may be incomplete for real systems.

### 10.2. Merging Only Adjacent Blocks

If the initial order of blocks must be preserved and only **two adjacent blocks** can be merged, we lose freedom to pick any two smallest. For instance, if the two smallest blocks lie far apart in the sequence, they cannot be merged directly. The problem may require dynamic programming for optimal contiguous-subarray merging, and the sibling lemma ("place two smallest anywhere") no longer applies.

### 10.3. Non-Linear Merge Cost

If merging `x` and `y` costs a function such as:

\[
c(x,y)\ne x+y,
\]

or depends on whether blocks are compressed, which disk they sit on, or which machine runs them, the optimal tree may differ. Never assign an "estimated work" weight to a block and claim Huffman's proof holds if actual merge cost is not linearly additive in weight.

## 11. Edge Cases to Specify Clearly

| Data / Scenario | Correct result or handling |
| --- | --- |
| No blocks to merge `[]` | Total merge cost 0 |
| Single block `[9]` | Total merge cost 0 |
| Two blocks `[4,6]` | One merge 10, total 10 |
| Three blocks `[5,5,5]` | Merge 5+5=10, then 5+10=15, total 25 |
| Four blocks `[1,1,1,1]` | 2+2+4=8 |
| Non-negative blocks `[0,0,5]` | Merge 0+0=0, then 0+5=5, total 5 |
| A negative weight | Outside model; Java method rejects |
| Huge weights overflowing `long` | `Math.addExact` throws; use `BigInteger` if larger numbers must be supported |
| Huffman with no positive-frequency symbols | Empty tree, empty codebook, 0 bits |
| Huffman with one positive symbol freq 7 | Demo convention: code `0`, weighted bits 7; merge cost 0 |
| Multiple symbols tied in frequency | Multiple optimal codebooks possible; tie-breaker decides exact bitstrings |
| Message contains symbol outside codebook | Must throw error or rebuild codebook |
| Bitstring ends mid-codeword | Report incomplete data error |
| Encoder needs full Unicode support | Use code points/specified bytes; do not assume one Java `char` is every displayed character |

A file-merging problem **with zero-sized blocks** still works cleanly with the min-heap because 0-weight merge nodes add zero cost; for Huffman, the demo **skips zero-frequency symbols** since they contribute no payload bits. Those two choices match their respective contracts.

## 12. Common Conceptual and Implementation Mistakes

1. **Taking the two smallest from original input only once.** You must re-insert the combined weight and keep picking from the active set.
2. **Omitting intermediate costs.** Taking only the root weight (final total size) solves the wrong objective; sum the weights of **all merge nodes**.
3. **Using a max-heap instead of a min-heap** in this binary problem.
4. **Merging the two largest first** thinking "get heavy work done early"; `[4,6,8,12]` gives 76 instead of 58.
5. **Assuming greedy is obviously right.** You must prove the two smallest can be deepest sibling leaves and establish optimal substructure.
6. **Forgetting proof assumptions:** any pair allowed, no sequence restriction, cost per merge equals sum of weights.
7. **Confusing total merge cost with root weight.** The root equals total block size, while total merge cost equals the sum of weights of **all internal nodes**, usually much larger.
8. **Using `int` for byte counts or total cost** when data can exceed 2 billion.
9. **Using subtraction in comparators** like `(int)(a.weight-b.weight)` to compare weights, risking overflow; use `Long.compare` or `Comparator.comparingLong`.
10. **Failing to handle single-symbol Huffman**, leaving an empty codeword that complicates bit-level encoding/decoding.
11. **Thinking Huffman yields one unique bit table**; tie-breaking or flipping 0/1 branches changes codes while staying optimal.
12. **Confusing prefix-free codes with fixed-length codes**; Huffman deliberately creates variable lengths.
13. **Failing to transmit/share the codebook when decoding**; payload bits alone lack decoding info.
14. **Including overhead yet claiming compression ratio equals pure frequency × length.** 224 bits in the example is purely theoretical payload.
15. **Using one Java `char` for every Unicode character**; non-BMP characters take two UTF-16 code units.
16. **Not recording exact bit length before byte padding**, causing trailing padding bits to decode as spurious symbols.
17. **Switching to k-way or adjacent-only merging** while keeping the unrestricted binary proof.
18. **Saying the heap always uses `O(1)` space**; the heap stores remaining block weights, taking `O(n)`.
19. **Equating Huffman tree construction cost with message encoding cost.** Building the tree depends on alphabet size; encoding payload depends on symbol count and total output bits.

## 13. Model Selection and Testing Checklist

Before using this algorithm, check:

1. Is the **optimization target** merge cost, average bits, or another function?
2. Is **merge cost** strictly `x+y`, or are there extra terms?
3. Can **any two blocks** be merged, or must merges be adjacent / multi-way?
4. Are **weights** non-negative and within the numeric storage type?
5. What should **empty / single-element** inputs return?
6. Should **duplicate symbols** in a frequency table have frequencies summed first or be treated as invalid input?
7. Do **zero-frequency symbols** need codewords in the output format?
8. Is a **deterministic codebook** needed for exact bitstring tests? If so, publish the tie-breaking and 0/1 convention.
9. Could messages contain **symbols outside the learned alphabet**?
10. How does the **decoder** receive the tree/codebook and exact bit count?
11. Are **real operational costs** dominated by memory, I/O, or buffer count rather than total size alone?
12. Does the **proof** cover greedy-choice, optimal substructure, and termination?

### Independent Cross-Checking on Small Data

For `n≤7` non-negative weights, brute-force search works:

1. Enumerate every pair of currently available blocks.
2. Merge them, add cost, and recursively solve the remainder.
3. Take the minimum total across all choices.
4. Compare against the heap-based `optimalMergeCost`.

Brute force is prohibitive for large n, yet serves as a great **oracle** validating greedy reasoning on small sets, especially with equal and zero weights.

For Huffman:

- Active symbol codes must be **prefix-free**.
- `encode(message)` followed by `decode(bits)` must recover the exact message on valid codebooks.
- With two or more positive symbols, `mergeCost` must equal `weightedBits` (given the same weights/frequencies).
- On the six sample symbols, total must be 224; on the four blocks `4,6,8,12`, total merge cost must be 58.
- For one symbol, separately test the `0` code convention.
- With tied weights, total cost stays invariant even if bit codebooks vary across tie-breaking rules.

## 14. Self-Check Exercises

**Exercise 1 — Merging four blocks.** Given sizes `[4,6,8,12]`. List the two smallest at each step, the new weight, and total cost. Why does taking the two largest first give higher cost?

**Exercise 2 — Tied weights.** Given `[5,5,5]`. Pick an optimal merge schedule and compute total cost. Why do multiple initial pair choices yield the same total?

**Exercise 3 — Cost from tree.** Using the merge tree for `[4,6,8,12]` in Section 3, compute `sum_i w_i depth(i)` and compare against the sum of internal nodes.

**Exercise 4 — Six-symbol Huffman.** Given `a:5,b:9,c:12,d:13,e:16,f:45`, tabulate the merges, draw the tree, find an optimal prefix-free codebook, and compute total bits.

**Exercise 5 — Decoding.** Given `a=1100,b=1101,c=100,d=101,e=111,f=0`, decode `01100100111` and explain how you know when each symbol ends.

**Exercise 6 — Expected vs. fixed.** With total frequency 100 and 6 symbols as in Exercise 4, how many bits/symbol does a fixed-length code need? What is total payload? How many bits does Huffman save? Why can you not yet claim the final file shrinks by that exact amount?

**Exercise 7 — Single symbol.** With only symbol `X` appearing 20 times, what is optimal merge cost? Using practical codeword `X→0`, how many payload bits are emitted? Why do the two numbers differ?

**Exercise 8 — Proving greedy.** State the lemma "the two smallest are deepest siblings in an optimal tree" and explain how contracting two leaves into a sum-weight leaf yields a remaining subproblem of the same type.

**Exercise 9 — Breaking assumptions.** If only **adjacent** blocks can be merged, why can we not apply "take the two globally smallest weights" directly without checking further conditions?

**Exercise 10 — Complexity.** For n blocks merged binary-style with a heap, how many merges happen? What are the time and extra space bounds? If only optimal cost is needed without the code tree, must we store all Huffman nodes?

### Suggested Answers

1. Merge `4+6=10`, `8+10=18`, `12+18=30`; total `58`. Merging `12+8=20`, `20+6=26`, `26+4=30` gives `76` because heavy blocks get merged repeatedly.
2. Merge `5+5=10`, then `5+10=15`; total **25**. Equal weights are interchangeable without changing the objective.
3. `4×3+6×3+8×2+12×1=58`, equal to `10+18+30`.
4. Combined weights `14,25,30,55,100`, total **224**. One codebook: `a=1100,b=1101,c=100,d=101,e=111,f=0`; bit contributions `20,36,36,39,48,45`, summing to 224.
5. Decodes to **face**. Since every code is at a leaf and no code is a prefix of another, the decoder emits upon reaching a leaf and resets to the root.
6. Fixed code needs `ceil(log₂6)=3` bits/symbol, total `300` bits. Huffman uses `224` bits, **76 bits** fewer. Tree/codebook and format overhead are not counted.
7. Merge cost is **0** because no two blocks are merged. Codeword `0` produces **20 bits**; that is a storage convention for a single symbol, whereas single-leaf tree depth is 0.
8. The two smallest can be placed as deepest sibling leaves via swaps that never raise `weight×depth`. Contracting them into leaf `a+b` leaves an identical problem on the remaining weights, plus `a+b`.
9. The two smallest need not sit next to each other; no such merge exists in the feasible domain, so the original greedy proof no longer applies directly.
10. For `n≥1`, there are `n-1` merges; heap takes `O(n log(n+1))` time and `O(n)` space. If only total cost is wanted, storing **weights in the heap** suffices, no full code tree needed.

## Key Takeaways

**Optimal merge and Huffman share one greedy pattern:** extract the **two smallest weights**, add them, record the cost, and push the sum back into a **min-heap**. This plan is optimal when merging **any two blocks** is allowed and each merge costs exactly the **sum of weights**. The merge tree's total cost equals `sum weight×depth` over leaves; when weights are symbol frequencies, this is the **total bits of a prefix-free Huffman code**. The heap algorithm builds the plan/tree in `O(n log(n+1))` time; specific codewords need not be unique, and real-world compression also depends on metadata, the single-symbol convention, and bitstream framing. Always separate **why greedy is optimal in the model** from practical system constraints.
