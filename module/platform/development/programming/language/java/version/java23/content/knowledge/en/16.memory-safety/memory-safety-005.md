# Atomic Operations and Support Conditions for Each Access Mode

`VarHandle` provides a way to access a variable with different levels of atomicity and memory ordering. A handle can reference a field, an array element, or a value in a memory region described by the Foreign Function & Memory API. For each read, write, or update, the program selects a specific **access mode** such as `getAcquire`, `setRelease`, `compareAndSet`, or `getAndAdd`.

An important distinction is between **atomicity** and **memory ordering**. Atomicity guarantees that an operation is observed as an indivisible unit; ordering governs how that operation is ordered relative to other reads and writes across threads. An access mode may provide one or both guarantees, depending on the kind of operation.

## 1. API Status and Scope of Use

`VarHandle` was introduced in Java 9 and is a stable API in `java.lang.invoke`. The access modes in this article belong to the standard API, requiring no preview flags on current JDKs. `MemoryLayout` and VarHandles accessing `MemorySegment` belong to the Foreign Function & Memory API, which became stable in JDK 22 under JEP 454.

There is no need to use internal APIs like `sun.misc.Unsafe` for common atomic operations. For simple counters or references, `AtomicInteger`, `AtomicLong`, and `AtomicReference` remain readable high-level choices. `VarHandle` is useful when direct access to fields, arrays, or structured memory regions is needed, or when fine-grained memory ordering selection is required.

## 2. A VarHandle Describes a Variable and Access Coordinates

Each `VarHandle` has:

- **Variable type**: the type of the value read or written, which can be primitive or reference.
- **Coordinate types**: the arguments identifying the specific variable to access, such as an instance containing a field or an array along with an element index.
- **Supported access modes**: the set of operations supported by the factory method for that kind of variable.

For example, a VarHandle for an instance field has the containing class as its coordinate type; a VarHandle for an array element has two coordinates: the array and an `int` index; a VarHandle for a static field requires no coordinates. When calling an access mode, argument types and return types must match the handle's access mode type.

Handles can be created using `MethodHandles.Lookup` or the corresponding factory method:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                Counter.class, "value", int.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
```

`findVarHandle` checks access permissions when creating the handle. A handle with permission to access a private field should be kept within a trusted scope; do not share it with untrusted code if reading or modifying that field could cause harm.

## 3. Access Mode Groups

VarHandle organizes access modes into five groups:

| Group | Representative Methods | Result |
| --- | --- | --- |
| Read | `get`, `getOpaque`, `getAcquire`, `getVolatile` | Reads the value with the chosen ordering |
| Write | `set`, `setOpaque`, `setRelease`, `setVolatile` | Writes the value with the chosen ordering |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndSet` and variants | Conditionally updates or replaces the value atomically |
| Numeric atomic update | `getAndAdd` and variants | Atomically adds and returns the old value |
| Bitwise atomic update | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` and variants | Atomically updates bits or boolean values |

The access modes in the atomic update, numeric atomic update, and bitwise atomic update groups combine an atomic update with the memory ordering specified in the method name. An atomic operation does not mean all other operations on related variables are automatically ordered as desired.

## 4. Plain, Opaque, Acquire/Release, and Volatile

These are the main ordering levels used for reads and writes:

| Mode | Read Method | Write Method | Atomicity and Ordering |
| --- | --- | --- | --- |
| Plain | `get` | `set` | Creates no observable ordering with other threads. `get`/`set` are guaranteed bitwise atomic only for references and primitives up to 32 bits; `long`/`double` have exceptions on 32-bit platforms. |
| Opaque | `getOpaque` | `setOpaque` | Bitwise atomic and coherent in access order for the same variable; creates no broad ordering relationship across different variables. |
| Acquire/Release | `getAcquire` | `setRelease` | Acquire guarantees subsequent accesses are not reordered before the read; Release guarantees prior accesses are not reordered after the write. The Release/Acquire pair is suitable for publishing data. |
| Volatile | `getVolatile` | `setVolatile` | Semantics like `volatile` access; volatile operations are placed in a total order under the Java Memory Model. |

Supported read/write access modes, except `get` and `set`, provide atomic access for references and all primitive types. For `get`/`set`, atomicity for `long` and `double` is not guaranteed on 32-bit platforms; other types have bitwise atomicity guarantees per the Javadoc.

### Publishing Data with Release and Acquire

One thread can write data first, then use Release to publish that the data is ready. Another thread uses Acquire to read the signal; if it observes the published value, writes prior to Release become visible to reads after Acquire.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class MessageBox {
    int payload;
    boolean ready;

    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                MessageBox.class, "ready", boolean.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        payload = value;
        READY.setRelease(this, true);
    }

    int readWhenReady() {
        if ((boolean) READY.getAcquire(this)) {
            return payload;
        }
        return -1;
    }
}
```

The example assumes only one thread writes `payload` before publishing and reading threads do not modify this field. Release/Acquire establishes the relationship needed for the reader to see the written payload. If the data continues to be modified concurrently by multiple threads, a more complete synchronization protocol is needed.

## 5. Atomic Update: CAS, Compare-and-Exchange, and Get-and-Set

These operations read the current value and update it in a single atomic operation:

| Method | Behavior | Memory Semantics |
| --- | --- | --- |
| `compareAndSet(expected, newValue)` | Writes `newValue` if current value matches `expected`; returns `true` if successful | Volatile read and volatile write |
| `compareAndExchange(expected, newValue)` | Like CAS but returns the read witness value | Volatile read and volatile write |
| `compareAndExchangeAcquire(...)` | Returns witness value; read has Acquire, write is plain | Acquire read + plain write |
| `compareAndExchangeRelease(...)` | Returns witness value; read is plain, write has Release | Plain read + Release write |
| `getAndSet(newValue)` | Writes new value and returns old value | Volatile read and volatile write |
| `getAndSetAcquire(...)` | Replaces value, returns old value | Acquire read + plain write |
| `getAndSetRelease(...)` | Replaces value, returns old value | Plain read + Release write |

The `weakCompareAndSet` variants include:

- `weakCompareAndSetPlain`: plain read/write semantics.
- `weakCompareAndSetAcquire`: Acquire read, plain write.
- `weakCompareAndSetRelease`: plain read, Release write.
- `weakCompareAndSet`: volatile read/write semantics.

Weak CAS can fail spuriously (*spurious failure*) even when the current value equals expected. When used in a loop, always check the return value and retry if the algorithm requires a guaranteed update. For ordinary code, `compareAndSet` is usually easier to use.

Example incrementing a bounded counter:

```java
// Place this method inside the Counter class from the previous example.
static int incrementIfBelow(Counter counter, int limit) {
    for (;;) {
        int current = (int) VALUE.getVolatile(counter);
        if (current >= limit) {
            return current;
        }

        if (VALUE.compareAndSet(counter, current, current + 1)) {
            return current + 1;
        }
        // Another thread updated it; read again and try once more.
    }
}
```

CAS on references compares identity with `==`, without calling `equals()`. For primitive `float` and `double`, atomic update access modes use bitwise representation for comparison. Hence `+0.0` and `-0.0` differ, and two NaN values may carry different bit patterns.

## 6. Numeric Atomic Update

`getAndAdd`, `getAndAddAcquire`, and `getAndAddRelease` atomically add a new value to the current value and return the value before addition.

| Variable Type | `getAndAdd` Supported for Field/Array? | Notes |
| --- | --- | --- |
| `byte`, `short`, `char`, `int`, `long` | Yes | Updates on the variable's own type, not a separate read-then-write sequence |
| `float`, `double` | Yes | Atomic update uses bit representation when comparing values during the update |
| `boolean` | No | Not a numeric type |
| Reference such as `String` or `Object` | No | Use CAS/getAndSet if replacing a reference is needed |

Example incrementing a `long` field:

```java
// Place inside the class owning the long field and the TOTAL handle.
private static final VarHandle TOTAL = ...; // handle for the long field

long previous = (long) TOTAL.getAndAdd(this, 5L);
long current = previous + 5L;
```

Do not replace `getAndAdd` with a `get` then `set` pair if multiple threads update concurrently. Two threads can read the same stale value and overwrite each other's results, losing an increment (*lost update*).

## 7. Bitwise Atomic Update

`getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` and their Acquire/Release variants atomically apply a bitmask update and return the old value.

For fields and arrays, supported types are:

- `boolean`: corresponding operations are logical OR, AND, XOR.
- `byte`, `short`, `char`, `int`, `long`: bitwise operations on integer values.
- `float`, `double`, and references: bitwise atomic updates are not supported.

Example setting a flag in a bit field:

```java
// Place inside the class owning the int field and the FLAGS handle.
private static final VarHandle FLAGS = ...; // handle for the int field
static final int READY = 1 << 0;
static final int CLOSED = 1 << 1;

void markReady() {
    FLAGS.getAndBitwiseOr(this, READY);
}

void clearReady() {
    FLAGS.getAndBitwiseAnd(this, ~READY);
}
```

If multiple threads update flags concurrently, bitwise atomic updates prevent losing bits from non-atomic read-modify-write operations.

## 8. Support Conditions by VarHandle Kind

Not every factory method supports every access mode. Conditions depend on variable type, writability, alignment, and backing memory type.

### Instance Fields and Static Fields

`MethodHandles.Lookup.findVarHandle(...)` creates a handle for an instance field; `findStaticVarHandle(...)` creates a handle for a static field. For both field types:

| Condition | Affected Access Modes |
| --- | --- |
| Field is `final` | Write, atomic update, numeric atomic update, and bitwise atomic update are not supported; read modes can still be used |
| Field type is `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Numeric atomic updates are supported |
| Field type is `boolean`, `byte`, `short`, `char`, `int`, `long` | Bitwise atomic updates are supported |
| Field type is reference | Atomic updates such as CAS, compare-and-exchange, and get-and-set are supported if writable; no numeric/bitwise updates |

For `float` or `double` fields, numeric and atomic update access modes compare values by bit representation. When using `compareAndSet` or `compareAndExchange`, note that NaN and signed zero can cause comparisons to fail unexpectedly.

### Array Element VarHandle

`MethodHandles.arrayElementVarHandle(arrayClass)` creates a handle with two coordinates: array and index. Support conditions for numeric and bitwise updates by component type match those of fields:

| Component Type | General Atomic Update (CAS/exchange/get-set) | Numeric Update | Bitwise Update |
| --- | --- | --- | --- |
| Reference | Yes | No | No |
| `boolean` | Yes | No | Yes, logical |
| `byte`, `short`, `char`, `int`, `long` | Yes | Yes | Yes |
| `float`, `double` | Yes | Yes | No |

The array reference must be non-null and the index must be within bounds. Accessing with invalid coordinates can throw `NullPointerException` or `ArrayIndexOutOfBoundsException`, independent of whether the access mode is supported.

### Byte Array View VarHandle

`MethodHandles.byteArrayViewVarHandle(...)` interprets a `byte[]` as `short`, `char`, `int`, `long`, `float`, or `double` elements in a chosen byte order. This kind of handle **supports only plain `get` and `set`**. Other access modes, including volatile, CAS, numeric, and bitwise updates, throw `UnsupportedOperationException`.

Because the byte offset may not be aligned to the data type size, do not use a byte-array view handle assuming operations on `long` or `double` are always atomic; plain access on wide data may suffer word tearing.

### ByteBuffer View VarHandle

`MethodHandles.byteBufferViewVarHandle(...)` also interprets a buffer as primitive types other than `byte`, but support conditions depend on the buffer type and offset:

| Case | Access Mode Conditions |
| --- | --- |
| Heap `ByteBuffer` | Always unaligned; only plain `get` and `set` are supported. Other modes throw `IllegalStateException`. |
| Direct `ByteBuffer`, misaligned offset | Only `get` and `set`; other modes throw `IllegalStateException`. Atomicity is guaranteed only to the lower alignment unit permitted by the address and access size. |
| Direct `ByteBuffer`, aligned offset | Read/write modes for all view types; atomic updates for `int`, `long`, `float`, `double`; numeric and bitwise atomic updates for `int`, `long`. `get`/`set` for `long`/`double` still carry no atomicity guarantee. |

Offset alignment can be checked with `ByteBuffer.alignmentOffset(index, sizeOfType)`. For a misaligned direct buffer, the lowest guaranteed level of atomicity depends on the largest power of two dividing `gcd(underlying address, access size)`. If the buffer is read-only, write operations may throw `ReadOnlyBufferException`. All accesses must also stay within the buffer's `limit()`.

### VarHandle Created from MemoryLayout / ValueLayout

The Foreign Function & Memory API can create VarHandles from `MemoryLayout.varHandle(...)` or `ValueLayout.varHandle()`. Support depends on the layout's carrier type `T`, alignment constraint `A`, and access size `S`.

A handle is considered aligned when `A >= S`. For an aligned layout, the JDK guarantees:

| Group | Guaranteed Supported Types |
| --- | --- |
| Read/write | All carrier types; specifically `get`/`set` for `long`, `double`, `MemorySegment` have no atomicity guarantee |
| Atomic update | `int`, `long`, `float`, `double`, `MemorySegment` |
| Numeric atomic update | `int`, `long`, `MemorySegment` |
| Bitwise atomic update | `int`, `long`, `MemorySegment` |

If `A < S`, the handle is unaligned and supports only `get`/`set`; other modes throw `UnsupportedOperationException`. Even `get`/`set` on an unaligned handle can suffer word tearing. When accessing a `MemorySegment`, the actual address alignment, segment bounds, and memory lifetime must also be respected.

Example using `ValueLayout.JAVA_INT` which has a 4-byte size and natural alignment:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
    VarHandle value = ValueLayout.JAVA_INT.varHandle();

    value.set(segment, 0L, 40);
    int previous = (int) value.getAndAdd(segment, 0L, 2);
    int current = (int) value.get(segment, 0L);
    // previous = 40, current = 42
}
```

`ValueLayout.JAVA_INT_UNALIGNED` has 1-byte alignment; it cannot be used for atomic update access modes. Choose an aligned layout when atomic access on native memory is needed.

## 9. Checking Access Modes Before Calling

VarHandle provides `isAccessModeSupported(VarHandle.AccessMode)` to check whether a mode is supported by the handle. `get` is always supported; other modes depend on the factory method and variable conditions.

```java
if (!VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD)) {
    throw new UnsupportedOperationException(
        "This VarHandle does not support atomic addition"
    );
}

int oldValue = (int) VALUE.getAndAdd(counter, 1);
```

`accessModeType(mode)` returns a `MethodType` describing the exact coordinates, parameters, and return type of the mode. `varType()` and `coordinateTypes()` are also useful when building frameworks or validating handles generically.

Checking `isAccessModeSupported` does not replace checking actual arguments. A mode may be supported, yet the call can still fail due to wrong types, wrong coordinates, out-of-bounds index, read-only buffer, offset alignment, or an expired segment lifetime.

Common exceptions:

| Exception | Common Cause |
| --- | --- |
| `UnsupportedOperationException` | Factory does not support the mode; final field; byte-array view allows only plain access; unaligned memory layout |
| `WrongMethodTypeException` | Argument or return types at the call site do not match the access mode type |
| `ClassCastException` | Passed reference does not match the variable type or coordinate type |
| `IllegalStateException` | Accessing a ByteBuffer view with a non-plain mode at a misaligned offset |
| `ReadOnlyBufferException` | Attempting to write to a read-only ByteBuffer |
| `IndexOutOfBoundsException` | Array index or ByteBuffer offset out of bounds |

## 10. Access Mode Overrides the Field's `volatile` Modifier

If a field is declared `volatile`, VarHandle does not automatically force every access to be volatile. The called access mode determines the memory semantics of that access. For example, calling `get()` on a VarHandle pointing to a `volatile` field is still a plain read; calling `getAcquire()` or `getVolatile()` is required to request the corresponding ordering.

Mixing plain, opaque, acquire/release, and volatile on the same variable requires an explicit memory model design. Otherwise, the Java Memory Model may allow unexpected outcomes. Explicitly document the producer/consumer protocol and choose matching access mode pairs instead of mechanically upgrading every operation to volatile.

## 11. Choosing an Access Mode by Requirement

| Requirement | Access Mode to Consider |
| --- | --- |
| Single-threaded read/write or no synchronization with other threads needed | `get` / `set` |
| Need atomic access and coherence on the same variable, without ordering across variables | `getOpaque` / `setOpaque` |
| Publishing data from producer to consumer | `setRelease` combined with `getAcquire` |
| Need `volatile`-like semantics | `getVolatile` / `setVolatile` |
| Replace value only if still equal to expected value | `compareAndSet` |
| Need to know the witness value on compare/exchange | `compareAndExchange` or Acquire/Release variants |
| Update a numeric counter | `getAndAdd` or appropriate variant |
| Update multiple bit flags | `getAndBitwiseOr/And/Xor` or appropriate variant |

Do not pick a stronger mode than necessary without understanding its cost and semantics; yet do not use plain access merely for speed when the algorithm requires inter-thread synchronization. Atomic updates are also not inherently lock-free on every platform; the API specifies atomic semantics, without promising an implementation always uses a single CPU instruction.

## 12. Common Mistakes

- **Treating atomicity and ordering as the same thing:** an atomic operation does not automatically establish happens-before for other data. Choose acquire/release or volatile when data publication is needed.
- **Using `get` then `set` to increment a counter:** two separate operations do not form an atomic addition; use `getAndAdd` or a CAS loop.
- **Using CAS on references expecting `equals` to be called:** CAS compares identity, not object contents.
- **Assuming a `volatile` field makes every VarHandle access volatile:** the specific access mode overrides the field's declared memory semantics.
- **Calling write/update on a `final` field:** those modes are not supported.
- **Using numeric updates for references or boolean:** numeric atomic updates exist only on numeric types supported by the factory.
- **Using bitwise updates for float/double:** these types do not support bitwise atomic updates.
- **Ignoring float/double bit representations:** NaN and `-0.0`/`+0.0` can cause CAS to fail contrary to assumptions based on the `==` operator.
- **Using byte-array view as an atomic integer:** this factory supports only plain `get`/`set`.
- **Using a heap ByteBuffer view for CAS:** heap buffers are always unaligned; modes other than plain will fail.
- **Using an unaligned memory layout for atomic updates:** only `get`/`set` are supported, and word tearing remains a risk.
- **Checking only the mode without checking coordinates:** a supported mode does not mean array indices, buffer offsets, or segment lifetimes are valid.
- **Assuming atomic implies lock-free:** Javadoc guarantees access mode semantics, not a lock-free implementation.

## 13. Safe Application Process

1. Identify the variable to access: field, array element, ByteBuffer view, or MemorySegment.
2. Create the VarHandle using the appropriate factory and verify access permissions at creation time.
3. Check the variable type, coordinate types, and set of access modes supported by the factory.
4. Determine whether the algorithm needs atomicity, ordering, or both.
5. Choose the specific mode; for producer/consumer, explicitly define the Release/Acquire or Volatile pair.
6. For numeric/bitwise updates, confirm the variable type is in the supported set.
7. For buffers and memory layouts, check alignment, read-only state, bounds, and lifetime.
8. Use `isAccessModeSupported` to verify handle capabilities and validate arguments at runtime.
9. Test on the actual deployment environment; do not infer lock-freedom or performance purely from the access mode name.

VarHandle lets you choose precisely how a variable is read, written, and updated in a multithreaded environment. To use it correctly, check both the variable type and the factory creating the handle, distinguish atomicity from ordering, and consider alignment and underlying memory bounds. When the requirement is simply a basic atomic counter or reference, the `java.util.concurrent.atomic` classes remain a clear choice; use VarHandle when lower-level access control and memory semantics are required.

## References

- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access mode groups, atomicity, memory ordering, `isAccessModeSupported`, and `accessModeType`.
- [MethodHandles — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — `arrayElementVarHandle`, byte-array views and ByteBuffer views, support conditions by component type and alignment.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — `findVarHandle` and `findStaticVarHandle`, field access permissions, final/numeric/bitwise conditions.
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — alignment, VarHandles from layouts, and access mode conditions for MemorySegment.
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — `varHandle()` and aligned/unaligned layouts.
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — introduces VarHandle in JDK 9.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — makes the Foreign Function & Memory API a stable API in JDK 22.
