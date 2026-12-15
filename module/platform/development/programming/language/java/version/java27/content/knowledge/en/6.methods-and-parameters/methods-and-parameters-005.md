# Recursion, Base Cases, and Stack Limits

Recursion is a technique in which a method calls itself, directly or through another method, to solve a problem by breaking it down into smaller subproblems. In Java 27, every method invocation requires its own execution context on the stack of the running thread. Therefore, a recursive call must have a clear **base case** and must make progress toward that condition; otherwise, the program can repeat calls indefinitely until a **StackOverflowError** is thrown.

Recursion is particularly useful for data structures and problems with naturally repetitive structure such as trees, graphs, divide-and-conquer algorithms, and directory traversal. This lesson focuses on how to design safe recursive calls, understand stack limits, and know when to use loops or other techniques.

## 1. How Does Recursion Work?

A recursive method can call itself to process a smaller version of the original problem.

For example, the sum of integers from 1 to n can be defined as follows:

- If n equals 0, the sum is 0.
- If n is greater than 0, the sum is n plus the sum from 1 to n - 1.

We have the formula:

\[
S(n) =
\begin{cases}
0 & \text{when } n = 0 \\
n + S(n-1) & \text{when } n > 0
\end{cases}
\]

Java implementation:

~~~java
public class RecursiveSum {
    static int sumTo(int n) {
        if (n == 0) {
            return 0;
        }

        return n + sumTo(n - 1);
    }

    public static void main(String[] args) {
        System.out.println(sumTo(5)); // 15
    }
}
~~~

When **sumTo(5)** is called, the subsequent calls are **sumTo(4)**, **sumTo(3)**, **sumTo(2)**, **sumTo(1)**, and **sumTo(0)** in turn. Upon reaching **sumTo(0)**, the method returns 0. The earlier calls then finish in reverse order.

~~~text
sumTo(5)
  = 5 + sumTo(4)
          = 4 + sumTo(3)
                  = 3 + sumTo(2)
                          = 2 + sumTo(1)
                                  = 1 + sumTo(0)
                                          = 0

When unwinding:
sumTo(0) = 0
sumTo(1) = 1
sumTo(2) = 3
sumTo(3) = 6
sumTo(4) = 10
sumTo(5) = 15
~~~

The key point is that each call solves a portion of the problem, and the results are combined as the calls return.

## 2. Two Essential Components of a Recursive Solution

A correct recursive solution typically has two components:

1. **Base case:** the simplest case that can return a result directly without making further recursive calls.
2. **Recursive case:** divides the current problem into one or more smaller subproblems, calls the method to solve them, and combines the results.

For the **sumTo** example:

~~~java
static int sumTo(int n) {
    if (n == 0) {       // Base case
        return 0;
    }

    return n + sumTo(n - 1); // Recursive case
}
~~~

### 2.1. The Base Case Must Cover Valid Cases

If the method is only defined for non-negative integers, clearly specify how negative numbers are handled. Invalid inputs can be rejected:

~~~java
static int sumTo(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n == 0) {
        return 0;
    }

    return n + sumTo(n - 1);
}
~~~

The condition **n == 0** is the base case. The condition **n < 0** is input validation. The two conditions serve different roles: one defines the result of the problem, while the other guards the input domain supported by the method.

A method can have multiple base cases. For example, factorial calculation can stop at both 0 and 1:

~~~java
static long factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n == 0 || n == 1) {
        return 1L;
    }

    return n * factorial(n - 1);
}
~~~

### 2.2. Each Step Must Move Closer to the Base Case

Having a base case is not enough. The recursive step must change the data in a direction that eventually reaches the base case.

In **sumTo(n)**, the parameter decreases by one on each call:

~~~text
n = 5 -> 4 -> 3 -> 2 -> 1 -> 0
~~~

A useful check is to identify a quantity measuring how much of the problem remains, often called a *measure* or *variant*. This quantity should:

- Have a suitable lower bound, typically a non-negative integer.
- Decrease after each recursive step.
- Enter the base case upon reaching the boundary value.

For example, in **sumTo(n)**, the measure is n. For array traversal, the measure might be the number of remaining elements. For binary search, the measure is the length of the search range.

If a recursive call does not decrease this quantity, the method can loop indefinitely.

## 3. The Method Call Stack

Whenever a method is invoked, the JVM creates a **stack frame** for that invocation on the executing thread's stack. This frame holds the context needed for the method to execute and return, including the local variable array, operand stack, and return-handling information.

When one method calls another, the new call's frame is placed on top of the waiting frame. When the called method finishes, its corresponding frame is popped from the stack and the thread resumes at the call site.

Recursion follows the exact same rule. Each time a method calls itself, it is a distinct invocation with its own parameters and local variables.

### 3.1. Illustrating Stack Frames

For the call **sumTo(3)**, the stack grows in sequence:

~~~text
Start:
┌────────────────────┐
│ sumTo(3)            │
└────────────────────┘

After calling sumTo(2):
┌────────────────────┐
│ sumTo(2)            │
├────────────────────┤
│ sumTo(3) waiting    │
└────────────────────┘

After calling sumTo(1):
┌────────────────────┐
│ sumTo(1)            │
├────────────────────┤
│ sumTo(2) waiting    │
├────────────────────┤
│ sumTo(3) waiting    │
└────────────────────┘

After calling sumTo(0):
┌────────────────────┐
│ sumTo(0)            │
├────────────────────┤
│ sumTo(1) waiting    │
├────────────────────┤
│ sumTo(2) waiting    │
├────────────────────┤
│ sumTo(3) waiting    │
└────────────────────┘
~~~

When **sumTo(0)** returns, its frame is removed. Then **sumTo(1)** resumes computing and returns, followed by **sumTo(2)**, and finally **sumTo(3)**.

Each frame retains the state of a single invocation. Therefore, local variables with the same name across different invocations do not overwrite one another.

### 3.2. The Stack Belongs to the Thread

Each Java thread has its own JVM stack. When a thread executes recursion, the frames of those invocations accumulate on that thread's own stack.

This means:

- One thread's recursion depth does not directly increase the number of frames on another thread's stack.
- Multiple threads can run recursion concurrently, each subject to its own stack limit.
- Spawning additional threads is not a fix for a recursive algorithm with uncontrolled depth.

Do not confuse stack frames with Java objects. A frame stores the execution context of an invocation; objects created by Java code are managed according to the JVM memory model. Just because a local variable holds a reference does not mean the entire object it references resides inside that frame.

## 4. StackOverflowError and Its Causes

**StackOverflowError** is an error in the **Error** hierarchy thrown by the JVM when a thread requires more stack space than the JVM can provide for that thread.

A common cause is recursion that is too deep or lacks a base case. The following example never reaches a base case:

~~~java
static void repeat() {
    repeat();
}
~~~

Each call to **repeat()** creates a new call before the current one can finish. The stack grows continuously and can eventually exceed its limit.

Another bug is having a base case while the recursive step fails to make progress:

~~~java
static int countDown(int n) {
    if (n == 0) {
        return 0;
    }

    return countDown(n); // Bug: n does not change
}
~~~

For any non-zero n, the call always keeps the same parameter and never reaches the base case.

Another example can terminate for small inputs yet remain dangerous for large inputs:

~~~java
static long factorial(int n) {
    if (n <= 1) {
        return 1L;
    }

    return n * factorial(n - 1);
}
~~~

For a very large n, the number of nested calls is also very large. Even if the mathematical result did not overflow, the recursion depth could still exceed the stack limit.

### 4.1. Distinguishing Logic Bugs from Resource Limits

When encountering **StackOverflowError**, check:

1. Is there a base case?
2. Can all paths reach the base case?
3. Does the parameter or data slice genuinely make progress?
4. Does any branch recursively call itself with the exact same data?
5. Is the maximum depth reasonable for real-world input sizes?
6. Can the algorithm be replaced by a loop or an explicit data structure?

If the method lacks a base case, it is a logic bug. If the method can terminate yet requires hundreds of thousands or millions of frames, the design may still be unsuitable for runtime resource limits.

### 4.2. Do Not Rely on a Fixed Stack Depth

Java does not specify a fixed safe recursion depth applicable to all programs. The depth can vary depending on the JVM, operating system, thread configuration, local data, and how the compiler/JIT compiles the code.

Therefore, do not write logic assuming "recursion is safe up to exactly N calls" based on a number observed on a development machine. Analyze the maximum depth relative to data size, test in the target deployment environment, and choose an algorithm with appropriate memory bounds.

Increasing a thread's stack size via JVM configuration options can shift the failure threshold in a specific environment. That is neither proof that the algorithm is safe nor a substitute for fixing non-terminating recursion or unbounded depth growth.

## 5. Designing Correct Recursion: Factorial Example

The factorial of a non-negative integer is defined as:

\[
n! =
\begin{cases}
1 & \text{when } n = 0 \\
n \times (n-1)! & \text{when } n > 0
\end{cases}
\]

An implementation with input domain validation and overflow detection:

~~~java
public class FactorialExample {
    static long factorial(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        if (n == 0 || n == 1) {
            return 1L;
        }

        return Math.multiplyExact((long) n, factorial(n - 1));
    }

    public static void main(String[] args) {
        System.out.println(factorial(5)); // 120
        System.out.println(factorial(20));
        // factorial(21) throws ArithmeticException because long overflows
    }
}
~~~

Three points to note:

- The base case returns 1 for 0 and 1.
- Each call decrements n by one, so valid inputs eventually reach the base case.
- **Math.multiplyExact** detects multiplication exceeding the range of long and throws **ArithmeticException**.

This example highlights two distinct limits: stack depth limits and numeric type range limits. Addressing one limit does not automatically resolve the other.

## 6. Direct and Indirect Recursion

### 6.1. Direct Recursion

Direct recursion occurs when a method calls itself:

~~~java
static int sumTo(int n) {
    if (n == 0) {
        return 0;
    }

    return n + sumTo(n - 1);
}
~~~

This is the easiest form to recognize.

### 6.2. Indirect or Mutual Recursion

Indirect recursion, also known as mutual recursion, occurs when one method calls a second method, and the second method calls back into the first, possibly through several intermediate methods.

Example checking whether a non-negative integer is even or odd:

~~~java
public class MutualRecursion {
    static boolean isEven(int n) {
        if (n == 0) {
            return true;
        }

        return isOdd(n - 1);
    }

    static boolean isOdd(int n) {
        if (n == 0) {
            return false;
        }

        return isEven(n - 1);
    }

    public static void main(String[] args) {
        System.out.println(isEven(8)); // true
        System.out.println(isOdd(8));  // false
    }
}
~~~

Both methods have their own base cases and each call decrements n. If a base case is omitted or the parameter is not decremented, the alternating call chain can also lead to **StackOverflowError**.

When reading large codebases, trace call chains across methods rather than checking only whether a single method calls itself.

## 7. Recursion with Data Structures

Recursion naturally fits self-similar structures such as trees, linked lists, nested expressions, or subdirectories.

### 7.1. Binary Tree Traversal

Each node of a binary tree can have a left subtree and a right subtree. A node can be defined using a record:

~~~java
record Node(int value, Node left, Node right) {
}
~~~

An example tree:

~~~text
          10
         /  \
        5    15
       / \     \
      3   7     20
~~~

Inorder traversal (left, node, right) can be written recursively:

~~~java
static void inorder(Node node) {
    if (node == null) {
        return;
    }

    inorder(node.left());
    System.out.print(node.value() + " ");
    inorder(node.right());
}
~~~

**null** is the base case because an absent subtree has no nodes left to visit. Each call moves to a smaller subtree.

For a tree with n nodes, inorder traversal visits each node once and thus has time complexity O(n). Stack depth depends on the tree height h, i.e., O(h). A balanced tree typically has height around O(log n), whereas a skewed tree can have height O(n).

### 7.2. Recursive Binary Search

Binary search applies directly only when the array is already sorted in the appropriate order. Each step compares the middle element and discards half of the search range.

~~~java
static int binarySearch(int[] values, int target, int left, int right) {
    if (left > right) {
        return -1;
    }

    int middle = left + (right - left) / 2;

    if (values[middle] == target) {
        return middle;
    }

    if (values[middle] < target) {
        return binarySearch(values, target, middle + 1, right);
    }

    return binarySearch(values, target, left, middle - 1);
}
~~~

Invocation:

~~~java
int[] values = {2, 5, 8, 12, 16, 23, 38};
int index = binarySearch(values, 16, 0, values.length - 1);

System.out.println(index); // 4
~~~

The base case **left > right** indicates that the search range is empty and the element was not found. Each step narrows the search interval by roughly half.

Time complexity is O(log n), and stack depth is also O(log n). This is an example of recursion whose depth grows slowly with data size.

### 7.3. Graph Traversal and Cycle Detection

Graphs can contain cycles. If a DFS method recursively visits adjacent vertices without tracking visited vertices, two mutually connected vertices can call each other endlessly.

Use a shared **visited** set across the entire traversal:

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

static void depthFirstSearch(
        int current,
        Map<Integer, List<Integer>> graph,
        Set<Integer> visited) {

    if (!visited.add(current)) {
        return;
    }

    System.out.println(current);

    for (int neighbor : graph.getOrDefault(current, List.of())) {
        depthFirstSearch(neighbor, graph, visited);
    }
}
~~~

Example call:

~~~java
Map<Integer, List<Integer>> graph = Map.of(
        1, List.of(2, 3),
        2, List.of(1, 4),
        3, List.of(1, 4),
        4, List.of(2, 3)
);

Set<Integer> visited = new HashSet<>();
depthFirstSearch(1, graph, visited);
~~~

**visited.add(current)** returns false if the vertex is already in the set. When that happens, the method stops the current branch. The visited set is shared state across calls; do not create a new set on each call, as that would lose the ability to detect vertices visited in other branches.

With an adjacency list representation, DFS takes O(V + E) time, where V is the number of vertices and E is the number of edges. Worst-case recursion depth can be O(V). For very deep or large graphs, consider iterative DFS with an explicit stack.

## 8. Recursion Depth, Time, and Memory

When analyzing a recursive method, consider at least three factors:

- **Number of calls:** total number of times the method executes.
- **Maximum depth:** number of simultaneously nested calls at the deepest point.
- **Work per call:** computations or operations performed within a single frame.

Two algorithms can have the same number of calls yet different maximum depths and memory usage.

| Problem | Typical Call Count or Time | Stack Depth |
|---|---|---|
| Linearly recursive sum from 1 to n | O(n) | O(n) |
| Recursive factorial | O(n) | O(n) |
| Binary search | O(log n) | O(log n) |
| Traversing a tree with n nodes | O(n) | O(h), where h is tree height |
| Unmemoized recursive Fibonacci | O(2^n) as a common upper bound | O(n) |
| Graph DFS | O(V + E) | O(V) in the worst case |

Complexity does not tell you only about execution time. Stack depth helps predict the risk of using too many stack frames. An algorithm with O(n) time can still be unsuitable if its recursion depth is also O(n) and n can be very large.

### 8.1. Fibonacci and Repeated Calls

Fibonacci definition:

\[
F(n) =
\begin{cases}
0 & n = 0 \\
1 & n = 1 \\
F(n-1) + F(n-2) & n > 1
\end{cases}
\]

A direct implementation:

~~~java
static long fibonacci(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n <= 1) {
        return n;
    }

    return fibonacci(n - 1) + fibonacci(n - 2);
}
~~~

This is easy to understand, but it recomputes many values. For instance, **fibonacci(5)** calls **fibonacci(4)** and **fibonacci(3)**. Both branches go on to call **fibonacci(3)** or **fibonacci(2)**, causing the same subproblems to be solved multiple times.

The time upper bound is commonly described as O(2^n), while stack depth is O(n). Additionally, type **long** has a representation limit, so results will overflow if sufficiently large indices are computed.

### 8.2. Memoization: Caching Subproblem Results

Memoization caches computed results for reuse instead of re-solving the same subproblem.

~~~java
import java.math.BigInteger;

public class FibonacciMemo {
    static BigInteger fibonacci(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        BigInteger[] memo = new BigInteger[n + 1];
        return fibonacci(n, memo);
    }

    private static BigInteger fibonacci(int n, BigInteger[] memo) {
        if (n <= 1) {
            return BigInteger.valueOf(n);
        }

        if (memo[n] != null) {
            return memo[n];
        }

        memo[n] = fibonacci(n - 1, memo)
                .add(fibonacci(n - 2, memo));

        return memo[n];
    }

    public static void main(String[] args) {
        System.out.println(fibonacci(100));
    }
}
~~~

For each index, the result is computed only once. The number of states is O(n), so the number of calls and cumulative computation take O(n) BigInteger operations; actual arithmetic cost also depends on the size of the numbers. Stack depth remains O(n), and the memo array uses O(n) references.

Memoization eliminates redundant work, but it does not by itself reduce recursion depth. If n can be very large, an iterative version is usually safer for the stack.

## 9. Tail Recursion and Java's Limitations

A recursive call is called **tail recursion** when the recursive call is the final operation of the method before returning its result. Example:

~~~java
static long sumTail(int n, long accumulator) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n == 0) {
        return accumulator;
    }

    return sumTail(n - 1, accumulator + n);
}
~~~

The **sumTail** call is in the final position. No further computation remains after the call returns.

In some languages or runtimes, the compiler can transform tail recursion into a loop to reduce stack frames. However, **Java does not guarantee tail-call elimination** in its language specification or the JVM. Do not assume that tail recursion will automatically use O(1) stack memory.

In Java, if you need to handle very large iteration counts, write an explicit loop or use an explicit data structure to manage state.

## 10. Converting Recursion to Loops

Many linear recursive algorithms can be rewritten using loops. For example, summing from 1 to n:

~~~java
static long sumToIterative(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    long sum = 0;

    for (long current = 1; current <= n; current++) {
        sum += current;
    }

    return sum;
}
~~~

Compare with the recursive version:

~~~java
static long sumToRecursive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }

    if (n == 0) {
        return 0;
    }

    return n + sumToRecursive(n - 1);
}
~~~

| Criterion | Recursion | Iteration (Loop) |
|---|---|---|
| Representation | A call processes a smaller subproblem | Updates state within the same method |
| Termination condition | Base case | Loop condition |
| Pending state | Stored in stack frames | Usually stored in local variables or data structures |
| Stack depth | Can grow with the number of recursive steps | Generally does not grow with iteration count |
| Best suited for | Trees, nested structures, divide and conquer | Long linear loops, sequential processing, low stack limits |

In the linear sum example, the loop uses O(1) auxiliary memory under the algorithmic model, whereas recursion uses O(n) stack frames. For trees or divide-and-conquer algorithms, recursion can express the problem structure more naturally. When stack overflow must be avoided, a **Deque** can serve as an explicit stack to manage the nodes to process manually.

### 10.1. Using an Explicit Stack for Tree Traversal

Preorder traversal (node, left, right) can be written with a loop and **Deque**:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

static void preorderIterative(Node root) {
    if (root == null) {
        return;
    }

    Deque<Node> stack = new ArrayDeque<>();
    stack.push(root);

    while (!stack.isEmpty()) {
        Node node = stack.pop();
        System.out.print(node.value() + " ");

        if (node.right() != null) {
            stack.push(node.right());
        }

        if (node.left() != null) {
            stack.push(node.left());
        }
    }
}
~~~

Pushing the right child before the left child ensures the left child is popped first, matching preorder order. This approach still requires O(h) memory for a typical tree, but the state lives in a collection rather than recursive call stack frames. The program can explicitly control the structure and memory usage.

## 11. Common Recursion Design Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Missing base case | Calls continue until the stack runs out | Identify the simplest case and return directly |
| Unreachable base case | Recursion does not terminate for that input | Check the direction of parameter change in every branch |
| Parameter does not change | Repeats the same problem | Reduce problem size or update indices/bounds |
| Missing a branch in a tree | Fails to traverse all data | Check all child branches required by the algorithm |
| Recomputing the same subproblems | Time grows rapidly | Use memoization or dynamic programming |
| Recursion too deep | Can throw StackOverflowError | Use a loop or explicit stack when depth is large |
| Not validating input data | Wrong results or unclear errors | Define the input domain and validate at the method boundary |
| Using a numeric type that is too small | Result overflows even if recursion terminates | Choose an appropriate type, using Math.addExact, Math.multiplyExact, or BigInteger when needed |

### 11.1. Do Not Use try-catch to Hide Non-Terminating Recursion

**StackOverflowError** belongs to **Error**, not a normal business exception that an algorithm should catch to continue. Catching this error and continuing execution generally cannot restore a valid program state.

Fix the root cause: the base case, parameter progress, maximum depth, or choice of algorithm. You may log the error at an appropriate layer for diagnostics, but do not treat catching **StackOverflowError** as a recursion control strategy.

### 11.2. Be Careful with Multi-Branch Recursive Calls

A method can make multiple recursive calls within a single execution:

~~~java
static int countPaths(int steps) {
    if (steps < 0) {
        return 0;
    }

    if (steps == 0) {
        return 1;
    }

    return countPaths(steps - 1) + countPaths(steps - 2);
}
~~~

This method illustrates splitting a problem into two branches. Each branch creates a new call and can repeat many states. Without caching results, the number of calls grows rapidly.

When designing branching recursion, analyze branch count, depth, and duplicate states; verifying that parameters decrease is not enough by itself to evaluate efficiency.

## 12. Process for Designing and Testing a Recursive Method

When solving a problem with recursion, follow this sequence:

1. **Define the problem and input domain.** For example, can the input be negative? Can the array be null? How is an empty tree represented?
2. **Write the mathematical definition or decomposition rule.** Determine the result to return and how the larger problem's result depends on smaller subproblems.
3. **Define the base case.** Cover the smallest cases and all valid termination states.
4. **Write the recursive case.** Each call must solve a smaller subproblem or move closer to the base case.
5. **Prove progress.** Identify the quantity that decreases at each step and ensure no branch stays unchanged or moves away indefinitely.
6. **Analyze complexity.** Estimate call count, maximum depth, and auxiliary memory.
7. **Test boundaries.** Test empty cases, minimum size, single element, large data, and invalid data.
8. **Choose the appropriate execution structure.** If depth can be large, consider a loop or explicit stack.

A basic set of test cases for **sumTo** could include:

| Input | Expected Result |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 5 | 15 |
| 10 | 55 |
| -1 | Throws IllegalArgumentException |

For problems with data structures, add empty structure, single-node, skewed tree, and multi-branch tree cases. These cases help uncover missing base cases and skipped-branch bugs.

## 13. Comprehensive Example: Summing Tree Nodes

A complete example using a record for tree nodes, a recursive method to compute the sum, and a main method for testing:

~~~java
public class TreeSumExample {
    record Node(int value, Node left, Node right) {
    }

    static long sum(Node node) {
        if (node == null) {
            return 0L;
        }

        return node.value()
                + sum(node.left())
                + sum(node.right());
    }

    public static void main(String[] args) {
        Node root = new Node(
                10,
                new Node(5,
                        new Node(3, null, null),
                        new Node(7, null, null)),
                new Node(15,
                        null,
                        new Node(20, null, null))
        );

        System.out.println(sum(root)); // 60
        System.out.println(sum(null)); // 0
    }
}
~~~

Analysis:

- **Node** is a record representing a node and two subtrees.
- **sum(null)** is the base case, returning 0 because an empty tree has no values.
- For a non-null node, the method adds the current node's value to the sums of the left and right subtrees.
- Each branch descends into a subtree, making the subproblem smaller.
- Each node is processed once, so time complexity is O(n).
- Stack depth depends on tree height h, so stack memory is O(h).

If the tree can be heavily skewed and contain a large number of nodes, consider an iterative version with **Deque** to manage the stack explicitly.

## 14. Key Takeaways

- Recursion is a technique that solves a problem by having a method call itself directly or indirectly.
- A solution needs a clear base case and recursive case.
- Each step must bring the problem closer to the base case.
- Each nested call requires a stack frame on the running thread's stack.
- **StackOverflowError** can occur when recursion depth exceeds the stack limit.
- Java does not guarantee tail-call optimization; do not rely on tail-call elimination to handle large depths.
- Analyze call count, maximum depth, and work per call.
- Memoization reduces repeated computation, but does not by itself eliminate recursion depth.
- Loops or **Deque** are appropriate choices when stack frame count must be controlled or depth can be very large.
- Choose recursion when it clarifies problem structure and depth remains controllable.

## Official References

- [Java Virtual Machine Specification, Java SE 27 — Java Virtual Machine Stacks](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-2.html#jvms-2.5.2)
- [Java Virtual Machine Specification, Java SE 27 — Errors](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-2.html#jvms-2.10)
- [StackOverflowError API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/StackOverflowError.html)
- [Deque API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Deque.html)
- [ArrayDeque API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ArrayDeque.html)
- [Math API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html)
- [BigInteger API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html)
