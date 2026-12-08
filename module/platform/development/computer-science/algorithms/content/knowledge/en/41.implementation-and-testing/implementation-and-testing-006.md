# Recursion Depth, Stacks, and Iterative Conversion

In many algorithms, recursion offers a natural description: "solve the subproblem," "traverse adjacent vertices," "split the range and merge results." Yet every recursive call must retain **in-progress call state**: parameters, local variables, the continuation point after child calls, and control metadata. That state typically resides on the thread's **call stack**.

When recursion paths grow too deep, a Java program can throw `StackOverflowError`. Safe depth has no single universal constant across all JVMs and functions: it depends on thread stack size, runtime flags, frame size, JIT optimizations, native calls, and the execution environment.

A reliable remedy is **recursion-to-iteration transformation** by managing state manually on an **explicit stack**. However, a faithful conversion is **not** always just swapping the call for a `while` loop: we must preserve execution order before/after child calls, local variables, and termination conditions.

This lesson belongs to **Implementation and Testing** and focuses on:

1. Distinguishing call count, **maximum recursion depth**, call stack size, and overall time complexity.
2. Understanding `StackOverflowError`, deep-recursion hazards, and why Java **does not guarantee** tail-call optimization.
3. Converting **tail recursion** into a loop holding a single state.
4. Converting **recursive DFS** into `ArrayDeque<Frame>` with vertex and **current neighbor index**, preserving **both preorder and postorder identically**.
5. Handling graphs with parallel edges, self-loops, cycles, and unreachable vertices.
6. Proving equivalence via a call-stack simulation invariant; analyzing O(n+m), O(depth), RAM costs, and heap exhaustion risks.
7. Providing a **standalone Java 17+ program** with deterministic stdout, tested across all 512 small directed graphs, 400 random directed graphs, and a **50,000-vertex path traversed only iteratively**.

The goal is not "eliminate recursion at all costs," but **choosing the implementation form matched to data bounds, traversal order, and safety constraints**.

## 1. What Does Recursion Actually Save?

Consider summing integers from 1 to n:

~~~java
static long sumRecursive(int n) {
    if (n == 0) {
        return 0L;
    }
    return n + sumRecursive(n - 1);
}
~~~

For n=4, the call chain is:

~~~text
sumRecursive(4)
    sumRecursive(3)
        sumRecursive(2)
            sumRecursive(1)
                sumRecursive(0)
~~~

At n=0, the function returns 0; prior calls **unwind** in turn to add 1, 2, 3, 4.

While `sumRecursive(4)` waits on `sumRecursive(3)`, the runtime must remember that the child's return value will be **added to 4**. When local variables or loops are present, it must retain their corresponding state too.

A call's **stack frame** typically holds:

- Function parameters.
- Local variables and intermediate values to preserve.
- Control information to resume execution after child calls return.
- Other runtime/JIT-specific details depending on the JVM.

This is a conceptual model, not a claim of a fixed byte-by-byte layout across every JVM.

### Depth Is Not Total Call Count

On a full binary tree with millions of nodes, recursive DFS makes **millions of calls**, yet if tree height is around 20, at most ~21 frames are simultaneously active along any path.

Conversely, a linked list or path graph of n vertices creates **a single recursive chain of length n**, even though each call does only O(1) work.

Therefore:

\[
\boxed{\text{Total calls}\ne\text{maximum call depth}.}
\]

Call count governs **total time**; simultaneous active frames govern **call stack memory** and stack-overflow risk.

## 2. Defining Recursion Depth

**Recursion depth at a moment in time** is the number of active calls in the recursive chain on that thread. By convention, the root call has depth 1; a direct child call has depth 2.

Let \(D\) be the maximum depth. If each frame takes roughly c bytes, a simple model of extra call-stack memory is:

\[
\boxed{O(D)\text{ frames},\quad O(Dc)\text{ bytes}.}
\]

In practice c **is not a universal constant** across methods and environments; stacks also have fixed limits and additional overhead.

Examples:

| Algorithm / Data Shape | Typical Depth | Notes |
|---|---:|---|
| Recursive binary search | O(log n) | Halves domain each step |
| Recursive merge sort | O(log n) | Many total calls, few concurrent frames |
| DFS on balanced tree | O(height)≈O(log n) | When genuinely balanced |
| DFS on degenerate tree | O(n) | Each node has one child |
| DFS on path graph | O(n) | One long chain |
| Quicksort with poor pivots | O(n) worst case | Repeatedly skewed partitions |
| Naive recursive Fibonacci | O(n) | Total call count grows exponentially |
| Backtracking | O(choice-branch length) | Not solution count or total branches |

### Graph Depth Need Not Equal Shortest-Path Distance

In DFS, depth can approach the number of reachable vertices R even when shortest-path distances from the source are small. DFS follows adjacency edge order, not distance layers like BFS.

In a cyclic graph without `visited`, recursion can loop indefinitely; depth is then unbounded by vertex count as intended.

## 3. `StackOverflowError` in Java

When insufficient stack space remains for a new call, Java can throw:

~~~text
java.lang.StackOverflowError
~~~

This is an `Error`, not a routine `Exception`. In production systems, it usually signals unbounded recursion or input depth exceeding the design's capacity.

Common causes:

- Missing **base case**.
- Base case exists, yet arguments do not make progress toward it.
- Two or more functions in **mutual recursion** without progress.
- Deep linear structures: linked lists, skewed trees, path DFS.
- Quicksort with skewed partitions still recursing on the larger side.
- Recursive calls exposed to malicious or pathological input depth.

### No Universal "10,000-Call Safe Threshold"

A method with few locals tolerates a different depth from one carrying heavy state. JVM flags like `-Xss` adjust thread stack size in many runtimes, yet increasing `-Xss` is no substitute for fixing the algorithm, and no universal safe depth applies across all systems.

Worst of all is writing:

~~~java
try {
    recursiveDfs(hugeGraph, source);
} catch (StackOverflowError e) {
    // Continue using partially modified visited, parent, output...
}
~~~

An aborted traversal leaves **partially mutated** state; catching the error neither repairs the result nor lets unfinished frames resume.

**Practical rule:** when potential depth is large without stack guarantees, prefer an appropriate iterative algorithm; if tuning stack size, measure and enforce resource limits explicitly.

## 4. Tail Recursion and the Simplest Conversion

A call is a **tail call** when the child call's result is returned directly without further work afterward.

Example using an accumulator:

~~~java
static long sumTail(int n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(n - 1, acc + n);
}
~~~

Here the recursive call is the final action; once the child returns, the caller has nothing left to compute.

This converts directly into:

~~~java
static long sumIterative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    long acc = 0L;
    long remaining = n;
    while (remaining > 0L) {
        acc = Math.addExact(acc, remaining);
        remaining--;
    }
    return acc;
}
~~~

Loop invariant:

\[
acc+\sum_{i=1}^{remaining}i
=\sum_{i=1}^{n}i.
\]

Initially acc=0 and remaining=n. Each step shifts `remaining` to `remaining-1` while adding the dropped term to `acc`. At remaining=0, `acc` holds the exact sum.

### Does Java Automatically Optimize Tail Recursion?

**You cannot rely on any Java language guarantee of tail-call optimization.** Different JVMs/JITs vary, yet a tail-recursive Java method can still consume call-stack frames proportional to depth.

When the goal is reliably avoiding deep call stacks, **rewrite as a `while` loop** as shown above rather than merely refactoring into tail-recursive syntax.

### How Does Non-Tail Recursion Differ?

~~~java
return n + sumRecursive(n - 1);
~~~

After `sumRecursive(n-1)` returns, **adding `n`** remains pending, so it is **not** a tail call. To convert to a loop, either reformulate using an accumulator or simulate pending additions on an explicit stack.

## 5. General Mindset: Simulating the Call Stack with an Explicit Stack

For non-tail recursion, define a **logical frame** containing:

1. **Call input:** vertex/range/state being solved.
2. **Progress pointer:** which child calls are done and which comes next?
3. **Local variables to retain** after child calls finish.
4. **Return state or accumulated data** for combining results.
5. **Before/after hooks:** work performed on entry, between child calls, or before returning.

Then transition among three actions:

~~~text
ENTER(frame):
    run pre-child actions
    initialize progress pointer

SUSPEND(frame):
    keep current frame on stack
    push child call's frame

RETURN(frame):
    run post-child actions
    pop frame and resume parent frame
~~~

Frames in `ArrayDeque<Frame>` act exactly like active call frames, except they live as **heap objects** managed by the program instead of consuming a Java call-stack frame per vertex.

### Conversion Principle

**Do not store just the call argument — store "how far along the call is."** For a DFS `for`-loop, that is the next neighbor index. For divide-and-conquer, a frame may need phases like "left pending / left returned / right pending / merging."

No single `push/pop` template fits every algorithm without analyzing its state transitions.

## 6. Recursive DFS on a Graph

A graph with adjacency lists `graph[u]`. Basic DFS:

~~~java
static void dfsRecursive(int u, int[][] graph, boolean[] seen,
                         List<Integer> preorder,
                         List<Integer> postorder) {
    seen[u] = true;
    preorder.add(u);

    for (int v : graph[u]) {
        if (!seen[v]) {
            dfsRecursive(v, graph, seen, preorder, postorder);
        }
    }

    postorder.add(u);
}
~~~

Two key moments:

- **Preorder:** record `u` **immediately upon entering** the call.
- **Postorder:** record `u` **after finishing all outgoing edges and child calls**.

Marking `visited` upon **entering** a vertex prevents DFS from cycling on self-loops and cycles.

### Directed Graph Example

~~~text
0 -> [1,2,1]
1 -> [3,4]
2 -> [2,4,5]
3 -> [5]
4 -> [6,4]
5 -> [6]
6 -> []
7 -> [7]
~~~

Source 0 cannot reach vertex 7.

Following **the listed adjacency order**, recursive DFS produces:

~~~text
Preorder:  [0, 1, 3, 5, 6, 4, 2]
Postorder: [6, 5, 3, 4, 1, 2, 0]
~~~

The deepest call chain occurs along:

~~~text
0 -> 1 -> 3 -> 5 -> 6
~~~

so **maximum concurrent frames equal 5** when the root call has depth 1.

Vertex 7 does not appear because it is unreachable from 0. Self-loops at 2, 4, and 7 do not cause infinite loops; edge 0→1 is listed twice yet explores 1 only once.

## 7. Why a Vertex-Only Stack Usually Fails to Replicate Recursive DFS

A common approach:

~~~text
stack.push(source)
while stack not empty:
    u = stack.pop()
    if visited[u]:
        continue
    visited[u] = true
    for neighbors in reverse order:
        stack.push(neighbor)
~~~

This finds the **reachable vertex set** and, under suitable conditions, produces a useful preorder. However, it **does not record the backtrack moment after each child call**, so it cannot directly reproduce **recursive DFS postorder**.

And if you **mark `visited` eagerly when pushing all neighbors**, even preorder diverges from recursive DFS.

Example:

~~~text
0 -> [1,2]
1 -> [2,3]
2 -> []
3 -> []
~~~

Recursive DFS:

~~~text
Preorder = [0,1,2,3]
~~~

Yet a simple stack implementation marking both 1 and 2 when pushing from 0 skips edge 1→2 (since 2 is already marked), and can process vertex 3 before 2:

~~~text
Preorder = [0,1,3,2]
~~~

The visited set matches, yet **the order and DFS tree** do not.

Hence, if a problem needs only reachability, a vertex stack may suffice. To reproduce **recursive DFS semantics**, especially postorder, store **the active edge cursor** inside each frame.

## 8. DFS Frame: Vertex and Neighbor Index

For the recursive DFS above, each active call corresponds to:

~~~text
Frame {
    vertex: current vertex
    nextNeighborIndex: next uninspected outgoing edge
}
~~~

Upon **entering** a vertex u:

1. `seen[u] = true`.
2. Append `u` to preorder.
3. Push `Frame(u,0)`.

When inspecting the top frame of the stack:

- If `nextNeighborIndex` is still less than u's neighbor count, read neighbor v at that index and **increment the index immediately**.
- If v is not yet `seen`, mark it, append to preorder, and push a new frame for v. Frame u stays underneath on the stack, **waiting right after that child call**.
- If v is already `seen`, skip the edge and continue processing frame u.
- When u has no remaining neighbors, append u to **postorder** and pop the frame.

Pseudocode:

~~~text
seen[source] = true
preorder.append(source)
stack.push(Frame(source, next=0))

while stack not empty:
    f = stack.peek()

    if f.next == degree(f.vertex):
        postorder.append(f.vertex)
        stack.pop()
        continue

    v = adjacency[f.vertex][f.next]
    f.next++                 // save resume point

    if not seen[v]:
        seen[v] = true
        preorder.append(v)
        stack.push(Frame(v, next=0))
~~~

This simulates **call states one-to-one** rather than merely maintaining a "vertices to visit" list.

### Why Must `next++` Happen Before Pushing the Child?

The parent frame suspends while the child executes. Upon resuming, it must continue at **the next neighbor**. Forgetting to increment before pushing causes the parent to re-examine the same edge endlessly or duplicate work.

### Why Mark `visited` When Pushing the New Frame?

That corresponds to **entering `dfsRecursive(v)`**. When another edge leads to v before v's frame finishes, we already know v is active and must **skip** it, matching the recursive version.

### Why Record Postorder Upon Pop?

In the recursive version, `postorder.add(u)` sits **after the `for`-loop over all neighbors**. In the iterative version, `nextNeighborIndex==degree(u)` is the exact point where the recursive call returns to its caller.

## 9. Proving Frame-Based Iterative DFS Equals Recursive DFS

Consider recursive DFS iterating adjacency arrays in order. Assume the graph is immutable during traversal and both versions share the convention of **marking visited on entry**.

Define the simulation invariant:

> Frames in the explicit stack, from bottom to top, correspond one-to-one with the active DFS call chain. For every frame, `nextNeighborIndex` is the exact neighbor-loop position where the corresponding call will resume once the frame above it finishes.

**Base case:** after initialization, the explicit stack contains only `Frame(source,0)`, matching `dfs(source)` right after entry. Both set `seen[source]=true` and record identical preorder.

**Processing one edge:** both inspect the same `graph[u][nextNeighborIndex]` and advance the cursor to the next neighbor. If v is already visited, both skip it. If v is unvisited, both mark v, record preorder, and enter DFS(v). Recursive DFS pushes a call frame; iterative DFS pushes explicit `Frame(v,0)`.

**Call completion:** when the cursor reaches the end of `adjacency[u]`, recursive DFS runs `postorder.add(u)` and returns, while iterative DFS runs `postorder.add(u)` and pops. Both resume at the exact same caller and continuation index.

By induction over frame steps:

\[
\boxed{pre_{\text{iterative}}=pre_{\text{recursive}}}
\]

\[
\boxed{post_{\text{iterative}}=post_{\text{recursive}}}
\]

and the peak frame count in the explicit stack equals recursive DFS call depth under root depth 1.

This does **not** claim every stack-based DFS yields the same order. Only frame structure and execution rules **faithfully simulating the `for`-loop** provide that guarantee.

## 10. Time and Memory: From Call Stack to Heap

With n vertices, m edges in adjacency lists, and R vertices reachable from source:

- Each reachable vertex is entered once.
- Each outgoing edge from a reachable vertex is inspected once.
- Each frame is pushed and popped once.

Thus **DFS itself** runs in time:

\[
\boxed{O(R+E_R)\subseteq O(n+m),}
\]

where \(E_R\) is the number of outgoing edges from reachable vertices.

The Java implementation also **validates the entire graph** before each traversal, taking O(n+m). Total time remains O(n+m).

### Recursive Memory

- `seen[]`: O(n).
- Preorder/postorder: O(R) entries each.
- **DFS call stack:** O(D) frames, with D≤R.

Total auxiliary space is O(n+R+D)=O(n) excluding the graph, yet the O(D) portion lives on **a bounded thread stack**.

### Explicit Iterative Memory

- `seen[]`: O(n).
- Preorder/postorder: O(R).
- `ArrayDeque<Frame>`: at most D frames, **on the heap**.
- Java call stack depth for the iterative loop: O(1) with respect to DFS depth.

Total is still O(n), yet the stack uses **a different memory region** and avoids a nested Java method call per edge along deep paths.

### Can Heap Memory Still Run Out?

**Yes.** An explicit stack does not eliminate state storage; it moves state from the thread call stack to the application-managed heap. On sufficiently huge inputs, `ArrayDeque`, `Frame` objects, `visited`, outputs, and the graph itself can still trigger `OutOfMemoryError`.

Thus "iterative DFS avoids stack overflow" means **avoiding call-stack growth proportional to vertex count**, not "never running out of RAM."

## 11. 50,000-Vertex Path Example

Consider a graph with 50,000 vertices:

~~~text
0 -> 1 -> 2 -> 3 -> ... -> 49999
~~~

Here n=50,000 and m=49,999 edges. Starting from source 0, DFS follows a single path 50,000 vertices deep.

With recursive DFS, peak concurrent calls reach 50,000; depending on thread stack size, the program **can** hit `StackOverflowError`. Tests should not intentionally trigger stack crashes and treat them as normal features.

The Java demo:

- Builds an `int[][]` graph of 50,000 vertices.
- **Runs only the iterative version** on this graph.
- Verifies preorder contains all 50,000 vertices.
- Verifies the last preorder element is 49,999.
- Verifies peak explicit stack frames equal 50,000.
- Never invokes the recursive version on this deep graph.

This clearly demonstrates that **the logical depth of the algorithm** remains 50,000 while Java's call stack does not hold 50,000 nested DFS calls.

## 12. Beyond DFS: Converting Other Recursive Algorithms

Not every recursive algorithm is DFS, yet frame analysis applies broadly.

### A. Binary Tree Traversal

A function:

~~~text
visit(node):
    preorder(node)
    visit(node.left)
    visit(node.right)
    postorder(node)
~~~

can become a frame:

~~~text
(node, phase)
phase=0: just entered, run preorder, prepare left
phase=1: left done, prepare right
phase=2: right done, run postorder and pop
~~~

`phase` serves as the frame's **program counter**. For inorder traversal, record `node` **between the left and right phases**.

### B. Divide-and-Conquer and Merging

In merge sort, a frame could store:

~~~text
(l, mid, r, phase)
~~~

tracking whether left half, right half, or merge is next. However, replacing recursion with **bottom-up** merge sort is usually simpler:

~~~text
width = 1
while width < n:
    merge adjacent runs of length width
    width *= 2
~~~

Bottom-up changes **the evaluation order of subproblems**, yet remains correct by preserving sorted-run invariants and valid merges.

### C. Backtracking

In backtracking:

~~~text
choose candidate
recurse
undo candidate
~~~

the iterative version must record **undo actions** or restoration state inside frames. Pushing choices without undoing leaks state across branches.

### D. Memoized Dynamic Programming

Memoized recursion can convert to **bottom-up DP** whenever a dependency-respecting evaluation order exists; no explicit stack is needed, provided all prerequisite states are computed before use.

### E. Combining Return Values from Multiple Children

When a parent combines `leftResult` and `rightResult`, frames must store **intermediate child results** or slots receiving return values. DFS only emits preorder/postorder streams and thus avoids return-value plumbing.

**Takeaway:** convert via **call-stack simulation**, **bottom-up rewriting**, or **tail-recursion loop conversion**. Choose the simplest approach preserving invariants and output requirements.

## 13. When Is Recursion Still a Good Choice?

Not every algorithm needs iterative conversion.

Recursion is often suitable when:

- Depth is guaranteed O(log n), such as binary search, merge sort, or balanced divide-and-conquer.
- Tree height is known to be small or reliably bounded.
- The recursive solution is concise, clear, and easy to prove.
- Call-stack overhead fits the runtime environment.
- The problem inherently matches entry/exit call order.

Iteration is worth considering when:

- Depth can reach O(n) and n is very large.
- Untrusted input can deliberately construct deep chains (malformed/deeply nested).
- Explicit memory bounds and resource-limit handling are required.
- Pause/resume, checkpointing, or step-by-step execution is needed.
- Simple topological order or bottom-up DP applies.
- Avoiding dependence on default JVM/thread stack sizes is necessary.

**Do not rewrite recursion into iteration just assuming "loops are always faster."** Conversion can increase code complexity, `Frame` allocation overhead, or ordering-bug risk. Measure and verify for your use case.

## 14. Java 17+: Complete Program Comparing Recursive and Iterative DFS

Save the entire program as **RecursionDepthAndIterativeDfsDemo.java**. It contains:

- `sumRecursive` and `sumIterative` illustrating simple sums; recursion is called only for small n.
- `recursiveDfs` running recursive DFS and tracking preorder, postorder, and maximum depth; **executed only on small graphs**.
- `iterativeDfs` using `ArrayDeque<Frame>`, `Frame(vertex,nextNeighborIndex)`, recording **identical preorder and postorder to recursive DFS**.
- `validateGraph` verifying n≥1, valid source, non-null rows, and valid neighbors.
- `verifySameAndReachability` comparing recursive/iterative outputs and checking the visited set with an **independent BFS queue**.
- `exhaustiveTinyGraphs` testing all 512 directed graphs on 3 vertices across all 3 sources.
- `randomGraphs` testing 400 random directed multigraphs from seed 540, allowing parallel edges, self-loops, cycles, and unreachable vertices.
- `longPathTest` constructing a 50,000-vertex path and **running only iterative DFS**.

Code uses the **Java 17+ standard library** with no external dependencies.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;
import java.util.Random;

public class RecursionDepthAndIterativeDfsDemo {

    record Traversal(
        List<Integer> preorder,
        List<Integer> postorder,
        int maximumDepth
    ) {}

    // Simulates one suspended recursive DFS call.
    static final class Frame {
        final int vertex;
        int nextNeighborIndex;

        Frame(int vertex) {
            this.vertex = vertex;
            this.nextNeighborIndex = 0;
        }
    }

    static void validateGraph(int[][] graph, int source) {
        if (graph == null || graph.length == 0) {
            throw new IllegalArgumentException(
                "graph must have at least one vertex"
            );
        }
        if (source < 0 || source >= graph.length) {
            throw new IllegalArgumentException(
                "source index out of range"
            );
        }
        for (int u = 0; u < graph.length; u++) {
            if (graph[u] == null) {
                throw new IllegalArgumentException(
                    "null adjacency row"
                );
            }
            for (int v : graph[u]) {
                if (v < 0 || v >= graph.length) {
                    throw new IllegalArgumentException(
                        "neighbor index out of range"
                    );
                }
            }
        }
    }

    // Non-tail-recursive example. Call only with SMALL n.
    static long sumRecursive(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }
        if (n == 0) {
            return 0L;
        }
        return Math.addExact((long) n, sumRecursive(n - 1));
    }

    // Same result, no nested recursive calls.
    static long sumIterative(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }
        long acc = 0L;
        long remaining = n;
        while (remaining > 0L) {
            acc = Math.addExact(acc, remaining);
            remaining--;
        }
        return acc;
    }

    // Recursive DFS, deliberately reserved for SMALL graphs.
    private static void visitRecursive(
        int[][] graph,
        int u,
        boolean[] seen,
        List<Integer> preorder,
        List<Integer> postorder,
        int depth,
        int[] maximumDepth
    ) {
        seen[u] = true;
        preorder.add(u);
        maximumDepth[0] = Math.max(maximumDepth[0], depth);

        for (int v : graph[u]) {
            if (!seen[v]) {
                visitRecursive(
                    graph, v, seen, preorder, postorder,
                    depth + 1, maximumDepth
                );
            }
        }

        postorder.add(u);
    }

    static Traversal recursiveDfs(int[][] graph, int source) {
        validateGraph(graph, source);
        boolean[] seen = new boolean[graph.length];
        List<Integer> preorder = new ArrayList<>();
        List<Integer> postorder = new ArrayList<>();
        int[] maximumDepth = {0};

        visitRecursive(
            graph, source, seen, preorder, postorder,
            1, maximumDepth
        );
        return new Traversal(
            List.copyOf(preorder),
            List.copyOf(postorder),
            maximumDepth[0]
        );
    }

    // Explicit heap-allocated frames preserve recursive semantics.
    static Traversal iterativeDfs(int[][] graph, int source) {
        validateGraph(graph, source);

        boolean[] seen = new boolean[graph.length];
        List<Integer> preorder = new ArrayList<>();
        List<Integer> postorder = new ArrayList<>();

        Deque<Frame> stack = new ArrayDeque<>();
        seen[source] = true;
        preorder.add(source);
        stack.push(new Frame(source));
        int maximumFrames = 1;

        while (!stack.isEmpty()) {
            Frame top = stack.peek();
            int[] neighbors = graph[top.vertex];

            if (top.nextNeighborIndex == neighbors.length) {
                // Equivalent to returning from dfs(top.vertex).
                postorder.add(top.vertex);
                stack.pop();
                continue;
            }

            // Advance the parent's suspended for-loop.
            int v = neighbors[top.nextNeighborIndex];
            top.nextNeighborIndex++;

            if (!seen[v]) {
                // Equivalent to entering dfs(v).
                seen[v] = true;
                preorder.add(v);
                stack.push(new Frame(v));
                maximumFrames = Math.max(
                    maximumFrames, stack.size()
                );
            }
        }

        return new Traversal(
            List.copyOf(preorder),
            List.copyOf(postorder),
            maximumFrames
        );
    }

    // Independent reachability oracle using a FIFO queue.
    static boolean[] reachableWithBfs(
        int[][] graph, int source
    ) {
        validateGraph(graph, source);
        boolean[] reached = new boolean[graph.length];
        int[] queue = new int[graph.length];
        int head = 0;
        int tail = 0;

        reached[source] = true;
        queue[tail++] = source;

        while (head < tail) {
            int u = queue[head++];
            for (int v : graph[u]) {
                if (!reached[v]) {
                    reached[v] = true;
                    queue[tail++] = v;
                }
            }
        }
        return reached;
    }

    // Verifies both orders, maximum stack depth and
    // all visited vertices against a DIFFERENT algorithm.
    static void verifySameAndReachability(
        int[][] graph, int source
    ) {
        Traversal recursive = recursiveDfs(graph, source);
        Traversal iterative = iterativeDfs(graph, source);

        if (!recursive.preorder().equals(iterative.preorder())
                || !recursive.postorder().equals(
                    iterative.postorder()
                )
                || recursive.maximumDepth()
                    != iterative.maximumDepth()) {
            throw new AssertionError(
                "recursive and iterative DFS differ"
            );
        }

        boolean[] reached = reachableWithBfs(graph, source);
        boolean[] inPre = new boolean[graph.length];
        boolean[] inPost = new boolean[graph.length];

        for (int v : iterative.preorder()) {
            if (inPre[v]) {
                throw new AssertionError(
                    "vertex duplicated in preorder"
                );
            }
            inPre[v] = true;
        }
        for (int v : iterative.postorder()) {
            if (inPost[v]) {
                throw new AssertionError(
                    "vertex duplicated in postorder"
                );
            }
            inPost[v] = true;
        }

        if (!Arrays.equals(reached, inPre)
                || !Arrays.equals(reached, inPost)) {
            throw new AssertionError(
                "DFS visited set differs from BFS reachability"
            );
        }
    }

    // All simple directed 3-vertex graphs incl. self-loops.
    static void exhaustiveTinyGraphs() {
        int checked = 0;

        for (int mask = 0; mask < (1 << 9); mask++) {
            int[][] graph = new int[3][];

            for (int u = 0; u < 3; u++) {
                int degree = 0;
                for (int v = 0; v < 3; v++) {
                    if ((mask & (1 << (u * 3 + v))) != 0) {
                        degree++;
                    }
                }

                graph[u] = new int[degree];
                int out = 0;
                for (int v = 0; v < 3; v++) {
                    if ((mask & (1 << (u * 3 + v))) != 0) {
                        graph[u][out++] = v;
                    }
                }
            }

            for (int source = 0; source < 3; source++) {
                verifySameAndReachability(graph, source);
                checked++;
            }
        }

        System.out.println(
            "Exhaustive directed graphs: PASS ("
            + (1 << 9) + " graphs x 3 sources)"
        );
    }

    static void randomGraphs() {
        Random random = new Random(540L);
        int cases = 400;

        for (int test = 0; test < cases; test++) {
            int n = 1 + random.nextInt(28);
            int[][] graph = new int[n][];

            for (int u = 0; u < n; u++) {
                int degree = random.nextInt(n + 1);
                graph[u] = new int[degree];
                for (int i = 0; i < degree; i++) {
                    graph[u][i] = random.nextInt(n);
                }
            }

            int source = random.nextInt(n);
            verifySameAndReachability(graph, source);
        }

        System.out.println(
            "Random directed multigraphs: PASS ("
            + cases + " cases)"
        );
    }

    // Deliberately DO NOT call recursiveDfs on a deep path.
    static void longPathTest() {
        int n = 50_000;
        int[][] graph = new int[n][];

        for (int u = 0; u < n; u++) {
            graph[u] = (u + 1 < n)
                ? new int[] {u + 1}
                : new int[0];
        }

        Traversal iterative = iterativeDfs(graph, 0);

        if (iterative.preorder().size() != n
                || iterative.postorder().size() != n
                || iterative.maximumDepth() != n
                || iterative.preorder().get(0) != 0
                || iterative.preorder().get(n - 1) != n - 1) {
            throw new AssertionError(
                "long path iterative traversal failed"
            );
        }

        System.out.println(
            "Long path visited: " + iterative.preorder().size()
        );
        System.out.println(
            "Long path maximum stack frames: "
            + iterative.maximumDepth()
        );
        System.out.println(
            "Long path last preorder: "
            + iterative.preorder().get(n - 1)
        );
    }

    public static void main(String[] args) {
        int[][] graph = {
            {1, 2, 1}, // 0: duplicate edge to 1
            {3, 4},    // 1
            {2, 4, 5}, // 2: self-loop
            {5},       // 3
            {6, 4},    // 4: self-loop
            {6},       // 5
            {},        // 6
            {7}        // 7: unreachable self-loop
        };

        Traversal a = recursiveDfs(graph, 0);
        Traversal b = iterativeDfs(graph, 0);

        System.out.println(
            "Sample preorder recursive: " + a.preorder()
        );
        System.out.println(
            "Sample preorder iterative: " + b.preorder()
        );
        System.out.println(
            "Sample postorder recursive: " + a.postorder()
        );
        System.out.println(
            "Sample postorder iterative: " + b.postorder()
        );
        System.out.println(
            "Same orders and depth: " + a.equals(b)
        );
        System.out.println(
            "Sample maximum depth: " + b.maximumDepth()
        );

        System.out.println(
            "Recursive sum(10): " + sumRecursive(10)
        );
        System.out.println(
            "Iterative sum(10): " + sumIterative(10)
        );
        System.out.println(
            "Iterative sum(100000): " + sumIterative(100_000)
        );

        longPathTest();

        try {
            iterativeDfs(graph, -1);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Invalid source rejected: " + e.getMessage()
            );
        }

        try {
            iterativeDfs(new int[0][], 0);
        } catch (IllegalArgumentException e) {
            System.out.println(
                "Empty graph rejected: " + e.getMessage()
            );
        }

        exhaustiveTinyGraphs();
        randomGraphs();
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac -encoding UTF-8 RecursionDepthAndIterativeDfsDemo.java
java RecursionDepthAndIterativeDfsDemo
~~~

**Expected stdout:**

~~~text
Sample preorder recursive: [0, 1, 3, 5, 6, 4, 2]
Sample preorder iterative: [0, 1, 3, 5, 6, 4, 2]
Sample postorder recursive: [6, 5, 3, 4, 1, 2, 0]
Sample postorder iterative: [6, 5, 3, 4, 1, 2, 0]
Same orders and depth: true
Sample maximum depth: 5
Recursive sum(10): 55
Iterative sum(10): 55
Iterative sum(100000): 5000050000
Long path visited: 50000
Long path maximum stack frames: 50000
Long path last preorder: 49999
Invalid source rejected: source index out of range
Empty graph rejected: graph must have at least one vertex
Exhaustive directed graphs: PASS (512 graphs x 3 sources)
Random directed multigraphs: PASS (400 cases)
~~~

### Why Is Stdout Deterministic?

This DFS program is **single-threaded** and processes adjacency entries in exact array order. Frame simulation preserves both preorder and postorder, making both output lists identical.

Unlike **parallel** DFS algorithms, there is no race determining which edge gets traversed first. Only when the caller **reorders neighbors** or modifies the graph can order change — still validly reflecting the new input.

### Should `recursiveDfs` Be Run on the 50,000-Vertex Path?

No. The purpose of that test is verifying that **the iterative version** handles deep paths without growing the Java call stack linearly with n. Forcing the recursive version just to "see whether it crashes" makes tests environment-dependent and risks uncontrolled failure.

## 15. Exhaustive Testing on Small Directed Graphs

For n=3 there are 9 ordered vertex pairs \((u,v)\), including self-loops:

\[
3\cdot3=9.
\]

Each edge may be present or absent, so the number of **simple** directed graphs is:

\[
\boxed{2^9=512}.
\]

Each graph is tested from **all three sources** 0, 1, 2:

\[
\boxed{512\cdot3=1536\text{ comparisons}.}
\]

At each run:

1. Run recursive DFS on the small graph.
2. Run iterative DFS with explicit `Frame`s.
3. Compare **exact preorder**, **exact postorder**, and **`maximumDepth`**.
4. Run an independent BFS queue to confirm each DFS list contains **the exact reachable vertex set**.
5. Verify no vertex appears twice in preorder or postorder.

An n=3 graph has at most 9 edges; recursion on it presents no normal depth issues. Self-loops, back edges, and disconnected graphs are all covered.

### Random Tests and Parallel Edges

Exhaustive simple-graph testing with binary edge presence **lacks parallel edges**. Therefore `randomGraphs` generates 400 graphs that can include:

- Multiple occurrences of an edge \((u,v)\).
- Self-loops.
- Multi-vertex cycles.
- Sources inside connected components.
- Vertices unreachable from source.

Sources are chosen randomly across graphs of 1 to 28 vertices, each checked with the same verification routine.

### An Independent Oracle Does Not Imply BFS Order Equals DFS Order

BFS verifies **the reachable set**, not **preorder/postorder** equality with DFS. BFS and DFS traversal orders differ in general.

If a test mistakenly asserts:

~~~text
DFS preorder == BFS visit order
~~~

a completely correct DFS will fail. Compare **vertex sets** against BFS, and compare **orders** between recursive and iterative DFS following the same rules.

## 16. Testing Depth Without Trying to Overflow the Stack

A solid test for deep-recursion safety should:

- Construct a long input producing high logical depth.
- Run **the iterative version** on it.
- Verify processed vertex count, results, and maximum frame depth.
- Avoid trying to trigger `StackOverflowError` as a functional requirement.
- Measure RAM/GC/timing separately if evaluating performance.

A 50,000-vertex path has a single chain, so:

\[
R=50000,\quad m=49999,\quad D=50000.
\]

`iterativeDfs` pushes a new frame as it steps forward. Just before finishing the last vertex, the stack holds all 50,000 frames; afterward each frame finishes and pops until empty. `maximumDepth` is 50,000, yet **there are never 50,000 nested Java call frames**.

### Heap Limits Still Exist

If n grows from 50,000 to hundreds of millions, even the iterative version can run out of memory due to:

- Huge graph arrays.
- Per-`Frame` object overhead.
- `Integer` boxing in lists.
- Storing both preorder and postorder lists.
- An n-element `seen` array.

Overhead can be lowered using **primitive arrays** for `vertex` and `nextIndex`, or streaming outputs where applicable. Yet lowering constant factors does not alter the O(n) memory bound whenever full traversal lists are retained.

## 17. Converting to Iteration Without Changing Program Semantics

A practical checklist:

1. **Identify base cases** and termination conditions; if the recursive version is buggy, faithfully simulating it reproduces the bug.
2. **Locate action points:** before child calls, between child calls, or after all child calls.
3. **Identify per-frame state:** parameters, locals, loop cursor, return state.
4. **Choose state storage:** simple loop variables, `Frame` stack, queue, or bottom-up DP table.
5. **Determine when `visited` is marked:** on vertex entry, not arbitrarily on stack pop.
6. **Align push/pop timing** with call/return semantics.
7. **Prove equivalence** via a simulation invariant or a new invariant of the rewritten algorithm.
8. **Test cycles and parallel edges**, which expose `visited`-timing mistakes.
9. **Test boundaries:** n=0/n=1 when valid, long paths, balanced trees, high-branching graphs.
10. **Check external properties with an independent oracle** so both versions do not share a bug.
11. **Re-analyze memory:** call-stack space moved to heap, not vanished.
12. **Benchmark on realistic workloads** and JVMs rather than assuming iteration is always faster.

### Watch Neighbor Order

In DFS, merely changing adjacency order alters preorder/postorder while preserving the reachable set.

If a problem requires a specific traversal order, input conventions must be explicit. Otherwise, do not over-constrain tests to one unique ordering.

## 18. Techniques for Bounding Depth Without an Explicit Stack

Sometimes an algorithm can be adjusted to bound call depth while staying recursive.

### A. Quicksort: Recurse on the Smaller Side, Loop on the Larger Side

After partitioning into two segments:

- Recurse on the **smaller segment**.
- Continue iteratively via a loop on the **larger segment**.

Because the recursive call covers at most roughly **half** the current segment (when both sides are nonempty and the smaller side is chosen), call-stack depth is bounded by O(log n) under this organization, even for skewed splits.

This **does not fix O(n²) worst-case time** from poor pivots; it only eliminates **deep-stack** risk.

### B. Tree Traversal via Morris Traversal

For binary trees that allow temporary link mutation, **Morris traversal** runs inorder in O(1) auxiliary space via temporary threading.

It carries its own assumptions and hazards: links must be **restored** cleanly, it fails for immutable or concurrently shared trees, and it does not generalize to arbitrary graph DFS.

### C. Dependency-Ordered DP

On a DAG (directed acyclic graph), memoized recursion can be rewritten to evaluate in **topological order** (or reverse topological order depending on dependency direction), avoiding simulating DFS frames per state.

### D. Trampolines

Another technique represents "the next call step" as a thunk/object returned to a loop that executes steps sequentially (*trampoline*). While flexible in some functional styles, in Java it can allocate many lambdas/objects with high overhead.

**Practical lesson:** pick conversion techniques **according to invariants** and output needs, not merely the keyword "recursion."

## 19. Common Failure Modes

| Bug | Why It Fails | Fix |
|---|---|---|
| Missing base case | Calls never terminate | Prove a progress measure |
| Deep recursion on long path | O(n) call stack | Explicit stack or iterative structure |
| Pushing only vertices when postorder is needed | Loses backtrack point | Frame with `nextIndex`/`phase` |
| Marking `visited` too early when pushing all neighbors | Alters DFS order | Mark upon **entering frame** to match call entry |
| Forgetting to increment `nextIndex` | Re-inspects same edge forever | Increment before pushing child |
| Recording only preorder | Cannot tell when a vertex finishes | Record postorder upon pop |
| Pushing all neighbors before handling first child | Changes DFS semantics | Resume suspended `for`-loop inside frame |
| Using `StackOverflowError` for control flow | Leaves half-mutated state | Prevent excessive depth upfront |
| Assuming mandatory Java TCO | JVM-dependent | Rewrite tail recursion as `while` |
| Assuming explicit stack uses zero RAM | Heap is still bounded | Account for O(D) + object overhead |
| Omitting `visited` on cyclic graphs | Infinite looping | Mark on discovery |
| Using `HashSet` and expecting fixed order | Iteration order can shift | Use adjacency lists with clear ordering |
| Comparing DFS order with BFS order | Different traversal strategies | Compare reachable sets, or two rule-matched DFS runs |
| Uncontrolled recursive stress tests | Machine-dependent stack failure | Run only iterative version on deep paths |
| Assuming any stack DFS matches recursive DFS | Breaks preorder/postorder | Simulate call frames faithfully |
| Skipping input validation | `ArrayIndexOutOfBounds`/`NullPointer` | Validate before traversing |

### Additional Subtle Pitfalls

1. **Mistaking total call count for maximum depth**, misestimating stack memory.
2. **Ignoring the base call's frame**, causing off-by-one depth counts.
3. **Raising `-Xss` to fix infinite recursion**, only delaying the crash.
4. **Assuming catching `StackOverflowError` recovers safely**, ignoring broken state and minimal remaining stack.
5. **Deep recursion inside `equals`/`toString` of nested structures**, crashing outside the main algorithm.
6. **Using `int` counters/indices when n is huge**, overflowing at boundaries.
7. **Converting recursion to `while` while dropping the accumulator parameter**, producing wrong answers.
8. **Discarding child return values when the parent combines them**, breaking equivalence.
9. **Popping a parent frame before finishing all children**, corrupting postorder.
10. **Pushing children without marking `visited`**, stacking duplicate frames for one vertex.
11. **Marking `visited` while pushing all neighbors on a plain stack**, changing the DFS tree.
12. **Reading `adjacency[u]` for an invalid `u`** before validating input.
13. **Allowing graph mutation during traversal**, invalidating `nextNeighborIndex`/adjacency order.
14. **Mishandling self-loops and parallel edges**, miscounting vertices.
15. **Calling single-source DFS and expecting unreachable components to be visited**, violating single-source contracts.
16. **Confusing DFS postorder with BFS order or reverse preorder**, which are distinct orders.
17. **Claiming iterative DFS uses O(1) space because it has no recursion**, forgetting the explicit stack.
18. **Ignoring `List<Integer>` boxing and `Frame` object overhead**, underestimating real RAM over primitive arrays.
19. **Using recursive DFS as the sole oracle on deep inputs**, crashing the oracle itself.
20. **Benchmarking on one tiny graph and drawing absolute conclusions**, where JVM/JIT noise dominates.
21. **Treating non-tail recursion as a tail call**, dropping pending post-call operations.
22. **Checking only the `visited` set and claiming postorder is preserved**, which is false.
23. **Skipping checks for empty graphs or negative sources**, causing cryptic failures.
24. **Failing to assert each vertex appears once in pre/postorder**, missing duplicate work.
25. **Pushing `null` into `ArrayDeque` as a sentinel**, since `ArrayDeque` forbids `null`.
26. **Using a shared mutable `int[]` as a frame across stack slots**, causing states to overwrite each other.
27. **Updating `nextNeighborIndex` on the wrong frame after popping**, losing continuation indices.
28. **Dropping local variables needed after child calls in backtracking**, restoring branches wrongly.
29. **Placing side effects at different push/pop points than the original**, changing outputs despite identical `visited`.
30. **Conflating `StackOverflowError` and `OutOfMemoryError`**, which involve different memory regions and constraints.
31. **Using an unbounded explicit stack on untrusted inputs**, still risking resource exhaustion.
32. **Conflating n vertices and m edges**, wrongly claiming O(n) when scanning all edges for m≫n.
33. **Ignoring full-graph validation cost**, which can be O(n+m).
34. **Confusing single-source traversal with full-graph traversal**, especially on disconnected graphs.
35. **Rewriting recursive DP to bottom-up without verifying dependency order**, reading uncomputed states.

## 20. Self-Check Questions and Practice Exercises

**Exercise 1.** What is recursion depth?

*Answer:* The number of simultaneously active calls in a call chain, with the root call at depth 1 by convention.

**Exercise 2.** Does making one million DFS calls imply one million simultaneous stack frames?

*Answer:* No; active frames depend on current path depth, not total visited vertices.

**Exercise 3.** Why can DFS on a long path be dangerous with recursion?

*Answer:* Depth can reach O(n), consuming many call-stack frames and risking `StackOverflowError`.

**Exercise 4.** Is `StackOverflowError` a regular `Exception` in Java?

*Answer:* No; it is an `Error`.

**Exercise 5.** Does Java guarantee tail-call optimization?

*Answer:* No guarantee exists to rely on for preventing deep stacks.

**Exercise 6.** What structure does tail recursion normally convert into?

*Answer:* A loop updating state or an accumulator without nested method calls.

**Exercise 7.** For n=10, what is the sum from 1 to n?

*Answer:* 55.

**Exercise 8.** For n=100,000, what is the sum from 1 to n?

*Answer:* 5,000,050,000, requiring `long` since it exceeds `int`.

**Exercise 9.** Difference between the call stack and an explicit stack?

*Answer:* The runtime manages call-stack frames; the program manages the explicit stack (typically on the heap).

**Exercise 10.** Does an explicit stack use O(1) memory?

*Answer:* No; for depth D, it requires O(D) frames beyond other structures.

**Exercise 11.** Why must iterative DFS store `nextNeighborIndex` to preserve postorder?

*Answer:* It records the suspended `for`-loop position so execution resumes at the right spot after a child finishes.

**Exercise 12.** When is preorder recorded?

*Answer:* Upon **entering** a vertex, corresponding to entering the recursive call.

**Exercise 13.** When is postorder recorded?

*Answer:* Once **all neighbors are processed** and the frame is about to pop.

**Exercise 14.** Why increment `nextIndex` before pushing a child frame?

*Answer:* So the parent frame resumes at the next neighbor after the child returns.

**Exercise 15.** In the source-0 example, what is preorder?

*Answer:* \([0,1,3,5,6,4,2]\).

**Exercise 16.** What is postorder in the source-0 example?

*Answer:* \([6,5,3,4,1,2,0]\).

**Exercise 17.** What is the maximum depth in the example in frames?

*Answer:* 5.

**Exercise 18.** Does vertex 7 appear in the example output?

*Answer:* No, because it is unreachable from source 0.

**Exercise 19.** Does self-loop u→u cause a recursive `dfs(u)` call when `visited` is marked on entry?

*Answer:* No, `!seen[u]` evaluates to false.

**Exercise 20.** Can a duplicate edge u→v make v appear twice in preorder?

*Answer:* No, when `visited` is marked upon first entering v.

**Exercise 21.** Does frame-based iterative DFS match recursive DFS in both preorder and postorder?

*Answer:* Yes, under the proved design when the graph is immutable and adjacency order is preserved.

**Exercise 22.** Can a vertex-only stack preserve postorder by default?

*Answer:* Not by default; a backtracking phase or edge cursor is needed to capture the post-children moment accurately.

**Exercise 23.** Time complexity of DFS on adjacency lists?

*Answer:* O(n+m) time, processing each reachable vertex/edge at most once, and O(n+m) if validating the entire graph.

**Exercise 24.** Stack memory of recursive DFS?

*Answer:* O(D) call-stack frames, where D is maximum DFS depth.

**Exercise 25.** Stack memory of iterative DFS?

*Answer:* O(D) explicit-stack frames on the heap.

**Exercise 26.** What is the maximum logical depth of a 50,000-vertex path?

*Answer:* 50,000 frames under depth 1 at the root.

**Exercise 27.** Should automated tests deliberately trigger `StackOverflowError` across JVMs?

*Answer:* No; behavior is runtime-dependent and leaves partially mutated state.

**Exercise 28.** Why use BFS as an oracle for DFS?

*Answer:* BFS independently verifies **the reachable vertex set** without enforcing identical visit order.

**Exercise 29.** For n=3 directed graphs allowing self-loops, how many simple directed graphs exist?

*Answer:* \(2^9=512\).

**Exercise 30.** Testing all 3 sources across 512 graphs yields how many runs?

*Answer:* 1,536.

**Exercise 31.** Why also test random parallel edges after exhausting all 512 simple graphs?

*Answer:* Because the 512 binary-edge graphs **do not represent edge multiplicity**.

**Exercise 32.** When is bottom-up DP preferable to explicit frames?

*Answer:* When states have an ordering respecting dependencies and can be computed directly without simulating call frames.

**Exercise 33.** Why shouldn't `-Xss` replace algorithm analysis?

*Answer:* It only adjusts the stack budget in a specific environment without fixing unbounded depth or missing base cases.

**Exercise 34.** If recursion solves two subproblems and combines their results, what else does an iterative frame need?

*Answer:* Phase tracking and fields holding intermediate child return values before combining.

**Exercise 35.** Does converting recursion to iteration always yield identical performance?

*Answer:* No; call vs. frame allocation overhead, locality, and JVM optimizations differ, requiring benchmarks.

**Summary:** Recursion depth is **the number of simultaneously active call frames**, distinct from total call count. Recursion fits naturally when depth is small, yet for DFS on deep paths D=O(n), Java risks **`StackOverflowError`** and offers no guaranteed tail-call optimization. Converting tail recursion into an accumulator-updating loop is the simple case; DFS requires **full frame simulation holding the vertex and next-neighbor index**. Recording preorder on frame entry, postorder on pop, marking `visited` on entry, advancing `nextIndex` before pushing children, and maintaining the explicit-to-call-stack invariant preserves recursive semantics exactly. The Java 17 program checks 512 small directed graphs × 3 sources, 400 random graphs, and a 50,000-vertex path traversed **only iteratively**. An explicit stack prevents Java's call stack from growing with D while **not eliminating O(D) memory**; both safety and efficiency must be evaluated against data limits, output structure, and the runtime environment.
