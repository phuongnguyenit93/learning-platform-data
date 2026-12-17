# JVM Stack, Frames, and Method-Invocation Lifetime

Each Java thread has its own **JVM stack** to track method invocations. Every invocation of a Java method creates a new **frame**; the frame holds parameters, local variables, an operand stack, and information needed to execute bytecode. When the method finishes, that invocation's frame is popped from the stack. This rule explains why local variables belong to each invocation, why deep recursion can cause a `StackOverflowError`, and why stack traces reflect the active call chain.

The JVM stack is closely related to the heap but serves a different purpose. Frames store local values and references; the objects those references point to are typically managed on the heap. Thus, returning from a method makes the frame disappear, whereas an object created inside the method can only be reclaimed by the garbage collector when no other reachable reference paths remain.

## 1. The JVM Stack in the Runtime Model

### 1.1 Each thread has its own stack

When a thread is created, the JVM provides it with a JVM stack to store frames for method invocations. When a thread is executing a method, that method's frame sits at the top of the stack; if the method calls another method, a new frame is pushed on top of the caller's frame.

```mermaid
flowchart TD
    subgraph T1[Thread A - private JVM stack]
        A1[Frame: main]
        A2[Frame: service.handle]
        A3[Frame: repository.find]
        A1 --> A2 --> A3
    end
    subgraph T2[Thread B - private JVM stack]
        B1[Frame: main or task]
        B2[Frame: service.handle]
        B1 --> B2
    end
    H[(Shared Java heap)]
    A2 -. reference .-> H
    B2 -. reference .-> H
```

Two threads have separate stacks and frames, even when executing the exact same method. They can still hold references to the same object on the heap. Private stacks do not make referenced objects private to a thread.

### 1.2 The stack stores invocation state, not entire objects

A frame holds the values needed for one method execution: parameters, local variables, temporary operands, and a reference to the runtime constant pool of the class defining the method. If a local variable is a reference, the slot stores that reference; the referenced object typically resides on the heap.

```java
void process() {
    Customer customer = new Customer("Lan");
    int retries = 3;
    // Use customer and retries.
}
```

In the standard Java model:

- `customer` and `retries` are local variables belonging to the frame of `process()`.
- `customer` holds a reference to the `Customer` object.
- The `Customer` object and the `String` object referenced by its `name` field are managed on the heap.
- When `process()` finishes, its frame is popped from the stack. The `Customer` object only becomes eligible for collection if no other reachable references remain.

The JIT compiler may optimize representations, keep values in registers, or eliminate certain allocations if proven safe. Thus, this describes the semantic model of Java/the JVM, not a guarantee that every local variable always occupies a fixed physical memory slot.

## 2. When Are Frames Created and Destroyed?

### 2.1 One frame per Java method invocation

When a thread invokes a Java method, the JVM creates a frame for that invocation and pushes it onto the thread's JVM stack. The caller's frame remains underneath, paused at the call site.

For example:

```java
public class Checkout {
    public static void main(String[] args) {
        Checkout checkout = new Checkout();
        int total = checkout.calculate(4, 5);
        System.out.println(total);
    }

    int calculate(int price, int quantity) {
        int subtotal = price * quantity;
        return applyTax(subtotal);
    }

    int applyTax(int subtotal) {
        return subtotal + 10;
    }
}
```

While `applyTax()` is running, the thread's stack can be visualized from bottom to top as follows:

```text
Bottom of stack
┌──────────────────────────────┐
│ Frame: main                  │
│ checkout, total, args        │
├──────────────────────────────┤
│ Frame: calculate             │
│ this, price, quantity,       │
│ subtotal                     │
├──────────────────────────────┤
│ Frame: applyTax              │
│ this, subtotal               │
└──────────────────────────────┘
Top of stack - method executing
```

When `applyTax()` returns, its frame is discarded and the result is passed back to the `calculate` frame. Next, `calculate()` returns and its frame is discarded; finally `main()` resumes and finishes.

### 2.2 Frame lifetime

| Event | What happens to the frame |
|---|---|
| Thread invokes a method | The JVM creates a new frame and pushes it onto the stack. |
| Method is executing | The frame holds local variables, operand stack, and required state. |
| Method invokes another method | The caller's frame remains; the callee's frame is pushed on top. |
| Method returns normally | The current frame is popped; the return value (if any) is passed to the caller. |
| Unhandled exception in method | The JVM may unwind the current frame and search for a handler in the caller. |
| Thread terminates | Any remaining frames of the thread are no longer active. |

A frame is tied to an invocation, not to a method definition. Calling the same method 100 times in 100 nested calls can create 100 logical frames. Two threads calling the same method concurrently also have their own separate frames.

### 2.3 Frames and native methods

The frame model in the specification describes the execution of Java methods. When Java invokes a `native` method, the JVM transitions to the native implementation via JNI or an equivalent mechanism. The JVM may use a native method stack or another internal structure for execution; you should not assume every native call has a Java frame identical to a bytecode method.

Stack traces may still display native methods with markers like `Native Method`, but native state and operating system stacks depend on the JVM, native libraries, and platform.

## 3. Three Main Components of a Frame

According to the abstract model of the JVM Specification, a Java method frame has three components:

| Component | Function |
|---|---|
| Local variable array | Stores parameters and local variables of the method invocation. |
| Operand stack | Workspace for bytecode: receives operands, performs operations, passes arguments, and receives return values. |
| Reference to runtime constant pool | Provides context for bytecode to access constants and resolve symbolic references of the method's defining class. |

The sizes of the local variable array and operand stack are determined when compiling the method, recorded in the `Code` attribute via `max_locals` and `max_stack`. JVM implementations may organize physical data differently as long as specified behavior is preserved.

### 3.1 Local variable array

The local variable array is indexed starting from 0. For an instance method, slot 0 typically holds `this`; parameters occupy subsequent slots. For a static method there is no `this`, so the first parameter starts at slot 0.

```java
class Point {
    int move(int dx, long distance) {
        int result = dx + (int) distance;
        return result;
    }

    static int clamp(int value, int min, int max) {
        return Math.max(min, Math.min(value, max));
    }
}
```

In the JVM slot model:

| Method | Slot | Value |
|---|---:|---|
| `move` (instance) | 0 | `this` |
|  | 1 | `dx` (`int`) |
|  | 2–3 | `distance` (`long`, occupies two slots) |
|  | 4 | `result` |
| `clamp` (static) | 0 | `value` |
|  | 1 | `min` |
|  | 2 | `max` |

`long` and `double` occupy two consecutive slots in the JVM's local variable array model; other types, including references, occupy one slot. The JVM does not require a slot to hold a single variable for the entire method: the compiler can reuse slots when variables have non-overlapping lifetimes.

`LocalVariableTable` in the class file contains variable names and bytecode ranges if the compiler writes debug information. Without compiling with appropriate debug info, `javap -l` might not display local variable names even though the bytecode still works normally.

### 3.2 Operand stack

Bytecode typically operates on the operand stack rather than writing every intermediate value to a named variable. For example:

```java
int calculate(int left, int right) {
    return left * right + 10;
}
```

The bytecode might look like:

```text
iload_1       // Push left onto operand stack
iload_2       // Push right onto operand stack
imul          // Pop two ints, multiply, and push result
bipush 10     // Push value 10
iadd          // Add two ints
ireturn       // Return int result
```

The stack state changes after each instruction:

```text
[]
[left]
[left, right]
[left * right]
[left * right, 10]
[left * right + 10]
[]  -> return
```

The operand stack enforces strict typing rules. Each opcode requires appropriate value types and stack depth; the verifier uses type information and stack map frames to validate bytecode. `max_stack` indicates the maximum depth required of the operand stack within the method.

### 3.3 Reference to runtime constant pool

A frame holds a reference to the runtime constant pool of the class defining the currently executing method. The runtime constant pool is a per-class structure created from the class file's constant pool when the class is defined. It contains literals, names, descriptors, and symbolic references to classes, fields, methods, or call sites.

For instance, the bytecode `invokevirtual #12` uses index `#12` to locate an entry in the current method's runtime constant pool. The JVM resolves that symbolic reference according to linking rules. Multiple frames of methods in the same class can reference the same runtime constant pool; the pool is not recreated per invocation.

## 4. Tracing an Invocation with Bytecode

Consider the example:

```java
public class FrameDemo {
    static int sum(int a, int b) {
        int result = a + b;
        return result;
    }

    public static void main(String[] args) {
        int answer = sum(7, 8);
        System.out.println(answer);
    }
}
```

Compile and inspect bytecode:

```bash
javac -g FrameDemo.java
javap -c -v -p FrameDemo
```

The `Code` section of `sum` might look similar to:

```text
static int sum(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ireturn
```

This is a static method so there is no `this` slot. Slot 0 holds `a`, slot 1 holds `b`, and slot 2 holds `result`. When `main` calls `sum(7, 8)`, the JVM creates a frame for `sum`, places the two arguments into the local variable array, and executes the bytecode. `ireturn` returns the value `15` to the caller; the `sum` frame terminates and `main` continues with `answer = 15`.

Specific offsets and opcodes may vary depending on compiler, Java version, and expression structure. Use the actual class file as the basis when analyzing.

## 5. Method Completion and Returning Results

### 5.1 Return instructions

The JVM has return instructions corresponding to result types:

| Opcode | Result type |
|---|---|
| `ireturn` | `int`, `boolean`, `byte`, `char`, `short` (int-like group) |
| `lreturn` | `long` |
| `freturn` | `float` |
| `dreturn` | `double` |
| `areturn` | Reference |
| `return` | `void` |

When a method returns, the JVM terminates the current frame. If there is a return value, that value is pushed onto the operand stack of the caller's frame. The caller resumes after the method invocation instruction.

### 5.2 Returning does not directly free objects

```java
Customer createCustomer() {
    Customer customer = new Customer("Mai");
    return customer;
}
```

The `createCustomer` frame ends after `areturn`, but the reference to the object is passed back to the caller. The object remains reachable if the caller keeps the reference. Only when no reachable reference paths to the object remain can the GC reclaim it in an appropriate cycle.

If a method does not return the object but stores the reference into a static field, collection, cache, or long-lived object, the object created inside the method can continue living after the frame is popped.

## 6. How Do Exceptions Unwind Frames?

### 6.1 Searching for a handler in the current frame

When bytecode throws an exception via `athrow`, or an opcode raises an exception, the JVM searches for a matching exception handler in the `Code` attribute of the current method. Handler selection is based on the instruction location where the exception occurred and the exception type.

If a handler is found, the JVM transfers control to `handler_pc`; the operand stack at the handler is set up with the reference to the exception. Compilers typically store that reference into a local variable via an `astore` instruction.

### 6.2 Without a handler, the frame is unwound

If the current method has no matching handler:

1. The current frame terminates abruptly and is popped from the stack.
2. The JVM continues searching for a handler in the caller's frame.
3. If the caller does not handle it either, the caller's frame is unwound.
4. The process repeats until a handler is found or the exception escapes the thread as an uncaught exception.

For example:

```java
void controller() {
    service();
}

void service() {
    repository();
}

void repository() {
    throw new IllegalStateException("database unavailable");
}
```

If there is no matching `catch`, the exception propagates from the `repository` frame up to `service`, then `controller`, and then onward to the thread's entry point. The stack trace reflects the call chain at the time the exception was created, though some details may be reconstructed or optimized by the JVM/JIT.

### 6.3 finally and synchronized when a frame terminates

`finally` is not a separate JVM opcode. Compilers typically emit cleanup bytecode on normal exit paths and exception handlers for abrupt exit paths. When a frame unwinds, compiler-generated cleanup blocks execute according to Java semantics as long as the JVM continues executing normally.

For synchronized methods, the monitor is acquired by the JVM when the method starts and released when the method finishes, whether returning normally or exiting due to an exception. For synchronized blocks, the compiler emits `monitorenter`/`monitorexit` and a handler to release the monitor on exception paths.

These mechanisms do not run if the process is forcefully killed or the JVM crashes before cleanup can execute.

## 7. Recursion, Stack Depth, and StackOverflowError

### 7.1 Each recursive call creates another logical frame

Recursion is a method calling itself, directly or indirectly:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

For `factorial(4)`, the nested logical frames are:

```text
factorial(4)
  factorial(3)
    factorial(2)
      factorial(1)
```

Each frame has its own `n` value. When the deepest frame returns, results propagate back through the caller frames.

### 7.2 StackOverflowError

If a thread requires more stack space than the permitted limit, the JVM may throw `StackOverflowError`. Common causes:

- Recursion without a termination condition.
- Recursion with a termination condition whose depth is too large.
- Excessively deep nested call chains.
- Certain frameworks creating unexpected circular callback chains or proxy loops.

Example error:

```java
static void recurseForever() {
    recurseForever();
}
```

Each call creates more invocation state; eventually the thread exceeds its stack limit and encounters `StackOverflowError`.

### 7.3 Stack size and `-Xss`

On HotSpot, `-Xss` is typically used to configure the stack size for platform threads:

```bash
java -Xss1m -jar app.jar
```

The default value depends on the JVM, platform, and configuration. Increasing stack size can allow deeper call depths, but also increases potential native memory reserved per platform thread and may reduce the number of threads that can be created. Setting stack size too low can cause `StackOverflowError` to occur sooner.

You should not use increasing `-Xss` as the first fix for infinite recursion or unnecessary call chains. Inspect the stack trace, algorithm, termination condition, and the possibility of converting to an iteration loop.

### 7.4 StackOverflowError differs from OutOfMemoryError

Both errors can relate to memory resources, yet they manifest differently:

| Error | Meaning |
|---|---|
| `StackOverflowError` | A thread requires stack space exceeding the limit permitted by the JVM. |
| `OutOfMemoryError: unable to create native thread` | The JVM/OS cannot create additional threads due to resource limits, native memory, or OS limits. |
| `OutOfMemoryError: Java heap space` | Unable to allocate an object on the Java heap as requested. |

Reading the exact error type helps select the right evidence: thread dumps and stack traces for stack overflow; thread count, process limits, and native memory for thread creation errors; heap dumps and GC logs for heap exhaustion.

## 8. JVM Stack, Heap, and Other Memory Areas

| Memory area | Scope | General contents | Example error or symptom |
|---|---|---|---|
| JVM stack | Per-thread | Frames, local variables, operand stack, and invocation state. | `StackOverflowError` |
| Java heap | Shared across threads | Objects and arrays. | `OutOfMemoryError: Java heap space` |
| Method area (specification concept) | Logically shared | Per-class structures, runtime constant pool, method/field data. | Class metadata exhaustion depending on implementation |
| Metaspace (HotSpot) | Native memory | Most class metadata in HotSpot. | `OutOfMemoryError: Metaspace` |
| Code Cache (HotSpot) | Native memory | Machine code compiled by JIT. | Warnings/impact when Code Cache is full |
| Other native memory | Per-process/thread | JNI allocations, direct buffers, native libraries, and JVM structures. | Native memory pressure |

The JVM Specification describes the JVM stack, heap, and method area at a logical level. Metaspace and Code Cache are HotSpot implementation details, not mandatory region names that every JVM must have.

### 8.1 A local reference does not mean the object is on the stack

A common misconception is thinking an object created inside a method resides on the JVM stack because its reference variable is a local variable. In reality, under the standard Java model, the reference sits in a local variable slot while the object is managed on the heap.

The JIT compiler may perform escape analysis and scalar replacement to avoid a physical object allocation in certain cases. This is a runtime optimization; it does not alter program semantics and is not a rule that every local object is allocated on the stack.

### 8.2 Private stacks do not automatically protect shared data

Two threads have separate local variable arrays, but if both local variables hold references to the same object, they can still read and write that object concurrently. Appropriate synchronization, volatile, locks, or concurrent structures are needed to guarantee visibility and atomicity under the Java Memory Model.

```java
class SharedCounter {
    int value;
}

SharedCounter shared = new SharedCounter();
// Thread A and Thread B can both hold references to shared.
```

Having references stored in separate frames does not prevent a race condition on `shared.value`.

## 9. The JIT Can Alter the Physical Representation of Frames

### 9.1 Specification frames and physical stack frames

A frame is the execution model that the JVM must preserve. When a method runs in the interpreter, the implementation may use structures close to the model frame. When JIT-compiled, the JVM may inline methods, keep variables in CPU registers, eliminate certain computations, or optimize physical frames.

For example, if `calculate()` calls a very small `add()`, the JIT may inline the body of `add()` into the machine code of `calculate()`. In that case, there is not necessarily a separate native stack frame corresponding to `add()` at runtime.

### 9.2 Deoptimization and stack frame reconstruction

The JIT can optimize based on assumptions gathered from runtime profiling. If an assumption no longer holds, the JVM can deoptimize and fall back to another execution tier. During this process, the JVM reconstructs the required Java state, including local variables and logical frames, to continue executing with correct semantics.

This is why Java stack traces can show inlined methods even when no separate machine frame existed at sampling time. Profiler tools may rely on debug/deoptimization metadata to map machine code back to Java methods.

### 9.3 Escape analysis and object allocation

The JIT can analyze whether an object escapes method scope. If the object does not escape and optimization conditions are met, the JVM may eliminate the allocation or replace the object with scalar values. This reduces heap and GC pressure, though it should not be viewed as a guarantee that the object will reside on the JVM stack.

## 10. Virtual Threads and Stacks in Modern JDKs

Since Java 21, virtual threads provide a way to create many concurrent tasks with lower overhead than platform threads in many workloads. Virtual threads still have their own execution state and logical stack, but they are not permanently bound to a single OS thread throughout their entire lifecycle.

In modern JDK virtual thread implementations, stacks are stored as stack chunks on the heap. When a virtual thread runs, it is mounted onto a carrier platform thread; when encountering certain blocking operations, it can unmount so the carrier can run other tasks. Therefore, you should not assume each virtual thread occupies a fixed native stack like a platform thread.

```mermaid
flowchart TD
    V1[Virtual thread A - stack chunks] --> C1[Carrier thread 1 when mounted]
    V2[Virtual thread B - stack chunks] --> C1
    V3[Virtual thread C - stack chunks] --> C2[Carrier thread 2 when mounted]
    C1 --> OS1[OS thread 1]
    C2 --> OS2[OS thread 2]
```

Many virtual threads can take turns executing on a limited pool of carrier threads. A virtual thread's stack can still grow with call depth and can encounter `StackOverflowError`; the difference lies in storage and scheduling, not the elimination of the frame concept.

## 11. Observing JVM Stacks and Frames at Runtime

### 11.1 Thread dumps

Thread dumps show the threads at capture time, their states, and their stack traces. On HotSpot, you can use:

```bash
jcmd <pid> Thread.print
```

Or:

```bash
jstack -l <pid>
```

When reading a thread dump:

- Read thread names and states such as `RUNNABLE`, `WAITING`, `TIMED_WAITING`, and `BLOCKED`.
- Trace the stack from the currently executing method back to callers.
- Look for repeated recursion of the same method or abnormal call chains.
- Check awaited/held monitors if deadlock is suspected.
- Compare multiple thread dumps over time to see whether threads are progressing or stuck.

### 11.2 Capturing stack traces from code

You can obtain a stack trace snapshot of the current thread:

```java
for (StackTraceElement frame : Thread.currentThread().getStackTrace()) {
    System.out.println(frame);
}
```

Or use `StackWalker` when traversing the stack with the modern API:

```java
StackWalker.getInstance().forEach(System.out::println);
```

This is a snapshot at the moment of invocation. Frames can change immediately afterward as the thread continues executing.

### 11.3 Inspecting local variables and bytecode

Thread dumps usually display class, method, file, and line numbers, but not necessarily all local variables. To inspect the local variable table and bytecode:

```bash
javap -c -l -v -p com.acme.Checkout
```

- `-c` prints bytecode.
- `-l` prints line number and local variable tables if present.
- `-v` prints `max_stack`, `max_locals`, constant pool, and StackMapTable.
- `-p` also shows private members.

### 11.4 Java Flight Recorder

JFR records runtime events over time, such as thread parks, monitor contention, CPU samples, allocations, and GC. JFR helps correlate a stack trace with timestamps of CPU spikes, lock contention, or allocation spikes. It complements thread dumps: a thread dump is a point-in-time snapshot, whereas JFR is a sequence of events/samples over an interval.

## 12. Practical Scenarios

| Symptom | Related mechanism | Investigation approach |
|---|---|---|
| `StackOverflowError` | Stack depth exceeded limit. | Read stack trace, locate recursion or overly deep call chain; check `-Xss` after understanding the cause. |
| Many `WAITING` threads | Frame waiting on a queue, condition, future, or monitor. | Inspect stack traces and the actor expected to signal or complete the task. |
| Thread `BLOCKED` for a long time | Waiting for a monitor owned by another thread. | Inspect monitor owner, thread dumps, and JFR monitor contention. |
| Heap grows even after method finishes | Object retained by a reference outliving the frame. | Use a heap dump to find the GC root and reference chain. |
| Unable to create more threads | Native stack limits or OS resources. | Check thread count, `-Xss`, native memory, and process/container limits. |
| Stack trace missing small methods | JIT may have inlined or optimized methods. | Cross-reference JFR/profiler and debug info; inspect reconstructed logical frames. |
| Two threads concurrently mutating an object | Shared references pointing to a heap object. | Check the Java Memory Model, synchronization, and concurrent structures. |

### Example: frame terminates while object remains alive

```java
class Registry {
    static final List<Object> CACHE = new ArrayList<>();

    static void createAndKeep() {
        Object value = new byte[10_000_000];
        CACHE.add(value);
    }
}
```

After `createAndKeep()` finishes, its frame is popped from the stack and the local variable `value` is no longer in a frame. However, the static field `CACHE` still holds a reference to the object, so the object remains reachable and the GC cannot reclaim it. This example demonstrates that an object's lifetime does not necessarily equal the lifetime of the frame that created it.

## 13. Key Takeaways

- Each thread has its own JVM stack; each Java method invocation creates a logical frame on that stack.
- A frame exists from the moment a method is called until it returns or terminates abruptly.
- A frame consists of a local variable array, an operand stack, and a reference to the runtime constant pool of the method's defining class.
- Instance methods typically have `this` at slot 0; static methods have no `this`. `long` and `double` occupy two slots in the local variable array model.
- The operand stack is bytecode's workspace; `max_stack`, `max_locals`, and StackMapTable support method verification.
- Returning pops the current frame and passes the result to the caller. Unhandled exceptions cause the JVM to unwind frames to search for a handler in callers.
- A reference inside a frame does not mean the object is on the stack. Objects are typically managed on the heap and can outlive frames.
- Private stacks do not prevent two threads from accessing the same heap object; synchronize according to the Java Memory Model.
- Deep recursion can cause `StackOverflowError`; `-Xss` affects platform thread stacks and should be tuned based on evidence.
- The JIT can inline methods and optimize physical frames; the JVM still preserves semantics and can reconstruct logical frames upon deoptimization.
- Virtual threads since Java 21 have private stacks under the Java model, but stack chunks are managed on the heap and virtual threads are not permanently bound to a single OS thread.
- Thread dumps, `StackWalker`, `javap`, and JFR are complementary tools for observing frames, bytecode, and thread activity.

When investigating a stack-related issue, trace the lifecycle of each invocation: which frame is active, which variables exist only within the frame, which references point to the heap, and whether the method exits by return or exception. This perspective helps distinguish stack overflow, object retention, lock contention, and concurrency bugs instead of lumping everything into a generic memory error.
