# Replacing Field, Array, and Atomic Operations with VarHandle

## 1. Objectives, Scope, and Current Java Status

Within the **`sun.misc.Unsafe` Warnings** chapter of module `JAVA_VERSION_JAVA24`, this lesson focuses on a practical task: **replacing field, array, and atomic update operations currently using `sun.misc.Unsafe` with `java.lang.invoke.VarHandle`** without breaking multithreaded semantics.

After this lesson, you can:

1. Recognize `sun.misc.Unsafe` memory-access calls and runtime warnings starting in Java 24.
2. Create VarHandles for **instance fields**, **static fields**, and **array elements**, understanding the coordinates and data types to pass.
3. Choose the right `get`/`set`, `getVolatile`/`setVolatile`, `getAcquire`/`setRelease`, CAS, `getAndAdd`, and `getAndSet`.
4. Preserve atomicity and **memory ordering** when migrating concurrency algorithms.
5. Run Java 24 examples using only standard APIs, test across multiple threads, and verify `deny` in CI.
6. Distinguish on-heap Java VarHandles from the **Foreign Function & Memory API** for off-heap memory.

> **Status as of November 2026:** JEP 471 marked the memory-access methods in `sun.misc.Unsafe` as **deprecated for removal since JDK 23**. JEP 498 causes **JDK 24** to emit a runtime warning upon first use of this group of methods. According to **JDK 27** documentation, `sun.misc.Unsafe` **has not been completely removed**, though its memory-access methods remain **unsupported and slated for removal**. The `--sun-misc-unsafe-memory-access` flag has modes `allow|warn|debug|deny`, **defaulting to `warn`** in JDK 24–27. Do not state hypothetical removal dates. **`VarHandle` has been a standard Java SE API since JDK 9 (JEP 193)** and remains supported; **FFM API has been standard since JDK 22 (JEP 454)** for native/off-heap memory.

Java 24 is a non-LTS release past its regular update cycle. For actual deployment, use a vendor-supported JDK (such as JDK 25 LTS) and test on that exact runtime. The Unsafe warning mechanism is **not a preview feature**, so there is no reason to enable `--enable-preview`; the VarHandle API resides in `java.base`, not an incubator module.

## 2. Why Must We Move Off sun.misc.Unsafe?

Older Java code could obtain a **byte offset** of a field and then read/write directly by offset:

```java
// Illustrates legacy coding style only, not code to write anew.
// Assume 'unsafe' is a sun.misc.Unsafe obtained elsewhere.
long offset = unsafe.objectFieldOffset(
        Account.class.getDeclaredField("balance"));
int x = unsafe.getIntVolatile(account, offset);
boolean updated = unsafe.compareAndSwapInt(
        account, offset, x, x + 1);
```

Risks:

- The caller manually manages offsets, primitive types, object layout, bounds, and memory ordering.
- When layout/fields change, offsets are not a stable Java SE contract.
- Many methods can violate constraints that the JVM enforces on a specific field or memory region.
- Some libraries depend on `Unsafe` via reflection, so **application source code that does not import `Unsafe` still emits warnings**.
- Deprecated-for-removal methods may be deleted later, breaking runtimes/libraries.

**VarHandle** is a typed reference to a variable or family of variables located by coordinates (instance, static, array). It supports multiple *access modes*, and the JVM checks handle-creation permissions and variable types rather than requiring callers to compute byte offsets.

That `VarHandle` is API-safe **does not mean every CAS algorithm using it is automatically correct**: you still must determine happens-before, ABA, retries, overflow, and application invariants.

## 3. JEP 498 Warnings and Command-Line Modes

JDK 24 adds the launcher option:

```text
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

| Mode | Behavior per JDK 24/27 `java` documentation | When to use |
|---|---|---|
| **`warn`** | Still allows calling memory-access methods; warns on first use, **at most one warning** | Default to identify issues |
| **`debug`** | Still allows calling, with **warning and stack trace on every call** | Analyzing callers / dependencies in staging |
| **`deny`** | Applicable calls are rejected with **`UnsupportedOperationException`** | CI/integration testing, uncovering unmigrated dependencies |
| **`allow`** | Emits no warning while still allowing legacy methods | **Temporary** measure if vendor has no replacement yet |

Examples:

```bash
java --sun-misc-unsafe-memory-access=debug -jar app.jar
java --sun-misc-unsafe-memory-access=deny  -jar app.jar
java --sun-misc-unsafe-memory-access=warn  -jar app.jar
```

Several things to distinguish:

- `javac` can warn on source using internal/deprecated APIs; **JEP 498 is a runtime warning**, triggered when an affected method is actually invoked.
- `warn` does not list all callers. To find calls inside libraries, use `debug`.
- Passing `deny` on a single smoke test **does not prove every lazy/plugin branch is safe**; run thorough workloads.
- `--add-opens` configures reflective access in the module system; it **does not resolve** JEP 498 warnings. `--enable-preview` does not resolve them either.
- Do not use `allow` as a long-term solution, as it only **hides warnings** without replacing unsupported APIs.

The flags above **do not prohibit every method in the `Unsafe` class**; JEP 498's scope is the group of **memory-access methods** replaced by VarHandle/FFM. Do not assume every other `Unsafe` call produces the same warning.

## 4. The VarHandle Model: Variable Type, Coordinates, Access Modes

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
```

A VarHandle has a **variable type** (`int`, `long`, `String`, ...), a list of **coordinate types** pinpointing the variable, and **access modes**.

| Variable location | Factory | Coordinates on call | Example |
|---|---|---|---|
| Instance field `int value` | `lookup.findVarHandle(Owner.class, "value", int.class)` | `Owner` instance | `(int) VH.get(owner)` |
| Static field `static int total` | `lookup.findStaticVarHandle(Owner.class, "total", int.class)` | **No receiver** | `(int) VH.getVolatile()` |
| Array `int[]` | `MethodHandles.arrayElementVarHandle(int[].class)` | `int[]`, `int index` | `(int) VH.get(array, 2)` |
| Array `String[]` | `MethodHandles.arrayElementVarHandle(String[].class)` | `String[]`, `int index` | `(String) VH.get(array, 0)` |

**Do not use `baseOffset + index * scale` to access arrays via VarHandle**: the second argument is the **element index**, not a byte offset.

VarHandle methods are **signature-polymorphic**; receiver, index, value, and return types are checked at the call site. Misuse can throw `WrongMethodTypeException` or `ClassCastException`. Cast the result explicitly as needed:

```java
int v = (int) VH.get(owner);
VH.set(owner, 42);
boolean success = VH.compareAndSet(owner, 42, 43);
```

The snippet above illustrates calls inside a method that already holds the right `VH` and `owner`; on a static handle you **do not pass** `owner`. The factory checks access permissions when looking up the field. VarHandles should be stored as `static final` for reuse rather than looking them up repeatedly.

## 5. Mapping Unsafe to Standard APIs

| Legacy scenario | Replace with | Notes when migrating |
|---|---|---|
| `objectFieldOffset` + `getInt(obj, offset)` | `findVarHandle` + `get(obj)` | Stop computing/using offsets |
| `putInt(obj, offset, value)` | `set(obj, value)` | Plain write, **does not establish happens-before on its own** |
| `getIntVolatile` / `putIntVolatile` | `getVolatile` / `setVolatile` | Preserves volatile semantics |
| `putOrderedInt` (lazy-set) | `setRelease` | Verify reader's release/acquire protocol |
| `compareAndSwapInt` / `compareAndSetInt` | `compareAndSet` | CAS returning `boolean`, atomic |
| `getAndAddInt` | `getAndAdd` | Returns **old value**, not new value |
| `getAndSetInt`, `getAndSetObject` | `getAndSet` | Atomic exchange, returns old value |
| `staticFieldOffset`, `staticFieldBase` | `findStaticVarHandle` | Static field **has no receiver coordinate** |
| `arrayBaseOffset` + `arrayIndexScale` + `getInt` | `arrayElementVarHandle(int[].class)` + `get(array, index)` | Uses element index, bounds-checked |
| CAS on `int[]` element via offset | `arrayElementVarHandle(...).compareAndSet(array, i, old, next)` | Atomic on element `i` |
| Native pointer + `allocateMemory/freeMemory` + load/store | FFM `Arena`/`MemorySegment`/`ValueLayout` | **Do not** treat field/array VarHandles as native pointers |

This table only guides replacement and **does not** guarantee every Unsafe method has an identical counterpart. You must verify field types, memory ordering, and lifecycle, especially if the legacy algorithm coordinates multiple addresses or fences.

## 6. Instance Fields and Final Fields

Complete example `IntCell.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class IntCell {
    private int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(IntCell.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public int plainRead() {
        return (int) VALUE.get(this);
    }

    public void plainWrite(int next) {
        VALUE.set(this, next);
    }

    public int volatileRead() {
        return (int) VALUE.getVolatile(this);
    }

    public void volatileWrite(int next) {
        VALUE.setVolatile(this, next);
    }

    public int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    public boolean cas(int expected, int updated) {
        return VALUE.compareAndSet(this, expected, updated);
    }
}
```

`MethodHandles.lookup()` inside `IntCell` itself has permission to access `private int value`. However, **do not arbitrarily mix plain and volatile accesses** on the same variable across threads: choose a clear protocol. If you simply need a counter, `AtomicInteger` is a higher-level option that is usually easier to understand.

VarHandle cannot break `final`: if a field is `private final int id`, a handle can **read** it, but `set`, CAS, and atomic updates on that field are **unsupported**, typically throwing `UnsupportedOperationException` when called. When legacy code used Unsafe to mutate final fields, you must **redesign the data/serialization model** rather than just renaming methods.

## 7. Static Fields: Looking Up Handles Differently from Instance Fields

For `static` fields, use **`findStaticVarHandle`**. Do not pass an object base/receiver:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class SharedTotals {
    private static int total;

    private static final VarHandle TOTAL;

    static {
        try {
            TOTAL = MethodHandles.lookup()
                    .findStaticVarHandle(
                            SharedTotals.class, "total", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static int incrementAndGet() {
        return (int) TOTAL.getAndAdd(1) + 1;
    }

    public static int current() {
        return (int) TOTAL.getVolatile();
    }
}
```

Comparing coordinates:

```text
Instance: COUNT.get(obj) / COUNT.getAndAdd(obj, 1)
Static:   TOTAL.get()   / TOTAL.getAndAdd(1)
Array:    SLOT.get(arr, index)
```

This directly replaces Unsafe's `staticFieldOffset` and `staticFieldBase` concept **without keeping byte offsets or base objects**. For a regular static counter, `static final AtomicInteger TOTAL` is even simpler and well worth considering.

## 8. Array Elements: Use Element Index, Not Byte Offset

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class ArrayVarHandleExample {
    public static void main(String[] args) {
        VarHandle element =
                MethodHandles.arrayElementVarHandle(int[].class);
        int[] values = {5, 8, 12};

        int old = (int) element.getAndAdd(values, 1, 5);
        boolean changed =
                element.compareAndSet(values, 2, 12, 20);

        System.out.println(old); // 8
        System.out.println(changed); // true
        System.out.println((int) element.getVolatile(values, 1)); // 13
    }
}
```

Key points:

- The two coordinates are **`int[]` and `int index`**; index 1 means `values[1]`, not a byte offset `base + scale`.
- `getAndAdd` returns the **old value**; the resulting value at `values[1]` is 13.
- CAS on `values[2]` succeeds only if the witness value **equals 12**.
- The API checks bounds. Out-of-range access throws `ArrayIndexOutOfBoundsException`, never silently skipped.
- `values[i]++` by itself is **not atomic** when multiple threads increment the same slot.

**Reference arrays** also have VarHandles:

```java
VarHandle names =
        MethodHandles.arrayElementVarHandle(String[].class);

String original = new String("pending");
String[] values = {original};

boolean ok = names.compareAndSet(
        values, 0, original, "done"); // true
```

CAS on references uses **reference identity** (`==`), not `equals()`:

```java
String[] values = {new String("pending")};
boolean changed = names.compareAndSet(
        values, 0, new String("pending"), "done");
// false: same content but two distinct String objects.
```

Both snippets are **excerpts inside a method**, assuming `names` was created as above. For data relying on value-based equality, design an appropriate structure/concurrency protocol instead of expecting reference CAS to invoke `equals()`.

If you want a byte-array/ByteBuffer **view** typed as `int[]` or `long[]`, use `MethodHandles.byteArrayViewVarHandle` / `byteBufferViewVarHandle` and specify a `ByteOrder`. **The second coordinate is a byte offset**, not an element index; there are **alignment restrictions** for certain access modes. Do not confuse the two factory families.

## 9. Atomic Operations: CAS Is Not Ordinary Read-Write

### Compare-and-set (CAS)

```java
boolean success =
        COUNT.compareAndSet(counter, expected, updated);
```

CAS updates a variable **atomically** if its current value equals `expected`. Do not write:

```java
// Wrong in the presence of concurrent updates:
if ((int) COUNT.get(counter) == expected) {
    COUNT.set(counter, updated);
}
```

Between `get` and `set`, another thread can modify the value; this is a **check-then-act race**.

### Get-and-add / get-and-set

```java
int previous = (int) COUNT.getAndAdd(counter, 3);
int removed = (int) COUNT.getAndSet(counter, 0);
```

Both are **atomic read-modify-write** operations; they return the **old value**. If `getAndAdd` returns 4 after adding 3, the new value is 7. If logic uses a counter as a sequence number, check for **integer overflow** and ring-buffer limits.

An atomic update on one field **does not mean two fields of the same object are updated atomically like a transaction**.

### Compare-and-exchange

```java
int witness = (int) COUNT.compareAndExchange(
        counter, expected, updated);
```

`compareAndExchange` returns the observed **witness value**. When the witness equals `expected`, the update occurred. It differs from `compareAndSet`, which returns a boolean.

### Weak CAS Can Fail Spuriously

```java
int seen;
do {
    seen = (int) COUNT.getVolatile(counter);
} while (!COUNT.weakCompareAndSet(
        counter, seen, seen + 1));
```

`weakCompareAndSet` can return `false` **even when expected matches** (*spurious failure*). Use it only when your algorithm accounts for retries, contention, and starvation. For simply adding a number, **`getAndAdd` is usually easier to use and verify**.

Do not call `getAndAdd` on `boolean` or `Object`: numeric atomic updates support only appropriate variable types. With a dynamic abstraction, you can check `vh.isAccessModeSupported(...)`; in static code, pick the right type and method upfront.

## 10. Complete Java 24 Program: Field, Static, Array, and Multi-Thread

Create file **`VarHandleMigration24.java`**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleMigration24 {

    private int counter;
    private static int globalCounter;

    private static final VarHandle COUNT;
    private static final VarHandle GLOBAL;
    private static final VarHandle SLOT;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            COUNT = lookup.findVarHandle(
                    VarHandleMigration24.class, "counter", int.class);
            GLOBAL = lookup.findStaticVarHandle(
                    VarHandleMigration24.class, "globalCounter", int.class);
            SLOT = MethodHandles.arrayElementVarHandle(int[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        VarHandleMigration24 one = new VarHandleMigration24();

        // 1. Instance field
        COUNT.set(one, 1);
        int before = (int) COUNT.getAndAdd(one, 4); // 1 -> 5
        boolean cas = COUNT.compareAndSet(one, 5, 6);
        int witness = (int) COUNT.compareAndExchange(one, 6, 7);

        if (before != 1 || !cas || witness != 6
                || (int) COUNT.getVolatile(one) != 7) {
            throw new AssertionError("Instance field mismatch");
        }

        // 2. Static field (no receiver passed)
        GLOBAL.setVolatile(10);
        int oldGlobal = (int) GLOBAL.getAndAdd(2);
        if (oldGlobal != 10 || (int) GLOBAL.getVolatile() != 12) {
            throw new AssertionError("Static field mismatch");
        }

        // 3. Array element (pass array and element index)
        int[] slots = {5, 8};
        int oldSlot = (int) SLOT.getAndAdd(slots, 0, 3);
        boolean slotCas = SLOT.compareAndSet(slots, 1, 8, 9);

        if (oldSlot != 5 || !slotCas
                || (int) SLOT.getVolatile(slots, 0) != 8
                || (int) SLOT.getVolatile(slots, 1) != 9) {
            throw new AssertionError("Array mismatch");
        }

        // 4. Multiple threads incrementing a shared variable.
        VarHandleMigration24 shared = new VarHandleMigration24();
        int workers = 4;
        int iterations = 10_000;
        Thread[] threads = new Thread[workers];

        for (int i = 0; i < workers; i++) {
            threads[i] = new Thread(() -> {
                for (int n = 0; n < iterations; n++) {
                    int old = (int) COUNT.getAndAdd(shared, 1);
                    // old is explicitly cast for the VarHandle call-site type.
                    if (old < 0) {
                        throw new AssertionError("Counter overflow");
                    }
                }
            }, "atomic-" + i);
            threads[i].start();
        }

        for (Thread thread : threads) {
            thread.join();
        }

        int actual = (int) COUNT.getVolatile(shared);
        if (actual != workers * iterations) {
            throw new AssertionError(
                    "Expected 40000 but was " + actual);
        }

        System.out.println("instance=7, global=12, slots=[8,9]");
        System.out.println("atomic counter=" + actual);
        System.out.println("All VarHandle checks passed");
    }
}
```

Compile and run on JDK 24:

```bash
java --version
javac --version
javac VarHandleMigration24.java
java VarHandleMigration24
```

Expected output:

```text
instance=7, global=12, slots=[8,9]
atomic counter=40000
All VarHandle checks passed
```

No `--enable-preview`, `--add-opens`, `--add-exports`, or incubator modules needed. Remember `COUNT.getAndAdd` is a call-site type returning `int`, so the example **receives and casts the result `(int)`** even when only testing concurrency.

Try deny mode:

```bash
java --sun-misc-unsafe-memory-access=deny VarHandleMigration24
```

The program uses only standard APIs, so it still runs. In a real system, you must additionally test all dependencies and runtime branches rather than concluding from a demo that the entire app has no Unsafe calls left.

**Why must the multithreaded result be exact?** Each increment is an atomic RMW on the exact `COUNT`. After `Thread.join()`, the main thread has synchronized with worker completion. Note that thread scheduling order and speed are **not guaranteed**, yet the final total must be `40_000` once all increments complete.

## 11. Memory Ordering: Preserving Synchronization Relationships

VarHandle provides multiple access modes with distinct semantics:

| Group | Read | Write | Meaning |
|---|---|---|---|
| **Plain** | `get` | `set` | No cross-thread ordering guarantees |
| **Opaque** | `getOpaque` | `setOpaque` | Coherence/atomicity for the variable with weak ordering constraints |
| **Acquire/Release** | `getAcquire` | `setRelease` | Supports publish-then-consume synchronization per protocol |
| **Volatile** | `getVolatile` | `setVolatile` | Volatile-like semantics; stronger |
| **Atomic RMW** | CAS, `getAndAdd`, `getAndSet` | Atomic updates; Acquire/Release variants exist | Both atomicity and ordering must be considered |

A dangerous migration is turning `Unsafe.getIntVolatile` into `vh.get`, or `Unsafe.putOrderedInt` into `vh.set`: the program may pass single-threaded unit tests yet **lose visibility/happens-before under contention**.

### Publication Using Release and Acquire

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class Publication {
    private int payload;
    private boolean ready;

    private static final VarHandle READY;
    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(Publication.class, "ready", boolean.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    // Single-writer demo; payload is not modified after publishing.
    public void publish(int value) {
        payload = value;
        READY.setRelease(this, true);
    }

    // Single-reader demo; waits until ready=true is observed.
    public int await() {
        while (!(boolean) READY.getAcquire(this)) {
            Thread.onSpinWait();
        }
        return payload;
    }
}
```

The `setRelease` and `getAcquire` pair passes data from writer to reader in proper order: the writer writes `payload` before publishing, and the reader reads only after observing `ready=true` via acquire-load. The example has **no writer modifying `payload` afterwards**. Multiple writers/cycles require a more complex protocol.

**Do not deploy busy-wait by default**: `Thread.onSpinWait` can still burn CPU, especially during long waits. When the problem does not require a low-level lock-free protocol, prefer `CountDownLatch`, `BlockingQueue`, `CompletableFuture`, `synchronized`, or `Lock`.

Common pitfalls:

- Using `get` + `set` instead of CAS causes lost updates.
- Using `set` instead of `setRelease` when the reader needs `getAcquire`.
- Assuming an atomic counter turns every field of an object into an atomic transaction.
- Using `weakCompareAndSetPlain` without retrying on spurious failures.
- Mixing direct field writes, plain accesses, and volatile accesses on the same variable without a consistent protocol.

## 12. Private Field Lookup, Modules, and `final` Limits

`MethodHandles.Lookup` checks permissions at **handle-creation time**. Inside the class itself that defines a private field, `MethodHandles.lookup()` has sufficient rights to call `findVarHandle` as in section 6.

When a framework legitimately has permission to access private fields of another class, it can use `MethodHandles.privateLookupIn`:

```java
// Illustrated inside a method with an appropriate Owner class:
MethodHandles.Lookup caller = MethodHandles.lookup();

MethodHandles.Lookup ownerLookup =
        MethodHandles.privateLookupIn(Owner.class, caller);

VarHandle value = ownerLookup.findVarHandle(
        Owner.class, "value", int.class);
```

This **does not bypass Java access control**. If the field is inaccessible or the package belongs to a named module not appropriately opened to the caller's module, lookup may throw `IllegalAccessException`. In modular applications:

- Best practice is creating the VarHandle **inside the class owning the field** or exposing a well-designed public API.
- If a framework truly requires private lookup, declare `opens` for a specific package to the framework module or configure controlled permissions.
- Do not open all JDK internals by default with `--add-opens` just to preserve an old Unsafe mechanism.
- Do not assume `privateLookupIn` allows writing `final` fields; update modes are unsupported on `final` fields.

VarHandle is not a mechanism to mutate `record` invariants, `final` fields, or object headers. If a serializer/framework previously used Unsafe to write into immutable fields, switch to constructors, factories, builders, or supported serialization contracts.

## 13. Off-Heap Read/Write: FFM Instead of Field VarHandles

If legacy code allocates memory by address:

```java
// Legacy pseudo-code, NOT recommended for continued use:
long address = unsafe.allocateMemory(4096);
unsafe.putInt(address, 123);
// ... freeMemory(address) ...
```

then `findVarHandle(SomeClass.class, ...)` **is not the replacement**. For native/off-heap data, modern Java provides the **Foreign Function & Memory API** (FFM), standard since **Java 22 — JEP 454**.

Example file **`NativeMemoryDemo.java`** on JDK 24:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory =
                    arena.allocate(ValueLayout.JAVA_INT);

            memory.set(ValueLayout.JAVA_INT, 0, 123);
            int value = memory.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value); // 123
        } // Arena closes, native memory is reclaimed.
    }
}
```

FFM provides **lifetime, bounds, layout, alignment, and access checks**. For complex memory structures, `MemoryLayout` can derive VarHandles for the layout; that is a **use case of VarHandle for a safely described memory layout**, quite different from passing a raw `long address` as a coordinate.

Solution selection table:

| Need | APIs to consider |
|---|---|
| Normal Java field access | Direct field syntax; VarHandle when special modes are truly needed |
| Standalone counters | `AtomicInteger`, `AtomicLong`, `LongAdder` |
| CAS on fields | VarHandle `compareAndSet` |
| Atomic updates on array elements | `arrayElementVarHandle`, `AtomicIntegerArray` |
| Byte buffers with endianness, multi-byte read/write | `ByteBuffer` or `byteArrayViewVarHandle` / `byteBufferViewVarHandle` |
| Native/off-heap allocation and access | `Arena`, `MemorySegment`, `ValueLayout` (FFM) |
| Coordination across multiple threads | `synchronized`, `Lock`, `BlockingQueue`, `CountDownLatch` when suitable |

**View VarHandles from `byte[]`/`ByteBuffer` take byte offsets**, which can have alignment restrictions for atomic modes. Do not confuse them with the **element index** of `arrayElementVarHandle`, nor assume every memory location supports CAS.

## 14. Migration Process for Projects and Dependencies

### Step 1 — Find Unsafe Calls

Search application source, configuration, and replaceable dependencies:

```text
sun.misc.Unsafe
jdk.internal.misc.Unsafe
objectFieldOffset
staticFieldOffset
arrayBaseOffset
arrayIndexScale
getIntVolatile
putOrderedInt
compareAndSwapInt
compareAndSetInt
getAndAddInt
getObjectVolatile
```

`jdk.internal.misc.Unsafe` is another internal API and **must not be treated as a valid replacement API**. Switching from `sun.misc.Unsafe` to `jdk.internal.misc.Unsafe` only trades one internal-API risk for another.

You can use `jdeps` as a static check layer:

```bash
jdeps --jdk-internals app.jar
```

Inspect the actual deployed JAR libraries as well. `jdeps` cannot find all reflection, lazy code, native calls, and dynamically generated bytecode. It **does not replace** runtime diagnostics.

### Step 2 — Exercise Code Paths in Staging

```bash
java --sun-misc-unsafe-memory-access=debug \
     -jar app.jar
```

Run startup, HTTP/API routes, database drivers, serializers, cache/messaging, error paths, background jobs, and shutdown. Capture stack traces to identify dependencies/callers. `debug` can generate **heavy logs and performance impact**, so do not leave it on long-term in production.

### Step 3 — Migrate Code and Upgrade Libraries

- For self-managed code: map **old method → VarHandle/Atomic/FFM → ordering → test case**.
- For libraries: update to a version declared compatible with the newer JDK by the vendor, while checking performance/native behavior changes.
- Do not patch JVM internals or repackage modules to bypass warnings.
- If a library cannot be upgraded yet, `allow` can **temporarily** reduce noise after accepting the risk, but must have an expiration date and replacement plan.
- Avoid silent fallbacks: failure in a VarHandle lookup should not quietly fall back to Unsafe without visibility.

### Step 4 — Fail-Fast Testing

```bash
java --sun-misc-unsafe-memory-access=deny \
     -jar app.jar
```

On JDK 24–27, if a code path calls a denied method, the JVM throws `UnsupportedOperationException`. If the app passes on the tested workload, record the **JDK/vendor version, executed branches, libraries, and test coverage**; do not claim every code path is clean.

**Do not enable `deny` directly in production still running legacy libraries** before testing, as it can bring down the application.

### Step 5 — Verify Semantics, Load, and Performance

| Test target | Cases to cover |
|---|---|
| Instance field | Primitive/reference types, private lookup, null receiver, final fields |
| Static field | No receiver coordinate, proper class initialization |
| Array | First/last index, out-of-bounds, null, primitive/reference types |
| Atomic operations | `getAndAdd`, CAS, get-and-set, compare-and-exchange |
| CAS contention | Multiple threads, weak CAS retries, ABA/identity if applicable |
| Visibility | Volatile, release/acquire, no invalid mixing with plain accesses |
| Library | Startup, lazy paths, serializer/IO, custom class loaders, and plugins |
| JDK versions | JDK 24 to understand warnings and a supported JDK for deployment |
| Performance | JMH/JCStress or realistic load benchmarks with warm-up and repeated runs |

Do not use a single `System.nanoTime` measurement as proof that VarHandle is "as fast as" or "faster than" Unsafe. Measure on the **exact workload and CPU/JDK**, comparing throughput, latency, contention, CPU, and GC. In HotSpot Java, VarHandle can be well optimized, yet optimization never makes an algorithm with broken memory ordering correct.

## 15. Common Errors and Misconceptions

| Symptom / statement | Cause | Solution |
|---|---|---|
| Unsafe warning even though source does not import it | A library/agent calls memory-access methods | Use `debug` to get stack trace, update dependency |
| `deny` makes app throw `UnsupportedOperationException` | Code path still calls a prohibited method | Locate caller, migrate/replace library |
| Enabled `--enable-preview` yet warning persists | Wrong mechanism; VarHandle is a standard Java SE API | Preview is not needed |
| Added `--add-opens` yet warning persists | Opening modules does not remove Unsafe calls | Migrate to standard APIs |
| `NoSuchFieldException` from `findVarHandle` | Wrong field name or variable type | Check declaring class, name, and `int.class` vs `long.class` |
| `IllegalAccessException` from lookup | Caller lacks private/module access | Use valid lookup, targeted `opens` |
| `WrongMethodTypeException` | Wrong coordinates or return/value type passed | Check `coordinateTypes` and `varType`, cast properly |
| CAS on two `String`s with equal content always fails | CAS compares **reference identity**, not `equals` | Choose object identity per protocol |
| Using `get` + `set` instead of CAS loses increments | Check-then-act race | Use atomic RMW |
| `getAndAdd` returns old value | Intended API semantics, not a bug | Add 1 if increment-and-get behavior is desired |
| `getAndAdd` fails on `boolean`/`Object` | Numeric mode does not support those types | Use appropriate variable type/mode |
| Using `set` instead of `setRelease` | Loses publish/consume ordering | Preserve acquire/release protocol |
| Cannot update `final` field | VarHandle respects finality | Redesign construction/serialization |
| Passing byte offsets to `arrayElementVarHandle` | Confused Unsafe layout with array index | Use `vh.get(array, index)` |
| View VarHandle alignment error | Unaligned byte offset/byte order | Align data or use ByteBuffer API |
| Works on JDK 24 but fails on newer JDK upgrade | Code still depends on unsupported API or different JDK vendor | Build/test on target JDK, remove Unsafe |

## 16. Exercises, Questions, and Checklist

### Exercises

1. For `Account { private int balance; }`, write a `VarHandle` and three methods: `readVolatile`, `deposit` using `getAndAdd`, and `compareAndSet` for conditional withdrawal. **Why doesn't a single CAS on balance automatically protect every business invariant?**
2. For `static int total`, write `findStaticVarHandle` and explain why `getAndAdd(1)` takes no receiver.
3. For `int[] counts={5,8,12}`, atomically increment `counts[1]` to 13 and CAS `counts[2]` from 12 to 20. Why are `arrayBaseOffset`/`arrayIndexScale` unnecessary?
4. Run `VarHandleMigration24` on JDK 24 or target JDK. Try increasing thread count and iterations; what product must `atomic counter` equal? Try switching to `get` + `set` and observe that lost updates **can** occur.
5. Test `Publication` with one writer and one reader. Why must `setRelease`/`getAcquire` be preserved and the writer prevented from modifying payload after publishing?
6. Use `debug` on an app with a legacy dependency. Capture the **method and stack trace** calling Unsafe, then locate an upgraded dependency and test `deny`.
7. Create a VarHandle for `private final int id`. Which modes work? Why are `set`/CAS unsupported?
8. Write an FFM `Arena`/`MemorySegment` version for a 4-byte native allocation case; compare with `Unsafe.allocateMemory` on bounds and lifetime.
9. Build a CI checklist ensuring new libraries do not reintroduce Unsafe calls in startup, serialization, database, error paths, or shutdown.

### Checklist

- [ ] Know JEP 471/JDK 23 deprecated-for-removal and JEP 498/JDK 24 runtime warnings; do not claim removal in JDK 27.
- [ ] Know `allow`, `warn`, `debug`, `deny` and understand `deny` only verifies executed code paths.
- [ ] Can create `findVarHandle` for instance fields and `findStaticVarHandle` for static fields.
- [ ] Can create `arrayElementVarHandle` and know coordinates are **array and element index**.
- [ ] Distinguish `get`/`set`, opaque, acquire/release, and volatile.
- [ ] Use CAS, compare-and-exchange, and get-and-add/get-and-set with proper atomic semantics.
- [ ] Know `getAndAdd` returns old value and weak CAS can fail spuriously.
- [ ] Do not use VarHandle to bypass private/module permissions or mutate final fields.
- [ ] Do not copy Unsafe byte offsets into VarHandle array coordinates.
- [ ] Know to use FFM for native/off-heap memory.
- [ ] Tested multiple threads, dependencies, and target JDK under controlled `deny`.
- [ ] Prefer higher-level APIs when low-level handles are not truly needed.

## Official and Currently Applicable Documentation

1. [OpenJDK — JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — status since JDK 23, standard API replacements.
2. [OpenJDK — JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — JDK 24 warnings and control modes.
3. [OpenJDK — JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle standard since JDK 9.
4. [Oracle JDK 24 — `VarHandle`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, coordinates, atomicity, and ordering.
5. [Oracle JDK 24 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — field lookup and access checking.
6. [Oracle JDK 24 — `MethodHandles`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html) — array element/view handles and `privateLookupIn`.
7. [Oracle JDK 24 — The `java` Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`.
8. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 498.
9. [Oracle JDK 27 — Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — Unsafe removal roadmap, standard replacement APIs.
10. [Oracle JDK 27 — `VarHandle`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — current API status.
11. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM standard since JDK 22.
12. [Oracle JDK 24 — `MemorySegment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/foreign/MemorySegment.html) — lifetime, bounds, and memory layouts.
13. [Oracle JDK 24 — `AtomicInteger`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — simple solution for atomic counters.
14. [Oracle JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — option still supported and defaults to `warn`.
