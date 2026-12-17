# Creating and Destroying Stack Frames Across the Method Call Lifecycle

In the JVM, each time a method is invoked, a **stack frame** is created to represent that execution. The frame holds the data required for the method to run: parameters and local variables, the operand stack, and information for dynamic linking. When the method returns or terminates due to an exception not handled there, the frame for that invocation is removed from the thread's stack.

This lifecycle is a core part of the **execution frame** in the JVM. It explains why nested calls can return to the exact right location, why recursion creates multiple separate execution contexts, and why an exception can cause multiple methods to terminate in succession. It is also the foundation for reading stack traces, thread dumps, and execution data when analyzing runtime incidents.

After this lesson, you will be able to:

- Describe the relationship between the JVM stack, threads, and stack frames.
- Explain what data is placed into a frame when a method is invoked.
- Trace frame creation, execution, return, and frame unwinding when an exception propagates.
- Distinguish the lifecycle of a frame from the lifecycle of an object on the heap.
- Use bytecode, stack traces, thread dumps, and Java Flight Recorder to inspect a method call path.

## 1. JVM Stack and Stack Frames

Each JVM thread has its own private JVM stack. This stack stores the frames for active method invocations on that thread. When one method calls another, the called method's frame is placed on top of the caller's frame. When the inner method finishes, the top frame is removed and the thread resumes in the caller's frame.

The stack operates on the **Last In, First Out (LIFO)** principle: the most recently created frame is usually the first to finish. Because each thread has its own stack, two threads can execute the same method concurrently while still having independent frames, parameters, and local variables.

```mermaid
flowchart TD
    A[main thread starts] --> B[Create main frame]
    B --> C[main calls outer]
    C --> D[Push outer frame onto stack]
    D --> E[outer calls inner]
    E --> F[Push inner frame onto top of stack]
    F --> G[inner returns and inner frame is popped]
    G --> H[outer continues then returns]
    H --> I[outer frame is popped]
    I --> J[main continues]
```

A stack frame is an execution model of the JVM, not a regular Java object created with `new`. The JVM specification describes each frame as tied to a method invocation and belonging to the stack of the thread performing that invocation. How a specific JVM lays out frame data in memory is an implementation detail. Therefore, do not equate the JVM stack concept with the heap, and do not assume every logical frame always corresponds to a fixed physical memory region.

## 2. What Does a Frame Contain?

According to the JVM specification model, a frame has three key components: a local variables array, an operand stack, and a reference to the runtime constant pool of the class containing the currently executing method. A JVM implementation may store additional internal data to manage control flow and execution optimizations.

### 2.1. Local Variables Array (*local variables*)

The local variables array holds parameters and local variables used by bytecode. Each position in the array is called a *slot*. Bytecode accesses them by index—for example, `iload_0` reads an integer value from slot 0, while `aload_1` reads a reference from slot 1.

For an instance method, slot 0 typically holds the `this` reference; subsequent parameters occupy the following slots. A `static` method has no `this`, so the first slot is allocated to the first parameter. In the JVM slot model, `long` and `double` values occupy two consecutive slots; all other types occupy one slot.

Example:

```java
class Calculator {
    int add(int left, int right) {
        int result = left + right;
        return result;
    }

    static int twice(int value) {
        return value * 2;
    }
}
```

In a call to `calculator.add(3, 4)`, the `add` frame has `this` at slot 0, `left` at slot 1, `right` at slot 2, and may use another slot for `result`, depending on how the compiler lays out variables. In a call to `Calculator.twice(5)`, the frame has no `this` slot; `value` is the first parameter.

Slots are not strictly synonymous with source variables in Java code. The compiler may reuse slots for variables whose lifetimes do not overlap. When optimizing, the JIT compiler may also keep values in registers or eliminate values that are no longer needed. Consequently, not every variable in source code always exists as an independent memory slot in a physical frame.

### 2.2. Operand Stack (*operand stack*)

JVM bytecode performs most computations by popping operands from the operand stack and pushing results back onto the stack. For example, `iload_1` pushes a value onto the stack; `iadd` pops the top two integer values, adds them, and pushes the sum back.

```text
Before iadd:       After iadd:
  ...               ...
  3                 7
  4
```

The operand stack is also used to prepare arguments for method calls. Bytecode pushes the receiver (if any) and arguments onto the caller frame's stack. When the call executes, these values are used to initialize the corresponding parameters in the new frame. Other values sitting beneath them may remain on the caller frame's operand stack while the called method runs.

The maximum depth of the operand stack is specified in the method's bytecode metadata via the `max_stack` attribute inside the `Code` attribute. Similarly, `max_locals` indicates the number of slots required for the local variables array. The bytecode verifier checks the validity of stack operations and data types before bytecode is executed under the corresponding conditions.

### 2.3. Runtime Constant Pool Reference

A frame holds a reference to the runtime constant pool of the class containing the current method. The runtime constant pool stores constants and symbolic information created from the constant pool in the class file. Symbolic references to classes, fields, and methods can be resolved on demand during **dynamic linking**.

Thanks to this information, bytecode can refer to methods or fields by constant pool indices instead of hardcoding fixed memory addresses. The resolution and linking mechanism allows the JVM to determine the appropriate execution target at runtime, including polymorphic method calls or `invokedynamic` call sites.

### 2.4. Control Data and Implementation Information

The JVM needs to know which bytecode instruction is currently executing and how to resume after a call completes. The specification describes a thread-level program counter (*pc register*); while a Java method is running, it points to the current bytecode instruction. When a method finishes, the thread resumes at the instruction after the call in the calling method. The JVM may store additional control information in internal frame structures.

The specification does not mandate that every JVM use the same physical layout or a specific field for the return address. When studying the frame model, focus on observable behavior: an invocation creates a new context, that context has its own data, and upon completion execution returns to the caller frame.

## 3. Frames Created on Method Invocation

A method call in Java code is compiled into one of the bytecode invocation instructions. Common instructions include:

| Bytecode instruction | Typical purpose |
|---|---|
| `invokestatic` | Invokes a `static` method. |
| `invokevirtual` | Invokes an instance method with dynamic target dispatch based on the receiver's runtime class. |
| `invokeinterface` | Invokes a method through an interface type. |
| `invokespecial` | Invokes special cases such as constructors, private methods, or appropriate `super` calls. |
| `invokedynamic` | Invokes through a dynamically linked call site, commonly seen in lambdas and string concatenation compiled using this mechanism. |

Conceptual steps when a method is called:

1. **Prepare receiver and arguments.** The caller frame executes instructions to push the receiver (if any) and arguments onto the operand stack.
2. **Execute the invocation instruction.** The JVM determines the target method according to the invocation instruction type and corresponding resolution rules.
3. **Create a frame for the new invocation.** The new frame has a local variables array, operand stack, and runtime constant pool reference appropriate for the called method.
4. **Populate parameters into local variables.** For an instance method, the receiver is placed at slot 0; parameters are placed in subsequent slots according to the method descriptor. A `static` method has no receiver.
5. **Transfer execution control.** The new frame becomes the thread's current frame; the called method's bytecode begins executing.

The caller method's frame remains on the stack. It suspends execution at the call site and preserves the state needed to resume after the callee finishes. Thus, a nested call does not overwrite the caller's local variables with the callee's local variables.

### Example: Nested Calls

```java
public class FrameDemo {
    static int inner(int n) {
        int doubled = n * 2;
        return doubled;
    }

    static int outer(int x) {
        int result = inner(x);
        return result + 1;
    }

    public static void main(String[] args) {
        int answer = outer(10);
        System.out.println(answer);
    }
}
```

When `main` calls `outer(10)`, the `main` thread's stack can be visualized as follows (the top frame is the current frame):

```text
Top of stack
┌──────────────────────────────┐
│ outer(x = 10)                │  running before calling inner
├──────────────────────────────┤
│ main(args = ...)             │  paused at the call to outer
└──────────────────────────────┘
Bottom of stack
```

When `outer` calls `inner(10)`, the JVM creates an additional `inner` frame:

```text
Top of stack
┌──────────────────────────────┐
│ inner(n = 10)                │  current frame
├──────────────────────────────┤
│ outer(x = 10, ...)           │  waiting for inner to return
├──────────────────────────────┤
│ main(args = ...)             │  waiting for outer to return
└──────────────────────────────┘
Bottom of stack
```

`inner` computes `20` and returns. The `inner` frame is popped; the return value is placed onto `outer`'s operand stack. `outer` resumes, adds `1`, returns `21`, and the `outer` frame is popped. Finally, `main` continues with `answer = 21`.

Each invocation of `inner` has its own frame. If `inner` is called concurrently by multiple threads, each thread has its own frame on its own stack; frames are not shared across threads.

## 4. Frame Termination on Normal Return

A method can complete normally using the return instruction matching its return type:

| Instruction | Return type |
|---|---|
| `ireturn` | Types using the int value category in bytecode: `int`, `boolean`, `byte`, `char`, `short`. |
| `lreturn` | `long`. |
| `freturn` | `float`. |
| `dreturn` | `double`. |
| `areturn` | Object or array reference. |
| `return` | `void`. |

When the return instruction completes, the JVM terminates the current invocation and pops the corresponding frame from the thread's stack. If the method has a return value, that value is transferred onto the caller frame's operand stack. The caller frame becomes the current frame and resumes at the instruction following the invocation.

For example, with `int value = outer(10);`, the `main` frame waits at the call to `outer`. When `outer` executes `ireturn`, the return value is passed back to the calling context in `main`; the `main` frame continues executing subsequent bytecode instructions.

If a method returns `void`, the `return` instruction terminates the frame without transferring a result value. Returning from a constructor also uses `return` after the constructor body completes.

Note: the caller method's frame is not recreated when the callee returns. It remains the same frame, with its local variables and operand stack state preserved while waiting.

## 5. Frame Termination When an Exception Propagates

A method can also terminate abnormally (*abrupt completion*) when an exception is thrown and there is no matching handler within that method itself. The `athrow` bytecode can explicitly throw an exception object; many other instructions can also trigger exceptions, such as dereferencing a `null` reference, integer division by zero, or out-of-bounds array access.

When an exception occurs, the JVM inspects the current method's exception table to find an exception handler whose protected range covers the currently executing bytecode offset and whose exception type is compatible.

- **Handler found in the current frame:** The JVM transfers control to that handler. The frame's operand stack is cleared, the exception object is pushed onto the operand stack, and the frame continues execution at the handler. The frame is not popped.
- **No handler found:** The current invocation completes abruptly. The JVM pops that frame and continues searching for a handler in the caller method's frame.
- **No handler in any frame:** The exception escapes the thread; the JVM passes it to the thread's uncaught exception handling mechanism.

The process of successively removing frames as an exception propagates upward is called **stack unwinding**. It prevents methods exited due to an exception from continuing to run the remaining instructions after the failure point.

### Example: Exception Caught in a Caller Frame

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        return -1;
    }
}

static void process() {
    int value = parseOrDefault("not-a-number");
    System.out.println(value);
}
```

When `Integer.parseInt` throws `NumberFormatException`, the JVM looks for a handler in the `parseInt` invocation. Finding no matching handler, that invocation's frame is popped and the exception propagates to `parseOrDefault`. The `catch` handler in `parseOrDefault` matches, so the JVM jumps to the handler in this frame; the `parseOrDefault` frame remains alive, receives the exception object on its operand stack, and executes `return -1`. Afterward, `process` continues.

### `finally` and try-with-resources

The JVM has no dedicated bytecode instruction named `finally`. The compiler translates normal and abrupt completion branches into bytecode along with the exception handlers needed to execute cleanup code according to Java semantics. Therefore, when reading bytecode or stack traces, remember that `finally` execution is the result of compiled code and the exception-handling mechanism.

Similarly, try-with-resources is compiled into resource-closing calls and corresponding exception-handling logic. If a method terminates due to an exception, compiled resource-closing operations can still run before the method's frame is completely popped.

## 6. Frames and `synchronized` Methods

For an instance method declared `synchronized`, the thread must acquire the receiver object's monitor before executing the method body. For a `static synchronized` method, the monitor belongs to the corresponding `Class` object. When the method completes normally or abruptly, the monitor is released automatically according to synchronized invocation semantics.

If the thread cannot yet acquire the monitor, it must wait before continuing to execute the method body. When analyzing thread dumps, monitor wait states help identify where a thread is blocked and which thread holds the lock.

A `synchronized` block inside a method body is represented by bytecode instructions such as `monitorenter` and `monitorexit`. The compiler generates handling logic to ensure the monitor is released when the thread exits the block along both normal and exceptional control paths.

The monitor is tied to the synchronization semantics of the invocation or synchronized block; do not think of the lock object as being stored like an ordinary local variable in the frame.

## 7. Recursion: Multiple Frames for the Same Method

Recursion occurs when a method calls itself, directly or indirectly. Each call creates a new frame with its own parameters and local variables, even when all frames belong to the same method.

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

When calling `factorial(4)`, the active invocations are `factorial(4)`, `factorial(3)`, `factorial(2)`, and `factorial(1)`. Each frame holds its own `n` value for that invocation. The `factorial(1)` frame returns first; then the frames beneath it successively resume multiplication and return in LIFO order.

Recursion lacking a proper base case or having excessive depth can cause the thread's stack to exceed its limit and throw `StackOverflowError`. A method with large frames can also cause stack usage to grow faster than expected. When encountering this error, inspect both call depth and the recursive path—do not just look for a loop in source code.

## 8. Relationship Between Frames, the Heap, and JIT

Frames and objects on the heap have different lifecycles.

- A frame belongs to a method invocation and ends when that invocation finishes.
- An object created with `new` is typically allocated on the heap and can outlive the method that created it, as long as reference paths to the object remain.
- A slot in local variables can hold a reference to an object on the heap. When the frame is popped, the reference inside that frame is no longer held by the frame; the object can only be collected if no other live reference paths exist.

Example:

```java
static User createUser() {
    User user = new User("Lan");
    return user;
}

User current = createUser();
```

The `createUser` frame ends after returning. The `User` object can still survive because the returned reference is stored in `current` in the caller's frame. Frame termination does not mean objects previously referenced by the frame are deleted from the heap.

Live references on the stack are part of the root set that the **garbage collector (GC)** must consider, alongside other roots such as global variables and internal JVM references. In optimized code, the JVM uses liveness information and register maps to determine which references are truly live; a variable in source code does not necessarily keep an object alive until the end of the variable's syntactic scope.

The **Just-In-Time (JIT) compiler** can compile bytecode into machine code and optimize calls by inlining methods. When inlined, a logical Java call may not create a separate corresponding physical frame on the native stack. The JVM must still preserve observable Java behavior; when needed, the runtime can reconstruct logical frame information for stack traces or deoptimization. Thus, a stack trace is a representation of the logical call path and is not always a direct one-to-one copy of every physical frame.

Some modern runtimes may also store stacks differently for different thread types. When analyzing memory, distinguish the JVM stack model in the specification from how a specific JVM version implements it.

## 9. Stack Limits and Common Errors

A thread's stack is bounded. Depending on the JVM implementation, the stack may have a fixed size or expand within resource limits. When stack demand cannot be satisfied, the JVM can raise the following errors:

| Error | Typical scenario | What to check |
|---|---|---|
| `StackOverflowError` | A thread needs more stack space but exceeds the limit, usually due to deep recursion or an excessively deep call chain. | Read the stack trace, look for repeating frame sequences, check base cases and call depth. |
| Stack-related `OutOfMemoryError` | The JVM needs to expand the stack but cannot allocate additional resources. | Check memory limits, thread count, and JVM stack configuration. |
| Unable to create new thread | The OS or JVM lacks sufficient resources to create a thread and its corresponding stack. | Check thread count, process resources, OS limits, and configured stack size. |

In HotSpot, `-Xss` is commonly used to configure stack size for platform threads. The default depends on the platform and JVM build; increasing `-Xss` allows each thread to go deeper but also increases the resources required when running many threads. Measure and test in your actual environment before changing settings.

Do not assume every `OutOfMemoryError` is heap-related. Heap exhaustion, metaspace exhaustion, inability to create native threads, and inability to expand the stack are distinct situations that require checking the error message and corresponding runtime data.

## 10. Observing Frame Lifecycles in Practice

Each runtime tool offers a different perspective. No single dump type shows the entire frame lifecycle, local variables, and heap state simultaneously.

### 10.1. Viewing Call and Return Bytecode

Compile the class and use `javap` to inspect the bytecode:

```bash
javac FrameDemo.java
javap -c -p FrameDemo
```

For a method such as:

```java
static int twice(int x) {
    return inner(x) * 2;
}
```

the bytecode might look conceptually like:

```text
0: iload_0
1: invokestatic  #...  // inner:(I)I
4: iconst_2
5: imul
6: ireturn
```

`iload_0` pushes the argument onto the operand stack. `invokestatic` performs the call to `inner`; `twice`'s frame pauses while `inner`'s frame runs. When `inner` returns, the result sits on `twice`'s operand stack; `iconst_2` pushes 2, `imul` multiplies the two values, and `ireturn` terminates `twice`'s frame.

Actual bytecode may differ in constant pool indices, instruction offsets, and how the compiler orders operations. Use `javap` output from the exact class file under investigation rather than relying on a fixed illustrative snippet.

### 10.2. Reading Stack Traces and Thread Dumps

A stack trace shows the logical call chain at the moment an exception was created or when the stack was captured. The frame at the top of the list is typically the most recent execution location; subsequent lines are the calling methods below it.

Example:

```text
Exception in thread "main" java.lang.IllegalArgumentException
    at app.Parser.parse(Parser.java:42)
    at app.Service.load(Service.java:18)
    at app.Main.main(Main.java:9)
```

Read from top to bottom: `main` called `Service.load`, `load` called `Parser.parse`, and the exception was thrown in `parse`. When no matching handler exists in `parse`, the exception can propagate back to `load`, then `main`.

To capture a thread dump of a running Java process, you can use:

```bash
jcmd <pid> Thread.print
```

or:

```bash
jstack <pid>
```

Thread dumps help answer: which method a thread is running, which monitor or resource it is waiting on, whether multiple threads are stuck in the same call path, and whether there is an unusual repeating call chain. Capturing multiple thread dumps spaced apart in time helps distinguish a transiently busy thread from one that is stuck long-term.

### 10.3. Combining with Java Flight Recorder

Java Flight Recorder (JFR) collects runtime events with typically low overhead when configured appropriately. Events such as execution samples, allocations, and monitor contention can include stack traces, helping correlate a method call path with CPU usage, object allocations, or lock wait time.

For example, you can record a short profile using `jcmd`:

```bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=60s filename=runtime-profile.jfr
```

After recording completes, open the JFR file with Java Mission Control or use the `jfr` tool to inspect events. Stack traces in JFR show the call path associated with an event; they are not a log recording every frame push and pop.

### 10.4. Distinguishing Thread Dumps, Heap Dumps, and GC Logs

| Data source | Which questions does it answer well? | Limitations when investigating frames |
|---|---|---|
| Thread dump | Where are threads currently, what are they waiting on, and what are their current call chains? | Point-in-time snapshot; does not record past calls and returns. |
| Heap dump | Which objects exist, what references keep them alive, and what is the heap structure? | Not a complete record of active frames or method call history. |
| GC log | When does GC occur, and what do pauses and memory pressure look like? | Does not directly describe frame creation or removal. |
| JFR | Which runtime events occurred and what are the associated stack traces? | Contains only configured/recorded events; not a full trace of every bytecode instruction. |

If you suspect a method holds a reference preventing objects from being collected, combine a heap dump with reference paths and relevant stack/root information. If you suspect hung threads or deep recursion, a thread dump is usually a more direct starting point. If you suspect a call path consumes heavy CPU or allocates many objects, JFR provides evidence over time. GC logs add context about memory activity, but do not replace stack traces.

## 11. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| Each method has only one frame. | Each **method invocation** has its own logical frame. Recursion creates multiple frames for the same method. |
| Frames are stored on the heap like a Java object. | Frames belong to the thread's stack model; physical layout is a JVM implementation detail. |
| When a callee returns, the caller's frame is recreated too. | The caller's frame remains intact and resumes from its saved state. |
| Every exception immediately pops the current frame. | If a matching handler exists in the current frame, the JVM transfers to the handler and the frame keeps running. |
| When a frame ends, objects it referenced are deleted. | Objects become eligible for GC collection only when no live reference paths retain them. |
| Every logical frame is always a separate physical frame in machine code. | JIT can inline and optimize physical frames; the runtime must still preserve observable Java behavior. |
| Heap dumps show exactly which methods are running. | Thread dumps and stack traces are better suited for inspecting thread call chains; heap dumps focus on objects and references. |

## 12. Workflow for Analyzing a Stack-Frame-Related Issue

When investigating an incident, start from the symptoms and pick the corresponding data:

1. **If encountering `StackOverflowError`:** read the stack trace, locate repeating frames, trace the base case, and identify inputs increasing call depth.
2. **If a thread is hung or waiting too long:** capture a thread dump, identify thread state, current frame, and monitors/resources the thread is waiting on. Take additional dumps to compare if needed.
3. **If a call path consumes high CPU:** use JFR or a profiler to inspect execution samples and stack traces, then correlate with source code and bytecode.
4. **If suspecting overly long-lived references:** inspect a heap dump and reference paths from GC roots; use thread dumps/JFR to add execution context.
5. **If needing to understand exact call compilation:** use `javap -c -v` to inspect call instructions, return types, exception tables, and method metadata.

Do not draw conclusions from a single snapshot. A thread dump is point-in-time state; a JFR sample is sampled evidence; a heap dump reflects objects at capture time. Cross-referencing multiple sources helps separate root causes from transient symptoms.

## 13. Self-Check

**Scenario 1:** `main` calls `A`, `A` calls `B`. When `B` returns normally, which frame is popped and which frame continues running?

**Hint:** Only the frame for the `B` invocation is popped. The `A` frame remains and continues after the call to `B`.

**Scenario 2:** `B` throws an exception. `A` has a matching `catch` around the call to `B`. Which frame is popped?

**Hint:** If the exception is not caught in `B`, `B`'s frame is popped as the exception propagates. The handler in `A` receives the exception; `A`'s frame remains and continues at the handler.

**Scenario 3:** A method creates an object, returns its reference, and finishes. Is the object collected immediately when the frame ends?

**Hint:** No. If the caller frame stores the returned reference, the object is still referenced and not yet eligible for GC collection.

**Scenario 4:** A thread dump shows hundreds of frames of the same method. What does that suggest?

**Hint:** There may be deep recursion or a repeating call cycle. Check the base case, input data, and whether other dumps show the same pattern.

## Conclusion

A stack frame is the execution context of a single method invocation. The JVM creates a frame when a method is called, uses local variables and the operand stack to execute bytecode, and removes the frame when the method returns or terminates abnormally. If a handler exists in the current frame, the exception is handled right there; otherwise, the frame is popped and the exception propagates to the caller. Understanding this lifecycle helps explain nested calls, recursion, stack traces, synchronization, and stack-related errors, while guiding you to select the right runtime tools for investigation.
