# Distinguishing Java SE Features from HotSpot Implementation Details

*Context: Java 10 orientation; the principles, APIs, and tools below remain valuable when working with modern JDKs.*

## 1. Why Must We Distinguish Them?

A JDK release can add Java syntax, standard APIs, developer tools, and internal JVM optimizations. Appearing together in a “What’s new in JDK 10” announcement **does not mean everything is a Java SE specification feature**.

- **Java SE** defines the contracts that Java programs and platforms adhere to: the Java language (JLS), the Java Virtual Machine (JVMS), and APIs belonging to the Java SE platform.
- **JDK** is the toolkit and environment used to develop, compile, run, package, and diagnose Java applications. A JDK contains a platform implementation and may provide tools/features outside the Java SE contract.
- **HotSpot** is a JVM implementation used in many OpenJDK-based JDK distributions. It governs many concrete runtime mechanisms such as JIT, garbage collectors (GC), memory management, and diagnostics.
- **OpenJDK** is the project/source tree of a JDK implementation comprising multiple components (libraries, tools, HotSpot). “OpenJDK” is neither another name for the Java SE specification nor for HotSpot alone.

Consequence: source code conforming to Java SE and using standard APIs is generally portable across compliant JVMs **supporting the required platform version**; settings or assumptions about HotSpot internals must be verified separately for each JVM, build, and version.

## 2. Four Layers to Identify

| Layer | Who defines/supports it? | Java 10-related example | What is guaranteed |
| --- | --- | --- | --- |
| **Java Language** | Java Language Specification (JLS) | `var` for local variables with an initializer, introduced in Java SE 10 | Syntax rules, type checking, and program semantics |
| **Specified Virtual Machine** | Java Virtual Machine Specification (JVMS) | Class file format, bytecode, code verification, and execution | JVM semantics that must be followed; does not mandate a specific GC or JIT algorithm |
| **Java SE Libraries** | Java SE API Specification | `List.copyOf(Collection)` since Java SE 10 | API signatures, behavioral contracts, exceptions, and documented preconditions |
| **Implementation/tools** | HotSpot, JDK vendor, or JDK tool docs | G1 parallel full GC, AppCDS, `-XX` options, `jcmd` | Only what the corresponding implementation and release docs promise |

**Accuracy note:** a standard API may permit multiple implementations. For instance, `List.copyOf` returns an unmodifiable list, yet the concrete implementation class name, object layout, and allocation cost are not promises you can infer from the API signature.

## 3. Practical Examples Originating from Java 10

### 3.1. `var` Is a Java SE Language Change, Not a HotSpot Optimization

JEP 286 extended type inference to **local variable declarations with an initializer**. The compiler determines a static type from the right-hand expression; `var` does not create a dynamically typed variable. For example, `var number = 10;` has type `int`; a subsequent assignment `number = "text";` is a compile error. `var` cannot replace declared types of fields, method return types, or regular method parameters.

HotSpot does not need a separate runtime “`var` type.” The compiler performs type inference before the JVM executes the class file. Another specification-compliant compiler can also support this syntax without being `javac` or HotSpot.

### 3.2. `List.copyOf` Is a Java SE API; the Implementation Class Is an Implementation Detail

Since Java SE 10, `List.copyOf(collection)` creates an unmodifiable list reflecting the collection's elements at the time of the call. Mutating the source collection afterward does not change the returned list. The call rejects a `null` source collection or `null` elements per the API contract. However, you should not assume the concrete class name, object identity, or internal storage layout of the returned list.

The following Java 17+ example also uses only syntax and APIs present since Java 10:

~~~java
// File: BoundaryDemo.java
import java.util.ArrayList;
import java.util.List;

public class BoundaryDemo {
    public static void main(String[] args) {
        var original = new ArrayList<>(List.of("Java", "SE"));
        List<String> snapshot = List.copyOf(original);

        original.add("HotSpot");

        System.out.println("snapshot = " + snapshot);
        System.out.println("original = " + original);
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac BoundaryDemo.java
java BoundaryDemo
~~~

Output from the program (with no extra JVM logging enabled):

~~~text
snapshot = [Java, SE]
original = [Java, SE, HotSpot]
~~~

In this example:

1. `var` is checked per **JLS**; the inferred type of `original` is `ArrayList<String>`, and it does not change during execution.
2. `List.copyOf` and `List`/`ArrayList` methods are called per the **Java SE API**.
3. The JVM may interpret bytecode or JIT-compile it, and choose different allocation and garbage collection strategies. Those **implementation** choices do not alter the required output of the program.
4. `javac`/`java` are tools in the JDK. They build/run the program, but being JDK tools does not turn all of their options into part of the Java language.

### 3.3. G1 Parallel Full GC (JEP 307) Is a HotSpot Improvement

JDK 10 introduced executing **G1's full GC phase using multiple threads** to reduce latency in situations where G1 must perform a full GC. This is a change in HotSpot's garbage collector; it is **not** new syntax, a new API, or a JVMS rule requiring every JVM to implement it.

Do not confuse “G1's full GC is parallelized” with “every GC phase is parallel,” “every Java program speeds up,” or “G1 is mandated by the specification.” Actual impact depends on workload, heap, hardware, and JVM version; measure rather than claiming a fixed speedup.

For example, `-XX:+UseG1GC` is how you request G1 on **HotSpot builds supporting that option**. Another JVM may have different GCs and flags while still running the same Java SE code.

### 3.4. AppCDS (JEP 310) Is a Runtime Class-Data Sharing Mechanism

JDK 10 extended Class-Data Sharing to application classes (AppCDS) to help reduce startup time and/or memory footprint in suitable scenarios. This is a runtime/HotSpot mechanism; a program using Java SE APIs never needs to depend on the existence of a specific CDS archive.

CDS/AppCDS remains a useful optimization topic in modern JDKs, yet archive creation, defaults, and supported flags have evolved across releases. In practice, check the documentation for the **exact deployed JDK** and measure before and after; do not copy raw JDK 10 experimental commands directly into modern systems.

### 3.5. Thread-Local Handshakes and the GC Interface Are VM Internals

- **JEP 312 – Thread-Local Handshakes:** lets HotSpot coordinate certain operations with individual threads rather than always needing a global stop-the-world safepoint. This is an internal mechanism; Java programs must not assume a specific handshake protocol.
- **JEP 304 – Garbage Collector Interface:** improves the boundary between GC components and the rest of HotSpot for maintainability and development. This is a VM code-architecture change, not a Java SE API for applications to select or write a GC.

Implementation improvements can deliver real application benefits, yet **a JEP's presence in the same JDK release does not make it a Java SE platform rule**.

## 4. Rules for Classifying a Claim

Look for the **contract** on which the claim depends:

1. **Syntax or typing rules?** Consult the JLS for the corresponding Java SE version. Example: `var` in local declarations → Java SE language.
2. **Bytecode, class files, link-time type checking, VM semantics?** Consult the JVMS. The JVM specification defines outcomes and constraints; it does not force HotSpot, OpenJ9, or another compliant JVM to use the same JIT/GC.
3. **Methods, classes, or modules used in code?** Consult the Java SE API Specification, its `Since` tag, preconditions, and exceptions. Example: `List.copyOf` → Java SE API; internal class name returned by `getClass().getName()` → not a contract on implementation class names.
4. **Startup flags, GC thread counts, heap layout, memory regions, performance logs?** Consult the vendor and version-specific VM/JDK guide. `-XX` flags and GC names are typical markers of the HotSpot implementation layer.
5. **Tools `javac`, `java`, `jlink`, `jcmd`?** Consult JDK Tool Specifications and tool guides. Distinguish tools bundled with the JDK from Java SE language or API features.
6. **Is the source a JEP?** Inspect the JEP's goals and `Scope`. A JEP may propose language/API changes, tools, processes, or **implementation** work. The label “JEP” or “in Java 10” alone is not enough to infer compatibility guarantees.

| Claim to classify | Conclusion | Reason |
| --- | --- | --- |
| “Use `var` for local variable type inference” | Java SE — language | Rules in the JLS, introduced in Java 10 |
| “`List.copyOf` creates an unmodifiable list” | Java SE — API | Public method contract since Java 10 |
| “The returned list has internal class name X” | Implementation detail | The API does not guarantee a concrete implementation class name/type |
| “G1 has parallel full GC after JEP 307” | HotSpot — GC | VM algorithm/performance improvement |
| “AppCDS improves startup for this workload” | HotSpot/JDK — optimization | Behavior depends on implementation, configuration, and measurement |
| “Every JVM must accept `-XX:+UseG1GC`” | **False** | This option is not a JVMS contract |
| “A JVM must execute bytecode per JVMS semantics” | Java SE — JVM specification | Mandatory for any JVM claiming compliance |
| “All JVMs JIT-compile every method” | **False** | JIT is an implementation strategy, not a JVMS requirement |

## 5. Inspecting the Running Java Environment

Do not conflate specification version with JVM name. You can inspect them using public system properties (no internal APIs needed):

~~~java
// File: RuntimeIdentity.java
public class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("Java SE spec: "
                + System.getProperty("java.specification.version"));
        System.out.println("JVM spec: "
                + System.getProperty("java.vm.specification.version"));
        System.out.println("JVM implementation: "
                + System.getProperty("java.vm.name"));
        System.out.println("VM vendor: "
                + System.getProperty("java.vm.vendor"));
    }
}
~~~

~~~bash
javac RuntimeIdentity.java
java RuntimeIdentity
java -version
~~~

**There is no fixed stdout** for this example: specification version, VM name, and vendor vary with the running JDK/JVM. The keys `java.specification.version` and `java.vm.specification.version` state the specification versions; `java.vm.name`/`java.vm.vendor` describe the implementation. Running `java -version` helps verify the actual JDK build, yet the displayed strings are not class names or GC names guaranteed by Java SE.

When investigating GC on HotSpot, you can use tools and logging supported by your current JDK, such as `-Xlog:gc` and `-XX:+UseG1GC`. These are **runtime configuration and diagnostic tools**. Do not put these options into pass/fail conditions of business unit tests, and do not treat HotSpot log formats as universal across all JVMs.

## 6. JVM Portability, JDK Upgrades, and Testing

- **Functional contracts:** write unit/integration tests for behaviors defined by the JLS, JVMS, and Java SE API. Example: `List.copyOf` remains unmodifiable; changes to the source collection do not alter the snapshot.
- **Version compatibility:** when using `var`/`List.copyOf`, require a compile environment supporting Java 10 or later and a runtime with the corresponding APIs. Determine the release's target Java version; switching only the runtime without checking bytecode/API compatibility can cause failures.
- **Separate application code from JVM configuration:** Java SE code should avoid importing internal `sun.*` or `jdk.internal.*` classes or depending on concrete implementation class names. `-XX` options belong in deployment configuration for supporting JVMs.
- **Test performance separately:** throughput, GC latency, startup time, and footprint must be measured on real workloads under identical measurement conditions and on a clearly identified JVM. HotSpot improvements can change across builds without changing Java SE semantics.
- **Do not extrapolate from a single machine:** running successfully on one vendor's HotSpot build does not prove that every flag, log format, or optimization behaves identically on another JVM.
- **Read the right version's documentation:** public features can still acquire new constraints; diagnostic flags and experimental features can change or be removed. Favor the JLS/JVMS/API specs and official VM guides for your running version.

### A Design Scenario

A team writes a library that returns `List.copyOf(input)` and operates a service on HotSpot with G1. The library **may** promise to return an unmodifiable list per the Java SE API; the library **should not** promise a GC pause millisecond bound or require users to pass `-XX:+UseG1GC`. The operations team can enable G1 if their HotSpot build supports it, measure metrics, and tune independently of the library's API contract. When migrating JVMs, the Java SE parts retain their compatibility foundation; tuning must be re-evaluated.

## 7. Self-Check

1. **“`var` creates a new dynamic type in the JVM.”** False. It is compile-time static type inference per Java SE; the inferred type is checked normally.
2. **“Java SE 10 specifies `List.copyOf`, so every implementation returns the same internal class.”** False. The API contract standardizes behavior, not the concrete implementation class.
3. **“Java 10 has JEP 307, so every JVM supporting Java 10 must use G1 parallel full GC.”** False. That is a HotSpot improvement.
4. **“Application code requires a CDS archive to execute correctly.”** False. CDS/AppCDS is a runtime optimization; correct applications do not depend on an archive.
5. **“Different JEPs can belong to different scopes: language or implementation.”** True. You must check the specification and each JEP's description/scope.
6. **“GC/JIT optimizations never need testing.”** False. Even without changing language/API contracts, they still affect latency, CPU, and memory and must be measured in real environments.

## 8. Official Reference Documentation

- [Java SE & JDK Specifications (e.g., Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html): entry point for JLS, JVMS, API Specification, and JDK Tool docs.
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): language change introduced in Java 10.
- [Java SE API — List.copyOf, Since 10](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): API contract still used in modern JDKs.
- [JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): HotSpot/GC change.
- [JEP 310 — Application Class-Data Sharing](https://openjdk.org/jeps/310): optimization for storing/initializing class metadata.
- [JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312) and [JEP 304 — Garbage Collector Interface](https://openjdk.org/jeps/304): internal VM changes.
- [Java Virtual Machine Guide — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): how CDS works in modern JDKs; check version-specific documentation when configuring.
- [System API documentation](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): definitions of system properties for specifications and implementations.

**Rule of thumb:** Ask “is this in the JLS, JVMS, or Java SE API Specification?” to determine platform guarantees; if it is a GC algorithm, JIT behavior, `-XX` option, archive, or internal mechanism, verify it in your current HotSpot/JDK implementation documentation.