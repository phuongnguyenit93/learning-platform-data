# Recursion Depth, the Call Stack, and Choosing the Right Algorithm

Recursion is a natural way to express many algorithms: solving a problem using the results of smaller subproblems. In functional programming, it also helps describe inductive data, compose computations, traverse trees, and write functions that avoid mutating external state. However, **each ordinary recursive function call in Java still consumes execution resources**. A mathematically correct algorithm can hit `StackOverflowError` before finishing real-world data.

This lesson belongs to the **Performance and Resources** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We do not treat "recursion vs. loops" as a style debate. Technical decisions must be based on **call depth**, **time complexity**, **retained memory**, **data characteristics**, **input bounding capability**, and **the JVM's operational contract**.

After this lesson, you will be able to:

- Explain **call stack**, **stack frame**, **recursion depth**, and why `StackOverflowError` occurs.
- Distinguish **call depth** from **operation count**, as well as **stack** memory from **heap** memory.
- Compute depth bounds for linear recursion, recursion on balanced/skewed trees, and divide-and-conquer algorithms.
- Understand why **tail recursion is not guaranteed by Java to optimize into a loop**.
- Convert algorithms that may encounter overly deep trees/lists to **loops** or **explicit stacks**.
- Compare recursion, dynamic programming, DFS/BFS, binary search, and sorting options.
- Write tests and plan performance measurements without relying on a "magic" stack threshold.

## 1. Correct Recursion Can Still Fail to Finish

Consider a function summing integers from `1` to `n`:

```java
static long sumTo(long n) {
    if (n == 0L) {
        return 0L;
    }

    return Math.addExact(n, sumTo(n - 1L));
}
```

This code only illustrates recursive shape. It does **not** check `n < 0`, can recurse very deeply, and can overflow `long`.

For `n = 4`, the call chain can be visualized as:

```text
sumTo(4)
  └── needs sumTo(3)
        └── needs sumTo(2)
              └── needs sumTo(1)
                    └── sumTo(0) = 0
              ← result 1
        ← result 3
  ← result 6
← result 10
```

At the deepest point, calls `sumTo(4)`, `sumTo(3)`, ..., `sumTo(0)` are all waiting for results. The JVM must hold execution information for those calls on the thread's **call stack**.

If `n` is too large, nested calls grow with `n`. The program can run out of stack space **even when the arithmetic sum still fits in `long`**.

A non-recursive version:

```java
static long sumToIterative(long n) {
    if (n < 0L) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    long sum = 0L;

    for (long i = 1L; i <= n; i++) {
        sum = Math.addExact(sum, i);
    }

    return sum;
}
```

The loop version uses a fixed number of local variables and creates no additional recursive call per value. The example's purpose is comparing **call-stack usage**, not recommending this loop when `n` is huge. When only summing `1..n`, an arithmetic formula can be faster if implemented with proper overflow checks.

## 2. What Are the Call Stack and Stack Frames?

Each Java thread has its **own execution stack**. When calling a method, the JVM typically needs a *frame* holding information required for that call, such as:

- Relevant local variables and parameters.
- Intermediate values used in computation.
- Location and metadata to resume execution after the call.
- Data supporting bytecode execution and method call management.

A conceptual model:

```mermaid
flowchart TB
    A["Frame: sumTo(0)"] --> B["Frame: sumTo(1)"]
    B --> C["Frame: sumTo(2)"]
    C --> D["Frame: sumTo(3)"]
    D --> E["Frame: sumTo(4)"]
    E --> F["External caller"]
```

In reality, the JVM/JIT may optimize execution and frame sizes; the diagram does not represent a mandatory physical memory layout.

When a method returns, its frame is popped off the stack. During recursion, **multiple frames of the same method** can exist simultaneously.

### 2.1. How Does the Stack Differ from the Heap?

| Aspect | Call Stack | Heap |
| --- | --- | --- |
| Primary role | Per-thread call and execution state | Allocated objects, arrays, and data structures |
| Who uses it? | Each thread has its own stack | Multiple threads can reference objects together |
| During deep recursion | May need more frames proportional to depth | May allocate more data, memo, or explicit stack |
| On resource exhaustion | Can throw `StackOverflowError` | Can throw `OutOfMemoryError` or GC pressure |
| Treat as a complete substitute? | No | No |

An `ArrayDeque` used as an explicit stack typically stores its data structure on the **heap**, yet **using the heap is not free**. It reduces reliance on call-stack depth in exchange for manually managing elements/state frames; if too much data is kept, the heap can exhaust too.

### 2.2. There Is No Universal Safe Recursion Threshold

You might hear advice like "Java handles 10,000 recursive calls fine" or "by default it only survives 1,000". Neither is **a portable contract**.

Maximum depth before stack overflow depends on:

- Thread/JVM stack configuration, which can be affected by `-Xss`.
- Operating system, architecture, and runtime.
- Frame sizes of methods along the call path.
- Compiled/JIT code, inlining, and specific optimizations.
- Other methods already on the stack before entering recursion.
- Thread creation mechanism and deployment environment.

Therefore, do not write business rules like "allow depth ≤ 5,000 because it ran on the developer's machine". Set limits based on **data specifications and system resource budgets**.

## 3. Two Different Quantities: Time and Recursion Depth

An algorithm can process `n` elements without necessarily needing `n` frames simultaneously.

When analyzing an algorithm, separate:

- **Time `T(n)`:** total processing steps when input size is `n`.
- **Call depth `D(n)`:** maximum number of recursive frames active simultaneously.
- **Auxiliary space `S(n)`:** extra structures such as temp arrays, caches, queues, explicit stacks; a complete accounting must also include the call stack.
- **Output size:** the result itself may need `O(n)` memory even if the algorithm uses only a few temporary variables.

An orientation table:

| Algorithm | Typical Time | Call Stack Depth | Condition |
| --- | --- | --- | --- |
| Recursive linear sum | `O(n)` | `O(n)` | Reduces `n` by 1 each step |
| Iterative linear sum | `O(n)` | `O(1)` | No recursive calls |
| Recursive binary search | `O(log n)` | `O(log n)` | Halves interval each step |
| Recursive tree traversal | `O(n)` | `O(h)` | `h` is tree height |
| Naive recursive Fibonacci | `O(φ^n)` (approx.) | `O(n)` | Recomputes overlapping subproblems |
| Balanced-partition Quicksort | `O(n log n)` | `O(log n)` | Pivot gives roughly even partitions |
| Heavily skewed Quicksort | `O(n²)` | `O(n)` in standard recursive form | Pivot puts nearly all elements in one branch |
| Top-down merge sort | `O(n log n)` | `O(log n)` | Also has temporary array cost depending on implementation |

`φ ≈ 1.618` is the golden ratio. This is an asymptotic model, not an exact timing figure for your machine.

**Do not equate `O(n)` time with `O(n)` stack.** A loop scanning `n` elements uses `O(1)` frames, whereas a divide-and-conquer algorithm can process all `n` elements while nesting only `O(log n)` calls.

## 4. Three Conditions for Meaningful Recursion

Clear recursion usually has three parts.

### 4.1. Base Case

When the problem is small enough, the result is determined without recursing further:

```java
if (n <= 1) {
    return 1;
}
```

### 4.2. Progress Toward the Base Case

Each subcall must move closer to termination:

```java
factorial(n - 1);
```

If `n` is negative or fails to decrease, a call may never reach the base case. Thus you must **define the valid input domain**, not merely add an `if` line.

### 4.3. Combine Rule

The larger problem's result is computed from the subproblems' results:

```java
return Math.multiplyExact(
        n,
        factorial(n - 1)
);
```

In functional-style design, calls can use immutable inputs and return new results. This helps prove correctness by induction, yet **does not eliminate the resource cost of method calls**.

A function is considered pure if identical valid inputs yield identical outputs and produce no side effects. Purity concerns **semantics**, not guaranteeing shallow stack depth or good complexity.

## 5. Example: Factorial and the Limits of long

Factorial is defined as:

\[
0! = 1,\qquad n! = n \cdot (n-1)!\quad (n\ge 1)
\]

This is a naturally recursive structure. However, `long` can only hold factorials up to `20!`; `21!` exceeds `Long.MAX_VALUE`.

A Java 17 version with domain validation:

```java
public final class FactorialExamples {
    private FactorialExamples() {}

    private static void validate(int n) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                    "n must be between 0 and 20"
            );
        }
    }

    static long recursive(int n) {
        validate(n);

        if (n <= 1) {
            return 1L;
        }

        return Math.multiplyExact(n, recursive(n - 1));
    }

    static long iterative(int n) {
        validate(n);

        long result = 1L;

        for (int i = 2; i <= n; i++) {
            result = Math.multiplyExact(result, i);
        }

        return result;
    }

    public static void main(String[] args) {
        System.out.println(recursive(5)); // 120
        System.out.println(iterative(5)); // 120
        System.out.println(iterative(20)); // 2432902008176640000
    }
}
```

### 5.1. Analysis

With `n` in the bounded domain:

| Version | Time | Extra Call Stack | Notes |
| --- | --- | --- | --- |
| `recursive` | `O(n)` | `O(n)` | Easy to read against inductive definition |
| `iterative` | `O(n)` | `O(1)` | One call frame; no recursive chain |

In this code `n ≤ 20`, so **both are safe with very small depth**. Converting to a loop here is not because `recursive(20)` is dangerous, but to learn how to handle cases where **a small depth bound is not guaranteed**.

If larger `n!` values are needed, `BigInteger` solves **arithmetic overflow**, yet **does not** solve stack overflow in the linear recursive version.

```java
import java.math.BigInteger;

static BigInteger factorialBig(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    BigInteger result = BigInteger.ONE;

    for (int i = 2; i <= n; i++) {
        result = result.multiply(BigInteger.valueOf(i));
    }

    return result;
}
```

In this version, the number of local variables is fixed, yet the bit size of `BigInteger` **grows with the result**. Do not write "`O(1)` total memory" for an algorithm constructing huge numbers just because the loop adds no stack frames.

## 6. Tail Recursion Is Not Guaranteed to Optimize in Java

A recursive call is a **tail call** when it is the final operation of its branch, with no computation remaining after the subcall returns.

**Non-tail** recursion:

```java
static long factorialRegular(int n) {
    if (n <= 1) {
        return 1L;
    }

    return Math.multiplyExact(n, factorialRegular(n - 1));
}
```

After `factorialRegular(n - 1)` returns, it must still multiply by `n`, so the calling method must retain state to finish computing.

**Tail** recursion with an accumulator:

```java
static long factorialTail(int n, long accumulated) {
    if (n == 0) {
        return accumulated;
    }

    return factorialTail(
            n - 1,
            Math.multiplyExact(accumulated, n)
    );
}
```

Algorithmically, if a runtime supports **tail-call optimization (TCO)**, a tail call can execute by reusing the frame instead of pushing a new one. However:

> **Java/JVM does not guarantee tail-recursion optimization in its language semantics.** Do not assume a tail-recursive method will run with `O(1)` call stack on every JVM.

Therefore, on Java, `factorialTail` can still require `O(n)` stack and overflow when depth is too large. Even if the JIT optimizes certain cases, that is not a contract for building reliable systems.

### 6.1. A Loop Is a More Certain Transformation

An accumulator can be converted into loop state:

```java
static long factorialLoop(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("n out of range");
    }

    long accumulated = 1L;

    while (n > 0) {
        accumulated = Math.multiplyExact(accumulated, n);
        n--;
    }

    return accumulated;
}
```

This actively removes the recursive call chain. Some languages or compilers provide stronger tail-call optimization support; that **should not be generalized to Java 17**.

### 6.2. Trampolines Are an Option with Trade-offs

Another technique represents the next computation step as a value/lambda and uses a loop to "bounce" through steps (*trampoline*). It can reduce stack depth by moving execution progress onto heap objects.

However, a trampoline can:

- Create extra objects/closures, causing memory allocation and GC pressure.
- Make code and stack traces harder to read.
- Wrap simple business code in heavy abstractions.

When a clear loop or a better algorithm is available, do not pick a trampoline just to keep the appearance that "everything must be recursive".

## 7. Linear Depth vs. Logarithmic Depth

The most important distinction is **how much each step reduces the problem**.

### 7.1. Reducing by One Unit

```java
solve(n) -> solve(n - 1)
```

There are roughly `n` call levels. Hence `D(n) = O(n)`.

### 7.2. Reducing by Half

```java
solve(n) -> solve(n / 2)
```

Depth is approximately:

\[
D(n)=1+D(\lfloor n/2\rfloor)=O(\log n)
\]

With `n` around one million elements, halving takes only around twenty steps. This number illustrates logarithmic growth; it is not a claim that a frame always has a fixed size on every runtime.

### 7.3. Splitting into Two Subproblems

```text
solve(n)
  ├── solve(n/2)
  └── solve(n/2)
```

If the left branch finishes before moving to the right branch, **not all frames of both branches sit on the call stack at once**. Depth can remain `O(log n)` when the recursion tree is balanced, even though the total number of calls is larger.

This also explains why **multi-branch recursion does not automatically have stack depth equal to the total nodes in the call tree**. You must analyze **the deepest active path at one time**.

## 8. Trees: Height Determines Recursion Depth

A tree with `n` nodes can be balanced or heavily skewed.

<text color="secondary">Two-case model:</text>

```text
Nearly balanced tree:             Single-branch tree:

          1                         1
       /     \                      |
      2       3                     2
     / \     / \                    |
    4   5   6   7                   3
                                    |
                                    4
                                    |
                                    5
```

Let `h` be **the number of nodes on the path from root to deepest leaf**:

- Balanced trees with bounded branching factor typically have `h = O(log n)`.
- Trees degenerated into chains have `h = O(n)`.
- A recursive depth-first traversal has call depth `O(h)`, not always `O(log n)`.

This is why **input shape** matters so much. A nearly balanced dataset in development can turn into a tree tens of thousands of levels deep when receiving external data.

### 8.1. A Natural Tree Traversal Function

Suppose a node has a value and a list of child nodes:

```java
record Node(int value, List<Node> children) {
    Node {
        children = List.copyOf(children);
    }
}
```

Recursive sum function:

```java
static long sumRecursive(Node root) {
    long total = root.value();

    for (Node child : root.children()) {
        total = Math.addExact(total, sumRecursive(child));
    }

    return total;
}
```

At each visited node, we add the sums of its subtrees. If the tree is valid, acyclic, and every node is processed once, time is `O(n)` and **call stack is `O(h)`**.

If real data can be a **graph with cycles**, this recursive approach is no longer safe and may fail to terminate. You then need a visited-node tracking rule. Tree problems and graph problems must not be conflated.

## 9. Traversing Deep Trees Using an Explicit Stack

If `h` can be large without a reliable bound, we can turn recursive frames into **program-controlled data frames**.

A simple approach pushes all children onto an `ArrayDeque<Node>`. However, if a tree has **one root node with vastly many children**, the worklist could hold nearly `n` nodes at once. Therefore, to demonstrate an approach close to `O(h)` auxiliary memory, we use **iterator frames**: holding only the traversal state of **each level along the current path**.

### 9.1. Complete Java 17 Program

Save the code as `DeepTreeTraversalDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public class DeepTreeTraversalDemo {

    record Node(int value, List<Node> children) {
        Node {
            Objects.requireNonNull(children, "children");
            children = List.copyOf(children);
        }
    }

    // Suitable only when tree height has a safe bound.
    static long sumRecursive(Node node) {
        long result = node.value();

        for (Node child : node.children()) {
            result = Math.addExact(result, sumRecursive(child));
        }

        return result;
    }

    // A data frame replacing a Java call frame.
    record Frame(Iterator<Node> remainingChildren) {}

    // Deep traversal without creating a recursive call chain.
    static long sumIterative(Node root) {
        Objects.requireNonNull(root, "root");

        long total = root.value();
        Deque<Frame> stack = new ArrayDeque<>();

        stack.push(new Frame(root.children().iterator()));

        while (!stack.isEmpty()) {
            Frame current = stack.peek();

            if (!current.remainingChildren().hasNext()) {
                stack.pop();
                continue;
            }

            Node child = current.remainingChildren().next();
            total = Math.addExact(total, child.value());

            stack.push(new Frame(child.children().iterator()));
        }

        return total;
    }

    static Node makeChain(int length) {
        if (length <= 0) {
            throw new IllegalArgumentException(
                    "length must be positive"
            );
        }

        Node current = new Node(1, List.of());

        // Build chain from leaf to root using a loop.
        for (int i = 1; i < length; i++) {
            current = new Node(1, List.of(current));
        }

        return current;
    }

    public static void main(String[] args) {
        Node small = new Node(1, List.of(
                new Node(2, List.of()),
                new Node(3, List.of(
                        new Node(4, List.of())
                ))
        ));

        System.out.println(sumRecursive(small)); // 10
        System.out.println(sumIterative(small)); // 10

        Node veryDeep = makeChain(50_000);

        // Do not call sumRecursive on veryDeep:
        // the JVM stack may not tolerate this depth.
        System.out.println(sumIterative(veryDeep)); // 50000
    }
}
```

### 9.2. What Did This Program Solve?

- `Node` is a record; child lists are copied via `List.copyOf` in the constructor. In the example, nodes are built as an **acyclic** tree.
- `sumRecursive` uses one Java frame per level along the call path; depth is `O(h)`.
- `sumIterative` uses **a single method** with a loop; "which child is next" is stored in `Frame` on `ArrayDeque`.
- Each open level holds one iterator, so the explicit worklist size is `O(h)` on a valid tree; `sumIterative`'s own Java call stack does not grow with `h`.
- `makeChain(50_000)` intentionally builds a degenerate tree; the demo does **not** require triggering `StackOverflowError` to prove the point.
- `Math.addExact` exposes `long` overflow instead of silently returning wrong results.

**Trade-off:** The iterative version allocates `Frame` and `Iterator` objects on the heap and must manage traversal state manually. For small trees with controlled height, the recursive version is shorter. For very deep trees or untrusted input data, the iterative version controls stack overflow risk better.

### 9.3. Do Not Confuse O(h) with O(1) Total Memory

Even the iterative algorithm above uses **O(h) data frames on the heap**. Additionally, the tree of `n` nodes itself lives on the heap. We only eliminated **the `h`-deep Java call stack**, not turning the entire traversal into a constant-space computation.

If avoiding holding the whole tree in memory is desired, streaming reads, batch processing, or another storage layout may be needed. Those solutions carry their own I/O and resource contracts.

## 10. Graphs and Cycles: Depth Is Not the Only Problem

A tree has one path from root to each node. General graphs can contain **cycles**, so the rule "each node visits all adjacent nodes" may fail to terminate:

```text
A → B → C
↑       |
└───────┘
```

Graph traversal requires marking visited nodes, or using a strategy matching path requirements.

Example iterative DFS capable of handling cycles:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class GraphTraversalDemo {

    static Set<String> reachable(
            Map<String, List<String>> graph,
            String start
    ) {
        Set<String> visited = new HashSet<>();
        Deque<String> pending = new ArrayDeque<>();

        pending.push(start);

        while (!pending.isEmpty()) {
            String node = pending.pop();

            if (!visited.add(node)) {
                continue;
            }

            for (String neighbor : graph.getOrDefault(
                    node, List.of()
            )) {
                if (!visited.contains(neighbor)) {
                    pending.push(neighbor);
                }
            }
        }

        return visited;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
                "A", List.of("B"),
                "B", List.of("C"),
                "C", List.of("A", "D"),
                "D", List.of()
        );

        System.out.println(reachable(graph, "A").size()); // 4
    }
}
```

Analysis:

- If a graph has `V` vertices and `E` edges, DFS with an adjacency list and `visited` typically takes `O(V + E)` time.
- `visited` needs `O(V)` memory in the worst case.
- The worklist stores unprocessed nodes; in this snippet, it can hold duplicate entries before a node is marked visited, so `pending` memory can grow with edge count in general. Many duplicates can be avoided by marking on push if traversal semantics permit.
- The return type is `Set`, promising no traversal order; the code only needs **the set of reachable nodes**, not a specific DFS order.

Whether recursive or iterative, you must specify **visited** rules, **traversal order**, **memory bounds**, and possibly policies for concurrently mutating data.

### 10.1. DFS and BFS Have Different Trade-offs

| Strategy | Typical Structure | Resource to Watch | Suitable For |
| --- | --- | --- | --- |
| Recursive DFS | Call stack | `O(h)` on trees; can overflow stack | Trees with small/bounded height |
| Iterative DFS | `Deque` on heap | Frontier/visited size | Graphs or deep trees |
| DFS with iterator frames | `Deque<Frame>` | `O(h)` frames on trees | Avoiding deep Java recursion while traversing level-by-level |
| BFS | Queue | Can hold an entire very wide level | Shortest path by edge count in unweighted graphs |

**BFS does not inherently save memory over DFS.** On very wide trees, a BFS queue can be much larger than DFS's deepest path.

If the requirement is finding the shortest path in edge count, BFS has a clear business reason. If merely visiting every node to sum values and tree height is known, DFS can be simpler.

## 11. Fibonacci: Shallower Recursion Does Not Mean Fast

Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)
\]

Direct recursive version:

```java
static long fibonacciNaive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n < 2) {
        return n;
    }

    return fibonacciNaive(n - 1) + fibonacciNaive(n - 2);
}
```

For small `n`, the code closely matches the mathematical definition. Yet each call recomputes overlapping subproblems:

```text
F(5)
 ├─ F(4)
 │   ├─ F(3)
 │   │   ├─ F(2)
 │   │   └─ F(1)
 │   └─ F(2)
 └─ F(3)
     ├─ F(2)
     └─ F(1)
```

`F(3)`, `F(2)`, etc., are recomputed repeatedly. Call stack depth is only about `O(n)`, yet **time is approximately `O(φ^n)`**, which becomes prohibitively expensive as `n` grows.

**Takeaway:** Even when the stack does not overflow, a recursive algorithm can still be unsuitable due to **excessive call counts**.

### 11.1. Memoization: Reduces Time, Does Not Solve Depth

Memoization stores results of already-computed subproblems:

```java
import java.util.HashMap;
import java.util.Map;

static long fibonacciMemo(
        int n,
        Map<Integer, Long> memo
) {
    if (n < 2) {
        return n;
    }

    Long cached = memo.get(n);

    if (cached != null) {
        return cached;
    }

    long value = Math.addExact(
            fibonacciMemo(n - 1, memo),
            fibonacciMemo(n - 2, memo)
    );

    memo.put(n, value);
    return value;
}
```

Within `0 ≤ n ≤ 92`, memoization reduces time from exponential to `O(n)`, yet the initial descent still has **`O(n)` call stack**, while the cache holds `O(n)` entries.

Do not say "using a cache eliminates stack overflow". **Memoization solves redundant recomputation; it does not automatically eliminate deep recursive calls.**

### 11.2. Bottom-Up Dynamic Programming

An iterative version avoids both exponential call counts and deep stacks:

```java
public final class FibonacciIterative {
    private FibonacciIterative() {}

    static long calculate(int n) {
        // F(92) still fits in long; F(93) does not.
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException(
                    "n must be between 0 and 92"
            );
        }

        if (n < 2) {
            return n;
        }

        long previous = 0L;
        long current = 1L;

        for (int i = 2; i <= n; i++) {
            long next = Math.addExact(previous, current);
            previous = current;
            current = next;
        }

        return current;
    }

    public static void main(String[] args) {
        System.out.println(calculate(10)); // 55
        System.out.println(calculate(92)); // 7540113804746346429
    }
}
```

| Solution | Time | Call Stack | Extra Data |
| --- | --- | --- | --- |
| Naive recursion | `O(φ^n)` | `O(n)` | No cache |
| Memoized recursion | `O(n)` | `O(n)` | `O(n)` cache |
| Loop with two `long` vars | `O(n)` | `O(1)` | `O(1)` with fixed-width arithmetic |

To compute Fibonacci for very large `n`, use `BigInteger` or another algorithm such as **fast doubling** whose step count depends on `log n`. However, with `BigInteger`, number size and operation cost grow with `n`; do not misinterpret "`O(log n)` recursive steps" as "`O(log n)` total time and memory" by ignoring big-integer cost.

## 12. Divide and Conquer: When Recursion Is a Reasonable Choice

Recursion should not always be avoided. Many algorithms shrink input size quickly enough that depth stays small.

### 12.1. Binary Search

On an array **sorted in ascending order**, binary search halves the search interval:

```java
static int binarySearchRecursive(
        int[] sorted,
        int target,
        int low,
        int high
) {
    if (low > high) {
        return -1;
    }

    int middle = low + (high - low) / 2;

    if (sorted[middle] == target) {
        return middle;
    }

    if (sorted[middle] < target) {
        return binarySearchRecursive(
                sorted, target, middle + 1, high
        );
    }

    return binarySearchRecursive(
            sorted, target, low, middle - 1
    );
}
```

Each step cuts the remaining interval roughly in half, so:

- Time is `O(log n)`.
- Recursive call stack is `O(log n)`.
- Correctness condition: array is sorted in the order matching the comparison.

An iterative version with `O(1)` call stack:

```java
static int binarySearchIterative(int[] sorted, int target) {
    int low = 0;
    int high = sorted.length - 1;

    while (low <= high) {
        int middle = low + (high - low) / 2;

        if (sorted[middle] == target) {
            return middle;
        }

        if (sorted[middle] < target) {
            low = middle + 1;
        } else {
            high = middle - 1;
        }
    }

    return -1;
}
```

With binary search, both options are easy to understand and have tiny depth; do not claim one version is always faster without measuring on the actual compiler/runtime.

### 12.2. Merge Sort

Merge sort splits an array into two halves, sorts each half, and merges. Call depth is `O(log n)` if always split near half, time is `O(n log n)`, yet it typically needs **`O(n)` temporary array space** in standard array implementations.

Therefore, saying "merge sort uses `O(log n)` memory because recursion depth is log n" is **incomplete**: that is only part of the auxiliary memory; there is also the merge buffer.

### 12.3. Quicksort and the Skewed-Partition Trap

Quicksort can be very fast on many data patterns, yet if pivots repeatedly create a partition of `n - 1` elements and an empty partition:

```text
sort(n)
  └─ sort(n-1)
      └─ sort(n-2)
          └─ ...
```

The algorithm can fall into:

- `O(n²)` time.
- `O(n)` call stack depth if implemented with ordinary recursion on the long branch.

One strategy is **recursing only on the smaller partition and handling the larger partition with a loop**, bounding recursion depth to `O(log n)` even on skewed partitions, while the pivot rule's worst-case time can still be `O(n²)`.

Measures like better pivot selection, randomization, or introspective sort further curb extreme cases. In routine application development, prefer **`Arrays.sort`/`List.sort` and battle-tested libraries** instead of writing a custom quicksort vulnerable to degenerate inputs.

## 13. Streams Are Not an Automatic Cure for Deep Recursion

The Stream API helps express pipelines:

```java
import java.util.stream.LongStream;

long sum = LongStream.rangeClosed(1, 100_000)
        .sum();

System.out.println(sum); // 5000050000
```

This pipeline requires no manual recursion per number. However, **rewriting code to use Streams does not make all operations inside it depth-safe**.

Example:

```java
List<Node> roots = getRoots();

List<Long> totals = roots.stream()
        .map(MyTreeUtils::sumRecursive)
        .toList();
```

This is illustrative code with `Node`, `getRoots`, and `MyTreeUtils` defined by the application. If `sumRecursive` still recurses down an extremely deep tree, **every mapper invocation can still overflow the call stack**. Stream only changes how `roots` are traversed; it does not turn recursive calls inside the mapper into a loop.

### 13.1. Lazy Evaluation and Source Depth

Some Streams can generate data without storing the full list:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> countdown = Stream.iterate(
        5,
        n -> n > 0,
        n -> n - 1
).toList();

System.out.println(countdown); // [5, 4, 3, 2, 1]
```

Yet `toList()` must still hold the entire result, and an infinite Stream without a termination step may not finish.

Tree/graph algorithms sometimes fit a custom `Spliterator` or iterator. That does not remove the need to manage a worklist, visited set, and memory bounds; it only **moves traversal state into another abstraction**.

### 13.2. Does a Parallel Stream Reduce Recursion Depth?

You cannot claim so. If the callback calls a deep recursive function, running across multiple worker threads can create multiple deep call stacks simultaneously. Parallelization does not cure inherent depth, and increases resource pressure.

If a pipeline uses an associative reduction and pure callbacks, parallel execution may fit **sufficiently large problems**. First, however, ensure a correct algorithm, immutable data, safe merging, and an understanding of thread/stack limits.

## 14. StackOverflowError: How Should You Respond?

`StackOverflowError` is a type of `Error`, not a business exception to handle in normal control flow.

In a production application, when encountering stack overflow:

1. **Trace the call chain:** is there accidental mutual recursion, or a cycle in objects/data?
2. **Inspect the data domain:** can trees skew, can inputs create unusual depth, is the data externally controlled?
3. **Check complexity:** is the algorithm doing linear work or repeating subproblems?
4. **Apply a root fix:** fix the base case, switch to a loop, explicit stack, DP, or another algorithm.
5. **Design limits:** enforce valid depth/size limits at boundaries if business rules allow.

**Do not use `catch (StackOverflowError)` as normal control flow** to "try recursion, and if it fails, fall back to a loop". Once the stack is exhausted, the application may lack enough resources to execute recovery reliably, and prior side effects may already have happened.

### 14.1. Why Not Just Increase `-Xss`?

`-Xss` can affect thread stack size, yet:

- It only **shifts the threshold** if the algorithm has unbounded depth.
- Each thread has its own stack; increasing stack size across many threads can significantly raise native memory consumption.
- Behavior and limits also depend on JVM, OS, and environment.
- It does not fix **infinite recursion** or **terrible time complexity**.

Tuning `-Xss` can be useful when the workload is analyzed and has a **clear depth bound**. That is an operational decision requiring testing under real configuration, not a default patch for algorithmic design flaws.

## 15. Many Threads, Many Stacks, and Memory Pressure

In server applications, thread count affects not only CPU but also memory reserved for stacks and other resources.

Suppose each request uses a worker thread and processes a potentially deep tree. If `k` requests concurrently invoke a recursive function on deep trees, the system can have **k simultaneously growing call stacks**.

Diagram:

```text
Thread A: request A → DFS depth hA → many frames
Thread B: request B → DFS depth hB → many frames
Thread C: request C → DFS depth hC → many frames
...
Shared heap: trees, caches, ArrayDeque, results
```

An algorithm that looks fine with one request can hit different limits with hundreds of requests.

Questions to consider:

- How many nodes/levels can one request hold?
- How many concurrent requests can arrive?
- Are thread stacks and native memory budgeted?
- Are there execution timeouts and cancellation mechanisms?
- Must the entire result be constructed in RAM?
- Can pagination, streaming, or batching be used while preserving business invariants?

Even when using loops instead of recursion, a large worklist can increase **heap pressure** and GC activity. No option uses "zero memory"; there are only **different resource consumption profiles**.

## 16. Choosing Algorithms Based on Data and Goals

The decision table below offers guidance, not mechanical rules.

| Problem and Constraints | Option to Consider | Pitfall to Avoid |
| --- | --- | --- |
| Small tree, height strictly bounded | Direct recursion | "Few nodes means shallow"; a chain can still be deep |
| Externally supplied tree/AST, potentially deep | Loop + explicit frames | Heap stack has no limits |
| Graph traversal with cycles | DFS/BFS + visited | Base case alone stops cycles |
| Searching sorted array | Recursive or iterative binary search | Works on unsorted arrays too |
| Recursion roughly halving each step | Divide-and-conquer with `O(log n)` depth | Multi-branch splits mean depth equals n |
| Fibonacci/counting with overlapping subproblems | Memoization or bottom-up DP | Memo alone removes deep stacks |
| Application data sorting | Library sort and proper comparator | Custom quicksort is always fast and safe |
| Associative aggregation | `reduce`/`collect`, consider parallel if measured | Parallel is always faster |
| Long task chain with simple state step | Loop/state machine | Java tail recursion guarantees TCO |
| Very large data not needing full retention | Iterator, streaming, batching | Converting to Stream then `toList` saves RAM |
| Large math on huge integers | `BigInteger` and proper algorithm | Dropping overflow removes all memory cost |

### 16.1. Selection Flowchart

```mermaid
flowchart TD
    A["Problem can use recursion"] --> B{"Max depth proved small?"}
    B -->|Yes| C{"Many overlapping subproblems?"}
    C -->|Yes| D["Memoization / DP"]
    C -->|No| E["Recursion may fit"]
    B -->|No or unknown| F{"Clear iterative step state?"}
    F -->|Yes| G["Loop / state machine"]
    F -->|No| H["Explicit stack / queue / other algorithm"]
    D --> I["Evaluate time, stack, and heap"]
    E --> I
    G --> I
    H --> I
    I --> J["Test boundary data + measure in practice"]
```

The flowchart suggests a line of reasoning: **unknown maximum depth** is a signal to seriously assess risk, especially with user-controlled data.

## 17. Testing Deep Data Without Deliberately Crashing

A good test suite need not intentionally exhaust the JVM stack on every CI run. You can check:

1. **Correctness on small data:** compare recursive and iterative versions on small trees.
2. **Controlled generated depth:** build chain trees via a loop and run the iterative algorithm.
3. **Bounded resources:** configure test timeouts and control input sizes.
4. **Invariants:** node sums are accurate, source trees are unmutated, visited prevents infinite loops.
5. **Overflow:** test when `long` arithmetic exceeds bounds.
6. **Diverse shapes:** balanced trees, skewed trees, very wide trees, single-node trees.
7. **Cycles:** apply only to graph algorithms with visited tracking; do not feed cycles into pure tree APIs.

### 17.1. JUnit 5: Two Traversals Must Agree on Small Trees

Assuming `DeepTreeTraversalDemo` is in the same test package:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class DeepTreeTraversalDemoTest {

    @Test
    void recursiveAndIterativeAgreeOnSmallTree() {
        var tree = new DeepTreeTraversalDemo.Node(
                10, List.of(
                        new DeepTreeTraversalDemo.Node(
                                20, List.of()
                        ),
                        new DeepTreeTraversalDemo.Node(
                                30, List.of(
                                        new DeepTreeTraversalDemo.Node(
                                                40, List.of()
                                        )
                                )
                        )
                )
        );

        assertEquals(
                DeepTreeTraversalDemo.sumRecursive(tree),
                DeepTreeTraversalDemo.sumIterative(tree)
        );
    }

    @Test
    void iterativeTraversalHandlesDeepChain() {
        var chain = DeepTreeTraversalDemo.makeChain(50_000);

        assertEquals(
                50_000L,
                DeepTreeTraversalDemo.sumIterative(chain)
        );
    }
}
```

The second test **does not call** `sumRecursive` on a 50,000-level tree. Because stack limits depend on the runtime, a test expecting "must throw `StackOverflowError`" is non-portable and can destabilize the entire test process.

### 17.2. Metamorphic Tests on Tree Structures

Once a sum function exists, you can check relationships:

> Permuting the order of a node's subtrees **does not change the sum**, provided summing has no side effects and arithmetic is valid.

Another relationship:

> Adding a leaf node with value `k` must increase the sum by exactly `k`, assuming no overflow and the new node appears only once.

These relations help verify iterative algorithms without manually crafting expected values for every large tree. However, a broken function always returning `0` still passes permutation invariance, so combine with small concrete-expected examples.

## 18. Measuring Performance: What to Measure and How to Avoid False Conclusions

When choosing between recursion and loops, do not rely on a single `System.nanoTime()` run to draw broad conclusions.

Distinguish:

- **Wall-clock latency:** response time for one operation.
- **Throughput:** work completed within an interval.
- **CPU usage:** actual compute cost.
- **Call-stack depth:** deepest call chain.
- **Heap allocation:** objects/data frames created.
- **GC pressure:** garbage collection cost.
- **Peak memory and native memory:** especially with many threads.
- **Error rate and tail latency:** under unusual data or concurrent load.

### 18.1. Why Java Microbenchmarks Easily Mislead

Confounding factors:

- JIT warmup and compilation tiers.
- Dead-code elimination if results go unused.
- Constant folding on overly trivial data.
- GC, CPU frequency scaling, caches, thermal throttling.
- Data not reflecting production ratios of balanced vs. skewed trees.
- Benchmarks mixing **input construction** time with **traversal** time.
- Multiple threads or background processes affecting runs.

For serious microbenchmark comparisons, consider **JMH** with properly constructed inputs and consumed outputs. Measurements only apply to the tested **JDK version, configuration, workload, and environment**.

### 18.2. Sound Verification Methodology

1. Establish **algorithm correctness** via unit/property/metamorphic tests.
2. Analyze `T(n)`, `D(n)`, and memory structure before measuring.
3. Prepare at least three data shapes: **balanced**, **deeply degenerate**, **very wide**.
4. Separate **input construction** measurement from **input processing** measurement.
5. Record JDK, JVM options, CPU, thread count, and dataset.
6. Measure latency/throughput, allocations, and peak memory; use profiler/JFR when needed.
7. Evaluate operational limits under concurrent load, not just single-run execution time.

Do not increase `-Xss` and call that "optimizing the algorithm", or shrink test depths enough to hide every problematic case.

## 19. Common Reasoning Errors

**"Pure functions do not cause stack overflow."** False. Pure functions can still recurse too deeply, loop infinitely, or consume too much memory.

**"`O(n)` time complexity means `O(n)` call stack."** False. A loop can use `O(1)` call stack.

**"Tail recursion in Java is definitely optimized."** False. There is no tail-call optimization guarantee to rely on when setting resource bounds.

**"Memoization makes recursive Fibonacci both fast and stack-free."** False. It reduces recomputed subproblems but can still retain `O(n)` frames.

**"A tree with many nodes must be deep."** Not necessarily. A balanced tree has small height relative to node count; degenerate trees have linear height.

**"Iterative DFS uses `O(1)` total memory."** False. The worklist or iterator frames sit on the heap and can grow with the data structure.

**"BFS always uses less memory than DFS."** False. BFS can hold an entire very wide level.

**"Switching to Streams eliminates recursion."** False. Custom mappers or collectors can still recurse.

**"Running parallel divides recursion depth across threads."** No such contract exists. Each worker still has its own stack and may process a very deep input.

**"When `StackOverflowError` occurs, catch it and retry."** Do not use resource-exhaustion `Error`s as normal business flow; fix depth and resource ownership.

**"Increasing `-Xss` is a safe, zero-cost fix."** False. The threshold may shift, yet per-thread memory cost and operational risk change too.

**"`BigInteger` also solves stack overflow."** False. It addresses numeric representation limits, not recursive calling mechanics.

**"Quicksort always has `O(log n)` stack."** False for standard recursive implementations under badly skewed partitions; inspect the algorithm and how the larger branch is handled.

**"`O(log n)` call depth means total auxiliary memory is also `O(log n)`."** False if the algorithm also holds temporary arrays, caches, or large outputs.

**"A test overflowing the stack on machine A must fail at that exact depth on machine B."** False. Limits depend on JVM and configuration; never treat a specific call count as an API contract.

## 20. Applied Exercises

### Exercise 1 — Determining Depth and Time

Given:

```java
static int count(int n) {
    if (n == 0) return 0;
    return 1 + count(n - 1);
}
```

Determine `T(n)` and `D(n)` for `n ≥ 0`. Write an iterative version with the same result, add a negative-input policy, and explain why negative inputs prevent the original from reaching the base case.

**Hint:** `T(n) = O(n)`; `D(n) = O(n)`; loop uses `O(1)` call stack.

### Exercise 2 — Tail Recursion and Java

Given `factorialTail(n, acc)`. Is it tail recursive? Does Java 17 promise to turn it into a loop? If not, rewrite using `while` and state the `long` limit at `20!`.

### Exercise 3 — Two Trees with the Same Node Count

One tree has `2^20 - 1` nodes and is nearly balanced; another tree is a chain with the same node count. Compare height and recursive DFS call-stack usage. Why is using node count to infer safe depth wrong?

### Exercise 4 — Very Wide Tree

One root has one million leaf children. Compare:

1. Recursive DFS.
2. Iterative DFS pushing all children onto `Deque<Node>`.
3. Iterative DFS using iterator frames like `DeepTreeTraversalDemo`.
4. BFS using a queue.

Analyze overall `O(n)` time and **frontier size** for each approach. Which option can use less auxiliary memory when height is only 2?

### Exercise 5 — Fibonacci and Cache

Analyze `F(40)` with naive recursion, memoization, and iterative DP in terms of complexity, **without needing to run a benchmark**. Explain why memoization cuts executed calls yet does not eliminate the initial deep recursion chain.

### Exercise 6 — Cycles in Graphs

Given graph `A → B → C → A`. Why can recursive DFS without `visited` run forever? Write iterative DFS returning the set of reachable nodes; determine complexity in vertices and edges.

### Exercise 7 — Quicksort on Bad Inputs

A quicksort implementation always picks the last element as pivot. On an array already sorted in a matching direction, how skewed can partitions get? State impact on time and call stack, and suggest at least two risk-mitigation strategies.

### Exercise 8 — Binary Search

On an ascending sorted array, write both recursive and iterative binary search. Both take `O(log n)` time, yet how do they differ in call stack? Why is `middle = low + (high - low)/2` safer than `(low + high)/2` for large integer indices?

### Exercise 9 — Streams Do Not Eliminate Recursion

A pipeline:

```java
roots.stream()
     .map(TreeUtils::sumRecursive)
     .toList();
```

is used for user-submitted deep trees. Why can the pipeline still hit `StackOverflowError`? Propose fixing `sumRecursive` or changing data handling; explain why merely adding `parallel()` is not enough.

### Exercise 10 — Safe Depth Testing

Design a JUnit 5 test:

- Compare recursive and iterative on a small tree.
- Build a long chain tree via loop and verify iterative result.
- Check overflow via `Math.addExact`.
- Do not write a test depending on `StackOverflowError` occurring at a fixed depth.

State what data tests should record when run across multiple JDKs/environments.

### Exercise 11 — Changing `-Xss`

A team wants to raise `-Xss` instead of fixing recursive DFS on unbounded-height trees. Analyze native memory cost with many threads and explain why increasing stack is only a temporary aid that does not solve the core risk.

### Exercise 12 — Choosing Algorithms for a Real System

An application reads JSON files representing directory trees where users can create very deeply nested chains. Propose:

1. A policy checking size and depth limits in the parser.
2. A data representation avoiding redundant overhead.
3. A traversal algorithm not relying on deep Java call stacks.
4. Time, memory, and concurrent-request limits.
5. Test suites for balanced trees, deep trees, wide trees, invalid data, and error recovery.

Explain why "using Java records and Streams" alone is insufficient to solve resource issues.

### Self-Check Question

**A recursive algorithm takes `O(n)` time and is a pure function. Can we conclude it is safe for arbitrarily deep inputs?**

**No.** Purity does not determine call-stack usage. You must compute **recursion depth `D(n)`**, check data and runtime limits, and choose a loop, explicit stack, or depth-bounded algorithm if inputs can grow the stack uncontrollably.

## 21. Summary

**Recursion is a tool for expressing algorithms, not an end in itself.** It is especially helpful when data and rules have inductive structure, yet every call must be weighed alongside **call-stack depth** and **accompanying data memory**.

On Java, remember three practical principles:

1. **Separate time, depth, and memory.** An algorithm can be correct and run in `O(n)` time yet still hit `StackOverflowError` because it requires `O(n)` frames. A tree with many nodes can be shallow or extremely deep.
2. **Do not rely on tail-call optimization unpromised by Java.** When input depth is unknown beforehand, consider loops, dynamic programming, iterator frames, or heap worklists, while accounting for the costs of those structures too.
3. **Choose algorithms by input domain and measure properly.** Test balanced/degenerate/wide shapes, verify correctness first, then compare performance and resource budgets on representative workloads.

Functional thinking keeps computational steps well-defined, pure, and composable; performance thinking ensures they **complete within real resource limits**. The two perspectives complement each other: a good design must both be easy to reason about by value and have a concrete plan for **time, stack, heap, and execution lifecycle**.
