# Distinguishing Final, Preview, and Incubator Features

Java 22 introduces many changes with varying levels of maturity. Some features became a stable part of Java right in JDK 22; others were released solely for feedback through the *preview* or *incubator* mechanism. The status at release time is not necessarily the current status: many preview features from Java 22 were finalized in subsequent JDKs.

This lesson distinguishes those three statuses, classifies the Java 22 JEPs, and traces their lifecycle through JDK 27 (November 2026). The goal is to help choose the right APIs and syntax still supported in modern Java, while recognizing experiments that have been withdrawn.

## 1. What Do JEPs and Release Statuses Mean?

A JEP (*JDK Enhancement Proposal*) is a proposal identifier used to describe, discuss, and track a change in the JDK. A JEP number alone does not tell you whether a feature is stable yet. You must read the release status accompanying the JEP title:

| Status | Meaning | How to Use |
| --- | --- | --- |
| Final (*permanent/final*) | The feature has been finalized and incorporated into the Java platform or JDK as a stable part. | Can be used in regular applications according to the documentation of the running JDK version. |
| Preview | A preview of language syntax, an API, or a VM feature. The design may change or be withdrawn after feedback. | Only experiment with preview enabled; do not treat the API contract as stable across JDK versions. |
| Incubator | An experimental API delivered via a separate incubator module. The API may change or be removed as the team refines the design. | Must explicitly add the module to the application; depend on it only if you can accept changes across JDK releases. |

Preview and incubator both serve experimentation, but their delivery mechanisms differ. Preview can apply to Java syntax or APIs; incubator typically delivers an API in a separate module so users can test library design.

## 2. How to Enable and Recognize Preview and Incubator

### Preview

To compile and run code using a JDK 22 preview feature, enable preview in both steps:

```bash
javac --release 22 --enable-preview Example.java
java --enable-preview Example
```

Preview is tied to a specific JDK version. Code compiled with a JDK 22 preview must be run on JDK 22 with preview enabled. When a feature continues to change in JDK 23, 24, or another version, you must read that version's documentation and recompile with the matching JDK. Do not take a class file using a JDK 22 preview and expect it to run on JDK 27.

For example, if you are testing a current preview feature of JDK 27, use the JDK 27 compiler and runtime:

```bash
javac --release 27 --enable-preview Example.java
java --enable-preview Example
```

Once a preview feature is finalized, source code can typically use the final version without `--enable-preview`. However, check for syntax or API changes between the last preview and the final release.

### Incubator

Incubator APIs usually reside in a module whose name starts with `jdk.incubator`. For example, the Vector API belongs to the `jdk.incubator.vector` module. With JDK 27, you must add the module when compiling and running:

```bash
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

`--add-modules` handles adding the incubator module to the application's module graph. It does not replace `--enable-preview`; the two flags serve two different mechanisms. Incubator APIs can change across JDK releases, so check the documentation of the exact version you are using.

## 3. Classifying the JEPs Delivered in Java 22

Java 22 has 12 notable JEPs in its release feature set. The table below records the status when Java 22 launched and the follow-up status through JDK 27.

| JEP | Feature in Java 22 | Status in Java 22 | Status through JDK 27 |
| --- | --- | --- | --- |
| [423](https://openjdk.org/jeps/423) | Region Pinning for G1 | Final; runtime/GC improvement | Remains a G1 optimization, not a new Java API. |
| [447](https://openjdk.org/jeps/447) | Statements before `super(...)` | Preview | Finalized as Flexible Constructor Bodies in JDK 25 (JEP 513). |
| [454](https://openjdk.org/jeps/454) | Foreign Function & Memory API | Final | Standard API since Java 22 and continues to be maintained. |
| [456](https://openjdk.org/jeps/456) | Unnamed Variables & Patterns | Final | Final language feature since Java 22. |
| [457](https://openjdk.org/jeps/457) | Class-File API | Preview | Finalized in JDK 24 (JEP 484). |
| [458](https://openjdk.org/jeps/458) | Launch Multi-File Source-Code Programs | Final | Running programs from multiple source files remains supported. |
| [459](https://openjdk.org/jeps/459) | String Templates (Second Preview) | Preview | Withdrawn after Java 22; not a standard feature in modern JDKs. |
| [460](https://openjdk.org/jeps/460) | Vector API (Seventh Incubator) | Incubator | Still an incubator in JDK 27, 12th iteration (JEP 537). |
| [461](https://openjdk.org/jeps/461) | Stream Gatherers | Preview | Finalized in JDK 24 (JEP 485). |
| [462](https://openjdk.org/jeps/462) | Structured Concurrency (Second Preview) | Preview | Still in preview in JDK 27, 7th preview (JEP 533). |
| [463](https://openjdk.org/jeps/463) | Implicitly Declared Classes and Instance Main Methods (Second Preview) | Preview | Finalized in JDK 25 as Compact Source Files and Instance Main Methods (JEP 512). |
| [464](https://openjdk.org/jeps/464) | Scoped Values (Second Preview) | Preview | Finalized in JDK 25 (JEP 506). |

Four JEPs were released as final right in Java 22: JEP 423, 454, 456, and 458. Seven JEPs were in preview and one JEP was in incubator. Among the preview group, most were finalized after Java 22; Structured Concurrency remains experimental, while String Templates was withdrawn.

## 4. Java 22 Features That Became Final and Remain Useful

### Foreign Function & Memory API — JEP 454

The FFM API allows Java to call native functions and access memory outside the JVM through the `java.lang.foreign` package. This API provides a way to integrate C libraries without writing custom JNI glue code for every call. It is a final API starting in Java 22.

Common components include `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment`, and `Arena`. When working with this API, you need to accurately describe the ABI and C signatures, as well as properly manage the lifecycle of native memory.

### Unnamed Variables & Patterns — JEP 456

The `_` character represents a variable or pattern component intentionally ignored because the program does not need to use that value. This clarifies intent and avoids inventing names for unused variables.

```java
try {
    readFile();
} catch (java.io.IOException _) {
    // Only need to handle the error, no need to reference the exception object.
    reportFailure();
}
```

This is a final language feature as of Java 22, requiring no preview flag. `_` cannot be used like a normal variable name to read a value.

### Launch Multi-File Source-Code Programs — JEP 458

The Java launcher can run programs in source-file mode with multiple source files. This is useful for scripts or small tools that need to split part of their implementation into another file without requiring the user to invoke `javac` manually beforehand.

```bash
java Main.java
```

In source-file mode, `Main.java` can reference other source classes found on the source path. This feature belongs to the JDK launcher, not new syntax inside the body of a Java program.

### Region Pinning for G1 — JEP 423

This is an enhancement to the Garbage-First Garbage Collector (G1). Region pinning lets G1 handle memory regions pinned in JNI critical regions without pausing garbage collection as before, thereby reducing latency in relevant cases.

This JEP adds no Java API or syntax for developers to call directly. It is useful when studying G1 performance and the interaction between the garbage collector and JNI code. It is a runtime improvement; do not confuse it with the FFM API in JEP 454.

## 5. Java 22 Previews That Have Been Finalized

The features below appeared as previews in Java 22 but have final versions in newer JDKs. When writing new code, use the final API or syntax of your target JDK rather than copying old preview examples.

### Stream Gatherers — JEP 461, final in JDK 24

Stream Gatherers extend the Stream API with intermediate transformations defined by the developer or provided by a library. This feature is useful when a pipeline needs grouping, windowing, or a transformation that is awkward with existing intermediate operations.

Example with a built-in gatherer to group elements into fixed windows:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
    }
}
```

The output consists of windows `[1, 2, 3]` and `[4, 5, 6]`. `Gatherers` and `Stream.gather(...)` are standard APIs starting in JDK 24; `--enable-preview` is not needed when using the final version.

### Class-File API — JEP 457, final in JDK 24

The Class-File API provides a standard API to read, generate, and transform Java class files according to the JVM class file format. This API is useful for bytecode analysis tools, frameworks, code generation libraries, inspection tools, and class-file processing.

In Java 22, the API was still in preview. Starting in JDK 24, the final API resides in the `java.lang.classfile` package under JEP 484. When developing bytecode tools on modern JDKs, prefer this standard API and version-matched documentation over relying on the Java 22 preview API or parsing the class file format manually with legacy assumptions.

### Flexible Constructor Bodies — JEP 447, final in JDK 25

JEP 447 originally allowed placing certain statements before a `super(...)` call in a constructor. After preview rounds, the feature was finalized as Flexible Constructor Bodies in JDK 25 (JEP 513).

Statements opening a constructor can validate arguments or perform safe computations before invoking the superclass constructor. They cannot arbitrarily access the object being constructed; these restrictions prevent superclass code from invoking an overridden method and observing uninitialized subclass state.

```java
class Account extends BaseAccount {
    Account(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        super(id);
    }
}
```

The example illustrates validating an argument before calling the superclass constructor. This is final syntax as of JDK 25; Java 22 code needs preview enabled to try the corresponding syntax.

### Compact Source Files and Instance Main Methods — JEP 463, final in JDK 25

JEP 463 continued developing the idea of writing small Java programs with less boilerplate structure. The feature was finalized in JDK 25 as Compact Source Files and Instance Main Methods (JEP 512).

A simple source file can omit the enclosing class declaration and use an instance `main`:

```java
void main() {
    IO.println("Hello, Java!");
}
```

This feature is useful for learning examples, scripts, and small command-line programs. Larger applications can still use classes, packages, modules, and regular structures. It is an optional syntax addition, not a replacement for the familiar `public static void main(String[] args)` declaration.

### Scoped Values — JEP 464, final in JDK 25

Scoped Values provide a way to share immutable data within the scope of an execution thread and child tasks. They are particularly helpful when passing context such as the current user or request information across multiple method calls, especially in applications using virtual threads.

```java
import java.lang.ScopedValue;

public class RequestContext {
    private static final ScopedValue<String> CURRENT_USER =
            ScopedValue.newInstance();

    static void handleRequest() {
        ScopedValue.where(CURRENT_USER, "alice").run(() -> service());
    }

    static void service() {
        System.out.println(CURRENT_USER.get());
    }
}
```

Scoped Values were in preview in Java 22 and became a final API in JDK 25 (JEP 506). For new code on JDK 25 and above, consider Scoped Values for scoped immutable context data; `ThreadLocal` still has its own use cases and should not be replaced mechanically.

## 6. Experiments Still Unstable or Withdrawn

### Structured Concurrency — JEP 462

Structured Concurrency organizes a group of concurrent tasks into a single unit of work with a clear scope. This approach helps coordinate results, error handling, and cancellation of related tasks consistently.

The feature was in its second preview in Java 22 and remains in its seventh preview in JDK 27 (JEP 533). The API has undergone several changes across preview rounds. You can study the concepts and experiment using the appropriate JDK, but do not treat Java 22 preview code as a current API or place long-term production dependencies on an unstable contract.

### Vector API — JEP 460

The Vector API expresses computations on multiple elements at once so the JVM can map them to appropriate CPU vector instructions. It targets computational workloads such as arithmetic, image, audio, or certain scientific workloads.

This API was in its seventh incubator in Java 22 and remains in its twelfth incubator in JDK 27 (JEP 537). The module is still named `jdk.incubator.vector`. Experiment with or use it only where code updates when the API changes are acceptable; do not treat it as a stable Java SE standard API.

### String Templates — JEP 459

String Templates appeared as a second preview in Java 22. Following feedback and design discussions, the development team withdrew the feature before JDK 23. Therefore, the String Templates preview syntax is not part of modern Java and should not be used in new source code.

This is a clear example of why preview must be distinguished from final features: a preview feature may be finalized, undergo multiple rounds of testing, or be withdrawn.

## 7. Learning Path and Choices in Application Development

When learning changes originating in Java 22, prioritize items that already have a final API or syntax in modern JDKs:

1. **Learn and use directly:** FFM API, Unnamed Variables & Patterns, and Launch Multi-File Source-Code Programs. These are final features as of Java 22.
2. **Learn in their finalized version:** Stream Gatherers and Class-File API from JDK 24; Flexible Constructor Bodies, Scoped Values, and Compact Source Files and Instance Main Methods from JDK 25.
3. **Track for specialized needs:** Structured Concurrency is still preview and Vector API is still incubator in JDK 27. Experiment only with the matching JDK version, and recheck the API before every upgrade.
4. **Do not put into new code:** String Templates from JEP 459 was withdrawn. Region Pinning is an internal G1 optimization, so only understand its runtime impact when working with GC/JNI rather than trying to call it as an API.

When choosing a JDK for a project, base your decision on the version supported by the deployment environment and the official status of the APIs in that version. The fact that a feature appeared in Java 22 does not mean it is still preview or incubator; conversely, an API introduced years ago may still not be final.

## 8. References

- [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) — list of features and status at Java 22 release.
- [Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — preview history and language features that became final or were withdrawn.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — current status of Structured Concurrency and Vector API.
- [JEP Index](https://openjdk.org/jeps/0) — look up proposals and progress of each JEP.

Statuses in this article are cross-checked through JDK 27, the September 2026 release, and the 27.0.1.1 update of November 2026. When reading this article at a later date, recheck the release notes of the JDK you are using, especially for preview and incubator features.
