# Distinguishing Terminally Deprecated APIs from Removed APIs

> **Chapter: `sun.misc.Unsafe` Warnings — Java 24.** **JEP 471** marked many memory-access methods of `sun.misc.Unsafe` as **deprecated for removal** in **JDK 23**. Moving to **JDK 24**, **JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe** added a **runtime warning** when methods in this category are called. **A warning does not mean the API has been deleted**: in **JDK 27 (09/2026)**, Oracle's migration guide still lists those memory-access methods under **deprecated for removal**, not that all of `sun.misc.Unsafe` has vanished. A method that **has actually been removed** is no longer supported in that version's API/runtime, resulting in compile errors or linkage/execution errors with older bytecode. This lesson focuses on accurately identifying status, testing warnings on JDK 24+, and migrating to **`VarHandle`** for Java heap memory and the **Foreign Function & Memory API** for off-heap memory. Starting new projects with `sun.misc.Unsafe` is not recommended, even if flags are set to silence warnings.

## 1. Why Must We Distinguish Deprecation from Removal?

A legacy application or library may call methods in `sun.misc.Unsafe` to:

- Read/write object fields based on **offset**.
- Perform atomic/CAS operations on memory regions.
- Allocate, read/write, and free **off-heap memory** using raw addresses.
- Optimize buffers, serialization, concurrent data structures, and certain networking libraries.

These practices were used before Java offered standard APIs with stronger semantics. However, working directly with addresses/offsets without full safety checks can cause **memory corruption, JVM crashes, data races, use-after-free**, or discrepancies caused by implementation changes.

**Modern JDKs provide two official replacement paths:**

- **`java.lang.invoke.VarHandle`** — standard API since **JDK 9, JEP 193** for operating on fields, array elements, and locations with explicit coordinates/types on the Java heap. Includes memory access modes such as plain, acquire, release, volatile, and compare-and-set.
- **`java.lang.foreign.MemorySegment`, `Arena`, and `ValueLayout`** — the **Foreign Function & Memory (FFM) API**, **final in JDK 22, JEP 454**, for managing and accessing off-heap memory regions within checked lifetime and access boundaries.

The goal of replacement is not merely to **silence console logs**, but to **eliminate reliance on calls that Java SE does not commit to maintaining**.

## 2. Four Status Levels to Distinguish

| Status | Example | At compile time | At runtime | Appropriate action |
| --- | --- | --- | --- | --- |
| **Current, standard API** | `VarHandle`, `MemorySegment` | Supported on appropriate JDKs | Follows Java SE documentation contract | Prefer for new code |
| **Ordinary deprecation** — `@Deprecated(forRemoval=false)` | A Java API marked deprecated without a scheduled removal | Usually warns via `-Xlint:deprecation` | Usually still works | Plan replacement per documentation |
| **Terminal deprecation / deprecated for removal** — `@Deprecated(forRemoval=true)` | **`sun.misc.Unsafe` memory-access methods** per JEP 471 | **`[removal]`** warning when source calls directly | **May still exist and work**; JDK 24+ adds a separate runtime warning | Migrate early, test `=deny` to uncover risks |
| **Removed** | `sun.misc.Unsafe.defineClass` in **JDK 11**; `Unsafe.defineAnonymousClass` in **JDK 17** | New code calling removed methods **does not compile** | Legacy bytecode may hit **`NoSuchMethodError`** when resolving the call; other errors possible depending on the change | Rewrite using replacement API; cannot "silence warnings" to restore |

**Terminal deprecation is not a new annotation type**; it is the term for a deprecation marked **`forRemoval=true`**. It expresses intent to remove in the future, **without promising the exact JDK release in which removal will occur**.

**Distinguish scope:** JEP 471/498 refer to **the designated memory-access methods in `sun.misc.Unsafe`**, **not that the entire `sun.misc.Unsafe` class was removed in Java 24**. Some methods have different statuses and must be checked in the version-specific Javadoc.

### API Lifecycle Diagram

```mermaid
flowchart LR
    A["Supported API"] --> B["Deprecated"]
    B --> C["Deprecated for removal"]
    C --> D["Removed"]
    C --> E["JDK 24: runtime warning"]
    E --> F["warn / debug / allow / deny policy"]
    F --> C
    D --> G["Cannot be restored by warning flags"]
```

This is a **conceptual state model**, not a mandatory rule that every API passes through each step. Some APIs are removed after several releases, some stay deprecated for removal for quite a while, and some features are **permanently disabled before API removal**.

## 3. Java 23–27 Timeline: JEP 471 and JEP 498

| JDK | Confirmed fact | Do not infer |
| --- | --- | --- |
| **JDK 23** | **JEP 471** placed `@Deprecated(forRemoval=true)` on in-scope memory-access methods | Not yet removed |
| **JDK 24** | **JEP 498** added warnings **when calling** those methods; default `--sun-misc-unsafe-memory-access=warn` | Not all `sun.misc.Unsafe` methods were removed; an app with warnings will not necessarily crash right away |
| **JDK 25 LTS** | JEP 498 continues; legacy code may print runtime warnings | Does not guarantee app compatibility with every future JDK |
| **JDK 26** | Migration guide still lists memory-access methods as **deprecated for removal** | Do not claim `deny` is default if docs do not state it |
| **JDK 27** | Oracle Migration Guide still notes **deprecated for removal**; `java` launcher still documents `allow/warn/debug/deny`, default `warn` | Do not say these methods are "already removed in JDK 27" |

**Timing context:** as of 29/11/2026, Java 27 is a newer GA release, though Java 25 LTS often better suits long-term maintenance policies. When taking code to production, verify the actual **JDK vendor + patch**, rather than relying solely on the major release number.

### Examples of Methods *Actually* Removed

Two cases confirmed by Oracle release notes:

- **`sun.misc.Unsafe.defineClass`**: **removed in JDK 11**. Depending on need, the standard replacement API is **`MethodHandles.Lookup.defineClass`** (available since Java 9), subject to lookup/package restrictions.
- **`sun.misc.Unsafe.defineAnonymousClass`**: **removed in JDK 17**. The replacement path is **`MethodHandles.Lookup.defineHiddenClass`** or **`defineHiddenClassWithClassData`**.

These are **historical examples for recognizing "removed"**, not recommended coding patterns today. If using the Class-File API to generate/transform bytecode, the **Class-File API became final in Java 24 (JEP 484)**; however, **generating bytecode** and **defining a class into the JVM** are two distinct steps—do not confuse `ClassFile` with `Lookup.defineClass`.

### A Third State: Disabled While the API Still Exists

**JEP 486** in **JDK 24** **permanently disabled the Security Manager**; certain related APIs still remain in the platform in that release, yet **no longer provide sandbox functionality as before**. This case differs from both "deprecated for removal but still functional" and "removed method." Do not use the Security Manager as a protection mechanism for new applications.

## 4. Why Do Compile-Time Warnings Differ from Runtime Warnings?

There are **two completely separate systems**:

### A. `javac` Warnings

If source directly calls a method annotated with `@Deprecated(forRemoval=true)`:

```java
// Illustrates OBSOLETE API only, not recommended code:
sun.misc.Unsafe unsafe = /* Unsafe instance from legacy code */;
Object holder = /* application object */;
long offset = /* int field offset from legacy code */;
int oldValue = unsafe.getInt(holder, offset);
```

The snippet above is a **conceptual snippet**, not standalone compilable code (placeholders only represent inputs). When you have real source using it, check with:

```sh
javac -Xlint:removal LegacyFile.java
```

`javac` can emit a **`[removal]`** warning, pinpointing the method deprecated for removal. `-Xlint:removal` is **enabled by default** in JDK 24 `javac`; specifying it explicitly makes pipeline intent clear. You can use `-Werror` when you want to turn compiler warnings into build errors, but choose an appropriate scope to avoid blocking upgrades of dependencies the team does not yet control.

```text
warning: [removal] getInt(Object,long) in Unsafe
has been deprecated and marked for removal
```

The message is illustrative; exact wording and location depend on the method/source/JDK.

### B. JEP 498 Runtime Warnings

**Bytecode from older libraries may have been compiled earlier**, producing no `javac` warnings when you only compile a new project. JEP 498 therefore emits a warning **at the moment a memory-access method is executed** in the JVM:

```text
WARNING: A terminally deprecated method in sun.misc.Unsafe has been called
WARNING: sun.misc.Unsafe::... has been called by ...
WARNING: ... will be removed in a future release
```

This is a condensed message template, not fixed exact output for every JDK build.

**Merely importing or loading a class containing `Unsafe` is not enough:** the runtime mechanism warns when **calling a restricted memory-access method**, not simply when a class is loaded. Conversely, a third-party library can cause an application to emit warnings even if the application's own source never imports `Unsafe`.

| Question | `javac` removal warning | JEP 498 runtime warning |
| --- | --- | --- |
| When does it appear? | When compiling source using the API | When **executing a call** in scope |
| Catches precompiled dependencies? | Not necessarily | **Possibly**, if the code path executes |
| Configuration | `-Xlint:removal`, `-Werror` | `--sun-misc-unsafe-memory-access=...` |
| Proves the API is removed? | **No** | **No** |
| Used for what? | Finding and fixing outdated source | Finding runtime code paths and dependent libraries |
| Can you ignore warnings long-term? | Should not | Should not |

**Do not use `@SuppressWarnings("removal")` and consider it migrated**: this annotation only affects compiler warnings, does not fix runtime calls, and does not guarantee future compatibility.

## 5. Methods Subject to Warnings to Look For

Not limited to a single method. The following groups represent legacy behavior needing replacement:

| `sun.misc.Unsafe` memory-access operation group | Typical examples | Standard replacements to consider |
| --- | --- | --- |
| Reading/writing a field or array element | `getInt(Object,long)`, `putObject(Object,long,Object)` | **`VarHandle`** for fields and arrays |
| Relying on field offset/base | `objectFieldOffset(Field)`, `staticFieldBase(Field)` | **`MethodHandles.Lookup.findVarHandle` / `findStaticVarHandle`** |
| CAS/atomic on objects | `compareAndSwapInt`, `getAndAddInt` | **`VarHandle.compareAndSet`, `getAndAdd`** with proper memory mode |
| Reading/writing native memory by address | `getLong(long)`, `putLong(long,long)` | **`MemorySegment.get/set`** with `ValueLayout.JAVA_LONG` |
| Manual native memory allocation/freeing | `allocateMemory(long)`, `freeMemory(long)` | **`Arena.allocate`** and **`Arena.close`** per scope |
| Copying/setting native bytes | `copyMemory`, `setMemory` | **`MemorySegment.copy` / `fill`** with bounds/lifetime checks |

**Do not perform a mechanical 1:1 translation:** volatile, acquire, release, atomic reads, and memory ordering in old `Unsafe` calls must have their **semantics preserved accurately**. `VarHandle.get`, `getAcquire`, and `getVolatile` have different memory ordering strengths. Also do not replace off-heap operations with a VarHandle on an object if the data structure was inherently a native memory region.

## 6. The Four JEP 498 Warning Modes in JDK 24–27

The Java launcher command has the option:

```sh
--sun-misc-unsafe-memory-access=allow|warn|debug|deny
```

This is **a JVM launcher option**, not an annotation, `-D` system property, or `javac` option.

| Mode | Allows legacy memory-access methods to run? | Notification | Usage goal |
| --- | --- | --- | --- |
| **`warn`** — **default from JDK 24 to JDK 27** | **Yes** | One warning the **first time** an in-scope memory-access method is called in the JVM; **at most one warning** per policy | Identify projects with remaining dependencies |
| **`debug`** | **Yes** | Warning **and stack trace** on each use, per policy | Trace callers in test/staging |
| **`allow`** | **Yes** | Does not print this runtime warning | Temporary transition when reducing log noise, **not a code fix** |
| **`deny`** | **No** | Every call blocked with **`UnsupportedOperationException`** | **Compatibility testing** before APIs are restricted/removed in the future |

**Distinction:** `allow` and `warn` **do not restore a method that has already been removed**. With `deny`, it is a policy **forbidding use of methods that still exist**, not meaning removal has occurred at the bytecode/API level.

CLI examples on a real application:

```sh
# Observe default, at most one warning.
java -jar application.jar

# Inspect call stacks; run in test/staging as it can print heavy logs.
java --sun-misc-unsafe-memory-access=debug -jar application.jar

# Simulate the scenario where legacy memory-access methods are no longer usable.
java --sun-misc-unsafe-memory-access=deny -jar application.jar

# Transitional measure only, NOT migration.
java --sun-misc-unsafe-memory-access=allow -jar application.jar
```

**Do not run `deny` directly in production before testing**: with libraries still relying on `Unsafe`, business flows or startup paths can throw exceptions and bring down the entire service.

### What Can Print a Stack Trace?

When running `=debug`, the stack trace points to the **library method or class triggering `Unsafe`**. Use that information to identify the dependency's **group ID/artifact ID/version** and find an update that migrated to standard APIs. Do not copy a stack trace to public documentation if it contains internal details, file paths, tokens, or secrets.

### `--illegal-native-access` Is a Different Option

Java 24 also includes **JEP 472 — Prepare to Restrict the Use of JNI**. Options such as `--illegal-native-access=deny` and `--enable-native-access=...` govern **restricted native access** under a separate mechanism. **They do not replace** `--sun-misc-unsafe-memory-access=deny`.

| Flag / mechanism | What does it control? |
| --- | --- |
| `--sun-misc-unsafe-memory-access=deny` | **In-scope memory-access methods of `sun.misc.Unsafe`** |
| `--illegal-native-access=deny` | JNI calls / restricted FFM native access per JEP 472 and target JDK policy |
| `--enable-native-access=ALL-UNNAMED` | Grants restricted native access to classpath code when required by protocol |
| `--add-opens ...` | Opens packages for **deep reflection** under JPMS; does not legitimize removed APIs |
| `--enable-preview` | Enables preview features of the **release**; unrelated to JEP 498 |

**Using FFM to allocate/read/write a `MemorySegment` with an `Arena` does not automatically require enabling restricted native access**. Only when **downcalling native functions** or using other restricted FFM methods must you check native-access options for the target JDK.

## 7. JEP 498 Diagnostic Example: For Legacy Test Code Only

To reproduce the difference between **having an API that warns** and **being blocked by runtime policy**, you can create a test file that **deliberately uses the unsupported API**.

> **Warning:** this example is strictly for **testing legacy API detection**. It accesses an internal object via reflection and uses raw native memory; **do not use it as an application code sample**, do not copy it to production, and do not extend it for sensitive data. Safe replacements are in sections 8–9.

File **`UnsafeDiagnostic24.java`**:

```java
import java.lang.reflect.Field;
import sun.misc.Unsafe;

public final class UnsafeDiagnostic24 {
    public static void main(String[] args) throws ReflectiveOperationException {
        // Only to simulate a legacy dependency. Do not use this in new code.
        Field field = Unsafe.class.getDeclaredField("theUnsafe");
        field.setAccessible(true);
        Unsafe unsafe = (Unsafe) field.get(null);

        // The memory-access calls below are deprecated for removal.
        // JDK 24+ default: runtime warning on first call.
        long address = unsafe.allocateMemory(Long.BYTES);
        try {
            unsafe.putLong(address, 123456789L);
            System.out.println("value=" + unsafe.getLong(address));
        } finally {
            unsafe.freeMemory(address);
        }
    }
}
```

**Compile/run on JDK 24** (do not use `--release` with unsupported `sun.misc.Unsafe` code):

```sh
java --version
javac --version

javac -Xlint:removal UnsafeDiagnostic24.java

# Default warn: prints warning and value=123456789.
java UnsafeDiagnostic24

# debug: prints warning and stack trace to help locate the source.
java --sun-misc-unsafe-memory-access=debug UnsafeDiagnostic24

# deny: throws UnsupportedOperationException when calling allocateMemory.
java --sun-misc-unsafe-memory-access=deny UnsafeDiagnostic24

# allow: runs without printing the JEP 498 warning.
java --sun-misc-unsafe-memory-access=allow UnsafeDiagnostic24
```

Compiler warning lines may include **"internal proprietary API"** for referencing `sun.misc.Unsafe` and **`[removal]`** for the marked methods. They are **not the same** as JEP 498 runtime messages. Code may be accepted by the compiler today yet still be blocked by `deny` at runtime.

**Safety note:** `Unsafe.allocateMemory` returns an address that must be managed manually, and pointer/bounds/use-after-free bugs can crash the JVM. This is the **reason** to replace it with `Arena/MemorySegment`, not a feature to leverage in new applications.

## 8. Replacing On-Heap Operations with `VarHandle` — Runnable Example

A common use of `Unsafe` is **field reading/writing**, performing CAS, or atomic increments. `VarHandle` is a standard API with explicit types and memory semantics.

Create file **`VarHandleMigrationDemo.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleMigrationDemo {

    private static final class Counter {
        volatile int value;
    }

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(Counter.class, "value", int.class);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        VALUE.setVolatile(counter, 10);
        int before = (int) VALUE.getAndAdd(counter, 5);
        boolean updated = VALUE.compareAndSet(counter, 15, 42);
        int after = (int) VALUE.getVolatile(counter);

        System.out.println("before=" + before);
        System.out.println("cas=" + updated);
        System.out.println("after=" + after);

        // With arrays, no need to calculate base offset and element scale.
        int[] items = {1, 2, 3};
        VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
        element.set(items, 1, 99);
        System.out.println("items[1]=" + (int) element.get(items, 1));
    }
}
```

Compile on JDK 24 (or a newer JDK with the corresponding target release):

```sh
javac --release 24 VarHandleMigrationDemo.java
java --sun-misc-unsafe-memory-access=deny VarHandleMigrationDemo
```

Output:

```text
before=10
cas=true
after=42
items[1]=99
```

**Key points to understand:**

- `findVarHandle(Counter.class, "value", int.class)` creates a handle accessing a **specific `int`-typed field**, without using arbitrary numeric offsets.
- `getAndAdd` performs an atomic update and returns the previous value.
- `compareAndSet` succeeds only if the observed value equals expected, with defined memory semantics.
- `arrayElementVarHandle(int[].class)` works with **checked array indices**, requiring neither base offset nor scale.
- The `=deny` flag does not affect this code because it **does not call `sun.misc.Unsafe`**.

### Do Not Equate the Access Modes

| Need | Corresponding `VarHandle` | Note |
| --- | --- | --- |
| Plain access | `get` / `set` | Does not guarantee cross-thread ordering like volatile |
| Acquire load | `getAcquire` | Enforces ordering per acquire semantics |
| Release store | `setRelease` | Enforces ordering per release semantics |
| Volatile access | `getVolatile` / `setVolatile` | Follows Java Memory Model volatile rules |
| Compare-and-set | `compareAndSet` | Atomic conditional update |
| Atomic addition | `getAndAdd` | Suitable for atomic counters |
| Atomic swap | `getAndSet` | Returns previous value |

When migrating from `Unsafe.getIntVolatile`, do not mechanically replace it with `VarHandle.get` and treat them as equivalent. **Choose the mode based on the visibility, ordering, and atomicity requirements of the original algorithm**, accompanied by concurrency tests if the code was lock-free.

### Do Not Bypass Field Access Rules

`MethodHandles.lookup()` respects field access permissions. When creating a VarHandle for another class, a valid lookup per the API/package/module design may be needed. **Do not treat `--add-opens` as an arbitrary way to circumvent access checks**; instead expose a class API or organize code to obtain handles with proper access rights.

## 9. Replacing Off-Heap Operations with `Arena` and `MemorySegment`

In the Foreign Function & Memory API (FFM), a memory region is described by a **`MemorySegment`** with size, lifetime, and access boundaries. **`Arena`** manages memory allocation and closing for a lifetime.

Create file **`ForeignMemoryMigrationDemo.java`**:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class ForeignMemoryMigrationDemo {
    public static void main(String[] args) {
        MemorySegment segment;

        try (Arena arena = Arena.ofConfined()) {
            segment = arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 123456789L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);
            System.out.println("value=" + value);

            try {
                // Out of bounds: segment is exactly 8 bytes long.
                segment.get(ValueLayout.JAVA_LONG, segment.byteSize());
                throw new AssertionError("Must block out-of-bounds access");
            } catch (IndexOutOfBoundsException expected) {
                System.out.println("bounds-check=true");
            }
        } // Arena is closed: native memory has a deterministic lifecycle.

        try {
            segment.get(ValueLayout.JAVA_LONG, 0);
            throw new AssertionError("Must block access after close");
        } catch (IllegalStateException expected) {
            System.out.println("lifetime-check=true");
        }
    }
}
```

Compile/run on **JDK 24**:

```sh
javac --release 24 ForeignMemoryMigrationDemo.java
java --sun-misc-unsafe-memory-access=deny ForeignMemoryMigrationDemo
```

Output:

```text
value=123456789
bounds-check=true
lifetime-check=true
```

### Improved Guarantees

| Criterion | `Unsafe.allocateMemory/getLong/freeMemory` | `Arena/MemorySegment` |
| --- | --- | --- |
| Allocation | Returns a `long` address | Returns a segment with size and lifetime |
| Bounds checking | Programmer must ensure manually | Bounds checked on the segment |
| Access after free | Can lead to dangerous behavior/crash | Access through a closed segment is blocked |
| Deallocation | Must call `freeMemory` accurately and exactly once | `try-with-resources` closes the `Arena` |
| Data type | Relies on `getInt/getLong/...` calls by address | Uses `ValueLayout` describing type/alignment/byte order |
| Thread ownership | Address access does not manage lifecycle | `Arena.ofConfined()` restricts thread access |
| API status | Terminal deprecation, unsupported | **FFM API final since Java 22** |

**Limitations:** FFM does not make every native interaction "risk-free." When using native downcalls/upcalls, memory segments from native libraries, concurrency, unmanaged pointers, or restricted operations, you still must ensure proper lifetime, alignment, ownership, library ABI, and valid `--enable-native-access` options. That is a separate topic from JEP 498.

## 10. Diagnosing Dependencies: `jdeps`, Compiler, and Runtime Tests

Often the warning originates in a **dependency or framework**, rather than directly in the application's source. You must locate the **responsible library** before deciding to patch, upgrade versions, or replace the library.

### Step 1 — Record the Actual JDK

```sh
java --version
javac --version
java --help
```

When debugging on JDK 24–27, use **the same vendor/build/patch** as production. Inside containers, determine the actual JVM command invoked, including `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and launcher flags.

### Step 2 — Analyze Internal References with `jdeps`

```sh
# Analyze class-file references to JDK internal APIs.
jdeps --jdk-internals --recursive app.jar

# For a suspected library:
jdeps --jdk-internals --recursive path/to/library.jar
```

`jdeps --jdk-internals` finds **static** references to internal APIs (e.g., `sun.misc.Unsafe`) from class files. This is a good signal for contacting the **artifact / dependency owner**.

**Important limitations:**

- `jdeps` can see a **class reference**, yet **does not prove which method is actually called** or how far execution reaches.
- Dynamic classloading, reflection, MethodHandles, and native code can hide references from static analysis.
- Libraries with **multi-release JARs** need analysis aligned with the **target JDK**; check the `jdeps --multi-release <version>` option when needed.
- With a **shaded JAR**, repackaged package/class names can obscure the original dependency; inspect build metadata/provenance.

### Step 3 — Run for Real with `debug`

```sh
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Run against a test/staging suite representative of **startup, request traffic, serialization, network buffers, caches, shutdown**, and conditional branches. Stack traces help locate the **method call path**, even in dependencies compiled years ago.

**No need to capture every log forever:** `debug` can print a stack trace on **every** method call and create heavy overhead/log volume. Enable it in bounded time/volume tests, capture the necessary evidence, and then disable it.

### Step 4 — Verify Behavior When Denied

```sh
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

If the application starts and critical business paths work, this is **valuable evidence** that the executed code paths **no longer require the blocked memory-access methods**. It **does not prove** every untested branch is compatible.

If `UnsupportedOperationException` occurs, distinguish among:

- A legacy method covered by the `sun.misc.Unsafe` policy.
- `UnsupportedOperationException` intentionally thrown by other code/libraries for an unsupported feature.
- Errors outside JEP 498 scope, such as `IllegalCallerException` from restricted native access or JPMS errors.

To attribute accurately, read the stack trace alongside the JVM command line.

### Step 5 — Assign Responsibility and Update Libraries

Prioritize in order:

1. **Upgrade the dependency** to a **maintained** version that removed legacy memory-access methods.
2. If self-owned source: **migrate code** to `VarHandle` or FFM.
3. If the library is unmaintained with no fix: consider **replacing** it with a supported equivalent dependency.
4. Short-term while waiting for a fix: you may keep `warn`, track the issue, and time-box the workaround; **never treat `allow` as a security measure or bug fix**.
5. List **untested critical call paths** and add regression tests.

### Real-World Case: Netty

**Netty** documentation notes that some 4.1 releases continue using `sun.misc.Unsafe` for off-heap operations and can trigger JDK 24 warnings. Netty has changed and adjusted several defaults across 4.1.x releases. Therefore, **do not make sweeping conclusions like "every new Netty version is Unsafe-free"** without checking the exact artifact, version, and execution path; reading your library's release notes is essential.

## 11. Distinguishing Errors from Deprecation, Prohibition, and Removal

| Symptom | Why does it happen? | How to distinguish / fix |
| --- | --- | --- |
| `javac` reports `warning: [removal]` | Source calls an API that **still exists** with `forRemoval=true` | Read the warning, migrate to standard API |
| `java` prints `WARNING: A terminally deprecated method...` | JEP 498 observed a call to an in-scope `sun.misc.Unsafe` memory-access method | Run `=debug`, fix dependency/code |
| `UnsupportedOperationException` with `=deny` | Runtime **forbids calling** a method still present in the API | Fix legacy path; do not use `allow` to hide long-term technical debt |
| `error: cannot find symbol` on a method | Method is gone from the compiling JDK's API, or missing dependency/module/wrong class | Check release notes and current method signature; do not guess from error name alone |
| `NoSuchMethodError` running old bytecode | JVM cannot find the exact **method name + descriptor** at runtime | Recompile/update library or removed API; no warning flag restores the method |
| `NoClassDefFoundError` or `ClassNotFoundException` | Runtime cannot find class, classloading failed, or module is missing | Check classpath/module path/feature removal; do not assume JEP 498 |
| `IllegalAccessError` or `InaccessibleObjectException` | Class/package/reflection access rules disallow access | Check JPMS/capabilities, adjust access per supported APIs |
| `IllegalCallerException` on restricted native access | Separate JNI/FFM policy violated | Check `--enable-native-access`/`--illegal-native-access`; not fixed by `--sun-misc-unsafe-memory-access` |

**Technical conclusion:** compiler removal warnings, JEP 498 runtime warnings, and `NoSuchMethodError` **are not interchangeable**; they indicate three distinct layers of problems: **API contract**, **runtime usage policy**, and **missing symbol resolution**.

## 12. Common Misconceptions

| Claim | Reality in Java 24–27 |
| --- | --- |
| "Terminal deprecation means the API has been deleted." | **False**: `forRemoval=true` is **intent to remove**, not an accomplished removal |
| "All of `sun.misc.Unsafe` was removed in Java 24." | **False**: JEP 498 warns on the **memory-access methods group**; the class remains in `jdk.unsupported` |
| "JEP 498 deletes the methods itself." | **False**: JEP 498 only adds **runtime warnings + control modes** |
| "By Java 27 all `Unsafe` memory-access methods are removed." | **False per Oracle Java 27 docs**: still listed as deprecated for removal |
| "A clean compile guarantees runtime never calls Unsafe." | **False**: precompiled dependencies can call it |
| "Setting `--sun-misc-unsafe-memory-access=allow` fixes the issue." | **False**: only hides warnings and continues unsupported calls |
| "`debug` prints only one stack trace and stops." | **False**: per mode contract, reports/traces on **every** use |
| "`deny` is a security feature replacing a sandbox." | **False**: it is a **compatibility testing mode**, not a full protection mechanism |
| "`--add-opens` restores a removed method." | **False**: cannot recreate a removed symbol |
| "Switching from `getIntVolatile` to `VarHandle.get` preserves concurrency semantics." | **False**: use `getVolatile`/appropriate mode |
| "FFM `MemorySegment` is like a `long` address, you can ignore scope." | **False**: bounds, ownership, and lifetime are central to the API |
| "`@SuppressWarnings("removal")` stops JEP 498 from warning." | **False**: the annotation affects only compile-time warnings |
| "`--illegal-native-access=deny` is equivalent to `Unsafe=deny`." | **False**: applies to a different class of restricted operations |
| "No warning at startup means the app does not use Unsafe." | **False**: unexecuted branches may use it during traffic/GC/serialization |
| "Large libraries always need Unsafe for performance." | **No default proof**: VarHandle/FFM are standard APIs, JIT well, and must be benchmarked on target workloads |

## 13. Appropriate Migration Process for Newer JDKs

```mermaid
flowchart TD
    A["Choose a maintained JDK, e.g. 25 LTS"] --> B["jdeps --jdk-internals and dependency scan"]
    B --> C["Run integration tests with Unsafe=debug"]
    C --> D{"Any Unsafe memory-access call paths?"}
    D -->|No| E["Re-run with Unsafe=deny"]
    D -->|Yes| F["Classify on-heap / off-heap"]
    F --> G["On-heap: VarHandle"]
    F --> H["Off-heap: Arena / MemorySegment"]
    G --> I["Test semantics + performance"]
    H --> I
    I --> E
    E --> J{"Tests and SLOs pass?"}
    J -->|Yes| K["Remove workaround, monitor regressions"]
    J -->|No| C
```

### Practical Roadmap

**Phase 1 — Inventory.** Identify modules/JARs using `Unsafe`; record owner/version and operation type: field offset, CAS, array base offset, or native memory.

**Phase 2 — Behavior contract.** Specify inputs/outputs, concurrency semantics, endianness, alignment, lifecycle, and error handling of the legacy code. Do not change the implementation before understanding why it existed originally.

**Phase 3 — Migration.** Choose:

- **`VarHandle`** when the requirement is reading/writing fields/arrays or atomic updates on the heap.
- **`MemorySegment/Arena`** when the requirement is allocating and manipulating off-heap memory.
- **`MethodHandles.Lookup.defineClass/defineHiddenClass`** if involving **defining classes via removed `Unsafe` methods**, which is a **different API group** from memory-access methods.
- Ordinary collection/concurrency APIs if Unsafe was previously used just to reimplement functionality standard Java already supports.

**Phase 4 — Verification.** Use `=deny` in **CI/integration tests**, test multiple code paths, verify exception recovery, memory safety, throughput, p99, and allocation behavior.

**Phase 5 — Rollout.** Update dependency graph, canary, and logs; retain the ability to roll back **library versions** if needed, but **never use `allow` as a long-term solution**. For code managing off-heap memory, test slow/error paths as well, since memory leaks may not surface in happy-path tests.

## 14. Recommended Test Matrix

| Case | How to construct scenario | Expectation |
| --- | --- | --- |
| Direct source Unsafe | Compile with `javac -Xlint:removal` | Removal warning appears for relevant methods |
| Default runtime | JDK 24/25/27 runs legacy code with invocation | Warning emitted under default **`warn`** |
| Debug runtime | Enable `=debug` and run code path | Stack trace helps identify caller |
| Allow runtime | Enable `=allow` in test | Legacy code runs, **does not prove migration** |
| Deny runtime | Enable `=deny`, call in-scope method | **`UnsupportedOperationException`** |
| Removed API | Compile code calling `Unsafe.defineClass` on JDK 24 | Method removed, cannot be called as existing API |
| Precompiled dependency | Run integration tests with old JAR | Detects runtime warning even without `Unsafe` in app source |
| VarHandle basic | `getAndAdd`, `compareAndSet`, array access | Correct result; runs under `=deny` |
| VarHandle concurrent | Multiple threads incrementing counter, right memory mode | No lost updates, no unintended races |
| VarHandle semantics | Compare `getVolatile/setVolatile` with original modes | Preserves required ordering/visibility |
| MemorySegment bounds | Read past `byteSize()` | Bounds error raised, stays within memory |
| MemorySegment lifetime | Use segment after closing arena | Blocked by exception |
| MemorySegment thread confinement | Access confined arena from another thread | Blocked per ownership contract |
| Off-heap stress | Many allocations and cleanups, including error paths | No memory leaks/native crashes |
| Full service scenario | Startup, HTTP, serialization, queue, shutdown | No remaining unsupported calls in covered code paths |
| JDK vendor/patch upgrade | Test on target release, compare performance | Functionality, latency, and compatibility all pass |

### Which Test Is Most Meaningful for Future Removal?

**`--sun-misc-unsafe-memory-access=deny`** in CI is a useful **compatibility gate**. It simulates the consequence of "legacy memory-access methods can no longer be used" on covered execution paths. However, `deny` **does not simulate every form of actual removal** (missing symbols, module/class changes, reflective lookup, binary compatibility), so build, link, and integration tests on the target JDK release remain necessary.

## 15. Knowledge Still Valid Today vs. Legacy Guidance to Retire

Knowledge **still valid in JDK 24 and current releases**:

1. **`@Deprecated(forRemoval=true)`** expresses intent to remove, not a removal that has occurred.
2. **Compiler warnings differ from runtime warnings**, and both differ from truly missing symbol errors.
3. **JEP 498** warns on `sun.misc.Unsafe` memory-access methods; **do not assume the class has vanished**.
4. **On JDK 27, the default mode is still `warn`** per the `java` man page; the future may change, do not guess dates.
5. **`VarHandle` and FFM** are standard, documented APIs for on-heap and off-heap.
6. **`Unsafe.defineClass` and `defineAnonymousClass`** are **actually removed** methods; `MethodHandles.Lookup` replacements remain appropriate.
7. **Static analysis does not replace runtime testing**, due to reflection and precompiled dependencies.
8. **Changing implementations must preserve memory ordering and lifetime**, not just avoid warnings.
9. **JDK and library upgrades must be planned with testing**, not prolonged indefinitely with temporary flags.

Guidance **not to carry into new projects**:

- "Always add `--sun-misc-unsafe-memory-access=allow` to hide logs."
- "Choose `--add-opens` or `--illegal-access=permit` to use any JDK internal API."
- "Access `sun.misc.Unsafe.theUnsafe` via reflection for memory management."
- "Use `allocateMemory/freeMemory` or manually compute object field offsets despite having FFM/VarHandle."
- "Ignore JDK vendor/patch because Java 24 already runs."
- "Only fix `javac` warnings without testing third-party code at runtime."

## 16. Production Readiness Checklist

- [ ] Identified **exact API status** (standard, deprecated, terminally deprecated, removed) via Javadoc/release notes of the **target JDK**.
- [ ] Did not confuse **JEP 471 (JDK 23)** with **JEP 498 (JDK 24)**.
- [ ] Did not claim `sun.misc.Unsafe` was completely removed in Java 24/27.
- [ ] Stopped using **memory-access methods** deprecated for removal in new code.
- [ ] Used `javac -Xlint:removal` for source and `jdeps --jdk-internals` for bytecode/dependencies.
- [ ] Ran representative tests with `=debug` to find callers and `=deny` to verify future compatibility.
- [ ] If using `=allow`, recorded ticket, owner, temporary justification, and removal deadline.
- [ ] Migrated **on-heap** to `VarHandle`; verified atomic/volatile/acquire/release semantics.
- [ ] Migrated **off-heap** to `MemorySegment/Arena`; verified bounds, lifetime, alignment, and thread ownership.
- [ ] Did not use `--add-opens`/`--enable-preview` to address the wrong scope.
- [ ] Updated third-party libraries, especially networking/serialization/bytecode frameworks if used.
- [ ] Verified removed APIs are no longer invoked by source or legacy bytecode.
- [ ] Ran integration/load tests on a **maintained JDK** and real OS/container environment.
- [ ] Measured performance regressions rather than assuming Unsafe is always faster than standard APIs.
- [ ] Ensured logs/stack traces do not expose sensitive data.
- [ ] Established a JDK upgrade and re-test process for each security patch cycle.

**Conclusion:** **Terminal deprecation is a warning about the future; removal is a change that has already happened.** JDK 24 uses JEP 498 to help those relying on `sun.misc.Unsafe` memory-access methods **see runtime risk**, without **immediately deleting them**. As of JDK 27, these calls remain marked **for removal** with the `allow/warn/debug/deny` policy. The sustainable fix is to **migrate code to `VarHandle`/FFM, update dependencies, and test with `deny`**, rather than merely hiding warnings.

## Official References

- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — marks terminal deprecation in JDK 23 and replacement direction.
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warnings starting in Java 24.
- [Oracle Java 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 498 in the Java 24 release.
- [Oracle Java 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — confirms memory-access methods remain in the **deprecated for removal** list.
- [Oracle Java 27 — Migrating from JDK 8](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — plan to remove Unsafe and migration paths.
- [Java SE 24 — java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `--sun-misc-unsafe-memory-access=allow|warn|debug|deny` modes.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — verifies default `warn` on JDK 27.
- [Oracle Java 24 — Notifications and Warnings](https://docs.oracle.com/en/java/javase/24/core/notifications-and-warnings.html) — distinguishes compiler deprecation/removal warnings and `@SuppressWarnings`.
- [Java SE 24 — javac Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `-Xlint:removal`, `-Werror`.
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193) — standard `VarHandle` API since JDK 9.
- [Java SE 24 — VarHandle](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes and atomic operations.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM final in Java 22.
- [Java SE 24 — Arena](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Arena.html) — memory allocation and lifecycle.
- [Java SE 24 — MemorySegment](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html) — bounds/lifetime checking, typed access.
- [Java SE 24 — jdeps Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html) — analyzing references to internal APIs.
- [Oracle JDK 11 Release Notes](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html) — example of **`Unsafe.defineClass` removed**.
- [Oracle JDK 17 Release Notes](https://www.oracle.com/java/technologies/javase/17-relnote-issues.html) — example of **`Unsafe.defineAnonymousClass` removed**.
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — distinguishes restricted native access from Unsafe warnings.
- [Netty — Java 24 and sun.misc.Unsafe](https://netty.io/wiki/java-24-and-sun.misc.unsafe.html) — real-world dependency example with warnings and workaround limits.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — selecting patched and maintained JDKs.
