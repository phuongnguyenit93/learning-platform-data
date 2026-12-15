# Tabulating Features by JDK: Java 22 Origin, Current Status, and Runtime Options

> **Reference date: 2026-11-24.** JDK 27 is the latest feature release; JDK 25 is the latest LTS release. This article reviews features present in JDK 22 that remain valuable on modern JDKs. Preview/incubator statuses are cross-referenced up to JDK 27.

Java 22 was released on March 19, 2024. It is a six-month feature release, not an LTS release. According to Oracle's Java SE Support Roadmap, JDK 22 support ended in September 2024; other JDK vendors may have their own policies. Therefore, treat Java 22 as a historical reference point for looking up features, while JDK 25 or JDK 27 is the runtime choice to consider today.

The appearance of a JEP in Java 22 does not mean that the feature was already stable. Some features became final in JDK 22, some were finalized after several preview rounds, and some APIs are still incubating. You must distinguish these statuses before choosing compilation flags and running a program.

## 1. Distinguishing Feature Statuses

| Status | Meaning | How to Use |
|---|---|---|
| **Final / permanent** | The specification and API have become a stable part of Java SE. | Use directly on the JDK version that finalized the feature and later; no preview flag is needed. |
| **Preview** | The design is complete enough for evaluation, but it may change or be withdrawn in a later release. | Enable preview at both compile time and runtime; use the same JDK version for both steps. |
| **Incubator** | The API is under evaluation in a separate module; the API shape may change. | Add the incubator module with **--add-modules**; do not conflate incubator with preview. |
| **Runtime change** | Internal improvements in the JVM, GC, or launcher without adding syntax or APIs that the application must call. | Usually applied automatically when using the corresponding runtime or related component. |

Some features were first previewed in JDK 21 or earlier and continued in preview in JDK 22. Therefore, the Java 22 column below records the feature's status in JDK 22, not claiming that Java 22 was always where the feature first appeared.

## 2. Status Table of Still-Applicable Java 22 Features

| JEP in Java 22 | Feature and Practical Value | Status through JDK 27 | Current Runtime Options |
|---|---|---|---|
| [423](https://openjdk.org/jeps/423) | **Region Pinning for G1** — G1 can continue collecting other heap regions while some objects must remain pinned at their addresses during JNI critical regions. | Integrated since JDK 22; remains G1 behavior. JDK 27 makes G1 the default GC in all environments via [JEP 523](https://openjdk.org/jeps/523). | No separate flag for region pinning. Use G1 normally; only pass **-XX:+UseG1GC** if you want to select G1 explicitly. |
| [447](https://openjdk.org/jeps/447) | **Statements Before super(...)** — allows parameter validation, argument computation, or field initialization before an explicit constructor invocation. | Preview in JDK 22; became a permanent feature in JDK 25 via [JEP 513](https://openjdk.org/jeps/513), renamed *Flexible Constructor Bodies*. | **--enable-preview** is not needed on JDK 25+. |
| [454](https://openjdk.org/jeps/454) | **Foreign Function & Memory API (FFM)** — call native functions and manipulate off-heap memory with a structured Java API. | Final in JDK 22; continues in JDK 27. | No preview or extra module needed. When calling restricted methods to load/link native libraries, enable native access with **--enable-native-access=ALL-UNNAMED** for the classpath or specific module names for the module path. |
| [456](https://openjdk.org/jeps/456) | **Unnamed Variables & Patterns** — use **_** for variables or pattern components that do not need to be referenced. | Final in JDK 22. | No special flag needed. |
| [457](https://openjdk.org/jeps/457) | **Class-File API** — read, parse, generate, and transform bytecode/class files using a standard API. | Preview in JDK 22; final in JDK 24 via [JEP 484](https://openjdk.org/jeps/484), in package **java.lang.classfile**. | On JDK 24+, no preview or extra module is needed. |
| [458](https://openjdk.org/jeps/458) | **Launch Multi-File Source-Code Programs** — the launcher can compile dependent source files in the same source tree when running in source-file mode. | Integrated since JDK 22 and continues to be supported. | Run **java Main.java**; **--enable-preview** is not needed. |
| [460](https://openjdk.org/jeps/460) | **Vector API** — express SIMD operations so the JVM can optimize them on hardware with vector support. Java 22 was the seventh incubator. | Still incubating in JDK 27, twelfth incubator via [JEP 537](https://openjdk.org/jeps/537). | Add **--add-modules jdk.incubator.vector** at compile time and runtime. The API may still change between JDK releases. |
| [461](https://openjdk.org/jeps/461) | **Stream Gatherers** — extend Stream with stateful intermediate transformations, such as windowing or accumulation. | Preview in JDK 22; final in JDK 24 via [JEP 485](https://openjdk.org/jeps/485). | On JDK 24+, use **Stream.gather(...)** and **Gatherers** without preview. |
| [462](https://openjdk.org/jeps/462) | **Structured Concurrency** — manage a group of concurrent tasks as a single unit with structured lifecycles, cancellation, and error handling. | Second preview in JDK 22; still in seventh preview in JDK 27 via [JEP 533](https://openjdk.org/jeps/533). | Requires **--enable-preview** when compiling and running with JDK 27. The API has changed across preview rounds. |
| [463](https://openjdk.org/jeps/463) | **Implicitly Declared Classes and Instance Main Methods** — write small programs without an explicit class declaration or **public static void main**. | Second preview in JDK 22; final in JDK 25 via [JEP 512](https://openjdk.org/jeps/512), renamed *Compact Source Files and Instance Main Methods*. | On JDK 25+, no preview is needed. **IO.println(...)** can be used in compact source files. |
| [464](https://openjdk.org/jeps/464) | **Scoped Values** — pass read-only data across a call chain within a bounded execution scope. | Second preview in JDK 22; final in JDK 25 via [JEP 506](https://openjdk.org/jeps/506). | On JDK 25+, use **ScopedValue** directly without preview. |

### Feature Excluded from Current Usage

**String Templates (JEP 459)** was in second preview in JDK 22, but was withdrawn prior to JDK 23 after the development team concluded that the current design was not suitable. Do not treat the preview syntax or API of this JEP as a stable Java feature to introduce into new code. This is why this article omits String Templates from the practical usage table.

## 3. Examples for Identifying and Using Finalized APIs

### Unnamed Variables and Patterns

When a loop only needs an iteration count or when a record pattern component is unused, **_** clearly expresses the intent to discard the value:

~~~java
int processed = 0;

for (var _ : orders) {
    processed++;
}

if (value instanceof Point(int _, int y)) {
    System.out.println("y = " + y);
}
~~~

Do not use **_** in place of a variable that will be read in a subsequent statement. An unnamed variable can be initialized, but it cannot be referenced.

### Stream Gatherers

Gatherers add intermediate operations that **map**, **filter**, or **flatMap** do not express directly. The following example partitions a stream into fixed windows of size two:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

class GathererExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(windows);
    }
}
~~~

This API has been final since JDK 24. When compiling with JDK 24 or later, do not pass **--enable-preview**. Choose a gatherer according to the required semantics; do not replace every Stream pipeline with a gatherer when **map**, **filter**, or **collect** is already clear enough.

### Scoped Values

Scoped Values are well suited when a context value must be passed across many method calls without adding parameters to every signature. The value is only bound within the scope of the executed task:

~~~java
class RequestContext {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(RequestContext::process);
    }

    static void process() {
        System.out.println(REQUEST_ID.get());
    }
}
~~~

When **run** completes, the binding automatically expires, even if the task terminates with an exception. Scoped Values fit one-way, read-only context propagation; they should not be treated as a drop-in replacement for every use case of **ThreadLocal**.

### Flexible Constructor Bodies

JDK 25 allows validating data before a **super(...)** or **this(...)** call, provided that the statements before the constructor invocation do not access the instance being created:

~~~java
class BaseAccount {
    BaseAccount(String id) {
        // Initialize superclass part
    }
}

class Account extends BaseAccount {
    Account(String rawId) {
        if (rawId == null || rawId.isBlank()) {
            throw new IllegalArgumentException("Invalid id");
        }

        super(rawId.strip());
    }
}
~~~

This pattern is useful when arguments need validation or normalization before being passed to the superclass constructor. Statements before **super(...)** must not read **this**, read instance fields, or invoke instance methods on the object under construction.

### Compact Source Files and Instance Main Methods

Starting in JDK 25, a small program can omit the class declaration and use an instance **main**:

~~~java
void main() {
    IO.println("Hello from modern Java");
}
~~~

You can save the content above in **Hello.java** and run it with:

~~~shell
java Hello.java
~~~

Compact source files and the launcher's ability to compile multiple source files are two separate features: JEP 512 simplifies how small programs are written; JEP 458 extends source-file mode to handle dependent source files in the same source tree. They can be used together.

### Foreign Function & Memory API

FFM provides **Arena**, **MemorySegment**, **Linker**, and **SymbolLookup** for working with native memory or calling functions outside the JVM. The example below allocates a native memory region whose lifetime is managed by an **Arena**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
            segment.set(ValueLayout.JAVA_INT, 0, 42);

            int value = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
~~~

Not every FFM operation requires enabling native access. Since JDK 24, restricted methods related to loading and linking native libraries/functions follow a unified native access policy. The memory allocation example above does not by itself require this flag; add the flag only when another part of the application calls restricted methods. For an application on the classpath, the launch command can be:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp out App
~~~

For an application on the module path, enable access only for the module that actually needs it, such as **--enable-native-access=com.example.app**. **ALL-UNNAMED** applies broadly to all code on the classpath; prefer module-level scoping when the application architecture allows it. You can test unauthorized native call paths early with **--illegal-native-access=deny** in test environments. Incorrect native operations can crash the JVM or corrupt memory, so manage **Arena** lifetimes and check data bounds carefully.

### Vector API

The Vector API is still incubating in JDK 27. The following example adds two arrays vector by vector and handles the remaining elements with a scalar loop:

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class VectorAdd {
    static void add(int[] left, int[] right, int[] output) {
        VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
        int bound = species.loopBound(left.length);
        int i = 0;

        for (; i < bound; i += species.length()) {
            IntVector a = IntVector.fromArray(species, left, i);
            IntVector b = IntVector.fromArray(species, right, i);
            a.add(b).intoArray(output, i);
        }

        for (; i < left.length; i++) {
            output[i] = left[i] + right[i];
        }
    }
}
~~~

The Vector API does not guarantee that every operation is faster than a scalar loop on every CPU. Benchmark on the target hardware, check the array tail handling, and maintain a fallback path when the incubator API or hardware is unsuitable.

### Class-File API

Since JDK 24, the standard API resides in **java.lang.classfile**. You can start by parsing the byte array of a class file:

~~~java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

class InspectClassFile {
    static ClassModel parse(byte[] classBytes) {
        ClassFile classFile = ClassFile.of();
        return classFile.parse(classBytes);
    }
}
~~~

This API fits tools that analyze, generate, or transform bytecode. It reduces dependencies on internal JDK packages and evolves alongside the class file format. When building agents, frameworks, or bytecode tools, you still need to validate the input class file, the attributes to preserve, and the compatibility of the output bytecode.

## 4. Common Compile and Run Commands

The examples below use JDK 27. Change **--release** to the lowest version that the application must support.

### Running Code Using Only Finalized Features

If deploying on JDK 25 LTS, compile with the API and syntax of Java 25:

~~~shell
javac --release 25 -d out src/Main.java
java -cp out Main
~~~

If the application needs APIs introduced in JDK 27, replace **25** with **27**. **--release** sets the language level, the usable Java SE APIs, and the target class file format; it does not automatically enable preview.

### Running Preview Structured Concurrency in JDK 27

~~~shell
javac --enable-preview --release 27 -d out src/ConcurrencyDemo.java
java --enable-preview -cp out ConcurrencyDemo
~~~

Preview must be enabled in both steps. A program using JDK 27 preview features must run on the corresponding JDK 27 runtime. The preview flag does not turn an old JDK 22 preview into a compatible API on JDK 27; the code must be updated to the current preview version.

### Running the Incubating Vector API in JDK 27

~~~shell
javac --release 27 --add-modules jdk.incubator.vector -d out src/VectorAdd.java
java --add-modules jdk.incubator.vector -cp out VectorAdd
~~~

**--add-modules** must be present at both compile time and runtime. The Vector API is an incubator module and does not require **--enable-preview**.

### Running a Program Using Restricted Native Access

For code running on the classpath:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp out Main
~~~

For code running on the module path, replace **ALL-UNNAMED** with the name of the module that needs access. Only enable native access for components that actually call restricted methods.

### Running Directly from Multiple Source Files

~~~shell
java src/Main.java
~~~

The launcher infers the source root from the package of the executed file and can compile additional required **.java** files in the source tree. This approach is convenient for examples, small utilities, and experiments. Projects with external dependencies, annotation processing, packaging, testing, or complex build pipelines should still use a build system such as Maven or Gradle.

## 5. Choosing a JDK Version for a Project

| Requirement | Suitable Choice |
|---|---|
| Prioritize update cadence and long-term support | JDK 25 LTS, or a newer LTS when the organization upgrades. |
| Want to try the latest Java features | JDK 27; carefully review preview/incubator features before shipping to production. |
| Maintain compatibility with an application running on Java 22 | Compile with a newer JDK using **--release 22** if all required APIs already exist in Java 22. |
| Use features finalized in JDK 24 or 25 | Set the corresponding minimum runtime; for example, Gatherers/Class-File API require JDK 24+, and Scoped Values/Flexible Constructor Bodies/Compact Source Files require JDK 25+. |
| Use preview Structured Concurrency | Use JDK 27 and enable preview at both compile time and runtime; accept the need to update code when the API changes. |
| Use Vector API | Use the incubator module corresponding to the deployed JDK and measure performance on real hardware. |

Before upgrading, verify the actual compiler and runtime versions in the build/deploy environment:

~~~shell
java -version
javac -version
~~~

Do not assume **java** and **javac** point to the same JDK just because both are on **PATH**. CI, developer machines, and production containers must standardize versions or explicitly record separate compiler/runtime versions.

## 6. Review Process When Upgrading from Java 22

1. **Inventory preview and incubator usage.** Search for **--enable-preview**, **--add-modules**, and imports from **jdk.incubator.*** in build configurations, tests, and launch commands.
2. **Switch to finalized APIs.** Update code that previously used the Class-File API, Stream Gatherers, Scoped Values, Flexible Constructor Bodies, or compact source files to their finalized versions. Do not keep preview flags merely because a feature was preview in JDK 22.
3. **Isolate still-experimental features.** Structured Concurrency is still preview in JDK 27; the Vector API is still incubating. Place them behind separate module or component boundaries so they can be updated, replaced, and tested independently.
4. **Audit native permissions.** For FFM/JNI, identify which modules actually call restricted methods, grant narrow native access, and test **--illegal-native-access=deny** in tests.
5. **Choose a deployment baseline.** Set **--release** to the minimum JDK that the product commits to supporting; test on the actual target runtime. **--release** does not replace runtime testing.
6. **Re-measure performance.** Especially for the Vector API and applications using JNI/FFM, benchmark with real workloads. GC or SIMD improvements do not speed up every application equally.

## 7. Official References

- [Oracle Java Downloads — Latest JDK 27 and JDK 25 LTS](https://www.oracle.com/java/technologies/downloads/)
- [JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [JDK 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 27 — Restricted Methods and Native Access](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [JDK 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [JDK Releases — release schedule and support lifecycle](https://ops.java/releases/)
- [JEP 423](https://openjdk.org/jeps/423), [JEP 454](https://openjdk.org/jeps/454), [JEP 456](https://openjdk.org/jeps/456), [JEP 458](https://openjdk.org/jeps/458)
- [JEP 484](https://openjdk.org/jeps/484), [JEP 485](https://openjdk.org/jeps/485), [JEP 506](https://openjdk.org/jeps/506), [JEP 512](https://openjdk.org/jeps/512), [JEP 513](https://openjdk.org/jeps/513)
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523), [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533), [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537), [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
