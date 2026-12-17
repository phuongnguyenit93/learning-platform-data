# Distinguishing the JVMS Logical Model from Physical Memory Layout

The *Java Virtual Machine Specification (JVMS)* describes runtime data areas to define how Java programs are executed. Areas such as the JVM stack, heap, method area, and runtime constant pool form a **logical model**: they specify what data must exist and what behavior the JVM must guarantee. The specification does not require every JVM to place each component into a fixed physical address range or use the exact same internal structures.

When analyzing a Java process, separate two questions. The first question is: "according to the JVMS, which runtime area do these data and behaviors belong to?" The second question is: "which structures and memory does the JVM in use, such as HotSpot, employ to implement that area?" Conflating these two questions easily leads to false conclusions—such as assuming every object always occupies a dedicated physical region on the heap, every stack frame corresponds one-to-one with a native frame, or the method area is literally a region named `Metaspace` on every JVM.

This lesson belongs to the **Core Architecture** chapter of the RUNTIME_JVM_RUNTIME module. The focus is reading the JVMS model accurately, recognizing implementation differences, and selecting the right tools to observe heap, stack, class metadata, and native memory.

After this lesson, you will be able to:

- List the runtime data areas in the JVMS and distinguish shared areas from per-thread areas.
- Explain the primary data stored in the JVM stack, frames, heap, method area, and runtime constant pool.
- Distinguish semantic requirements of the specification from physical memory layout details of a specific JVM.
- Describe common mappings in HotSpot such as the Java heap, Metaspace, code cache, and native thread stacks.
- Understand why JIT, inlining, and escape analysis mean logical frames or objects do not necessarily have a one-to-one physical counterpart.
- Select heap dumps, thread dumps, GC logs, JFR, and Native Memory Tracking to verify hypotheses.

## 1. Logical Model and Physical Layout Are Two Different Description Layers

The JVMS defines an abstract virtual machine. The specification states what behavior the JVM must exhibit, how bytecode is interpreted, and what capabilities the runtime data areas must provide. An implementing JVM may choose data structures, allocation algorithms, memory management approaches, and code optimizations tailored to its platform.

For example, the JVMS mandates that each method invocation has a logical frame on the executing thread's JVM stack. The frame holds local variables, an operand stack, and a reference to the current class's runtime constant pool. That does not mean every JVM must allocate identical C/C++ structs or that every logical frame occupies a native stack block with the same layout.

Similarly, the JVMS describes the heap as the runtime data area where class instances and arrays are allocated according to the virtual machine model. A JVM may use TLABs, multiple heap zones, regions, different collectors, and optimizations to implement allocation. Those details do not alter the Java semantics observable by the program.

### Do Not Confuse the JVMS with the Java Memory Model

Two similarly named concepts address two different problems:

| Concept | Core Question |
|---|---|
| **JVMS runtime data areas** | Which logical data areas does the JVM need to execute class files and methods? |
| **Java Memory Model (JMM)** | How do threads observe each other's memory reads and writes; how are happens-before relationships and the legality of concurrent optimizations defined? |

The JVMS helps explain stacks, heap, frames, the method area, and constant pools. The JMM helps explain visibility, ordering, `volatile`, `synchronized`, data races, and happens-before. Investigating a concurrency bug may require both, but you should not use a runtime data area diagram to directly deduce all cross-thread visibility rules.

## 2. Runtime Data Areas According to the JVMS

The JVMS divides runtime data areas into areas shared among threads and areas attached to individual threads. The following diagram shows logical relationships, not a physical memory address map of a HotSpot process.

```mermaid
flowchart TB
    subgraph Shared[Shared among threads]
        H[Heap\nInstances and arrays]
        M[Method area\nPer-class structures, methods, fields]
        R[Runtime constant pool\nOne pool per class/interface]
        M --> R
    end
    subgraph T1[Thread A]
        P1[PC register]
        S1[JVM stack]
        F1[Current frame\nLocals + operand stack + pool reference]
        S1 --> F1
    end
    subgraph T2[Thread B]
        P2[PC register]
        S2[JVM stack]
        F2[Current frame]
        S2 --> F2
    end
    N1[Native method stack if implemented]
    N2[Native method stack if implemented]
```

| Runtime Data Area | Scope in JVMS Model | Role |
|---|---|---|
| PC register | Per-thread | Holds the address or position of the current JVM instruction for an executing method. |
| JVM stack | Per-thread | Holds frames of active method invocations on the thread. |
| Heap | Shared | Runtime area used for class instances and arrays. |
| Method area | Shared | Stores per-class structures, method and field data, and runtime constant pools. |
| Runtime constant pool | Per class/interface; logically part of method area | Contains constants and symbolic references supporting linking, resolution, and execution. |
| Native method stack | Per-thread if supported/implemented by JVM | Supports execution of native methods; may be organized in a JVM-specific manner. |

These areas are components of the specification model. They are not required to map to separate physical regions with identical names or be managed by the same allocator in every JVM.

## 3. Per-Thread Areas

### 3.1. PC Register

Each thread has its own PC register. When a thread is executing a Java method, the PC register represents the location of the current JVM instruction. If the thread is executing a native method, the value of the PC register in the JVMS model is undefined.

The PC register models how a thread can pause at an instruction and resume later. It is not a global program counter shared across the entire JVM. Each thread has an independent execution stream and therefore needs its own instruction position.

### 3.2. JVM Stack and Stack Frame

Each thread has its own JVM stack. The stack stores frames; each frame corresponds to one method invocation. When a method is invoked, a new frame is created for that call. When the method returns normally or terminates abruptly due to an exception not handled in the frame, the frame is popped from the stack.

A frame in the JVMS model has three main components:

1. **Local variables:** an array of slots holding parameters and local variables used by bytecode. For instance methods, the first slot typically holds `this`; `static` methods have no `this` slot. `long` and `double` occupy two consecutive slots in the local variable model.
2. **Operand stack:** an operand stack used by bytecode to compute, pass arguments, and receive results. Instructions such as `iload`, `iadd`, `invokevirtual`, and `ireturn` operate on this stack.
3. **Runtime constant pool reference:** allows the frame to access constants and symbolic references of the class containing the executing method.

`max_locals` and `max_stack` in a method's `Code` attribute provide the maximum sizes required for local variables and the operand stack in the bytecode model. This is metadata for bytecode verification and execution, not a guarantee of how many bytes of native memory a frame will occupy.

Example:

```java
class OrderService {
    int calculate(int quantity, int price) {
        int total = quantity * price;
        return total;
    }

    static int normalize(int value) {
        return Math.max(value, 0);
    }
}
```

In the frame of `calculate`, `this` and the parameters occupy slots in local variables; multiplication uses the operand stack to pop two operands and push the result. The frame of `normalize` has no `this`. When `calculate` invokes another method, the caller frame remains on the stack holding the state needed to resume after the call.

The JVM stack may have a fixed limit or expand depending on implementation. If a thread needs a stack deeper than allowed, the JVM can throw `StackOverflowError`; if the stack cannot be allocated or expanded under specification conditions, `OutOfMemoryError` may occur. Options such as `-Xss` are parameters of specific JVMs like HotSpot, not mandatory parameters with identical physical meaning in every implementation.

### 3.3. Native Method Stack

The native method stack supports native methods, typically code written in C/C++ via JNI or equivalent native mechanisms. The JVMS allows a JVM to implement the native method stack in a manner suited to the platform; some JVMs may use a separate native stack, while others integrate management with the thread's stack.

Therefore, when inspecting a thread dump or native memory report, do not assume the boundary between Java frames and native frames is always a simple, fixed memory partition. A thread can pass through Java code, into native code, and back into Java code within a single execution chain.

## 4. Shared Areas

### 4.1. Heap

In the JVMS model, the heap is shared among threads and used to allocate class instances and arrays. The heap is created at JVM startup; memory reclamation for unreferenced objects may be performed by a garbage collector.

Because the heap is shared, multiple threads can hold references to the same object. Concurrent access rules and visibility of changes are governed by Java semantics and the JMM; an object residing on the heap does not by itself guarantee thread-safe access.

The heap in the specification does not mandate a single generational layout. One collector may use young/old generations, another may use regions, and exact partitioning and algorithms are implementation details. When reading GC logs, know the active collector and JVM version before interpreting region names or events.

### 4.2. Method Area

The method area is a shared logical area storing per-class structures such as the runtime constant pool, field and method data, and code for methods and constructors. The JVMS describes the method area as logically part of the heap, while not forcing implementations to use the same allocation, collection, or compaction mechanisms as the object storage area.

The key point is that **the method area is a specification concept**, not the name of a physical region every JVM must possess. One implementation may place class metadata in native memory; another may choose different structures while still conforming to JVMS semantics.

### 4.3. Runtime Constant Pool

Each class or interface has a corresponding runtime constant pool. This pool is constructed from the class file's constant pool when the class or interface is created by the JVM. It holds literal constants, type information, and symbolic references to classes, fields, methods, or call sites.

Symbolic references may be resolved into more direct references during linking or on demand, as permitted by the specification. The runtime constant pool supports dynamic linking: bytecode can reference members by pool index rather than embedding fixed physical memory addresses.

Do not equate the runtime constant pool with every internal cache the JVM uses to speed up access. For example, an implementation may maintain resolved caches or auxiliary structures; those structures are implementation details.

## 5. Mapping to a Concrete Implementation: HotSpot Example

HotSpot is a widely used JVM implementation. The table below gives a common high-level mapping to aid reading diagnostic tools. This is an implementation example, not a JVMS requirement; names, layouts, and details can vary by version, architecture, flags, and configuration.

| Logical Component in JVMS | Implementation Example in HotSpot | Key Thing to Remember |
|---|---|---|
| Heap | Java heap containing objects and arrays; typically partitioned into zones/regions managed by the collector. | This is the area heap dumps and GC logs focus on observing. |
| Method area | Most class metadata resides in Metaspace, managed using native memory. | Metaspace is a HotSpot term, not a standard name in the JVMS. |
| Runtime constant pool | Constant pool metadata and related structures managed alongside class metadata; some resolved reference data may live in auxiliary heap objects. | Do not assume the entire physical pool resides in a single Java array. |
| JVM stack / frame | Platform thread stack holding interpreter, compiled, and native frames by internal convention. | Frame layout depends on architecture and compilation state. |
| PC register | Execution state maintained in runtime/CPU according to implementation. | Not necessarily a memory cell viewable directly like a Java variable. |
| Native method stack | Native stack attached to the OS thread in the case of platform threads. | The native stack also holds frames and data serving native code. |
| JIT-compiled method code | Code cache storing compiled machine code and certain related metadata. | Code cache is neither Java heap nor method area in a physical sense. |
| Object representing a class | `java.lang.Class` object (*class mirror*) resides on the Java heap. | The mirror object and class metadata in Metaspace are two distinct concepts. |

### 5.1. Heap and Metaspace Are Not Two Names for the Same Region

In HotSpot, the Java heap holds application objects and arrays. Metaspace stores many metadata structures supporting class definition and execution, usually in native memory. Thus, an application may have spare heap space while still experiencing Metaspace pressure, or a process may have high RSS due to native memory even when the heap is stable.

Metaspace replaced PermGen in HotSpot starting in Java 8. PermGen is a historical detail of older HotSpot releases, not an area mandated by the JVMS. When reading older articles or logs, verify the JDK version before applying concepts or flags.

A class mirror is the `java.lang.Class` object representing a class in Java and resides on the heap. HotSpot stores class metadata in Metaspace and maintains links between metadata and the mirror; certain data such as static field values are organized via the mirror depending on implementation. Therefore, do not conclude that all class-related data lives in Metaspace or that everything related to a class lives on the heap.

### 5.2. Code Cache and Compiled Code

The JIT compiler generates machine code for methods or code segments chosen for optimization. In HotSpot, compiled machine code is managed in the code cache, a dedicated native memory region. It is neither a Java object on the heap nor the original bytecode in the class file.

A method can have multiple code versions across compilation tiers or be recompiled as profile information changes. When an optimization assumption no longer holds, the JVM can deoptimize and resume execution at an appropriate level while reconstructing the required logical state.

## 6. Why Is the Logical Mapping Not Always One-to-One?

JIT and runtime optimizations can change how data is stored physically without changing observable Java behavior.

### 6.1. Inlining and Logical Frames

Inlining is when JIT inserts a called method's body into the calling method's code. When that happens, a logical call in Java may no longer correspond to a separate machine frame. Stack traces still need to present the proper logical call path; the runtime can use metadata to reconstruct frame details when needed, such as during deoptimization or stack trace capture.

Consequently, the number of frames visible in a stack trace does not always equal the number of physical frames existing on the native stack. A stack trace reflects the program's logical view, potentially reconstructed from debug information and optimization state.

### 6.2. Escape Analysis and Scalar Replacement

JIT can analyze whether an object escapes its local scope of use. If the object does not escape and optimization conditions are met, the JVM may eliminate object allocation or replace the object with individual field values (*scalar replacement*).

This does not mean the JVMS guarantees objects are allocated on the stack. The JVMS specifies object allocation semantics and behavior; allocation elimination is a JVM optimization. Do not rely on the assumption that "small objects live on the stack" to explain memory usage or write code depending on physical layout.

### 6.3. TLAB and Heap Allocation

In HotSpot, many object allocations can use a *Thread-Local Allocation Buffer* (TLAB): each thread has a small allocation area inside the Java heap for fast allocation with minimal contention. A TLAB is not a separate runtime data area in the JVMS; it is a heap allocation implementation technique.

When a TLAB runs out of space or an object does not fit this mechanism, the JVM can use another allocation path. Therefore, the number of `new` expressions in source code does not necessarily match the number of calls to a shared allocator or OS operations.

### 6.4. Logical Stack and Native Stack

A frame in the JVMS is the logical unit of a method invocation. In HotSpot, a platform thread's stack can contain interpreter frames, compiled-code frames, native frames, and transition helpers. Frame structure and size vary by CPU architecture, compiler, optimization level, and JVM version.

With virtual threads, stack storage and execution also depend on runtime mechanisms. In modern HotSpot, a virtual thread's stack is managed as stack chunks and can be stored in the heap when the virtual thread is unmounted from its carrier thread. This is an implementation detail that evolves across releases; do not infer from the JVMS JVM stack model that every virtual thread must occupy a fixed native OS stack throughout its entire lifetime.

## 7. Reading Diagnostic Tools at the Right Model Layer

Each tool observes a specific slice of runtime state. Identify which logical layer and physical bounds the data belong to before drawing conclusions.

| Tool / Data | Observes Best | Must Not Infer |
|---|---|---|
| `javap -c -v` | Bytecode, method descriptors, constant pool, and class file metadata. | Object layout or native memory addresses at runtime. |
| Thread dump | Logical stack traces, thread states, monitors, and some lock information. | That every logical frame is a separate physical frame or every source variable has visible values. |
| Heap dump | Objects/arrays in the heap at capture time and the reference graph. | Total native memory, code cache, or allocation history. |
| GC log | GC events, pauses, heap occupancy, and collector info per log configuration. | All causes of process memory growth or all method area details. |
| JFR | Runtime events over time and stack traces attached to collected events. | Complete log of every bytecode instruction or every allocation if events were not recorded. |
| Native Memory Tracking | Selected native memory categories tracked by HotSpot when NMT is enabled. | That all third-party native allocations or every byte of RSS are precisely categorized. |

### 7.1. Inspecting the Heap and Object Graph

You can ask HotSpot to write a heap dump using:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Open the file with a tool such as Eclipse Memory Analyzer (MAT). Inspect histograms, dominator trees, retained sizes, and paths to GC roots. A heap dump answers "which objects are kept alive in the heap at capture time?" It does not fully answer "where is the process's native memory going?" or "which method created this object in the past?"

### 7.2. Inspecting Threads and Stacks

Capture a thread dump with:

```bash
jcmd <pid> Thread.print
```

Stack traces show logical call paths and where threads were executing or waiting at capture time. Comparing multiple dumps can reveal whether a thread is making progress, waiting long-term, or stuck in the same call path. If JIT inlined methods, the stack trace display may include logical frames reconstructed by the runtime.

### 7.3. Inspecting Native Memory in HotSpot

If the application was launched with Native Memory Tracking, view a summary via:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT must be enabled at JVM startup; it cannot be enabled retroactively in full for an already-running process. The `detail` mode provides more information but can increase tracking overhead. NMT categorizes native memory groups managed by HotSpot; it is not a universal RSS profiler and does not necessarily cover every external native library.

### 7.4. Combining GC Logs and JFR

On HotSpot, unified logging can enable GC logs as follows:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

JFR can record a profile over a bounded time window:

```bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
```

GC logs report collector activity and heap changes across events. JFR adds a time-series view of execution samples, allocations, lock contention, and stack traces. When the heap is stable yet RSS rises, examine Metaspace, code cache, thread stacks, direct buffers, and native allocations; GC logs alone are insufficient to conclude.

The options above are HotSpot examples and can vary by JDK version. Check `jcmd <pid> help` and documentation for your exact build before using them in operational environments.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The method area is always a physical area named `Metaspace`. | Method area is a JVMS logical model; Metaspace is how HotSpot stores most class metadata in native memory. |
| The JVMS requires objects to sit at a fixed address on the Java heap. | The JVMS specifies object and heap semantics; the JVM may relocate objects during GC and update references per implementation. |
| All small objects are allocated on the stack. | The JVMS does not specify stack allocation as a guarantee. JIT can eliminate allocations or scalar-replace objects when appropriate. |
| Every logical stack frame always has a matching native frame. | Inlining and varying execution tiers make the relationship between logical frames and physical frames non-one-to-one. |
| The heap is the entire memory of a Java process. | The process also uses Metaspace, code cache, native stacks, direct buffers, and other native regions. |
| The runtime constant pool is a single Java object. | It is a logical per-class/interface structure; implementations may use varied metadata and auxiliary structures. |
| Every Java thread always occupies a fixed native stack for its entire lifetime. | This is generally true for platform threads in common implementations; virtual threads use different stack storage depending on the runtime. |
| Thread dumps, heap dumps, and GC logs are interchangeable. | Each data source answers a different question: threads, object graph, or collector activity. |

## 9. Hands-On Exercise: From the JVMS Model to HotSpot Observations

The goal of this exercise is to build a mapping table between specification concepts and observed data. Use a small Java application with nested method calls, object creation, retaining references in a collection, and running a background task.

### Step 1: Observe Class Files and Bytecode

```bash
javac RuntimeLayoutDemo.java
javap -c -v RuntimeLayoutDemo
```

Record method descriptors, `max_locals`, `max_stack`, method invocation instructions, return instructions, and relevant constant pool entries. Identify which parts are class file information and which runtime structures are created by the JVM when the class is loaded.

### Step 2: Observe Logical Stacks

Run the application, create a nested call chain with a long enough wait window, and capture a thread dump:

```bash
jcmd <pid> Thread.print
```

Map frames in the stack trace back to call paths in source code. Note that the thread dump gives a logical representation at capture time; it does not provide physical addresses or sizes of individual frames.

### Step 3: Observe the Heap

Retain a group of objects in a collection, allocate additional short-lived objects, and take a heap dump:

```bash
jcmd <pid> GC.heap_dump runtime-layout.hprof
```

Open the dump, locate the collection holding objects, and inspect paths to GC roots. Distinguish shallow size from retained size. Do not infer that objects held in the collection stay at a fixed address; GC may move objects.

### Step 4: Observe HotSpot Native Regions

Launch the application with NMT:

```bash
java -XX:NativeMemoryTracking=summary RuntimeLayoutDemo
```

During an appropriate run window, use `jcmd <pid> VM.native_memory summary` to inspect native memory categories. Compare the overview against heap usage; note NMT's overhead and tracking scope.

### Step 5: Record Runtime Events

Record JFR and enable GC logging in a separate run to avoid altering too many conditions within a single measurement. Correlate allocation timing, GC, and execution samples with application behavior.

### Summary Table to Complete

| JVMS Concept | Observed Data | HotSpot Implementation (if identifiable) | Conclusion Limits |
|---|---|---|---|
| JVM stack/frame | Thread dump, stack trace | Native stack/frame layout by interpreter/JIT state | Cannot deduce exact byte size of each frame from a stack trace. |
| Heap | Heap dump, GC log | Java heap, collector, and zones/regions | Heap dump does not include all native memory. |
| Method area | Class metadata, NMT, class loader stats | Most metadata in Metaspace | There is no single physical JVMS region named method area. |
| Runtime constant pool | `javap -v`, class metadata | Constant pool metadata and auxiliary structures | Do not equate with internal caches or auxiliary objects. |
| Native method stack | Thread dump and native memory | Platform thread native stack, platform-dependent | Details depend on OS, JVM, and thread kind. |

## 10. Reasoning Workflow When Metrics Conflict with Intuition

When a metric does not match what you expect from the logical model, verify in order:

1. **Identify which concept is being discussed.** Is it heap, method area, JVM stack, native stack, code cache, or process RSS?
2. **Identify the data source.** What are the heap dump, GC log, thread dump, JFR, NMT, or OS tool actually measuring and at what point in time?
3. **Anchor to the specific JVM.** Record vendor, JDK version, collector, thread type, architecture, and relevant flags.
4. **Separate specification requirements from implementation details.** Which behaviors are guaranteed by JVMS/JMM, and which are merely how HotSpot implements them?
5. **Form a testable hypothesis.** For example, rising RSS with stable heap may relate to Metaspace, code cache, thread stacks, direct buffers, or native libraries.
6. **Collect supplementary data sources.** Use NMT, thread dumps, heap dumps, or JFR according to the hypothesis; do not let one metric stand in for everything.
7. **State limitations clearly.** Specify what was directly observed, what is inferred, and where evidence remains insufficient.

Example: post-GC heap usage is stable yet process RSS climbs. Concluding "GC is failing to collect objects" lacks basis because RSS includes many off-heap memory kinds. Check NMT if enabled, thread count and stacks, Metaspace, code cache, direct buffers, and native libraries. Only with object-graph evidence showing retained live objects should you conclude the issue is heap retention.

## 11. Self-Check

**Scenario 1:** The JVMS describes the method area as a shared region. Does that require every JVM to create a physical memory region named `MethodArea`?

**Hint:** No. It is a logical region in the specification; how class metadata and related data are stored is an implementation detail.

**Scenario 2:** A thread dump shows a chain of Java frames. Can you conclude each frame occupies a separate fixed-size block on the native stack?

**Hint:** No. Stack traces represent logical call paths; the interpreter, JIT, inlining, and platform architecture all affect physical layout.

**Scenario 3:** Post-GC heap is not growing, yet RSS is rising. Can you conclude there is a heap leak?

**Hint:** Not yet. Inspect Metaspace, code cache, native stacks, direct buffers, and native allocations; RSS is not identical to heap usage.

**Scenario 4:** A local object does not appear as a separate object in a heap dump. Does that prove the source code did not create the object?

**Hint:** Not necessarily. JIT may eliminate allocation or scalar-replace the object if observable behavior is unchanged. Account for compilation state and capture method.

**Scenario 5:** You need to find why an object remains alive after a task completes. Which tool should you start with?

**Hint:** A heap dump to inspect reference paths and GC roots; you can combine it with JFR or an allocation profiler to see which execution flow created the object.

## Conclusion

The JVMS describes runtime data areas as a logical model to specify JVM behavior. Implementing JVMs are free to choose physical layouts, allocation strategies, management, and data optimizations as long as specified semantics are preserved. In HotSpot, the Java heap, Metaspace, code cache, and native thread stacks are common implementation examples, not a mandatory map for every JVM. When reading dumps and logs, always separate what the specification guarantees from what a tool observes; that distinction prevents false memory inferences and leads to evidence-based runtime diagnostics.