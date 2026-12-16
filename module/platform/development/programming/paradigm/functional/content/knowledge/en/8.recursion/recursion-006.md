# Stack Limits in Java and the Risk of StackOverflowError

A recursive function with a **correct stopping point** can still cause a Java application to fail before reaching it. The common reason is that each incomplete call needs a **stack frame**; when nested calls exceed the thread's stack capacity, the JVM can throw `StackOverflowError`. Recursion is highly expressive in **FUNCTIONAL_PROGRAMMING**, yet algorithmic correctness cannot be separated from the execution model, data depth, and resource limits.

This lesson belongs to the **Recursion** chapter in the **FUNCTIONAL_PROGRAMMING** module, where learners develop pure-function thinking, immutable data, higher-order functions, composition, recursion, and lazy evaluation. The focus here is **stack overflow risk in Java**, how to reason about resources, and how to pick alternative implementations while keeping data transformations clear and testable.

~~~text
Recursive function:
   compute(100000)
       |
       v
   compute(99999)
       |
       v
   compute(99998)
       |
      ...
       |
   Every unreturned call holds a stack frame
       |
       v
   Thread stack budget is bounded
       |
       v
   StackOverflowError can occur
   before reaching the base case
~~~

**Learning outcomes:** after this lesson, you will be able to:

- Explain the **call stack**, **stack frames**, recursive call lifecycle, and the difference between recursion depth and input size.
- Distinguish **termination** (mathematically stops), **stack safety** (does not exceed the stack), and **resource boundedness** (meets CPU/heap/deadline limits).
- State the roles of `StackOverflowError`, `OutOfMemoryError`, `Error`, `RuntimeException`, and recovery boundaries.
- Understand why **tail recursion is not guaranteed by Java 17 to optimize into a loop**.
- Identify infinite recursion bugs, cyclic object graphs, overly deep nested data, and recursion triggered indirectly via callbacks.
- Estimate \(O(n)\) and \(O(h)\) complexities, simultaneous active frames, and explicit-stack costs.
- Convert examples into **loops**, **DFS with `ArrayDeque`**, **postorder with frame state**, or **heap-allocated trampolines**.
- Design and test a **Java 17** program processing deep data trees without relying on a recursive call stack.
- Establish depth limits, input size caps, request timeouts, and metrics before deploying algorithms to production.

**Convention:** "stack" in this lesson generally refers to the **JVM stack of a running Java thread**, not `java.util.Stack` or a heap-allocated `Deque`. Examples use Java 17; the exact depth triggering `StackOverflowError` **is not fixed** across machines, JVMs, or configurations.

## 1. Call Stack: Why Does Self-Calling Consume Stack?

An ordinary method call needs execution state such as the running method, local variables/arguments, the JVM operand stack, and return linkage back to the caller. The JVM models this state region as a **frame**.

When one method calls another (including itself), the caller's frame **does not vanish** because it is still waiting for the result. A fresh frame is used for the subcall.

~~~java
static int addDown(int n) {
    if (n == 0) {
        return 0;
    }
    return n + addDown(n - 1);
}
~~~

For `addDown(3)`:

~~~text
Call stack at deepest point:

TOP   addDown(0)  -> returns 0
      addDown(1)  -> waits for 1 + subresult
      addDown(2)  -> waits for 2 + subresult
BASE  addDown(3)  -> waits for 3 + subresult

Unwinding:
  addDown(0) = 0
  addDown(1) = 1
  addDown(2) = 3
  addDown(3) = 6
~~~

The maximum frame depth for the `addDown` chain alone is **4** for `n=3` when counting the base case. Real programs also have caller frames above `addDown` and other calls.

### 1.1. A Frame Holds More Than One Variable `n`

A JVM frame holds a local-variable array, an operand stack, and related metadata. Memory used depends on:

- Method bytecode and expressions.
- Count and types of arguments/local variables.
- Interpreter/JIT mode and JVM optimizations.
- Debugging, profiling, or instrumentation flags.
- CPU architecture and implementation details.

Therefore, **there is no universal formula** like "each Java call takes exactly 32 bytes" valid across all methods and JVMs.

### 1.2. Stacks Are Per-Thread, Not One Shared Global Call Stack

Each traditional Java thread has its own JVM stack serving its calls. Two threads running the same recursive function **do not share the same frame chain**.

~~~text
Thread A           Thread B
  f(1000)             f(800)
   f(999)              f(799)
    ...                 ...

  stack A             stack B
~~~

This does not mean many threads have infinite memory: the number of threads and each thread's stack size jointly contribute to **process and OS resource limits**.

## 2. What Is `StackOverflowError`?

`java.lang.StackOverflowError` is a **subclass of `VirtualMachineError`**, placing it in the `Error` hierarchy:

~~~text
Throwable
 ├─ Exception
 │   └─ RuntimeException
 └─ Error
     └─ VirtualMachineError
         ├─ StackOverflowError
         └─ OutOfMemoryError
~~~

In the JVM model, `StackOverflowError` occurs when thread execution needs to extend its stack region beyond allowed limits; `OutOfMemoryError` relates to situations where the JVM lacks required memory resources, including certain thread/stack creation or heap allocation failures.

### 2.1. Example of Recursion Without a Base Case

~~~java
static void forever() {
    forever();
}
~~~

This function has no stopping point; as it keeps opening frames, it can overflow the stack. **Never run such an example inside a live service or shared demo environment.** It demonstrates a termination bug, not a way to benchmark stack limits.

### 2.2. Recursion With a Base Case Can Still Overflow

~~~java
static long countDown(long n) {
    if (n == 0) {
        return 0;
    }
    return 1 + countDown(n - 1);
}
~~~

At `n=100_000` on typical Java setups, the risk of `StackOverflowError` is high even though mathematically the function stops in 100,000 steps. The exact threshold depends on JVM, configuration, and code, so **never claim every machine overflows at 100,000 or survives 10,000**.

### 2.3. This Is Not a Normal Input-Validation Error

~~~java
try {
    // someDeepRecursiveCall();
} catch (StackOverflowError error) {
    // Do not treat this as normal business control flow.
}
~~~

Because `StackOverflowError` is an `Error`, do not turn it into control flow like "if the stack fills up, retry." When the stack is exhausted, logging, constructing exceptions, cleanup, or continuing computation can also fail; application state and resources must be re-evaluated.

The **primary fix** is changing the algorithm, bounding inputs, or picking an approach that avoids deep call stacks, rather than wrapping code in `catch (Error)`.

## 3. How `StackOverflowError` Differs from `OutOfMemoryError`

| Aspect | `StackOverflowError` | `OutOfMemoryError` |
| --- | --- | --- |
| Directly tied to | Frame depth/size exceeding thread stack capacity | JVM unable to allocate or sustain required memory resources |
| Common examples | Deep recursion, infinite cyclic calls | Heap exhaustion, unable to spawn thread, native memory shortage |
| `Throwable` hierarchy | `Error` → `VirtualMachineError` | `Error` → `VirtualMachineError` |
| Does raising heap `-Xmx` fix directly? | Does not fix root stack depth | Can address heap OOM, though not every OOM kind |
| Does raising stack `-Xss` fix directly? | May allow deeper recursion, does not make algorithm safe | Can **increase** total native memory across threads |
| Reliable strategy | Fix recursion, set depth limit, iterative/trampoline | Reduce allocation/retention, memory budget, diagnose OOM kind |

An algorithm switching from **call-stack frames** to an **explicit `ArrayDeque` stack** avoids `StackOverflowError` yet consumes **heap**. If it still holds millions of manual frames or giant object graphs, `OutOfMemoryError` can occur instead.

### 3.1. `StackOverflowError` Does Not Always Mean Direct Self-Recursion

A call chain without direct self-calls can still grow arbitrarily deep:

~~~text
resolve()
  -> validate()
     -> normalize()
        -> dispatch()
           -> resolve()
              ...
~~~

This is **mutual/indirect recursion**. Dynamic proxies, listener callbacks, serializers, ORM mappings, `equals/hashCode/toString` on deeply nested object graphs, and recursive parsers can all produce deep chains or cycles.

### 3.2. Do Not Jump to Conclusions from Exception Names Alone

A long stack trace repeating the same method is a helpful clue, yet does not prove the loop is **infinite**. The input could be valid yet **too deep**. Inspect base cases, decreasing-measure invariants, input shape, actual height, and indirect calls.

## 4. Three Separate Questions: Termination, Stack Safety, and Resources

A solid recursive function must be evaluated along three dimensions:

1. **Termination:** does every call in the promised domain reach a base case?
2. **Stack safety:** can it run within the stack budget of the target environment?
3. **Resource boundedness:** does it stay within CPU, heap, I/O, and deadline limits?

~~~text
                   Base case present?
                         |
                         v
                Does measure shrink?
                         |
                         v
                    Termination
                         |
                         v
                  Max stack depth?
                         |
                         v
                   Stack safety
                         |
                         v
                CPU + heap + timeout?
                         |
                         v
                 Production safety
~~~

### 4.1. Terminates Yet Is Not Stack-Safe

`sum(n)` calling `sum(n-1)` from `n=1_000_000` down to `0`. Measure `n` shrinks, so mathematically it terminates; yet concurrent frames scale as \(O(n)\), unsuitable for a thread's bounded stack.

### 4.2. Stack-Safe Yet Expensive in Other Resources

A loop:

~~~java
static long linearSum(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long result = 0;
    for (long i = 1; i <= n; i++) {
        result = Math.addExact(result, i);
    }
    return result;
}
~~~

uses \(O(1)\) auxiliary call stack yet \(O(n)\) time. If `n` is huge or generates gigabytes of data, it can still miss deadlines or exhaust heap. Using `long i` as the loop counter avoids `int` wraparound past `Integer.MAX_VALUE`.

### 4.3. Operational Guarantees Need Concrete Domains

An API to "process a tree" should state max nodes, max depth, total payload size, and time limits; merely saying "handles valid trees" is insufficient for external inputs.

## 5. Visualizing Frames with Recursive Factorial

~~~java
static long factorialRecursive(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return 1L;
    }
    return Math.multiplyExact(n, factorialRecursive(n - 1));
}
~~~

For `factorialRecursive(4)`:

~~~text
factorial(4)
   needs 4 * factorial(3)
              needs 3 * factorial(2)
                         needs 2 * factorial(1)
                                    returns 1
                         returns 2
              returns 6
   returns 24
~~~

At every level, multiplication **cannot finish** until the child call returns. Thus earlier frames stay retained.

### 5.1. Depth, Time, and Memory

For `n >= 1`:

- Calls in the chain are roughly \(n\).
- **Time:** \(O(n)\) multiplications, excluding arithmetic bit costs.
- **Call stack:** \(O(n)\) frames.
- **Numeric domain:** `long` cannot represent large factorials; `Math.multiplyExact` reports overflow rather than wrapping silently.

`factorialRecursive(21)` already exceeds `long` range; never conflate `StackOverflowError` with **integer overflow**.

### 5.2. Using `BigInteger` Solves Numeric Overflow, Not Stack Limits

~~~java
static java.math.BigInteger factorialBig(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n <= 1) {
        return java.math.BigInteger.ONE;
    }
    return java.math.BigInteger.valueOf(n)
        .multiply(factorialBig(n - 1));
}
~~~

`BigInteger` gives arbitrary-precision integers, yet recursion still uses \(O(n)\) frames and big-number multiplication grows with digit length. **Changing the numeric type does not remove call-stack overflow risk.**

## 6. Recursion Depth Does Not Always Equal Element Count

On a singly linked list:

~~~text
head -> node1 -> node2 -> ... -> nodeN -> null
~~~

`sum(node.next)` visits one node per step, so concurrent frames can be \(O(n)\).

On a tree:

~~~text
           root
          /    \
         A      B
        / \    / \
       C   D  E   F
~~~

A sequential recursive DFS has frame depth \(O(h)\), where `h` is **tree height**, not total node count. A balanced tree has \(h=O(\log n)\); a chain-like tree has \(h=O(n)\).

### 6.1. Depth Comparison Table

| Structure and algorithm | Element count | Typical additional call-stack depth |
| --- | --- | --- |
| Recursive list sum | \(n\) nodes | \(O(n)\) |
| Balanced tree DFS | \(n\) nodes | \(O(\log n)\) |
| Skewed tree DFS | \(n\) nodes | \(O(n)\) |
| Balanced half-splitting divide-and-conquer | \(n\) | \(O(\log n)\) when branches run sequentially |
| Naive Fibonacci `fib(n-1)+fib(n-2)` | Parameter \(n\) | \(O(n)\) depth, **exponential time** |
| Mutual recursion decrementing by 1 | \(n\) | \(O(n)\) |

Distinguish **total call count** from **concurrent active calls**. Naive Fibonacci invokes exponentially many calls, yet call-stack depth stays \(O(n)\) because branches run sequentially on one thread.

### 6.2. Unexpectedly Unbalanced Input Trees

Two trees both having 100,000 nodes:

~~~text
Fairly balanced tree:
   height around a few dozen levels

Chain-shaped tree:
   height = 100,000 levels
~~~

A recursive function may handle the first tree yet overflow the stack on the second. Therefore API assessments must measure **maximum depth**, not just `nodeCount`.

## 7. Proving Termination with a Decreasing Measure

A standard technique is finding a **ranking function** or measure \(m(x)\) that is non-negative, decreases on every recursive call, and bottoms out.

Example:

~~~java
static int steps(int remaining) {
    if (remaining < 0) {
        throw new IllegalArgumentException("remaining < 0");
    }
    if (remaining == 0) {
        return 0;
    }
    return 1 + steps(remaining - 1);
}
~~~

On domain `remaining >= 0`:

- Measure is `remaining`.
- Each subcall passes `remaining-1`.
- Measure shrinks by 1 and remains non-negative.
- Eventually reaches `0`.

That explains **logical termination**. It **does not** prove enough stack exists to run `remaining=1_000_000`.

### 7.1. Base Case Without Decreasing the Measure

~~~java
static int broken(int n) {
    if (n == 0) return 0;
    return 1 + broken(n);
}
~~~

For `n != 0`, the call reuses `n`; the base case is **unreachable**. This is a termination bug.

### 7.2. Decreasing in the Wrong Direction

~~~java
static int alsoBroken(int n) {
    if (n == 0) return 0;
    return 1 + alsoBroken(n - 1);
}
~~~

For `n < 0`, `n-1` moves away from 0. Java integers can eventually wrap around, yet before that the app can overflow the stack. Define the valid domain and validate before recursing.

### 7.3. Multi-Branch Recursion

On a finite **acyclic** tree, each `dfs(child)` call descends to a smaller subtree. Termination depends on the **input graph**: if the "tree" is actually a cyclic graph, a DFS without `visited` tracking can loop forever.

## 8. Pure Functions and Immutability Do Not Imply Stack Safety

A function can:

- Perform no I/O.
- Mutate no global state.
- Read only immutable records.
- Return deterministic results on finite inputs.

...and still overflow the stack from too many nested calls.

~~~java
record Link(int value, Link next) {}

static long sum(Link node) {
    if (node == null) return 0L;
    return node.value() + sum(node.next());
}
~~~

Zero side effects; still needs \(O(n)\) stack on a `Link` chain of `n` nodes.

### 8.1. `record` Also Has Auto-Generated Methods

For self-referential records like `Link`, `toString`, `equals`, and `hashCode` are generated component-wise. Calling `toString()` on a very deep chain or comparing two deep chains via nested records **can also recurse deeply**.

Never pass `root.toString()` straight into logs when object graph depth is unbounded. Log an **ID, count, depth, safely computed hash**, or bounded preview instead of unbounded deep serialization.

## 9. What Is Tail Recursion?

**Tail recursion** occurs when the recursive call is the **last operation** of that function branch; once it returns, no computations remain in the current function.

Not tail recursion:

~~~java
static long sumNonTail(int n) {
    if (n < 0) throw new IllegalArgumentException("n < 0");
    if (n == 0) return 0;
    return n + sumNonTail(n - 1);
}
~~~

After the subcall returns, the current frame must still add `n`.

Tail recursion with an accumulator:

~~~java
static long sumTail(int n, long accumulator) {
    if (n < 0) throw new IllegalArgumentException("n < 0");
    if (n == 0) return accumulator;
    return sumTail(n - 1, Math.addExact(accumulator, n));
}
~~~

The expression `sumTail(...)` is returned directly: no addition executes **after** it returns.

### 9.1. Tail Recursion Reduces Remaining Work, Not Java Stack Usage

In a runtime supporting **tail-call optimization** (TCO), tail calls can reuse the current frame rather than pushing a new one. However, **Java 17 and the Java language do not guarantee optimizing tail recursion into a loop**.

Never write:

> "Just make it tail-recursive and Java cannot throw `StackOverflowError`."

`sumTail(1_000_000,0)` can still build a deep frame chain and overflow the stack in a standard Java JVM.

### 9.2. Write a Loop When O(1) Call Stack Is Required

~~~java
static long sumLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long acc = 0L;
    for (long i = n; i > 0; i--) {
        acc = Math.addExact(acc, i);
    }
    return acc;
}
~~~

A loop **does not create a new frame per element** and can check overflow with `Math.addExact`. It still takes \(O(n)\) time, with \(O(1)\) auxiliary call stack.

### 9.3. A Nuance About Accumulators

If the accumulator is a **mutable collection owned by the caller**, switching to tail recursion or a loop can mutate input through aliasing. To preserve purity, use a **non-leaking local** accumulator or produce a fresh immutable value at each step, ensuring outputs cannot be mutated unexpectedly.

## 10. Does the JVM Perform Tail-Call Optimization?

Some languages make tail-call optimization mandatory or guarantee it in specific cases. For Java:

- **There is no Java 17 language-specification guarantee** that tail calls consume zero stack.
- HotSpot JIT may **inline**, eliminate some calls, or optimize code opportunistically, yet inlining **differs** from a TCO promise for arbitrary recursion.
- Standard Java SE has no `@TailRec` annotation turning recursion into a loop.
- Other JVM languages or libraries can implement **trampolines**, **continuations**, or bytecode generation; rely on their explicit contracts, not plain Java method recursion.

### 10.1. Why Can't Tail Calls Be Assumed?

Java's model involves exception stack traces, stack walking, debugging, security/observability, and other frame-dependent behaviors. Stack optimizations must honor runtime and tooling semantics; that is part of why we **should not depend on an unguaranteed optimization** when handling user input.

### 10.2. TCO and Recursion Across Two Methods

~~~java
static boolean even(int n) {
    if (n == 0) return true;
    return odd(n - 1);
}

static boolean odd(int n) {
    if (n == 0) return false;
    return even(n - 1);
}
~~~

This is **mutual tail recursion** for `n >= 0`; still not guaranteed by Java 17 to execute in constant stack space. For very large `n`, use a suitable non-recursive method such as `n % 2 == 0` for parity.

## 11. Practical Stack Limits Depend on the Environment

JVMs commonly allow configuring thread stack size via `-Xss`, for instance:

~~~text
java -Xss1m MyProgram
~~~

`-Xss1m` is an example flag **on JVMs supporting this option**, not a universal sizing recommendation. Minimums, maximums, defaults, units, and stack handling vary across platforms and JVM versions; verify documentation and target runtime settings.

### 11.1. Distinguish "Stack Size" from "Frame Count"

Roughly how many calls fit depends on:

~~~text
usable stack budget
-------------------------
cost of active stack frames
~~~

This is only a mental model, **not a guaranteed formula**, because frame sizes vary and stack guard pages, library/runtime frames, JIT, and thread activity all consume space.

### 11.2. Increasing `-Xss` Has Trade-Offs

Suppose there are 1,000 platform threads and each reserves a larger stack; total **address-space/native-memory** demand across stacks grows substantially. Raising `-Xss` can **reduce how many threads can run** or trigger resource exhaustion.

~~~text
High recursion depth
    |
    +--> Increase -Xss (reduces local risk, increases memory per thread)
    |
    +--> Switch to iterative algorithm (set data limits)
    |
    +--> Bound max depth before processing
~~~

**Prefer fixing the algorithm or rejecting overly deep data** when stack depth depends on untrusted input. Raise `-Xss` only after understanding workload, resources, compatibility, and testing limits.

### 11.3. Configuration Flags Are Not Portable Contracts

A test passing under `-Xss2m` on a dev machine does not prove production with different flags will succeed. The depth causing `StackOverflowError` shifts with debug mode, instrumentation, JIT warmup, architecture, thread stack size, and prior call frames.

### 11.4. Virtual Threads Do Not Eliminate Recursion Issues

Modern JVMs with **virtual threads** manage stacks differently from platform threads, with distinct allocation and scheduling properties. Even so, virtual threads **do not turn infinite recursion into a valid algorithm**, guarantee arbitrarily deep recursion, or remove heap/CPU/depth bounds. In Java 17, **virtual threads are not yet a stable Java SE feature**, so they are not used as a direct fix in Java 17 examples.

## 12. Recursion in Parsers, Serializers, Deserializers, and Object Graphs

Nested tree-like data appears constantly:

- JSON/XML with deeply nested objects/arrays.
- Expression or compiler ASTs.
- Folder hierarchies, menus, categories, UI components.
- Self-referential templates or validation schemas.
- Service/module dependency graphs.
- `record` structures containing `List<Node>` or child nodes.

A parser or serializer might encounter:

~~~text
{"a":{"a":{"a":{"a": ... }}}}
~~~

If using **recursive descent** per `{` or `[`, external nesting depth maps directly onto call-stack depth. This becomes a **service availability** issue if clients can send deeply nested payloads to crash request threads.

### 12.1. Enforce Depth Limits at the Boundary

An essential defense:

~~~text
read bytes
   |
   +--> limit request byte size
   |
   +--> limit nesting depth
   |
   +--> limit node/element count
   |
   +--> deadline and cancellation
   |
   v
decode into validated domain data
   |
   v
process with algorithm having resource contract
~~~

**Enforce limits before building a massive object graph.** Checking depth only after deserializing the whole payload can already be too late for CPU/heap. Depending on the parser, configure depth limits or use a streaming parser with a work budget.

### 12.2. Cycles Are Not Finite Depth

A graph can contain:

~~~text
A -> B -> C -> A
~~~

`visit(node)` blindly calling `visit(next)` without `visited` will never stop. Converting to a loop **without fixing the invariant** can also run forever or exhaust heap. Use **cycle detection**, typically keyed by ID/identity and observable model rules.

### 12.3. Record-Generated `equals/hashCode/toString` Carry Recursion Risk

~~~java
record Category(String name, Category parent) {}
~~~

For a very deep parent chain, calling `category.toString()` constructs a deeply nested string representation using deep stack. An acyclic tree can still be too deep; never log whole objects when handling deeply nested input.

## 13. Converting Linear Recursion to a Loop

Pattern:

~~~java
static long sumRecursive(Link node) {
    if (node == null) return 0L;
    return Math.addExact(
        node.value(), sumRecursive(node.next())
    );
}
~~~

When each step needs only the **current node** and an **accumulator**, switch to a loop:

~~~java
static long sumIterative(Link node) {
    long total = 0L;
    for (Link cursor = node;
         cursor != null;
         cursor = cursor.next()) {
        total = Math.addExact(total, cursor.value());
    }
    return total;
}
~~~

Comparison:

| Property | Recursion on linked list | Loop |
| --- | --- | --- |
| Time | \(O(n)\) | \(O(n)\) |
| Auxiliary call stack | \(O(n)\) | \(O(1)\) |
| Mandatory new heap | None for pure sum | None for pure sum |
| `StackOverflowError` risk from list length | Yes | Not from per-node call chains |
| Cycle handling | Needed | Still needed |
| Numeric overflow risk | Yes if unchecked | Yes if unchecked |

### 13.1. Do Not Mutate Input to "Optimize"

Walking `Link` with a loop **never needs to overwrite `node.next` or mutate records**. With immutable `Link` and acyclic inputs, the function remains a pure value computation.

### 13.2. `for` Is Not Less Functional Just Because It Is a Statement

FP style focuses on reasoning with **values, pure functions, immutability, and controlled side effects**, without forcing every algorithm to recurse. A local mutable accumulator that never escapes can be a safe and efficient implementation detail.

### 13.3. Do Not Apply Loop Recipes Blindly

If a step requires **results from multiple child branches before combining** (like summing a tree or evaluating an AST), a simple `for` with `cursor=next` will not suffice. You need an **explicit stack**, a **work queue**, or an appropriate state model.

## 14. Tree DFS Using `ArrayDeque`

A tree can have unbounded depth, especially from external APIs. Recursive DFS:

~~~java
static long countRecursive(Section section) {
    long result = 1L;
    for (Section child : section.children()) {
        result = Math.addExact(
            result, countRecursive(child)
        );
    }
    return result;
}
~~~

Here `Section` is the tree record defined in the case study. If a tree has 100,000 nodes linked as a chain, maximum frame depth approaches tree height.

Non-recursive DFS:

~~~java
static long countIterative(Section root) {
    java.util.Objects.requireNonNull(root, "root");
    java.util.ArrayDeque<Section> work =
        new java.util.ArrayDeque<>();
    work.push(root);
    long count = 0L;

    while (!work.isEmpty()) {
        Section current = work.pop();
        count = Math.addExact(count, 1L);

        for (Section child : current.children()) {
            work.push(child);
        }
    }
    return count;
}
~~~

**Difference:** `ArrayDeque` stores pending nodes as objects on the **heap**, rather than creating a Java call frame per visit. On a cyclic graph, this loop still runs infinitely—a visited policy is still required.

### 14.1. Complexity

For a finite tree with `n` nodes:

- Each node is `push`ed and `pop`ped once: **\(O(n)\) time**.
- Auxiliary call stack: **\(O(1)\)** in algorithm depth, besides fixed method frames.
- `Deque` can hold \(O(n)\) nodes on the heap for wide branching trees; generally pending items scale with the DFS frontier, depending on traversal order/shape.

On a chain-shaped tree, `Deque` holds very few nodes at once; on a very wide tree, it can hold many simultaneously. **Avoiding SOE does not guarantee zero heap growth.**

### 14.2. Reverse Push Order When Encounter Order Matters

`Deque.push` operates LIFO. If `children = [A,B,C]` and we push A, B, C in order, the first pop is C. To traverse A first in DFS, push children **from back to front**:

~~~java
var children = current.children();
for (int i = children.size() - 1; i >= 0; i--) {
    work.push(children.get(i));
}
~~~

For integer **addition**, order does not change the sum when non-overflowing and all values are added; for **string concatenation, emitting events, or short-circuit checks**, traversal order may be a business requirement.

## 15. When Child Results Are Needed Before Parent Results: Postorder

Many tree algorithms must process **children before parent**:

~~~text
total(node) = node.ownValue + sum(total(child))
```
~~~

*(Wait: let me ensure exact code fence matching! In VI line 747-749 it is `~~~text` ... `~~~`! No backticks!)*

Preorder DFS can add `node.ownValue` immediately when summation is associative and individual child totals aren't needed; however, to build an evaluated AST, compute subtree checksums, fold a tree, or resolve dependencies, we normally need **each child's result before finishing the parent**.

Recursion expresses this cleanly:

~~~java
static long totalRecursive(Section node) {
    long result = node.ownPoints();
    for (Section child : node.children()) {
        result = Math.addExact(
            result, totalRecursive(child)
        );
    }
    return result;
}
~~~

We can simulate call frames using **explicit frame objects** on the heap:

~~~text
Frame(node):
  nextChildIndex
  subtotal

Algorithm:
  push Frame(root)
  while stack is not empty:
    if frame has remaining child:
      push Frame(child)
    else:
      pop completed frame
      add its subtotal to parent frame
  return root's subtotal when root finishes
~~~

### 15.1. Why Must Frame Remember `nextChildIndex`?

Upon returning from the first child, the parent must know it already handled child one and proceed to child two. In recursion, the **instruction pointer, locals, and operand stack** track this. In an iterative algorithm, `Frame` stores that state explicitly.

### 15.2. Not "Hidden" Recursion When Implemented Properly

If `step()` still calls `step()` recursively for a child, we merely moved recursion rather than removing frames. In an explicit-stack model, a `while` loop drives all progress and **never recursively calls child-processing methods**.

### 15.3. Memory Moves from Call Stack to Heap

For a tree of height `h`, an explicit frame stack holds \(O(h)\) frame objects on the heap instead of \(O(h)\) Java call frames. This allows:

- Enforcing a **frame limit** on input and returning a typed validation error.
- Proactively observing or cancelling work.
- Avoiding JVM stack exhaustion from excessive depth.

Still, \(O(h)\) on the heap is a real cost; if `h` is huge and many branches stay pending, RAM/timeout budgets are needed.

## 16. Trampoline: Simulating Tail Recursion with Deferred Steps

A **trampoline** represents "done with a value" or "one step remains to run." Instead of recursing immediately, each step returns a **description**; an outer loop repeatedly executes steps.

Model:

~~~text
Bounce<T> =
  Done(T)
  | More(() -> Bounce<T>)

run:
  while Bounce is More:
    Bounce = More.next()
  return Done.value
~~~

Java 17 example:

~~~java
import java.util.function.Supplier;

sealed interface Bounce<T> permits Done, More {}
record Done<T>(T value) implements Bounce<T> {}
record More<T>(Supplier<Bounce<T>> next) implements Bounce<T> {}

static Bounce<Long> sumStep(int n, long acc) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    if (n == 0) {
        return new Done<>(acc);
    }
    return new More<>(() -> sumStep(
        n - 1, Math.addExact(acc, n)
    ));
}

static <T> T runBounce(Bounce<T> bounce) {
    while (bounce instanceof More<T> more) {
        bounce = more.next().get();
    }
    return ((Done<T>) bounce).value();
}
~~~

For `n >= 0`, `sumStep(n,acc)` returns `Done` or `More` immediately without calling `sumStep` inside **right away**; the call only runs when the trampoline invokes `Supplier.get()` inside a loop.

### 16.1. Trampolines Are Not Free

- Every step can allocate a `More` and a `Supplier` closure, increasing **allocation/GC**.
- `runBounce` uses \(O(1)\) auxiliary Java call stack per step, yet \(O(n)\) time.
- If a `Supplier` itself recursively invokes many layers of `Supplier.get()`, the stack can still overflow; ensure each step simply **returns the next step**.
- Termination is not proved automatically: infinite `More(() -> More(...))` can run forever.
- For linear sums, a direct loop is usually simpler and easier to measure than a trampoline.

### 16.2. When Trampolines Are Useful

Trampolines fit when you want a **step-describing API**, CPS transformations, or state machines expressed via functions without opening thousands of frames. When branching/backtracking with multiple child results is needed, complex **continuation frames** may be required; an explicit stack is usually clearer for trees.

## 17. Graphs and Cycle Detection: Avoiding Infinite Loops After Refactoring

In data that may form a graph, distinguish **node identity**, **value equality**, **edge-path occurrence count**, and **distinct node count**.

~~~text
A -> B -> D
 \-> C -> D

This is a DAG:
  D is referenced by both B and C.
~~~

To **count distinct nodes**, `D` is counted **once**. To **count occurrences along unfolded tree paths**, `D` may be counted multiple times. No single `visited` rule suits every business requirement.

### 17.1. `IdentityHashMap` When Identifying by Object Reference

~~~java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

Set<Node> visited = Collections.newSetFromMap(
    new IdentityHashMap<Node, Boolean>()
);
~~~

Here `Node` is a class/record representing a graph node. `IdentityHashMap` compares references (`==`) rather than invoking `equals/hashCode`, which might recurse deeply across the graph or be expensive.

### 17.2. Global `visited` vs. `activePath`

- **Visited:** avoids reprocessing already-seen nodes; suitable for counting **distinct nodes** in a graph.
- **Active path / gray set:** detects edges returning to a node **currently on the active DFS path**, i.e., a cycle in a directed graph.

Using `visited` to detect cycles as "re-encountering a node is a cycle" **falsely flags** the diamond DAG above because `D` has two parents yet no cycle.

### 17.3. Beware Deep Record `equals`

If `Node.equals` compares children recursively, `HashSet<Node>` can traverse deeply while comparing/hashing nodes and cause stack overflow even after the main DFS became iterative. For rich graphs, use **stable IDs**, identity sets, or carefully scoped domain equality.

## 18. Functional Programming Does Not Demand Recursion Everywhere

In FP, recursion expresses:

~~~text
map(Empty)     = Empty
map(Node(x,t)) = Node(f(x), map(t))
~~~

This model is very readable, and on runtimes with TCO or optimized folds it can run efficiently. Yet **Java 17 has no general TCO guarantee**, so JVM representation choices must account for input depth.

A practical combination:

~~~text
Public API:
  transform(ImmutableInput) -> ImmutableOutput

Implementation:
  ArrayDeque<Frame> + while + local accumulator

Contract:
  Does not mutate input, reads no hidden state,
  immutable output, explicit resource bounds.
~~~

An iterative implementation using **non-leaking local mutable state** can still preserve **referential transparency at the API** if identical immutable inputs produce identical outputs with no observable side effects.

### 18.1. `Stream` Does Not Automatically Make Recursion Stack-Safe

~~~java
static java.util.stream.Stream<Integer> naturals(int n) {
    return java.util.stream.Stream.concat(
        java.util.stream.Stream.of(n),
        naturals(n + 1)
    );
}
~~~

This is **not** a safe way to construct an infinite sequence: Java evaluates the argument `naturals(n+1)` before calling `concat`, recursing immediately while building the stream; deeply nested `concat` chains also incur stack/traversal overhead.

In Java 17, `Stream.iterate` is more appropriate for representing lazy sequential streams:

~~~java
java.util.List<Integer> firstFive =
    java.util.stream.Stream.iterate(1, x -> x + 1)
        .limit(5)
        .toList();
// [1, 2, 3, 4, 5]
~~~

**Note:** lazy evaluation avoids computing everything upfront, yet a pipeline can still consume unbounded resources without a stopping/short-circuit condition. Infinite sequences must be **consumed finitely** when only a portion is requested.

### 18.2. `flatMap` Can Hide Recursion Inside Callbacks

~~~java
// Do not assume this pipeline is stack-safe if flatten
// is defined recursively on very deep trees.
// nodes.stream().flatMap(node -> flattenRecursive(node))
~~~

`Stream.flatMap` does not "fix" a recursive callback; you must inspect `flattenRecursive`'s implementation, tree depth, and stream resource closing.

### 18.3. Loops and Immutability Can Coexist

A local `ArrayDeque` as a work queue, a local `long total` accumulator, and an immutable `long`/record output: this is a **functional core with imperative internals** that beats an unsafe recursion kept purely for functional appearances.

## 19. Case Study: Reporting on Deeply Nested Content Trees

Imagine a learning system with the structure:

~~~text
Course
  ├── Module A
  │    ├── Lesson A1
  │    └── Lesson A2
  └── Module B
       └── Lesson B1
~~~

Each node has **assigned points** (`ownPoints`), a name, and a list of child sections. The reporting API must return:

- `nodeCount`: total **node occurrences in the tree**.
- `totalPoints`: sum of `ownPoints` across all nodes.
- `maxDepth`: maximum depth, with root at depth 1.

For small trees, recursion is very natural. Yet data loaded from files or content stores can contain a **50,000-level chain** where each section has one child. Do not rely on the Java stack to handle that case.

### 19.1. Design Requirements

1. Value-immutable input data: `Section(String label,long ownPoints,List<Section> children)` using defensive copies.
2. `ownPoints` non-negative; `label` non-blank; children contain no nulls.
3. A **recursive** version to clarify semantics and test on shallow trees.
4. An **iterative postorder** version using an explicit frame stack to handle very deep trees.
5. A **budget** consisting of `maxNodes` and `maxDepth`; if exceeded, return a **typed failure result** rather than continuing to SOE/OOM.
6. Use `Math.addExact` so **`long` overflow** is never hidden.
7. Never read the clock, database, global config, or write logs inside the scan function.
8. Construct deep chain trees **bottom-up with a loop**, avoiding recursion during test-input construction.

### 19.2. Immutable Trees Still Need Structural Policies

`Section` holds `List<Section>` sealed via `List.copyOf`, so no node's children list can be mutated after creation. Constructing a cyclic graph **is not possible via normal bottom-up construction without breaking immutability constraints**, yet a child node can still be **shared by reference** from two parents:

~~~text
root
 ├── branch A ──> shared leaf
 └── branch B ──> shared leaf
~~~

In this case study, each encounter of the leaf along a **displayed tree edge** counts as an occurrence; a shared leaf is counted multiple times. If the requirement were counting **distinct nodes in a DAG**, you would use `visited` by identity/ID and define a different point-summing rule.

### 19.3. One Scan Returns One Consistent Value

~~~java
record Report(long nodeCount, long totalPoints, int maxDepth) {}
~~~

All three values are computed from the same **tree snapshot**, avoiding three separate traversals that might observe different data versions.

## 20. Complete Java 17: `DeepTreeWalkDemo`

The following is a standalone Java 17 file requiring no external libraries. It uses standard `instanceof` patterns and `record`, compatible with Java 17. Nothing intentionally triggers stack overflow when running `main`.

~~~java
import java.util.ArrayDeque;
import java.util.List;
import java.util.Objects;

public final class DeepTreeWalkDemo {
    private DeepTreeWalkDemo() {}

    // Immutable tree node: keeps List safe from alias mutation.
    record Section(
        String label,
        long ownPoints,
        List<Section> children
    ) {
        Section {
            label = Objects.requireNonNull(
                label, "label"
            ).strip();
            if (label.isEmpty()) {
                throw new IllegalArgumentException("Blank label");
            }
            if (ownPoints < 0) {
                throw new IllegalArgumentException(
                    "Negative own points"
                );
            }
            children = List.copyOf(
                Objects.requireNonNull(children, "children")
            );
        }
    }

    record Report(
        long nodeCount,
        long totalPoints,
        int maxDepth
    ) {
        Report {
            if (nodeCount <= 0 || totalPoints < 0
                    || maxDepth <= 0) {
                throw new IllegalArgumentException(
                    "Invalid report"
                );
            }
        }
    }

    record Budget(long maxNodes, int maxDepth) {
        Budget {
            if (maxNodes <= 0 || maxDepth <= 0) {
                throw new IllegalArgumentException(
                    "Invalid budget"
                );
            }
        }
    }

    enum LimitCode {
        TOO_MANY_NODES,
        TOO_DEEP
    }

    sealed interface ScanResult permits Completed, Rejected {}

    record Completed(Report report) implements ScanResult {
        Completed {
            Objects.requireNonNull(report, "report");
        }
    }

    record Rejected(LimitCode code) implements ScanResult {
        Rejected {
            Objects.requireNonNull(code, "code");
        }
    }

    // Used for shallow inputs and as a reference oracle.
    // Still takes O(height) JVM call stack.
    static Report scanRecursive(Section node) {
        Objects.requireNonNull(node, "node");
        long count = 1L;
        long points = node.ownPoints();
        int maxDepth = 1;

        for (Section child : node.children()) {
            Report nested = scanRecursive(child);
            count = Math.addExact(
                count, nested.nodeCount()
            );
            points = Math.addExact(
                points, nested.totalPoints()
            );
            maxDepth = Math.max(
                maxDepth,
                Math.addExact(nested.maxDepth(), 1)
            );
        }
        return new Report(count, points, maxDepth);
    }

    // One frame represents pending work at one call
    // in the recursive model.
    private static final class Frame {
        final Section section;
        final int depth;
        int nextChildIndex;
        long count;
        long points;
        int maxDepth;

        Frame(Section section, int depth) {
            this.section = section;
            this.depth = depth;
            this.nextChildIndex = 0;
            this.count = 1L;
            this.points = section.ownPoints();
            this.maxDepth = depth;
        }
    }

    // FUNCTIONAL CORE: never mutates input tree,
    // no I/O; local mutable frames exist solely for execution.
    static ScanResult scanBounded(
            Section root, Budget budget) {
        Objects.requireNonNull(root, "root");
        Objects.requireNonNull(budget, "budget");

        ArrayDeque<Frame> frames = new ArrayDeque<>();
        frames.push(new Frame(root, 1));
        long discovered = 1L;

        while (!frames.isEmpty()) {
            Frame current = frames.peek();
            List<Section> children =
                current.section.children();

            if (current.nextChildIndex < children.size()) {
                Section child = children.get(
                    current.nextChildIndex++
                );

                // Check budget BEFORE pushing a new frame.
                if (current.depth >= budget.maxDepth()) {
                    return new Rejected(LimitCode.TOO_DEEP);
                }
                if (discovered >= budget.maxNodes()) {
                    return new Rejected(
                        LimitCode.TOO_MANY_NODES
                    );
                }

                int childDepth =
                    Math.addExact(current.depth, 1);
                discovered = Math.addExact(
                    discovered, 1L
                );
                frames.push(new Frame(child, childDepth));
                continue;
            }

            // All children finished: postorder.
            Frame completed = frames.pop();
            if (frames.isEmpty()) {
                return new Completed(new Report(
                    completed.count,
                    completed.points,
                    completed.maxDepth
                ));
            }

            Frame parent = frames.peek();
            parent.count = Math.addExact(
                parent.count, completed.count
            );
            parent.points = Math.addExact(
                parent.points, completed.points
            );
            parent.maxDepth = Math.max(
                parent.maxDepth,
                completed.maxDepth
            );
        }
        throw new IllegalStateException(
            "A valid tree scan must complete at root"
        );
    }

    // Build chain input bottom-up without recursion.
    static Section chain(int length, long ownPoints) {
        if (length <= 0 || length > 200_000) {
            throw new IllegalArgumentException(
                "Length outside demo limit"
            );
        }
        if (ownPoints < 0) {
            throw new IllegalArgumentException(
                "Negative own points"
            );
        }

        Section result = new Section(
            "node", ownPoints, List.of()
        );
        for (int i = 1; i < length; i++) {
            result = new Section(
                "node", ownPoints, List.of(result)
            );
        }
        return result;
    }

    static Section sample() {
        Section leaf = new Section(
            "lesson", 3, List.of()
        );
        Section branch = new Section(
            "module", 2, List.of(leaf)
        );
        Section other = new Section(
            "exercise", 4, List.of()
        );
        return new Section(
            "course", 1, List.of(branch, other)
        );
    }

    public static void main(String[] args) {
        Section small = sample();
        Report recursive = scanRecursive(small);
        ScanResult iterative = scanBounded(
            small, new Budget(100, 10)
        );

        System.out.println(recursive);
        // Report[nodeCount=4, totalPoints=10, maxDepth=3]
        System.out.println(iterative);
        // Completed[report=Report[nodeCount=4,
        // totalPoints=10, maxDepth=3]]

        // Deep input case: ONLY use iterative.
        Section deep = chain(50_000, 1);
        ScanResult okay = scanBounded(
            deep, new Budget(60_000, 60_000)
        );
        System.out.println(okay);
        // Completed[report=Report[nodeCount=50000,
        // totalPoints=50000, maxDepth=50000]]

        ScanResult limited = scanBounded(
            deep, new Budget(60_000, 2_000)
        );
        System.out.println(limited);
        // Rejected[code=TOO_DEEP]
    }
}
~~~

### 20.1. Trace on a Shallow Tree

~~~text
             course:1
             /      \
         module:2  exercise:4
            |
         lesson:3

scanRecursive:
  node count = 4
  points = 1 + 2 + 3 + 4 = 10
  max depth = 3

scanBounded:
  push Frame(course, depth=1)
  push Frame(module, depth=2)
  push Frame(lesson, depth=3)
  finish lesson -> merge into module
  finish module -> merge into course
  push Frame(exercise, depth=2)
  finish exercise -> merge into course
  finish course -> Report(4,10,3)
~~~

### 20.2. Why Doesn't Mutable `Frame` Give `scanBounded` External Side Effects?

Every `Frame` is allocated locally inside a single call. No frame escapes the API; the output is an immutable `Completed(Report)` or `Rejected(LimitCode)`. The input is an immutable tree value. Thus the **public behavior of the function** is a pure value transformation where arithmetic does not overflow and resources suffice, even with mutable local frames.

### 20.3. Why Isn't `scanBounded` a Complete DoS-Resistant Decoder Yet?

In `main`, the `deep` tree was **already constructed before scanning**. For a huge JSON input, an application can still exhaust heap before ever reaching `scanBounded`. Production needs **byte-size, nesting-depth, and node-count limits at the parser/boundary** before allocating the entire graph.

### 20.4. Depth Is Checked Before Pushing a Frame

When `current.depth >= budget.maxDepth()` and a child remains, adding that child would yield depth **greater than** the budget. The function immediately returns `Rejected(TOO_DEEP)` without pushing that frame.

For `root` at depth 1:

~~~text
Budget(maxDepth=1)
  root is leaf -> Completed
  root has child -> Rejected(TOO_DEEP)
~~~

### 20.5. Node Budget Tracks Discovered Occurrences

`discovered` starts at 1 for the root. Before pushing a child:

~~~text
if discovered >= maxNodes:
    return TOO_MANY_NODES
~~~

The policy enforces **at most `maxNodes` node visits**. If a node is referenced by multiple parents, this case study counts **each occurrence**. Cyclic graphs violate the normal `Section` tree contract; when accepting graphs from other sources, add visited/cycle detection.

### 20.6. Never Use `toString()` to Print Deep Trees

`Section` is a record containing `children: List<Section>`. Calling `System.out.println(deep)` can make the JVM walk nested structures while formatting strings and hit stack/time/output-size problems. In `main`, we print only **Report** and **ScanResult**, never the entire `Section`.

### 20.7. Costs Separated Clearly

| Operation | Time | Auxiliary Java call stack | Auxiliary heap |
| --- | --- | --- | --- |
| `scanRecursive(root)` | \(O(n)\) | \(O(h)\) | Roughly \(O(1)\) besides data/return objects; report objects created per node |
| `scanBounded(root,budget)` | \(O(n)\) for valid in-budget input | \(O(1)\) in traversal height | \(O(h)\) `Frame`s in `ArrayDeque` |
| `chain(length,points)` | \(O(n)\) | \(O(1)\) | \(O(n)\) `Section` + list values |

In `scanRecursive`, each subtree returns a separate `Report` creating intermediate objects, though call stack is the main hazard. In `scanBounded`, active frames accumulate subtree metrics directly, avoiding a new `Report` at every node.

## 21. Proving `scanBounded` Correct

We can use a **loop invariant** instead of saying "the loop looks right."

### 21.1. Invariant of Each Frame

For a `Frame(node)`:

- `nextChildIndex` tracks how many children have already been **pushed for processing**.
- `count` starts at 1, then adds the node counts of **completed children**.
- `points` starts at `node.ownPoints`, then adds the totals of **completed children**.
- `maxDepth` is the maximum depth of the node and completed subtrees.

A child **currently being processed** has its own frame; its results are merged into the parent **only after the child finishes**.

### 21.2. When a Frame Finishes

When `nextChildIndex == children.size()`, no unprocessed children remain. By induction hypothesis, all child subtrees have returned exact count/points/depth; adding them to the current node produces the right result for the subtree. We pop the frame and pass results to the parent.

### 21.3. When the Root Frame Finishes

Since the root has no parent, its `count`, `points`, and `maxDepth` are the metrics for the **entire tree**. This is the sole place returning `Completed`.

### 21.4. Loop Termination

On a finite acyclic tree:

- Every child edge is inspected once.
- Every node is pushed once **per tree occurrence**.
- Every frame is popped once all its children complete.
- Pending frames are bounded by node count (and more tightly by height in this postorder design).

Hence the algorithm terminates unless stopped early by budget or arithmetic error. On cyclic graphs, the "finite acyclic tree" assumption fails and a graph algorithm is needed.

## 22. Limiting Mechanism: From `StackOverflowError` to Typed Domain Errors

`Budget(maxNodes,maxDepth)` **turns overly large/deep inputs into predictable failure branches**:

~~~text
3-level input, maxDepth=5
    -> Completed(Report)

50,000-level input, maxDepth=2,000
    -> Rejected(TOO_DEEP)

5,000-node input, maxNodes=1,000
    -> Rejected(TOO_MANY_NODES)
~~~

This is far better than:

~~~java
// Do not treat SOE as validation:
// try {
//     scanRecursive(untrustedRoot);
// } catch (StackOverflowError error) {
//     return "too deep";
// }
~~~

**Critical limitation:** `scanBounded` checks node count and depth **after `Section root` already exists**, so it cannot replace **byte/depth limits in the parser**. Nor does it include a deadline/cancellation mechanism; production needs time and work budgets if nodes vary in processing cost.

### 22.1. Error Codes Differ from Runtime Exceptions

`Rejected(TOO_DEEP)` is a meaningful outcome from **budget rules**; `StackOverflowError` signals the environment ran out of frame space. `ArithmeticException` from `Math.addExact` signals the total does not fit in `long`. The three cases require **distinct handling contracts**.

### 22.2. `BigInteger` Can Be Used for Huge Totals

If individual nodes carry huge points or totals exceed `long`, changing `totalPoints` to `BigInteger` prevents integer overflow in addition, at higher CPU/heap cost; `BigInteger` **does not remove node, depth, or time limits**. A production API should choose numeric types and bounds per domain needs rather than waiting for extreme tests to fail.

## 23. JUnit Jupiter: Testing Results, Depth, and Budget Limits

A test like "call recursion with 1,000,000 levels and `assertThrows(StackOverflowError.class)`" is **unreliable**. Overflow depth depends on stack budget, JIT, JVM, and CI settings; such a test can also destabilize test workers or produce misleading diagnostics.

Instead, verify:

- **Both implementations share semantics** on small trees.
- The iterative version **completes a deep chain** given sufficient budget.
- Depth/node limits return the expected typed rejection.
- Children and outputs stay unchanged when callers mutate source collections.
- Additions use `Math.addExact` rather than silent overflow.
- These properties are scoped to the **finite acyclic tree domain**.

### 23.1. JUnit 5 Test Code

Place `DeepTreeWalkDemoTest.java` in the same package as `DeepTreeWalkDemo`, adding the project's **JUnit Jupiter 5** dependency. This is illustrative test code, **not compiled or JUnit-run output**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import org.junit.jupiter.api.Test;

class DeepTreeWalkDemoTest {

    private static DeepTreeWalkDemo.Report completed(
            DeepTreeWalkDemo.ScanResult result) {
        if (result instanceof DeepTreeWalkDemo.Completed ok) {
            return ok.report();
        }
        fail("Expected Completed, got " + result);
        throw new AssertionError("unreachable");
    }

    private static DeepTreeWalkDemo.LimitCode rejected(
            DeepTreeWalkDemo.ScanResult result) {
        if (result instanceof DeepTreeWalkDemo.Rejected bad) {
            return bad.code();
        }
        fail("Expected Rejected, got " + result);
        throw new AssertionError("unreachable");
    }

    @Test
    void shallowTreeMatchesIndependentExpectations() {
        var root = DeepTreeWalkDemo.sample();
        var expected = new DeepTreeWalkDemo.Report(
            4, 10, 3
        );

        assertEquals(expected,
            DeepTreeWalkDemo.scanRecursive(root));
        assertEquals(expected,
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(20, 10)
            )));
    }

    @Test
    void chainOfOneNodeWorksAtDepthBudgetOne() {
        var root = DeepTreeWalkDemo.chain(1, 7);

        assertEquals(
            new DeepTreeWalkDemo.Report(1, 7, 1),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(1, 1)
            ))
        );
    }

    @Test
    void deepChainIsProcessedWithoutRecursiveCallChain() {
        var root = DeepTreeWalkDemo.chain(50_000, 1);
        var result = completed(
            DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(
                    60_000, 60_000
                )
            )
        );

        assertEquals(50_000, result.nodeCount());
        assertEquals(50_000, result.totalPoints());
        assertEquals(50_000, result.maxDepth());
        // Do not call scanRecursive(root) in this case.
    }

    @Test
    void depthBudgetRejectsBeforePushingDeeperFrame() {
        var deep = DeepTreeWalkDemo.chain(100, 1);

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_DEEP,
            rejected(DeepTreeWalkDemo.scanBounded(
                deep, new DeepTreeWalkDemo.Budget(200, 10)
            ))
        );
    }

    @Test
    void rootWithChildrenFailsBudgetOneDepth() {
        var root = DeepTreeWalkDemo.sample();

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_DEEP,
            rejected(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(100, 1)
            ))
        );
    }

    @Test
    void nodeBudgetRejectsBeforeVisitingFifthNode() {
        var root = DeepTreeWalkDemo.chain(5, 1);

        assertEquals(
            DeepTreeWalkDemo.LimitCode.TOO_MANY_NODES,
            rejected(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(4, 10)
            ))
        );
    }

    @Test
    void exactNodeBudgetIsAccepted() {
        var root = DeepTreeWalkDemo.sample();

        assertEquals(
            new DeepTreeWalkDemo.Report(4, 10, 3),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(4, 3)
            ))
        );
    }

    @Test
    void childrenAreDefensivelyCopied() {
        List<DeepTreeWalkDemo.Section> source =
            new ArrayList<>();
        source.add(new DeepTreeWalkDemo.Section(
            "child", 2, List.of()
        ));
        var parent = new DeepTreeWalkDemo.Section(
            "parent", 1, source
        );

        source.clear();
        assertEquals(1, parent.children().size());
        assertThrows(
            UnsupportedOperationException.class,
            () -> parent.children().clear()
        );
        assertEquals(
            new DeepTreeWalkDemo.Report(2, 3, 2),
            completed(DeepTreeWalkDemo.scanBounded(
                parent,
                new DeepTreeWalkDemo.Budget(10, 10)
            ))
        );
    }

    @Test
    void invalidNodeDataAndBudgetAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Section(
                " ", 1, List.of()
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Section(
                "x", -1, List.of()
            ));
        assertThrows(NullPointerException.class,
            () -> new DeepTreeWalkDemo.Section(
                "x", 0, null
            ));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Budget(0, 5));
        assertThrows(IllegalArgumentException.class,
            () -> new DeepTreeWalkDemo.Budget(5, 0));
        assertThrows(IllegalArgumentException.class,
            () -> DeepTreeWalkDemo.chain(0, 1));
    }

    @Test
    void reportIsIndependentOfScanCallOrder() {
        var root = DeepTreeWalkDemo.sample();
        var budget = new DeepTreeWalkDemo.Budget(20, 10);

        var first = DeepTreeWalkDemo.scanBounded(root, budget);
        var second = DeepTreeWalkDemo.scanBounded(root, budget);

        assertEquals(first, second);
        assertEquals(
            new DeepTreeWalkDemo.Report(4, 10, 3),
            DeepTreeWalkDemo.scanRecursive(root)
        );
    }

    @Test
    void sharedSubtreeCountsEveryOccurrence() {
        var leaf = new DeepTreeWalkDemo.Section(
            "shared", 5, List.of()
        );
        var root = new DeepTreeWalkDemo.Section(
            "parent", 1, List.of(leaf, leaf)
        );

        assertEquals(
            new DeepTreeWalkDemo.Report(3, 11, 2),
            completed(DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(10, 10)
            ))
        );
    }

    @Test
    void arithmeticOverflowIsNotSilentlyWrapped() {
        var child = new DeepTreeWalkDemo.Section(
            "child", 1, List.of()
        );
        var root = new DeepTreeWalkDemo.Section(
            "parent", Long.MAX_VALUE, List.of(child)
        );

        assertThrows(ArithmeticException.class,
            () -> DeepTreeWalkDemo.scanRecursive(root));
        assertThrows(ArithmeticException.class,
            () -> DeepTreeWalkDemo.scanBounded(
                root, new DeepTreeWalkDemo.Budget(10, 10)
            ));
    }

    @Test
    void wideTreeAndDeepTreeMayHaveSameNodeCount() {
        var child = new DeepTreeWalkDemo.Section(
            "leaf", 1, List.of()
        );
        var wide = new DeepTreeWalkDemo.Section(
            "root", 1, List.of(child, child, child, child)
        );
        var deep = DeepTreeWalkDemo.chain(5, 1);
        var budget = new DeepTreeWalkDemo.Budget(10, 10);

        var a = completed(DeepTreeWalkDemo.scanBounded(
            wide, budget
        ));
        var b = completed(DeepTreeWalkDemo.scanBounded(
            deep, budget
        ));

        assertEquals(a.nodeCount(), b.nodeCount());
        assertEquals(a.totalPoints(), b.totalPoints());
        assertEquals(2, a.maxDepth());
        assertEquals(5, b.maxDepth());
    }

    @Test
    void zeroPointsAreValid() {
        var root = DeepTreeWalkDemo.chain(15, 0);

        assertEquals(
            new DeepTreeWalkDemo.Report(15, 0, 15),
            completed(DeepTreeWalkDemo.scanBounded(
                root,
                new DeepTreeWalkDemo.Budget(15, 15)
            ))
        );
    }

    @Test
    void resultNeverExceedsApprovedBudget() {
        var root = DeepTreeWalkDemo.sample();
        var budget = new DeepTreeWalkDemo.Budget(10, 10);
        var report = completed(
            DeepTreeWalkDemo.scanBounded(root, budget)
        );

        assertTrue(report.nodeCount() <= budget.maxNodes());
        assertTrue(report.maxDepth() <= budget.maxDepth());
    }

    @Test
    void finiteRandomShallowTreesMatchRecursiveOracle() {
        var random = new SplittableRandom(20261207);
        var budget = new DeepTreeWalkDemo.Budget(10_000, 10);

        for (int i = 0; i < 200; i++) {
            var root = randomTree(random, 4);
            var actual = completed(
                DeepTreeWalkDemo.scanBounded(root, budget)
            );
            var expected = DeepTreeWalkDemo.scanRecursive(root);
            assertEquals(expected, actual);
        }
    }

    private static DeepTreeWalkDemo.Section randomTree(
            SplittableRandom random, int depthRemaining) {
        int childCount = depthRemaining <= 1
            ? 0 : random.nextInt(0, 4);
        List<DeepTreeWalkDemo.Section> children =
            new ArrayList<>();
        for (int i = 0; i < childCount; i++) {
            children.add(randomTree(
                random, depthRemaining - 1
            ));
        }
        return new DeepTreeWalkDemo.Section(
            "node", random.nextLong(0, 100), children
        );
    }
}
~~~

### 23.2. Why Doesn't the Deep Test Rely on `assertThrows(StackOverflowError.class)`?

A recursive call on a 50,000-level input may overflow on one JVM yet behave differently on another. That is not a portable specification of the algorithm.

Instead, we verify **positive behavior**:

~~~text
Given a safely constructed 50,000-level chain
When scanBounded runs with sufficient budget
Then it returns Completed(Report)
And nodeCount=50,000, maxDepth=50,000
And does not require 50,000 recursive frames.
~~~

Thus the test works across more environments and focuses on the iterative version's contract.

### 23.3. Random Yet Seeded

The sample property test uses `SplittableRandom(20261207)` for a repeatable sequence of trees. Trees are capped at depth 4, using the recursive version as an **oracle on shallow data**. Never require the recursive version to succeed on huge depths; that is the very limit being avoided.

### 23.4. Two Broken Implementations Can Still Pass Differential Tests

That is why the first shallow test uses a **hand-calculated** expectation `Report(4,10,3)` alongside tests for `TOO_DEEP` and `TOO_MANY_NODES`. Comparing recursive and iterative outputs adds confidence, not a fully independent proof.

### 23.5. Deep Tree Tests Still Cost Heap

50,000 `Section` nodes are allocated and retained in memory. Tests may run slowly or exhaust RAM on constrained environments. Under tight CI limits, split them into a **stress test profile** or benchmark a suitable depth; never equate stack safety with a fixed magic number.

## 24. Property-Based Testing: Writing Laws Instead of Only Examples

A property for the scanner:

\[
\text{nodeCount}(root)
=1+\sum_{c\in children(root)}\text{nodeCount}(c).
\]

Similarly:

\[
\text{totalPoints}(root)
=\text{ownPoints}(root)+\sum_{c}\text{totalPoints}(c).
\]

And:

\[
\text{maxDepth}(root)
=
\begin{cases}
1 & children(root)=\varnothing\\
1+\max_c\text{maxDepth}(c) & \text{otherwise}.
\end{cases}
\]

These formulas define an independent **reference model** or metamorphic relations.

### 24.1. Adding a Leaf

Given a tree `root` with total points `p` and node count `n`. Adding a leaf with points `w` at a valid parent position yields:

~~~text
newCount = n + 1
newTotal = p + w
newMaxDepth >= oldMaxDepth
~~~

`newMaxDepth` does not necessarily rise by 1: adding a leaf to a shallow branch can keep maximum depth unchanged.

### 24.2. Reordering Siblings

When the computation only sums `ownPoints` and counts nodes:

~~~text
count(permutation(children)) == count(children)
total(permutation(children)) == total(children)
maxDepth(permutation(children)) == maxDepth(children)
~~~

In `DeepTreeWalkDemo`, there are no order-sensitive side-effect outputs, so `Report` stays invariant under sibling permutation. For algorithms **emitting a preorder list**, sibling order matters.

### 24.3. Changing `ownPoints` of One Leaf

If points change from `a` to `b` without overflow:

~~~text
newCount = oldCount
newDepth = oldDepth
newTotal = oldTotal - a + b
~~~

This tests result content **differently** from merely comparing two implementations' outputs.

### 24.4. Rejected Results Must Have Meaningful Error Codes

In the current `scanBounded` code, check priority before pushing a child is:

~~~text
1. depth budget
2. node budget
~~~

If both are violated simultaneously, the function returns `TOO_DEEP`. This is a **specific policy** of the implementation; tests should not randomly expect `TOO_MANY_NODES` there.

### 24.5. Shrinking

If a property fails on a 200-node tree, a framework can shrink it down to:

~~~text
root: 1
  |
  +-- child: 2
       |
       +-- leaf: 3
~~~

with `maxDepth=2`, immediately exposing a **depth-check-before-push** bug. A minimal counterexample preserving tree invariants is far easier to diagnose than logs of thousands of nodes.

## 25. Mutation Testing: Injecting Faults to Verify Suite Strength

| Intentional mutant | Consequence | Test/property that must catch it |
| --- | --- | --- |
| Remove recursive base case | Non-termination / stack overflow | Code review + leaf test |
| Fail to increment `nextChildIndex` | Reprocesses same child repeatedly, loops | Shallow test + timeout |
| Pop parent before finishing children | Missing counts/sums | Hand-computed oracle, property |
| Add `count` twice | Wrong node count | `Report(4,10,3)` |
| Forget adding `ownPoints` | Missing points | Shallow test |
| Use root depth=0 when contract says root=1 | Depth off by 1 | Root leaf test |
| Use `>` instead of `>=` checking depth before push | Allows one extra level | Budget depth=1 test |
| Check `maxNodes` only after pushing | Exceeds budget before rejecting | Exact boundary test |
| Replace `Math.addExact` with `+` | Silent overflow | `Long.MAX_VALUE + 1` test |
| Return `Completed` before handling all children | Incomplete results | Wide/deep tree tests |
| Use `visited` `Set` when counting tree occurrences | Undercounts shared subtrees | Shared leaf test |
| Mutate source `Section.children` | Purity/aliasing violation | Defensive-copy test |
| Call `child.toString()` inside DFS | Indirect recursion | Static review / log policy |
| Retry after `StackOverflowError` | Repeated resource failure | Design review |
| Drop parser limits on external input | Resource exhaustion before scanner | Integration boundary tests |

Mutation testing does not prove **no bugs exist**; some mutants may be equivalent on the defined domain. Its goal is checking whether the suite truly guards **the algorithm's key invariants**.

## 26. Performance: Properly Comparing Recursion, Loops, and Explicit Stacks

Avoiding `StackOverflowError` **does not automatically make an algorithm faster**. Three approaches have different overheads:

| Approach | Auxiliary call stack | Auxiliary heap | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| Direct recursion | \(O(h)\) | Output-dependent, usually few heap frames | Clear tree structure; concise code | Stack limit, frame overhead |
| Java tail recursion | \(O(h)\) still possible | Accumulator-dependent | Easy mathematical transformation | No TCO guarantee |
| Linear loop | \(O(1)\) | \(O(1)\) if accumulator small | Practical, easy to optimize | Does not express branching/backtracking directly |
| DFS with `Deque<Node>` | \(O(1)\) Java call stack | \(O(\text{frontier})\) | Suits trees/graphs, large depth | Must manage order, visited, and heap |
| Postorder with `Deque<Frame>` | \(O(1)\) Java call stack | \(O(h)\) | Supports child results before parent | Needs `nextChildIndex` state |
| Trampoline | \(O(1)\) Java call stack | Many short-lived `Bounce`/closures | Preserves tail-step style | Allocations, GC, harder to debug than loops |
| Queue/BFS | \(O(1)\) Java call stack | \(O(\text{width})\) or higher | Ideal for shortest paths in unweighted graphs | Large queue on wide trees |

### 26.1. \(O(n)\) Complexity Does Not Determine Latency

Two \(O(n)\) algorithms can differ in speed due to:

- Number of Java method calls and JIT inlining.
- Cache locality of inputs and auxiliary structures.
- Allocations of `Frame`, `Supplier`, `Report`, and GC overhead.
- `Math.addExact`/`BigInteger` checks and arithmetic cost.
- Logging, instrumentation, and metrics frequency.
- Branch prediction and traversal order.

An iterative scanner can be faster or slower than recursion on **shallow** trees depending on JVM and data. For very deep trees, the decisive difference is that the iterative version has a **clearer stack-safety contract**.

### 26.2. Use JMH for Microbenchmarks Instead of One-Off Timing

~~~java
long start = System.nanoTime();
var report = DeepTreeWalkDemo.scanRecursive(
    DeepTreeWalkDemo.sample()
);
long elapsed = System.nanoTime() - start;
~~~

A single measurement like this is skewed by JIT warmup, GC, CPU frequency scaling, and scheduling; never claim "recursion is 2x faster" from it.

When measuring:

~~~text
Inputs:
  balanced tree: 10, 1,000, 100,000 nodes
  chain: 10, 1,000, 50,000 nodes
  star/wide tree: root + 10,000 children

Variants:
  recursive on safe shallow inputs
  iterative simple DFS
  iterative postorder
  trampoline (tail-like workloads)

Metrics:
  ns/op, bytes/op, allocation rate
  retained heap, GC, p95/p99 under load
  rejection rate with depth/node budget
~~~

For recursion, **do not benchmark at depths intended to exceed environment limits**. Use JMH warmup/forks/state, isolate **input generation** from **scanning**, and consume outputs so the compiler does not eliminate work.

### 26.3. Compare Under Identical Semantics

`countRecursive` (counting nodes only) is not functionally equivalent to `scanBounded` (counting nodes, summing points, computing depth, and enforcing budgets). For a fair benchmark, both implementations must:

1. Compute the same metrics.
2. Run on the same input snapshot.
3. Use the same arithmetic policy.
4. Separate or disclose validation/budget overhead differences.
5. Never read clocks or perform I/O on the hot path of only one side.

### 26.4. TCO Is Not a Universal "Optimization Switch"

Even if a specific JVM optimizes one recursion pattern, **never assume every recursion shape is safe**. Sound engineering designs rely on **guaranteed** properties, not accidental JIT optimization of a sample benchmark.

## 27. Debugging `StackOverflowError` in Production

When facing a stack overflow, check whether it is a **repeating call cycle**, a **missed stopping condition**, or **unusually deep valid input**. Useful investigation steps:

1. Identify the offending request/job/operation without logging full sensitive payloads.
2. Inspect the useful slice of the stack trace: which method repeats, and is there a multi-method cycle?
3. Check base cases, decreasing measures, and branches that might recurse with unchanged inputs.
4. Check whether inputs have extreme `depth`, `nodeCount`, cycles, or boundary values.
5. Look for **indirect** recursion sites such as serialization, record `toString`, logging, schema traversal, or `equals/hashCode`.
6. Check relevant JVM/thread settings without assuming dev matches production.
7. Try reproducing with the **smallest input that triggers the logic bug**, rather than probing stack limits with infinite calls.
8. Ship an algorithmic/limit fix and regression tests.

### 27.1. Case A: Correct Base Case, Yet Input Too Deep

~~~text
process(10,000 nested nodes)
  -> process(child)
     -> process(child)
        ...
~~~

Investigation reveals a structurally valid chain with `depth=10,000`. Fix: process via iterative postorder/DFS and enforce an appropriate **`maxDepth`**. Raising `-Xss` is only a secondary option when algorithms cannot be changed and operational parameters are clearly bounded.

### 27.2. Case B: Cycle

~~~text
visit(A)
  visit(B)
    visit(C)
      visit(A)
        ...
~~~

Root cause is **missing cycle detection**, not a small stack. Switching to an iterative loop without `visited` or `activePath` will still loop infinitely. Fix: define graph semantics, detect cycles, and fail or prune edges per policy.

### 27.3. Case C: Self-Call via `toString`

~~~java
static void logCategory(Category category) {
    System.out.println(category); // Can invoke deep toString.
}
~~~

If `Category` is a deep record or has cycles through mutable fields, logging can trigger a new deep call chain. Fix: log ID/count/depth, bound display depth, and never serialize whole graphs into one log message.

### 27.4. Catching Errors at the Outermost Boundary Helps Monitoring, Not "Recover and Continue"

A top-level supervisor layer may sometimes catch an `Error` to record an incident or restart a workload under process management. Still:

- Never assume enough stack remains to build huge reports.
- Never retry the exact same failing input indefinitely.
- Never map `StackOverflowError` blindly to HTTP 400 without classifying the input.
- Never swallow `Throwable` and treat a transaction as safe.

Prioritize **preventing errors via validation and budgeted algorithms**, then verify system-level incident handling.

## 28. Design Decision: When Should Recursion Stay?

There is no rule that "Java recursion is always wrong." When choosing:

| Situation | Usually appropriate approach | Reason |
| --- | --- | --- |
| Shallow tree with guaranteed depth, e.g., bounded AST parser | Recursion | Concise, close to mathematical definition |
| List potentially hundreds of thousands of nodes long | Loop | \(O(1)\) call stack |
| Unbounded deep tree needing node-by-node traversal | DFS with `ArrayDeque` | Does not open frames per depth level |
| Deep tree needing child results before parent | Postorder with explicit frames | Simulates continuation stack |
| Tail-like algorithm in functional library style | Trampoline or loop | Deferred steps avoid deep Java recursion |
| Graph with cycles | Iterative DFS/BFS + `visited`/`activePath` | Controls termination and graph semantics |
| Client-supplied JSON/XML | Parser with depth/node/byte budgets | Blocks resource attacks before object graph |
| Merely increasing stack to "fix" infinite recursion | Inappropriate | Does not fix termination |
| Recursion depth proved at most a few dozen | Recursion can be very reasonable | High clarity, low overhead |

### 28.1. A Practical Rule of Thumb

If **maximum depth is a small constant guaranteed by the domain** and target runtime stacks have comfortable headroom, recursion can be a great choice.

If **depth depends on external inputs or unbounded data sizes**, choose iterative/explicit-stack algorithms or enforce budgets at the boundary. Never pick recursion just because "it worked on sample fixtures."

### 28.2. Depth Limits Do Not Replace Node Limits

A tree of depth 2 whose root has one million children still consumes massive **heap and CPU**. Conversely, a single-child chain has low branching factor yet huge depth. Enforce at least **two independent budgets**: depth and total nodes/work items.

### 28.3. Node Limits Do Not Replace Timeouts

Even a 100-node tree can perform heavy arithmetic or slow I/O at each node. A deadline/cancellation policy is still needed when workloads have SLAs. Removing recursion only addresses **one resource dimension**.

### 28.4. When Recursion Is Still the Right Engineering Choice

A recursive descent parser can be much easier to debug than an explicit state machine. If the parser enforces a **low hard nesting limit** verified at the boundary and tested on the target runtime, recursion is entirely appropriate. There is no need to write a giant trampoline for a grammar capped at 20 levels of nesting.

## 29. Misconceptions That Easily Cause Bugs

| Misconception | Consequence | Right understanding |
| --- | --- | --- |
| "Having a base case prevents `StackOverflowError`." | Deep inputs still overflow | Termination differs from stack safety |
| "SOE always means an infinite loop." | Misses very deep finite chains | Check input depth |
| "`StackOverflowError` is a `RuntimeException`." | Wrong `catch` type | It is an `Error`, `VirtualMachineError` |
| "Just increase heap `-Xmx`." | Does not fix frame exhaustion | Stack and heap have separate limits |
| "Raising `-Xss` is a permanent fix." | Increases per-thread native memory | Fix algorithm and input limits |
| "Java optimizes all tail recursion." | Deep recursion still overflows | Java 17 does not guarantee TCO |
| "Tail recursion means ending with `return`." | Misidentifies tail calls | Call must be the final action with nothing after |
| "`return n + f(n-1)` is tail-recursive." | Return still adds `n` | `f` is not in tail position |
| "`BigInteger` fixes stack overflow too." | Stack remains O(n) | Only expands numeric width |
| "Using `record` makes stack overflow impossible." | `toString/equals` can recurse deeply | Immutability differs from resource safety |
| "Trees with many nodes are always deep." | Poor algorithm choice | Depth depends on shape |
| "Trees with few nodes aren't deep." | A chain still has h=n | Always check `maxDepth` |
| "Count total calls to measure stack." | Misreads Fibonacci | Count concurrent active frames |
| "Converting recursion to `while` fixes cycles." | Loop still runs forever | Needs `visited`/`activePath` |
| "Re-visiting any node implies a cycle." | False positives on DAGs | Distinguish `visited` from `activePath` |
| "`HashSet<Node>` is always safe on graphs." | Recursive `equals/hashCode` | Use suitable IDs or identity |
| "Explicit stacks use zero memory." | Heap/OOM on large frontiers | Analyze heap budget |
| "DFS pushing children in order pops them in order." | Reversed output | `Deque` is LIFO |
| "`Deque` only works for preorder DFS." | Fails subtree aggregation | Use `nextChildIndex` frames for postorder |
| "Trampolines allocate no objects." | GC pressure | `More`/closures allocate per step |
| "Lazy `Stream` makes internal recursion safe." | Building stream recurses | Outer laziness does not fix recursive callbacks |
| "`peek` guarantees logging every node." | Lost audits/traces | Streams short-circuit and optimize |
| "`long` sum never overflows for 50k nodes." | Large node points still exceed `long` | Use checked arithmetic |
| "A 10k-level SOE test is portable." | Flaky CI | Test iterative results and budgets |
| "JIT warmup proves runtime always optimizes." | Prod differs from test/debug | Do not depend on unguaranteed optimizations |
| "Catching SOE and retrying is resilience." | Repeated failure, unsafe state | Prevent/limit; handle incidents at boundaries |
| "Scanner budget alone protects HTTP." | Payloads OOM before scanning | Enforce limits in decoder |
| "Depth=2 means a small tree." | Root with million children | Bound nodes/bytes separately |
| "Right result is all that matters." | Exceeds deadline/heap/stack | Add resource contracts |
| "FP forbids loops and mandates recursion." | Fragile designs on JVM | Pure APIs can use local loops |

### 29.1. Diagnostic Question

When reviewing a recursive method, ask:

> **Which measure decreases to guarantee termination? What input shape determines maximum frame depth? If input exceeds that limit, does the system return a meaningful error or throw `StackOverflowError`?**

If you cannot answer these, a successful run on a small fixture is **insufficient evidence** for production deployment.

## 30. Practice Exercises with Solutions

Exercises span stack modeling, termination bugs, DFS/postorder design, and resource limits. If a question asks whether Java 17 "definitely" throws SOE at a specific depth, distinguish **high risk** from a **portable guarantee**.

### Exercise 1 — Counting Active Calls

~~~java
static int f(int n) {
    if (n == 0) return 0;
    return 1 + f(n - 1);
}
~~~

For `f(4)`, at most how many calls to `f` itself are active simultaneously, including the base case?

**Solution:** **5** calls: `f(4)`, `f(3)`, `f(2)`, `f(1)`, `f(0)`—not counting the caller method and runtime frames.

### Exercise 2 — Is Having a Base Case Enough?

~~~java
static int broken(int n) {
    if (n == 0) return 0;
    return 1 + broken(n);
}
~~~

Why can `broken(5)` overflow the stack?

**Solution:** The argument remains `5` in every call; base case `n==0` is unreachable. This is a **termination** bug, not simply a small `-Xss` setting.

### Exercise 3 — Decreasing in the Wrong Direction

Is `f(n) = n==0 ? 0 : 1+f(n-1)` well-defined for every `int` in practical programming?

**Solution:** No. For `n<0`, the measure moves away from the base case; integer subtraction can eventually wrap around, and before that recursion can overflow the stack. Restrict the domain to `n>=0` or handle negative inputs separately.

### Exercise 4 — Termination vs. Stack Safety

`countDown(1_000_000)` always decreases its parameter to 0. What does that prove?

**Solution:** Under valid arithmetic and positive domain, it proves **logical termination**, not **stack safety** on a bounded JVM. Call depth is \(O(n)\); use a loop for large inputs.

### Exercise 5 — Error Hierarchy

Is `StackOverflowError` a subtype of `RuntimeException` or `Error`?

**Solution:** It is an `Error`, specifically `VirtualMachineError`. Do not treat it as ordinary validation or write `catch (Exception)` expecting to catch it.

### Exercise 6 — Stack or Heap?

Where does `ArrayDeque<Frame>` storing explicit frames live in the standard Java model?

**Solution:** `Frame` objects and the backing array of `ArrayDeque` are allocated/managed on the **heap in the observable model**, without pushing a new Java method frame per node. JIT may optimize specific allocations; in complexity analysis we still count auxiliary heap.

### Exercise 7 — Balanced Tree DFS Cost

A balanced binary tree has \(n=65,535\) nodes; roughly how many levels tall is it?

**Solution:** \(2^{16}-1=65,535\), so a perfect binary tree has **16 levels**. Recursive DFS uses \(O(16)\) call stack in this model while visiting tens of thousands of nodes.

### Exercise 8 — Chain Tree

A tree has 65,535 nodes, each having at most one child. What is the DFS recursion depth in levels?

**Solution:** **65,535 levels**. Same `nodeCount` as Exercise 7 yet vastly deeper. That is why `maxDepth` must be measured separately from `nodeCount`.

### Exercise 9 — Naive Fibonacci

~~~java
static long fib(int n) {
    if (n < 2) return n;
    return fib(n - 1) + fib(n - 2);
}
~~~

Why is time huge yet stack depth is not on the same scale as total calls?

**Solution:** Each call has two branches executed sequentially; one deepest path decrements `n` down to the base case, so **call stack is O(n)** while **total calls grow exponentially**. Also add an `n>=0` guard and overflow checks.

### Exercise 10 — Identifying Tail Recursion

Between:

~~~java
static long a(int n) {
    return n == 0 ? 0 : n + a(n - 1);
}
static long b(int n, long acc) {
    return n == 0 ? acc : b(n - 1, acc + n);
}
~~~

Which method is tail-recursive?

**Solution:** `b`, because calling `b(n-1,...)` is the last action; `a` still adds `n` after the subcall returns. Still needs an `n<0` guard and overflow checking on `acc+n`.

### Exercise 11 — Does Tail Recursion Guarantee Avoiding SOE in Java 17?

**Solution:** No. Java 17 does not guarantee TCO. When depth depends on large inputs, use loops, trampolines, explicit stacks, or depth limits.

### Exercise 12 — Rewriting Tail Recursion as a Loop

Write `sum(1..n)` with \(O(1)\) call stack, assuming `n>=0`.

**Suggested solution:**

~~~java
static long safeSum(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n < 0");
    }
    long sum = 0;
    for (long i = 1; i <= n; i++) {
        sum = Math.addExact(sum, i);
    }
    return sum;
}
~~~

Using `long i` avoids `int i` wraparound at `Integer.MAX_VALUE`. The function still takes \(O(n)\) CPU; very large `n` requires a deadline.

### Exercise 13 — Factorial and Overflow

What two risks does `factorialRecursive(21)` face without `Math.multiplyExact`?

**Solution:** Arithmetically, `21!` exceeds `long`, causing silent overflow. Stack-wise, recursion takes \(O(n)\) frames; 21 levels is normally fine on typical JVMs, yet for very large `n` SOE risk exists. These are **two distinct risks**.

### Exercise 14 — Does `BigInteger` Fix SOE?

`factorialBig(n)` still calls itself `n` times. Is it stack-safe for `n=1_000_000`?

**Solution:** No guarantee. `BigInteger` handles result width, not call depth. It also increases arithmetic/heap costs as results grow huge.

### Exercise 15 — What Is `-Xss` Used For?

**Solution:** On supporting JVMs, `-Xss` configures thread stack size per platform/runtime. Increasing it allows deeper chains yet increases per-thread memory/native address space usage. It neither fixes infinite recursion nor provides an absolute portable guarantee.

### Exercise 16 — Multiple Threads

Do two platform threads running recursion concurrently share one JVM call stack?

**Solution:** No. Each thread has its own stack in the JVM model. Many threads with large stacks raise total process memory demand.

### Exercise 17 — Traversing a Long Linked List

A 100,000-node `Link` list needs to be summed. Should you use direct recursion or a loop?

**Solution:** A loop via `cursor = cursor.next()` is better because it uses \(O(1)\) call stack. `Math.addExact` can detect overflow. If linked structures from external sources can contain cycles, add a visited policy.

### Exercise 18 — Which Stack Does DFS Use?

When using `ArrayDeque<Node> pending`, is auxiliary space guaranteed \(O(1)\)?

**Solution:** Call stack depth is \(O(1)\), yet `pending` uses **heap** and can hold many nodes along the frontier—up to \(O(n)\) depending on tree shape and algorithm.

### Exercise 19 — LIFO Order

A root has children `[A,B,C]`. If we call `push(A)`, `push(B)`, `push(C)` on `ArrayDeque`, which node is `pop()`ped first?

**Solution:** `C`, because `push`/`pop` is **LIFO**. To visit `A` first, push from `C` down to `A`.

### Exercise 20 — What Must Postorder Remember?

To compute `total(node) = own + totals(children)` with an explicit stack, what minimum state must a frame store?

**Solution:** Current node, **next child index** (`nextChildIndex`), `subtotal` accumulator, and depth/extra state if needed. Once a child completes, merge its subtotal into the parent frame.

### Exercise 21 — Why Not Pop Parent Immediately Upon Pushing Child?

**Solution:** The parent still must process remaining children and combine results. Popping early without keeping a continuation risks dropping siblings or losing accumulated subtotals.

### Exercise 22 — Case Study Result

For tree:

~~~text
course:1
  module:2
    lesson:3
  exercise:4
~~~

Compute `Report`.

**Solution:** `nodeCount=4`, `totalPoints=10`, `maxDepth=3`. Root is at depth 1.

### Exercise 23 — Depth Budget = 1

What does `scanBounded(rootLeaf,Budget(1,1))` return? And `rootWithChild` under the same budget?

**Solution:** Leaf returns `Completed(Report(nodeCount=1,maxDepth=1,...))`. Root with a child returns `Rejected(TOO_DEEP)` before pushing the depth-2 child.

### Exercise 24 — Node Count Budget

A tree has 5 nodes, budget `maxNodes=4`, `maxDepth=10`; assuming a shape allowing enough depth, what is the result?

**Solution:** `Rejected(TOO_MANY_NODES)` right before discovering the 5th node. Never increment `discovered` past the budget before checking.

### Exercise 25 — Both Depth and Count Violated

In `scanBounded`, which error code takes precedence if pushing a child would exceed both depth and `maxNodes`?

**Solution:** `TOO_DEEP`, because the code checks `current.depth >= maxDepth` before `discovered >= maxNodes`. This is a concrete example policy; changing priority requires updating code and tests.

### Exercise 26 — Deep Chain of 50,000 Nodes

`chain(50_000,1)` is scanned with `Budget(60_000,60_000)`. What `Report` is expected?

**Solution:** `Report(50_000,50_000,50_000)`. The iterative version uses heap frames proportional to depth, **without creating 50,000 Java recursive call frames**.

### Exercise 27 — Shared Subtree

A root has two child slots both pointing to the same 5-point `leaf`, while root has 1 point. Under the case study's **tree occurrence** semantics, what is the result?

**Solution:** `nodeCount=3`, `totalPoints=11`, `maxDepth=2`, because `leaf` is counted **twice**. For DAG unique nodes, the result differs and requires a visited set/distinct IDs.

### Exercise 28 — Cyclic Graph

`A -> B -> C -> A` is processed by iterative DFS without `visited`. Is termination fixed?

**Solution:** No. The loop can keep pushing infinitely and exhaust heap or time out. You need cycle detection/`visited` per graph semantics.

### Exercise 29 — Is a Diamond DAG a Cycle?

~~~text
A -> B -> D
 \-> C -> D
~~~

Does encountering `D` twice prove the graph has a cycle?

**Solution:** No. `D` is a shared node. Use **`activePath`/gray state** to detect back-edges on the active DFS path; global `visited` alone merely avoids revisiting when counting unique nodes.

### Exercise 30 — `toString` on Deep Records

Why can printing a 50,000-level `Section` chain cause issues even though iterative scanning is safe?

**Solution:** Record-generated `Section.toString()` walks `children` across layers; formatting the object is **another traversal algorithm**, potentially deep and expensive. Log a summary or depth-bounded preview rather than printing the whole tree.

### Exercise 31 — Infinite Streams

Does `Stream.iterate(1,x->x+1)` need a limit when only 10 elements are wanted?

**Solution:** Yes: use `.limit(10)` or a suitable short-circuiting terminal operation. A lazy stream does not mean consuming infinitely many elements terminates.

### Exercise 32 — Trampoline

Why can `More(() -> step(next))` avoid a deep Java call stack while `More(step(next))` does not?

**Solution:** The lambda defers building the next step until the **trampoline loop** calls `Supplier.get`. Calling `step(next)` eagerly while constructing the object executes recursion immediately. Trampolines also allocate objects and still need termination.

### Exercise 33 — Checked Arithmetic

A root node has `Long.MAX_VALUE` points and one child has 1 point. With `Math.addExact`, what should the scanner do?

**Solution:** Throw `ArithmeticException` instead of returning a negative overflowed number. Production code can switch to `BigInteger` or return a typed `TOTAL_OUT_OF_RANGE` error if overflow is an expected domain failure. **Stack safety does not prove numerical safety.**

### Exercise 34 — Parser Limits

A 500 MB JSON payload is deserialized into a tree before calling `scanBounded(maxNodes=1000,maxDepth=20)`. Is the service adequately protected?

**Solution:** No. Heap/CPU can be exhausted before the scanner runs. Enforce byte/depth/node limits **inside the decoder/streaming parser**, plus timeouts and concurrency limits.

### Exercise 35 — Choosing Recursion for Shallow Trees

An AST has maximum depth proved to be **12** by grammar/decoder, and needs a readable parser. Must every recursion be converted to frame objects?

**Solution:** Not necessarily. Recursion can be clear and safe enough within that domain after verifying runtime/stack budget. Do not sacrifice readability without an actual risk.

### Exercise 36 — Recognizing Multiple Safety Layers

A PR converts recursion to iterative DFS, adds `maxDepth`, yet lacks a node limit, lacks cycle handling, and calls `logger.info(root.toString())`. Is it production-ready?

**Solution:** No. Risks remain: heap/CPU exhaustion, non-termination on cyclic graphs, and deep recursion inside `toString`. Combine **termination, stack safety, resource budgets, graph semantics, and logging policies**.

## 31. Review Checklist Before Using Recursion in Java

### 31.1. Termination and Input Domain

1. **Are base cases accurately specified?**
2. **Does every subcall shrink a lower-bounded measure?**
3. **Does the function handle `null`, empty, negative, and out-of-domain inputs?**
4. **Is there mutual or indirect recursion?**
5. **Is the source a tree or a cyclic graph?**
6. **If cyclic, are `visited`/`activePath` policies clear?**
7. **Are invalid-input errors separated from runtime/infrastructure failures?**
8. **Are arithmetic overflow and division-by-zero risks checked?**
9. **Can any branch bypass the base case?**
10. **Are there small counterexample tests for base cases and shrink steps?**

### 31.2. Stack and JVM Configuration

11. **Has stack depth been analyzed by input shape?**
12. **Are total calls distinguished from active frames?**
13. **Is there a real `maxDepth` measurement on actual inputs?**
14. **Is it understood that Java 17 does not guarantee tail-call optimization?**
15. **Have assumptions that tail recursion automatically uses O(1) stack been eliminated?**
16. **Are stack limits described as environment-dependent rather than a fixed threshold?**
17. **Is `-Xss` treated as a measured trade-off, not a termination fix?**
18. **Is total native memory across many platform threads accounted for?**
19. **Do tests avoid running huge inputs just to expect `StackOverflowError`?**
20. **Is `StackOverflowError` treated as an `Error`, not validation?**

### 31.3. Alternative Algorithms and Correctness

21. **For long/deep inputs, can a loop or explicit stack be used?**
22. **If child results are needed before parent, is there a `nextChildIndex` frame?**
23. **Is there an explicit invariant for every frame/accumulator?**
24. **Are explicit stacks prevented from growing forever on cycles?**
25. **Is `Deque` heap usage analyzed by width/frontier as well as depth?**
26. **Is encounter order preserved when output depends on ordering?**
27. **Is `visited` keyed by identity/ID matching DAG semantics?**
28. **Are wide, chain, and multi-level trees all tested?**
29. **Are shallow-tree results verified against an independent oracle?**
30. **Are immutable inputs verified to yield deterministic outputs without mutation?**

### 31.4. Resource Limits and Operations

31. **Are request bytes bounded before parsing?**
32. **Are nesting depths bounded at both decoder and algorithm?**
33. **Are node counts / work items bounded?**
34. **Are deadlines, cancellation, and concurrency budgets enforced?**
35. **Are GC, allocation, and latency measured on target workloads?**
36. **Is unbounded `toString`/serialization avoided on deep object graphs?**
37. **Are `TOO_DEEP`, `TOO_MANY_NODES`, overflow, and input errors classified separately?**
38. **Are exact-limit and just-over-limit boundary cases tested?**
39. **Are I/O, timeout, and error-recovery risks documented in the shell?**
40. **Are finite-acyclic-tree assumptions and shared-subtree semantics documented?**

A checklist only matters when each answer ties to **code, tests, or evidence**. Writing "depth checked" while checking only after creating 1,000,000 frames is not an effective stack safeguard.

## 32. Summary: Recursion Is an Expressive Tool, Stack Safety Is an Operational Contract

Recursion expresses self-similar structures very naturally:

~~~text
sum(node)
  = ownValue(node) + sum(children)
~~~

Yet Java executes calls inside a model with **finite stack frames**. On overly deep inputs, a **pure, immutable, terminating** function can still throw `StackOverflowError`. Mathematical termination **does not** imply stack safety; avoiding stack overflow **does not** imply heap, CPU, or deadline safety.

~~~text
        RECURSIVE ALGORITHM
                |
                v
          Base case exists?
                |
                v
        Measure always shrinks?
                |
                v
        Maximum stack depth?
          /             \
   Small bound       Unbounded
        |                  |
        v                  v
  Recursion may        Loop or
  be reasonable     explicit stack
        |                  |
        +-------+----------+
                |
                v
          RESOURCE BUDGET
     maxDepth + maxNodes + bytes
      + deadline + concurrency
                |
                v
       IMMUTABLE RESULT / ERROR
                |
                v
         IMPERATIVE SHELL
       I/O, logging, monitoring
~~~

**Java 17 does not guarantee optimizing tail recursion** into loops. Increasing `-Xss` shifts overflow thresholds while raising per-thread stack memory and does not cure infinite recursion. For most large linear problems, a **loop** is both simple and stack-safe. For deep trees needing child results before parent results, **postorder with `ArrayDeque<Frame>`** is a practical choice. Trampolines can emulate tail calls at the cost of allocations.

The `DeepTreeWalkDemo` case study shows how to preserve a **functional core**: inputs are immutable `Section`s, outputs are `Completed(Report)` or `Rejected(LimitCode)`, local mutable frames never leak, and every scan runs under `maxNodes`/`maxDepth` budgets. Algorithmic bounds must still pair with **parser byte/depth limits**, cycle checks, timeouts, and memory budgets in production.

**Practical principle:** before using recursion on the JVM, ask three questions—**"Does it terminate on every promised input?", "What is the maximum call-stack depth?", "When budgets are exceeded, does the program fail cleanly or crash from resource exhaustion?"**. Combining a **pure functional model** with **JVM-appropriate algorithms** yields software that is both easy to reason about and safe to operate.
