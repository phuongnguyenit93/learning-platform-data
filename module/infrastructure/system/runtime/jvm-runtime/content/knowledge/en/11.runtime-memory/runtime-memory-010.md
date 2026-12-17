# Limitations of Simple Heap/Stack Diagrams When Explaining Programs

The "local variables on the stack, objects on the heap" diagram is a useful introductory aid, yet it describes only part of Java's memory model. Treating this diagram as an exact map of how the JVM stores every value can lead to wrong conclusions about object placement, data lifetimes, allocation costs, garbage collection, or safety when multiple threads access data concurrently.

The JVM Specification (JVMS) defines runtime data areas at an abstract level. A concrete JVM such as HotSpot can organize them using different physical structures, and the JIT compiler can further optimize away variables or objects so they no longer exist in the form suggested by source code. Beyond the heap and stacks, there are also the method area, runtime constant pool, program counter, native memory, code cache, and GC structures.

This lesson belongs to the **Runtime Memory** chapter of module `RUNTIME_JVM_RUNTIME`. The goal is to understand what the heap/stack diagram explains, what it omits, and how to pick the right tools to verify actual runtime behavior when needed.

After this lesson, you will be able to:

- Distinguish the runtime data areas model in the JVMS from a concrete JVM's memory layout.
- Explain frames, local variables, the operand stack, and references at the bytecode level.
- Identify aliasing, object graphs, and the difference between variable scope and object lifetime.
- Explain why the JIT can inline methods, eliminate allocations, or scalar-replace objects.
- Distinguish the Java heap from native memory and understand the limits of `-Xmx`.
- Understand why heap/stack diagrams do not fully capture GC reachability, the Java Memory Model, or performance.
- Choose heap dumps, thread dumps, GC logs, JFR, NMT, or JOL for the question you need answered.

## 1. Where Are Simple Heap/Stack Diagrams Useful?

When learning Java, we often draw a stack frame holding local variables and a heap holding objects. For example:

```java
class User {
    String name;
}

static void greet() {
    int count = 1;
    User user = new User();
    user.name = "An";
}
```

A conceptual diagram might look like:

```text
Thread stack                         Java heap
┌────────────────────────┐           ┌──────────────────────────┐
│ greet() frame          │           │ User object              │
│                        │           │ name ────────────────────┼──┐
│ count = 1              │           └──────────────────────────┘  │
│ user ─────────────────┼─────────────────────────────────────────┘
└────────────────────────┘                                         │
                                                                    ▼
                                                            String object "An"
```

This diagram is helpful for illustrating several foundational ideas:

- A method invocation creates its own execution context for that call.
- Local variables can hold primitive values or references.
- A reference can point to an object created on the heap.
- Objects can contain references to other objects, forming an object graph.
- Multiple references can point to the same object.

However, this is a **teaching model**, not a snapshot of real memory addresses. The JVMS neither requires every local variable to sit in a physical RAM region called the stack nor requires every object instantiated in source code to always have a separate surviving heap block at runtime.

## 2. Which Runtime Data Areas Does the JVM Define?

The JVMS describes runtime data areas to define execution behavior. Some areas are shared across threads, while others belong to individual threads.

```mermaid
flowchart TB
    subgraph Shared[Shared across threads]
        H[Heap: objects and arrays]
        M[Method area: class metadata at logical level]
        C[Runtime constant pools]
    end
    subgraph T1[Thread A]
        P1[PC register]
        S1[JVM stack: frames]
        N1[Native method stack, if separate]
    end
    subgraph T2[Thread B]
        P2[PC register]
        S2[JVM stack: frames]
        N2[Native method stack, if separate]
    end
    S1 --> H
    S2 --> H
    M --> C
```

This is a logical diagram per the JVMS. How a JVM implements these areas, their physical placement, and optimizations can vary.

### 2.1. Heap

The heap is a runtime data area shared among threads, where the JVMS specifies allocation for class instances and arrays. The heap is managed by the garbage collector or memory management mechanism of the specific JVM. Heap capacity may expand/shrink within configured limits and environmental resources.

The heap is not a "static warehouse of immutable-address objects." Objects are created, become reachable or unreachable, can be relocated by the collector, and memory of dead objects can be reused. An object's physical address is not part of the Java language contract.

### 2.2. JVM stack and frames

Each thread has a logical JVM stack. On each method invocation, the JVM creates a frame for that call. In the JVMS model, a frame has three key components:

- **Local variables array:** holds parameters and local variables by slot.
- **Operand stack:** where bytecode pushes and pops operands during computations and calls.
- **Run-time constant pool reference:** links the frame to the current class's constant pool to support dynamic linking.

In the execution model, a frame exists for the duration of the method call. When the method finishes normally or abruptly, the frame is popped from the logical stack. Do not infer, however, that all corresponding data always sits inside a physical stack block matching the drawing; interpreters and JIT compilers can use different representations.

### 2.3. PC register

Each thread has a PC register in the JVMS model. While executing a Java method, it represents the address of the currently executing bytecode instruction or equivalent position. When executing a native method, the PC value under the JVMS is undefined in that same sense.

The PC register is not a Java variable that a program can read directly. It is part of the execution state managed by the JVM.

### 2.4. Method area and runtime constant pool

The method area is a logical region used to store per-class structures, such as metadata for classes, methods, fields, bytecode, and runtime constant pools. The runtime constant pool is the runtime representation of a class file's constant pool, holding literals and symbolic references needed for resolution.

The JVMS does not require the method area to occupy a specific physical RAM region. In modern HotSpot, most class metadata is managed in **Metaspace**, which uses native memory; class metadata is not simply part of the Java heap. Some class-related data, such as `java.lang.Class` objects (class mirrors), are heap objects. Thus, saying "all class info lives in the heap" or "everything about a class lives in Metaspace" is overly simplistic.

### 2.5. Native method stacks

The JVMS describes native method stacks to support native methods. A JVM may use a separate native stack, share structures with the JVM stack, or avoid separating regions the same way. Details like platform stack size and thread allocation depend on implementation, operating system, and configuration.

## 3. Local Variables Do Not Mean "Values Always Sit on the Stack"

In source code, a local variable is a name bound to a value within a method or block scope. At the bytecode level, the local variables array is a frame structure. Under the interpreter, the JVM may represent values in frame slots. Once JIT-compiled, values can reside in CPU registers, be recomputed when needed, or be eliminated entirely if no longer required.

For example:

```java
static int add(int left, int right) {
    int result = left + right;
    return result;
}
```

Bytecode may use local variable load/store instructions and an add operation. Optimized machine code, however, may simply add two registers and return the result without creating separate physical memory slots for `left`, `right`, and `result`.

Key points to remember:

- Primitive locals and reference locals both belong to logical frame state.
- Primitive fields reside inside their containing object or class storage, not on the stack merely for being primitive.
- Local variables can be kept in registers or optimized away if the compiler proves it safe.
- A debugger might not display a local at every point in JIT-compiled code because the variable was optimized away or lacks a stable physical location.
- `long` and `double` occupy two consecutive slots in the JVMS local-variable array model, though physical layout depends on implementation.

Therefore, "primitives live on the stack" is not a universal rule for all primitives. Storage depends on whether the variable is a local, instance field, array element, static field, or optimized machine-code value.

## 4. A Reference Is Not the Object Itself

Given:

```java
User first = new User();
User second = first;
second.name = "Binh";
```

`first` and `second` are two reference variables. After assignment, both represent the same reference to the same object. Mutations through `second` are observed when reading through `first`.

```text
Frame / local state                 Object graph
┌──────────────────────┐            ┌──────────────────────┐
│ first ───────────────┼───────────►│ User                 │
│ second ──────────────┼───────┐    │ name = "Binh"        │
└──────────────────────┘       └───►└──────────────────────┘
```

Two references can alias the same object. This matters when reading code, analyzing mutations, and diagnosing data races.

### 4.1. A reference is not a Java-guaranteed address

At the language level, a reference is a value used to access an object. Java provides no pointer arithmetic and does not guarantee a reference is a raw native address. The JVM may use compressed ordinary object pointers (compressed oops), handles, or another internal representation.

On certain 64-bit configurations, HotSpot can represent references using compressed oops to reduce footprint. Enablement, applicable heap limits, and decoding depend on the JVM, architecture, heap size, and configuration. Never write programs assuming a reference always takes exactly 4 or 8 bytes.

### 4.2. An object graph can have multiple reference paths

An object can be kept alive by multiple reference paths: local variables across threads, fields of other objects, static state, JNI global references, or other GC roots. Clearing one local variable does not make the object immediately unreachable if another reference path remains.

For example:

```java
static User cached;

static void createUser() {
    User local = new User();
    cached = local;
}
```

After `createUser()` returns, its frame and variable `local` are gone. Yet the `User` object remains reachable via `cached`, so it cannot be collected simply because the method ended.

## 5. Actual Object Layout Is Not Guaranteed by Java Diagrams

Diagrams commonly draw an object as a box containing fields. That drawing clarifies data relationships, yet it says nothing exact about how many bytes an object occupies or at which offsets fields reside.

In HotSpot, an object typically comprises components such as:

- **Object header:** holds the mark word and class pointer metadata depending on the concrete layout.
- **Instance fields:** the object's field data, including inherited fields arranged by the JVM.
- **Padding/alignment:** padding bytes to satisfy alignment requirements or layout optimizations.

Arrays additionally contain a header and length metadata followed by elements. Actual layout depends on JVM, version, CPU architecture, compressed class pointers, alignment, and runtime flags.

For instance, two classes with the exact same number of Java fields can have different object sizes because:

- Field types differ and have different alignment requirements.
- Object headers differ across configurations.
- Fields can be reordered by the JVM per implementation rules.
- Padding is inserted to align objects.
- Compressed oops or compressed class pointers change footprint.

Never compute exact object size by multiplying "field count × primitive type bytes." If you need exact numbers, measure on the target JVM and architecture.

### 5.1. Using JOL to inspect layout

Java Object Layout (JOL) is a library tool for inspecting object layouts on a live JVM. Illustrative example:

```java
import org.openjdk.jol.info.ClassLayout;

User user = new User();
System.out.println(ClassLayout.parseInstance(user).toPrintable());
```

JOL reports the layout used by the runtime in that measurement environment. Output may differ on another JDK, architecture, or flag set. This is an implementation observation, not a Java language or JVMS guarantee.

## 6. The JIT Can Make Objects in Diagrams Disappear

Source code may instantiate an object, yet the JIT does not necessarily allocate a physical object if it can prove the optimization preserves observable behavior.

Key techniques:

- **Inlining:** replacing a method call with the callee's body at the call site, enabling inter-procedural optimizations.
- **Escape analysis:** analyzing whether an object escapes its local usage scope.
- **Scalar replacement:** if an object needs no distinct identity, the JIT can replace the object with independent field values.
- **Dead-code elimination:** removing computations or allocations that do not affect observable outcomes.
- **Lock elimination/coarsening:** in certain cases, the JIT can eliminate or merge lock operations when proven safe.

For example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

On a JIT-optimized execution path, `Point` can be scalar-replaced: the JVM keeps `x` and `y` as separate values without allocating a full `Point` object on the heap. This is an optimization capability, not a guarantee that every non-escaping object is eliminated in every JVM version.

### 6.1. Escape analysis does not mean "objects are always moved to the stack"

A common but inaccurate explanation is: "If an object does not escape the method, the JVM allocates it on the stack." On HotSpot, escape analysis usually enables the JIT to eliminate the allocation or replace the object with scalar values; do not assume the object was turned into a block on the stack.

If the object escapes the method:

```java
static Point create(int x, int y) {
    return new Point(x, y);
}
```

the caller receives the reference, so the object must continue existing under Java semantics. Even then, the JIT can inline `create` and optimize its usage in the caller if it proves the object needs no physical identity across that boundary.

### 6.2. Why might a heap dump not reflect every `new`?

A heap dump contains objects present on the heap at dump time as recorded by the runtime. An allocation eliminated or scalar-replaced by the JIT will not necessarily appear as a distinct object. Therefore, the number of `new` invocations in source code does not necessarily match the object count in a heap dump or physical allocations.

## 7. Allocations May Go Through a TLAB

In HotSpot, a common allocation optimization is the **Thread-Local Allocation Buffer (TLAB)**. A TLAB is a small region inside the Java heap dedicated to one thread. When the thread creates eligible small objects, the JVM can allocate by bumping a pointer inside the TLAB instead of contending on a shared allocation structure.

Key points:

- A TLAB is not a private heap separate from the Java heap.
- Objects allocated in a TLAB are still Java heap objects and remain managed by the GC.
- When a TLAB fills up, the thread can acquire a new TLAB or fall back to another allocation path.
- Not every allocation uses a TLAB; large objects or special cases can use other allocation paths.

Thus, the "shared heap" diagram remains accurate at the JVMS level, while omitting per-thread fast allocation buffers inside the implementation.

## 8. Garbage Collection Does Not Look Only at Local Variables

The GC determines object reachability from the set of GC roots and the reference graph. Stack frames are one source of references, yet not every reference appearing in source code is a root at every instant.

Common GC root sources in HotSpot include:

- Live references in stacks/registers of running threads.
- Static references and data attached to live class loaders.
- JNI global references and certain runtime handles.
- Objects/runtime structures held as roots by the JVM, such as monitors or thread management structures depending on the case.
- References in compiled code described by metadata/stack maps at safepoints.

The exact root set and scanning mechanics are collector/implementation details. Do not treat a simple stack diagram as the complete GC root graph.

### 8.1. Variable scope and eligibility for collection are separate matters

```java
static Object retained;

static void work() {
    Object value = new Object();
    retained = value;
}
```

When `work()` returns, `value` leaves scope and the frame vanishes. The object remains reachable from `retained` and therefore stays alive.

Conversely:

```java
static void work() {
    Object value = new Object();
    use(value);
    value = null;
}
```

If no other reference path exists, the object can become unreachable after its last use. However, GC collection timing is not guaranteed to coincide with leaving variable scope or assigning `null`.

The JIT may also determine a local reference is dead before the end of its lexical scope. Consequently, a local may stop being a GC root even while still in source-code scope. That is why stack traces, heap dumps, and debuggers must be understood in light of timing, safepoints, and runtime optimizations.

### 8.2. Reference types complicate the object graph

Java provides `SoftReference`, `WeakReference`, `PhantomReference`, and `ReferenceQueue`. They carry distinct reachability and handling semantics, unlike ordinary strong references.

- Strong references keep objects reachable under standard rules.
- Weak references do not prevent an object from being collected once only weakly reachable.
- Soft references have handling policies depending on memory pressure and implementation.
- Phantom references support post-reachability tracking under matching rules; they cannot be used to retrieve the object like strong references.

A diagram drawing plain arrows without noting reference strength can mislead readers about when an object becomes eligible for reclamation.

## 9. The Heap Is Not the Entire Memory of a Java Process

A Java application uses both the Java heap and native memory. `-Xmx` only caps the maximum Java heap size; it does not cap the process's total resident memory or virtual memory.

Other memory regions/sources can include:

| Region/source | Purpose | Inside the Java heap? |
|---|---|---:|
| Metaspace on HotSpot | Class metadata | No; uses native memory. |
| Thread stacks | Platform thread stacks | Typically native memory managed by JVM/OS. |
| Code Cache | JIT-compiled machine code | No; uses a separate native memory area. |
| Direct ByteBuffer | Off-heap data buffers | Payload sits off-heap; wrapper object sits on-heap. |
| JNI/native libraries | Memory allocated by native code | Not necessarily managed directly by GC. |
| GC structures | Remembered sets, mark bitmaps, region metadata, and collector structures | Mostly native/internal memory depending on collector. |
| Class mirrors | `java.lang.Class` objects representing classes | Heap objects in HotSpot. |

Consequently, a process can be killed by the OS for exceeding container limits or exhausting native memory even before the Java heap reaches `-Xmx`.

### 9.1. High-level view of the memory budget

A mental estimation model:

```text
Process memory / container limit
├── Java heap (bounded by -Xmx, plus commitment behavior)
├── Metaspace and class metadata
├── Code cache
├── Platform thread stacks
├── Direct buffers and other off-heap data
├── GC/JIT/JVM native structures
└── Native libraries, agents, allocator overhead and mappings
```

This is not an exact additive formula for RSS: reservation, commitment, shared mappings, and OS accounting can vary. Yet it illustrates why inspecting heap usage alone cannot explain total process memory.

### 9.2. What do `-Xmx`, `-Xms`, and `-Xss` control?

| Option | Primary scope | What not to infer |
|---|---|---|
| `-Xms` | Initial/starting heap size per JVM. | Not the total RAM the process will consume. |
| `-Xmx` | Maximum JVM heap limit. | Not a limit on native memory or RSS. |
| `-Xss` | Stack size per platform thread per implementation. | Not Java heap size or a simple cap for all virtual threads. |
| `-XX:MaxMetaspaceSize` | Metaspace limit on HotSpot. | Does not bound all native memory. |

When spawning many platform threads, native stacks can become a major share of the memory budget. Maximum thread count also depends on OS limits, virtual address space, stack reservation/commit behavior, and native memory.

## 10. Platform Threads and Virtual Threads Complicate Stack Diagrams

With platform threads, the JVM usually backs each Java thread with an OS thread. The thread has execution state, a PC, and a stack; OS/JVM native stacks can be allocated per configuration.

With virtual threads (standardized in Java 21), millions of tasks can be represented by lighter virtual threads than platform threads. In HotSpot, a virtual thread is mounted onto a carrier platform thread while running and can unmount when parked at supported points. Virtual thread stacks are managed as stack chunks on the heap rather than dedicating a fixed native stack like platform threads.

This shows that the word "stack" can refer to a logical execution structure rather than necessarily a fixed native memory region. Identify thread type and JVM version before interpreting memory footprint.

## 11. Heap/Stack Diagrams Do Not Describe the Java Memory Model

Heap/stack diagrams show logical placement and references, yet do not fully depict how threads observe data mutations. The Java Memory Model (JMM) defines visibility, ordering, and happens-before relationships.

For example:

```java
class Counter {
    int value;
}

Counter shared = new Counter();
```

If two threads access `shared.value` with at least one write and without proper synchronization, the program can suffer a data race. Having the `shared` reference inside each thread's local variable does not make the object private: both locals can point to the same heap object.

### 11.1. Local references do not guarantee thread-confined objects

```java
static Counter shared;

static void startWork() {
    Counter local = new Counter();
    shared = local;
}
```

Initially `local` is a local reference, but once assigned to `shared`, the object can be accessed by another thread. "Variable on the stack" does not mean "object belongs exclusively to that thread."

### 11.2. Happens-before

Mechanisms that establish happens-before relationships include:

- Unlocking a monitor happens-before the next lock on that same monitor.
- Writing to a `volatile` field happens-before a subsequent read of that same field under JMM rules.
- Actions before calling `Thread.start()` happen-before actions in the newly started thread.
- Actions inside a thread happen-before another thread completes a successful join on that thread.

Simple memory diagrams do not display these relationships. When investigating concurrency bugs, read synchronization code, identify data races, and apply the JMM; you cannot draw conclusions merely by sketching heap arrows.

## 12. What Simple Diagrams Commonly Omit

| Simplistic drawing | What can be missed or misunderstood |
|---|---|
| Primitives always sit on the stack. | Primitives can be fields, array elements, static state, or registers after JIT. |
| Every `new` produces a clearly existing heap box. | The JIT can eliminate allocations, inline, or scalar-replace objects. |
| Objects sit at fixed heap addresses. | The GC can move objects; references are not Java-guaranteed physical addresses. |
| When a local exits scope, the object dies. | The object may remain reachable via fields, static state, other threads, or JNI. |
| Each thread has only one simple stack. | There are PC registers, frames, native stacks, TLABs; virtual threads have stack chunks depending on implementation. |
| The heap is the Java process's entire memory. | Metaspace, code cache, stacks, direct buffers, and native libraries use off-heap memory. |
| Every reference arrow is identical. | Weak/soft/phantom references have different semantics from strong references. |
| Two threads have separate locals so they do not contend on data. | Two local references can point to the same object; the JMM governs visibility/ordering. |
| Object bytes equal the sum of field types. | Headers, alignment, padding, compressed references, and field layout alter footprint. |
| Heap dumps show every object ever created. | Heap dumps only capture heap state at dump time; optimized-away allocations do not appear. |

## 13. Choosing the Tool for the Question

No single tool reveals all of JVM memory. Start from the question.

| Question | Appropriate tool | What the tool reveals |
|---|---|---|
| Which objects occupy the heap? | Heap dump, `jcmd GC.class_histogram` | Class histogram, object graph, retained size, and paths to GC roots. |
| Why has an object not been collected? | Heap dump and dominator/retained-path analysis | Reference paths keeping the object reachable. |
| Is the heap filling up or GC running constantly? | GC logs, `jcmd GC.heap_info`, JFR | Heap occupancy, pauses, allocation/collection events, and trends. |
| Which lock is a thread waiting on or holding? | Thread dump, `jcmd Thread.print`, JFR | Stack traces, monitors/synchronizers, and thread state at capture time. |
| Where is native memory allocated? | Native Memory Tracking (NMT), `jcmd VM.native_memory` | Categories of native allocations tracked by HotSpot. |
| Which classes are loaded or retaining a loader? | `jcmd VM.classloaders`, class-loading logs, JFR, heap dump | Class loaders, class counts, and reference chains retaining loaders. |
| How many bytes is an object's actual layout? | JOL | Layout for the running JVM/architecture/flags. |
| Did the JIT inline or eliminate an allocation? | JFR, compiler logs, assembly/disassembly tools | Runtime compilation and optimization info; interpret per version. |

### 13.1. Heap histograms and heap dumps

```bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Histograms report instance counts and total bytes per class as provided by the tool. Heap dumps allow analyzing the object graph, dominators, and retained references. Heap dumps can be large, I/O-intensive, and impact application latency; choose capture timing carefully.

Heap dumps are not tools for measuring total native memory. If suspecting direct buffers or native allocations, add NMT, JFR, or OS tools.

### 13.2. GC and JFR

On HotSpot, enable unified GC logging via:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

JFR can record allocations, GC, thread parks, lock contention, class loading, and many other events depending on configuration. JFR is typically effective for correlating allocation/GC timing with stack traces and thread behavior.

### 13.3. Native Memory Tracking

NMT can be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then query:

```bash
jcmd <pid> VM.native_memory summary
```

NMT introduces overhead and tracks only the native memory categories instrumented by HotSpot; it does not necessarily cover every allocation from third-party native libraries or every OS mapping. To compare over time, use `baseline` and `summary.diff` when supported by the runtime.

## 14. Practice Exercise: Same Source Code, Multiple Memory Views

Create the program:

```java
public class MemoryPicture {
    static Object retained;

    static final class Box {
        int value;
        Box(int value) {
            this.value = value;
        }
    }

    static int localOnly(int value) {
        Box box = new Box(value);
        return box.value + 1;
    }

    static void retain() {
        Box local = new Box(42);
        retained = local;
    }

    public static void main(String[] args) {
        System.out.println(localOnly(10));
        retain();
        System.out.println(((Box) retained).value);
    }
}
```

### Step 1: Draw the source-level model

Draw the frame of `localOnly()` containing local `value` and reference `box`; object `Box` has field `value`. This model helps understand references and fields.

### Step 2: Compare local-only vs. retained object

`localOnly()` does not expose reference `box` externally. The JIT may optimize away the allocation on hot paths, though this is not guaranteed across every run. `retain()` assigns the reference to static field `retained`, giving the object a reachable path from static state after the frame exits.

### Step 3: Observe bytecode and runtime

```bash
javap -c -p MemoryPicture
```

Read the instructions for object creation, field access, and static assignment. Then run the application with JFR or an allocation profiler to observe actual allocations. Compare interpreted/warm-up behavior against JIT-compiled paths if your environment permits.

### Step 4: Observe the heap

Run the application long enough to attach with `jcmd`, then capture a class histogram or heap dump. Locate `MemoryPicture$Box` and verify the instance remains reachable via static field `retained`.

### Step 5: Observe native memory

Re-run with `-XX:NativeMemoryTracking=summary`, collect `VM.native_memory summary`, and compare against heap usage. Do not expect the sum of NMT categories to equal exact RSS; record tools and measurement methods clearly.

### Observation table

| Observation | Source-level model | Runtime data to verify |
|---|---|---|
| `Box` in `localOnly()` | Has `new Box(value)` statement. | The JIT may retain the allocation or optimize it away/scalar-replace it. |
| `Box` in `retain()` | Reference assigned to static field. | Object remains reachable via static state after method returns. |
| Local `box`/`local` | Variables inside method scope. | May sit in logical frame, register, or no longer be retained after optimization. |
| Heap usage | Diagram shows one `Box` object. | Heap dump only shows objects physically existing at dump time. |
| Process memory | Diagram does not depict it. | Must measure heap, native memory, thread stacks, code cache, and other sources. |

## 15. How to Draw Memory Diagrams More Accurately

When using a diagram to explain a program, explicitly state which layer it depicts.

### 15.1. Source-level diagrams

Goal: explain variables, aliasing, object graphs, and data flow. Label edges "reference" rather than "physical address," indicate multiple references pointing to the same object, and distinguish fields from locals.

### 15.2. JVMS-level diagrams

Goal: explain the PC register, JVM stack, frames, local variables, operand stack, method area, runtime constant pool, and heap. Explicitly state these are logical specification regions, not HotSpot physical layout.

### 15.3. Implementation-level diagrams

Goal: analyze a specific HotSpot environment. Record JDK build, OS, architecture, collector, flags, compressed oops, Metaspace, code cache, TLABs, and thread types. Use JOL, NMT, JFR, heap dumps, or OS tools to gather data.

### 15.4. Concurrency-level diagrams

Goal: explain multi-thread interactions. Draw shared objects, references from each thread, locks/volatile/atomics, and happens-before relationships. Never use "variable is on a private stack" as proof an object cannot be shared.

A good diagram should carry a title or caption such as:

- "Logical model of one method invocation."
- "Conceptual object graph, not to memory scale."
- "HotSpot JDK 21, 64-bit, G1, post-warmup state."
- "References and happens-before relationships between two threads."

## 16. Conclusions You Should Not Draw from Diagrams Alone

| Hasty conclusion | Why evidence is insufficient |
|---|---|
| "This object definitely sits on the heap because code has `new`." | The JIT can optimize away allocations; observe runtime allocations. |
| "Variable exited scope so the object was GC'd." | The object may remain reachable from another reference path. |
| "Object size equals the sum of its fields." | Headers, alignment, padding, and compressed references also apply. |
| "Heap has free space so the process cannot OOM." | Native memory, Metaspace, direct buffers, thread creation, or container limits can still run out. |
| "Each thread has private locals so data is safe." | Local references can point to the same object; the JMM and synchronization govern visibility/ordering. |
| "One thread corresponds to one fixed native stack." | Virtual threads and specific implementations have different stack models. |
| "Heap dump didn't show the object so code never created it." | The object may have been collected or its allocation optimized away prior to the dump. |
| "Setting `-Xmx` suffices to cap container memory." | `-Xmx` only caps the Java heap, not total process memory. |

## 17. Self-Check

**Scenario 1:** A method creates `User user = new User()` and returns it. When the frame ends, is the object necessarily collected by GC?

**Hint:** No. If the caller keeps the returned reference or the object was stored elsewhere, it remains reachable.

**Scenario 2:** A primitive `int` is a field of an `Account` object. Can we say it resides on the stack because it is a primitive?

**Hint:** No. The field belongs to the object's layout; data type does not dictate that a variable is always on the stack.

**Scenario 3:** The JIT optimizes a local object via scalar replacement. Does a heap dump necessarily contain that object?

**Hint:** No. There may be no distinct physical object to appear in the heap dump.

**Scenario 4:** Two threads have separate local references pointing to the same `Map`. Can a data race occur?

**Hint:** Yes. The `Map` object is shared; synchronization or a thread-safe structure matching usage is required.

**Scenario 5:** Java heap usage is only 60% of `-Xmx`, yet the container gets OOMKilled. What should be inspected?

**Hint:** Native memory, thread stacks, Metaspace, direct buffers, code cache, native libraries, and container memory limits.

**Scenario 6:** Can you use a heap dump to deduce the exact byte size of an object across all JVMs?

**Hint:** No. Layout depends on implementation; use JOL on the target runtime to observe concrete object layout.

**Scenario 7:** Does assigning `local = null` guarantee GC runs immediately?

**Hint:** No. It only removes one reference; the object becomes eligible for collection only when no matching strong-reachable path remains and GC chooses to run.

## Conclusion

Heap/stack diagrams are strong introductory teaching tools, not physical maps of the JVM. The JVMS defines logical data areas; implementations determine organization, allocation, and optimizations. References can alias, objects can outlive frames, the JIT can eliminate allocations, GC relies on reachability from multiple root types, and Java processes use multiple native memory sources outside the heap. Whenever drawing conclusions about footprint, allocations, GC, or concurrency, clarify the question, model layer, and runtime version, then verify using heap dumps, GC logs, thread dumps, JFR, NMT, or JOL.
