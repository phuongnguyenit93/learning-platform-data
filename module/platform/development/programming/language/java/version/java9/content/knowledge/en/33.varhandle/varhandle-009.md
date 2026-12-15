# Supported Access Modes by Variable Type and Characteristics

VarHandle is a strongly typed reference to a variable or a family of variables identified by coordinates. This API has existed since Java 9 and supports reads, writes, and atomic updates at different memory ordering levels. However, **not every VarHandle supports every access mode**. The set of valid modes depends on the variable type, whether the variable is read-only, the kind of memory region the handle represents, and conditions such as alignment.

Before invoking a mode, check the contract of the factory that created the VarHandle and use `isAccessModeSupported`. When a mode is not supported, the corresponding call throws `UnsupportedOperationException`.

## 1. Variable type and coordinate types

A VarHandle describes two components:

- **Variable type**: the type of the value read or written, returned by `varType()`.
- **Coordinate types**: the arguments used to locate the specific variable, returned by `coordinateTypes()`.

For example, for an instance field:

~~~java
VarHandle count = MethodHandles.lookup().findVarHandle(
        Counter.class,
        "value",
        int.class
);
~~~

This handle has variable type `int` and coordinate type `Counter`, because an instance is required to identify the field.

Other factories have different coordinates:

| Variable kind | Common factory | Coordinate types |
|---|---|---|
| Instance field | `findVarHandle` | Instance containing the field |
| Static field | `findStaticVarHandle` | No coordinates |
| Array element | `arrayElementVarHandle` | Array and `int` index |
| `byte[]` view | `byteArrayViewVarHandle` | `byte[]` and byte offset |
| `ByteBuffer` view | `byteBufferViewVarHandle` | `ByteBuffer` and byte offset |

The coordinate types dictate how access modes are called. For instance, an array element handle takes both the array and the index; a static field handle takes no receiver object.

## 2. Access mode groups

Modes are divided into five main groups:

| Group | Representative methods | Purpose |
|---|---|---|
| Read | `get`, `getVolatile`, `getAcquire`, `getOpaque` | Read according to selected memory ordering |
| Write | `set`, `setVolatile`, `setRelease`, `setOpaque` | Write according to selected memory ordering |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndSet` | Atomic updates |
| Numeric atomic update | `getAndAdd` | Atomically add to the current value |
| Bitwise atomic update | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` | Update via bitwise operations |

Some groups have `Acquire` and `Release` variants, such as `getAndAddAcquire`, `getAndAddRelease`, or `getAndSetAcquire`. They alter the memory ordering of the operation without making an otherwise unsupported mode valid.

## 3. Memory ordering of read and write modes

Read/write modes differ in the ordering observed across threads:

| Mode | Read | Write | Meaning |
|---|---|---|---|
| Plain | `get` | `set` | Normal access, creates no cross-thread ordering |
| Opaque | `getOpaque` | `setOpaque` | Accesses to the same variable are observed coherently, creates no ordering with other variables |
| Acquire/Release | `getAcquire` | `setRelease` | Acquire reads after corresponding Release writes; operations after acquire are not moved before it |
| Volatile | `getVolatile` | `setVolatile` | Volatile semantics and total order across volatile operations |

Plain `get` and `set` only guarantee bitwise atomicity for references and primitives up to 32 bits in size. For `long` or `double` on 32-bit platforms, plain access must not be assumed to be atomic.

Opaque ensures coherence across accesses to the same variable. Acquire/Release is used for publishing data: the writing thread finishes data writes and calls `setRelease`; a reading thread observing the flag via `getAcquire` ensures subsequent read operations are ordered after the acquire.

Volatile has stronger ordering, and volatile operations are totally ordered with respect to one another. Choose modes based on the actual synchronization protocol; do not use volatile for every variable just to avoid reasoning about the memory model.

**Important note:** a VarHandle's access mode determines the memory semantics of that individual access, even when the field is declared `volatile`. Calling `get` on a volatile field is still a plain access; calling `getVolatile` is what requests volatile semantics. Avoid mixing different modes on the same variable unless correctness under the Java Memory Model has been established.

## 4. Variable type determines atomic update groups

For a writable field or array element, the atomic update groups depend on the variable type:

| Variable type | CAS / exchange / getAndSet | getAndAdd | Bitwise OR/AND/XOR |
|---|---:|---:|---:|
| Reference | Yes | No | No |
| `boolean` | Yes | No | Yes |
| `byte`, `short`, `char` | Yes | Yes | Yes |
| `int`, `long` | Yes | Yes | Yes |
| `float`, `double` | Yes | Yes | No |

Explanation:

- References can be compared and replaced atomically, but addition and bitwise operations do not exist for references.
- `boolean` supports bitwise operations with logical semantics, but does not support numeric addition.
- `byte`, `short`, `char`, `int`, and `long` support both numeric and bitwise atomic updates.
- `float` and `double` support numeric addition, but do not support bitwise atomic updates.
- Modes with `Acquire`/`Release` suffixes follow the same support conditions as their corresponding group.

For floating-point atomic updates, comparisons in update modes use the bitwise representation. Therefore, `-0.0` and `+0.0` can be distinguished; `NaN` values must also be handled by their bit patterns rather than ordinary comparison rules.

## 5. Final variables only support reads

If a VarHandle points to a read-only variable, such as a `final` field, write and atomic update modes are not supported.

For a `final` field, the supported read modes are:

- `GET`
- `GET_VOLATILE`
- `GET_ACQUIRE`
- `GET_OPAQUE`

Modes such as `SET`, `SET_VOLATILE`, `COMPARE_AND_SET`, `GET_AND_SET`, and `GET_AND_ADD` are not supported. Calling a write mode throws `UnsupportedOperationException`.

VarHandle is not a mechanism to bypass Java's `final` rules. If data needs to change, design a mutable variable or replace objects under an immutable model; do not rely on reflection or internal access tricks to modify `final` fields.

## 6. Static and instance fields differ in coordinates

Whether a field is static or instance primarily determines how the variable is identified:

~~~java
VarHandle instanceValue = lookup.findVarHandle(
        Counter.class, "value", int.class
);

VarHandle globalValue = lookup.findStaticVarHandle(
        Counters.class, "total", long.class
);
~~~

With `instanceValue`, access modes take a `Counter` as a coordinate:

~~~java
instanceValue.get(counter);
instanceValue.set(counter, 10);
~~~

With `globalValue`, no receiver is needed:

~~~java
globalValue.get();
globalValue.set(100L);
~~~

Whether a field is static or instance does not by itself enable extra numeric or bitwise modes. Variable type and read-only status still determine the supported mode groups.

## 7. Array element VarHandle

`MethodHandles.arrayElementVarHandle` creates a handle for elements of an array:

~~~java
VarHandle values = MethodHandles.arrayElementVarHandle(int[].class);

int[] array = {10, 20, 30};
int old = (int) values.getAndAdd(array, 1, 5);
boolean changed = (boolean) values.compareAndSet(array, 1, 25, 40);
~~~

Coordinate types are the array and the index. The element type determines the supported atomic update modes:

- `int[]` and `long[]` support CAS, `getAndSet`, `getAndAdd`, and bitwise updates.
- `double[]` supports `getAndAdd` but does not support bitwise updates.
- `Object[]` supports CAS and `getAndSet` but does not support numeric or bitwise updates.

The index must still stay within array bounds. VarHandle does not bypass null checks, bounds checks, or element type rules.

## 8. Byte array view and ByteBuffer view have specific limitations

View VarHandles read multiple bytes and assemble them into a primitive value according to a byte order. They do not share the same set of access modes as regular array element handles.

**byteArrayViewVarHandle**

`MethodHandles.byteArrayViewVarHandle` creates a view for `short`, `char`, `int`, `long`, `float`, or `double` over a `byte[]`. In current JDKs since JDK 23, this handle supports only plain `GET` and `SET`; other atomic or ordered access modes are not supported.

Do not rely on aligned atomic access for `byte[]` views in new code. Legacy aligned atomic access mode support was removed in JDK 23.

**byteBufferViewVarHandle**

`MethodHandles.byteBufferViewVarHandle` creates a view over a `ByteBuffer`:

- Heap `ByteBuffer` instances are always treated as unaligned for view accesses; only plain `GET` and `SET` are supported.
- Direct `ByteBuffer` instances can support stronger access modes when the byte offset is aligned to the element size.
- For a misaligned direct buffer, only plain `GET` and `SET` are permitted; other modes may throw `IllegalStateException`.
- For an aligned direct buffer, read/write modes are supported for the view type; atomic updates support `int`, `long`, `float`, `double`; numeric and bitwise atomic updates are guaranteed for `int` and `long`.

Consequently, `isAccessModeSupported` for a `ByteBuffer` view only confirms the capability of the handle itself. When invoked on a specific buffer, the buffer type and offset alignment still determine whether the operation is valid.

## 9. Checking before calling an access mode

Use `isAccessModeSupported` to query whether the handle supports a mode:

~~~java
boolean canAdd = handle.isAccessModeSupported(
        VarHandle.AccessMode.GET_AND_ADD
);

if (canAdd) {
    Object previous = handle.getAndAdd(coordinates);
}
~~~

Do not probe modes by calling them and catching exceptions as normal flow control. Check ahead of time and design fallbacks appropriate to the data type.

`accessModeType` reveals the exact signature of a mode:

~~~java
MethodType type = handle.accessModeType(
        VarHandle.AccessMode.COMPARE_AND_SET
);
System.out.println(type);
~~~

The leading parameters of the signature are the coordinate types. The trailing parameters are the values passed for the mode. For example, CAS has the form:

~~~text
(coordinates..., expectedValue, newValue)boolean
~~~

For an `int` instance field handle, the signature may look like:

~~~text
(Counter, int, int)boolean
~~~

This is useful when combining a `VarHandle` with a `MethodHandle` or when dynamic signature validation is needed.

## 10. Exceptions to distinguish

| Exception | Common cause |
|---|---|
| `UnsupportedOperationException` | Access mode is not supported by the handle, e.g., `SET` on a `final` field |
| `WrongMethodTypeException` | Argument types or count do not match `accessModeType` |
| `ClassCastException` | Coordinate or reference value has an incompatible type |
| `NullPointerException` | Coordinate object is null when invalid |
| `IndexOutOfBoundsException` | Index or byte offset is out of bounds |
| `IllegalStateException` | `ByteBuffer` view requested an atomic mode with an unaligned offset |
| `ReadOnlyBufferException` | Writing to a read-only `ByteBuffer` |

Do not confuse an unsupported-mode error with a coordinate error. A handle may support CAS, yet a specific call can still fail due to a read-only buffer, invalid index, or invalid alignment.

## 11. Runnable example on Java 17+

Create the file **VarHandleAccessSupportDemo.java**:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class VarHandleAccessSupportDemo {
    public static class State {
        public int count;
        public Object reference;
        public boolean flags;
        public double total;
        public final int id = 7;
    }

    public static void main(String[] args) throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        Class<State> type = State.class;

        VarHandle count = lookup.findVarHandle(type, "count", int.class);
        VarHandle reference = lookup.findVarHandle(
                type, "reference", Object.class
        );
        VarHandle flags = lookup.findVarHandle(
                type, "flags", boolean.class
        );
        VarHandle total = lookup.findVarHandle(type, "total", double.class);
        VarHandle id = lookup.findVarHandle(type, "id", int.class);

        VarHandle byteArrayView = MethodHandles.byteArrayViewVarHandle(
                int[].class,
                ByteOrder.nativeOrder()
        );
        VarHandle intArray = MethodHandles.arrayElementVarHandle(int[].class);
        VarHandle byteBufferView = MethodHandles.byteBufferViewVarHandle(
                int[].class,
                ByteOrder.nativeOrder()
        );

        System.out.println("int GET_AND_ADD: "
                + count.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_ADD));
        System.out.println("reference GET_AND_ADD: "
                + reference.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_ADD));
        System.out.println("boolean BITWISE_OR: "
                + flags.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_BITWISE_OR));
        System.out.println("double GET_AND_ADD: "
                + total.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_ADD));
        System.out.println("double BITWISE_OR: "
                + total.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_BITWISE_OR));
        System.out.println("final SET: "
                + id.isAccessModeSupported(VarHandle.AccessMode.SET));
        System.out.println("byte[] view CAS: "
                + byteArrayView.isAccessModeSupported(
                        VarHandle.AccessMode.COMPARE_AND_SET));
        System.out.println("int[] element GET_AND_ADD: "
                + intArray.isAccessModeSupported(
                        VarHandle.AccessMode.GET_AND_ADD));
        System.out.println("ByteBuffer view CAS capability: "
                + byteBufferView.isAccessModeSupported(
                        VarHandle.AccessMode.COMPARE_AND_SET));

        State state = new State();
        count.set(state, 10);
        int previous = (int) count.getAndAdd(state, 5);
        boolean exchanged = (boolean) count.compareAndSet(state, 15, 20);

        System.out.println("previous count: " + previous);
        System.out.println("current count: " + count.get(state));
        System.out.println("CAS success: " + exchanged);
        System.out.println("count CAS type: "
                + count.accessModeType(
                        VarHandle.AccessMode.COMPARE_AND_SET));

        try {
            id.set(state, 8);
        } catch (UnsupportedOperationException exception) {
            System.out.println("final write: UnsupportedOperationException");
        }

        ByteBuffer direct = ByteBuffer.allocateDirect(8);
        byteBufferView.set(direct, 0, 4);
        boolean directCas = (boolean) byteBufferView.compareAndSet(
                direct, 0, 4, 9
        );
        System.out.println("direct aligned ByteBuffer CAS: " + directCas);
    }
}
~~~

Compile and run:

~~~bash
javac VarHandleAccessSupportDemo.java
java VarHandleAccessSupportDemo
~~~

Stdout output on JDK 24:

~~~text
int GET_AND_ADD: true
reference GET_AND_ADD: false
boolean BITWISE_OR: true
double GET_AND_ADD: true
double BITWISE_OR: false
final SET: false
byte[] view CAS: false
int[] element GET_AND_ADD: true
ByteBuffer view CAS capability: true
previous count: 10
current count: 20
CAS success: true
count CAS type: (State,int,int)boolean
final write: UnsupportedOperationException
direct aligned ByteBuffer CAS: true
~~~

The example compiles with the Java 9 API via `javac --release 9` and runs on JDK 24. The `byte[]` view result reflects the current rules after aligned atomic access modes were removed. The direct `ByteBuffer` is allocated and accessed at offset 0, which is an aligned position for `int` in the example.

## 12. Common mistakes

**Assuming every VarHandle supports every mode:** each factory and variable type has its own supported set. Check `isAccessModeSupported` and the factory documentation.

**Using `getAndAdd` on references or `boolean`:** numeric atomic updates do not support those types. Choose CAS/`getAndSet` or a suitable data structure.

**Using bitwise updates on `float`/`double`:** these types do not support bitwise atomic updates.

**Writing to a `final` field:** final handles only support read modes. `SET` and atomic updates are unsupported.

**Assuming a `volatile` field is always accessed with volatile semantics:** the invoked access mode determines memory ordering. Plain `get` remains a plain read.

**Confusing `byte[]` views with array element handles:** array element handles can support atomic modes depending on the element type; `byteArrayView` currently supports only plain `GET`/`SET`.

**Ignoring `ByteBuffer` alignment:** a handle may support CAS, yet a heap buffer or a misaligned direct offset still cannot execute that mode.

**Using exceptions to probe modes:** check capability ahead of time; catch exceptions only for actual runtime access failures.

## 13. Mode selection checklist

- Determine the variable type via `varType()`.
- Identify coordinate types and how the variable is located.
- Check whether the variable is `final`/read-only.
- Choose memory ordering: plain, opaque, acquire/release, or volatile.
- Choose atomic updates by type: reference, `boolean`, numeric, or integral.
- Use `isAccessModeSupported` before invoking optional modes.
- Use `accessModeType` when dynamic signature verification is needed.
- Check bounds, read-only buffers, and alignment on every access.
- Do not assume `byte[]` views or heap `ByteBuffer` instances support atomic modes in current JDKs.
- Avoid mixing multiple memory orderings on the same variable without clear Java Memory Model reasoning.

A VarHandle's supported access mode set is governed by the type and characteristics of the memory location it represents. Mutable references support CAS but not addition; numeric primitives support `getAndAdd`; `boolean` and integral types support bitwise updates; `final` fields are read-only; and byte-array and `ByteBuffer` views carry current alignment constraints. Checking capabilities before calling prevents `UnsupportedOperationException` and preserves synchronization contracts.

## References

- [VarHandle — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [MethodHandles — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [JDK 23 Release Notes — Removal of aligned access modes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html)