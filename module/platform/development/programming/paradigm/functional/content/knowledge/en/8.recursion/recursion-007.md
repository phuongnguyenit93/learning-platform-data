# Converting Recursion to Loops with Explicit State

Recursion expresses a problem through its own structure: solving a smaller case and then combining the results. The source code is often concise and close to the mathematical definition, but nested calls require a **call stack** to remember parameters, continuation locations, local variables, and incomplete results. When input depth grows, stack cost and the risk of `StackOverflowError` become a practical constraint, especially in Java because there is **no guarantee of tail-call optimization**.

One way to address this is to convert the recursive program into a **loop with explicit state**. This is not a matter of replacing every `return` with `while`: we must identify **what state the JVM holds implicitly inside a recursive call** and represent it using variables, an accumulator, stack frames, a queue, or a state machine under our control.

This lesson belongs to the **Recursion** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is to understand functional thinking at the language-model level: pure functions, immutable data, higher-order functions, composition, recursion, and lazy evaluation, while reasoning accurately about side effects, equivalence, and trade-offs when changing how an algorithm is represented. We will use **Java 17**, illustrating both tail and non-tail recursion, tree/graph traversal, backtracking, expression evaluation, testing, and performance.

> **Scope:** Standalone snippets assume placement inside an appropriate class/method; a complete standalone Java 17 program with `main` is provided in the hands-on lab section. Tree data structures in the examples have a contract of being **finite and free of reference cycles**, except in the section specifically discussing graphs. We do not run a compiler or Gradle while authoring the lesson; results and properties are presented for the learner to practice.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what the call stack automatically holds when a function calls itself.
2. Distinguish **tail recursion** from **non-tail recursion**, including cases with two child calls.
3. Convert tail recursion into a loop using state/accumulator variables without changing the result.
4. Model a **loop invariant** and termination condition to reason about correctness.
5. Convert tree recursion to traversal using a `Deque` and **unprocessed/children-processed** frames.
6. Preserve **preorder, inorder, postorder** ordering and evaluation order for non-commutative operators.
7. Design an **explicit continuation** when there is still work to do after a child call.
8. Distinguish a **LIFO stack** from a **FIFO queue** in DFS/BFS.
9. Avoid infinite loops when converting algorithms on **graphs with cycles**, without confusing trees with DAGs/graphs.
10. Represent **backtracking** with choice state, backtrack steps, and local rollback.
11. Accurately evaluate costs: call stack versus explicit stack/heap, depth, memory, and allocations.
12. Preserve error semantics, effect ordering, and resource cleanup.
13. Know when a simple loop suffices and when keeping recursion is more readable.
14. Test transformations using reference models, invariants, and boundary data.

## 2. What Is Recursion Doing Underneath?

Consider computing the sum `1 + 2 + ... + n`:

~~~java
static long sumTo(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumTo(n - 1);
}
~~~

If `n=3`:

~~~text
sumTo(3)
  -> 3 + sumTo(2)
      -> 2 + sumTo(1)
          -> 1 + sumTo(0)
              -> 0
          <- 1
      <- 3
  <- 6
~~~

Each incomplete call needs to remember:

- The value of `n` for that call.
- That it must **add `n` to the child result** after the child returns.
- The program location where execution resumes after the child call.

In this example, the JVM itself stores that information in **call stack frames**. When converting to a loop, we must find a way to preserve the meaning of that remaining work.

## 3. Grounds for Saying Two Programs Are Equivalent

Recursion and a loop can be considered equivalent if, over the same **input domain and preconditions**, they:

1. Return **the same value result**.
2. Handle errors/anomalies according to the stated contract.
3. Preserve meaningful side effects in the **exact same order**, if the API has side effects.
4. Have the same termination condition or error-reporting policy when termination is impossible.
5. Preserve business invariants, without unintentionally turning input into a mutable alias.

They do not necessarily have **absolute equivalence across all resource effects**: deep recursion may throw `StackOverflowError`, whereas a loop with sufficient heap still returns a result. That may be the very reason for transforming the algorithm; however, one must **clearly state the bounds of the behavior being compared**.

### A Useful Definition

Let `R(x)` be the recursive function and `I(x)` be the iterative function. On the domain \(D\) where both terminate normally:

\[
\forall x\in D,\quad R(x)=I(x).
\]

For functions with I/O, comparing only the return value is insufficient; one must also examine the **observable sequence of actions** if they are part of the contract.

## 4. Tail Recursion and Non-Tail Recursion

**Tail-recursive** means the recursive call is the **final action** on that branch; no computation remains after the child call returns.

~~~java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(n - 1, acc + n);
}
~~~

`sumTail` is tail-recursive because the result of `sumTail(n-1,...)` is returned immediately, with nothing added **after** the call.

Conversely:

~~~java
static long sumNonTail(long n) {
    if (n == 0) {
        return 0;
    }
    return n + sumNonTail(n - 1);
}
~~~

The addition `n + (...)` is still waiting until after the child call completes, so this is **not tail recursion**.

### Two Child Calls

~~~java
static long fibonacciNaive(int n) {
    if (n < 2) {
        return n;
    }
    return fibonacciNaive(n - 1) + fibonacciNaive(n - 2);
}
~~~

This is not tail recursion: there are two child calls and an addition step combining results. If you merely replace `return` with `while` without reasoning about the dependency structure, it is very easy to change the semantics.

## 5. Java Does Not Guarantee Tail-Call Elimination

Some languages or runtimes can turn a recursive call in tail position into an iteration step without growing the call stack. **Java/the JVM does not provide such a general guarantee**.

~~~java
static long sumTail(long n, long acc) {
    return n == 0
        ? acc
        : sumTail(n - 1, acc + n);
}
~~~

Even when the code is tail-recursive, if the depth is too large, there is still a risk of `StackOverflowError`. **There is no single fixed safe depth** across all machines: it depends on the JVM, per-thread stack limit, JIT, frame size, and runtime environment.

Converting to a loop avoids **adding a Java method frame at every step n**, but does not eliminate all limits: the accumulator can overflow, the loop can run forever on invalid input, and a large explicit stack can exhaust the heap.

## 6. Converting Tail Recursion to a Loop

Recursive version:

~~~java
static long sumTail(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sumTail(n - 1, acc + n);
}
~~~

Replace with:

~~~java
static long sumIterative(long n, long initial) {
    long current = n;
    long acc = initial;

    while (current != 0) {
        acc += current;
        current -= 1;
    }

    return acc;
}
~~~

State mapping:

~~~text
Recursion: sumTail(n, acc) -> sumTail(n-1, acc+n)

Loop:
  state = (current=n, acc)
  step  = (current-1, acc+current)
  stop  = current==0
~~~

**Mandatory precondition:** `n >= 0`. For `n < 0`, neither example has a path reaching 0 by subtracting 1 in the mathematical domain; on type `long`, the counter variable can also overflow. Always **validate** `n` rather than assuming from examples that all inputs are safe.

## 7. Sum Version with Explicit Overflow Checking

~~~java
static long sumToChecked(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be >= 0");
    }
    long acc = 0;
    long current = n;

    while (current > 0) {
        acc = Math.addExact(acc, current);
        current--;
    }
    return acc;
}
~~~

`Math.addExact` throws `ArithmeticException` if the sum exceeds `long`. This is clearer than `acc += current`, which can overflow `long` silently.

**Trade-off:** this program takes \(O(n)\) time and \(O(1)\) auxiliary space with a fixed number of variables. If you only need the sum `1..n`, an arithmetic formula with overflow checking can also be faster; this lesson uses a loop to practice **state transformation** thinking, without claiming it is the fastest possible summation algorithm.

## 8. Loop Invariant: A Tool for Proving the Transformation

Let \(N\) be the initial input. For `sumToChecked`, at the start of each iteration we want:

\[
\mathrm{acc}+\sum_{k=1}^{\mathrm{current}}k
=\sum_{k=1}^{N}k.
\]

### Initialization

When `acc=0` and `current=N`:

\[
0+\sum_{k=1}^{N}k=\sum_{k=1}^{N}k.
\]

### Preservation

If `current>0`, the loop performs:

\[
\mathrm{acc}'=\mathrm{acc}+\mathrm{current},
\quad
\mathrm{current}'=\mathrm{current}-1.
\]

Therefore:

\[
\mathrm{acc}'+\sum_{k=1}^{\mathrm{current}'}k
=\mathrm{acc}+\mathrm{current}
+\sum_{k=1}^{\mathrm{current}-1}k
=\sum_{k=1}^{N}k.
\]

### Termination

`current` decreases by 1 from \(N\ge0\) and never drops below 0 before stopping. When `current=0`, the remaining sum is 0, so `acc` is the exact result.

These are the three steps **initialization – preservation – termination**. With bounded integers, the proof holds provided there is no overflow; `Math.addExact` makes the overflow error path explicit instead of silently wrapping the value.

## 9. Accumulator Represents the "Already Computed Part"

Non-tail recursion:

~~~java
static int lengthOf(List<?> list, int index) {
    if (index == list.size()) {
        return 0;
    }
    return 1 + lengthOf(list, index + 1);
}
~~~

We can use a `count` variable:

~~~java
static int countIteratively(List<?> list) {
    int count = 0;
    for (Object ignored : list) {
        count++;
    }
    return count;
}
~~~

When a Java list provides the `size()` API, `list.size()` is simpler. This example only illustrates the mental pattern: **information waiting to be added after the child returns** can be turned into a **step-by-step accumulated value**.

**Not all post-recursion work can be turned into a scalar accumulator**; when multiple branches or distinct continuation steps must be remembered, an explicit stack or a richer state representation is needed.

## 10. Factorial with BigInteger and a Loop

Recursion:

~~~java
static java.math.BigInteger factorialRecursive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return java.math.BigInteger.ONE;
    }
    return java.math.BigInteger.valueOf(n)
        .multiply(factorialRecursive(n - 1));
}
~~~

Loop:

~~~java
static java.math.BigInteger factorialLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    java.math.BigInteger acc =
        java.math.BigInteger.ONE;

    for (int current = 2; current <= n; current++) {
        acc = acc.multiply(
            java.math.BigInteger.valueOf(current)
        );
    }
    return acc;
}
~~~

`BigInteger` is an **immutable value**: `multiply` returns a new value object without modifying the old `acc`. The local variable `acc` is **reassigned**, but the computation neither mutates inputs nor shared state, fitting the **functional core with unobservable local mutation** style.

### Boundary of int

With `for (int current = 2; current <= n; current++)`, if `n == Integer.MAX_VALUE`, incrementing `current` after the last iteration overflows and `current <= n` becomes true again, causing a broken loop. To be completely general across the full `int` range, avoid incrementing after the last element:

~~~java
static java.math.BigInteger factorialLoopSafe(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    java.math.BigInteger acc = java.math.BigInteger.ONE;
    for (int i = 2; i <= n; ) {
        acc = acc.multiply(java.math.BigInteger.valueOf(i));
        if (i == n) {
            break;
        }
        i++;
    }
    return acc;
}
~~~

Even though this avoids loop overflow, computing \(n!\) for `Integer.MAX_VALUE` is **impractical in time and memory**. In production, set reasonable input bounds according to resources and application requirements.

## 11. Euclid's GCD: Explicit State Transition

Recursion:

~~~java
static long gcdRecursive(long a, long b) {
    if (b == 0) {
        return a;
    }
    return gcdRecursive(b, a % b);
}
~~~

Loop:

~~~java
static long gcdIterative(long a, long b) {
    if (a < 0 || b < 0) {
        throw new IllegalArgumentException(
            "This example expects nonnegative values"
        );
    }

    long x = a;
    long y = b;
    while (y != 0) {
        long remainder = x % y;
        x = y;
        y = remainder;
    }
    return x;
}
~~~

For `a>=0,b>=0`, the algorithm stops when the remainder is 0. `gcd(0,0)` in this example returns 0 by **program convention**, even though mathematics handles that case differently depending on context.

Invariant:

\[
\gcd(x,y)=\gcd(a,b).
\]

Each step uses the property:

\[
\gcd(x,y)=\gcd(y,x\bmod y).
\]

No explicit stack is needed because this is tail recursion with **two state variables**.

## 12. How Implicit Stack and Explicit State Differ

Java's call stack:

~~~text
Method A
  Method B
    Method C
      return result
    resume Method B
  resume Method A
~~~

Simulating with an explicit stack:

~~~text
Deque<Frame> work

push A
while (!work.isEmpty()):
    pop frame
    if not done -> push continuation frame
    push child work
~~~

Key insights:

- **Call stack** has a per-thread limit and is managed by the runtime.
- **Explicit stack** consists of objects/values we allocate on the heap via `Deque` (or self-managed primitive arrays).
- Both can require \(O(h)\) memory for depth \(h\).
- Switching to an explicit stack **does not automatically reduce space complexity from \(O(h)\) to \(O(1)\)**, unless the problem allows compressing pending states into an accumulator or another rule.

## 13. Before Converting Recursion: Call-Frame Analysis

Take a recursive function and record:

| Component | What to look for | Example |
|---|---|---|
| **Parameters** | Inputs on each call | `node`, `index`, `remaining` |
| **Base case** | When does it stop recursing? | `node == null` |
| **Progress step** | What measure shrinks? | `index+1`, child nodes |
| **Local variables** | Data that must live until the child returns | Partial sum, iterator |
| **Continuation** | What must happen **after** the child? | Add results, try second branch |
| **Result** | Value returned to the caller | Number, list, state |
| **Effects** | Any ordered logging/file/mutation? | pre/post traversal |
| **Errors** | How do exceptions interrupt steps? | Stop and unwind |

If a function has **one** call in tail position, state variables usually suffice. If the function has **pending work** after the call or multiple branches, we usually need **frames**.

## 14. Systematic Conversion Process

A practical process:

1. Write down the recursive definition, preconditions, and base cases explicitly.
2. Draw the **call tree** for small inputs; record call/return order.
3. List the data each frame holds.
4. Classify as **tail recursion** or non-tail recursion.
5. If tail: move parameters into state variables, update inside a `while` loop.
6. If non-tail: define a `Frame` containing data and the **continuation stage**.
7. Choose `Deque` (LIFO) if simulating DFS/call stack.
8. Choose where to store return values: accumulator, value stack, parent frame, or memo table.
9. Verify **reverse push order** due to LIFO stack behavior.
10. Prove an invariant and a progress measure / termination condition.
11. Test small cases first, then deep, empty, extreme, error, and cyclic inputs.
12. Measure memory/CPU and readability; it is not mandatory to replace every recursive call.

These steps will be applied in turn to **trees**, **graphs**, **backtracking**, and **ASTs**.

## 15. Tree Recursion: Multiple Branches and Post-Child Work

A binary tree has the shape:

~~~text
        5
       / \
      2   9
         / \
        1   4
~~~

We can write:

~~~java
sealed interface Tree permits Empty, Branch {}

record Empty() implements Tree {}

record Branch(long value, Tree left, Tree right)
    implements Tree {
    Branch {
        java.util.Objects.requireNonNull(left, "left");
        java.util.Objects.requireNonNull(right, "right");
    }
}

static java.math.BigInteger sumRecursive(Tree tree) {
    if (tree instanceof Empty) {
        return java.math.BigInteger.ZERO;
    }
    Branch node = (Branch) tree;
    return java.math.BigInteger.valueOf(node.value())
        .add(sumRecursive(node.left()))
        .add(sumRecursive(node.right()));
}
~~~

For `Branch(5, Branch(2,...), Branch(9,...))`, the result is 21. However, the function must:

1. Remember the current `node`.
2. Recursively compute the **left** branch.
3. Remember the left result.
4. Recursively compute the **right** branch.
5. Add node value + left + right.

That is a **multi-stage continuation**. You cannot simply replace it with:

~~~java
// Wrong idea:
// while (node != null) node = node.left;
~~~

because that **skips the entire right branch** and does not simulate backtracking up the tree.

## 16. Simulating Traversal with an Explicit Stack

With a LIFO `Deque`:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

Deque<Tree> pending = new ArrayDeque<>();
pending.push(root);

while (!pending.isEmpty()) {
    Tree node = pending.pop();
    // Process node and push unvisited children onto pending.
}
~~~

Here `root` is the input tree; this snippet is an **algorithmic skeleton** before pushing children onto the stack. Key point: **LIFO placement determines traversal order**.

If you want **node, left, right** (*preorder*) when using a stack:

1. `pop` the node and process it.
2. `push` the **right** child.
3. `push` the **left** child.

Because the stack pops the most recently pushed item, the left branch will be processed first.

## 17. Preorder: Recursion and Loop Share the Same Order

Recursion:

~~~java
static void preorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    out.add(node.value());
    preorderRecursive(node.left(), out);
    preorderRecursive(node.right(), out);
}
~~~

Loop:

~~~java
static List<Long> preorderIterative(Tree root) {
    java.util.Objects.requireNonNull(root, "root");
    Deque<Tree> stack = new ArrayDeque<>();
    List<Long> out = new java.util.ArrayList<>();
    stack.push(root);

    while (!stack.isEmpty()) {
        Tree current = stack.pop();
        if (current instanceof Empty) {
            continue;
        }
        Branch node = (Branch) current;
        out.add(node.value());
        stack.push(node.right()); // Push right first.
        stack.push(node.left());  // Pop left first.
    }
    return List.copyOf(out);
}
~~~

For the sample tree, the preorder output is `[5, 2, 9, 1, 4]`. Simple invariant: at each step, `stack` holds unvisited work in the exact **LIFO priority order**, while `out` holds the already traversed prefix.

**Observable purity:** `out` and `stack` are **local** mutable state, never shared externally. The function returns `List.copyOf(out)`, so callers cannot mutate the result list structure. `Long` is an immutable value.

## 18. Inorder: Remembering to Return to the Parent Node

Inorder follows **left, node, right**.

~~~java
static void inorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    inorderRecursive(node.left(), out);
    out.add(node.value());
    inorderRecursive(node.right(), out);
}
~~~

The loop can remember the path descending down the left branch:

~~~java
static List<Long> inorderIterative(Tree root) {
    Deque<Branch> ancestors = new ArrayDeque<>();
    List<Long> result = new java.util.ArrayList<>();
    Tree current = root;

    while (!(current instanceof Empty)
            || !ancestors.isEmpty()) {

        while (current instanceof Branch node) {
            ancestors.push(node);
            current = node.left();
        }

        Branch parent = ancestors.pop();
        result.add(parent.value());
        current = parent.right();
    }
    return List.copyOf(result);
}
~~~

For the tree above, the output is `[2, 5, 1, 9, 4]`.

`ancestors` holds **parents waiting to be processed after their left branch**. This simulates the pending work the Java call stack used to keep.

**Precondition:** `root` is non-null and every child is a valid `Tree` (`Empty` instead of null). If nulls are allowed, update the base case and loop condition accordingly.

## 19. Postorder: Why Do We Need a "Children Processed" Frame?

Postorder follows **left, right, node**. Recursion:

~~~java
static void postorderRecursive(Tree tree, List<Long> out) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    postorderRecursive(node.left(), out);
    postorderRecursive(node.right(), out);
    out.add(node.value());
}
~~~

If you simply `pop` a node and push its children onto the stack, you normally **process the node too early**. One approach is to push the node onto the stack **twice** with a stage flag:

~~~java
record VisitFrame(Tree tree, boolean afterChildren) {}

static List<Long> postorderIterative(Tree root) {
    Deque<VisitFrame> frames = new ArrayDeque<>();
    List<Long> result = new java.util.ArrayList<>();
    frames.push(new VisitFrame(root, false));

    while (!frames.isEmpty()) {
        VisitFrame frame = frames.pop();
        if (frame.tree() instanceof Empty) {
            continue;
        }
        Branch node = (Branch) frame.tree();

        if (frame.afterChildren()) {
            result.add(node.value());
        } else {
            // Pop order: left, right, then parent marker.
            frames.push(new VisitFrame(node, true));
            frames.push(new VisitFrame(node.right(), false));
            frames.push(new VisitFrame(node.left(), false));
        }
    }
    return List.copyOf(result);
}
~~~

For the sample tree, the output is `[2, 1, 4, 9, 5]`.

**The `afterChildren` flag is the continuation:** "once both children are done, process this node." It replaces the return point of the recursive call.

## 20. Computation Combining Results from Two Children: Need a Value Stack

Postorder that merely collects nodes can use a single frame stack. But if each child call **returns a value** for the parent to compute with, we need to store intermediate results.

~~~java
record SumFrame(Tree tree, boolean combine) {}

static java.math.BigInteger sumWithFrames(Tree root) {
    Deque<SumFrame> work = new ArrayDeque<>();
    Deque<java.math.BigInteger> results = new ArrayDeque<>();
    work.push(new SumFrame(root, false));

    while (!work.isEmpty()) {
        SumFrame frame = work.pop();
        Tree tree = frame.tree();

        if (tree instanceof Empty) {
            results.push(java.math.BigInteger.ZERO);
            continue;
        }

        Branch node = (Branch) tree;
        if (frame.combine()) {
            java.math.BigInteger right = results.pop();
            java.math.BigInteger left = results.pop();

            results.push(
                left.add(java.math.BigInteger.valueOf(node.value()))
                    .add(right)
            );
        } else {
            work.push(new SumFrame(node, true));
            work.push(new SumFrame(node.right(), false));
            work.push(new SumFrame(node.left(), false));
        }
    }

    if (results.size() != 1) {
        throw new IllegalStateException(
            "Incorrect frame/result balance"
        );
    }
    return results.pop();
}
~~~

### Why Pop "Right" First?

After traversing the **left** child and **right** child, the value stack receives:

~~~text
top -> result(right)
       result(left)
       ... previous pending values
~~~

So the first `pop()` returns the **right** value, and the second `pop()` returns the **left** value.

With addition, swapping the two values usually does not change the result. But if the operation is **subtraction, division, string concatenation, or ordered AST construction**, swapping left and right is a serious bug. **Testing with non-commutative operators** exposes it.

## 21. Not Every Traversal Needs a Value Stack

In `preorderIterative`, the goal is to **emit each node**, not wait for two child values. A single `Deque<Tree>` is enough.

In `sumWithFrames`, each node **returns a value** to its parent; we use:

- `work`: stack describing **pending work/continuations**.
- `results`: stack describing **values returned by child calls**.

Sometimes the two stacks can be merged into a mutable frame holding `leftResult`, `rightResult`, `stage`; this is closer to a Java call frame. Choose based on state clarity and cost.

**Do not mechanically copy the same template for every problem.** Preorder, inorder, postorder, and evaluation have different continuation patterns.

## 22. Another Approach: Frames with Stages 0, 1, 2

We can directly simulate the lifecycle of a binary call:

~~~text
Stage 0: just entered node, left branch not computed yet.
Stage 1: left result obtained, ready to compute right branch.
Stage 2: right result obtained, compute node result and return.
~~~

An illustrative mutable frame:

~~~java
final class TreeCallFrame {
    final Branch node;
    int stage;
    java.math.BigInteger leftResult;
    java.math.BigInteger rightResult;

    TreeCallFrame(Branch node) {
        this.node = node;
        this.stage = 0;
    }
}
~~~

With this design, the loop needs the rules:

1. If stage 0: transition to stage 1 and push the left child.
2. When the left child returns a result, assign `leftResult` on the parent.
3. If stage 1: transition to stage 2 and push the right child.
4. When the right child returns a result, assign `rightResult`.
5. If stage 2: combine values and pop the frame.

This is a **small state machine**. The two-state marker + value stack approach from the previous section usually takes less code; explicit full stages help when each branch has specialized logic.

## 23. Trees, DAGs, and Graphs Are Not the Same

A true tree has every node (except the root) with a single structural parent and no cycles. A **DAG** (*directed acyclic graph*) can allow **multiple parents to share a child node** while remaining cycle-free. A general graph can contain cycles.

~~~text
Tree:
  A -> B
  A -> C

DAG:
  A -> B -> D
  A -> C -> D    (D is shared)

Cycle:
  A -> B -> C -> A
~~~

These representations raise critical questions:

- Are we computing **per path/edge** or **per unique node**?
- Do we need to cache results of shared nodes (**memoization**)?
- If cycles occur, should we stop, report an error, or compute a fixed point?

You cannot convert tree recursion into a DFS "with `visited`" and assume it remains correct by default. On a DAG, `visited` causes shared nodes to be computed only once, which changes sums weighted by **reference count**.

## 24. Graphs with Cycles: Marking Visited

Given the graph:

~~~text
A -> B -> C
^         |
|_________|
~~~

A recursive traversal without marking `visited` can loop forever:

~~~java
// Anti-pattern:
// void walk(String node) {
//     for (String neighbor : graph.get(node)) {
//         walk(neighbor);
//     }
// }
~~~

Loop using a `Set`:

~~~java
static List<String> dfsReachable(
    java.util.Map<String, List<String>> graph,
    String start
) {
    Deque<String> pending = new ArrayDeque<>();
    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> order = new java.util.ArrayList<>();
    pending.push(start);

    while (!pending.isEmpty()) {
        String node = pending.pop();
        if (!visited.add(node)) {
            continue;
        }

        order.add(node);
        List<String> neighbors =
            graph.getOrDefault(node, List.of());

        // Push in reverse to prioritize the original list order.
        for (int i = neighbors.size() - 1; i >= 0; i--) {
            pending.push(neighbors.get(i));
        }
    }
    return List.copyOf(order);
}
~~~

**Note on order:** marking **on pop** prevents infinite loops, but can produce a different order from a recursive DFS that marks **immediately on node entry** in graphs with cross edges or multiple paths to the same node. If you need the **exact recursive DFS order**, you must also simulate each frame's iterator/resumption point.

## 25. Preserving Exact Recursive DFS Order with Iterator Frames

Standard recursive DFS:

~~~java
static void dfsRecursive(
    String node,
    java.util.Map<String, List<String>> graph,
    java.util.Set<String> visited,
    List<String> preorder,
    List<String> postorder
) {
    if (!visited.add(node)) {
        return;
    }
    preorder.add(node);
    for (String neighbor : graph.getOrDefault(node, List.of())) {
        dfsRecursive(neighbor, graph, visited,
                     preorder, postorder);
    }
    postorder.add(node);
}
~~~

A frame **holding the next neighbor index**:

~~~java
final class DfsFrame {
    final String node;
    int nextNeighborIndex;

    DfsFrame(String node) {
        this.node = node;
        this.nextNeighborIndex = 0;
    }
}

record Traversal(List<String> pre, List<String> post) {}

static Traversal dfsWithFrames(
    java.util.Map<String, List<String>> graph,
    String start
) {
    java.util.Objects.requireNonNull(graph, "graph");
    java.util.Objects.requireNonNull(start, "start");

    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> pre = new java.util.ArrayList<>();
    List<String> post = new java.util.ArrayList<>();
    Deque<DfsFrame> frames = new ArrayDeque<>();

    visited.add(start);
    pre.add(start);
    frames.push(new DfsFrame(start));

    while (!frames.isEmpty()) {
        DfsFrame frame = frames.peek();
        List<String> neighbors =
            graph.getOrDefault(frame.node, List.of());

        if (frame.nextNeighborIndex == neighbors.size()) {
            post.add(frame.node);
            frames.pop();
            continue;
        }

        String next =
            neighbors.get(frame.nextNeighborIndex++);
        if (visited.add(next)) {
            pre.add(next);
            frames.push(new DfsFrame(next));
        }
    }

    return new Traversal(
        List.copyOf(pre), List.copyOf(post)
    );
}
~~~

When run on a finite graph with stable neighbor list ordering, the `pre`/`post` results match the recursive DFS above. **This is a classic case of an explicit continuation**: the frame remembers **which neighbor to process next** after a child branch finishes.

## 26. DFS and BFS: Replacing a Stack with a Queue Does Not Preserve Semantics

DFS (*depth-first search*) explores deeply along one branch; BFS (*breadth-first search*) explores nodes level by level.

~~~text
       A
      / \
     B   C
    / \
   D   E

DFS preorder: A, B, D, E, C
BFS order:    A, B, C, D, E
~~~

A basic BFS:

~~~java
static List<String> bfs(
    java.util.Map<String, List<String>> graph,
    String start
) {
    Deque<String> queue = new ArrayDeque<>();
    java.util.Set<String> visited = new java.util.HashSet<>();
    List<String> order = new java.util.ArrayList<>();

    queue.addLast(start);
    visited.add(start);
    while (!queue.isEmpty()) {
        String node = queue.removeFirst();
        order.add(node);
        for (String next : graph.getOrDefault(node, List.of())) {
            if (visited.add(next)) {
                queue.addLast(next);
            }
        }
    }
    return List.copyOf(order);
}
~~~

`ArrayDeque` supports both stack and queue operations:

- `push`/`pop`: LIFO.
- `addLast`/`removeFirst`: FIFO.

**Changing the data structure changes the algorithm.** BFS is useful when you need shortest edge distance in an unweighted graph; that is a different goal from faithfully simulating recursive DFS.

## 27. Complexity of DFS with Visited

For a graph with \(V\) vertices and \(E\) edges using an adjacency-list representation:

- **Time:** typically \(O(V+E)\) when visiting each vertex once and inspecting each edge once.
- **Space:** `visited` takes \(O(V)\); the DFS stack depends on depth, at most \(O(V)\) frames.
- **A stack-based loop** does not eliminate the work of tracking visited nodes.
- **Large graph data:** requires heap budgeting, input bounds, or streaming/partitioned traversal if the graph exceeds memory.

If you omit `visited` on a cyclic graph, the program may never terminate. If you add `visited` to a **path-counting algorithm** or **per-occurrence traversal**, it can alter the computed result. **Always clarify the intended semantics before adding `visited`.**

## 28. DAGs: Memoization and Per-Occurrence Counting

Suppose:

~~~text
       Root
      /    \
     A      B
      \    /
       Shared
~~~

A recursive function defined structurally like:

~~~java
static long countOccurrences(Tree tree) {
    if (tree instanceof Empty) {
        return 0;
    }
    Branch branch = (Branch) tree;
    return 1L
        + countOccurrences(branch.left())
        + countOccurrences(branch.right());
}
~~~

if two branches point to the same shared `Branch`, will **count the shared node twice** along paths. If the goal is to count **unique object vertices**, a different policy is required.

For dynamic computations whose values depend on children, **memoization** avoids recomputing a DAG node multiple times:

~~~java
java.util.Map<Tree, java.math.BigInteger> memo =
    new java.util.IdentityHashMap<>();
~~~

`IdentityHashMap` makes sense when memoizing by **node object identity** rather than structural `equals`. However, **merely creating the map is not enough**:

1. You must distinguish a node currently being computed from one already completed.
2. Only completed nodes have results placed into `memo`.
3. If you encounter a node **currently on the active branch**, you may have hit a cycle.
4. When reusing a cached child node result, you must add/combine its value into **each parent according to the exact formula**.

For example, **summing values per occurrence** on a DAG can memoize the shared subtree result and **add it again** on each parent path; this differs from **summing per unique node**, which counts the shared node only once. Do not choose `visited` or memoization just for speed before choosing the right semantics.

## 29. Three States in Graph DFS Traversal

In algorithms with directed cycle detection, each vertex can belong to:

- **WHITE / UNVISITED**: not yet entered.
- **GRAY / ACTIVE**: currently on the active DFS path.
- **BLACK / FINISHED**: all outgoing edges from this vertex have been processed.

~~~text
entry node:
  WHITE -> GRAY

finish node:
  GRAY -> BLACK

edge u -> v:
  v WHITE: recurse deeper
  v GRAY : back-edge to active path detected
  v BLACK: already finished, safe to reuse memoized result
~~~

For DFS topological sort on a directed graph, encountering an edge to a **GRAY** node indicates a directed cycle. An edge to a **BLACK** node does not indicate a new cycle.

A simple `Set visited` only tells whether a node was "seen"; it is **insufficient to distinguish an in-progress node from a completed one**, so it is insufficient for all DAG dynamic programming algorithms.

### What to Watch When Using Frames

When converting recursion to a loop, the `afterChildren` flag and frame stack roughly correspond to **GRAY/BLACK** states:

- Pushing a frame the first time → entry, node becomes active.
- Pushing/keeping a continuation → still waiting for children.
- Processing the final frame → node finished, store result.

Making each call's **stage** explicit makes memoization and cycle detection more transparent.

## 30. Optimizing Fibonacci by Changing the Algorithm, Not Just Syntax

Naive recursion:

~~~java
static long fibNaive(int n) {
    if (n <= 1) {
        return n;
    }
    return fibNaive(n - 1) + fibNaive(n - 2);
}
~~~

This has both **rapidly growing call counts** (exponential time) and \(O(n)\) **stack depth**.

If you merely simulate the entire call tree using an explicit stack, you avoid call stack overflow, but **still recompute subproblems repeatedly**, so time complexity does not improve.

An alternative is dynamic programming with two state variables:

~~~java
static java.math.BigInteger fibonacciLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }

    java.math.BigInteger previous =
        java.math.BigInteger.ZERO;
    java.math.BigInteger current =
        java.math.BigInteger.ONE;

    for (int i = 0; i < n; i++) {
        java.math.BigInteger next = previous.add(current);
        previous = current;
        current = next;
    }
    return previous;
}
~~~

Results: `fib(0)=0`, `fib(1)=1`, `fib(2)=1`, `fib(10)=55`. The number of BigInteger additions is \(O(n)\); the number of auxiliary reference variables is constant, though the size of the BigInteger values grows with \(n\), so bit cost and value storage are **not \(O(1)\) bytes**.

**Two distinct changes:** *converting recursion to a loop* and *switching from naive recursion to DP*. Do not conflate them into a vague claim that "every conversion to a loop reduces complexity."

## 31. Backtracking: "Try – Recurse – Backtrack" Requires State

An algorithm generating all subsets of a list:

~~~java
static void subsetsRecursive(
    List<String> items,
    int index,
    List<String> path,
    List<List<String>> output
) {
    if (index == items.size()) {
        output.add(List.copyOf(path));
        return;
    }

    // Do not pick this element.
    subsetsRecursive(items, index + 1, path, output);

    // Pick this element.
    path.add(items.get(index));
    subsetsRecursive(items, index + 1, path, output);
    path.remove(path.size() - 1);
}
~~~

The **local mutation with rollback** pattern is clear:

1. Try the **exclude** branch.
2. Add the element to `path`.
3. Try the **include** branch.
4. **Remove the added element**, restoring `path` to its prior state before returning up.

If you convert to a loop and forget step 4, independent branches contaminate each other's data.

## 32. Non-Recursive Backtracking with Three-Stage Frames

Define:

~~~java
record ChoiceFrame(int index, int stage) {}
~~~

With `stage`:

~~~text
0 = skip branch not yet tried
1 = ready to try pick branch
2 = pick branch finished; rollback path
~~~

Loop:

~~~java
static List<List<String>> subsetsIterative(
    List<String> items
) {
    java.util.Objects.requireNonNull(items, "items");
    Deque<ChoiceFrame> frames = new ArrayDeque<>();
    List<String> path = new java.util.ArrayList<>();
    List<List<String>> output = new java.util.ArrayList<>();

    frames.push(new ChoiceFrame(0, 0));

    while (!frames.isEmpty()) {
        ChoiceFrame frame = frames.pop();
        int index = frame.index();

        if (index == items.size()) {
            output.add(List.copyOf(path));
            continue;
        }

        if (frame.stage() == 0) {
            // Return to stage 1 after skip branch finishes.
            frames.push(new ChoiceFrame(index, 1));
            frames.push(new ChoiceFrame(index + 1, 0));
        } else if (frame.stage() == 1) {
            path.add(items.get(index));
            // Return to stage 2 after pick branch finishes.
            frames.push(new ChoiceFrame(index, 2));
            frames.push(new ChoiceFrame(index + 1, 0));
        } else {
            // Stage 2: restore path state.
            path.remove(path.size() - 1);
        }
    }

    return List.copyOf(output);
}
~~~

For `["A","B"]`, the order matches the recursive reference:

~~~text
[]
[B]
[A]
[A, B]
~~~

**Crucial invariant:** right before a branch frame begins, `path` contains **exactly the active ancestors' choices**. Stage 2 guarantees an added choice is rolled back once its corresponding branch completes.

### Resource Limits

For \(n\) elements, the number of subsets is \(2^n\). Even without using the Java call stack, **storing the entire output** still requires \(O(n2^n)\) elements in typical cases. For large \(n\), use streaming/generators or callbacks consuming one result at a time along with a stopping mechanism, rather than just converting recursion to a loop.

## 33. Path Snapshots: Why Not Store `path` Directly?

Anti-pattern:

~~~java
// WRONG:
// output.add(path);
~~~

`path` is a mutable `ArrayList` repeatedly appended to and popped from. If you keep the same reference:

~~~text
output[0] ----+
output[1] ----+---> SAME mutable path
output[2] ----+
~~~

When backtracking finishes, all entries see `path` in its final state instead of the state at the moment each subset was generated.

Correct:

~~~java
output.add(List.copyOf(path));
~~~

`List.copyOf` creates a structural snapshot. With immutable `String` elements, each subset holds stable values. If `path` holds mutable DTOs, deep-copy according to the contract.

This illustrates the **connection between recursion, local mutation, and immutable data**: mutation inside the algorithm can be encapsulated, while returned values must not depend on subsequent rollback steps.

## 34. What Frames Are Needed in Search with Pruning?

A complex search might need:

~~~java
record SearchFrame(
    int depth,
    int nextChoiceIndex,
    long currentCost,
    boolean afterChild
) {}
~~~

However, not everything has to live inside the record:

- **Per-branch state**: path, choices, cost, visited candidates.
- **Algorithm-wide state**: best solution, visited node count, deadline.
- **Continuation**: next branch, rollback point, tried states.

If the algorithm has many branches and pruning, name stages **ENTER / EXPLORE_NEXT / BACKTRACK** instead of magic numbers `0/1/2` once readability suffers.

~~~java
enum SearchStage {
    ENTER,
    EXPLORE_NEXT,
    BACKTRACK
}
~~~

**Do not force the loop translation to mirror recursion line-by-line**: the goal is preserving the solution set, pruning conditions, and ordering if contracted. Sometimes a clearly named state machine is easier to understand than a hard-to-explain pair of stacks.

## 35. Trampoline: Avoiding a Deep Call Stack

*Trampoline* converts each recursive step into an object describing the **next step to run**, then uses a driving loop:

~~~java
import java.util.function.Supplier;

sealed interface Bounce<T> permits Finished, More {
    Bounce<T> next();
    T answer();
}

record Finished<T>(T value) implements Bounce<T> {
    @Override
    public Bounce<T> next() { return this; }

    @Override
    public T answer() { return value; }
}

record More<T>(Supplier<Bounce<T>> continuation)
    implements Bounce<T> {
    @Override
    public Bounce<T> next() {
        return continuation.get();
    }

    @Override
    public T answer() {
        throw new IllegalStateException("Not finished");
    }
}
~~~

Driver:

~~~java
static <T> T trampoline(Bounce<T> first) {
    Bounce<T> state = first;
    while (state instanceof More<?>) {
        state = state.next();
    }
    return state.answer();
}
~~~

A "recursive" call that **does not recurse deeply immediately**:

~~~java
static Bounce<java.math.BigInteger> sumBounce(
    long n,
    java.math.BigInteger acc
) {
    if (n == 0) {
        return new Finished<>(acc);
    }
    return new More<>(() ->
        sumBounce(
            n - 1,
            acc.add(java.math.BigInteger.valueOf(n))
        )
    );
}
~~~

Usage:

~~~java
java.math.BigInteger result = trampoline(
    sumBounce(100_000L, java.math.BigInteger.ZERO)
);
~~~

**Condition:** `n>=0`. `More` merely holds a `Supplier` and does not call `sumBounce` for the next step until `trampoline` invokes `next()`. Because each step returns before the loop advances, 100,000 nested Java call frames never accumulate.

### Trade-offs of Trampolines

- Preserves a "describe the next step as a function" style.
- Can allocate many `More` objects and closures, increasing allocation/GC pressure.
- Harder to trace than a direct `while` loop if the algorithm really only has a few state variables.
- For multi-branch recursion, a trampoline may still require complex continuations or stacks; it **does not automatically optimize every recursion tree**.

**Recommendation:** prefer direct loops for simple tail recursion; consider trampolines when you want a uniform abstraction for lazy steps/continuations and the overhead is acceptable.

## 36. Explicit Stack vs. Trampoline

| Criterion | Loop + Variables | Explicit Stack | Trampoline |
|---|---|---|---|
| Best suited for | Tail recursion / linear state | Non-tail / branching / trees / DFS | Continuation steps as functions |
| State | `current`, `acc` | Frame + value stack | `Done`/`More` and supplier |
| Java call stack | Does not grow with steps | Does not grow with depth | Does not grow with steps under iterative driver |
| Heap | Usually minimal | Proportional to pending frames | Callback/step objects |
| Debuggability | Very clear for simple algorithms | Requires understanding stages/stacks | Requires understanding trampoline protocol |
| Branch order | By state updates | By push/continuation order | By defined step chain |
| Main pitfall | Forgetting invariant/termination | Wrong pop and return order | Excessive closures, eager invocation |

**Whichever model you choose must preserve semantics.** There is no guarantee that a "more functional" variant will be faster or safer in every system.

## 37. Recursion and Simulating Continuations

A non-tail recursive function:

~~~java
static String surround(int n) {
    if (n == 0) {
        return "X";
    }
    return "(" + surround(n - 1) + ")";
}
~~~

Calling `surround(2)` must **perform work after the child returns**: appending `)`.

We can convert it using a two-phase state loop:

~~~java
static String surroundLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    StringBuilder builder = new StringBuilder();

    // "Descending" phase: emit opening parentheses.
    for (int i = 0; i < n; i++) {
        builder.append('(');
    }
    builder.append('X');

    // "Unwinding" phase: emit closing parentheses.
    for (int i = 0; i < n; i++) {
        builder.append(')');
    }
    return builder.toString();
}
~~~

For a uniform linear structure, we **do not necessarily need a stack storing every closing parenthesis**: the continuation count compresses to `n`. However, for irregular trees with different choices at each node, the continuation must store enough information to return to the right branch.

**This is defunctionalization at an intuitive level:** replacing invisible "pending work" with controllable **stage data**.

## 38. Defunctionalization: Turning Continuations into Data

Conceptually, a continuation is:

\[
k:R\rightarrow R'
\]

representing what to do **after a subcomputation returns result \(R\)**. In recursion, the JVM implicitly holds the call site and matching locals.

Instead of holding continuations as closures:

~~~java
// Concept:
// continuation = value -> value + currentNode
~~~

we can use a data type:

~~~java
sealed interface PendingOp permits AddValue, MultiplyValue {}
record AddValue(long value) implements PendingOp {}
record MultiplyValue(long factor) implements PendingOp {}
~~~

Then an interpreting loop:

~~~java
static long executePending(
    long initial,
    Deque<PendingOp> operations
) {
    long result = initial;
    while (!operations.isEmpty()) {
        PendingOp op = operations.pop();
        if (op instanceof AddValue plus) {
            result = Math.addExact(result, plus.value());
        } else if (op instanceof MultiplyValue times) {
            result = Math.multiplyExact(
                result, times.factor()
            );
        } else {
            throw new IllegalStateException("Unknown operation");
        }
    }
    return result;
}
~~~

**Strength:** the continuation is now **a clearly shaped data value**, easy to inspect/log/test and pass through a state machine. However, you must store **operations in an order matching the unwind order**; with mixed addition and multiplication, reversing the order changes the result.

## 39. Preserving Exception Semantics

Recursion can throw an exception from a branch:

~~~java
static int recursiveDivide(int n) {
    if (n == 0) {
        throw new ArithmeticException("zero");
    }
    return 100 / n + recursiveDivide(n - 1);
}
~~~

For `n>=1`, the final call throws at `n==0`. An iterative version that deliberately "skips n==0" and returns a sum is not equivalent under the **error contract**, even if it appears to return a useful value.

When refactoring, check:

- Does the base case **return a value** or **throw an error**?
- Does an error from the left branch prevent running the right branch?
- Should exceptions be caught and converted into an explicit `Result` type?
- Is there cleanup in `finally` or `try-with-resources`?
- Might arithmetic errors like overflow be silently turned into wrap-around by changing APIs?

**Never catch every `Exception` and return 0** just to keep the loop "running" unless that is part of the business contract.

## 40. Side Effects Make Traversal Order Part of the Output

Recursion:

~~~java
static void visit(Tree tree) {
    if (tree instanceof Empty) {
        return;
    }
    Branch node = (Branch) tree;
    System.out.println("enter " + node.value());
    visit(node.left());
    System.out.println("between " + node.value());
    visit(node.right());
    System.out.println("leave " + node.value());
}
~~~

Three milestones:

~~~text
ENTER   (preorder)
BETWEEN (inorder)
LEAVE   (postorder)
~~~

A loop using only `preorderIterative` cannot simulate **all three** log points. You need frame stages:

~~~text
Frame(node, ENTER)
Frame(node, BETWEEN)
Frame(node, LEAVE)
~~~

and push continuations in LIFO order so logging order stays accurate. If logs/side effects are part of the contract, changing push order is a **behavior change**, not merely a syntactic rewrite.

In functional design, separate **pure traversal** producing a structured sequence of events from the **imperative shell** performing I/O whenever feasible.

## 41. Resources: An Explicit Stack Does Not Auto-Close Files or Sockets

A recursive file-traversal algorithm might open multiple streams at different levels. If converted to an explicit-stack loop, all open resources must still be **closed at the right time**.

~~~java
// Anti-pattern sketch:
// Deque<DirectoryStream<Path>> streams = new ArrayDeque<>();
// while (...) {
//     // If you pop a stream without closing it, handles leak.
// }
~~~

A practical rule:

- If you can open–read–close each resource **completely within a single iteration**, use `try-with-resources` right in that step.
- If frames hold open resources across multiple iterations, each frame must attach a **cleanup action** on completion, error, or cancellation.
- When an exception interrupts the loop, clean up **all frames still holding resources**, not just the active frame.
- Do not assume `Deque` or `List.copyOf` automatically closes resources.

With `Files.walk`/`Files.list` in Java, an I/O-backed `Stream` may need closing via `try-with-resources`. Rules for symlinks, permissions, and directory cycles must be specified; do not "traverse infinitely" following links.

**Boundary:** pure traversal algorithms over **immutable tree/graph snapshots** do not need I/O resource handling per node. Filesystem/database reading belongs in the shell, where exceptions and cleanup have explicit contracts.

## 42. Cancellation, Deadlines, and Step Budgets

With deep recursion, callers find it hard to insert a cancellation check mid-way across many levels if the initial design lacked it. An explicit loop lets you add a check on every iteration:

~~~java
static long boundedLoop(long n, long maxSteps) {
    if (n < 0 || maxSteps < 0) {
        throw new IllegalArgumentException();
    }
    long acc = 0;
    long steps = 0;

    while (n > 0) {
        if (steps >= maxSteps) {
            throw new IllegalStateException(
                "Step budget exceeded"
            );
        }
        acc = Math.addExact(acc, n);
        n--;
        steps++;
    }
    return acc;
}
~~~

Here `maxSteps` is an **algorithmic budget**, not a wall-clock timeout. If deadlines/cancellation are needed:

- Read time or cancellation tokens in the **imperative shell/driver**.
- Check frequently enough for responsive behavior.
- Decide whether to return a **partial result** or throw an explicit error.
- Clean up open resources and do not publish incomplete output as a successful result.

Pure data computation can remain in the core; deadline/cancellation logic is a time- or state-dependent concern that must be explicit.

## 43. Expression Evaluation: A Classic Non-Tail Example

Consider the expression:

\[
(5+2)\times(-3)=-21.
\]

We model an **AST** (*abstract syntax tree*):

~~~text
         Times
        /     \
      Plus    Negate
     /   \       \
    5     2       3
~~~

The nodes:

- `Num(value)` is a number.
- `Plus(left,right)` computes addition.
- `Times(left,right)` computes multiplication.
- `Negate(child)` flips the sign.

Recursive function:

~~~java
static BigInteger evalRecursive(Expr expr) {
    if (expr instanceof Num num) {
        return num.value();
    }
    if (expr instanceof Plus plus) {
        return evalRecursive(plus.left())
            .add(evalRecursive(plus.right()));
    }
    if (expr instanceof Times times) {
        return evalRecursive(times.left())
            .multiply(evalRecursive(times.right()));
    }
    if (expr instanceof Negate neg) {
        return evalRecursive(neg.child()).negate();
    }
    throw new IllegalStateException("Unknown expression");
}
~~~

This is **non-tail recursion**: after evaluating children, the function must `add`, `multiply`, or `negate`. To convert to a loop, we must preserve the **pending operator**, **child order**, and **evaluated child results**.

## 44. Designing an Immutable AST for Easy Reasoning

Java 17 provides `sealed interface` and `record`:

~~~java
sealed interface Expr permits Num, Plus, Times, Negate {}

record Num(BigInteger value) implements Expr {}
record Plus(Expr left, Expr right) implements Expr {}
record Times(Expr left, Expr right) implements Expr {}
record Negate(Expr child) implements Expr {}
~~~

In a complete program, each constructor validates non-null arguments. These records hold **immutable value objects**. If the AST is built by an external parser, the **parser** is responsible for ensuring finite/acyclic structure or returning an appropriate error.

Instead of:

~~~java
// After parsing:
// expr.left = anotherExpression; // Mutation is forbidden.
~~~

you construct a new AST root when modifying an expression. This allows both recursive and iterative evaluators to read **one stable AST** without depending on external state.

### Pitfall with `equals` on Very Deep ASTs

`record.equals` on nested structures can recurse through components. **Switching the evaluator to a loop does not automatically make `equals`/`toString` on a deep AST stack-safe**. When testing deep data, compare `BigInteger` results rather than printing or comparing deeply nested AST structures recursively.

## 45. AST Frames: Entry and Combine

A frame has the form:

~~~java
record EvalFrame(Expr expression, boolean combine) {}
~~~

Meaning:

~~~text
EvalFrame(node, false)
   -> children not evaluated yet
   -> push continuation EvalFrame(node, true)
   -> push children in reverse order onto work stack

EvalFrame(node, true)
   -> all children finished
   -> pop child values from value stack
   -> apply operator
   -> push node result
~~~

For a binary node, the push order is:

~~~text
push combine(parent)
push enter(right)
push enter(left)

pop enter(left)
... evaluate left ...
pop enter(right)
... evaluate right ...
pop combine(parent)
~~~

For a unary node like `Negate`, there is one child call. For `Num`, the base case pushes the value directly. This **shifts the implicit call stack into two explicit data structures**:

- `work` remembers pending instructions.
- `values` remembers returned results.

## 46. Standalone Java 17 Code: RecursionToIterationLab

Place the code below into `RecursionToIterationLab.java` when practicing on your own. It includes:

- An immutable AST using `sealed interface`/`record`.
- A **recursive** evaluator as a reference for shallow inputs.
- An **iterative** evaluator using frames and a value stack.
- Value tests and structurally non-commutative child branch cases.
- A very deep `Negate` chain demonstrating the loop needs no deep call stack.

~~~java
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

public final class RecursionToIterationLab {
    private RecursionToIterationLab() {}

    sealed interface Expr
        permits Num, Plus, Times, Negate {}

    record Num(BigInteger value) implements Expr {
        Num {
            Objects.requireNonNull(value, "value");
        }
    }

    record Plus(Expr left, Expr right) implements Expr {
        Plus {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Times(Expr left, Expr right) implements Expr {
        Times {
            Objects.requireNonNull(left, "left");
            Objects.requireNonNull(right, "right");
        }
    }

    record Negate(Expr child) implements Expr {
        Negate {
            Objects.requireNonNull(child, "child");
        }
    }

    // Reference model: only for trees that are not too deep.
    static BigInteger recursive(Expr expr) {
        Objects.requireNonNull(expr, "expr");
        if (expr instanceof Num num) {
            return num.value();
        }
        if (expr instanceof Plus plus) {
            return recursive(plus.left())
                .add(recursive(plus.right()));
        }
        if (expr instanceof Times times) {
            return recursive(times.left())
                .multiply(recursive(times.right()));
        }
        if (expr instanceof Negate negative) {
            return recursive(negative.child()).negate();
        }
        throw new IllegalStateException("Unknown AST node");
    }

    // false = enter node; true = combine child results.
    record Frame(Expr expr, boolean combine) {}

    static BigInteger iterative(Expr root) {
        Objects.requireNonNull(root, "root");

        Deque<Frame> work = new ArrayDeque<>();
        Deque<BigInteger> values = new ArrayDeque<>();

        work.push(new Frame(root, false));

        while (!work.isEmpty()) {
            Frame frame = work.pop();
            Expr expr = frame.expr();

            if (expr instanceof Num number) {
                values.push(number.value());
                continue;
            }

            if (!frame.combine()) {
                // Keep pending work after children return results.
                work.push(new Frame(expr, true));

                if (expr instanceof Negate negative) {
                    work.push(new Frame(
                        negative.child(), false
                    ));
                } else if (expr instanceof Plus plus) {
                    work.push(new Frame(
                        plus.right(), false
                    ));
                    work.push(new Frame(
                        plus.left(), false
                    ));
                } else if (expr instanceof Times times) {
                    work.push(new Frame(
                        times.right(), false
                    ));
                    work.push(new Frame(
                        times.left(), false
                    ));
                } else {
                    throw new IllegalStateException(
                        "Unknown AST node"
                    );
                }
                continue;
            }

            // Children have been evaluated; combine on return.
            if (expr instanceof Negate) {
                BigInteger childValue = values.pop();
                values.push(childValue.negate());
            } else if (expr instanceof Plus) {
                BigInteger rightValue = values.pop();
                BigInteger leftValue = values.pop();
                values.push(leftValue.add(rightValue));
            } else if (expr instanceof Times) {
                BigInteger rightValue = values.pop();
                BigInteger leftValue = values.pop();
                values.push(leftValue.multiply(rightValue));
            } else {
                throw new IllegalStateException(
                    "Unknown AST operator"
                );
            }
        }

        if (values.size() != 1) {
            throw new IllegalStateException(
                "Unbalanced evaluation frames"
            );
        }
        return values.pop();
    }

    static Expr num(long value) {
        return new Num(BigInteger.valueOf(value));
    }

    static Expr deepNegations(Expr initial, int depth) {
        Objects.requireNonNull(initial, "initial");
        if (depth < 0) {
            throw new IllegalArgumentException("depth < 0");
        }
        Expr current = initial;
        for (int i = 0; i < depth; i++) {
            current = new Negate(current);
        }
        return current;
    }

    static void check(
        String label,
        BigInteger expected,
        BigInteger actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + ": expected=" + expected
                    + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        // (5 + 2) * (-3) = -21
        Expr small = new Times(
            new Plus(num(5), num(2)),
            new Negate(num(3))
        );

        check("recursive small", BigInteger.valueOf(-21),
            recursive(small));
        check("iterative small", recursive(small),
            iterative(small));

        // 10 * 3 + (-(7 + 2)) = 21
        Expr mixed = new Plus(
            new Times(num(10), num(3)),
            new Negate(new Plus(num(7), num(2)))
        );
        check("mixed", BigInteger.valueOf(21),
            iterative(mixed));
        check("reference mixed", recursive(mixed),
            iterative(mixed));

        // Build a very deep chain using a loop.
        Expr deep = deepNegations(num(7), 50_000);
        check("even-depth negations", BigInteger.valueOf(7),
            iterative(deep));

        // Do NOT call recursive(deep):
        // Java does not guarantee TCO, and it may throw StackOverflowError.

        System.out.println("All AST checks passed");
    }
}
~~~

### Why Doesn't This Program Need a Deep Java Call Stack?

`iterative` does not call itself. It uses:

~~~text
while (!work.isEmpty()) {
    pop a frame;
    push child/continuation work or combine results;
}
~~~

For a deep `Negate` chain:

- `work` holds `Negate` markers waiting for child results.
- `values` receives one `Num(7)` and then repeatedly applies `negate()` as frames unwind.
- There are no 50,000 nested calls to `recursive`.

**Important:** the **explicit stack on the heap** still requires \(O(h)\) frames for depth \(h\); this changes **where state is managed**, rather than eliminating continuation storage cost altogether.

## 47. Complexity of the AST Evaluator

For a tree AST with \(n\) nodes and height \(h\):

| Version | Traversal Time | Additional Memory Due to Traversal |
|---|---|---|
| Recursive | \(O(n)\) node visits | \(O(h)\) Java call frames |
| Iterative frames + values | \(O(n)\) node/frame visits | \(O(h)\) frame/value stacks on heap |

**Arithmetic cost** is separate: `BigInteger.add` and `multiply` depend on operand bit length, so actual runtime is not strictly \(O(n)\) for expressions producing huge numbers.

For a **DAG** sharing AST nodes, both versions may traverse **the same node multiple times** according to reference count. If performance on DAGs is needed, you need explicit memoization semantics, active-node handling, and separation from tree semantics.

### Return Memory

An evaluator returning a single final `BigInteger` can discard child values after combining. If replaced by an algorithm building an **AST copy** or a list of all nodes, output memory may be \(O(n)\), independent of traversal stack size.

## 48. Checking the Two-Stack Invariant in the Evaluator

A practical invariant:

1. Each `Frame(expr,false)` describes **a node whose processing has not started**.
2. Each `Frame(expr,true)` describes **an operation waiting for child results**.
3. `values` holds results of subtrees that finished but have not yet been consumed by their parent.
4. For a valid root AST, when `work` becomes empty there must be **exactly one value** left on `values`.

At each step:

- `Num` completes and pushes a value.
- `Negate` pushes one child node first, then combines.
- `Plus`/`Times` push two children in order **right first, left second**, then combine when both finish.
- A combine consumes the required number of child results and pushes **one** replacement value.

Checking `values.size() == 1` at the end **does not replace** verifying correctness of every operation, but helps catch frame/result balance bugs.

### A Change That Can Break Correctness

~~~java
// Wrong if operator cares about order:
// BigInteger leftValue = values.pop();  // Actually right.
// BigInteger rightValue = values.pop(); // Actually left.
~~~

Because the example currently only has addition and multiplication, swapping left/right **can be masked** by commutativity. Adding `Minus` or `Divide` and testing `10 - 3` catches it immediately. That is one reason to use **non-commutative tests** when verifying a frame/value-stack engine.

## 49. Extending the AST with Subtraction: Do Not Swap Child Results

If you add:

~~~java
// In sealed interface Expr, add Minus to permits.
record Minus(Expr left, Expr right) implements Expr {
    Minus {
        java.util.Objects.requireNonNull(left);
        java.util.Objects.requireNonNull(right);
    }
}
~~~

Then on **entry** to `Minus`, push:

~~~java
// work.push(new Frame(expr, true));
// work.push(new Frame(minus.right(), false));
// work.push(new Frame(minus.left(), false));
~~~

On **combine**:

~~~java
// BigInteger right = values.pop();
// BigInteger left = values.pop();
// values.push(left.subtract(right));
~~~

Result:

\[
10-3=7,\qquad 3-10=-7.
\]

**This is an extension guide, not a complete snippet for `RecursionToIterationLab`** because you must update `permits`, the recursive reference, the entry branch, and the combine branch. Never insert a standalone `record Minus` outside `permits` and assume the sealed hierarchy is complete.

## 50. Do Not Convert to Loops Mechanically

A recursive function on small trees:

~~~java
static int depth(Tree tree) {
    if (tree instanceof Empty) {
        return 0;
    }
    Branch b = (Branch) tree;
    return 1 + Math.max(depth(b.left()), depth(b.right()));
}
~~~

is very close to the mathematical definition and easy to read. Switch to an explicit stack only if:

- Depth is uncontrolled and risks stack overflow.
- You need cancellation, step pausing, or explicit frame tracing.
- You need complex multi-node traversal state driven by policy.
- You want explicit allocation/stack control and profiling supports it.
- The algorithm can be optimized with DP/accumulators obscured by recursion.

For small trees with bounded depth and easily provable recursion, keeping recursion can be the **correct and maintainable choice**.

## 51. Designing Test Oracles: Verify on Small Inputs First

A verification strategy:

~~~text
Small inputs, verifiable by hand
       |
       +-> Reference recursive result
       |
       +-> Iterative result
       |
       v
Compare equality and invariants

Very deep inputs
       |
       +-> Call iterative only
       +-> Compare against closed-form/formula oracle, never call recursive
~~~

Because the recursive algorithm can overflow the stack at large depths, **do not** use deep recursion as the oracle for extreme depth tests. Compare against manual calculations, a suitable formula, or an independent algorithm.

For `RecursionToIterationLab`, small test:

~~~java
static void testShallowAST() {
    Expr expression = new Times(
        new Plus(num(5), num(2)),
        new Negate(num(3))
    );

    check("expected", BigInteger.valueOf(-21),
        iterative(expression));
    check("reference", recursive(expression),
        iterative(expression));
}
~~~

Place this test inside `RecursionToIterationLab`, using the nested types and methods defined in section 46.

## 52. Testing Empty, Single-Node, Left-Skewed, and Balanced Trees

For `Tree` and the traversals:

~~~java
Tree empty = new Empty();

Tree singleton = new Branch(
    7L, new Empty(), new Empty()
);

Tree skewed = new Branch(
    1L,
    new Branch(
        2L,
        new Branch(3L, new Empty(), new Empty()),
        new Empty()
    ),
    new Empty()
);
~~~

Results:

| Tree | Preorder | Inorder | Postorder |
|---|---|---|---|
| Empty | `[]` | `[]` | `[]` |
| Single node 7 | `[7]` | `[7]` | `[7]` |
| Left-skewed 1→2→3 | `[1,2,3]` | `[3,2,1]` | `[3,2,1]` |

For the balanced tree in section 15:

~~~text
Preorder : [5,2,9,1,4]
Inorder  : [2,5,1,9,4]
Postorder: [2,1,4,9,5]
Sum      : 21
~~~

**Crucial check:** each traversal preserves **its own exact order**; an iterative implementation can include all nodes yet fail due to pushing left/right children in the wrong order.

## 53. Testing Graphs with Cycles and Cross Edges

Example:

~~~java
Map<String, List<String>> graph = Map.of(
    "A", List.of("B", "C"),
    "B", List.of("D", "C"),
    "C", List.of("A"),
    "D", List.of()
);
~~~

This graph has cycle `A -> C -> A` and cross edge `B -> C`.

With `dfsWithFrames(graph,"A")`:

~~~text
preorder : [A, B, D, C]
postorder: [D, C, B, A]
~~~

Explanation:

1. Enter A, pick B (first neighbor).
2. Enter B, pick D; D has no children and finishes.
3. Return to B, enter C; C sees A already visited and finishes.
4. Finish B, return to A; C is already visited so not re-entered.
5. Finish A.

**Test separately** `dfsReachable` with visited-on-pop: it does not need to give the **exact same order** on all graphs; only require the **same reachable node set** if that API does not promise exact recursive DFS order.

## 54. Testing Result-Set Invariants When Converting Backtracking

Given input:

~~~java
List<String> input = List.of("A", "B");
~~~

Both recursive and iterative must yield:

~~~text
[]
[B]
[A]
[A, B]
~~~

Note: `List.of()` represents the empty subset, while `List.copyOf(path)` captures a snapshot when a leaf is visited.

A test:

~~~java
static void verifySubsets() {
    List<String> input = List.of("A", "B");
    List<List<String>> expected = List.of(
        List.of(),
        List.of("B"),
        List.of("A"),
        List.of("A", "B")
    );

    if (!expected.equals(subsetsIterative(input))) {
        throw new AssertionError(
            "Wrong output order or backtracking"
        );
    }
}
~~~

**If only the set of subsets matters**, output order may not be critical; however, when **precisely simulating the recursive reference**, checking order catches stage/continuation bugs.

### Duplicate Inputs

With `["A","A"]`, the algorithm generates **subsets by position**, so duplicate outputs under `List.equals` can occur. If the problem requires **unique subsets by value**, add a deduplication policy rather than treating it as a loop-conversion bug.

## 55. Randomized / Property-Based Testing

With a depth-bounded small AST generator:

~~~text
generate(depth):
  if depth==0: Num(small number)
  else:
    randomly pick one of:
      Num
      Negate(generate(depth-1))
      Plus(generate(depth-1),generate(depth-1))
      Times(generate(depth-1),generate(depth-1))
~~~

For every finite AST:

\[
recursive(expr)=iterative(expr).
\]

Other properties:

- A tree with \(n\) `Branch` nodes → preorder/inorder/postorder each have exactly \(n\) elements.
- A tree whose values are all nonnegative → sum result is nonnegative.
- Empty tree → sum is 0.
- Finite graph → DFS with `visited` returns at most \(V\) unique vertices.
- Backtracking \(n\) items → produces \(2^n\) subsets **by index**, if \(n\) is small enough to test.
- `sumToChecked` on non-overflowing input → equals arithmetic reference.

**Do not assume false properties**: sums on DAGs with shared nodes can count a subtree multiple times under occurrence semantics. And operator properties must account for numeric overflow/precision.

## 56. Testing Depth Limits and Resource Budgets

Test progressively:

1. Depth 0, 1, 2.
2. Depth of a few hundred.
3. Depth 10,000.
4. Depth 50,000 or more if the environment permits.

**Do not claim every VM handles the same depth at the same cost.** A 50,000-node AST might fit in one heap and exhaust another. And operations producing giant `BigInteger` values can make arithmetic cost dominate traversal cost.

Deep tests should:

- Use sensible heap/deadline limits in the test environment.
- Avoid calling `toString()` on the entire deep AST.
- Avoid calling recursive `record.equals` over the entire deep structure.
- Avoid trying to catch `StackOverflowError` as the primary verification method for the recursive version.
- Use an independent oracle such as even/odd parity of `Negate` layers.

## 57. Testing Order with Non-Commutative Operators

Add `Minus(left,right)` following section 49 and test:

~~~text
10 - 3 = 7
3 - 10 = -7
10 - (3 - 2) = 9
(10 - 3) - 2 = 5
~~~

This checks accurately that:

- The **left** child frame runs first according to the reference.
- When unwinding, the **right** value is popped first from the value stack.
- `left.subtract(right)` cannot be reversed.

**Trap:** if you only test `Plus`/`Times`, a bug swapping the two child results can pass tests because those operators commute over integers, hiding ordering bugs.

## 58. When Comparing Effects, Use Traces Instead of Direct Console Output

To verify that traversal visits entry/exit points in order, collect **local** events:

~~~java
record Event(String phase, long nodeValue) {}

List<Event> trace = new java.util.ArrayList<>();

// On entering node:
// trace.add(new Event("ENTER", node.value()));

// After left branch:
// trace.add(new Event("BETWEEN", node.value()));

// After right branch:
// trace.add(new Event("LEAVE", node.value()));
~~~

After the algorithm completes, return `List.copyOf(trace)` and compare with the recursive reference. This checks **observable order** without coupling tests to `stdout` or calling I/O at every node.

In real applications, if traversal performs I/O or database updates, you must also test **mid-way failures and rollback/cleanup**. Collecting events in a local list does not prove external effects are automatically transactional.

## 59. Real-World Performance: Call Stack, Heap, and Locality

Big-O helps predict scaling trends, but is not sufficient to pick an implementation:

| Technique | Typical Cost | What to Measure |
|---|---|---|
| Recursion | Call frames, method calls, depth | Stack depth, latency, stack overflow risk |
| While + scalar state | Few new allocations | CPU, loop invariant, overflow |
| `ArrayDeque<Frame>` | Frame objects, heap memory, indirection | Allocation rate, GC, peak heap |
| Manual primitive arrays | Fewer objects, manual index tracking | Readability, bounds, correctness |
| Trampoline | Supplier/step objects | Allocation, GC, JIT inlining |
| Memoized DAG | Cached node results | Key semantics, memory retention |
| Dynamic programming | Storing state by recurrence | Domain correctness, bit complexity |

If data is always shallow, recursion can be clearer and fast enough. If depth is unbounded by external inputs, explicit stacks or DP may be a more stable solution.

**Never assert** "loops are always faster": JIT compilation, escape analysis, branch prediction, data structure layout, allocation counts, and payload sizes all matter.

## 60. Decision Table for Converting Recursion

| Problem Shape | Usually Suitable Choice | Reason |
|---|---|---|
| Single-branch tail recursion, few variables | `while` + accumulator | Simple state, no frames needed |
| Small tree aggregation recursion, bounded depth | Can keep recursion | Close to definition, easy to prove |
| Deep tree, preorder | `Deque<Tree>` | No return values needed |
| Deep tree, inorder | `Deque<Ancestor>` + current pointer | Remembers parent return points |
| Deep tree, postorder | `afterChildren` marker/frame | Processes parent after children |
| AST evaluating two children | Work frames + value stack | Simulates return values |
| Graph with cycles | DFS frames + visited / active set | Guarantees termination, checks cycles |
| DAG with shared nodes | Memo + active/finished states | Avoids recomputation if semantics allow |
| Backtracking with rollback | Stage frames + local mutable path | Tracks branches and cleanup |
| Naive Fibonacci | DP/iterative recurrence | Eliminates redundant subcomputations |
| API needing continuations as values | Trampoline | Decouples computation steps from driver |
| Filesystem/resource graph | Iterative driver + explicit cleanup | Bounds stack and manages resources |

## 61. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Any recursion is bad" | Recursion fits small structures and bounded depth |
| "Java automatically optimizes all tail calls" | There is no tail-call elimination guarantee |
| "Replacing return with while is enough" | You must preserve continuations and child results |
| "Explicit stack makes memory \(O(1)\)" | Multi-branch recursion can still take \(O(h)\) |
| "LIFO vs. FIFO is just syntax" | Turning DFS into BFS changes order and goal |
| "Postorder is just like preorder" | Postorder must process the parent after children |
| "Push left first to pop left first" | LIFO stack: push right first so left pops first |
| "Two child results pop in left, right order" | If left runs then right, stack top is right |
| "Correct addition proves right order" | Commutative addition can hide swapped children |
| "`visited` always makes recursion more accurate" | Can change occurrence-counting semantics on DAGs |
| "Visited means already finished" | Must distinguish GRAY and BLACK in some algorithms |
| "Using a stack removes cycle checks" | Cyclic graphs can still loop infinitely |
| "Non-recursive Fibonacci is automatically \(O(n)\)" | Simulating the call tree can still be exponential |
| "Backtracking can skip rollback" | Path will leak data from other branches |
| "Storing path directly is a snapshot" | Mutable aliasing mutates previously saved outputs |
| "Trampolines have zero allocation cost" | They can allocate many step/supplier objects |
| "Loop skipping exceptions is equivalent" | Changes error semantics |
| "Frame markers don't need to consider I/O" | Effect order and cleanup are part of the contract |
| "A while loop makes external input safe" | Still need budget, depth, overflow, and memory checks |
| "Loops are always faster" | Requires profiling and proper benchmarking |

## 62. Practice Exercises

**Exercise 1 — Classifying recursion.** How do `return n + sum(n - 1)` and `return sum(n - 1, acc + n)` differ regarding tail position?

**Exercise 2 — Call frames.** In `sumTo(3)`, what information does each frame retain that is needed after the child returns?

**Exercise 3 — Converting tail recursion.** Convert `sumTail(n,acc)` into a `while` loop, identifying state variables, preconditions, and the result when `n=5`, `acc=0`.

**Exercise 4 — Proving an invariant.** For the loop summing `1..N`, write an invariant relating `acc` and `current`. Sketch initialization, preservation, and termination proofs.

**Exercise 5 — Overflow.** Why can `acc += current` fail silently when the sum exceeds `long`? State error-reporting and resource-limiting options.

**Exercise 6 — Factorial.** Write factorial using `BigInteger` and a loop. Verify `0!`, `1!`, and `5!`.

**Exercise 7 — `for` loop boundary.** Why is `for(int i=2;i<=n;i++)` risky when `n==Integer.MAX_VALUE`? Propose a way to avoid counter overflow.

**Exercise 8 — Euclid.** Convert `gcd(a,b)=gcd(b,a%b)` to `while`. Identify the invariant and the result of `gcd(54,24)`.

**Exercise 9 — Resource distinction.** Does converting recursion to `Deque<Frame>` necessarily reduce auxiliary space from \(O(h)\) to \(O(1)\)? Explain.

**Exercise 10 — Termination condition.** A recursive function keeps calling itself with identical arguments with no reachable base case. Does converting it to `while` make it terminate?

**Exercise 11 — Preorder.** For a tree with root 5, left child 2, right child 9 having children 1 and 4, give the preorder output. Why must the right child be pushed first?

**Exercise 12 — Inorder.** Convert **left–node–right** traversal to a loop. What does the `ancestors` stack remember?

**Exercise 13 — Postorder.** Why can simply popping a node and calling `out.add(node)` never produce postorder? Explain how to add an `afterChildren` frame.

**Exercise 14 — Two child results.** When traversing left then right with a LIFO stack, which result sits at the top of `values`? How must a subtraction node pop?

**Exercise 15 — Marker.** With `Frame(node,false)` and `Frame(node,true)`, what does `true` represent in the call-stack simulation?

**Exercise 16 — State machine.** A frame contains `stage=0/1/2` for a binary node. What work does each stage perform?

**Exercise 17 — DAG.** One child node is referenced by two parents. How does handling the shared node differ between summing **per occurrence** vs. **per unique node**?

**Exercise 18 — Cycles.** What does the cycle `A->B->C->A` do to a DFS without `visited`? What structure must the loop add?

**Exercise 19 — Gray and black.** When detecting cycles on a directed graph, why distinguish **ACTIVE** nodes from **FINISHED** nodes?

**Exercise 20 — DFS order.** Why can a DFS marking visited on pop differ from a recursive DFS marking visited on node entry when the graph has cross edges?

**Exercise 21 — Neighbor frame.** Define a `DfsFrame(node,nextNeighborIndex)` to simulate recursive DFS. When is the frame popped?

**Exercise 22 — BFS.** How does switching from `push/pop` to `addLast/removeFirst` change the traversal? What goal does BFS serve in unweighted graphs?

**Exercise 23 — Fibonacci.** Does simulating the full recursive call tree with an explicit stack automatically reduce time from exponential to \(O(n)\)? How do you actually eliminate redundant work?

**Exercise 24 — Backtracking.** For `["A","B"]`, list all subsets **by index** in skip-first order. Explain which stage rolls back `path`.

**Exercise 25 — Mutable alias.** Why is `output.add(path)` wrong if `path` is a mutable list continuously backtracked? Write the proper snapshot capture.

**Exercise 26 — Solution budget.** Even without stack overflow, what problem remains when generating all subsets of 40 elements in a loop and storing the entire output?

**Exercise 27 — Trampoline.** Distinguish creating `new More<>(() -> nextStep())` from calling `nextStep()` directly inside recursion.

**Exercise 28 — Data continuations.** Write a `PendingOp` type representing "add a number after the child returns" and explain how a loop uses it.

**Exercise 29 — Exceptions.** A recursive function throws an exception when encountering an invalid node. Is a loop version that merely skips that node still equivalent?

**Exercise 30 — Side effects.** If recursive DFS logs at ENTER, BETWEEN, and LEAVE, does a loop logging each node once preserve behavior? What state is needed?

**Exercise 31 — Resources.** A filesystem DFS keeps `DirectoryStream` instances open across multiple frames. When an exception occurs, what must happen to remaining open streams?

**Exercise 32 — AST.** For `(5+2)*(-3)`, give the result and trace/explain evaluation order and pending continuations.

**Exercise 33 — Deep AST.** Build a chain of 50,000 `Negate` nodes around `Num(7)`. Why should the deep test call only the iterative evaluator and compare against a simple oracle?

**Exercise 34 — Minus.** Extend the AST with `Minus(left,right)`. Why do tests `10-3` and `3-10` catch swapped pops better than tests using only `Plus`?

**Exercise 35 — Complexity.** For an \(n\)-node tree of height \(h\), state the traversal cost of the recursive and iterative evaluators. Should `BigInteger.multiply` always be counted as \(O(1)\)?

**Exercise 36 — Purity.** Does a loop using a local mutable `ArrayList`/`Deque` and returning an immutable list snapshot necessarily produce observable side effects?

**Exercise 37 — Test oracle.** Name three input categories used to cross-check recursion/iteration, and explain why not to call deep recursion as an oracle at depth 100,000.

**Exercise 38 — Choosing a solution.** A parser accepts external input that can build an AST hundreds of thousands of nodes deep, where each step only folds child results. Do you choose recursion, explicit frames, DP, trampoline, or another algorithm? Propose safety checks and tests.

### Suggested Answers

1. `n + sum(n-1)` still performs addition **after** the call, so it is non-tail. `sum(n-1,acc+n)` returns the final call result directly, so it is tail-recursive.
2. Each frame remembers `n`, the return point, and the job "add `n` to the child result." That is the continuation stored implicitly by the call stack.
3. Use `current=n` and `acc=initial`; while `current>0`, update `acc+=current` then `current--`. For `5` it gives `15`; check `n>=0` and overflow as needed.
4. Invariant: \(acc+\sum_{k=1}^{current}k=\sum_{k=1}^{N}k\). Initialized with `acc=0`; each step moves `current` into `acc`; at termination `current=0`, so `acc` is the sum.
5. `long` wraps silently with `+=`. Use `Math.addExact` or `BigInteger`; add an input budget if `n` is too large for practical execution.
6. `acc=BigInteger.ONE`, loop `i=2..n` and `acc=acc.multiply(valueOf(i))`. Results: `0!=1`, `1!=1`, `5!=120`.
7. Incrementing past `Integer.MAX_VALUE` wraps `int` around. Break as soon as `i==n` before incrementing, or use another loop form with resource bounds.
8. `while (b!=0) { r=a%b; a=b; b=r; }` for nonnegative integers. Invariant \(\gcd(a,b)\) stays unchanged; `gcd(54,24)=6`.
9. No. An explicit stack can still hold \(O(h)\) frames, merely moving state storage from the Java call stack to the heap. Only some tail recursions compress to \(O(1)\) variables.
10. No. A loop whose state never makes progress still runs infinitely; a reachable base case and a decreasing progress measure are still needed.
11. Preorder `[5,2,9,1,4]`. Because the stack is LIFO, push **right first** so **left pops first**.
12. `ancestors` remembers parents not yet processed after visiting their left subtree; then pop the parent, process the node, and move to the right child.
13. The node must run **after** both children; use an `afterChildren` marker and push the marker before the child frames.
14. The top of `values` is the **right result**. Pop `right` first, `left` second, then compute `left.subtract(right)`.
15. It represents the **continuation**: "once all children are done, combine/process the parent node."
16. Stage 0 enters the node and goes left; stage 1 receives the left result and goes right; stage 2 receives the right result, combines, and returns to the parent.
17. Per occurrence, the shared node contributes once per path reaching it. Per unique node, it is counted only once; identity and problem semantics must be distinguished.
18. Traversal can spin forever `A→B→C→A`. Add `visited` and, if detecting active cycles, track **GRAY/BLACK** colors or an active set.
19. An edge to GRAY returns to the current DFS path, indicating a directed cycle; an edge to BLACK reaches an already finished node and does not imply a new cycle.
20. A node can be pushed from two paths before being popped. Recursive DFS marks on deep entry and finishes one branch before continuing the parent's iterator; neighbor-index frames simulate this accurately.
21. The frame holds the node and the next neighbor index to try; when no neighbors remain, record postorder and pop the frame.
22. Changing LIFO to FIFO turns depth-first into level-by-level traversal. BFS finds shortest **edge-count** distances from the start in unweighted graphs.
23. No. Simulating the call tree still repeats subproblems. Use memoization or dynamic programming with two states `previous/current`.
24. `[]`, `[B]`, `[A]`, `[A,B]`. Stage 2 removes the last added element after the include branch completes.
25. All outputs point to the same mutable `path`, which rollback mutates. Use `output.add(List.copyOf(path))` to snapshot at each leaf.
26. Output size \(2^{40}\) is huge and storing all subsets exhausts memory/time; use limits, lazy generators, paging, or a per-solution callback consumer.
27. `More` only wraps a supplier for the next step; the loop driver invokes it later. Calling directly creates nested stack frames, defeating the trampoline.
28. For example, `record AddValue(long value) implements PendingOp {}`. Push the pending op; once the child finishes, pop the op and compute `Math.addExact(result,value)` in proper order.
29. No. The loop changed error semantics; equivalence requires throwing/propagating the same error per contract unless a new requirement intentionally alters recovery.
30. No. You need ENTER, BETWEEN, LEAVE stages/milestones and push continuations in exact order. You can test the event list instead of stdout.
31. Close all open `DirectoryStream` handles in cleanup guaranteed to run on error/cancellation paths as well, typically combining `try/finally` or structured resource management.
32. `5+2=7`, `negate(3)=-3`, `7×(-3)=-21`. `Times` frame waits for two child results, `Plus` waits for two children, `Negate` waits for one child.
33. Java does not guarantee tail-call elimination so the recursive evaluator may overflow the stack; deep tests use the loop and the oracle "even negations return 7."
34. Subtraction is non-commutative, so swapped pops yield `3-10=-7` instead of `10-3=7`; addition hides the bug.
35. Tree AST traversal makes \(O(n)\) visits; recursive uses \(O(h)\) call frames, iterative uses \(O(h)\) frames/values on heap. `BigInteger` arithmetic depends on bit length, not \(O(1)\) by default.
36. Not necessarily. Encapsulated mutation with stable outputs and no I/O or shared mutation can preserve pure semantics from the caller's viewpoint.
37. Empty/single-node trees, small balanced/skewed trees, and random depth-bounded ASTs. On very deep inputs, avoid calling recursion as an oracle because it can fail on stack depth rather than functional correctness.
38. For a finite yet very deep AST, explicit frames or an iterative evaluator is appropriate; validate input/cycles, node budget, errors, overflow/resources, and test small values plus deep oracles. DP/memo only applies if subexpressions are shared and semantics allow. Trampoline works too but increases allocations.

## 63. Checklist for Converting Recursion to a Loop

1. **Goal:** Are you converting due to stack overflow, operation optimization, or explicit state control?
2. **Input domain:** Is data finite, nonnegative, non-null, and acyclic per contract?
3. **Base case:** When does it return a value or throw an error?
4. **Progress:** Is there a decreasing measure or finite unvisited node set?
5. **Tail recursion:** Does any work remain after the child call?
6. **Accumulator:** Which variable holds the already-computed part?
7. **Invariant:** Are initialization, preservation, and termination explicitly stated?
8. **Frames:** What parameters, stages, locals, and continuations did each implicit call hold?
9. **LIFO:** Are children pushed in reverse desired order where needed?
10. **Preorder:** Does processing node before children match the contract?
11. **Inorder:** Are pending parents preserved between the two branches?
12. **Postorder:** Is there a marker to process the parent after children?
13. **Return values:** Is there a value stack or result field on parent frames?
14. **Pop order:** Is right popped before left in binary postorder?
15. **Non-commutative:** Have you tested subtraction, string concatenation, or ordered operators?
16. **Graphs:** Have you distinguished trees, DAGs, and cyclic graphs?
17. **Visited:** Should it mark on entry or pop, and does that alter order or semantics?
18. **GRAY/BLACK:** Do you need to distinguish active from finished nodes?
19. **Memo:** Do you truly want a shared node computed once?
20. **BFS/DFS:** Does stack vs. queue match the intended goal?
21. **Backtracking:** Does state roll back at the exact right stage?
22. **Snapshots:** Does output leak mutable paths or references?
23. **Budgets:** Are depth, node count, solution count, deadlines, and memory bounded?
24. **Overflow:** Is arithmetic checked via `Math.*Exact` or an appropriate numeric type?
25. **Exceptions:** Are failure paths and short-circuiting preserved?
26. **Side effects:** Has I/O/logging order changed?
27. **Resources:** Are all resources closed on completion, exceptions, and cancellation?
28. **Purity:** Have you separated local encapsulated mutation from shared mutable state?
29. **Tests:** Do you have recursive references for shallow inputs and alternative oracles for deep inputs?
30. **Complexity:** Have you accounted properly for \(O(n)\), \(O(h)\), memoization, and `BigInteger` bit complexity?
31. **Performance:** Did you profile/benchmark instead of just assuming loops are faster?
32. **Readability:** Is the explicit state machine easier to maintain than the original recursion?
33. **Java runtime:** Have you avoided relying on unguaranteed tail-call optimization?
34. **Architecture:** Is the functional core clean while effects/resources live in the shell?

## 64. Summary

Recursion offers an expression close to mathematical structure, yet each call can hold **parameters, local variables, return points, and pending results** on the Java call stack. **Converting recursion to a loop with explicit state** means identifying that exact information and moving it into **state variables, accumulators, frames, value stacks, or data-represented continuations**.

For **tail recursion**, a `while` loop updating state variables is usually sufficient. For **non-tail recursion**, especially when combining multiple child results, you must store **continuation points**: `ENTER/AFTER_CHILDREN` frames, stage 0/1/2 markers, a value stack, or a trampoline. Preorder, inorder, and postorder differ by just a few push/pop placements, yet ordering mistakes alter semantics—particularly with non-commutative operators or side effects.

For **DAGs and cyclic graphs**, `visited`, **ACTIVE/FINISHED** states, memoization, and distinguishing **per-occurrence vs. per-unique-node** counting determine correctness. In **backtracking**, rollback and path snapshots are just as critical as branch exploration logic. The Java 17 AST example shows that a frame/value-stack evaluator handles deep expressions without accumulating recursive Java calls; in exchange, the explicit stack still uses heap memory and carries state-management overhead.

In **FUNCTIONAL_PROGRAMMING** thinking, the goal is not eliminating all recursion or all local mutation. The goal is to **represent state explicitly, protect published values, preserve value/error/ordering rules, and separate effects from computation**. Choose recursion when it is clear and depth is bounded; choose loops/explicit frames when high depth or continuation control is needed; choose memoization/DP when subproblems genuinely repeat. A successful transformation does not merely "run"—it has **stated invariants, tests, and clearly understood resource bounds**.
