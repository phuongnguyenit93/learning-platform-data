# Distinguishing Language Features, Standard APIs, and JVM Mechanisms

> **Scope:** Java 15 and knowledge that still applies to modern JDKs. This lesson focuses on standardized features and mechanisms still in use; examples do not require enabling preview features or calling internal APIs.

## 1. Why Distinguish Between These Three Layers?

When someone says "Java supports feature X", you need to identify **which layer X belongs to**. New syntax, a new library method, and a virtual machine improvement have different lifecycles, usage patterns, and compatibility characteristics. Confusing the three layers leads to incorrect conclusions such as "adding a method to `String` means changing Java syntax" or "switching the garbage collector changes the semantics of the program".

| Layer | Identifying Question | Primary Contract | Examples |
| --- | --- | --- | --- |
| **Java Language** | What source-code constructs may a developer *write*, and what do they mean? | **Java Language Specification (JLS)** | `class`, `interface`, lambda `->`, `switch` expressions, text block `"""..."""` |
| **Java SE Standard API** | Which classes, interfaces, methods, or services may a program *call*? | **Java SE API Specification** and each API's contract | `List.of`, `String.lines`, `Files.readString`, `HttpClient`, `Signature` |
| **JVM / Execution Mechanism** | How is compiled code *loaded, verified, linked, and executed*? | **Java Virtual Machine Specification (JVMS)**; implementation details depend on the JVM | Bytecode, class loading, bytecode verification, heap/stack, execution, garbage collection |

Relationship diagram:

~~~text
Source code .java
    |  syntax, types, and semantics: JLS
    v
javac (tool in the JDK)
    |
    v
.class file / bytecode
    |  class format, VM instructions, loading, and verification: JVMS
    v
JVM executes the program
    |\
    | \-- JIT, garbage collector, optimization strategies: JVM implementation details
    |
    +---- Program calls Java SE libraries (APIs)
               |
               +-- Libraries may interact with the JVM and the operating system
~~~

**A single line of code can pass through all three layers**, yet each layer answers a different question. The JDK is the toolkit and library set for developing and running Java, whereas the JVM is the execution environment for bytecode; `javac` is the JDK's compiler, not a mandatory component inside the JVM.

## 2. Language Layer: Source-Code Syntax and Semantics

A language feature affects how the parser/compiler interprets a program, type rules, variable scope, expressions, or control structures. To verify it, consult the **JLS**, rather than simply searching for a similarly named class in the API documentation.

Examples:

- `if`, `for`, `try/catch`, `new`, generic type arguments, and lambdas are constructs/mechanisms defined at the language level.
- `"a" + "b"` uses the string concatenation operator according to Java language semantics; the compiler/JVM may choose different implementations as long as the specified result is preserved.
- A **Text block** is a way of writing multi-line string literals, standardized in Java 15 (JEP 378). It produces a normal `String`; this is **language syntax**, not a "TextBlock" class in a library.

Example of a text block:

~~~java
String message = """
        Hello
        Java
        """;
System.out.print(message);
~~~

This is an **illustrative snippet placed inside a method**, not a standalone program. The string contains two lines and a trailing newline character, so printing it produces:

~~~text
Hello
Java
~~~

The opening/closing `"""`, incidental indentation removal rules, and newline handling are *language* rules. Meanwhile, calls such as `message.strip()` and `message.lines()` are *APIs* of `java.lang.String`. When a text block holds JSON or SQL data, inspect newlines, whitespace, and escape handling rather than assuming it preserves every space literally from the source file.

Several features that are now **stable** still require noting the right version milestones: pattern matching for `instanceof` became final in Java 16; `record` became final in Java 16; `sealed` classes/interfaces became final in Java 17. They appeared in preview around Java 15, so **do not call them finalized features of Java 15**. For new projects on a sufficiently recent JDK, use the finalized syntax without `--enable-preview`.

## 3. Standard API Layer: Capabilities a Program Can Call

An API consists of public **types, methods, constants, and behavioral contracts**. An API can be extended without changing Java grammar; a program simply needs to compile against the appropriate library version.

Widely used examples:

| API | Contract for Applications | Layering Note |
| --- | --- | --- |
| `java.util.List` / `List.of` | Create and work with lists; lists from `List.of` do not support element or structural modification | Collection API; variable declaration and generics syntax belong to the language |
| `java.lang.String.lines` | Returns a stream of lines from a string | String-processing API; text block itself is syntax |
| `java.nio.file.Files.readString` | Reads file contents into a string, may throw I/O errors | File API; file access involves the operating system |
| `java.net.http.HttpClient` | Sends HTTP requests/receives responses per the API contract | Networking API; sockets/TLS and scheduling are handled by libraries/runtime/OS |
| `java.security.Signature` | Creates or verifies digital signatures via algorithm names and security providers | Security API; the algorithm/provider performs the signing |

In the context of Java 15, **EdDSA (JEP 339)** is an important example of **adding security capabilities through standard APIs/providers**, not language syntax. For instance:

~~~java
java.security.Signature verifier =
        java.security.Signature.getInstance("Ed25519");
~~~

This is an **illustrative snippet inside a method**; using the algorithm also depends on whether a security provider supports it. `getInstance` is a public API; `Ed25519` is an algorithm name; the signature computation is performed by the provider. Do not infer that Java has an `Ed25519` keyword or that the JVM has a dedicated bytecode instruction for this algorithm.

**How to recognize a "standard" API:** check the specification and the corresponding module. Many Java SE APIs live in `java.*` modules and `java.*` packages; there are also standard APIs under `javax.*`, such as `javax.crypto`. By contrast, `jdk.*` packages are typically JDK-specific APIs or tools and do not automatically form a universal contract across all Java SE implementations; `sun.*` and internal packages should never be treated as stable application APIs. Third-party libraries like Spring do not become Java SE APIs just because they are widely used.

## 4. JVM Layer: Executing Bytecode and Managing Resources

The JVM accepts valid class files conforming to the specification and executes their instructions and runtime rules. Key parts include:

1. **Loading:** the class loader brings the class definition into the runtime environment. Class name, class loader, and modules can affect whether a class can be found.
2. **Linking:** includes bytecode verification, preparation, and potentially symbolic reference resolution at the appropriate time. Do not assume all linking always completes immediately upon class loading.
3. **Initialization:** runs class initialization logic according to JLS/JVMS rules when the class is first actively used under specified conditions.
4. **Execution:** the JVM executes bytecode, managing frames, operand stacks, and runtime data areas. A specific JVM may interpret or compile to machine code via **JIT**; applications must not rely on the presence of a JIT or a fixed optimization threshold.
5. **Memory management:** the JVM manages heap allocation/reclamation and garbage collection. Collectors such as G1, ZGC, and Shenandoah are **implementation/runtime** choices that can differ across vendors, versions, and configurations; they do not change the language meaning of `new`.

Commonly confused rules:

- `new ArrayList<>()`: `new` and the diamond syntax `<>` belong to the **language**; `ArrayList` is an **API**; object allocation, heap tracking, and GC belong to the **runtime**.
- `Thread.start()` is an **API**; which thread runs first is determined by the JVM and OS scheduler, except for specific guarantees from the Java Memory Model/happens-before. Never rely on print ordering between two unsynchronized threads.
- `System.gc()` is an **API** issuing a request/hint to the runtime; it does not guarantee garbage collection will happen immediately or that a specific amount of memory will be reclaimed.
- `Class.forName(...)` and reflection are **APIs** interacting with class loading, type checking, and the runtime; being JVM-related does not turn them into "Java syntax".
- **Hidden classes** (JEP 371, introduced in Java 15) serve runtime class-generation needs of frameworks and tools. This is a runtime capability accessed via appropriate public APIs such as `MethodHandles.Lookup`, not a new keyword for ordinary application programming.

**Note:** The JVMS specifies the JVM's obligations, but does not require every virtual machine to use the same garbage collector, JIT, heap allocation strategy, or `-XX` command-line flags. Distinguish between **behavior guaranteed by Java** and **details of a specific JVM build**.

## 5. One Program Passing Through All Three Layers

Save the following complete program in **`LayersDemo.java`**:

~~~java
import java.util.List;
import java.util.stream.Collectors;

public class LayersDemo {
    public static void main(String[] args) {
        String input = """
                java
                api
                jvm
                """;

        List<String> upper = input.lines()
                .map(String::toUpperCase)
                .collect(Collectors.toList());

        System.out.println(upper);
    }
}
~~~

Run on JDK 17+ (the APIs and syntax used in the example are also available since Java 15):

~~~bash
javac LayersDemo.java
java LayersDemo
~~~

**Exact stdout:**

~~~text
[JAVA, API, JVM]
~~~

Reading the code layer by layer:

| Expression / Construct | Primary Classification | Explanation |
| --- | --- | --- |
| `public class`, `static`, variable declarations, and generic `List<String>` | Language | Syntax/types checked by the compiler |
| `"""..."""` | Language | Text block finalized in Java 15 |
| `input.lines()` | Standard API | `String.lines` method |
| `.map(...)`, `.collect(...)`, `Collectors.toList()` | Standard API | Stream/Collector methods |
| `String::toUpperCase` | **Both:** `::` is method reference syntax; `toUpperCase` is an API | One expression combining language syntax with a library method |
| `System.out.println(upper)` | Standard API | Output API; I/O is implemented by libraries/runtime |
| Bytecode generated, verified, executed; objects allocated | JVM/runtime | How compiled code is executed |

Inspect the bytecode with the JDK tool:

~~~bash
javap -c LayersDemo
~~~

`javap` displays the method bytecodes. The exact display structure and how the compiler encodes certain expressions can differ by JDK version; **bytecode is an intermediate level**, meaning the virtual machine will not necessarily just interpret every instruction without optimizing.

To verify which APIs are available in a target Java version while using a newer JDK, you can compile with `javac --release N` where `N` is a version supported by the compiler. This option constrains the language level, class file format, and standard APIs known to the tool for that target; it **does not emulate the entire JVM or OS behavior**. For example, to verify that the program above uses no APIs newer than Java 15:

~~~bash
javac --release 15 LayersDemo.java
~~~

This is a **source/API compatibility check**; for real deployment, you still need to test on a supported target runtime with security updates.

## 6. Reading Changes Mentioned Around Java 15 Correctly

When encountering an article about "Java 15 features", first determine whether each change belongs to the JLS, libraries, or JVM; next, determine whether it was **final** in that release or still in **preview**. The examples below remain relevant in modern Java:

| Item | Primary Layer | Final Milestone / Accurate Interpretation |
| --- | --- | --- |
| **Text Blocks (JEP 378)** | Language | Finalized in **Java 15**; multi-line syntax remains in standard use |
| **EdDSA (JEP 339)** | API + security provider | Added in **JDK 15**; developers call crypto APIs, providers supply implementations |
| **Hidden Classes (JEP 371)** | Runtime/JVM + supporting API | Available since **Java 15**; suited for tools/frameworks generating classes dynamically |
| **Pattern matching for `instanceof`** | Language | Preview in Java 15, **finalized in Java 16** |
| **Records** | Language (with class file/runtime support) | Preview in Java 15, **finalized in Java 16** |
| **Sealed Classes/Interfaces** | Language (with runtime checking rules) | Preview in Java 15, **finalized in Java 17** |
| **Garbage collector choice** | JVM implementation | G1/ZGC/Shenandoah are runtime mechanisms; availability and configuration depend on the running JDK |

Because this lesson prioritizes knowledge that still applies today, **do not use old preview syntax, discontinued tools, or internal APIs as practical guidance**. Preview milestones are included only to avoid confusing "introduced" with "standardized".

## 7. How to Classify a New Feature Yourself

Apply this sequence of questions whenever reading release notes, documentation, or an unfamiliar line of code:

1. **Is there new syntax, a new keyword, or a new type rule?** Check the JLS, the "language feature" section, and final/preview status.
2. **Is there a new public class, interface, method, module, or behavioral contract?** Check the Java SE API Specification and the `Since` tag in Javadoc. Do not guess from package names alone.
3. **Are there changes to class files, bytecode, class loading, the memory model, or runtime data areas?** Check the JVMS or VM-related JEPs.
4. **Does it mention GC, JIT, `-XX` options, performance optimizations, or specific providers?** Identify that as an implementation detail; consult vendor documentation rather than generalizing it into a universal Java guarantee.
5. **Does the change affect multiple layers at once?** List each specific layer. For example, `record` is language syntax, yet it also has class file metadata and runtime support; reflection APIs can inspect record information.
6. **Which versions support it?** Distinguish when the JEP was proposed/previewed, the finalized version, the compiler's `--release` level, and the runtime the application actually executes on.

The three official specifications serve distinct roles: the **JLS** answers "what Java code is valid and what does it mean?", the **Java SE API Specification** answers "what may be called and what is the contract?", and the **JVMS** answers "how must class files and the VM execute?". Release notes and JEPs explain why and when a change appeared, but do not replace the final specifications.

## 8. Common Mistakes and Corrections

| Misconception | Accurate Understanding |
| --- | --- |
| "Since `String.lines()` exists, Java has `lines` syntax." | `lines` is an **API** method; `.` and method-call syntax belong to the **language**. |
| "Text block is a Java 15 API." | Text block is Java 15 **literal syntax**; the produced value is a `String` object. |
| "JDK 15 has records, so records were final in Java 15." | Records were in **preview** then; finalized syntax arrived in **Java 16**. |
| "`new` and GC are the same feature." | `new` has semantics in the JLS; GC is a runtime memory-management strategy. |
| "Java APIs guarantee thread execution order." | Only synchronization rules and the Java Memory Model provide ordering guarantees; actual scheduling can vary. |
| "Running well on HotSpot means every JVM must have the same `-XX` flags." | `-XX` flags are typically **implementation options**, not part of the Java SE contract. |
| "The compiler and JIT are the same thing." | `javac` generates bytecode from source code; **JIT** is a JVM strategy for optimizing code at runtime. |
| "Every `jdk.*` package is a standard Java SE API." | Check the module and specification; JDK-specific APIs may only be guaranteed in a particular JDK product. |

## 9. Self-Check Exercises

**Exercise 1.** Classify the following parts and explain each in one sentence:

~~~java
String text = """
        one
        two
        """;
long count = text.lines().count();
System.out.println(count);
~~~

**Answer:** The text block and declaration syntax belong to the **language**; `String.lines`, `Stream.count`, and `System.out.println` are **APIs**; bytecode execution and reclaiming intermediate objects belong to the **runtime**. Because the string contains two non-empty lines, the printed value is **`2`**.

**Exercise 2.** "Switching an application's GC from collector A to collector B means updating the Java language." True or false? **False.** This is a configuration/mechanism change of a specific JVM build; you still need to benchmark and check latency, throughput, RAM, and runtime support, but you do not rewrite Java syntax just to change collectors.

**Exercise 3.** "The call `Signature.getInstance("Ed25519")` is a new Java 15 language feature." True or false? **False.** This is a security API taking an algorithm name; the JDK/provider supplies EdDSA capability, while Java's method-call syntax did not change.

**Exercise 4.** When a feature adds both new syntax and class file metadata changes, should you pick only one label? **No.** Identify **the primary layer and the related layers**; `record` is an example of this.

## 10. Official References

- **Java Language Specification and Java Virtual Machine Specification:** https://docs.oracle.com/javase/specs/
- **Java SE 15 & JDK 15 API Specification:** https://docs.oracle.com/en/java/javase/15/docs/api/
- **JEP 378 — Text Blocks:** https://openjdk.org/jeps/378
- **JEP 339 — Edwards-Curve Digital Signature Algorithm:** https://openjdk.org/jeps/339
- **JEP 371 — Hidden Classes:** https://openjdk.org/jeps/371

**Long-term guiding principle:** Whenever encountering a "Java feature", explicitly separate **syntax defined by the JLS**, **public APIs specified in Java SE**, and/or **runtime behavior required by the JVMS or specific to a JVM implementation**. Naming the right layer helps you consult the right documentation, evaluate version compatibility, and avoid depending on unguaranteed details.
