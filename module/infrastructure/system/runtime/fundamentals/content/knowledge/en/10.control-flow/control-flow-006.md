# Recursion, Call Depth, and Stack Overflow Risk

Recursion is a way of organizing control in which an operation calls itself, directly or through a chain of other operations. This approach often expresses problems with repetitive structures naturally, such as trees, graphs, partitioning, or nested data processing. However, each call may need to save state to resume after the child call completes. When the number of pending calls grows too large, the program can exceed the resource limit allocated for the stack and encounter a **stack overflow**.

This lesson belongs to the **Control Flow** chapter of **RUNTIME_FUNDAMENTALS**: exploring the runtime of programs and software in general, independent of any specific programming language. The focus is on the relationship between recursion, call chains, state saved during function calls, stack limits, and choosing an appropriate execution model.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain direct recursion, indirect recursion, and mutual recursion.
2. Describe the role of the call stack and stack frames in a call chain.
3. Distinguish recursion depth, total number of calls, processing time, and required memory.
4. Identify base cases, problem progress measures, and causes of infinite recursion.
5. Explain why large call depth can cause a stack overflow.
6. Evaluate tail recursion and understand the limits of tail-call optimization.
7. Convert a recursive solution to a loop, an explicit stack, or an appropriate data structure.
8. Test and control call-depth risks in real runtimes.

## 1. What Is Recursion?

**Recursion** is a method where an operation solves a problem by calling itself on a subproblem. The call can be direct or indirect.

- **Direct recursion:** operation A calls A itself.
- **Indirect / mutual recursion:** A calls B, and B calls A back; or multiple operations form a call cycle.
- **Structural recursion:** calls follow a data structure, such as each tree node invoking processing on its child nodes.
- **State-based recursion:** calls proceed with a smaller state or one closer to a termination condition.

Conceptual example: to compute the sum of elements in a list, one can take the first element and add it to the sum of the rest. A large problem is reduced to a smaller one.

```text
sum(list):
    if list is empty:
        return 0
    else:
        return first element + sum(remaining elements)
```

This is language-neutral pseudocode. It describes the idea without deciding whether the runtime stores call state using a machine stack, heap frames, or another mechanism.

### 1.1. Direct Recursion

```mermaid
flowchart TD
    A["process(n)"] -->|"calls process(n-1)"| B["process(n-1)"]
    B -->|"calls process(n-2)"| C["process(n-2)"]
    C -->|"calls process(n-3)"| D["..."]
    D --> E["Base case"]
```

Each call steps deeper into the chain. Upon reaching the base case, pending calls sequentially resume their remaining work and return results.

### 1.2. Mutual Recursion

```mermaid
flowchart LR
    A["check_even(n)"] -->|"calls"| B["check_odd(n-1)"]
    B -->|"calls"| A
```

Mutual recursion still creates a call chain just like direct recursion. When inspecting a stack trace, one must look at the cycle across multiple functions rather than only searching for a function calling itself.

### 1.3. Recursion Is Not Inherently a Bug

Recursion is an algorithm-structuring tool. It is useful when:

- The problem has self-similar structure or natural decomposition.
- Traversing trees, syntax trees, nested directories, or hierarchical structures.
- Expressing divide-and-conquer algorithms.
- Processing logic for each node depends on the results of processing its child nodes.

Risks emerge when depth is uncontrolled, the base case is flawed, state grows too quickly, or the call count exceeds the runtime's resource capacity.

## 2. Base Case and Progress

A recursive solution needs a **base case** and a rule ensuring calls advance toward that condition.

### 2.1. Base Case

The base case describes the scenario that can be answered directly without making further calls. For example:

- The list has no remaining elements.
- A tree node has no children.
- The input value has reached its minimum threshold.
- The graph has no unvisited vertices left on the current branch.
- The search interval contains no remaining elements.

If the base case fails to cover termination cases, calls may continue until resources are exhausted.

### 2.2. The Measure Must Advance Toward Termination

In addition to a base case, a **progress measure** is needed to prove each child call moves closer to the stop point.

For example, when summing a list, the length of the remaining list decreases by one after each call. When halving a search interval, the interval size shrinks at each step.

```text
sum(list):
    if length(list) = 0:
        return 0
    otherwise:
        remaining = list without first element
        ensure length(remaining) < length(list)
        return first(list) + sum(remaining)
```

A call that merely changes parameters without moving state closer to the stop condition can still loop forever—for instance, calling back with the same input value without modifying state.

### 2.3. Recursion on Graphs Needs Visited-State Tracking

Tree structures are acyclic by definition, whereas general graphs can contain cycles. If traversing a graph recursively without recording visited vertices, the program can follow a cycle indefinitely.

```text
visit(node):
    if node is already in visited:
        return

    add node to visited
    for each neighbor of node:
        visit(neighbor)
```

The {T}visited{T} set helps prevent infinite loops caused by cycles, yet it does not by itself limit the depth of a very long path. A graph with millions of vertices arranged in a chain can still produce enormous recursion depth.

### 2.4. Termination Verification Checklist

- Does every branch have a path to a base case?
- Does every child call decrease a measurable quantity?
- Can inputs be empty, negative, malformed, or out of range?
- Are there cycles in the data structure?
- Is the visited set or processed state updated at the right moment?
- Can any branch accidentally call back with the exact same state?

## 3. Call Stack and Stack Frames

In many execution environments, function calls are managed using a **call stack**. Each call must save a portion of state so that when the child call finishes, the parent call can continue at the exact right position.

A unit of state for a single call is typically described as a **stack frame**. Depending on the ISA, ABI, compiler, and runtime, a frame may contain or reference:

- The return address after the called function completes.
- Parameters or references to parameters.
- Local variables that must survive across child calls.
- Registers that need preservation.
- Frame management and stack alignment information.
- Data supporting exception handling, debugging, or the runtime if required.

This is a conceptual model. Not every variable resides in the frame; compilers may keep them in registers, eliminate them, or optimize frames. Some runtimes store frames on the heap or use another call-management mechanism.

### 3.1. Frames Are Stacked

Suppose A calls B, and B calls C. While C is running, calls A and B are unfinished, so their necessary state must remain retained.

```mermaid
flowchart TB
    C["Frame C: current call"]
    B["Frame B: waiting for C to return"]
    A["Frame A: waiting for B to return"]
    C --> B
    B --> A
    A --> S["Older frames / starting point"]
```

The diagram depicts nested relationships, without asserting identical stack address growth directions across all architectures. When a call returns, its corresponding frame can be reclaimed or reused, and control returns to the calling frame.

### 3.2. Call and Return Sequence

```mermaid
sequenceDiagram
    participant A as Call A
    participant B as Call B
    participant C as Call C
    A->>B: call B
    B->>C: call C
    C-->>B: return result C
    B-->>A: return result B
    Note over A: A continues after the call to B
```

At the CPU level, call and return instructions follow the ISA and ABI. The runtime or compiler may perform additional work such as bounds checking, exception handling, saving state, or frame management.

### 3.3. Why Does Recursion Increase Stack Depth?

If each call creates its own frame and child calls have not returned yet, the frames coexist simultaneously. With recursion N levels deep, roughly N frames of the same chain may be waiting concurrently.

```text
process(4)
  process(3)
    process(2)
      process(1)
        process(0)  <- base case
      return
    return
  return
return
```

After the base case, frames unwind in reverse order of invocation. Therefore, recursion depth relates directly to the number of calls active simultaneously, not the total number of calls that occurred over the entire program.

## 4. Recursion Depth Is Not Total Number of Calls

Two concepts are frequently confused:

- **Recursion depth:** the maximum number of nested calls active simultaneously along a single branch.
- **Total calls:** the number of times the function is called across the entire processing run.

An algorithm can generate a huge number of sequential calls while maintaining shallow depth. Conversely, an algorithm with only a single call branch can have depth growing with input size.

| Algorithm pattern | Typical depth | Potential total calls |
| --- | --- | --- |
| Decrement n by one down to 0 | O(n) | O(n) |
| Halve an interval each step | O(log n) | O(log n) if following one branch |
| Balanced tree traversal via DFS | O(log n) by tree height | O(n) if visiting every node |
| Skewed tree resembling a chain | O(n) by tree height | O(n) |
| Naive two-branch recursion like Fibonacci | O(n) | Grows exponentially |
| Graph traversal with visited tracking | Depends on longest simple path | Typically O(V + E) with suitable representation and algorithm |

These complexities are typical descriptions, depending on implementation and input structure.

### 4.1. Two-Branch Recursion Tree

One call can spawn two child calls. Total calls can become huge even though depth only grows linearly with n.

```mermaid
flowchart TD
    A["f(n)"] --> B["f(n-1)"]
    A --> C["f(n-2)"]
    B --> D["f(n-2)"]
    B --> E["f(n-3)"]
    C --> F["f(n-3)"]
    C --> G["f(n-4)"]
```

In this tree, depth is the number of edges on the path from root to deepest leaf; total calls is the total number of nodes. These two metrics impact resources differently: total call count affects time, whereas concurrent nested calls affect the stack if each call needs a separate frame.

### 4.2. Depth Also Depends on Frame Size

Not all frames occupy the same space. A function with many large local variables, temporary data, or state needing preservation may require a larger frame than a small function.

A simple estimate:

```text
Stack usage ≈ active frames × average bytes per frame
```

This is only an estimate. In practice, there are also frames from callers, libraries, the runtime, exception handling, alignment, spill data, and other components. Compiler optimizations can significantly alter frame size.

## 5. What Is a Stack Overflow?

A **stack overflow** occurs when stack region usage exceeds the available limit or hits a guard region established by the system/runtime. In environments using a bounded machine stack, causes may include overly deep recursion, long call chains, oversized frames, or a combination of factors.

### 5.1. Common Causes

1. **Non-terminating recursion:** the base case does not exist or cannot be reached.
2. **Valid but deep recursion:** input depth exceeds the stack limit.
3. **Skewed data structures:** a tree expected to be balanced degenerates into a chain.
4. **Accidental mutual recursion:** functions call back and forth without making progress.
5. **Large frames:** each call retains large local data or temporary buffers.
6. **Small initial stack:** the thread or runtime is configured with a low stack limit.
7. **Many wrapper layers:** each call passes through numerous helper functions, multiplying frames.

One should not conclude every stack overflow is due to infinite recursion. An algorithm with a valid stop condition can still exceed limits given overly deep input.

### 5.2. Detection Mechanisms

Depending on the platform, the system may use guard pages, stack limit checks, hardware exceptions, or runtime-enforced checks. When an access goes past the allocated region, the program may receive a memory fault, stack overflow exception, or be terminated.

Error names and recoverability vary across runtimes. Some environments allow catching or reporting errors to a certain extent; in some situations the stack is so exhausted that running error handling itself is unsafe. Therefore, one should not rely on "catching stack overflow and continuing" as a general design strategy.

### 5.3. Diagram When Exceeding Limits

```mermaid
flowchart TD
    A["Begin call"] --> B["Create or expand frame state"]
    B --> C{"Stack space still available?"}
    C -->|Yes| D["Execute function"]
    D --> E{"Has child call?"}
    E -->|Yes| A
    E -->|No| F["Return and reclaim frame"]
    C -->|No| G["Stack limit / guard region touched"]
    G --> H["Runtime or system reports error"]
    H --> I["Process/thread terminates or handles per platform mechanism"]
```

The diagram describes a typical path. Some runtimes check before a frame is actually created; others use different mechanisms. Post-error behavior depends on platform and extent of stack exhaustion.

## 6. Mutual Recursion and Call Cycles

Recursion does not necessarily show up as a single function calling itself. A cycle can span multiple components.

Example:

```text
handle_request()
    -> validate_request()
        -> normalize_data()
            -> handle_request()
```

If state does not change toward termination, this cycle creates indirect recursion. The stack trace may show multiple repeating functions, making the root cause harder to spot if looking only at the top function in the chain.

### 6.1. Call Graph Analysis

A **call graph** is a graph describing which functions or components can call which others. A cycle in a call graph indicates the potential for cyclic calls, though it does not prove a bug by itself: the cycle may be governed by a valid termination condition.

One must combine the call graph with state and call conditions:

- Does input data or state change?
- Does a progress measure decrease?
- Is there an iteration limit or exit condition?
- Does the cycle occur on all paths or only specific cases?
- Can the cycle be converted into an explicit loop?

### 6.2. Recursion on Untrusted Nested Structures

External data can have extreme nesting depth: JSON, XML, expressions, syntax trees, directories, or nested messages. A recursive parser can hit a stack overflow on inputs crafted intentionally or accidentally too deep.

For untrusted data, consider:
- Limiting maximum nesting depth.
- Limiting total size and node count.
- Detecting cycles if structures allow circular references.
- Switching to an iterative algorithm with an explicit stack.
- Returning an input-limit-exceeded error rather than continuing to consume resources.

## 7. Tail Recursion and Tail-Call Optimization

A **tail call** is a call after which, once the child call returns, the current function has no remaining work besides forwarding the result to its caller. **Tail recursion** is the case where a tail call invokes the same function itself.

Example:

```text
sum_tail(items, accumulator):
    if items is empty:
        return accumulator
    else:
        return sum_tail(rest(items), accumulator + first(items))
```

The recursive call is the final operation on that branch. A runtime/compiler may optimize it into a control transfer without needing to keep a new frame per step, commonly known as **tail-call optimization (TCO)** or **tail-call elimination**.

### 7.1. Tail Recursion Does Not Automatically Mean Stack Does Not Grow

One must distinguish:

- **Tail-call structure:** the child call is semantically the final action.
- **TCO applied:** the compiler/runtime actually eliminates or reuses the frame.
- **Platform guarantee:** the specification or execution contract guarantees optimization in the corresponding case.

Not every language, compiler, build mode, or runtime guarantees TCO. A program that looks tail-recursive can still consume stack proportionally to depth. When stack bounds are required, rely on actual guarantees of the environment, not code appearance.

### 7.2. Converting Tail Calls to a Loop

Conceptually equivalent is updating state and looping:

```text
sum_iterative(items):
    accumulator = 0
    while items is not empty:
        accumulator = accumulator + first(items)
        items = rest(items)
    return accumulator
```

A loop does not create a new call frame per element. It still needs to store current variable state, yet the call stack typically does not grow with iteration count.

### 7.3. When Is Tail Recursion Useful?

- When the algorithm can be expressed via accumulating state.
- When the environment has guaranteed or verified TCO.
- When wanting to express a process recursively while keeping stack usage flat.
- When the data structure allows sequential progression.

If TCO is absent, converting to a loop can make resource consumption more predictable.

## 8. Ways to Avoid Stack Overflow

There is no single approach for every problem. Choose based on algorithm structure, data limits, and runtime contracts.

| Approach | Idea | Suitable when | Trade-offs |
| --- | --- | --- | --- |
| Convert to a loop | Replace repeated calls with state updated in a loop. | Problem has sequential progression or tail recursion. | Can lengthen code if control state is complex. |
| Explicit stack | Manage list of pending states manually on the heap or another structure. | Deep tree/graph traversal, DFS, parsers. | Must manage push/pop and processing order correctly. |
| Queue / BFS | Use a queue for level-by-level traversal. | Need breadth-first search or shortest paths in unweighted graphs. | Can consume high memory if the frontier is wide. |
| Chunking work | Cap depth or process incrementally. | Large data, batchable work. | Must store continuation state and handle chunk boundaries. |
| Memoization / dynamic programming | Cache computed subproblem results. | Many branches repeat identical states. | Cuts duplicate work but does not inherently reduce depth of a deep branch. |
| Depth limiting | Reject or halt when reaching a documented limit. | External data or untrusted nested structures. | Requires defining error reporting and proper thresholds. |
| Increasing stack limit | Allocate larger stack capacity if supported by platform. | Valid depth is known and usage is predictable. | Does not fix infinite recursion; can raise total memory footprint. |

### 8.1. Using an Explicit Stack for Tree Traversal

Instead of letting the runtime store recursive calls, the program manages pending nodes itself:

```text
visit_tree_iterative(root):
    if root does not exist:
        return

    stack = [root]
    while stack is not empty:
        node = pop(stack)
        process(node)
        for each child of node:
            push(stack, child)
```

This approach still uses memory to hold unprocessed state, yet most of it can reside on the heap or in an application-managed structure, enabling clearer bounds control and error reporting. It does not eliminate memory consumption; it merely moves where state is managed.

### 8.2. Traversing a Graph with an Explicit Stack

```text
depth_first_search(start):
    visited = set()
    stack = [start]

    while stack is not empty:
        node = pop(stack)
        if node in visited:
            continue

        add node to visited
        process(node)

        for each neighbor of node:
            if neighbor not in visited:
                push(stack, neighbor)
```

For large graphs, `visited` and `stack` structures still require resource limits. Some algorithms need to store the traversal state of each node as well, not only a pending list. One must ensure the iterative algorithm preserves the necessary ordering and semantics.

### 8.3. Memoization Does Not Solve Every Stack Overflow

Memoization avoids recomputing the same state, which can drastically reduce total calls and time. However, if a branch must still descend N steps before hitting a base case, call stack depth can remain O(N).

For example, caching computed Fibonacci states avoids an exponential call tree, yet a recursive memoized implementation can still create a linearly deep call chain. For very large N, consider iteration or other methods.

## 9. Managing Stack Limits in the Runtime

Stacks are typically allocated per thread or per execution unit managed by the runtime. Capacity and expansion behavior depend on the OS, thread-creation configuration, ABI, and runtime.

### 9.1. Per-Thread Stacks

In systems with native threads, each thread generally has its own stack. Thus, a program with many threads must account not only for the main thread's stack, but also the total memory budget dedicated to stacks.

For instance, if each thread is given a high stack limit and the process spawns many threads, total memory reserved for stacks can be substantial even if individual threads use little of their capacity. Runtimes may use smaller stacks, on-demand growing stacks, or separate coroutine mechanisms.

### 9.2. Stack Guards and Limits

The operating system or runtime may set up guard regions to detect out-of-bounds accesses. Some systems allocate stacks in virtual address space and commit physical pages only as used. However, one should not assume stacks can expand infinitely or always grow automatically.

One must know:
- Where is the stack limit configured and by whom?
- Do individual threads have separate configurations?
- Does the runtime have guard pages or depth checks?
- When the limit is exceeded, at which layer is the error reported?
- Does the error handler have enough stack to execute?
- Does the total number of threads and stacks fit within the memory budget?

### 9.3. Application-Level Depth Limits

For nested data, a parser or processor can enforce a maximum depth limit. Upon exceeding the limit, it returns a comprehensible error rather than recursing until the runtime runs out of stack.

Contract example:

```text
max_nesting_depth = 256

parse(node, depth):
    if depth > max_nesting_depth:
        return error "input nesting too deep"
    ...
```

The number 256 is merely an example. Practical limits must be based on frame size, stack budget, valid data shapes, and desired safety margins. If multiple threads or wrapper layers are involved, budget stack space for the callers outside the parser as well.

## 10. Performance and Predictability

Recursion is not automatically slower than loops, nor are loops always faster than recursion. Costs depend on compiler, runtime, optimizations, frame size, cache, algorithm, and data.

### 10.1. Call Overhead

Each call may need to save/restore state, set up a frame, pass parameters, and transfer control. Compilers can inline, optimize, or eliminate parts of that cost. Some runtimes use managed frames.

Therefore, one should not judge machine operation count or execution time directly from the number of calls written in source code.

### 10.2. Recursion Can Clarify Algorithms

For trees, hierarchical structures, or divide-and-conquer, recursion can mirror data structure directly and reduce manual state-management bugs. In exchange, one must evaluate maximum depth and stack resources.

### 10.3. Loops Can Make Resources Easier to Control

Loops typically maintain a stable frame count determined by enclosing functions, not growing with iteration count. If the state to save is complex, the program still must store it in variables or data structures; however, limits, observability, and state handling can be cleaner.

## 11. Analyzing an Example: Traversing a Nested Structure

Suppose a system receives a tree representing nested directories or documents. Each node can contain multiple children. We want to count the total number of nodes.

### 11.1. Recursive Approach

```text
count_nodes(node):
    if node does not exist:
        return 0

    total = 1
    for each child in node.children:
        total = total + count_nodes(child)

    return total
```

This is concise. Stack depth depends on tree height. For a balanced tree, height grows logarithmically with node count; for a tree skewed into a chain, height grows linearly with node count.

### 11.2. Iterative Approach with an Explicit Stack

```text
count_nodes_iterative(root):
    if root does not exist:
        return 0

    pending = [root]
    total = 0

    while pending is not empty:
        node = pop(pending)
        total = total + 1
        for each child in node.children:
            push(pending, child)

    return total
```

Both approaches can visit every node once, yet use resources differently:
- Recursion uses the runtime's call stack for deep paths.
- The iterative approach uses a `pending` structure managed by the program.
- If the tree is very wide, `pending` can grow large; if the tree is very deep, the call stack can grow large.
- A `visited` set is required if the actual structure is a graph with cycles or multiple paths to the same node.

### 11.3. Comparison by Input Shape

| Structure | Potential recursion depth | Prominent risk |
| --- | --- | --- |
| Balanced tree | Usually lower, roughly tree height. | Large node count yet moderate depth. |
| Skewed tree | Can approach node count. | Stack grows linearly. |
| Very wide, shallow tree | Low depth. | Pending/queue structure or total memory may grow large. |
| Graph with cycles | May not terminate without visited tracking. | Recursion loops over cycles; unbounded depth growth. |
| Externally supplied nested data | Depends on input depth. | Senders can craft abnormally deep structures. |

## 12. Testing and Observing Depth

Tests using only small inputs rarely uncover depth problems. One must test edge cases and adversarial data shapes.

### 12.1. Important Test Cases

| Test case | Objective |
| --- | --- |
| Empty or single-node input | Verify base case. |
| Progressively increasing depth | Find slowdown or failure thresholds. |
| Balanced structure | Measure behavior at low height. |
| Chain-skewed structure | Test maximum depth. |
| Structure with cycles | Verify visited tracking or cycle detection. |
| Malformed input or missing children | Verify error branches and progress. |
| Concurrent multi-threaded execution | Evaluate per-thread stacks and total memory budget. |
| Task cancellation mid-recursion | Verify cleanup and resource state per runtime. |

### 12.2. Runtime Observations

One can monitor:
- Maximum observed depth.
- Input size and structural shape.
- Total number of calls.
- Execution time and repeated state frequency.
- Stack usage if the platform provides reliable metrics.
- Stack traces when errors occur.
- Thread ID or task ID to identify which stack was affected.

Not every runtime offers accurate depth counters or stack metrics. One can add counters in the application or profiling tools, accounting for observation overhead and avoiding logging sensitive data.

### 12.3. Setting Limits Responsibly

A sound limit should:
1. Be based on valid data structures for the problem.
2. Leave a safety margin relative to the environment's stack budget.
3. Be checked before recursing deeper.
4. Report actionable input or state errors.
5. Be tested under deployment configurations, not only development machines.
6. Be revisited when changing compilers, runtimes, architectures, or thread counts.

## 13. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Recursion always causes stack overflow." | Recursion is useful when depth is controlled and resources are sufficient. |
| "Having a base case guarantees termination." | Every branch must have a path progressing toward the base case; state may fail to advance. |
| "Recursion depth equals total number of calls." | Depth is the maximum simultaneously nested calls; total calls can be vastly larger. |
| "Memoization eliminates stack overflow risk." | Memoization cuts repeated computation but does not inherently reduce branch depth. |
| "Tail recursion never uses stack." | Only when the compiler/runtime actually performs or guarantees tail-call optimization. |
| "Increasing the stack limit solves infinite recursion." | It only increases the budget; a non-terminating chain will still exhaust resources. |
| "Only the main thread has a stack." | Native threads typically have separate stacks; many threads jointly consume the memory budget. |
| "Switching to an explicit stack uses zero memory." | State still must be stored; it merely shifts management, typically from call stack to data structures. |
| "Trees are always safe to traverse recursively." | Skewed trees can be very deep; real data structures can also hold cycles or shared references. |
| "Stack overflow can always be caught and recovered." | Error reporting and recovery depend on runtime; an exhausted stack can make error handling unsafe. |

## 14. Self-Check Exercises

### Exercise 1. Termination Condition

A function accepts an integer n and calls itself with n unchanged. The function has a base case when n equals 0.

- For non-zero input n, what happens?
- Which measure needs changing so calls advance toward the base case?

**Hint:** The parameter does not change so the base case is never reached. State must be decremented or transformed under a rule guaranteeing progress.

### Exercise 2. Depth and Total Calls

An algorithm traverses a binary tree with N nodes.

- If the tree is balanced, how does maximum depth tend to behave?
- If the tree is skewed into a chain, how large can depth get?
- What is the total number of nodes visited in both cases during a full traversal?

**Hint:** Balanced tree height is typically O(log N), skewed tree can be O(N); if visiting each node once, total operations are O(N).

### Exercise 3. Tail Recursion

A function calls itself and then adds 1 to the result after the call returns.

- Is that call a tail call?
- If moving the addition into an accumulator, how can the structure change?
- Why must one still check the runtime's TCO support?

**Hint:** An addition remains after the call, so it is not a tail call. Passing an accumulator makes the call the final operation; however, the stack only stays flat if the environment optimizes or guarantees TCO.

### Exercise 4. Graph Traversal

A graph contains a cycle A → B → C → A. Function `visit` recursively calls every neighbor.

- Why can it loop infinitely?
- At what moment should `visited` be updated?
- Does `visited` eliminate all stack risks?

**Hint:** Mark the node as visited before descending into neighbors to prevent returning to nodes already being processed. Very long paths can still create high depth.

### Exercise 5. Converting to a Loop

A recursive algorithm walks a list one element at a time. Write an iterative version producing the same result and compare how state is stored.

**Hint:** Use a variable indicating the current position or remaining list along with an accumulator. Loops generally use a fixed number of frames instead of creating a frame per element.

### Exercise 6. Bounding External Data

A service receives nested documents. Valid documents may be 100 levels deep, yet an incoming payload is 100,000 levels deep.

- Which runtime risks may arise?
- Should limits apply to depth, size, or both?
- Upon exceeding limits, how should the service surface the result?

**Hint:** It could overflow the stack, burn CPU/memory, or suffer denial-of-service exploitation. Limit both depth and total size/node count appropriately, returning a limit-exceeded input error per contract.

## Key Takeaways

- Recursion is a way to organize a call chain; **the base case and state progress** determine whether it terminates.
- The call stack keeps state for pending calls; stack frames may contain return addresses, parameters, local data, and preserved state.
- **Call depth** determines how many frames can exist simultaneously; total calls primarily reflect work volume and time.
- Stack overflow can come from infinite recursion, overly deep data, skewed structures, large frames, or small stack budgets.
- Tail recursion only saves stack if the compiler/runtime actually performs or guarantees tail-call optimization.
- Loops, explicit stacks, queues, depth limits, and chunking work are alternatives or risk-control strategies.
- Memoization reduces duplicate computation but does not automatically eliminate the depth of a recursive branch.
- When handling untrusted data, bound depth and size, test adversarial structures, and return actionable errors.
- These principles apply to **programs and software runtimes in general**, not tied to a single programming language.
