# StackOverflowError and Stack Depth Limits

StackOverflowError occurs when a thread needs an additional stack frame but no longer has sufficient stack space under runtime limits. The most common case is recursion without a proper base case, though the error can also come from indirect call chains, repeated callbacks, overly deep nested data structures, or a tree/graph traversal algorithm that uses the call stack unsuitably for the input depth.

When investigating the error, you must understand that the stack is a per-thread resource, each method call can create another frame, and the maximum depth is not a fixed number for all methods. Frame size depends on bytecode, local variables, operand stack, interpreter/JIT, and the JVM implementation. Increasing stack size with -Xss can shift the threshold at which the error occurs, but it usually only delays the symptom if the root cause is unbounded recursion or uncontrolled input depth.

This lesson belongs to the **JVM Errors and Incidents** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

After this lesson, you will be able to:

- Explain the role of the thread stack and stack frames in method calls.
- Distinguish StackOverflowError from OutOfMemoryError and native thread creation failures.
- Identify direct recursion, indirect recursion, and callback-driven recursion.
- Read stack traces to locate call cycles and a meaningful starting point.
- Understand the limits of -Xss and its impact on platform thread counts and native memory.
- Distinguish a platform thread stack from the stack chunk mechanism of virtual threads.
- Use thread dumps, JFR, controlled logging, and tests to reproduce the incident.
- Convert deep recursion to iteration/explicit stack when appropriate.
- Set depth limits, detect cycles, and control untrusted input.
- Write a production remediation plan and verify the fix.

## 1. What Is a Thread Stack?

Each Java thread has its own stack region to store the execution state of method invocations. When a method is called, the runtime creates a stack frame; when the method returns or throws an exception, the frame is popped off the stack following control flow.

A frame can contain:

- Local variables and method parameters.
- Operand stack for bytecode execution.
- Information for return, exception handling, and linking to the caller frame.
- Internal data required by the interpreter/JIT depending on implementation.

The stack is not the heap. Objects are typically allocated on the heap or another managed region, while references to objects can reside in local variables or the operand stack of a frame.

### Nested Call Model

~~~text
Thread T
  |
  +-- main()
       |
       +-- handleRequest()
            |
            +-- parseDocument()
                 |
                 +-- visitNode()
                      |
                      +-- visitNode()
                           |
                           +-- visitNode()
                                |
                                +-- ...
~~~

Each incomplete call still needs state to return to the caller. If calls continue nesting deeper, stack usage increases.

### Stack Is a Per-Thread Resource

Two threads have separate stacks. A StackOverflowError on one thread does not mean all threads have run out of stack. However, if many threads execute the same deep recursive path simultaneously, multiple requests can fail at the same time.

## 2. How Are Stack Frames Created and Reclaimed?

When method A calls method B, the runtime must preserve enough state to resume A after B completes. B gets a new frame placed above A's frame in the stack model.

Example:

~~~java
static int calculate(int value) {
    int next = value + 1;
    return transform(next);
}

static int transform(int value) {
    return value * 2;
}
~~~

When calculate calls transform, transform's frame is created. When transform returns, that frame is reclaimed and calculate continues processing the result.

### Frame Size Is Not Fixed

A method with many local variables, a large operand stack, or different compilation may have a different frame footprint than a simple method. Interpreter frames and compiled frames are not necessarily identical either.

Therefore, you cannot divide stack size by a fixed frame size to deduce an exact recursion depth. You can only measure empirically in the same environment and use the result as an observed threshold, not a portable guarantee.

### Inlining and JIT

The JIT can inline methods and change how physical frames are represented. Logical stack traces can still show inlined methods using debug/runtime information, but physical layout and overflow thresholds can differ between interpreted and compiled code.

## 3. What Is StackOverflowError?

StackOverflowError is an Error in the VirtualMachineError group in Java. The JVM throws it when a thread needs additional stack space but cannot expand the stack within runtime limits.

Simple example:

~~~java
public class OverflowDemo {
    static void recurse() {
        recurse();
    }

    public static void main(String[] args) {
        recurse();
    }
}
~~~

Method recurse calls itself with no stopping condition. Each invocation creates additional call state. Eventually the thread can no longer push another frame and StackOverflowError is thrown.

### Why Doesn't Every Recursion Fail?

Recursion with a base case and bounded depth can be completely valid. Examples include computing factorial for small inputs or traversing a tree with bounded depth. Risk depends on maximum depth, frame size, stack budget, and input.

### StackOverflowError Is Not Heap Exhaustion

StackOverflowError relates to a thread's stack. OutOfMemoryError can relate to heap, metaspace, direct/native memory, or thread creation capability. A process can have plenty of free heap while a single thread runs out of stack.

## 4. Direct Recursion and Indirect Recursion

### Direct Recursion

A method calls itself:

~~~java
static long sum(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sum(n - 1);
}
~~~

This is recursion with a base case. Depth is roughly proportional to n; for very large inputs, it can exceed the stack limit.

### Indirect Recursion

Multiple methods form a cycle:

~~~java
static void parseA(Node node) {
    parseB(node);
}

static void parseB(Node node) {
    parseC(node);
}

static void parseC(Node node) {
    parseA(node);
}
~~~

The stack trace can repeat a group of methods instead of a single method.

### Recursion via Callbacks or Frameworks

Recursion may not be obvious in source code:

- A listener emits an event and another listener re-emits the original event.
- An observer updates a model, and the model triggers the observer.
- A proxy/interceptor invokes the same operation again.
- A serializer calls a getter that triggers the serializer again.
- equals/hashCode/toString traverses an object graph with a cycle.
- UI or reactive callbacks synchronously emit repeated events.

In these cases, read the stack trace and understand the call path through the framework, proxy, or callback.

## 5. Base Cases and Recursion Progress

A safe recursive algorithm requires two properties:

1. A base case that determines when to stop.
2. Each recursive step makes progress toward the base case via a decreasing quantity or a marked state.

Example:

~~~java
static int factorial(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

The base case is n <= 1; each call decrements n by one.

### Incorrect Base Cases

Common mistakes:

- Unreachable stopping condition.
- Wrong sign or boundary condition.
- Failing to update the state variable.
- Recursive call reusing the old input.
- Stopping condition applying to only one branch.
- Null/cycles in data causing the algorithm to revisit a previous node.

### Boundary Inputs

If n can be very large, a correct base case still does not guarantee sufficient stack depth. Analyze complexity and choose an algorithm suited to the input bounds.

## 6. Tree and Graph Traversal: Recursion or Cycles?

Tree traversal is often written recursively because each node has children and the structure is naturally nested. However, real-world trees can be very deep, such as a linked list represented as a skewed tree or user-supplied nested data.

Graphs can also contain cycles. Without marking visited nodes, recursive DFS can revisit an earlier node infinitely.

~~~java
void visit(Node node, Set<Node> visited) {
    if (node == null || !visited.add(node)) {
        return;
    }

    for (Node child : node.children()) {
        visit(child, visited);
    }
}
~~~

### Two Different Safeguards

- Cycle detection prevents revisiting nodes in a graph.
- Depth limits prevent overly deep structures from consuming too much stack.

Having a visited set does not mean recursion depth is always safe; an acyclic graph with a very long path can still cause StackOverflowError.

## 7. Sources of Recursion Beyond Obvious Algorithms

Some failures arise from seemingly simple code.

### Recursive toString

Two objects referencing each other where each object's toString prints the other can create a cycle.

### equals and hashCode

An object graph with circular references can cause equals/hashCode implementations to call each other indefinitely if identity/cycle handling is absent.

### Getters and Setters

A getter calling another getter in a cycle, or a setter updating a property whose listener calls the setter again.

### Serialization and Mapping

Mappers, serializers, or ORM callbacks can traverse bidirectional relationships. Frameworks may support identity references or cycle handling; if misconfigured, the call graph can loop.

### Logging

Logging an object via string interpolation can invoke toString and trigger recursion. During investigation, avoid logging an entire object graph if its structure is unknown.

## 8. Reading a StackOverflowError Stack Trace

The stack trace typically contains the exception type and the sequence of frames at the time of failure. For direct recursion, many lines of the same method often repeat.

Illustrative example:

~~~text
Exception in thread "http-nio-8080-exec-7" java.lang.StackOverflowError
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    at com.example.tree.Node.depth(Node.java:42)
    ...
~~~

### How to Read It

1. Identify the thread that threw the error.
2. Find the first frame belonging to application code.
3. Observe the repeating sequence of methods.
4. Identify line numbers and the recursive call branch.
5. Inspect the input/state leading to the first call.
6. Check the base case and progress condition.
7. Check whether the data has a cycle or abnormal depth.

### Truncated Stack Traces

The runtime or logging pipeline may limit stack trace length. You might see only part of the frames. Depending on HotSpot/JDK, options like MaxJavaStackTraceDepth can affect how many frames are recorded. Check actual configuration and avoid assuming traces are always complete.

### The First Frame Is Not Necessarily Root Cause

The top frame is typically where execution was when the stack ran out. The root cause may lie in input, callbacks, or an earlier method that initiated the recursion chain. Analyze the call cycle and triggering data rather than only patching the last line in the trace.

## 9. Distinguishing StackOverflowError from Other Resource Errors

| Symptom | Related resource/condition | Indicators |
|---|---|---|
| StackOverflowError | A single thread's stack | Stack trace with recursion/large depth |
| OutOfMemoryError: Java heap space | Java heap | Allocation failure, heap pressure |
| OutOfMemoryError: Metaspace | Class metadata | Class metadata budget exhausted |
| OutOfMemoryError: unable to create native thread | OS/native thread resources or process limits | Cannot create a new thread |
| Direct buffer memory | Direct/off-heap buffer budget | DirectByteBuffer allocation failed |
| Native stack exhaustion | Native stack/process runtime | May cause fatal error or process crash depending on scenario |

### Why Distinction Matters

Increasing heap does not fix StackOverflowError. Increasing -Xss does not fix a heap leak. Reducing thread count can help native thread creation errors but does not solve infinite recursion on a single thread.

### Verify the Exact Error Type

Read the exception type, message, thread name, stack trace, JVM logs, and OS/container limits before changing flags.

## 10. What Does -Xss Control?

In HotSpot, -Xss sets the stack size for platform threads. Common syntax:

~~~bash
java -Xss1m -jar application.jar
~~~

The default value depends on platform, JDK build, and configuration. There is no single default number across all environments.

### Impact of Increasing -Xss

- A thread can use a larger stack before hitting the limit.
- Some bounded, valid recursion depths may succeed.
- Stack reservation/native memory budget per platform thread can increase.
- With many platform threads, total virtual address space or native resource requirements can grow significantly.

### Impact of Decreasing -Xss

- Reduces stack budget per platform thread.
- May allow creating more threads in some environments.
- StackOverflowError can occur at a shallower depth.
- Code/libraries with deep call chains may fail earlier.

### No Universal Depth Formula

You cannot say -Xss1m always allows a fixed number of method calls. Frame size varies and changes by runtime, method, JIT, and platform. Benchmark/reproduce on the exact JDK and workload.

## 11. Reserved Stack and Committed Memory

Stack size is typically understood as a budget/limit for the stack, but how the OS and JVM reserve/commit memory depends on the platform.

With many platform threads, do not simply multiply thread count by -Xss and claim RSS equals that result. Stack space may be reserved in virtual address space and only partially committed; guard pages and OS accounting also affect numbers.

### Metrics to Cross-Check

- Thread count in the JVM.
- OS process thread count.
- Process RSS/PSS.
- Virtual memory mappings.
- Container memory current/limit.
- JVM native memory tracking if enabled.
- Stack size flags and platform defaults.

### NMT Is Not All Native Memory

Native Memory Tracking helps observe certain HotSpot categories, but it does not cover every third-party native allocation or every OS mapping detail. Use it alongside OS tools.

## 12. Estimating Stack Impact with Many Threads

Suppose a service runs 300 platform threads and configures a 1 MiB stack size. The 300 MiB figure is only a nominal budget multiplication, not an exact RSS prediction.

When evaluating, account for:

- Peak thread count.
- Actual stack size per thread type.
- Other native memory such as metaspace, code cache, direct buffers, and JNI.
- Max heap and live set.
- Container memory limit and headroom.
- Extra threads created by agents/libraries.
- Thread lifecycle and pool sizing.

### Why Can Increasing Xss Cause Issues?

If every request creates a new thread, increasing stack size scales the resource budget with thread count. Even with a fixed thread pool, many threads can still enlarge memory reservation and reduce headroom.

### Bounding Thread Pools

Bounded thread pools and bounded queues help control thread counts and queued tasks. However, thread pool sizing must reflect workload and dependency capacity, not just stack budget.

## 13. Platform Threads and Virtual Threads

Platform threads typically map to OS threads and have dedicated native stacks managed by the JVM/OS. Virtual threads are JVM-managed threads that mount onto platform/carrier threads while running and can unmount at many suitable blocking points.

### Virtual Thread Stacks

Virtual threads use heap-managed continuation/stack chunk representations in modern Loom implementations rather than reserving a full native stack per virtual thread. Stack chunks can grow/shrink as needed and are managed by the JVM.

### Does That Eliminate StackOverflowError?

No. Virtual threads do not require a large fixed native stack per virtual thread, but deep recursion still has runtime limits and can lead to StackOverflowError. Heap-backed stack chunks also consume heap when needed.

### -Xss with Virtual Threads

Do not apply per-platform-thread stack calculations directly to virtual threads. -Xss primarily relates to platform thread stacks; virtual thread stack behavior depends on the implementation/JDK. Check documentation for your exact JDK and test with real workloads.

### Choosing a Thread Model

Virtual threads are useful for workloads with many blocking operations, but they do not make CPU-bound code run faster and do not remove recursion limits. You still need to bound concurrency to dependencies and control input depth.

## 14. Tail Recursion and Java Optimization Expectations

Tail recursion occurs when the recursive call is the final action of a method. Some languages/compilers have tail-call optimization, allowing frame reuse.

Java does not guarantee tail-call elimination as a language semantic. Do not rely on assuming the JIT will turn every tail recursion into a loop.

Example:

~~~java
static long sum(long n, long acc) {
    if (n == 0) {
        return acc;
    }
    return sum(n - 1, acc + n);
}
~~~

Even though the recursive call is in tail position, do not assume stack usage stays constant. If you need to handle very large n, write an explicit loop:

~~~java
static long sumIterative(long n) {
    long result = 0;
    for (long i = n; i > 0; i--) {
        result += i;
    }
    return result;
}
~~~
## 15. Converting Recursion to Iteration

For algorithms that can be modeled with state, iteration usually avoids consuming call stack proportionally to data depth.

### Depth-First Tree Traversal Example

Recursive version:

~~~java
void visit(Node node) {
    if (node == null) {
        return;
    }
    process(node);
    for (Node child : node.children()) {
        visit(child);
    }
}
~~~

Explicit stack version:

~~~java
void visitIterative(Node root) {
    if (root == null) {
        return;
    }

    Deque<Node> pending = new ArrayDeque<>();
    pending.push(root);

    while (!pending.isEmpty()) {
        Node current = pending.pop();
        process(current);

        List<Node> children = current.children();
        for (int i = children.size() - 1; i >= 0; i--) {
            pending.push(children.get(i));
        }
    }
}
~~~

Pushing children in reverse order can preserve the same traversal order as recursive DFS, depending on children structure and algorithm semantics.

### Trade-offs

An explicit stack moves state from the call stack to heap objects/collections. It allows controlling depth and processing deeper data, but still requires bounding node count, memory budget, and cycle detection.

## 16. Setting Depth Limits for Untrusted Input

If a service accepts JSON/XML, expressions, queries, templates, archives, or tree structures from users, depth can intentionally or accidentally become very large.

### Defensive Parsing

- Set a maximum nesting depth.
- Limit payload size and node count.
- Limit element counts in collections.
- Limit recursion/expansion in parsers.
- Reject inputs exceeding thresholds with a clear business error.
- Set appropriate timeouts and resource budgets.
- Do not use StackOverflowError as an input validation mechanism.

### Validate Before Deep Processing

If the format allows, check depth inside the parser or use a parser with configurable limits. For tree/graph data, iterative traversal can measure depth before processing.

### Avoid Arbitrary Limits

Choose max depth based on data contracts and resource capacity. Document the threshold, track rejection count metrics, and report the reason so clients can fix inputs.

## 17. Handling Cycles in Object Graphs

An object graph can contain cycles even when the business structure is described as a tree.

Example:

~~~text
A -> B -> C
     ^    |
     |____|
~~~

If recursive traversal lacks a visited set, nodes B/C can be visited infinitely.

### Identity-Based Visited Set

When the goal is to avoid revisiting the same object instance, use identity semantics instead of equals/hashCode, which may themselves recurse or treat two distinct objects as equal.

~~~java
Set<Node> visited =
    Collections.newSetFromMap(new IdentityHashMap<>());

void visit(Node node) {
    if (node == null || !visited.add(node)) {
        return;
    }

    process(node);
    for (Node child : node.children()) {
        visit(child);
    }
}
~~~

### Cycle Detection Does Not Replace Depth Limits

A long acyclic path can still cause stack overflow. Combine a visited set with an explicit stack or maximum depth when data can be large.

## 18. StackOverflowError in Thread Pools

A request handler running on a worker thread can encounter StackOverflowError. Understand where the error is handled.

### Uncaught Exceptions

If the Error is uncaught, the thread may terminate after the exception escapes. The executor may create a replacement worker depending on implementation and pool state.

### Catching Error to Continue Is Risky

The stack is already exhausted or near its limit. A handler attempting to log complex objects, build additional stack traces, or run recursive cleanup may fail again. Do not catch Throwable/VirtualMachineError as a general recovery strategy.

### Handling at the Request Boundary

You can record the error type and correlation ID with an appropriate handler, while avoiding continuing the failed operation. Consider failing the request, checking worker health, and letting the executor/container manage lifecycle as designed.

### Prevent One Input from Taking Down the Entire Service

Depth/payload limits, early validation, rate limiting, and isolation help keep one bad request from spreading.

## 19. Diagnosing with Stack Traces and Thread Dumps

StackOverflowError typically carries a stack trace attached to the thread where the error occurred. If the process is still running, thread dumps help inspect other threads and system state around the incident.

### Taking a Thread Dump

~~~bash
jcmd <pid> Thread.print
~~~

Or use an equivalent JDK tool. Syntax and permissions depend on the environment.

### Are Multiple Snapshots Needed?

If the error happens quickly and the thread terminates, a post-incident thread dump may no longer show that thread. In that case, rely on application error logs, exception telemetry, or a previously enabled JFR recording.

Multiple thread dumps spaced apart are useful when suspecting ongoing recursion, deadlocks, or stuck thread pools. However, StackOverflowError may terminate the thread before the next snapshot.

### Reading a Thread Dump

- Identify thread name and ID.
- Look for repeating stack frames or deep call chains.
- Distinguish RUNNABLE, BLOCKED, WAITING, and TIMED_WAITING.
- Check whether other workers share the same call path.
- Correlate executor queues and request correlation IDs.

## 20. Using JFR to Find Call Paths and Trigger Conditions

Java Flight Recorder can provide execution samples, allocations, thread activity, lock events, and exception events depending on JDK and recording settings.

### Questions JFR Can Help Answer

- Which methods consumed significant CPU before the incident?
- Is there a repeating call path in execution samples?
- Do allocations grow as input depth increases?
- Which threads are parked/blocked on dependencies?
- Are exception events configured to be captured by the recording?
- Did workload or thread activity change near the time of failure?

### Limitations

Execution sampling does not record every method invocation. A brief recursion or fast-dying thread may not appear in samples. Exception events also depend on JDK/settings and have overhead. The direct StackOverflowError stack trace is usually stronger evidence for identifying a method cycle.

### Correlating Timelines

Align timestamps across application logs, JFR, GC logs, thread dumps, and request traces. Record process uptime, deployment revision, and request IDs to link data.

## 21. Safe Logging and Instrumentation

Instrumentation can help locate recursion, but it can also deepen the stack or create new recursion.

### Avoid Logging Whole Objects

Calling toString can trigger recursion inside an object graph. Log IDs, types, depth, sizes, and correlation IDs instead of the full graph.

### Avoid Logging on Every Recursive Call

Synchronous logging in every frame increases CPU and I/O, alters timing, and can create heavy allocations. If needed, log depth only via sampling or at specific thresholds.

### Controlled Depth Instrumentation

You can pass an explicit depth counter:

~~~java
void visit(Node node, int depth) {
    if (depth > MAX_DEPTH) {
        throw new IllegalArgumentException("maximum nesting exceeded");
    }
    // Process node and children with depth + 1.
}
~~~

This is illustrative; if data can have cycles, a separate visited set is required. Do not use StackOverflowError as a normal signal for max depth.

## 22. Controlled Reproduction

Reproduction helps determine whether the error depends on input, stack size, JIT, or runtime environment.

### Testing Input Depth

Generate trees/JSON with increasing depth and find the threshold on the exact target JDK/container. Record seed, input size, and depth.

### Testing Recursion Cycles

Create object graphs with cycles to verify visited sets or cycle policies.

### Testing Concurrency

Run multiple deep requests concurrently to observe worker behavior, error rate, thread pool, and memory. Do not run extreme stress tests on production.

### Comparing Stack Sizes

You can test several -Xss values in an isolated environment to understand sensitivity. Do not treat one machine's threshold as a portable limit.

### JIT and Interpreter

If differing behavior between interpreted and compiled code is suspected, compare in a controlled manner on the exact JDK and flags. This is specialized investigation; do not disable JIT in production just to avoid errors.

## 23. Investigation Example: Recursion Without a Base Case

An endpoint processing an expression tree intermittently returns 500 with StackOverflowError.

### Evidence

- Stack trace repeats Node.evaluate at the same line.
- Input contains an unusually deeply nested expression.
- Heap and GC show no significant pressure.
- Only requests containing a specific structure trigger the error.

### Hypothesis

The branch handling unary expressions calls evaluate on the same node instead of its child, making no progress.

### Fix

- Verify node identity and child references.
- Add a clear base case and guaranteed progress.
- Validate depth before evaluating.
- Add tests for deep and malformed inputs.
- Emit a metric for requests rejected due to depth limits.

### Verification

Run regression tests, fuzz depth/shape, load-test the endpoint, and confirm error rate/p99 do not regress. Monitor StackOverflowError counts after rollout.

## 24. Investigation Example: Valid but Overly Deep Tree

A service imports hierarchical data. A tree has 30,000 valid levels per the source format, but recursive traversal causes StackOverflowError.

### Why Increasing -Xss Is Not the First Choice

- Depth may grow further in the future.
- Frame size and thresholds are implementation-dependent.
- Increasing stack for every platform thread enlarges resource budgets.
- Multiple import jobs may run concurrently.

### Fix

- Use iterative DFS/BFS with an explicit deque.
- Limit node count and total input bytes.
- Track maximum observed depth.
- Support cancellation/timeout for large jobs.
- Test traversal order and correctness.
- Measure heap allocation of the explicit stack.

### Trade-offs

An explicit stack uses heap memory to hold pending nodes. It shifts resources from call stack to heap and gives explicit control, though input budgets and limits are still required.

## 25. Investigation Example: Callback Loop via Observer

A state update causes an observer to call the setter again, which emits a new event and runs the observer again.

### Evidence

Alternating stack trace:

~~~text
Model.setState
  Observer.onChange
    Controller.refresh
      Model.setState
        Observer.onChange
          Controller.refresh
            ...
~~~

### Fix

- Separate command/update from notification.
- Do not emit events when the value has not changed.
- Tag event origin or use a clearly scoped reentrancy guard.
- Use an asynchronous queue/event loop if semantics allow.
- Add tests for callback chains and reentrancy.

Do not merely increase stack size, because an unbounded callback cycle will still continue.

## 26. Should You Increase -Xss to Handle an Incident?

Increasing -Xss is only justified when you have proven the recursion is finite, valid, requires high depth, and the current stack budget is insufficient.

### Before Increasing

- Identify the call path and maximum depth.
- Verify base cases/cycles.
- Identify the thread model and platform thread count.
- Measure native memory/RSS/cgroup headroom.
- Test on the exact JDK, OS, and container limits.
- Check concurrency and peak thread counts.
- Prepare rollback and monitor for OOME/native thread failures.

### When Not to Increase

- Infinite recursion or lack of progress.
- Unbounded or attacker-controlled input.
- Unhandled cycles.
- High thread count or native memory near limits.
- Root cause is still unknown.

### Choosing a Solution

If recursion is valid yet deep, consider iterative algorithms, explicit stacks, depth budgets, or bounded parsers. Only increase -Xss after calculating resource impact and verifying.

## 27. Anti-Patterns When Handling StackOverflowError

| Anti-pattern | Why it is dangerous | Proper approach |
|---|---|---|
| Increasing -Xss immediately | Masks recursion bugs, inflates native budget | Find the call cycle and depth |
| Catching StackOverflowError and continuing | Stack may still be exhausted; cleanup can fail again | Abort the operation and handle at boundary |
| Increasing heap only | Does not address thread stack | Distinguish memory regions |
| Assuming tail recursion is optimized | Java does not guarantee tail-call elimination | Write loops/explicit stacks |
| Adding only a visited set | Does not handle deep acyclic paths | Combine with depth limits/iteration |
| Logging entire object graphs | toString can recurse further | Log ID/type/depth |
| Reusing an Xss threshold from another machine | Stacks/frames/platforms differ | Measure in the target environment |
| Testing only shallow inputs | Misses depth/cycle bugs | Boundary, fuzz, and property tests |
| Ignoring virtual thread differences | Misapplies native stack model | Check JDK/thread model |
| Assuming a post-incident thread dump always shows the fault | The thread may already have terminated | Capture exceptions/JFR/logs beforehand |

## 28. Investigation and Prevention Checklist

### When an Incident Occurs

- [ ] Record exception type, message, timestamp, and thread name.
- [ ] Save the full stack trace if available.
- [ ] Record request/correlation ID and input shape.
- [ ] Identify JDK, OS, container, and JVM flags.
- [ ] Check thread model and thread count.
- [ ] Cross-check heap, RSS, native memory, and container limits.
- [ ] Collect JFR/GC/thread evidence if recordings are available.
- [ ] Do not trigger forced GC or arbitrarily increase Xss.

### When Finding Root Cause

- [ ] Identify repeating methods/call cycles.
- [ ] Check base cases and recursion progress.
- [ ] Check graph cycles and object identity.
- [ ] Determine input depth and payload size.
- [ ] Check callbacks, observers, proxies, and toString/equals/hashCode.
- [ ] Distinguish StackOverflowError from other memory/thread errors.

### When Fixing and Deploying

- [ ] Choose iteration/explicit stack when needed.
- [ ] Set maximum depth/node/payload limits.
- [ ] Add appropriate cycle detection.
- [ ] Add regression, boundary, and fuzz tests.
- [ ] Re-measure CPU, heap, GC, latency, and throughput.
- [ ] Canary deploy and monitor StackOverflowError rate.
- [ ] Verify rollback and resource headroom.

## 29. Self-Check Exercises

### Exercise 1: Non-Terminating Recursion

A parse method calls itself with the same object reference and has no base case.

**Question:** What shape will the stack trace have? How do you identify the first meaningful frame?

**Hint:** Look for repeating method/line entries and inspect inputs and parameter progress.

### Exercise 2: Deep Tree Without Cycles

A tree has 20,000 levels, each node has only one child, and the data is valid.

**Question:** Why is a visited set insufficient? Choose recursive or iterative traversal and explain.

**Hint:** There is no cycle, yet recursion depth is still large; an explicit stack moves state to the heap.

### Exercise 3: Increasing -Xss

A service has 500 platform threads and a team proposes increasing -Xss from 512 KiB to 2 MiB.

**Question:** Which resource budgets must be evaluated? Why does multiplying thread count by Xss not give exact RSS?

**Hint:** Stack reservation/commit, native memory, cgroup headroom, OS mappings, and peak threads.

### Exercise 4: Virtual Threads

An application uses virtual threads and still hits StackOverflowError while parsing deeply nested data.

**Question:** Why don't virtual threads eliminate this error? What does -Xss mean in this scenario?

**Hint:** Stack chunks are heap-managed, yet recursion still has runtime limits; distinguish platform stacks from virtual stacks.

### Exercise 5: Observer Recursion

A setter emits a synchronous event; an observer updates the same setter and forms a cycle.

**Question:** How should event semantics be fixed? When can a queue/event loop be used?

**Hint:** Avoid emitting events when state does not change, separate commands from notifications, and control reentrancy.

### Exercise 6: Production Diagnosis

StackOverflowError occurs once and the thread terminates before an operator captures a thread dump.

**Question:** What evidence do you need prepared before an incident to still find root cause?

**Hint:** Exception logging, request IDs, JFR recordings, safe input metadata, and thread pool metrics.

### Exercise 7: Designing Regression Tests

A parser previously failed on deep structures and graphs with cycles.

**Question:** Design tests for depth boundaries, cycles, payload size, cancellation, and concurrent requests.

**Hint:** Boundary tests, property/fuzz tests, resource limits, and service-level load tests.

## 30. Key Takeaways When Investigating StackOverflowError

StackOverflowError usually indicates that a thread exhausted its stack budget while continuing to invoke methods. Recursion without a base case, lack of progress, callback cycles, or overly deep data structures are common causes. Stack traces help identify call cycles, but they must be linked with input, thread, JDK, thread model, and resource limits to find root cause.

-Xss controls the platform thread stack budget in HotSpot; defaults and reserve/commit behavior depend on the environment. Increasing stack size can help finite, valid recursion, but also increases resource budgets and does not fix infinite recursion. Virtual threads use JVM-managed heap-backed stack chunks in modern implementations, yet deep recursion can still exceed limits.

Prioritize algorithmic fixes: ensure base cases and progress, detect cycles, switch to iteration/explicit stacks for deep data, enforce depth/node/payload limits, and test boundary inputs. Use stack traces, thread dumps, JFR, GC logs, NMT, and OS metrics according to your hypothesis. After fixing, verify correctness, latency, throughput, CPU, heap/native memory, and concurrent load behavior before rollout.