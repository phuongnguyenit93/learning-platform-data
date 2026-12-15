# Replacing Off-Heap Memory Access with the Foreign Function and Memory API

## 1. Why Must `sun.misc.Unsafe` Be Replaced in Java 24?

Before Java had a standard API for managing off-heap memory, many high-performance libraries used **`sun.misc.Unsafe`** to allocate, access, copy, and free memory via raw addresses. While this approach could reduce overhead in certain workloads, it introduced severe risks:

- A `long` address **does not carry region size**: out-of-bounds reads/writes can occur.
- No lifecycle is bound to the address: it is easy to **forget `freeMemory`**, double-free, or use-after-free.
- Read/write calls do not explicitly specify **data type, alignment, byte order**, or cross-thread access rules.
- Code relying on JDK internals is hard to maintain and can break when switching JVMs, operating systems, architectures, or JDK releases.

**JEP 498 – Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`** took effect in **JDK 24**: the first time a program calls a **memory-access method** marked deprecated-for-removal, the JVM emits a **runtime warning**. Those methods had been **marked deprecated for removal since JDK 23 (JEP 471)**. Launcher options allow observing or blocking unmigrated calls.

**The replacement target for off-heap memory is the Foreign Function & Memory API (FFM)** in package **`java.lang.foreign`**, an **official API since JDK 22 (JEP 454)**. Core classes:

- **`Arena`**: manages lifecycle and allocation of native memory regions.
- **`MemorySegment`**: represents a memory region with size, lifetime scope, and access-checking capabilities.
- **`ValueLayout`** and **`MemoryLayout`**: define how data and structures in memory are interpreted.

This lesson belongs to the **`sun.misc.Unsafe` Warnings** chapter in module **`JAVA_VERSION_JAVA24`**. The goal is not to "turn off warnings," but to **migrate with accurate semantics, preserve safety, and test compatibility on newer JDKs**.

### Version Status, Updated November 2026

| JDK | Status | Current practical guidance |
| --- | --- | --- |
| **JDK 22** | **JEP 454** standardizes FFM | `Arena`/`MemorySegment` are standard APIs, no preview needed. |
| **JDK 23** | **JEP 471** deprecates `sun.misc.Unsafe` memory-access methods for removal | Begin migration; write no new flagged Unsafe calls. |
| **JDK 24** | **JEP 498** emits runtime warning on first use; `warn` default | Use `debug` to find call sites and `deny` in tests; migrate off-heap to FFM. |
| **JDK 25–27** | Warning policy remains active; `warn` remains default per JDK 27 docs | Do not rely on methods marked for removal; run `deny` tests regularly. |
| **Future JDK** | Plans to move to `deny` and then remove affected methods | **Do not treat removal as having occurred in JDK 24–27**; prepare ahead. |

> JDK 24 is an older non-LTS release; for new projects needing long-term support, choose a supported JDK (such as JDK 25 LTS) and verify the exact distribution/runtime. This lesson uses the **standardized FFM API**, not obsolete `ResourceScope`, `MemoryAddress`, or `MemorySegment.allocateNative(...)` from older incubator/preview rounds.

## 2. Distinguishing `Unsafe`, FFM, and JNI

`sun.misc.Unsafe` resides in the **`jdk.unsupported`** module and is an internal API outside the stable Java SE contract. **JEP 498 targets only the memory-access methods group** (e.g., `allocateMemory`, `freeMemory`, address-based `getInt`/`putInt`, `copyMemory`, offset-based field accesses), **not meaning the entire `Unsafe` class was removed in Java 24**.

| Purpose | Legacy / internal-dependent approach | Current preferred approach |
| --- | --- | --- |
| Allocate **off-heap bytes** | `Unsafe.allocateMemory(...)` | `Arena.allocate(...)` returning a `MemorySegment` |
| Read/write primitive types at address | `Unsafe.getInt(address)`, `putLong(address, ...)` | `segment.get(...)` / `segment.set(...)` with `ValueLayout` |
| Access `int`-typed elements | Manually calculate `base + index × 4` | `segment.getAtIndex(ValueLayout.JAVA_INT, index)` |
| Copy memory | `Unsafe.copyMemory(...)` | `MemorySegment.copy(...)` or `copyFrom(...)` |
| Fill region with a byte value | `Unsafe.setMemory(...)` | `segment.fill((byte) value)` |
| Free memory | `Unsafe.freeMemory(address)` | `arena.close()` via `try-with-resources` |
| Java fields and atomic/CAS | `objectFieldOffset` and `compareAndSwap...` | **`VarHandle`**, `AtomicInteger`, or matching concurrency primitives |
| Call native/C ABI libraries | JNI or custom bindings | FFM **`Linker`** and `SymbolLookup` when needed, with native-access policy |

**Do not replace every `Unsafe` usage with a `MemorySegment`.** Objects on the Java heap and Java field access have **different** replacements from off-heap memory. FFM targets memory modeled as segments and foreign/native interop; **`VarHandle`** fits field/array access with memory ordering and atomic semantics.

### Off-Heap Does Not Mean Outside All JVM Management

FFM still runs inside the JVM process and carries Java metadata for access control. However, **native allocations sit outside the Java heap**: `-Xmx` does not directly cap total bytes `Arena.allocate(...)` can request from the OS. Monitor **RSS, native-memory consumption, container limits**, and GC/JIT overhead—never heap usage alone.

## 3. Four Key Safety Mechanisms of `MemorySegment`

A `MemorySegment` includes:

1. **Spatial bounds:** carries `byteSize()`, knowing the valid memory range.
2. **Temporal bounds:** bound to an **`Arena`/scope**; access after closing is checked.
3. **Thread confinement:** regions created by `Arena.ofConfined()` may only be accessed by the owning thread.
4. **Layout:** accessed via `ValueLayout` specifying byte count, alignment, type, and **byte order**.

```text
        try (Arena arena = Arena.ofConfined()) {
                    |
                    v
      arena.allocate(bytes, alignment)
                    |
                    v
      MemorySegment: 0 <= offset < byteSize
             |           |          |
           scope       bounds      layout
           alive     valid bytes  valid type
             |           |          |
             +------ get / set -----+
                    |
        end of try-with-resources
                    |
             arena.close()
                    |
      segment can no longer be accessed
```

**Difference from `long` addresses:** a raw address itself carries neither bounds nor lifetime, whereas `MemorySegment` enforces those checks. FFM **does not protect the whole process against native C/C++ bugs**: native code can still write to bad addresses on its own, and **restricted** FFM operations such as `MemorySegment.reinterpret(...)` can weaken safety boundaries.

## 4. Allocation: `Unsafe.allocateMemory` → `Arena.allocate`

### Legacy Code for Identification (Illustrative Only, Not New Guidance)

```java
// Legacy snippet; the unsafe variable was obtained from JDK internals via
// a separate mechanism. NOT a standalone runnable file / not recommended.
long address = unsafe.allocateMemory(4L * count);
try {
    for (long i = 0; i < count; i++) {
        unsafe.putInt(address + 4L * i, (int) i);
    }
} finally {
    unsafe.freeMemory(address);
}
```

Dangerous assumptions: `count` is non-negative, multiplication and addition do not overflow, the region is actually large enough, alignment is valid, the pointer is never used after `freeMemory`, and no other thread touches the freed region concurrently. Such assumptions are easy to miss during code review.

### Replacing with FFM

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int count = 10;
long bytes = Math.multiplyExact((long) count,
        ValueLayout.JAVA_INT.byteSize());

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(
            bytes, ValueLayout.JAVA_INT.byteAlignment());

    for (int i = 0; i < count; i++) {
        segment.setAtIndex(ValueLayout.JAVA_INT, i, i);
    }

    System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 9));
    // 9
} // Closing arena frees allocated regions.
```

This is a **code excerpt inside a method**; a full class example is in section 6. `Math.multiplyExact` detects overflow when computing capacity. `byteAlignment()` ensures the allocated memory matches the alignment required for reading/writing with the layout.

**Do not assume a fixed alignment blindly**: if a file/network protocol requires little-endian or a C struct has specific padding, use the right `ValueLayout`/`MemoryLayout` instead of assuming native layout always matches wire format.

## 5. Reading/Writing, Copy, Fill, and Slice

### 5.1. `get` / `set`: Offsets Measured in **Bytes**

```java
segment.set(ValueLayout.JAVA_INT, 0L, 123);
int first = segment.get(ValueLayout.JAVA_INT, 0L);
```

`ValueLayout.JAVA_INT` represents a 4-byte `int` in native byte order; argument `0L` is a **byte offset**. An offset of `4L` accesses the second `int` (if the segment is long enough).

### 5.2. `getAtIndex` / `setAtIndex`: Element Index

```java
segment.setAtIndex(ValueLayout.JAVA_INT, 1L, 456);
int second = segment.getAtIndex(ValueLayout.JAVA_INT, 1L);
```

Here index `1L` is scaled by `layout.byteSize()`; no need to write `1L * 4L`. The two method families **cannot be swapped blindly**: one takes a *byte offset*, the other takes an *element index*.

### 5.3. `MemorySegment.copy` and `fill`

```java
// source and target each have at least 128 valid bytes.
MemorySegment.copy(source, 0L, target, 0L, 128L);
target.fill((byte) 0);
```

`MemorySegment.copy` performs a bounds- and scope-checked copy, replacing `Unsafe.copyMemory` with raw addresses. `fill` writes the same byte across the whole region — close to `Unsafe.setMemory`, yet bounded by `byteSize()`.

**Security note:** `fill((byte) 0)` is useful for overwriting a valid region before closing, yet does not by itself prove every copy of secret data in the JVM, swap, native libraries, or peripherals has been erased.

### 5.4. `asSlice`: Tighter Bounds

```java
// segment needs at least 32 bytes.
MemorySegment payload = segment.asSlice(8L, 12L);
System.out.println(payload.byteSize()); // 12
```

`payload` views **12 bytes starting at offset 8**, sharing the **same backing memory and scope** as the original segment without copying data. It **does not own new memory**, so it cannot outlive the original arena. Reads/writes at offset `12` or beyond in `payload` are bounds-checked.

## 6. Complete Java 24 Program: Spatial and Lifecycle Safety

Create file **`OffHeapFfmDemo.java`**. The example needs no C library, uses no `sun.misc.Unsafe`, and calls no restricted FFM methods:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public class OffHeapFfmDemo {
    // Choose LITTLE_ENDIAN for consistent data representation across CPUs.
    private static final ValueLayout.OfInt INT_LAYOUT =
            ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);

    public static void main(String[] args) {
        int count = 8;
        long byteCount = Math.multiplyExact(
                (long) count, INT_LAYOUT.byteSize());
        MemorySegment expiredSegment;

        try (Arena arena = Arena.ofConfined()) {
            // Native memory, aligned to int layout, auto-closed at end of try.
            MemorySegment data = arena.allocate(
                    byteCount, INT_LAYOUT.byteAlignment());
            data.fill((byte) 0);

            for (int i = 0; i < count; i++) {
                data.setAtIndex(INT_LAYOUT, i, i * 10);
            }

            long sum = 0;
            for (int i = 0; i < count; i++) {
                sum += data.getAtIndex(INT_LAYOUT, i);
            }
            System.out.println("sum=" + sum); // 280

            // No copy: slice merely views a subregion of data.
            MemorySegment middle = data.asSlice(
                    2L * INT_LAYOUT.byteSize(),
                    3L * INT_LAYOUT.byteSize());
            System.out.println("slice="
                    + middle.getAtIndex(INT_LAYOUT, 0)
                    + "," + middle.getAtIndex(INT_LAYOUT, 2));
            // slice=20,40

            // Create a separate region, copy, and read data.
            try (Arena destinationArena = Arena.ofConfined()) {
                MemorySegment destination = destinationArena.allocate(
                        byteCount, INT_LAYOUT.byteAlignment());
                MemorySegment.copy(data, 0L,
                        destination, 0L, byteCount);
                System.out.println("copyLast="
                        + destination.getAtIndex(INT_LAYOUT, 7));
                // copyLast=70
            }

            try {
                data.getAtIndex(INT_LAYOUT, count);
                throw new AssertionError("Must not exceed array bounds");
            } catch (IndexOutOfBoundsException expected) {
                System.out.println("bounds=protected");
            }

            // Retain only the Java wrapper to prove the segment expires.
            expiredSegment = data;
        }

        try {
            expiredSegment.getAtIndex(INT_LAYOUT, 0);
            throw new AssertionError("Must not use closed region");
        } catch (IllegalStateException expected) {
            System.out.println("lifetime=protected");
        }
    }
}
```

### Compile and Run on JDK 24

```bash
java -version
javac -version
javac --release 24 OffHeapFfmDemo.java
java OffHeapFfmDemo
```

**No `--enable-preview` needed**, because FFM became final in **JDK 22**. **No `--enable-native-access` needed** for this example that **only allocates and accesses normal segments via `Arena`**; later sections distinguish FFM operations that do require a grant.

With a JDK 25 compiler and JDK 25 runtime, use `javac --release 25 OffHeapFfmDemo.java` then `java OffHeapFfmDemo`. Do not replace class names with obsolete incubator APIs.

Expected output (OS-independent):

```text
sum=280
slice=20,40
copyLast=70
bounds=protected
lifetime=protected
```

**Correctness:** `sum` is 0+10+20+30+40+50+60+70 = 280, `middle` contains elements 2, 3, and 4 (values 20, 30, 40), and `destination` is a **separate** region holding the copied content. Reading element 8 of an 8-element region is rejected. Once the arena closes, `expiredSegment` can no longer read the freed native region.

## 7. `Arena` Types and Lifecycle Policies

| Mechanism | Explicitly closed? | Which threads may access? | When to use? |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | **Yes**, `close()` or try-with-resources | **Owning thread only** | Good default for local processing, requests, or algorithms with clear boundaries |
| `Arena.ofShared()` | **Yes**, safely managed close | Multiple threads | Shared off-heap buffers needing coordinated ownership/synchronization |
| `Arena.ofAuto()` | **No**; GC manages lifetime, timing not guaranteed | Multiple threads | When explicit closing is impossible and non-deterministic deallocation is acceptable |
| `Arena.global()` | **No**; cannot be closed | Multiple threads | Only for resources needing process-wide lifetime; easy to retain memory too long |

**Prefer `ofConfined()`** when migrating from `allocateMemory/freeMemory`. A `try-with-resources` block wrapping the whole operation manages cleanup automatically even on exceptions.

### 7.1. Use After Close

```java
MemorySegment segment;
try (Arena arena = Arena.ofConfined()) {
    segment = arena.allocate(ValueLayout.JAVA_INT);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
}
segment.get(ValueLayout.JAVA_INT, 0); // IllegalStateException
```

This is a fragment inside a method. With `Unsafe`, the equivalent read of a pointer after `freeMemory` can cause **use-after-free data corruption or crashes**, without automatically raising an exception.

### 7.2. Confined Arenas Are Not for Other Threads

```java
import java.lang.foreign.WrongThreadException;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(8);
    Thread child = Thread.startVirtualThread(() -> {
        try {
            segment.get(ValueLayout.JAVA_BYTE, 0);
        } catch (WrongThreadException expected) {
            System.out.println("Wrong owner thread was blocked");
        }
    });
    child.join();
}
```

This snippet sits inside a method **declaring or handling `InterruptedException`**. **Virtual threads do not alter the owner rule** of confined arenas. If multithreading is truly required, use `Arena.ofShared()` while still controlling concurrent updates to the **same bytes** (e.g., locks/atomic `VarHandle`); shared scope **does not automatically prevent data races**.

### 7.3. Closing a Shared Arena Also Requires Coordination

`Arena.ofShared()` allows multiple threads to access memory, yet developers must decide **which thread is responsible for closing and when no tasks remain using it**. If a worker holds a `MemorySegment` after the arena closes, subsequent access will throw an exception. Use a clear task lifecycle—such as structured concurrency or awaiting `Future` completion—before closing. **Never return a segment allocated from a confined arena after that arena has closed**.

## 8. Byte Order, Alignment, and Structured Layouts

### Byte Order Is Not an Ignorable Detail

`ValueLayout.JAVA_INT` uses **native byte order**. If data is exchanged across machines, read/written to binary files, or follows a little-endian protocol, declare it explicitly:

```java
import java.nio.ByteOrder;

ValueLayout.OfInt leInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);
```

Likewise, a big-endian protocol needs `ByteOrder.BIG_ENDIAN`. Do not compare bytes produced by `Unsafe.putInt(address, value)` on two different architectures and assume they match.

### C Struct Layouts

When replacing a multi-field block, `MemoryLayout` can describe the structure and derive a `VarHandle` by field path:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemoryLayout header = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("size"),
        ValueLayout.JAVA_INT.withName("flags"));

VarHandle flagsHandle = header.varHandle(
        MemoryLayout.PathElement.groupElement("flags"));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(header);
    flagsHandle.set(segment, 0L, 7); // base byte offset 0
    int flags = (int) flagsHandle.get(segment, 0L);
    System.out.println(flags); // 7
}
```

This example sits **inside a method with corresponding imports**. Because both fields are 4 bytes, ordering and alignment are straightforward. Real C structs require accounting for **padding, ABI, alignment, and how the native compiler lays out fields**, not inferring from "sum of field sizes." `MemoryLayout` explicitly represents and checks the contract, yet is only right when your declared layout **matches the real data**.

## 9. What Belongs to `VarHandle` Instead of FFM?

**Do not move Java heap field access to a native address** merely to "stop using Unsafe." When legacy code contains:

```java
// Illustrative legacy code; oldObject, fieldOffset, and unsafe
// only demonstrate the old approach, not advice to continue it.
int oldValue = unsafe.getInt(oldObject, fieldOffset);
```

If you want to read/write a Java field while preserving Java Memory Model guarantees, use **`VarHandle`**, or `AtomicInteger`/`AtomicReference` APIs if appropriate:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    volatile int value;

    static final VarHandle VALUE;
    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    boolean incrementIfZero() {
        return VALUE.compareAndSet(this, 0, 1);
    }
}
```

`VarHandle` provides access modes `get`, `set`, `getVolatile`, `setRelease`, `compareAndSet`, etc., aligned with the Java Memory Model, **without internal pointer offsets**. For Java arrays, use `array[index]`, an array-element `VarHandle`, or `MemorySegment.ofArray(...)` when an **on-heap** segment view is needed. `MemorySegment.ofArray` **does not allocate off-heap**.

**Choose by need:** If legacy code used `Unsafe.copyMemory` to transfer between heap and native, consider `MemorySegment.copy` and heap-backed array segments; if legacy code used CAS on Java objects, use `VarHandle` rather than creating an arena.

## 10. JEP 498 JVM Flags: `allow`, `warn`, `debug`, `deny`

JDK 24 introduces the option:

```text
--sun-misc-unsafe-memory-access=allow|warn|debug|deny
```

| Mode | Behavior | When to use |
| --- | --- | --- |
| **`allow`** | Allows memory-access methods, prints **no** warning | Only as an emergency transitional measure; **does not** resolve legacy API reliance. |
| **`warn`** | Allows, warns on first call in this group **JVM-wide**, at most once | **Default** in JDK 24–27; helpful to spot legacy dependencies, though it can miss call sites. |
| **`debug`** | Allows while printing **warning with stack trace on every call** | Good for staging/testing to identify which app or dependency code calls `Unsafe`. |
| **`deny`** | Rejects memory-access methods with **`UnsupportedOperationException`** on every call | **Great for CI/integration tests** to prove deprecation-for-removal APIs are gone. |

Example with an application **packaged** as `app.jar`:

```bash
# Survey all call sites in a test environment
java --sun-misc-unsafe-memory-access=debug -jar app.jar

# Test compatibility with strict future policy
java --sun-misc-unsafe-memory-access=deny -jar app.jar

# Default Java 24 behavior (warns at most once)
java --sun-misc-unsafe-memory-access=warn -jar app.jar
```

`debug` can generate **heavy log output**; avoid leaving it enabled long-term in high-load production. With `deny`, the program may fail due to a third-party library using `Unsafe`, even if app source has no `import sun.misc.Unsafe`. When errors occur, prioritize **upgrading the dependency** to a version migrated to standard APIs or replacing the library; do not hastily drop policy permanently to `allow`.

**Note two differently named `deny` modes:**

| Mechanism | Related flag | On violation |
| --- | --- | --- |
| **JEP 498: memory access in `sun.misc.Unsafe`** | `--sun-misc-unsafe-memory-access=deny` | **`UnsupportedOperationException`** |
| **JEP 472: JNI and restricted FFM native access** | `--illegal-native-access=deny` | **`IllegalCallerException`** |

**`--enable-native-access=ALL-UNNAMED` does NOT grant special permission for `sun.misc.Unsafe`**, just as `--sun-misc-unsafe-memory-access=allow` does NOT grant permission for restricted JNI/FFM operations. The two policies are **independent** and may coexist in one application.

## 11. Does Using FFM Require `--enable-native-access`?

This is an important question during migration:

**You do NOT need** `--enable-native-access` for **safe bounds- and lifetime-checked FFM operations** like `OffHeapFfmDemo`:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(64);
    segment.set(ValueLayout.JAVA_INT, 0, 123);
    System.out.println(segment.get(ValueLayout.JAVA_INT, 0));
}
```

However, **certain FFM methods are marked `@Restricted`**, such as:

- **`SymbolLookup.libraryLookup(...)`**: loading native libraries.
- **`Linker.downcallHandle(...)`** and **`Linker.upcallStub(...)`**: creating native calls/callbacks.
- **`MemorySegment.reinterpret(...)`** and configuring target layouts of native addresses: expanding access based on pointer assumptions.

For those, JEP 472 requires the module to be granted native access, for example:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app-that-calls-native.jar
```

If native calls live in a **named module** `com.acme.nativebridge`, grant specifically `--enable-native-access=com.acme.nativebridge` rather than opening the entire classpath. **Do not use `--enable-preview` to fix warnings**, since FFM is final. Do not use `--add-opens` in place of `--enable-native-access`, as they govern two different boundaries.

**Not every off-heap activity is completely risk-free:** FFM limits bounds/lifetime bugs on the **Java side**; native functions receiving pointers can still misbehave and crash. Use restricted methods only when truly necessary and when the native library's contract is verified.

## 12. Finding `Unsafe` Dependencies in Libraries, Source, and CI

### Step 1 — Inventory Source and Libraries

Search for telltale patterns like `sun.misc.Unsafe`, `allocateMemory`, `freeMemory`, `reallocateMemory`, `getInt(long)`, `putLong(long)`, `copyMemory`, `objectFieldOffset`. Clearly identify both **application code** and direct/transitive dependencies.

On JDK 24, **`jdeps --jdk-internals`** can find classes inside a JAR that directly depend on JDK internals:

```bash
jdeps --jdk-internals --recursive app.jar
```

Note: `jdeps` analyzes **static dependencies**, and may miss `Unsafe` access via reflection, runtime-generated code, shaded JARs, or rarely invoked branches. The tool may also report JDK internals **other than Unsafe**. Combine source inspection, dependency reports, and running key integration tests with `debug`.

### Step 2 — Use `debug` in Tests to Pinpoint Callers

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Filter the initial stack traces to identify the module/JAR, version, and method causing the warning. When many call sites stem from one underlying dependency, prioritize upgrading the dependency rather than wrapping Unsafe calls just to hide locations.

### Step 3 — Migrate Group by Group

| Legacy behavior category | API to use | Mandatory tests |
| --- | --- | --- |
| `allocateMemory/freeMemory` | `Arena.ofConfined` + `arena.allocate` | No leaks, no use-after-close, sufficient native headroom |
| `get/putX(address)` | `MemorySegment.get/set` + `ValueLayout` | Bounds, byte order, alignment, negative values/overflow |
| `copyMemory/setMemory` | `MemorySegment.copy/fill` | Overlapping regions, size=0, max size, out-of-bounds |
| `get/putX(object, offset)` | `VarHandle` / `Atomic*` / Java arrays | Memory ordering, CAS, thread contention |
| Native ABI calls | FFM Linker/SymbolLookup (restricted) | `--enable-native-access` permissions, ABI, native library safety |

### Step 4 — Test `deny` in CI

Once critical code paths are migrated to standard APIs:

```bash
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

Run the **entire** integration test suite and representative workloads, not just a startup smoke test. In libraries that initialize Unsafe only in optional branches, an app can pass startup yet fail when a customer exercises a rare feature. Whenever JDK/provider/dependencies change, rerun `deny` tests.

### Step 5 — Monitor Native Memory

When moving from Unsafe to FFM, monitor **heap and native footprints** separately. Depending on HotSpot/build, you can use:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <PID> VM.native_memory summary
```

Replace `<PID>` with a valid process ID, and run `jcmd` only with proper attach permissions. **NMT does not necessarily attribute every FFM allocation to a dedicated category**, and RSS is also affected by native libs, thread stacks, mapped files, and OS behavior. Do not treat `Runtime.totalMemory() - freeMemory()` as the off-heap bytes occupied.

## 13. Common Errors During Migration

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| JVM still warns on `sun.misc.Unsafe` | An un-updated dependency or remaining path calls memory-access methods | Use `debug` to get stack trace; upgrade dependency/migrate to FFM, do not hide warning. |
| `UnsupportedOperationException` with `--sun-misc-unsafe-memory-access=deny` | Call to prohibited memory-access methods still exists | Locate caller and replace API. This is not a JNI permission error. |
| `IllegalCallerException` with restricted FFM method | Module lacks `--enable-native-access` when `--illegal-native-access=deny` | Grant exact named module or `ALL-UNNAMED`; do not change Unsafe flag. |
| `IndexOutOfBoundsException` reading segment | Byte offset/index exceeds `byteSize` | Compute bytes with `Math.multiplyExact`; check slice/data types. |
| `IllegalStateException` after `arena.close()` | Segment lifetime expired | Ensure all work completes before closing arena. |
| `WrongThreadException` on another virtual thread | Segment from `Arena.ofConfined` accessed outside owner thread | Keep operations on same thread or use `ofShared` with coordinated ownership. |
| `IllegalArgumentException` due to alignment | Layout incompatible with offset/address | Use `arena.allocate(bytes, layout.byteAlignment())`, check offsets/structs. |
| Binary format has reversed bytes | `JAVA_INT` uses native byte order, while format requires fixed endianness | `withOrder(ByteOrder.LITTLE_ENDIAN/BIG_ENDIAN)`. |
| Native RSS grows while `-Xmx` heap stays flat | FFM/Unsafe allocations live outside Java heap; native buffers stay retained | Close arenas promptly; measure RSS/NMT and ownership. |
| `Arena.ofAuto()` does not free immediately | Cleanup depends on GC reachability, non-deterministic | Prefer explicit close with confined/shared arenas for critical resources. |
| `MemorySegment.allocateNative` gives compiler error | Copied old preview/incubator example | Use `Arena.allocate(...)` in the final `java.lang.foreign` package. |
| Java field code moved to FFM loses CAS semantics | Confused off-heap with on-heap access | Use `VarHandle`, `Atomic*` of the right type. |
| `--enable-native-access` does not clear Unsafe warning | Two separate policies | Replace Unsafe memory methods; do not use native permission to bypass JEP 498. |
| New benchmark is slower than old code | Check bounds/scope checks, cache locality, JIT, altered allocation lifecycle | Use JMH/real load, prove correctness first then optimize; never drop safety just for numbers. |

## 14. Optimization Principles While Preserving Correctness

FFM carries some **bounds/scope check overhead**; on modern JVMs, the JIT can eliminate many checks inside loops, though effectiveness depends on the workload. **Never claim FFM is always faster or always slower than Unsafe** without measuring.

To benchmark fairly:

1. Use the **same JDK version**, CPU, architecture, GC, heap, container limits, and binary payload.
2. Separate the cost of **allocating/closing the arena** from **reading/writing in the hot loop**.
3. Use **JMH** or measurements with proper warm-up to avoid dead-code elimination by the JIT; verify checksums.
4. Measure **native RSS**, allocation rate, CPU, throughput, p50/p95/p99 latency, and errors.
5. Test edge cases: `size=0`, boundary sizes, overflow, negative offsets, unaligned offsets, read-after-close, shared concurrency.
6. If data security is required, check copies of data, zeroing/close timing, native interfaces, and error-handling strategy.

**Do not create a new `Arena` for every `int` read**; scope the arena lifecycle to an operation/request/batch, then read/write repeatedly while the arena stays open. Conversely, **do not use `Arena.global()` just to avoid closing**, because it can retain native memory for the life of the process.

## 15. Self-Check Exercises

1. **Unit conversion:** How many bytes does a region holding 100 `int`s require? **400 bytes** if each `int` is 4 bytes; use `Math.multiplyExact(100L, ValueLayout.JAVA_INT.byteSize())`.
2. **Offset vs. index:** Are `segment.get(ValueLayout.JAVA_INT, 2L)` and `getAtIndex(ValueLayout.JAVA_INT, 2L)` the same? **No**; `get` uses byte offset 2 (possibly unaligned), whereas `getAtIndex` uses byte offset 8.
3. **After close:** Why does `segment.get(...)` after `arena.close()` throw `IllegalStateException`? Because the scope is no longer alive, so the API blocks use-after-free.
4. **Two threads:** Can a segment from `Arena.ofConfined()` be handed to a child virtual thread? **Unsafe per the owner rule**; it normally throws `WrongThreadException`. `ofShared` allows multiple threads but does not automatically synchronize data.
5. **Deny flag:** When calling `Unsafe.allocateMemory` under `--sun-misc-unsafe-memory-access=deny`, which exception is thrown? **`UnsupportedOperationException`**, not `IllegalCallerException`.
6. **Native access:** Does `Arena.ofConfined().allocate(...)` require `--enable-native-access`? **No**. `SymbolLookup.libraryLookup(...)` may require it because it is restricted.
7. **Byte order:** Why might storing an `int` using `JAVA_INT` not produce the same byte sequence on two CPU types? Because it uses native byte order; use `withOrder(...)` for fixed formats.
8. **Finding legacy code:** Why is `jdeps --jdk-internals` insufficient? Because static analysis can miss reflection/dynamically generated paths; combine with `debug` and integration tests.
9. **Versions:** Has JDK 24 removed `sun.misc.Unsafe`? **No**. JDK 24 began warning on the group of memory-access methods deprecated for removal in JDK 23.

### Checklist Before Merging Migration

- [ ] Identified all off-heap areas to migrate: allocation, access, copy, fill, free, ownership.
- [ ] Used official FFM `java.lang.foreign`; avoided old `jdk.incubator.foreign`/`ResourceScope`/`allocateNative`.
- [ ] Computed byte size/alignment via `ValueLayout`, using `Math.multiplyExact` for size calculations.
- [ ] Used `Arena.ofConfined()`/`ofShared()` with explicit ownership/lifetime, preventing leaks.
- [ ] Tested bounds, after-close, cross-thread access, and buffer format endianness.
- [ ] Used `VarHandle` only for Java fields/CAS instead of blindly porting them to segments.
- [ ] Distinguished `--sun-misc-unsafe-memory-access` from `--illegal-native-access`.
- [ ] Checked usage in **transitive dependencies**, running `debug` in staging.
- [ ] CI runs `--sun-misc-unsafe-memory-access=deny` with integration tests covering rarely hit branches.
- [ ] Avoided long-term `allow`; updated dependencies and documented JDK upgrade policy.
- [ ] Benchmarked native memory/RSS, correctness, latency, and performance on the target JDK.

## Official and Currently Applicable Documentation

1. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498): runtime warnings starting in Java 24 and roadmap to remove the memory-access methods group.
2. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471): deprecated-for-removal since JDK 23, replacement APIs FFM/VarHandle.
3. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM standardized in Java 22.
4. [Oracle Java 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): `--sun-misc-unsafe-memory-access=allow/warn/debug/deny`, default `warn`, and exception on `deny`.
5. [Oracle Java 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `warn` remains the default, not yet switched to `deny` as of November 2026.
6. [Oracle Java 24 — `java.lang.foreign` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/package-summary.html): memory segments, arenas, layouts, and var handles model.
7. [Oracle Java 24 — `Arena`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/Arena.html): confined/shared/auto/global and closing policy.
8. [Oracle Java 24 — `MemorySegment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html): `get`/`set`, `getAtIndex`, `copy`, `fill`, `asSlice`, bounds/lifetime checks.
9. [Oracle Java 24 — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/24/core/memory-segments-and-arenas.html): official FFM guide, `try (Arena arena = Arena.ofConfined())` pattern.
10. [Oracle Java 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): recommendation to remove `sun.misc.Unsafe` dependencies before the methods are removed.
