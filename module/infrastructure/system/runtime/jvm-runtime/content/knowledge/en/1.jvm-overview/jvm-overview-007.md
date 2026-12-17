# Core Terminology: Bytecode, Class Loading, JIT, Heap, and GC

When a Java program runs, the JVM ingests class files, loads type definitions, executes bytecode, optimizes hot code paths, and manages object memory. The five terms **bytecode**, **class loading**, **JIT**, **heap**, and **GC** describe tightly coupled stages in that cycle.

Understanding these terms accurately helps you read JVM logs, explain startup time, analyze memory usage, and pinpoint causes of errors like `ClassNotFoundException`, `OutOfMemoryError`, or `StackOverflowError`. This lesson also distinguishes concepts defined by the JVM Specification from how a concrete JVM, such as HotSpot, implements them.

## 1. Big Picture of the JVM

The JVM (Java Virtual Machine) is an abstract computer specified to execute compiled Java programs and other languages producing compatible class files. An actual JVM is an implementation of that specification. HotSpot is a common implementation in OpenJDK distributions, though not all JVMs share the same internal layout or optimization algorithms.

A Java program typically flows through the following high-level path:

```mermaid
flowchart TD
    A[Java source code] --> B[Compiler produces class files]
    B --> C[Bytecode and metadata]
    C --> D[Class loading]
    D --> E[Verification and linking]
    E --> F[Initialization]
    F --> G[Bytecode execution]
    G --> H{Code hot enough or worth optimizing?}
    H -- Not yet --> G
    H -- Yes --> I[JIT compiles into machine code]
    I --> J[Execute optimized machine code]
    G --> K[Objects allocated on heap]
    J --> K
    K --> L[GC reclaims unreachable objects]
    L --> G
```

This diagram shows relationships rather than a rigid order for every instruction. Class loading can happen when the program needs a type; JIT can compile while the application is running; GC operates on demand according to collector policies. A program can also exit before certain classes are loaded or before certain methods are JIT-compiled.

## 2. Bytecode: The JVM's Intermediate Instruction Format

### 2.1 What Is Bytecode?

Bytecode is the instruction set of the Java Virtual Machine. A compiler like `javac` translates Java source code into class files containing bytecode and metadata describing the class, fields, methods, data types, constant pool, and other attributes.

Bytecode is not CPU-specific machine code like x86-64 or AArch64. A valid class file can execute across different operating systems and architectures if a JVM compatible with the class file version and required libraries is present.

For example, the source code:

```java
public class PriceCalculator {
    public int total(int price, int quantity) {
        return price * quantity;
    }
}
```

can be compiled and inspected for bytecode using:

```bash
javac PriceCalculator.java
javap -c -v PriceCalculator
```

The bytecode for the `total` method may look similar to:

```text
public int total(int, int);
  Code:
     0: iload_1
     1: iload_2
     2: imul
     3: ireturn
```

These instructions push two `int` values from local variables onto the operand stack, multiply them, and return the result. This is how the JVM expresses operations at the virtual machine level; the CPU does not directly understand opcodes like `iload_1` or `imul`.

### 2.2 What Does a Class File Contain?

A class file has a binary structure conforming to the specified format. Important parts include:

| Component | Role |
|---|---|
| Magic number and version | Identifies the class file and format version. |
| Constant pool | Holds constants and symbolic references to classes, fields, methods, names, and descriptors. |
| Access flags, this class, super class | Describes visibility/modifiers, the current class, and its superclass. |
| Interfaces, fields, methods | Declares implemented interfaces, fields, and methods. |
| Code attribute | Contains bytecode, stack/local variable limits, and the method's exception handler table. |
| Other attributes | May contain annotations, generic signatures, debug information, bootstrap methods, and runtime metadata. |

Compilers can produce different bytecode across versions even when source code looks identical. Bytecode can also be transformed by frameworks or Java agents before the JVM defines the class. Therefore, when investigating unexpected behavior, `javap -c -v` lets you inspect the actual class file contents rather than guessing from source code.

### 2.3 Does Bytecode Require JIT to Run?

No. The JVM can execute bytecode using an interpreter. JIT is an added optimization mechanism: it compiles selected bytecode sections into machine code so subsequent executions can run faster. Thus, bytecode is the standard input to the JVM; JIT machine code is an executable form generated at runtime.

## 3. Class Loading: Finding and Bringing Classes into Runtime

### 3.1 What Does Class Loading Do?

Class loading is the process where the JVM locates the binary representation of a type and creates its class definition at runtime. For ordinary classes, a `ClassLoader` is responsible for finding bytecode from a source such as a directory, JAR, module, network, or memory, then asking the JVM to define the class.

A class file residing in a JAR is not necessarily loaded. The JVM normally loads a class only when there is demand to use that type. Conversely, a class may be loaded before the program creates an instance or invokes a method on it.

### 3.2 Primary Class Loaders

In modern JDKs, you may encounter the following loaders:

| Loader | Role |
|---|---|
| Bootstrap ClassLoader | Loads core Java platform classes. This is specially implemented by the JVM; `Class.getClassLoader()` returns `null` for classes defined by the bootstrap loader. |
| Platform ClassLoader | Loads platform classes belonging to modules not loaded by the bootstrap loader. API access to this loader was introduced in Java 9. |
| Application/System ClassLoader | Loads application classes from the classpath or module path. Accessible via `ClassLoader.getSystemClassLoader()`. |
| Custom ClassLoader | Allows applications or frameworks to load classes from custom sources and policies, such as plugin loaders. |

Under default parent delegation, a child loader asks its parent loader first. Only if the parent cannot find the class does the child loader search locally. Some plugin systems or application servers use child-first loading within controlled scopes to isolate libraries.

A custom loader typically overrides `findClass` and calls `defineClass`:

```java
@Override
protected Class<?> findClass(String name)
        throws ClassNotFoundException {
    byte[] bytes = readBytecode(name);
    if (bytes == null) {
        throw new ClassNotFoundException(name);
    }
    return defineClass(name, bytes, 0, bytes.length);
}
```

`readBytecode` is application-implemented logic to retrieve bytecode. `defineClass` asks the JVM to create a class definition from a valid class file.

### 3.3 Loading, Linking, and Initialization Are Three Distinct Steps

After loading, a class undergoes linking and initialization:

1. **Verification:** checks class file structure, bytecode, and type/safety constraints.
2. **Preparation:** allocates storage for `static` fields and assigns default values; constants with a `ConstantValue` attribute are handled according to class file rules.
3. **Resolution:** resolves symbolic references to classes, fields, or methods. The JVM may do this eagerly or lazily when the reference is used.
4. **Initialization:** executes class initialization code, typically the `<clinit>` method generated by the compiler from `static` field initializers and `static` blocks.

Example:

```java
class RuntimeConfig {
    static int limit = calculateLimit();

    static {
        System.out.println("RuntimeConfig initialized");
    }

    static int calculateLimit() {
        return 500;
    }
}
```

Loading `RuntimeConfig` does not automatically mean the `static` block has executed. Initialization occurs upon an active use under JVM rules, such as creating an instance, invoking a `static` method, accessing a `static` field requiring initialization, or calling `Class.forName` with default initialization enabled.

The runtime identity of a class is defined by its binary name and its defining class loader. Two different loaders can define two classes with the same name, yet the JVM treats them as two distinct types. This is a common cause of `ClassCastException` in plugin architectures.

## 4. JIT: Compiling While the Program Runs

### 4.1 Why Is JIT Needed?

An interpreter can start executing bytecode without compiling the entire program up front. This lets the JVM start and run quickly, though repeatedly interpreting instructions can carry overhead. The JIT (Just-In-Time compiler) compiles frequently executed or optimization-worthy code into machine code for the current CPU.

JIT represents a trade-off between startup time and long-term execution speed. A short-lived application may finish before many methods are compiled. A long-running service typically has time to gather profiles and optimize hot execution paths.

### 4.2 Interpreter, Profiling, and Machine Code

In HotSpot with tiered compilation, a method can progress through multiple execution tiers. Simplified view:

```mermaid
flowchart TD
    A[Method invoked] --> B[Interpreter executes bytecode]
    B --> C[Gather execution profile]
    C --> D{Worth compiling?}
    D -- Not yet --> B
    D -- Yes --> E[Lower-tier compiler optimizes fast]
    E --> F[Execute machine code]
    F --> G{Enough profile for deep optimization?}
    G -- Yes --> H[Deeply optimizing compiler]
    G -- Not yet --> F
    H --> I[More heavily optimized machine code]
```

HotSpot commonly uses C1 for faster compilation tiers and C2 for deeper optimization in typical tiered setups. This is a HotSpot implementation detail; the JVM Specification does not mandate that every implementation have these two compilers or use the same strategy.

JIT relies on runtime profiling such as which branches are frequently taken, which object types commonly appear, and which methods are called most. Using that profile, the compiler can inline method calls, eliminate redundant checks, optimize loops, or perform escape analysis to eliminate unnecessary allocations.

### 4.3 Deoptimization and Code Cache

An optimization may rest on a sound assumption from profiling, yet that assumption can stop holding. When runtime conditions shift, the JVM can deoptimize: exit the optimized machine code, restore the appropriate execution state, and continue at another tier. This mechanism lets the JVM optimize aggressively while preserving program semantics.

In HotSpot, JIT machine code is stored in the **Code Cache**. The Code Cache has finite capacity; if it fills up or an appropriate segment runs out of room, the JVM can suffer compilation issues or degraded performance. Code Cache is a separate memory area, not synonymous with the Java heap.

### 4.4 Why Does Warm-Up Occur?

Right after startup, the JVM lacks extensive profile data and many methods still execute via the interpreter or lower compilation tiers. As load increases and hot paths are identified, the JIT compiles and optimizes them. Hence, performance measured in the first few seconds can differ substantially from steady-state performance.

When benchmarking Java, account for warm-up, iteration counts, JVM forks, and environmental variance. Measuring a single first call captures startup or compilation overhead rather than steady-state operation cost.

## 5. Heap: Memory Area for Objects and Arrays

### 5.1 What Is the Heap?

The heap is a runtime memory area shared among threads, used to allocate objects and arrays. When code executes `new`, the JVM allocates an object on the heap in an implementation-specific way. A local variable can hold a reference to that object, though where the reference lives and where the object lives are two separate questions.

Example:

```java
class Customer {
    String name;

    Customer(String name) {
        this.name = name;
    }
}

void process() {
    Customer customer = new Customer("Lan");
    System.out.println(customer.name);
}
```

`customer` is a local variable inside the frame of the thread executing the method. The `Customer` object and the `String` object referenced by `name` are managed on the heap in the standard Java model. When the method returns, the local variable leaves the frame; the objects can be reclaimed by GC if no other reachable reference path exists.

The JIT can optimize representations or eliminate certain allocations when proven safe. Therefore, the example above describes the conceptual language and runtime model, without asserting that every `new` always produces an observable physical heap allocation.

### 5.2 How Does the Heap Differ from Stack and Metaspace?

| Memory area | Scope and primary contents | Potential errors |
|---|---|---|
| Java heap | Shared across threads; holds objects and arrays. | `OutOfMemoryError: Java heap space` |
| Java stack | Each thread has its own stack; each method call creates a frame holding local variables, operand stack, and call data. | `StackOverflowError`; or inability to allocate a new stack when creating a thread in some cases. |
| Metaspace in HotSpot | Native memory used for class metadata. | `OutOfMemoryError: Metaspace` |
| Code Cache in HotSpot | Machine code generated by the JIT. | May report Code Cache full messages and impact compilation activity. |
| Other native memory | May include direct buffers, JNI allocations, internal JVM structures, and native stacks. | Native-memory-related `OutOfMemoryError` or native allocation failures. |

The JVM Specification also describes the **method area** as a shared logical region storing per-class structures, runtime constant pools, field/method metadata, and method code. Method area is a specification concept, not a mandatory native allocation region name. In HotSpot, most related class metadata is managed in Metaspace; the corresponding `java.lang.Class` object (class mirror) resides on the Java heap.

The JVM Specification describes runtime areas behaviorally. Metaspace and Code Cache are HotSpot's organization; do not assume every JVM has regions with the same names or management mechanisms.

### 5.3 How Can the Heap Be Organized?

Many garbage collectors use a generational layout based on the empirical observation that most objects are short-lived. In the familiar generational model:

- **Young generation** holds newly allocated objects. Some collectors divide this area into Eden and survivor spaces.
- **Old generation** retains longer-lived objects that survive one or more collections.

This is a common model, not a universal requirement for every collector. Partitioning, object movement, and terminology depend on the collector. For example, G1 divides the heap into regions and assigns roles to regions; do not think of a G1 heap as simply two fixed contiguous blocks.

HotSpot commonly performs fast allocation using Thread-Local Allocation Buffers (TLABs): each thread claims a small heap buffer to allocate objects with minimal global lock contention. TLAB is an implementation optimization; Java programs do not manage it directly.

## 6. GC: Automatically Reclaiming Unused Memory

### 6.1 What Problem Does GC Solve?

Garbage Collection (GC) is the mechanism that manages and reclaims heap memory occupied by objects that are no longer reachable. Rather than requiring developers to manually free each object, the JVM identifies objects still reachable by the program and reclaims the rest according to the collector's policy.

GC does not rely simply on reference counting. Two objects can reference each other in a cycle while both are unreachable from the program. A tracing collector recognizes that the entire object group has no path from GC roots and reclaims them.

### 6.2 Reachability and GC Roots

An object is live if a chain of references can be followed from a GC root to that object. Typical sources considered roots include:

- References held on stacks of active threads.
- References from `static` fields or runtime structures retained by the JVM.
- JNI global references and certain internal JVM-managed references.
- Other objects already determined to be reachable from roots.

Example:

```java
Customer first = new Customer("An");
Customer second = new Customer("Binh");

first.name = "An updated";
second = null;
```

While the method scope remains active, `first` still holds a reference path to the first object. After assigning `second = null`, the second object can become unreachable if no other references point to it. GC can reclaim that object during an appropriate cycle; reclamation does not necessarily happen immediately at the `null` assignment line.

```mermaid
flowchart TD
    R[GC roots: thread stack, static, JNI...] --> A[Customer A]
    A --> C[Address]
    D[Customer B: no longer reachable]
    style D stroke-dasharray: 5 5
```

In the diagram, group B has no remaining reference path from a root and is eligible for reclamation. Reference cycles within the group do not keep it alive.

### 6.3 Conceptual GC Steps

A tracing collector typically identifies the set of reachable objects and then reclaims or reuses unneeded memory. Depending on the algorithm, it may:

1. **Mark:** mark objects reachable from roots.
2. **Sweep:** reclaim memory occupied by unmarked objects.
3. **Compact or copy:** relocate live objects to reduce fragmentation or consolidate them into another region.

Not every collector executes these three steps in a strict sequence or pauses the entire application for every step. Some collectors do part of the work concurrently with the application, some relocate objects, and some split work across multiple phases. Certain phases still need to pause application threads to obtain a consistent state.

### 6.4 Minor, Major, and Full GC

In generational systems, **young/minor collection** typically refers to a collection focused on young objects. **Old/major collection** generally refers to collecting the old generation. **Full GC** typically refers to a broader collection cycle, potentially spanning multiple heap regions and some class metadata work.

Exact terminology and scope can vary between collectors and JVM versions. When reading logs, look at the collector name, phase, and regions collected rather than relying solely on the words "major" or "full."

### 6.5 Stop-the-World and Concurrent GC

Some GC operations require pausing application threads, known as a **stop-the-world (STW) pause**. During a pause, the application does not continue executing normal Java code. Latency-oriented collectors aim to bound pauses or perform more work concurrently; throughput-oriented collectors may accept longer pauses to reduce total overhead.

Goals often involve trade-offs:

| Goal | Operational meaning |
|---|---|
| Throughput | Percentage of CPU time spent on application work relative to total runtime. |
| Latency / pause time | Duration the application is paused or user-observed latency. |
| Footprint | Amount of heap and native memory needed to achieve target behavior. |

No single collector is optimal for every application. The choice depends on heap size, allocation rate, long-lived object ratio, CPU count, latency limits, and memory budget.

### 6.6 GC Does Not Replace Off-Heap Resource Management

GC manages Java object memory, yet does not ensure files, sockets, database connections, locks, or native resources are released on time. For resources with explicit lifecycles, close them explicitly, typically via `try-with-resources`:

```java
try (var input = java.nio.file.Files.newInputStream(path)) {
    // Read data from input.
}
// close() is called automatically when leaving the try block.
```

A wrapper object may become unreachable, yet the underlying file descriptor or external connection must be closed promptly after use. Do not rely on GC as the primary resource-closing mechanism.

## 7. Observing the Five Concepts in an Application

### 7.1 Inspecting Bytecode

```bash
javac -g PriceCalculator.java
javap -c -v PriceCalculator
```

`javap` lets you examine opcodes, constant pool, descriptors, class file version, and attributes. When a framework generates or transforms classes, inspect the actual artifact loaded at runtime.

### 7.2 Tracking Class Loading

On modern JDKs, enable Unified Logging at startup:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

This log helps identify which classes are loaded, which are unloaded, and sometimes the source or loader depending on the JDK version. On older JDKs, `-verbose:class` can be used.

### 7.3 Tracking GC

You can enable GC logs and related tags:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

When reading logs, inspect collection types, pause durations, heap occupancy before/after GC, allocation rate, collected heap regions, and cycle frequency. A single post-GC heap number is not enough to conclude a memory leak.

### 7.4 Inspecting Heap and Process

Useful `jcmd` commands on supported JDKs:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> VM.flags
```

`GC.heap_info` displays heap information; `GC.class_histogram` summarizes instance counts and sizes by class; `VM.flags` prints active JVM flags. Command names and support can vary across versions or distributions; run `jcmd <pid> help` to verify.

Java Flight Recorder (JFR) can record allocations, GC pauses, class loading, threads, and many other runtime events. Combining a JFR timeline with GC logs lets you see whether long pauses coincide with allocation spikes, high CPU load, or unusual class loading activity.

## 8. Common Errors and How to Read Symptoms

| Symptom | Potentially related to | How to start investigating |
|---|---|---|
| `ClassNotFoundException` | Class loading | Check binary name, loader, classpath/module path, and bytecode source. |
| `UnsupportedClassVersionError` | Bytecode/class file | Compare compilation JDK version with runtime JVM. |
| `ClassCastException` with two same-named classes | Class loading and type identity | Compare the defining class loaders of both objects. |
| Processing time shifts after warm-up | JIT | Inspect profiles, compilation tiers, and benchmark design. |
| `OutOfMemoryError: Java heap space` | Heap/GC | Inspect heap dumps, histograms, object retention, and allocation rate. |
| `OutOfMemoryError: Metaspace` | Class metadata/class loading | Check loaded class count, class loaders, and potential loader leaks. |
| `StackOverflowError` | Java stack | Check unbounded recursion or excessively deep call chains. |
| Long or frequent GC pauses | GC and allocation | Read GC logs/JFR; check heap occupancy, allocation rate, and collector. |

An investigation workflow should combine multiple evidence sources. For example, when suspecting a heap leak, GC logs show whether post-GC heap keeps growing across cycles; histograms or heap dumps show which object types occupy space and who holds references; JFR can reveal which processing threads drive allocation growth. Do not jump to conclusions from live heap usage before GC has run.

## 9. Connecting the Terms into One Mental Model

Consider a service receiving a request and creating an `Order` object:

1. The compiler transforms `OrderService.java` into a class file with bytecode. This is CPU-independent input.
2. When the service needs `OrderService`, a class loader locates and defines the class; the JVM verifies, links, and initializes it on demand.
3. The JVM executes bytecode with the interpreter and may collect profiling data. Hot methods can be JIT-compiled into machine code.
4. While handling requests, the program creates `Order` and related objects on the heap. Each thread has its own stack for call frames and local variables.
5. Once processing finishes, some objects are no longer reachable from GC roots. GC can reclaim their memory in subsequent cycles.
6. If the service opens files or connections, the program must still close those resources explicitly; GC does not replace resource cleanup.

| Term | Question it answers |
|---|---|
| Bytecode | Which instruction format does the JVM receive and execute? |
| Class loading | Where and via which loader does the JVM locate and define classes? |
| JIT | Which code paths should be compiled to machine code for better execution efficiency? |
| Heap | In which memory region are objects and arrays allocated and managed? |
| GC | Which objects are no longer reachable and eligible for reclamation? |

These five concepts form the foundation for deeper study of bytecode execution, JIT, memory models, garbage collectors, threads, and resource management in the JVM. When analyzing a runtime incident, identify which stage the symptom belongs to, then gather the right evidence: class logs for loading, bytecode dumps for instructions, JIT/JFR for optimization and CPU, heap dumps for object retention, and GC logs for collection behavior.
