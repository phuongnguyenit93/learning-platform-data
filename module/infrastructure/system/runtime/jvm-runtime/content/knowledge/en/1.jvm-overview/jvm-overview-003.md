# From Source Code and Class Files to Execution on the Operating System

## Lesson Objectives

A Java program starts as `.java` source code, yet the CPU does not execute those lines directly. The compiler translates source code into bytecode inside `.class` files; the JVM loads, verifies, and executes the bytecode; and the operating system manages the process, platform threads, virtual memory, and resources used by the process. At runtime, the JVM may compile frequently executed bytecode into machine code for speed.

This lesson puts those steps into a single flow, from typing the `javac` command until the program terminates. After this lesson, you will be able to:

- Distinguish Java source code, bytecode in class files, and CPU machine code.
- Use `javac`, `javap`, and `java` to compile, inspect, and run a small program.
- Explain the roles of the class loader, verifier, linker, interpreter, and JIT compiler.
- Describe how the JVM organizes memory areas, creates threads, and uses resources provided by the operating system.
- Choose basic JVM tools to observe class loading, GC, and threads when a program runs into issues.

## 1. The Big Picture

A typical Java application passes through the following pipeline:

```mermaid
flowchart TD
    S["Source code .java"] -->|"javac"| C["Class file .class"]
    C -->|"java launcher starts JVM"| L["Class loading"]
    L --> V["Verification and linking"]
    V --> I["Initialization and calling main()"]
    I --> X["Interpreter executes bytecode"]
    X --> P["Profiling: records runtime behavior"]
    P -->|"code is hot enough"| J["JIT compiler generates machine code"]
    J --> N["CPU executes machine code"]
    X --> N
    N --> O["JVM interacts with OS and system resources"]
```

This diagram is a conceptual model. The JVM can load classes on demand, resolve certain references lazily, and compile code while the program is running. Not every method gets JIT-compiled; some code may continue to be interpreted throughout the application's lifetime.

Three conceptual layers need to be kept separate:

| Component | What does it describe? | Examples |
|---|---|---|
| Java language and source code | Syntax, types, classes, and methods written by the developer | `Hello.java` |
| Java Virtual Machine (JVM) | Abstract machine and rules for loading, verifying, and executing class files | Bytecode, stack frames, heap, class loader |
| Operating system and hardware | Processes, threads, virtual memory, file descriptors/handles, CPU, and devices | Windows, Linux, macOS; x86-64 or ARM64 CPUs |

The JVM is a virtual machine specification; HotSpot and OpenJ9 are JVM implementations. Details such as internal thread names, JIT algorithms, or garbage collectors depend on the implementation and configuration. Therefore, when learning the JVM model, distinguish specified rules from how a concrete JVM implements those rules.

## 2. From Java Source Code to Class Files

### 2.1. Source Code and the Compiler

Developers write Java code in `.java` files. The JDK's `javac` compiler parses syntax, checks types, resolves references determinable at compile time, and produces bytecode in one or more `.class` files.

For example, create `src/com/example/HelloRuntime.java`:

```java
package com.example;

public class HelloRuntime {
    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        int result = add(20, 22);
        System.out.println("Result = " + result);
    }
}
```

Compile from the project directory:

```bash
javac -d out src/com/example/HelloRuntime.java
```

The `-d out` option tells the compiler to place class files in the `out` directory while creating the required package subdirectories. The output is `out/com/example/HelloRuntime.class`.

One source file does not necessarily produce exactly one class file. Nested classes, anonymous classes, or certain language constructs can generate additional class files. Conversely, a program may be split across many source files and depend on many class files or JARs.

### 2.2. What Is Bytecode?

Bytecode is an intermediate instruction set defined for the JVM. It is not machine code specific to a CPU. A class file can be used across multiple operating systems and CPU architectures if the environment has a JVM compatible with the class file version and provides the required libraries.

For the `add` method, the bytecode typically takes a form equivalent to:

```text
iload_0      // push first int parameter onto operand stack
iload_1      // push second int parameter onto operand stack
iadd         // add the two int values
ireturn      // return int result to caller
```

This is an illustration of the method body; slot indices and how the compiler orders instructions may vary with the source code. The key point is that the JVM has its own instruction set such as `iload`, `iadd`, `invokevirtual`, `invokestatic`, `new`, and `return`. The JVM interpreter understands those instructions, while the JIT can translate hot execution paths into machine code.

### 2.3. Class File Structure

A class file has a binary format specified in the JVM Specification. Key components include:

| Component | Contents |
|---|---|
| Magic number | First four bytes with value `0xCAFEBABE`, identifying a class file |
| Version | Class file format version, consisting of minor and major versions |
| Constant pool | Constants, class names, method names, descriptors, and symbolic references |
| Access flags | Flags describing the class, method, or field, such as `public`, `final`, `static` |
| This class and super class | Current class and direct superclass |
| Interfaces | Interfaces implemented by the class |
| Fields and methods | Descriptions of fields, methods, and corresponding attributes |
| Attributes | Metadata such as `Code`, `Exceptions`, `SourceFile`, `LineNumberTable`, `StackMapTable`, or `BootstrapMethods` |

For a method with bytecode, the `Code` attribute stores the instruction bytes, maximum operand stack depth, number of local variable slots, exception handler table, and nested attributes. The constant pool enables bytecode to reference classes, methods, and constants without embedding full payloads in every instruction.

A class file is a structured binary format, not a plain-text copy of source code. The JVM can run class files without the original `.java` file. Conversely, having only `.java` files is not enough for the JVM to run in a standard deployment flow: compilation is needed first, or else a tool/runtime capable of compiling source code via its own mechanism must be used.

### 2.4. Reading Bytecode with javap

`javap` is a JDK tool for inspecting class file contents. Run:

```bash
javap -c -p -v -classpath out com.example.HelloRuntime
```

- `-c`: displays bytecode for methods.
- `-p`: shows non-public members as well.
- `-v`: displays verbose output, including the constant pool and metadata.
- `-classpath out`: specifies where to locate the class file to analyze.

Look for the `add` section and match the instructions that load parameters, add integers, and return the result back to the source code. In `main`, you can see the invocation of `add` and the API call to print the result. How the compiler represents string concatenation may vary by Java version; in newer versions, some string concatenation expressions may use `invokedynamic`.

## 3. Launching the JVM on the Operating System

### 3.1. JDK, Runtime, and the java Command

The JDK provides development tools such as `javac`, `javap`, `jcmd`, `jfr` along with the runtime needed to execute applications. The `java` command is the launcher: it accepts runtime options, classpath or module path, identifies the main class or JAR to run, and starts the JVM.

Run the compiled example:

```bash
java -cp out com.example.HelloRuntime
```

Output:

```text
Result = 42
```

The classpath `out` tells the application class loader where to find application classes. Dependent libraries must also be present in the runtime configuration. Successful compilation does not guarantee the application will run if a required JAR is missing at runtime, the class file version is incompatible, or modules deny access to a required package.

### 3.2. Where Does the JVM Reside in the OS Process?

When running the `java` command, the operating system creates a process for the launcher program. On common JVM implementations, the launcher initializes the VM through a native interface inside **that same process**. Do not imagine that every `java` command always spawns a separate child process solely to run bytecode.

From the operating system's perspective, this is a single process with virtual address space, execution threads, permissions, and system resources. Inside the process, the JVM manages the heap, metadata regions, code cache, stacks, and other runtime structures. The JVM also calls JDK native code or system libraries when interacting with the OS.

High-level startup sequence:

1. The OS creates the process and loads the launcher executable along with required native libraries.
2. The launcher parses arguments, locates the appropriate runtime, and initializes the JVM within the process.
3. The JVM prepares runtime data areas, class management structures, and initial threads.
4. The JVM loads the main class and verifies and links required classes.
5. The JVM performs initialization according to Java rules and invokes the `main` method of the entry class.
6. The application continues creating objects, calling methods, spawning threads, and using APIs during execution.

Internal steps may interleave: the JVM does not need to load every application class immediately at startup. Many classes are loaded only when running code first needs them.

## 4. Loading, Verifying, Linking, and Initializing Classes

When the JVM needs to use a class, it must have the corresponding class definition in the runtime. This work is commonly described through loading, linking, and initialization phases.

### 4.1. Loading and Class Loaders

A class loader locates bytecode from a source such as a directory, JAR, module, or custom source, then requests the JVM to define the class. In JDK 9 and later, three built-in loaders are commonly referenced:

- **Bootstrap class loader:** loads core Java platform classes, such as classes in `java.base`.
- **Platform class loader:** loads Java platform classes not defined by the bootstrap loader.
- **Application (system) class loader:** typically loads application classes from the application's classpath and module configuration.

By default, class loaders apply parent-first delegation: query the parent loader first, and only search locally if the parent cannot find the class. Application servers or frameworks may add custom loaders to isolate plugins or library versions. A class's identity is determined by its binary name **and its defining class loader**, so two classes with the same name defined by two different loaders remain two distinct types.

### 4.2. Verification and Linking

After bytecode is loaded, the JVM links the class. Main activities include:

- **Verification:** checks the structure and validity of bytecode, including type and control-flow constraints, to ensure the code adheres to JVM rules.
- **Preparation:** prepares storage structures required for the class and sets default values for static fields per the JVM model.
- **Resolution:** converts symbolic references in the constant pool into usable direct references. The JVM may perform this eagerly or lazily as permitted by the specification.

Verification does not prove a program is free of logic bugs. It checks whether bytecode complies with virtual machine constraints; errors such as flawed business arithmetic, deadlocks, or invalid file access can still occur at runtime.

### 4.3. Initialization

Initialization executes static initializers and explicit initialization assignments for static fields in the prescribed order. A class is generally initialized upon active use of that class, such as creating a new instance, calling a static method declared on the class, or reading/writing a non-compile-time-constant static field under Java's rules.

Example:

```java
class RuntimeConfig {
    static final int PORT = readPort();

    static {
        System.out.println("RuntimeConfig initialized");
    }

    private static int readPort() {
        return 8080;
    }
}
```

The message in the static block appears when the class is initialized, not necessarily immediately at JVM startup. If initialization fails, the JVM may throw `ExceptionInInitializerError`; subsequent uses may receive `NoClassDefFoundError` because the class is already in an initialization-failed state.

## 5. How Is Bytecode Executed?

### 5.1. Interpreter

The interpreter reads bytecode and carries out the semantics of each instruction using the JVM's native code. This allows a program to start running without compiling the entire application into machine code up front. However, repeatedly interpreting frequently executed code can carry overhead.

### 5.2. JIT Compiler and Machine Code

The JIT (Just-In-Time) compiler compiles bytecode into machine code while the program is running. The JVM collects profiling data such as method invocation counts, frequently taken branches, and actual observed types. Code that becomes sufficiently "hot" can be compiled and optimized based on runtime information.

In HotSpot, tiered compilation typically combines compilation levels with different goals: some levels gather profiles at low cost, while higher optimization levels focus on hot code. C1 and C2 are names of compilers inside HotSpot; these are implementation details, not requirements that every JVM must use.

The JIT can perform method inlining, eliminate redundant checks when justified, optimize loops, and generate machine code tailored to the current CPU. Optimizations based on runtime assumptions can become invalid when actual behavior changes. The JVM can **deoptimize** and revert to a less-optimized execution tier to preserve program semantics.

This explains why Java performance can vary over time:

- The initial phase may incur startup, class loading, and JIT compilation overhead.
- As the program runs longer, profiles and optimized machine code can increase throughput or reduce latency.
- Changes in data, object types, or execution branches can alter optimization effectiveness.

### 5.3. What Does the CPU Execute?

The CPU executes the machine instruction set of the host architecture, such as x86-64 or ARM64. The CPU does not directly understand Java bytecode. When the JVM interprets, the CPU executes the interpreter's machine code; once the JIT compiles a code path, the CPU can directly execute the generated machine code.

Consequently, Java's portability stems from the bytecode format and JVM/API contracts. Generated JIT machine code generally depends on the CPU architecture, runtime characteristics, and the running JVM's optimizations.

## 6. Runtime Memory and How the JVM Uses RAM

The JVM Specification defines runtime data areas. Some areas exist per thread; others are shared across threads within the same JVM.

| Data area | Scope | Role |
|---|---|---|
| PC register | Per Java thread | Tracks the currently executing instruction position of the thread per the JVM model |
| JVM stack | Per Java thread | Holds stack frames for method invocations |
| Native method stack | Associated with native method execution | Supports native code calls; organization depends on implementation |
| Heap | Shared within the JVM | Allocates objects and arrays; managed by the garbage collector |
| Method area | Shared within the JVM per spec model | Contains per-class structures, runtime constant pool, and method-related data |
| Runtime constant pool | Per class or interface | Stores constants and symbolic references used at runtime |

A method call creates a **stack frame** on the calling thread's JVM stack. The frame holds local variables, an operand stack, and data supporting dynamic linking and returning results. When the method returns, the frame is popped from the stack. Objects created with `new` typically reside on the heap; multiple threads can hold references to the same object.

In HotSpot, class metadata is generally managed in **Metaspace**, and compiled machine code may be stored in the **Code Cache**. These are HotSpot names and layouts, not mandatory region names in the JVM Specification. Do not equate the specification's Method Area with a single physical region of the same name across every JVM.

### 6.1. Heap Is Not the Entire Process Memory

A Java process can use considerable memory outside the heap:

- Metaspace and internal JVM structures.
- Code cache holding JIT-compiled machine code.
- Platform thread stacks.
- Direct buffers and native memory allocated by libraries.
- Memory from native libraries, runtime, and OS mappings.

Therefore, `-Xmx` only sets the maximum limit for the Java heap; it does not cap the total RAM a Java process can consume. When a container or server reports that the process exceeded its memory limit even though heap has not reached `-Xmx`, check native memory, thread count, direct buffers, and other regions.

### 6.2. Garbage Collection

Objects on the heap are reclaimed when they are no longer kept alive under the JVM's reachability rules. The garbage collector starts from GC roots such as active stack references, static references, and certain native references, and identifies objects that remain reachable.

GC manages the memory lifecycle of Java objects; it does not replace closing OS resources. Files, sockets, database connections, and locks must be released via their corresponding APIs. For resources supporting `AutoCloseable`, use try-with-resources:

```java
try (var input = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of("input.txt"))) {
    System.out.println(input.read());
}
```

When the block exits, `close()` is called automatically. Do not wait for GC to run in order to close files or sockets.

## 7. JVM, Threads, and the OS Scheduler

Java provides a threading model so multiple tasks can make concurrent progress. For **platform threads**, mainstream JVMs typically map Java threads to native threads scheduled by the operating system. The OS decides when a thread receives CPU time; the JVM manages Java thread state, synchronization, and coordination with the native thread mechanism.

Starting with Java 21, **virtual threads** offer a lightweight thread option managed by the JVM. Many virtual threads can be scheduled across a small pool of carrier platform threads. Thus, the assumption "each Java thread always corresponds to one OS thread" should not be applied to all modern thread types.

Interaction points between the JVM and the OS include:

- Creating, scheduling, and terminating native threads.
- Allocating, mapping, and releasing virtual memory regions.
- Reading/writing files, sockets, pipes, and devices via APIs or native code.
- Clocks, signals, environment variables, and other system services.
- Loading native libraries through mechanisms such as JNI.

When a program hangs, a thread dump reveals Java thread stacks and wait states. If a thread is waiting on I/O or blocked on a lock, the cause may lie in the application, JVM, native libraries, or OS resources. Read stack traces together with thread states and system context.

## 8. How Does a Java Program Interact with the OS?

Consider the file read call in the example above. Application code calls `Files.newInputStream`; the Java API forwards the request through JDK library classes. Opening and reading the file ultimately requires a native mechanism or OS-appropriate system call. The OS checks the path, permissions, and file status, then returns the result to the process. The JDK translates that result into Java API behavior observed by the application.

High-level execution flow:

```mermaid
sequenceDiagram
    participant App as Java application
    participant JDK as Java API / JDK library
    participant JVM as JVM and native runtime
    participant OS as Operating system
    participant Disk as File system / storage
    App->>JDK: Files.newInputStream(path)
    JDK->>JVM: Calls runtime or native implementation
    JVM->>OS: Requests file open
    OS->>Disk: Checks and opens resource
    Disk-->>OS: Handle / result
    OS-->>JVM: Returns system result
    JVM-->>JDK: Translates to Java result
    JDK-->>App: InputStream
```

Exact system call details, buffering strategies, and native transitions depend on the OS, JDK, and specific API. The diagram illustrates that Java APIs ultimately rely on resources and services provided by the operating system.

## 9. Observing Execution with JDK Tools

When you need to understand what a program is actually doing, combine static tools and runtime observability tools:

| Tool | Questions it can answer |
|---|---|
| `javac` | Does the source code compile, and where are class files generated? |
| `javap -c -v` | What bytecode, constant pool, and metadata does the class file contain? |
| `java -Xlog:class+load=info ...` | Which classes are loaded and how is the load source logged on JDK 9+? |
| `jcmd <pid> VM.version` | Which VM version is the process running? |
| `jcmd <pid> Thread.print` | What stacks are threads in, and are any waiting or deadlocked? |
| `jcmd <pid> GC.heap_info` | How is the heap organized and utilized? |
| `jcmd <pid> JFR.start name=runtime duration=60s filename=runtime.jfr` | Can a Java Flight Recorder recording be captured over a fixed interval to analyze runtime activity? |

`<pid>` is the process ID of the Java process to inspect. Diagnostic commands must run with appropriate permissions and target the right process. Some commands or options depend on the JDK version and JVM implementation; check `jcmd <pid> help` or `jcmd <pid> help <command>` when verifying supported syntax.

For GC logs on JDK 9 and later, you can run the application with:

```bash
java -Xlog:gc* -cp out com.example.HelloRuntime
```

Logs help observe GC timing, event types, and recorded memory changes. Do not conclude an application lacks RAM from a single GC event; inspect post-GC heap trends, pause frequency and duration, allocation rates, and process memory limits.

JFR records runtime events such as CPU samples, allocations, GC, thread scheduling, and certain I/O operations depending on configuration. Combining JFR with GC logs, thread dumps, and heap dumps helps move from external symptoms to evidence of where the JVM is spending time or memory.

## 10. Common Errors Along the Pipeline

| Symptom | Phase to inspect | Investigation direction |
|---|---|---|
| `javac: command not found` or unrecognized command | Development environment | Verify the JDK is installed and `PATH` points to the appropriate `bin` directory |
| `cannot find symbol` | Compilation | Check imports, names, types, dependencies, and compile-time classpath/module path |
| `ClassNotFoundException` | Loading | Check class name and the class loader used to locate the class |
| `UnsupportedClassVersionError` | Class file reading | The class file was compiled with a newer version than the current runtime supports |
| `NoClassDefFoundError` | Linking or class usage | Check runtime dependencies and whether an earlier initialization failed |
| `ExceptionInInitializerError` | Initialization | Find the root cause inside static initializers or static assignments |
| `OutOfMemoryError: Java heap space` | Heap | Analyze heap dumps, object retention, and allocation rate; check `-Xmx` in the context of process limits |
| `OutOfMemoryError: Metaspace` | Class metadata | Check loaded class count, potentially retained class loaders, and Metaspace limits |
| High process RAM despite low heap | Native memory and process resources | Check thread stacks, direct buffers, native libraries, code cache, and memory mappings |
| High CPU or slow application response | Execution and scheduling | Use JFR, CPU profiles, and thread dumps to identify hot methods, contention, or I/O waits |

Error messages usually point to the relevant phase or resource category, but do not by themselves prove the final root cause. For example, `OutOfMemoryError` has multiple forms; a heap dump helps with heap errors, while native memory tracking or OS data may be needed for off-heap issues.

## 11. Hands-On: Tracing a Program End to End

Perform this on a machine with a JDK installed. Create `src/com/example/HelloRuntime.java` using the code in Section 2.

1. Run `javac -d out src/com/example/HelloRuntime.java` and verify the class file is created in `out/com/example`.
2. Run `javap -c -p -v -classpath out com.example.HelloRuntime`. Locate the `add` method, read the bytecode instructions, and match them against the two operations in the source code.
3. Run `java -cp out com.example.HelloRuntime`. Record the output and explain why the `java` command requires the fully qualified class name `com.example.HelloRuntime`.
4. Re-run with `-Xlog:class+load=info` on JDK 9+. Find the lines related to application classes and loaded library classes.
5. Run a longer-lived test application containing a loop or background task, then use `jcmd` to inspect a thread dump and try capturing JFR. Compare the observed data against the runtime diagram.

When recording results, categorize each observation under one of three layers: class file information, internal JVM behavior, or OS-managed resources/activities. This classification helps avoid confusing bytecode with machine code or the heap with total process memory.

## Key Takeaways

`javac` converts source code into class files containing bytecode. The `java` command initializes the JVM inside a process managed by the operating system. The JVM loads classes, verifies and links bytecode, initializes classes, and executes via the interpreter and potentially JIT-compiles hot code into machine code. The JVM manages the heap, stacks, metadata, GC, and Java threads; the OS manages the process, platform thread scheduling, virtual memory, and system resources. When diagnosing runtime issues, determine whether the problem lies in compilation, class loading, execution, JVM memory areas, or OS interaction, then choose the appropriate tool to gather evidence.
