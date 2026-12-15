# Controlling `allow`, `warn`, `debug`, and `deny` with `--sun-misc-unsafe-memory-access`

## 1. Context: Java 24 Warns on Unsupported Memory-Access Operations

Historically, many high-performance Java libraries used `sun.misc.Unsafe` to directly read/write memory regions, access object fields by **offset**, perform **compare-and-swap** operations, or allocate native memory. While those techniques could help implement low-level data structures, they carried two major risks:

- **Correctness and memory-safety risk:** wrong offsets, invalid addresses, use-after-free, or improper memory ordering can cause unpredictable bugs, data races, or crash the entire process.
- **Upgrade risk:** `sun.misc.Unsafe` is an **unsupported internal API**, outside the Java SE contract. Its memory-access methods already have standard API replacements and are on a path toward **removal**.

**JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** marked many memory-access methods as **`@Deprecated(forRemoval = true)` starting in JDK 23**. **JEP 498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`** added **runtime warnings starting in JDK 24**. To control that behavior, the `java` launcher supports the flag:

```text
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

This lesson belongs to the **`sun.misc.Unsafe` Warnings** chapter in module `JAVA_VERSION_JAVA24`: properly understanding the **four modes**, observing warnings/stack traces/exceptions, and **replacing legacy code with `VarHandle` or the Foreign Function & Memory (FFM) API** rather than merely disabling warnings.

**Current applicability note, verified 29/11/2026:** On **JDK 24, 25 LTS, 26, and 27**, the flag above still defaults to **`warn`**. `deny` is **not yet** the default in JDK 27; the roadmap to change the default or remove the methods is intended for future releases, and **a specific release date must not be claimed without an official announcement**. Java 27 still includes `sun.misc.Unsafe`, but new software should not be written to depend on memory-access methods deprecated for removal.

### Learning Objectives

After reading this lesson, you will be able to:

1. Distinguish **compile-time deprecation warnings** from JEP 498 **runtime warnings**.
2. Explain and test `allow`, `warn`, `debug`, and `deny`, including warning frequency and exception type.
3. Understand why a single warning under `warn` **does not reveal every call site**.
4. Read `debug` stack traces and detect dependencies via `jdeps`, `javac`, and JFR.
5. Distinguish `--sun-misc-unsafe-memory-access` from `--illegal-native-access`, `--enable-native-access`, and `--add-opens`.
6. Replace field/array access with **`VarHandle`**, counters with **`AtomicInteger`** when appropriate, and off-heap memory with **`MemorySegment` + `Arena`**.
7. Design `deny` testing for CI/staging, assess risks from third-party libraries, and run a controlled JDK update process.

## 2. Versions and Status: Deprecated Does Not Mean Removed

| JDK | Change | What applications need to understand |
| --- | --- | --- |
| **JDK 9** | [JEP 193 — Variable Handles](https://openjdk.org/jeps/193) provides `VarHandle`. | Standard API for fields, arrays, atomic operations, ordering. |
| **JDK 22** | [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) becomes **final**. | Standard API for many off-heap use cases with bounds/lifetime checks. |
| **JDK 23** | [JEP 471](https://openjdk.org/jeps/471) — memory-access methods in `sun.misc.Unsafe` **deprecated for removal**. | Compilation can emit warnings; runtime options were prepared, though not yet warning by default like JDK 24. |
| **JDK 24** | [JEP 498](https://openjdk.org/jeps/498) — enables **runtime warning** by default. | `--sun-misc-unsafe-memory-access=warn` is the default. |
| **JDK 25 LTS** | JEP 498 continues to apply. | Do not use LTS as a reason to delay fixing unsupported code. |
| **JDK 26** | Modes remain available; `warn` is default per launcher. | Do not infer from early plans that `deny` is already default. |
| **JDK 27** | Oracle `java` manpage still states **`warn` is the default**. | Proactively test `deny` and migrate off Unsafe; methods still exist today, but replacements must be standard APIs. |

**Exact scope:** JEP 498 applies to **the memory-access methods of `sun.misc.Unsafe`** listed/marked as unsupported, **not every API with "Unsafe" in its name or every JVM operation**. Merely `import sun.misc.Unsafe;` or declaring a field of type `Unsafe` does not necessarily produce a runtime warning; the warning appears when **a memory-access method within JEP scope is invoked**.

JDK 23 may already warn **at compile time** due to `@Deprecated(forRemoval=true)`, whereas JDK 24 is the milestone changing **default runtime warnings**. Both kinds of warnings should be tested separately.

**Future direction, not current state:** OpenJDK intends to gradually progress toward default `deny` and then removal of the memory-access methods. From older plans mentioning "JDK 26 or later," **do not infer that JDK 26/27 has switched to deny**: check the manpage and behavior of the exact JDK you are deploying.

## 3. How Do the Four Modes Work?

| Mode | Executes the memory-access method? | Runtime diagnostics | Meaning |
| --- | --- | --- | --- |
| **`allow`** | **Yes** | **No runtime warning** from this mechanism. | Only a temporary compatibility measure; masks upgrade risk. |
| **`warn`** | **Yes** | Prints a warning on the **first memory-access method call**, **at most one warning for the entire JVM**. | **Default on JDK 24–27**; indicates code using Unsafe still exists. |
| **`debug`** | **Yes** | Prints **a warning line and stack trace for every call** to a memory-access method. | Finds **call sites** in the app/dependencies; verbose logs and overhead. |
| **`deny`** | **No** | Throws **`UnsupportedOperationException` on every use** of a restricted memory-access method. | Fail-fast to uncover apps not ready when methods are blocked/removed. |

### 3.1. `allow` — Lets Calls Pass, Without Making Methods Standard APIs

```bash
java --sun-misc-unsafe-memory-access=allow -jar app.jar
```

`allow` lets **legacy code keep running silently** with respect to JEP 498 warnings. It does **not**:

- Turn `sun.misc.Unsafe` into an API guaranteed compatible by Java SE.
- Fix memory corruption, invalid offsets, data races, or GC/CPU costs.
- Prevent the compiler from warning on internal/deprecated APIs if source still references them.
- Guarantee code will keep compiling when memory-access methods are removed in future JDKs.
- Automatically grant **JNI/FFM native access** to a module.

**When to use?** Only during a controlled transition: the library has been inventoried, has an issue/owner and replacement plan, and has been tested on the target JDK. In production needing short-term continuity, `allow` can reduce log volume, yet **is not a long-term solution** and suppresses a useful signal.

### 3.2. `warn` — One Warning for the Whole Process, Not per Method/Module

```bash
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

This is the **JDK 24–27 default mode**. The JVM lets the method execute while printing **one warning the first time an affected memory-access method is encountered**.

For example, an application uses:

```text
sun.misc.Unsafe.getInt(...)
sun.misc.Unsafe.putInt(...)
sun.misc.Unsafe.compareAndSwapInt(...)
```

If all three are called multiple times, `warn` **does not print three warnings**. Do not conclude there is only one place using Unsafe just because the console shows a single warning: **the limit is one warning per JVM**, not per class, method, or JPMS module.

The warning is written to **stderr**. Output may interleave with library logs/stderr, and exact text may vary between JDK builds. Do not write regex tests depending on every character of an illustrative message.

### 3.3. `debug` — Finding All Call Sites in Active Workloads

```bash
java --sun-misc-unsafe-memory-access=debug -jar app.jar
```

In `debug`, **every call** to a detected memory-access method produces a **warning line and stack trace**. Stack traces help locate:

- The Java class and method calling `sun.misc.Unsafe`.
- Intermediate libraries along the call chain: buffers, serializers, database drivers, frameworks, native transports.
- Specific code paths triggered only under certain options or workloads.
- Cases where a third-party library, rather than direct application code, is the warning source.

**Do not leave `debug` enabled on high-load production** without evaluating overhead: a hot loop can invoke a method millions of times and generate enormous stack-trace output, impacting latency, CPU, disk, and logging systems. Run against a **representative staging/test workload**, preferably with a controlled number of requests, and handle logs per security policy.

### 3.4. `deny` — Blocking Every Use with `UnsupportedOperationException`

```bash
java --sun-misc-unsafe-memory-access=deny -jar app.jar
```

If code reaches a restricted memory-access method, it **is not executed** and the JVM throws **`java.lang.UnsupportedOperationException`**. The exception may be wrapped by frameworks or class initialization; for example, a failure inside a `static` initializer may surface as `ExceptionInInitializerError`. Follow the **root cause**, not just the outermost message.

**`deny` is a very useful readiness check**, though not yet the JDK 27 default. The goal of testing is to make code **pass under `deny` without needing `allow`**, by swapping APIs and updating dependencies.

### 3.5. Decision Diagram

```mermaid
flowchart TD
    A["App using sun.misc.Unsafe memory access?"] --> B{"Goal"}
    B -->|"Initial discovery"| C["warn (default)"]
    B -->|"Trace call sites"| D["debug in test/staging"]
    B -->|"Verify migration"| E["deny in CI/staging"]
    B -->|"Emergency transition"| F["Short-term allow with owner"]
    C --> G["jdeps + review dependencies"]
    D --> G
    E --> G
    F --> G
    G --> H["Replace with VarHandle / FFM / standard APIs"]
    H --> I["Rerun deny and regression/performance tests"]
```

**Principle:** The four modes are **diagnostic/transitional tools**, not four different memory-safety standards. Replacement APIs and testing address the root problem.

## 4. Tryable Example: Triggering the `sun.misc.Unsafe` Runtime Warning

This example **intentionally invokes an internal API to illustrate JEP 498**. Do not copy the technique of grabbing the `theUnsafe` singleton or accessing objects by offset into new production code. Section 6 provides the proper implementation using standard APIs.

### 4.1. File `UnsafeModeDemo.java` (For Legacy Testing Only)

```java
import java.lang.reflect.Field;
import sun.misc.Unsafe;

public final class UnsafeModeDemo {
    static final class Counter {
        int value = 7;
    }

    private static Unsafe unsafeForTest() throws Exception {
        // Using reflection solely to simulate a legacy dependency.
        // Do not use this technique in new applications/libraries.
        Field field = Unsafe.class.getDeclaredField("theUnsafe");
        field.setAccessible(true);
        return (Unsafe) field.get(null);
    }

    public static void main(String[] args) throws Exception {
        Unsafe unsafe = unsafeForTest();

        Counter counter = new Counter();
        Field valueField = Counter.class.getDeclaredField("value");
        long offset = unsafe.objectFieldOffset(valueField);

        // Memory-access methods warned/blocked by JEP 498.
        int before = unsafe.getInt(counter, offset);
        unsafe.putInt(counter, offset, 42);
        int after = unsafe.getInt(counter, offset);

        System.out.println("Before = " + before);
        System.out.println("After = " + after);
    }
}
```

**Note:** The example uses `getInt(Object,long)` and `putInt(Object,long)` on **a valid field** supplied by `objectFieldOffset`; it does not attempt to read/write arbitrary memory addresses. Even so, it remains an **unsupported API** with no guarantee of compatibility when JDK/HotSpot layouts change. Also never retain offsets across object lifetimes or assume identical offsets across all JDKs.

Some compilers report multiple warnings simultaneously:

- Warning because `sun.misc.Unsafe` is an **internal proprietary API**.
- Warning for methods marked **deprecated for removal**.
- Runtime warning per `--sun-misc-unsafe-memory-access` **only when executed**.

Those compiler warnings are **expected in this demo**; do not suppress `-Xlint` and consider it migrated.

### 4.2. Compile and Run with JDK 24–27

```bash
java -version
javac -version

javac --add-modules jdk.unsupported \
      -Xlint:deprecation -Xlint:removal \
      UnsafeModeDemo.java

# 1) allow: does not print JEP 498 runtime warning.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=allow \
     UnsafeModeDemo

# 2) warn: at most one warning, program still runs.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=warn \
     UnsafeModeDemo

# 3) debug: memory accesses print corresponding traces.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=debug \
     UnsafeModeDemo

# 4) deny: program fails at the first memory-access method.
java --add-modules jdk.unsupported \
     --sun-misc-unsafe-memory-access=deny \
     UnsafeModeDemo
```

The commands above use the **Linux/macOS shell** line-continuation symbol `\`. On Windows PowerShell or `cmd.exe`, place each `java` command on **one line** (do not copy `\` as a line continuation).

For `allow`/`warn`/`debug`, the business output is:

```text
Before = 7
After = 42
```

**Warnings/stack traces may appear on stderr** before the output on `stdout`. With `deny`, the program **does not complete both lines**, because a restricted memory-access method throws `UnsupportedOperationException`. Depending on the JDK version, `objectFieldOffset` or `getInt` may be the first blocked point; check the stack trace instead of hardcoding the failing method name.

### 4.3. Observation Table

| Runtime command | Field data after run | Diagnostic channel | Process outcome |
| --- | --- | --- | --- |
| `allow` | `42` | No JEP 498 warning | Completes unless other errors occur. |
| `warn` | `42` | **At most one warning** on stderr | Completes unless other errors occur. |
| `debug` | `42` | Warning/stack trace at each restricted use | Completes but log volume may be high. |
| `deny` | `42` not guaranteed to be written | `UnsupportedOperationException`/stack trace | Fails if exception is unhandled. |

**Clear distinction:** `deny` here throws **`UnsupportedOperationException`**, **not `IllegalCallerException`** (the exception type `--illegal-native-access=deny` uses for restricted JNI/FFM access).

## 5. Relationship Between Unsafe Methods, Byte Offsets, Heap, and Native Memory

### 5.1. Operation Types Found in Legacy Code

| Old requirement | `sun.misc.Unsafe` API examples | Supported replacement direction |
| --- | --- | --- |
| Object field read/write | `getInt(object, offset)`, `putObject(...)` | `VarHandle` or normal field/`volatile` access. |
| CAS on fields | `compareAndSwapInt`/`compareAndSwapObject` | `VarHandle.compareAndSet`, `AtomicInteger`, `AtomicReference`. |
| Expressing memory ordering | `getIntVolatile`, `putOrderedInt`, fences | `VarHandle.getVolatile/setRelease` and matching access modes/fences. |
| Off-heap allocation | `allocateMemory`, `reallocateMemory`, `freeMemory` | `Arena` and `MemorySegment` (FFM API). |
| Off-heap read/write | `getInt(address)`/`putInt(address, x)` | `MemorySegment.get/set(ValueLayout, offset)`. |
| Simple byte buffers | Raw memory addressing | `ByteBuffer`/`IntBuffer`, `ByteBuffer.allocateDirect` when suitable. |

**The table maps by intent, not a 1:1 mapping for every semantic.** Each Unsafe operation may carry distinct memory-ordering, access-width, alignment, or side-effect traits; migrated code must be checked against the **Java Memory Model** and replacement Javadoc. Never replace `compareAndSwapInt` with `x = x + 1` when multiple threads share data.

### 5.2. Why Are Offsets Dangerous Long-Term?

A `long offset` passed to Unsafe can represent a field position inside an object or, depending on the overload, an off-heap address. For maintenance:

- **Field layout is not a Java SE contract**: compact object headers, GC, field packing, and JVM implementations can alter representation.
- Using the wrong object with an offset can read/write a **field of a different type** or an invalid region.
- The JVM does not automatically enforce bounds/lifetime/type safety checks as standard APIs do.
- A shared off-heap buffer may already be freed while another thread still accesses it.
- Code may work on one JVM yet fail on another JVM/CPU, or fail only under concurrent load.

Starting in JDK 27, **Compact Object Headers** are enabled by default in HotSpot per JEP 534; this is another example showing that assuming fixed offsets/heap layout is an operational risk. **Do not infer that compact headers are the direct cause of JEP 498 warnings** — they are **two separate changes** carrying the same lesson about avoiding internal APIs.

## 6. Replacing Object Fields with `VarHandle` on Modern Java

**`VarHandle`** (JEP 193, standard since Java 9) provides access modes with well-defined **types, field coordinates, and memory-ordering semantics**. Code does not need to know which offset a field occupies.

### 6.1. `VarHandleCounterDemo.java` — Standalone Runnable Example

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleCounterDemo {
    private static final class Counter {
        volatile int value = 7;
    }

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        int before = (int) VALUE.getVolatile(counter);
        boolean updated = VALUE.compareAndSet(counter, 7, 42);
        int after = (int) VALUE.getVolatile(counter);

        System.out.println("Before = " + before);
        System.out.println("CAS succeeded = " + updated);
        System.out.println("After = " + after);
    }
}
```

Run on **JDK 24–27** (no preview or native-access flags needed):

```bash
javac --release 24 VarHandleCounterDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleCounterDemo
```

Expected output:

```text
Before = 7
CAS succeeded = true
After = 42
```

**Key points:**

- `findVarHandle` requires valid access permission to the field when creating the handle.
- `getVolatile` performs a volatile read; `compareAndSet` is atomic per the `VarHandle` contract.
- No `sun.misc.Unsafe` and no dependency on `jdk.unsupported`.
- Running with **`deny` still succeeds**, showing this code does not invoke the blocked Unsafe memory-access methods.
- When writing concurrent algorithms, distinguish `get/set`, `getOpaque`, `getAcquire`/`setRelease`, `getVolatile`/`setVolatile`, and atomic access modes. You cannot switch to a weaker mode just to boost a benchmark while ignoring happens-before requirements.

**If you only need a counter:** `AtomicInteger` or `LongAdder` can be simpler than `VarHandle`. There is no need to write a manual CAS loop when Java SE already provides the right abstraction.

### 6.2. Array Elements Also Have `VarHandle`

Illustrative snippet using `MethodHandles.arrayElementVarHandle`:

```java
VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
int[] values = {7, 8, 9};

int first = (int) element.get(values, 0);
element.set(values, 0, 42);
boolean success = element.compareAndSet(values, 1, 8, 80);

System.out.println(first);    // 7
System.out.println(success);  // true
```

This is an **integration snippet**, assuming `MethodHandles`/`VarHandle` are already imported. You use the **array index**, not a memory address computed from a base offset and element stride not guaranteed by Java SE.

## 7. Replacing Raw Off-Heap Access with FFM `MemorySegment`/`Arena`

The **Foreign Function & Memory API** became final in **JDK 22 (JEP 454)**. For allocating and reading/writing memory outside the Java heap, `MemorySegment` represents a **bounded** memory region, while `Arena` manages its **lifetime**.

### 7.1. `OffHeapSafeDemo.java` — Standalone Runnable Example

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class OffHeapSafeDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            // Allocate exact size and alignment for one int.
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println("Value = " + value);
            System.out.println("Bytes = " + segment.byteSize());
        } // Arena closes: native region owned by the arena is freed.
    }
}
```

Compile and run with **JDK 24–27**:

```bash
javac --release 24 OffHeapSafeDemo.java
java --sun-misc-unsafe-memory-access=deny OffHeapSafeDemo
```

Expected output:

```text
Value = 42
Bytes = 4
```

**Important points:**

1. `MemorySegment.set/get` uses **`ValueLayout.JAVA_INT`** and a **byte offset**; the JVM enforces region bounds and appropriate lifetime.
2. `Arena.ofConfined()` binds the memory region to the **owning thread**; do not pass the segment to another thread and use it arbitrarily. If sharing across threads is needed, look at `Arena.ofShared()` and synchronization contracts.
3. `try-with-resources` closes the arena cleanly; **do not keep using the segment after the arena closes**.
4. In this example, normal `Arena` allocation and `MemorySegment` read/write **do not require `--enable-native-access`**. Other **FFM restricted methods** such as `Linker.downcallHandle` or `SymbolLookup.libraryLookup` may require that flag. Do not equate using FFM memory access with calling native code.
5. FFM provides **spatial/temporal safety** that Unsafe's raw address API lacks; however, Java logic still must handle encoding, byte order, alignment, and concurrency properly.

### 7.2. Choosing a Replacement by Need

| Problem | Preferred API | Notes |
| --- | --- | --- |
| Atomic counter/accumulator | `AtomicInteger`, `LongAdder` | Simple, easy to test, clear concurrency semantics. |
| Object field access with multiple access modes | `VarHandle` | Checked field type/coordinates, CAS, acquire/release, volatile. |
| Primitive array processing | Java arrays/`VarHandle`/`Arrays`/`ByteBuffer` | Do not use raw array base offsets. |
| Off-heap buffer with explicit lifetime | `MemorySegment` + `Arena` | Bounded memory and scope, easy resource management. |
| Binary data structures in native memory | `MemoryLayout` + `VarHandle` / `MemorySegment` | Explicit byte order, alignment, field layout. |
| Calling native C functions | FFM `Linker`/`SymbolLookup` or JNI when mandatory | Has a **separate native access mechanism**; needs ABI/OS testing. |

**Do not mechanically turn every `sun.misc.Unsafe` call into a `MemorySegment`.** If the data is a **Java heap object**, prefer `VarHandle`/Java fields. If the data is **native memory**, use FFM. Questions of type, memory ordering, and lifetime dictate the proper migration.

## 8. Distinguishing Three Easily Confused CLI Mechanisms

In JDK 24–27 there are at least three distinct concerns:

| CLI option | Scope | Runtime warning/exception | Conclusion |
| --- | --- | --- | --- |
| **`--sun-misc-unsafe-memory-access=...`** | Memory-access methods of **`sun.misc.Unsafe`**. | `warn`: at most one **JVM-wide**; `debug`: each call + trace; `deny`: **`UnsupportedOperationException`**. | Focus of JEP 498. |
| **`--illegal-native-access=...`** | Restricted JNI library loading/native method binding and restricted FFM methods. | `warn`: at most one **per module**; `deny`: **`IllegalCallerException`**. | **JEP 472** policy, distinct from Unsafe. |
| **`--enable-native-access=M1,M2/ALL-UNNAMED`** | Grants named/unnamed **modules** permission to use restricted native operations. | Permits valid JNI/FFM without warning. | **Does not** make `sun.misc.Unsafe` memory-access methods supported or exempt from `deny`. |

For example, an app using **both Unsafe and FFM downcalls** may need **two independent flag groups** during testing:

```bash
java --sun-misc-unsafe-memory-access=deny \
     --illegal-native-access=deny \
     --enable-native-access=com.example.ffi \
     --module-path mods \
     --module com.example.app/com.example.app.Main
```

This is a **command template** for an app with those modules, not a standalone runnable demo. It will **block Unsafe** everywhere while **allowing restricted FFM/JNI** in `com.example.ffi`, without automatically granting access to other modules.

**Commonly misused flags also fail to fix the problem:**

- `--enable-preview`: enables preview language/API features; JEP 498 is **not preview**.
- `--add-opens` and `--add-exports`: adjust encapsulation/module access; **do not override Unsafe `deny`**.
- `--illegal-access`: legacy reflective access mechanism obsolete since JDK 17, **does not apply to this warning**.
- `-Djava.library.path`: locates shared libraries; **unrelated** to calling `getInt`/`putInt` on Unsafe.
- `--add-modules jdk.unsupported`: makes the module resolvable when needed for legacy demos; **does not silence runtime warnings or bypass `deny`**.
- There is no syntax like `--sun-misc-unsafe-memory-access=com.vendor.library` to allow a single module. **The four modes of this flag apply JVM-wide**.

## 9. Diagnosing Warning-Producing Libraries: Compiler, `jdeps`, Runtime Trace, JFR

A single warning under `warn` only tells you that **at least one unsupported memory-access method has been called**; it does not prove all dependencies have been discovered.

### 9.1. Compile-Time Warnings and Code Review

When compiling legacy source:

```bash
javac -Xlint:deprecation -Xlint:removal MyLegacyClass.java
```

The compiler may report:

- References to **internal/proprietary APIs** like `sun.misc.Unsafe`.
- Calls to methods **deprecated for removal**.
- Other warnings caused by dependencies/JDK source target.

**Compile-time checks do not replace runtime tests:** a precompiled third-party JAR will not necessarily be recompiled with your app code, and your Java source may not import Unsafe while still using it indirectly via a library.

### 9.2. `jdeps --jdk-internals` to Find Static References

For a packaged application:

```bash
jdeps --jdk-internals --recursive app.jar
```

If libraries are on the classpath:

```bash
jdeps --jdk-internals --recursive \
      --class-path "lib/*" \
      app.jar
```

The output can point out **classes depending on `sun.misc.Unsafe`** and suggest replacements. This works well for dependency inventory. However:

- `jdeps` analyzes **static bytecode**, so it cannot always detect obtaining `Unsafe` via reflection, method handles, or dynamically generated code.
- `jdeps` does not promise to list every **method invocation** happening at runtime.
- A `multi-release JAR` may contain JDK-specific code paths; use `--multi-release <version>` when appropriate and run on the real JDK.
- If a dependency is absent from the analysis scope, "none found" output **does not prove** all paths are clean.

### 9.3. Runtime `debug` to Pinpoint Actual Call Sites

Run a representative workload in staging:

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

A stack trace might follow this pattern:

```text
Application: Service.process(...)
  -> Library: FastBuffer.read(...)
  -> Library: LegacyMemory.readInt(...)
  -> sun.misc.Unsafe.getInt(...)
```

This is an **illustrative call-stack model**, not verbatim output. Associate each stack trace with:

1. The **dependency and version** containing the method calling Unsafe.
2. The active feature, trigger, and invocation frequency.
3. Whether a fixed library version or replacement API already exists.
4. Regression tests to run after replacing the library.
5. Resource limits in the debug environment (avoid endless stack trace loops).

If log volume grows too large, **do not switch to full-time production debug**. Reduce the workload/limit test requests, or combine with static analysis tools to narrow down call sites to trace.

### 9.4. JFR `jdk.DeprecatedInvocation` Assists Observation

Since JDK 23, **Java Flight Recorder** includes the **`jdk.DeprecatedInvocation`** event related to calls to terminally deprecated methods. You can enable a recording in a test environment:

```bash
java -XX:StartFlightRecording=filename=unsafe-review.jfr,dumponexit=true \
     --sun-misc-unsafe-memory-access=warn \
     -jar app.jar

jfr print --events jdk.DeprecatedInvocation unsafe-review.jfr
```

That a JFR event is supported does not mean **every default recording configuration enables every event or captures full stacks**. If the output shows no events, check settings, duration, sampling, workload, and JDK build; do not conclude there are no deprecated calls. JFR, logs, and static scans **complement each other**, rather than replacing one another.

**Data safety:** stack traces/recordings can contain package names, classloader info, command lines, and sensitive metadata. Restrict access, retention period, filtering, and deletion procedures for diagnostic artifacts.

## 10. Reading `deny` Results Correctly in Tests and CI

### 10.1. Why Must You Run Realistic Workloads?

An application may call Unsafe only when:

- Initializing a native/optimized network transport path.
- Serializing a specific kind of object.
- Creating a specialized data structure under high load.
- Executing a code path specific to another CPU/OS/JDK version.
- Triggering a conditional fallback or fast path.
- Lazy-loading a specific class inside a module/plugin.

Merely running `java --sun-misc-unsafe-memory-access=deny -version` **never executes the application** and cannot confirm the code is clean. You need **integration tests** covering real functionality and key dependencies.

### 10.2. Test Matrix

| Scenario | Expectation | Interpreting the result |
| --- | --- | --- |
| Legacy demo, `allow` | Runs, no JEP 498 warning. | Does not prove long-term safety/compatibility. |
| Legacy demo, `warn` | At most **one** warning, still allows code to run. | At least one unmigrated memory-access call exists. |
| Legacy demo, `debug` | Warning and trace for each flagged call. | Traces call sites; incurs overhead/log volume. |
| Legacy demo, `deny` | `UnsupportedOperationException` if restricted code runs. | Must fix code or upgrade dependency. |
| `VarHandle` demo, `deny` | Runs normally. | Example code does not depend on Unsafe memory-access methods. |
| `MemorySegment` demo, `deny` | Runs normally. | This off-heap code uses standard APIs; still need to test bounds/lifetime. |
| Library using dynamic reflection, simple unit test only | May neither warn nor throw. | Insufficient coverage; run integration/staging tests. |
| Swap third-party JAR and test `deny` | All key paths run without UOE. | Better, though still need performance/semantic regression checks. |
| Two libraries both using Unsafe, `warn` | May still see only one warning. | Use `debug`/static scan so the second library is not missed. |
| Enable `--enable-native-access` while running Unsafe `deny` | Still throws UOE if memory-access method is called. | Two independent policies. |

### 10.3. Automating Without Masking Errors

A suitable pipeline:

1. **Inventory:** run `jdeps --jdk-internals` on application code and dependencies, recording owner/version list.
2. **Warnings check:** run the test suite with `warn` and capture stderr on JDK 24+; remember one warning does not list all sites.
3. **Call-site diagnosis:** use `debug` on a bounded staging workload, correlating call stacks.
4. **Remediation:** upgrade libraries, replace APIs, isolate hard-to-replace legacy code, and test correctness.
5. **Fail-fast:** run **`deny`** in CI/staging; keep tests failing while restricted operations remain.
6. **Regression:** test concurrency, native memory lifetime, memory leaks, serialization, platform portability, and performance.
7. **Rollout:** gradual canary/JDK upgrade; monitor `UnsupportedOperationException`, startup errors, and logic bugs.
8. **Policy:** do not treat `allow` as the destination; set a deadline to remove temporary flags and assign an owner.
9. **Recheck:** whenever upgrading JDK/vendor/dependencies, rerun the inventory and integration tests rather than relying on old reports.

Note **not to eliminate all libraries using native code** just because an Unsafe warning is present: many native/FFM applications are legitimate. The goal is to remove **unsupported memory-access methods of `sun.misc.Unsafe`**, not ban all off-heap memory access.

## 11. Real Dependency Scenario: Indirect Warnings

Suppose a service uses a networking/serialization library with an optimized buffer implementation. When upgrading JDK 23 → 24, the application starts seeing:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: ... 
```

This is an **illustrative message pattern**, as actual output varies by JDK/build. Investigation workflow:

- **Do not immediately blame service source code.** The library may call Unsafe in a code path unknown to the application.
- Check the **dependency version**; a newer release may have moved to `VarHandle`/FFM or have a compatible fast path.
- Consult the library provider's release notes/compatibility guides for JDK 24–27.
- Run `jdeps` to find static dependencies, `debug` to obtain actual stack traces, and `deny` to verify after upgrading.
- If the library still relies on Unsafe, evaluate the cost of upgrading, replacing the library, or temporarily configuring `allow` **with documented rationale and deadline**.
- Do not add `--add-opens=java.base/java.lang=ALL-UNNAMED`, `--enable-native-access=ALL-UNNAMED`, or `--enable-preview` as a "catch-all cure": they **do not disable JEP 498**.

### 11.1. Avoid Inferring "No Warnings" Means "No Risk"

Disappearing warnings can happen because:

1. The dependency was fixed — **the desired outcome**.
2. `allow` was selected — **warnings are hidden**.
3. The workload did not enter the old code path — **insufficient coverage**.
4. Some runtime/library chose another fast path — **must test on target OS/JDK**.
5. The legacy operation has not run since JVM startup — **may surface in production hours later**.

For stronger confidence, test `deny` on critical paths and check the dependency graph. Still, even passing `deny` only confirms **executed paths** called no blocked methods; it does not prove no unexecuted call site exists.

## 12. Common Misconceptions and Pitfalls

| False claim / symptom | Accurate explanation and handling |
| --- | --- |
| "JDK 24 deleted `sun.misc.Unsafe`." | **No**. JDK 24 added default runtime warnings; methods were deprecated for removal in JDK 23. |
| "JDK 27 already defaults to `deny`." | **False**. Oracle JDK 27 `java` manpage still documents default **`warn`**. |
| "`allow` makes Unsafe a supported API." | **False**. It only skips the runtime warning; code remains unsupported and at risk of removal. |
| "`warn` emits one warning per module." | **False** for JEP 498: at most **one warning JVM-wide**. The per-module mechanism is **`--illegal-native-access`**. |
| "`debug` logs the trace only once." | **False**. Warning + stack trace on **every call to a memory-access method**. |
| "`debug` is safe to keep on long-term in production." | No. Hot loops can generate huge log volumes and raise CPU/latency. |
| "`deny` throws `IllegalCallerException`." | **False**. JEP 498 throws **`UnsupportedOperationException`**. `IllegalCallerException` belongs to native-access restrictions. |
| "Obtaining an `Unsafe` instance already triggers the warning." | Not necessarily; the runtime warning is tied to **in-scope memory-access methods**. |
| "Merely importing `sun.misc.Unsafe` is enough to test `deny`." | No. You must **execute** the code path calling a restricted method. |
| "Compiler warnings and runtime warnings are the same." | Different: compiler warns on internal/deprecated APIs; JEP 498 warns per **runtime mode**. |
| "Adding `--enable-native-access=ALL-UNNAMED` fixes Unsafe `deny`." | **No**; two separate mechanisms. |
| "`--add-opens` or `--enable-preview` can disable JEP 498." | **No**. |
| "Having `jdk.unsupported` on the classpath makes it officially supported." | **No**. Having the module does not mean memory-access methods are guaranteed. |
| "`VarHandle` is always equivalent to every Unsafe method." | No; must check **memory ordering, atomicity, type, alignment**. |
| "`Arena.allocate` still requires `--enable-native-access`." | Managed memory allocation/read/write like the FFM demo is usually **not restricted**; downcalls and certain other FFM methods have separate permissions. |
| "No warning means the dependency is clean." | Not necessarily: `allow` might be set or the code path was never hit. |
| "Passing `deny` is enough, no performance testing needed." | No; replacements can alter layout, overhead, and semantics, requiring regression/benchmark checks. |
| "Using `Unsafe` to bypass bounds checks is always faster than standard APIs." | Not guaranteed; modern JVMs optimize `VarHandle` and FFM, and gains depend on workload/CPU/JIT. |

## 13. Practice Exercises and Upgrade Checklist

### 13.1. Exercises

1. Compile `UnsafeModeDemo.java` on JDK 24 and observe compiler warnings. Explain why compile warnings appear **before running**.
2. Run the demo with **`allow`**, **`warn`**, **`debug`**, and **`deny`**. Record output, warning count, stack trace count, and exceptions.
3. In the demo, add 10 calls to `getInt`. Why does `warn` still produce at most one warning while `debug` can produce more traces?
4. Run `deny` and distinguish `UnsupportedOperationException` from Unsafe versus `IllegalCallerException` from JNI/FFM native-access restrictions.
5. Replace the demo with `VarHandleCounterDemo` and run with `deny`. Explain why `compareAndSet` remains valid and has atomic semantics.
6. Write an `AtomicInteger` equivalent, comparing readability/maintainability against a custom `VarHandle`.
7. Run `OffHeapSafeDemo` and try reading past `MemorySegment.byteSize()` (in tests only). Explain FFM bounds protection.
8. Run `jdeps --jdk-internals --recursive app.jar` and use `debug` to locate a dependency calling Unsafe. Why might the two tools report different sets of call sites?
9. Inspect JFR `jdk.DeprecatedInvocation` and explain why missing events do not by themselves prove there are no deprecated methods.
10. Tabulate scenarios where `allow` produces "no warnings" yet `deny` still fails.
11. Design a test matrix for a networking/serialization library on JDK 24, JDK 25 LTS, and JDK 27, covering OS, CPU architecture, workload, concurrency, and latency.
12. Write a transition plan with a clear owner/deadline, specifying when `allow` can be removed, when a new library release goes out, and when `deny` checks become mandatory in CI.

### 13.2. Pre-Release Checklist

- [ ] Verified exact JDK/runtime version and confirmed `--sun-misc-unsafe-memory-access` is passed to the **application JVM**, not just `javac`.
- [ ] Aware that **JDK 24–27 default to `warn`**; do not confuse roadmap with current state.
- [ ] Used `debug` on a bounded workload to uncover call sites and offending libraries.
- [ ] Ran `jdeps --jdk-internals` on the application and third-party dependencies.
- [ ] Fixed code using heap-object offsets with `VarHandle` or appropriate field/atomic APIs.
- [ ] Fixed off-heap allocation/access code with `Arena`/`MemorySegment`/`MemoryLayout`.
- [ ] Preserved memory ordering, concurrency semantics, byte order, alignment, bounds, and lifetime.
- [ ] Did not use `--add-opens`, `--enable-native-access`, or `--enable-preview` as workarounds for JEP 498.
- [ ] Ran `--sun-misc-unsafe-memory-access=deny` in CI/staging across critical code paths.
- [ ] If production temporarily uses `allow`, documented **owner, reason, deadline, replacement version**, and monitoring.
- [ ] Retested whenever updating JDK, dependencies, OS, container image, or Java agents.
- [ ] Measured logic correctness, throughput, allocation, CPU, GC, and p95/p99 after migrating.

## 14. Official Sources and Conclusion

### 14.1. Current Reference Documentation

- [OpenJDK JEP 498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498): runtime warning behavior since JDK 24 and the four modes `allow/warn/debug/deny`.
- [OpenJDK JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471): JDK 23 marked memory-access methods deprecated for removal.
- [Oracle JDK 24 — `java` launcher, `--sun-misc-unsafe-memory-access`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): modes and default `warn`.
- [Oracle JDK 27 — `java` launcher, `--sun-misc-unsafe-memory-access`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirms **JDK 27 still defaults to `warn`**, `debug` reports each use, `deny` throws `UnsupportedOperationException`.
- [Oracle JDK 27 — Migration Guide: Plan for Removal of `sun.misc.Unsafe`](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): internal API still exists but migration is recommended.
- [Oracle JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): deprecated for removal status, not to be confused with already removed.
- [OpenJDK JEP 193 — Variable Handles](https://openjdk.org/jeps/193): standard solution for fields/arrays, atomic operations, and memory ordering.
- [Oracle JDK 27 — `VarHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): `get/set`, `getVolatile`, `compareAndSet`, and access modes.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API final since JDK 22.
- [Oracle JDK 27 — `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html), [`Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): bounds, lifetime, controlled off-heap memory.
- [Oracle JDK 27 — `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): `--jdk-internals` to find classes depending on JDK internal APIs.
- [Oracle JDK 27 — `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html), [Inside Java — Evolving Java's Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/): `jdk.DeprecatedInvocation` event and context for preparing to replace unsupported APIs.

### 14.2. Conclusion

**Remember:** `--sun-misc-unsafe-memory-access` governs **unsupported memory-access methods of `sun.misc.Unsafe`**: **`allow`** proceeds silently, **`warn`** proceeds and **warns at most once/JVM-wide**, **`debug`** proceeds while printing **warning + stack trace on every call**, and **`deny`** blocks and throws **`UnsupportedOperationException`**. On **JDK 24–27, `warn` remains the default**. This is a **different mechanism from `--illegal-native-access`**: native access warns per module and uses `IllegalCallerException` under `deny`. To prepare a sustainable upgrade, **locate call sites using `debug`/`jdeps`, migrate heap access to `VarHandle` and off-heap access to `MemorySegment`/`Arena`**, and run **`deny` in CI/staging**. `allow` is only a time-bound transitional measure, not a way to keep `sun.misc.Unsafe` indefinitely.
