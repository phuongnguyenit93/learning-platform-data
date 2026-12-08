# Union, Intersection, and Join on Sorted Data

## 1. The Problem in External-Memory Environments

Two large data files may contain millions or billions of lines, exceeding available RAM. If records are already **sorted by the same key**, we can read each file sequentially to find keys appearing on at least one side, on both sides, on only one side, or pair records with matching keys. This forms the foundation of **merge**, **set operations**, and **sort-merge join** in external-memory data processing systems.

These operations are not synonymous:

- **Union:** keys present in A or B.
- **Intersection:** keys present in both A and B.
- **Difference:** keys in A but not in B.
- **Symmetric difference:** keys appearing on exactly one side.
- **Join (relational join):** emit pairs of records `(a,b)` satisfying `a.key=b.key`; if keys repeat, every matching pair must be emitted.

The power of sorted order: when A's head is smaller than B's head, A's current key **cannot appear anywhere in the unread portion of B**. Hence two forward-moving pointers suffice instead of loading everything into a `HashSet` or `HashMap`.

This lesson uses **signed `int` keys in nondecreasing order**. Set operations operate purely on keys. Join operates on records with key and payload, retaining all duplicate-key records. Related SQL concepts, multisets, buffering, and temporary files are explained in detail.

## 2. Distinguishing Set Semantics and Bag Semantics

A **set** tracks only whether a key appears, whereas a **bag/multiset** tracks how many times that key appears. Given sorted files:

```text
A: [-2, 1, 1, 3, 5, 5, 8]
B: [-2, -2, 2, 3, 3, 7, 8, 8]

distinct(A): [-2, 1, 3, 5, 8]
distinct(B): [-2, 2, 3, 7, 8]

A union B (distinct) : [-2, 1, 2, 3, 5, 7, 8]
A intersect B        : [-2, 3, 8]
A minus B            : [1, 5]
A symmetric diff B   : [1, 2, 5, 7]
```

These results are all **distinct**: each key appears at most once. If business logic requires preserving multiplicity, let each key x have counts c_A(x) and c_B(x):

| Bag operation | Copy count of key x |
|---|---|
| UNION ALL | c_A(x)+c_B(x) |
| INTERSECT ALL | min(c_A(x),c_B(x)) |
| EXCEPT ALL / A minus B | max(c_A(x)−c_B(x),0) |
| Multiset symmetric difference | abs(c_A(x)−c_B(x)) |

SQL `UNION` typically deduplicates rows while `UNION ALL` preserves duplicates; for `INTERSECT`, `EXCEPT`, and `ALL` variants, check the SQL dialect. **One key appearing once in a set intersection** is completely different from **the number of joined record pairs**.

For instance, if A has two records with key 4 and B has three records with key 4: the distinct intersection of the key columns contains a single value 4, whereas an inner join on key 4 produces **2×3=6 records**.

## 3. Block I/O Analysis

Let N_A, N_B be the record counts of the two files, N=N_A+N_B, and Z the output record count. Let B be the number of fixed-size records per block; for variable-length records, measure total **bytes** instead of line counts alone.

With read buffers for both streams and a write buffer for output, one sequential merge pass achieves block I/O roughly:

**Theta(ceil(N_A/B)+ceil(N_B/B)+ceil(Z/B)).**

Distinct union/intersection/difference satisfy Z≤N, so sequential reads/writes are near-linear. A join can produce output J up to N_A·N_B, so **J** must be included in both time and I/O.

Core memory needs only a few current keys/records plus buffers. However, `BufferedReader.readLine()` allocates a `String` as long as the whole line: if one line is gigabytes long, O(1) **record count** does not mean O(1) **bytes**. Production systems require record size caps, streaming parsing, or explicitly sized binary formats.

Sequential scanning is generally far cheaper than many random seeks. Conversely, if the two files are not yet sorted by the same comparator, **external sorting cost** must be included before merging.

## 4. Two Forward-Moving Pointers

Maintain head `a` of stream A and head `b` of stream B. At each step:

- If a<b: every unread key of B is ≥b>a, so `a` can never match B.
- If b<a: symmetric argument.
- If a=b: both sides contain the key; handle the output and advance both.

Each step processes at least one key, so the algorithm terminates. Under set semantics, adjacent duplicates are collapsed into one distinct key by **skipping consecutive identical values** while reading. A `DistinctCursor` wrapper can perform this while verifying nondecreasing numeric order.

**Core invariant:** before each iteration, every key smaller than min(headA,headB) has been classified properly and cannot appear in the unread tails. Once one stream hits EOF, remaining keys in the other stream can only be emitted by operators that keep single-sided keys.

### 4.1. Union Distinct

```text
while A or B has keys remaining:
    if A is smaller than B or B is exhausted:
        emit A; advance A
    else if B is smaller than A or A is exhausted:
        emit B; advance B
    else:  // A == B
        emit that key once
        advance both A and B
```

The result is strictly increasing with no duplicates. No `HashSet` is needed because equal occurrences sit adjacent to each other.

### 4.2. Intersection Distinct

When a<b, skip a; when b<a, skip b; when a=b, emit once and advance both. Once either stream hits EOF, no further common keys exist. Early termination saves I/O, **though detecting unsorted data in the trailing tail requires reading to the end**. The sample program chooses to validate full inputs by draining both streams.

### 4.3. A Minus B

When a<b, emit a; when b<a, skip b; when equal, skip both. When B hits EOF, all remaining distinct keys of A belong to the result. When A hits EOF, nothing more can be emitted.

### 4.4. Symmetric Difference

Emit a key when it exists on exactly one side. When a=b, skip both. When one stream hits EOF, emit all remaining distinct keys of the other stream.

| Head relation | Union | Intersection | A minus B | Symmetric diff |
|---|---|---|---|---|
| a<b | Emit a | None | Emit a | Emit a |
| a>b | Emit b | None | None | Emit b |
| a=b | Emit a once | Emit a | None | None |
| Only A left | Emit a | None | Emit a | Emit a |
| Only B left | Emit b | None | None | Emit b |

**Correctness:** by nondecreasing order, no key smaller than the current head lies in the unread suffix of a stream. When a<b, membership of `a` in B is ruled out; when a=b, presence on both sides is confirmed. The table matches the four set definitions, so by induction every key is decided accurately once.

## 5. Why Joining Data Differs from Key Intersection

Given two relations sorted by `key`:

```text
L (key,payload):            R (key,payload):
(1,A)                       (1,X)
(1,B)                       (1,Y)
(2,C)                       (3,Z)
(4,D)                       (4,W)
                            (4,V)
```

`INNER JOIN L ON L.key=R.key` yields:

```text
(1,A,X)
(1,A,Y)
(1,B,X)
(1,B,Y)
(4,D,W)
(4,D,V)
```

There are **exactly 6 records**: key 1 produces 2×2 pairs and key 4 produces 1×2 pairs. Key 2 appears only in L and key 3 only in R, so neither emits.

For a key x, let L_x and R_x be all records from the two streams carrying key x. The join must emit the **Cartesian product L_x×R_x**. Because both streams are sorted, each key group is contiguous, allowing us to identify each group by reading until the key changes.

### 5.1. Proof of Correctness for Sort-Merge Inner Join

Maintain two heads. If `left.key < right.key`, no unread right record has a key smaller than `right.key`; the current left row has no match and is skipped. If `left.key > right.key`, skip the right row. When both equal x, all valid pairs with key x belong to L_x×R_x; emit that full product and consume both groups. No later record has key x because inputs are sorted.

Invariant: all join pairs for keys smaller than the current key have been emitted exactly once. Thus the algorithm emits every matching pair accurately without drops or extra copies.

### 5.2. Output Size Can Grow Quadratically

The number of joined rows is:

**J = sum_x |L_x| · |R_x|.**

If all N_A records and N_B records share one key, J=N_A·N_B. Writing J rows cannot take O(N_A+N_B) time when J is large, even though source files are scanned once. The right bound is **output-sensitive**, typically O(N_A+N_B+J).

If only **pair count** is needed without materializing rows, scan each group, count a_x and b_x, and add a_x·b_x. That needs no spooling or cross product and runs in O(N_A+N_B) time with overflow checks.

## 6. Duplicate-Key Groups Larger Than RAM

The simplest way to join a group is loading the right group into an `ArrayList` and scanning it for each left row. In external memory, however, one key may have millions of rows; buffering the entire right group in RAM is **memory-unsafe**.

A **spooling** approach using a temporary file:

1. When both heads match key x, write **all payloads of group R_x** to a temporary file.
2. For each row in group L_x, re-read the temporary file from the beginning and emit every pair with right payloads.
3. Once x finishes, close and delete the temporary file, then advance to the next key.
4. If no group matches, no temporary file is created.

```text
when left.key == right.key == x:
    temp = createTemporaryFile()
    while right.key == x:
        temp.append(right.payload)
        right.advance()
    for each leftRow whose key == x:
        for each rightPayload read sequentially from temp:
            emit(x, leftRow.payload, rightPayload)
        left.advance()
    delete temp in finally
```

**Core memory:** O(1) live records plus I/O buffers, independent of group row count (still subject to max line length). **Temp disk space:** bounded by the largest matched right group. Writing the group costs O(|R_x|), and re-reading it per left row costs O(|L_x|·|R_x|), matching the group's output size.

Optimizations include spooling the smaller group, block nested loops, or switching join algorithms depending on data. The code below deliberately chooses **the right side** for simplicity rather than claiming optimality in all cases.

Output is written via `Writer` immediately as pairs are generated. `StringWriter` is used only in small tests to verify stdout; using `StringWriter` on large joins would accumulate output in RAM and defeat out-of-core processing.

### 6.1. Managing Temporary Files

Use `Files.createTempFile`, `try-with-resources`, and `finally` to close and delete spool files. On disk full or read/write errors, raise `IOException`. Partially written output **must never be treated as a completed transaction**; production systems should write to a temporary target file and publish only after the entire operation succeeds.

Spool files may contain sensitive data; consider file permissions, encryption/wiping, disk quotas, and crash cleanup. If temporary files are disallowed in an environment, select an alternative temporary storage mechanism rather than silently dropping matching pairs.

## 7. Complexity Across CPU, RAM, and I/O

| Operation | CPU time | Core memory | I/O (fixed-record model) |
|---|---|---|---|
| 2-stream DISTINCT Union | O(N_A+N_B) | O(1) heads + buffers | O((N+Z)/B) |
| DISTINCT Intersection | O(N_A+N_B) | O(1) heads + buffers | O((N+Z)/B) |
| DISTINCT Difference | O(N_A+N_B) | O(1) heads + buffers | O((N+Z)/B) |
| DISTINCT Symmetric difference | O(N_A+N_B) | O(1) heads + buffers | O((N+Z)/B) |
| Group-based bag operations | O(N_A+N_B+Z) | O(1) group/counters | O((N+Z)/B) |
| Sort-merge inner join with spool | O(N_A+N_B+J) | O(1) records + buffers | O((N+J)/B) plus spool overhead |
| K-way heap merge, k streams | O(N log k) | O(k) heads + buffers | O((N+Z)/B) with sufficient buffers |

Join bounds also include opening/closing temporary files per **matched key group**. For variable-length records, measure **bytes** instead of line counts alone; filesystem and encoding overhead can be significant.

An algorithm using O(1) records in RAM can still require O(J) **output** storage or O(max |R_x|) temp disk. Always separate **RAM**, **temp disk**, and **output data** when reporting.

## 8. K-Way Merge and External Merge Sort

Given k sorted files/runs, maintain a min-heap holding one head per stream. Extract the minimum key, emit or deduplicate as required, and read the next head from that exact run.

- CPU O(N log k) for N total elements.
- RAM O(k) heads plus k read buffers.
- With enough memory to buffer k streams plus output, each element is read sequentially once, giving I/O near O((N+Z)/B).

If RAM holds M data units and each buffer is one block B, fan-in is typically around **M/B−1** after reserving one output buffer. One cannot merge 1,000 runs in one pass using just a few buffers and still obtain optimal I/O bounds; multiple passes or an adjusted I/O strategy are needed.

**External merge sort** runs in two phases: (1) read RAM-sized chunks, sort, and write runs; (2) k-way merge runs into a sorted file. Standard I/O cost when M≫B takes roughly **O((N/B)(1+log_(M/B)(N/M)))**. When a problem states "data is already sorted," this lesson primarily covers **the merge phase**—do not omit or misstate sorting costs when inputs are unsorted.

### 8.1. UNION ALL Is Not Simple Concatenation

If A=[1,3,5] and B=[2,4], concatenating A followed by B yields [1,3,5,2,4], which is **not sorted**. `UNION ALL` can still merge both streams while keeping every occurrence to yield [1,2,3,4,5]. Only when max(A)≤min(B) can files be concatenated in sorted order without merging.

## 9. Comparators, Duplicates, NULL, and SQL

Both files must be sorted by **the exact same ordering relation used to compare heads**. For `int` keys, `Integer.compare(a,b)` or `<` and `>` are valid. Never use `a-b`: `Integer.MAX_VALUE−Integer.MIN_VALUE` overflows.

For `String` keys, UTF-16 order, Unicode normalization, locale collation, and case sensitivity can differ. Sorting one side case-insensitively while merging case-sensitively corrupts results. For composite keys `(userId,time)`, component ordering must match across both sides.

In SQL, `A.key=B.key` never matches `NULL` under standard three-valued logic, while null-safe equality has different semantics. The Java program **does not support NULL** and requires valid signed `int` keys. Never silently coerce `NULL` to integer key 0.

**INNER JOIN** retains only matching pairs. **LEFT OUTER JOIN** emits unmatched left rows with NULL right payloads; **FULL OUTER JOIN** also retains unmatched right rows; **SEMI JOIN** emits left rows having a match; **ANTI JOIN** emits left rows lacking a match. They share the merge framework yet differ in output semantics.

The Java join output is ordered by key, iterating left rows within each group in arrival order and scanning the right group in arrival order. In general SQL, **without `ORDER BY`, row order is never guaranteed**, even if a query plan happens to use a merge join.

## 10. Input Format and Java Contract

The program uses Java 17 with two distinct formats:

- Set operations: **one `int` per line**; blank/invalid lines are rejected; duplicate values are allowed and collapsed by `DistinctCursor`.
- Sort-merge join: lines of `key<TAB>payload`, with a single tab; `key` is a signed `int`, and `payload` is a UTF-8 string free of tabs/newlines (may be empty).
- Both inputs must be **nondecreasing numerically**, including negative numbers, `Integer.MIN_VALUE`, and `Integer.MAX_VALUE`. String-order sorting differs from numeric sorting: `"10"` comes after `"2"` numerically but before `"2"` lexicographically.
- APIs take `Reader` and `Writer` for streaming. Core methods **close inputs** and **flush output** without closing output; the caller manages `Writer` lifecycle.
- Unsorted inputs are rejected upon reading a decreasing key. The program drains both streams completely, even after one reaches EOF, to validate the entire input.
- Parse, format, or I/O errors throw exceptions; partial outputs must never be treated as success.
- For large outputs, avoid `StringWriter`. Pass `Files.newBufferedWriter` pointing to an output file separate from inputs, or a streaming sink with backpressure.

### 10.1. Real-File Wiring Example

The snippet below illustrates calling the API on two pre-sorted files; it is **not a standalone program** since `pathA`, `pathB`, and `pathOut` are supplied by the caller:

```java
try (var a = java.nio.file.Files.newBufferedReader(
            pathA, java.nio.charset.StandardCharsets.UTF_8);
     var b = java.nio.file.Files.newBufferedReader(
            pathB, java.nio.charset.StandardCharsets.UTF_8);
     var out = java.nio.file.Files.newBufferedWriter(
            pathOut, java.nio.charset.StandardCharsets.UTF_8)) {
    ExternalSortedMergeDemo.writeSetOperation(
            a, b, out, ExternalSortedMergeDemo.Operation.UNION);
}
```

For an inner join, replace the call with `ExternalSortedMergeDemo.sortMergeInnerJoin(a,b,out)` and ensure tab-delimited record formatting. Never write directly over a source file while reading it.

## 11. Set Operation Framework: Correctness and Termination

General pseudocode for DISTINCT set operations:

```text
a = nextDistinct(left)
b = nextDistinct(right)
while a != EOF or b != EOF:
    if a smaller than b (or b exhausted):
        emit a if dictated by operation
        a = nextDistinct(left)
    else if b smaller than a (or a exhausted):
        emit b if dictated by operation
        b = nextDistinct(right)
    else:
        emit shared value if dictated by operation
        a = nextDistinct(left)
        b = nextDistinct(right)
```

**Termination:** each iteration advances at least one pointer past a distinct key or to EOF. Since total distinct keys are finite, the loop terminates.

**No dropped keys:** every key processed at a step is the smallest head of the unclassified suffix. Since inputs are sorted, it cannot reappear as a smaller key later. Output order is therefore strictly increasing.

**No repeated keys:** `DistinctCursor` strips duplicates before the core emits, and the `a=b` branch emits at most once. Union, intersection, and differences match set definitions exactly.

## 12. Detecting Bugs on Heavy-Duplicate Data

A buggy intersection might say: if `a=b`, emit `a` and advance `i` without advancing `j`, emitting the same key repeatedly or looping infinitely. A buggy join encountering `key=7` on both sides might emit **one** pair and advance both pointers, silently dropping thousands of other pairs for that key.

Test these scenarios:

- Both files empty, one file empty, or disjoint key sets.
- Every line sharing the same key.
- One file with many duplicates while the other has one occurrence.
- Negative keys and `int` extremes; large numbers must never compare via subtraction.
- Unsorted file tails after a valid-looking prefix.
- Join lines missing a tab, having two tabs, or payloads containing newlines.
- Unwritable temp files, failing output `Writer` mid-stream leaving partial output.
- `StringWriter` reserved strictly for tiny tests; large runs must use a streaming `Writer`.
- Concurrent input modification: inconsistent snapshots violate sortedness.
- Identical comparator and null semantics across serialization/deserialization.

Comparing against `TreeSet` for distinct set ops and **nested-loop** for joins on small inputs provides an independent oracle: the oracle uses a completely different structure from merge pointers, exposing bugs in `<`, `>`, and duplicate handling.



## 13. Complete Java 17 Program

Save the code below as `ExternalSortedMergeDemo.java`. `writeSetOperation` performs DISTINCT union/intersection/difference/symmetric difference on two sorted integer streams. `sortMergeInnerJoin` takes two `key<TAB>payload` streams and emits matching pairs, using a temporary file so RAM does not grow with right-group size.

```java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public final class ExternalSortedMergeDemo {
    private ExternalSortedMergeDemo() {}

    enum Operation {
        UNION, INTERSECTION, LEFT_MINUS_RIGHT, SYMMETRIC_DIFFERENCE
    }

    static final class DistinctCursor implements AutoCloseable {
        private final BufferedReader in;
        private Integer previousRaw;
        private Integer previousDistinct;
        Integer current;

        DistinctCursor(Reader reader) throws IOException {
            in = new BufferedReader(reader);
            advance();
        }

        void advance() throws IOException {
            String line;
            while ((line = in.readLine()) != null) {
                int value = Integer.parseInt(line);
                if (previousRaw != null && value < previousRaw) {
                    throw new IllegalArgumentException(
                        "input keys not nondecreasing");
                }
                previousRaw = value;
                if (previousDistinct != null
                        && previousDistinct.intValue() == value) {
                    continue;
                }
                previousDistinct = value;
                current = value;
                return;
            }
            current = null;
        }

        @Override public void close() throws IOException { in.close(); }
    }

    private static void emit(BufferedWriter out, int key)
            throws IOException {
        out.write(Integer.toString(key));
        out.newLine();
    }

    // Closes input readers; flushes but does not close output writer.
    static long writeSetOperation(
            Reader leftInput, Reader rightInput,
            Writer output, Operation op) throws IOException {
        Objects.requireNonNull(op, "op");
        try (DistinctCursor a = new DistinctCursor(leftInput);
             DistinctCursor b = new DistinctCursor(rightInput)) {
            BufferedWriter out = new BufferedWriter(output);
            long count = 0;

            // Scan BOTH files completely, including tails.
            while (a.current != null || b.current != null) {
                if (b.current == null
                        || (a.current != null
                            && a.current < b.current)) {
                    if (op == Operation.UNION
                            || op == Operation.LEFT_MINUS_RIGHT
                            || op == Operation.SYMMETRIC_DIFFERENCE) {
                        emit(out, a.current);
                        count++;
                    }
                    a.advance();
                } else if (a.current == null
                        || b.current < a.current) {
                    if (op == Operation.UNION
                            || op == Operation.SYMMETRIC_DIFFERENCE) {
                        emit(out, b.current);
                        count++;
                    }
                    b.advance();
                } else {
                    if (op == Operation.UNION
                            || op == Operation.INTERSECTION) {
                        emit(out, a.current);
                        count++;
                    }
                    a.advance();
                    b.advance();
                }
            }
            out.flush();
            return count;
        }
    }

    record Row(int key, String payload) {}

    static final class RowCursor implements AutoCloseable {
        private final BufferedReader in;
        private Integer previous;
        Row current;

        RowCursor(Reader reader) throws IOException {
            in = new BufferedReader(reader);
            advance();
        }

        void advance() throws IOException {
            String line = in.readLine();
            if (line == null) {
                current = null;
                return;
            }
            int tab = line.indexOf('\t');
            if (tab <= 0 || tab != line.lastIndexOf('\t')) {
                throw new IllegalArgumentException(
                    "expected key<TAB>payload with one TAB");
            }
            int key = Integer.parseInt(line.substring(0, tab));
            if (previous != null && key < previous) {
                throw new IllegalArgumentException(
                    "join input keys not sorted");
            }
            previous = key;
            current = new Row(key, line.substring(tab + 1));
        }

        @Override public void close() throws IOException { in.close(); }
    }

    private static void emitJoin(
            BufferedWriter out, int key, String left, String right)
            throws IOException {
        out.write(Integer.toString(key));
        out.write('\t');
        out.write(left);
        out.write('\t');
        out.write(right);
        out.newLine();
    }

    // One spool file per matching RIGHT group; never buffers whole group.
    static long sortMergeInnerJoin(
            Reader leftInput, Reader rightInput, Writer output)
            throws IOException {
        try (RowCursor a = new RowCursor(leftInput);
             RowCursor b = new RowCursor(rightInput)) {
            BufferedWriter out = new BufferedWriter(output);
            long matches = 0;

            while (a.current != null && b.current != null) {
                int leftKey = a.current.key();
                int rightKey = b.current.key();

                if (leftKey < rightKey) {
                    a.advance();
                    continue;
                }
                if (rightKey < leftKey) {
                    b.advance();
                    continue;
                }

                int key = leftKey;
                Path tmp = Files.createTempFile(
                    "sort-merge-group-", ".tmp");
                try {
                    try (BufferedWriter spool =
                            Files.newBufferedWriter(tmp,
                                StandardCharsets.UTF_8)) {
                        do {
                            spool.write(b.current.payload());
                            spool.newLine();
                            b.advance();
                        } while (b.current != null
                                && b.current.key() == key);
                    }

                    do {
                        String leftValue = a.current.payload();
                        try (BufferedReader spool =
                                Files.newBufferedReader(tmp,
                                    StandardCharsets.UTF_8)) {
                            String rightValue;
                            while ((rightValue = spool.readLine()) != null) {
                                emitJoin(out, key, leftValue, rightValue);
                                matches = Math.addExact(matches, 1);
                            }
                        }
                        a.advance();
                    } while (a.current != null
                            && a.current.key() == key);
                } finally {
                    Files.deleteIfExists(tmp);
                }
            }

            while (a.current != null) a.advance();
            while (b.current != null) b.advance();
            out.flush();
            return matches;
        }
    }

    private static String lines(int[] values) {
        StringBuilder sb = new StringBuilder();
        for (int v : values) sb.append(v).append('\n');
        return sb.toString();
    }

    private static String runSet(
            String a, String b, Operation op) throws IOException {
        StringWriter out = new StringWriter();
        writeSetOperation(new StringReader(a),
            new StringReader(b), out, op);
        return out.toString();
    }

    private static String pretty(String text) {
        String normalized = text.replace("\r\n", "\n").strip();
        if (normalized.isEmpty()) return "[]";
        String[] parts = normalized.split("\n");
        int[] nums = new int[parts.length];
        for (int i = 0; i < parts.length; i++) {
            nums[i] = Integer.parseInt(parts[i]);
        }
        return Arrays.toString(nums);
    }

    private static String rowLines(List<Row> rows) {
        StringBuilder sb = new StringBuilder();
        for (Row row : rows) {
            sb.append(row.key()).append('\t')
                .append(row.payload()).append('\n');
        }
        return sb.toString();
    }

    private static String naiveJoin(
            List<Row> left, List<Row> right) {
        StringBuilder sb = new StringBuilder();
        for (Row l : left) {
            for (Row r : right) {
                if (l.key() == r.key()) {
                    sb.append(l.key()).append('\t')
                        .append(l.payload()).append('\t')
                        .append(r.payload()).append('\n');
                }
            }
        }
        return sb.toString();
    }

    private static void check(boolean ok, String why) {
        if (!ok) throw new AssertionError(why);
    }

    public static void main(String[] args) throws IOException {
        String a = "-2\n1\n1\n3\n5\n5\n8\n";
        String b = "-2\n-2\n2\n3\n3\n7\n8\n8\n";
        System.out.println(
            "Union distinct: " + pretty(runSet(a,b,Operation.UNION)));
        System.out.println(
            "Intersection distinct: " +
            pretty(runSet(a,b,Operation.INTERSECTION)));
        System.out.println(
            "A minus B: " +
            pretty(runSet(a,b,Operation.LEFT_MINUS_RIGHT)));
        System.out.println(
            "Symmetric difference: " +
            pretty(runSet(a,b,Operation.SYMMETRIC_DIFFERENCE)));

        String left = "1\tA\n1\tB\n2\tC\n4\tD\n";
        String right = "1\tX\n1\tY\n3\tZ\n4\tW\n4\tV\n";
        StringWriter result = new StringWriter();
        long count = sortMergeInnerJoin(
            new StringReader(left), new StringReader(right), result);
        System.out.println("Inner join rows: " + count);
        System.out.println("Join result: " +
            result.toString().replace("\r\n", "\n").strip()
                .replace('\t', ':').replace("\n", " | "));

        System.out.println("Empty intersection: " +
            runSet("1\n", "2\n", Operation.INTERSECTION).isEmpty());

        boolean rejected = false;
        try {
            runSet("2\n1\n", "", Operation.UNION);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "unsorted input was accepted");
        System.out.println("Unsorted input rejected: " + rejected);

        Random rng = new Random(516L);
        for (int trial = 0; trial < 1_400; trial++) {
            int[] x = new int[rng.nextInt(31)];
            int[] y = new int[rng.nextInt(31)];
            for (int i = 0; i < x.length; i++) x[i] = rng.nextInt(17)-8;
            for (int i = 0; i < y.length; i++) y[i] = rng.nextInt(17)-8;
            Arrays.sort(x);
            Arrays.sort(y);

            TreeSet<Integer> leftSet = new TreeSet<>();
            TreeSet<Integer> rightSet = new TreeSet<>();
            for (int v : x) leftSet.add(v);
            for (int v : y) rightSet.add(v);

            TreeSet<Integer> union = new TreeSet<>(leftSet);
            union.addAll(rightSet);
            TreeSet<Integer> intersect = new TreeSet<>(leftSet);
            intersect.retainAll(rightSet);
            TreeSet<Integer> minus = new TreeSet<>(leftSet);
            minus.removeAll(rightSet);
            TreeSet<Integer> sym = new TreeSet<>(union);
            sym.removeAll(intersect);

            String ls = lines(x), rs = lines(y);
            check(pretty(runSet(ls,rs,Operation.UNION))
                    .equals(union.toString()), "union trial "+trial);
            check(pretty(runSet(ls,rs,Operation.INTERSECTION))
                    .equals(intersect.toString()), "intersect trial "+trial);
            check(pretty(runSet(ls,rs,Operation.LEFT_MINUS_RIGHT))
                    .equals(minus.toString()), "minus trial "+trial);
            check(pretty(runSet(ls,rs,Operation.SYMMETRIC_DIFFERENCE))
                    .equals(sym.toString()), "sym trial "+trial);
        }

        for (int trial = 0; trial < 350; trial++) {
            List<Row> ls = new ArrayList<>();
            List<Row> rs = new ArrayList<>();
            int na = rng.nextInt(21), nb = rng.nextInt(21);
            for (int i = 0; i < na; i++) {
                ls.add(new Row(rng.nextInt(9)-4, "L"+i));
            }
            for (int i = 0; i < nb; i++) {
                rs.add(new Row(rng.nextInt(9)-4, "R"+i));
            }
            ls.sort(Comparator.comparingInt(Row::key));
            rs.sort(Comparator.comparingInt(Row::key));

            StringWriter out = new StringWriter();
            long pairs = sortMergeInnerJoin(
                new StringReader(rowLines(ls)),
                new StringReader(rowLines(rs)), out);
            String expected = naiveJoin(ls,rs);
            String actual = out.toString().replace("\r\n", "\n");
            check(actual.equals(expected), "join trial "+trial);
            check(pairs == expected.chars()
                    .filter(c -> c == '\n').count(), "count trial "+trial);
        }
        System.out.println("Set operations random oracle: 1400 PASS");
        System.out.println("Join random oracle: 350 PASS");
    }
}
```

### 13.1. Compile and Run

```bash
javac -encoding UTF-8 ExternalSortedMergeDemo.java
java ExternalSortedMergeDemo
```

**Stdout with the program's sample data and seed:**

```text
Union distinct: [-2, 1, 2, 3, 5, 7, 8]
Intersection distinct: [-2, 3, 8]
A minus B: [1, 5]
Symmetric difference: [1, 2, 5, 7]
Inner join rows: 6
Join result: 1:A:X | 1:A:Y | 1:B:X | 1:B:Y | 4:D:W | 4:D:V
Empty intersection: true
Unsorted input rejected: true
Set operations random oracle: 1400 PASS
Join random oracle: 350 PASS
```

### 13.2. Walkthrough of Key Code Parts

**`DistinctCursor`:** reads integers one by one, checks the new value is no smaller than `previousRaw`, and skips occurrences equal to `previousDistinct`. Handles all negative numbers and `int` edge values. Sets `current=null` at EOF.

**`writeSetOperation`:** three branches (`a<b`, `b<a`, `a=b`) match the set semantics table. When one side finishes, the loop still advances the remaining side to validate sortedness across the entire file. `BufferedWriter` is flushed while output stays open; the caller manages the output stream.

**`RowCursor`:** parses exactly one tab and verifies `key` is nondecreasing; payloads contain no tab/newline and may be empty. Splitting by tab avoids calling `trim()`, which could silently alter payloads.

**`sortMergeInnerJoin`:** on a matching key, writes the right group to a temp file. Each left row re-scans that temp file and emits all pairs. `finally` deletes the temp file even on failure. `matches` uses `long` and `Math.addExact` to catch pair-count overflow.

**Oracles:** `TreeSet` independently computes all four set operations on small inputs; nested loops compute join pairs independently. Both oracles are structurally distinct from merge pointers, catching duplicate, EOF, and comparison bugs.

The program checks **1,400 random key-stream pairs** across the four set operations and **350 random relation pairs** against the nested-loop oracle. Tiny tests use `StringReader`/`StringWriter` for line/byte comparisons; production uses buffered file readers/writers without materializing whole datasets.

### 13.3. Demo Limitations

The program does not sort inputs automatically, perform outer joins, handle NULLs, parse CSV/TSV with complex quoting/escaping, guarantee atomic writes, or enforce line-length limits. Production use requires size validation, comparator/collation alignment, temp file quotas, failure-safe output handling on `IOException`, and monitoring runtime for keys producing giant Cartesian products.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Loading both files into a `HashSet` | Exceeds RAM | Sequential merge on sorted data |
| Using two pointers on unsorted inputs | Missed keys or wrong order | External sort first or switch algorithms |
| Confusing DISTINCT with ALL | Missing or extra occurrences | Specify bag vs. set semantics upfront |
| Emitting a key multiple times in distinct intersection | Violates set semantics | Skip adjacent duplicates |
| Advancing only one pointer when a=b | Repeated outputs or infinite loop | Emit/handle then advance both |
| Emitting only one pair when a=b in join | Drops pairs in duplicate-key groups | Emit group Cartesian product |
| Assuming join is always O(N_A+N_B) | Misses quadratic J | Account for O(N_A+N_B+J) |
| Collecting a large key group in a `List` | Out of memory | Spool to a temporary file |
| Forgetting to delete spool on `IOException` | Disk space leak | `try-with-resources` + `finally` |
| Omitting output I/O | Underestimates throughput cost | Include Z/B or J/B |
| Comparing ints via subtraction | Integer overflow | Use `Integer.compare` |
| Two files sorted by different comparators | Breaks merge invariant | Align sort and equality rules |
| Not checking tail after intersection finishes | Skips malformed trailing data | Drain both streams in strict mode |
| Assuming SQL JOIN guarantees ORDER BY | Order depends on execution plan | Add explicit `ORDER BY` if needed |
| Treating NULL as an `int` | Violates three-valued logic | Define explicit null policy |
| Overwriting a source file while reading it | Corrupts unread input | Write output to a separate file |
| Treating partial output as success | Data loss/corruption | Atomic publish/rollback |
| Using `StringWriter` for huge outputs | Holds full result in RAM | Use a streaming `Writer` |
| Assuming B records/block for arbitrary lines | Ignores variable record length | Measure bytes and max record size |
| K-way merging more runs than buffers allow | Poor I/O efficiency | Cap fan-in, use multiple passes |
| Ignoring sensitive data in temp files | Data exposure | Apply permissions, wipe, encryption |

## 15. Practice Exercises with Answers

**Exercise 1.** Why do sorted inputs enable intersecting two sets in O(N)? *Answer:* both heads only move forward and each line is read once.

**Exercise 2.** When a<b in intersection, which side advances? *Answer:* A, because unread B contains only values ≥b>a.

**Exercise 3.** A=[1,1,3], B=[1,2,3,3]. What is UNION DISTINCT? *Answer:* [1,2,3].

**Exercise 4.** With the same data, what is INTERSECTION DISTINCT? *Answer:* [1,3].

**Exercise 5.** What is A MINUS B DISTINCT? *Answer:* empty.

**Exercise 6.** What is B MINUS A DISTINCT? *Answer:* [2].

**Exercise 7.** What is A △ B DISTINCT? *Answer:* [2].

**Exercise 8.** For key x with c_A=4, c_B=3, how many appear in UNION ALL? *Answer:* 7 occurrences.

**Exercise 9.** What about INTERSECT ALL? *Answer:* min(4,3)=3 occurrences.

**Exercise 10.** What about A EXCEPT ALL B? *Answer:* 1 occurrence.

**Exercise 11.** For the same key, A has two rows and B has three rows. How many rows in INNER JOIN? *Answer:* 6.

**Exercise 12.** Can a join be larger than its inputs? *Answer:* yes, up to N_A·N_B when all keys match.

**Exercise 13.** Why cannot J rows be emitted in O(N) when J is huge? *Answer:* writing the output alone has lower bound Ω(J).

**Exercise 14.** With B records/block, roughly how much I/O to read N inputs sequentially? *Answer:* O(ceil(N/B)).

**Exercise 15.** Why add Z/B to I/O cost? *Answer:* results must be written out to disk/stream.

**Exercise 16.** When a join group exceeds RAM, what is an example strategy? *Answer:* spool the right group to a temporary file and re-read it.

**Exercise 17.** Does core memory of a spooled join grow with group row count? *Answer:* no, not with group row count; only buffers and max line length apply.

**Exercise 18.** What determines maximum spool disk space? *Answer:* the largest matched right group.

**Exercise 19.** Is spooling needed when two heads do not match? *Answer:* no.

**Exercise 20.** If only pair count is needed for a join, how should it be computed? *Answer:* count rows a_x, b_x per group and accumulate a_x·b_x.

**Exercise 21.** Does the demo's sort-merge join directly support outer joins? *Answer:* no, the code implements inner join only.

**Exercise 22.** Does SQL JOIN guarantee output order without ORDER BY? *Answer:* no.

**Exercise 23.** Why avoid comparing ints via `a−b`? *Answer:* subtraction can overflow.

**Exercise 24.** If one file is sorted lexicographically as String and the other numerically, will merge work? *Answer:* no, comparators are inconsistent.

**Exercise 25.** In SQL, does NULL match under standard equality? *Answer:* no, it evaluates to UNKNOWN.

**Exercise 26.** What is the time complexity of k-way heap merge over N rows and k runs? *Answer:* O(N log k).

**Exercise 27.** How many heads does k-way merge keep? *Answer:* O(k).

**Exercise 28.** If RAM lacks buffers for all k runs at once, what should be done? *Answer:* reduce fan-in and merge across multiple passes.

**Exercise 29.** Is UNION ALL by concatenation always sorted? *Answer:* no; requires max(A)≤min(B) or merging.

**Exercise 30.** Why must an unsorted file trigger an error? *Answer:* reasoning that skips smaller keys is invalidated.

**Exercise 31.** Why use `TreeSet` as the distinct oracle? *Answer:* it is independent of pointer-merge logic and handles set membership directly.

**Exercise 32.** Why use nested loops as the join oracle? *Answer:* it enumerates all pairs independently of group-by-group processing.

**Exercise 33.** Is the `StringWriter` used in the demo suitable for huge joins? *Answer:* no, it buffers the entire result in RAM.

**Exercise 34.** If the temp file hits a quota limit, should the join be considered complete? *Answer:* no, throw `IOException` and clean up incomplete output.

**Exercise 35.** What should be done when payloads contain tabs or newlines? *Answer:* use a format with escaping/quoting or an appropriate parser.

**Exercise 36.** Why must records be sorted under the exact same null/collation policy? *Answer:* so head comparisons accurately reflect join equality and ordering.

## 16. Checklist and Conclusion

Verify the sorted-input precondition; distinguish DISTINCT vs. ALL and join types; align comparators, encodings, and NULL policies; handle duplicates per operator semantics; budget temp file and output capacity; track block I/O, max record size, and k-way buffers; ensure resources close cleanly and failed outputs are never published as complete; test with oracles on empty inputs, duplicate keys, negative keys, and unsorted inputs.

**Union and intersection on two sorted streams** simply advance sequential read pointers in O(N_A+N_B) time, small memory, and linear block I/O. **Sort-merge join** likewise exploits order while emitting every pair of equal-key groups; output size J can be huge, so accurate bounds must include O(J). Spooling to temporary files keeps large key groups out of RAM in exchange for extra I/O and file lifecycle management. In every case, **duplicate semantics and the sorted precondition** govern correctness before any performance optimization.
