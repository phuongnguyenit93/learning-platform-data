# Type Errors, Coordinate Errors, and Unsupported Modes with `VarHandle`

`VarHandle` is a strongly typed reference to a variable or a family of variables identifiable by coordinates. This API was introduced in Java 9 and supports reads, writes, volatile accesses, acquire/release, compare-and-set, and atomic update operations.

Because `VarHandle` access methods are *signature-polymorphic*, the compiler does not fully check the access signature like a normal method call. The variable type, coordinate types, argument count, and return type are matched against the access mode type at runtime. Therefore, errors can surface at runtime as `WrongMethodTypeException`, `ClassCastException`, coordinate errors, or `UnsupportedOperationException`.

This guide distinguishes those error categories, shows how to inspect a VarHandle's metadata before calling it, and verifies the behavior with a Java 17 program.

## 1. Three type concepts to distinguish

Every VarHandle describes at least two type groups:

- **Variable type:** the type of the value that the VarHandle reads or writes.
- **Coordinate types:** the argument types used to identify exactly which variable is accessed.

When calling an access mode, the coordinate arguments come first; the value arguments for the operation follow. For example, `compareAndSet` takes the coordinates, the expected value, and the new value.

| VarHandle kind | Variable type | Coordinate types |
| --- | --- | --- |
| Instance field `Box.count` of type `int` | `int` | `(Box)` |
| Static field of type `long` | `long` | `()` |
| Element of `String[]` | `String` | `(String[], int)` |
| `int` element viewed over a `ByteBuffer` | `int` | `(ByteBuffer, int)`; the trailing integer is a byte offset |

Example creating VarHandles for an instance field and an array:

```java
VarHandle field = MethodHandles.lookup()
    .findVarHandle(Box.class, "count", int.class);

VarHandle array = MethodHandles.arrayElementVarHandle(String[].class);
```

An instance field requires the object containing the field as a coordinate. A static field requires no receiver. An array element requires the array reference and an `int` index.

## 2. Inspecting the signature before calling an access mode

Three useful methods for inspecting metadata:

```java
Class<?> variableType = handle.varType();
List<Class<?>> coordinates = handle.coordinateTypes();
MethodType signature = handle.accessModeType(VarHandle.AccessMode.GET);
```

- `varType()` returns the type of the accessed variable.
- `coordinateTypes()` returns an unmodifiable list of coordinate types in exact order.
- `accessModeType(mode)` returns the `MethodType` of a specific access mode. Coordinate types occupy the front of the parameter list, followed by the operation's value parameters; the return type is also included in the `MethodType`.

For a `String[]` element VarHandle, the signature of `GET` is equivalent to `(String[], int)String`. `COMPARE_AND_SET` has a signature equivalent to `(String[], int, String, String)boolean`.

Inspecting metadata prior to invocation is especially useful when a VarHandle is passed through generic APIs, reflection, configuration, or frameworks where argument types are not obvious at the call site.

## 3. Type errors: `WrongMethodTypeException`

`WrongMethodTypeException` occurs when the call-site invocation type cannot match the VarHandle's access mode type. Checking occurs at runtime because access mode methods are signature-polymorphic.

Common causes:

- Passing a `String` value to a VarHandle accessing an `int` variable.
- Passing a `long` index to a coordinate expecting `int`.
- Missing or extra coordinate arguments.
- Using a return type incompatible with the type required by the access mode.
- Using a call site with a descriptor that cannot be converted to the access mode type.

Example:

```java
VarHandle count = MethodHandles.lookup()
    .findVarHandle(Box.class, "count", int.class);
Box box = new Box();

count.set(box, "not-an-int");
```

The call does not have a type compatible with the `SET` access mode of an `int` field, so the runtime throws `WrongMethodTypeException`.

VarHandle uses *invoke behavior* by default: the JVM applies type conversions permitted by the `MethodHandle` mechanism, such as boxing, unboxing, primitive widening, and reference casts. Unsupported conversions still throw `WrongMethodTypeException`. Do not assume all numeric types or all reference types can be converted automatically.

### How does `WrongMethodTypeException` differ from `ClassCastException`?

These two errors are easy to confuse:

- **WrongMethodTypeException:** the call descriptor/signature cannot be adapted to the access mode type, such as passing `String` instead of `int` or omitting a coordinate.
- **ClassCastException:** the call can be adapted via a reference cast, yet the actual runtime object does not belong to the required coordinate type.

For example, a field requires a `Box` receiver. If an `Object` whose actual runtime type is not `Box` is passed, casting the receiver at runtime can throw `ClassCastException`.

## 4. Coordinate errors

Coordinates identify the exact variable the VarHandle will access. The count and types of coordinates must match the VarHandle's metadata.

### Wrong coordinate count or types

For a `String[]` VarHandle, the coordinates are `(String[], int)`. Calling `get(array)` without an index, or `get(array, 1L)` passing `long` instead of `int`, causes `WrongMethodTypeException` due to a signature mismatch.

```java
VarHandle elements = MethodHandles.arrayElementVarHandle(String[].class);
String[] names = {"Ada", "Lin"};

elements.get(names);       // Missing int coordinate
elements.get(names, 1L);   // long coordinate instead of int
```

### Wrong receiver type at runtime

For an instance field with coordinate type `Box`, passing an actual object that is not a `Box` can throw `ClassCastException` when the runtime performs the reference cast.

```java
VarHandle count = MethodHandles.lookup()
    .findVarHandle(Box.class, "count", int.class);

int value = (int) count.get(new Object());
```

### Null coordinate

If a reference coordinate is not allowed to be null, the operation may throw `NullPointerException`. With an array element VarHandle, a null array reference throws `NullPointerException`.

### Out-of-bounds index

With an array element VarHandle, a negative index or an index greater than or equal to the array length throws `ArrayIndexOutOfBoundsException`.

```java
String[] names = {"Ada", "Lin"};
elements.get(names, 2);
```

Index `2` is invalid because the array only has positions `0` and `1`.

### Do not confuse element index with byte offset

A VarHandle created by `MethodHandles.byteBufferViewVarHandle(int[].class, order)` accesses an `int` view inside a `ByteBuffer`, yet its `int` coordinate is a **byte offset**, not an `int` element index.

For `int`, the offset must leave enough room for four bytes within buffer bounds. A negative offset or one exceeding `limit - 4` throws `IndexOutOfBoundsException`. This is an important distinction from an array element VarHandle, where the `int` coordinate is an element index.

## 5. Unsupported access modes: `UnsupportedOperationException`

Not every VarHandle supports every access mode. Supported modes can depend on the variable type, how the VarHandle was created, and whether the variable is writable.

Examples of mode groups:

| Group | Some access modes |
| --- | --- |
| Read | `GET`, `GET_VOLATILE`, `GET_ACQUIRE`, `GET_OPAQUE` |
| Write | `SET`, `SET_VOLATILE`, `SET_RELEASE`, `SET_OPAQUE` |
| Atomic update | `COMPARE_AND_SET`, `COMPARE_AND_EXCHANGE`, `GET_AND_SET` |
| Atomic arithmetic update | `GET_AND_ADD` and acquire/release variants |
| Atomic bitwise update | `GET_AND_BITWISE_OR`, `GET_AND_BITWISE_AND`, `GET_AND_BITWISE_XOR` and variants |

If a mode is unsupported, invoking the corresponding method throws `UnsupportedOperationException`. `GET` is supported for every VarHandle.

### `final` fields are read-only variables

A VarHandle referencing a `final` field is read-only. Write, atomic update, arithmetic update, and bitwise update modes are unsupported.

```java
VarHandle fixed = MethodHandles.lookup()
    .findVarHandle(Box.class, "fixed", int.class);

boolean canWrite = fixed.isAccessModeSupported(VarHandle.AccessMode.SET);
```

`canWrite` is `false`. Calling `fixed.set(box, 10)` throws `UnsupportedOperationException`.

### Modes depend on variable type

A VarHandle for `String[]` does not support numeric atomic update modes like `GET_AND_ADD`, because the element type is not a numeric type supported for that operation group. Calling `getAndAdd` on this VarHandle throws `UnsupportedOperationException`.

This differs from passing wrong argument types: a call can have the right signature yet the mode is still unsupported for the kind of variable referenced by the VarHandle.

## 6. Checking modes before calling

Use `isAccessModeSupported(mode)` to check support:

```java
VarHandle.AccessMode mode = VarHandle.AccessMode.GET_AND_ADD;

if (!handle.isAccessModeSupported(mode)) {
    throw new UnsupportedOperationException(
        "Access mode is not supported: " + mode);
}
```

This check prevents invoking a mode that is definitely unsupported. However, a `true` result does not guarantee every access will succeed: coordinates can still be null, wrongly typed, or out of bounds; a buffer may be read-only; or an atomic operation may fail alignment requirements.

For generic APIs, verify all three layers of information:

1. **Argument types and count:** inspect `coordinateTypes()` and `accessModeType(mode)`.
2. **Mode support:** inspect `isAccessModeSupported(mode)`.
3. **Runtime coordinate values:** verify receiver, nullness, indices, bounds, and alignment according to the VarHandle kind.

## 7. Errors specific to ByteBuffer view VarHandles

A `ByteBuffer` view VarHandle accesses bytes in a buffer as if they were elements of another primitive type, such as `int` or `long`. Beyond coordinate and mode errors, there are specific conditions:

- **Out of bounds:** the offset must have enough room for the entire value. For `int`, four bytes are needed from that offset up to `limit`.
- **Misalignment:** access modes other than `GET` and `SET` require the offset to be aligned to the data type's size to guarantee atomicity. Atomic access at an unaligned offset throws `IllegalStateException`.
- **Read-only buffer:** write access modes on a read-only `ByteBuffer` throw `ReadOnlyBufferException`.
- **Byte order:** `byteBufferViewVarHandle` uses the byte order passed to the factory; this byte order governs how bytes are assembled into values and overrides the buffer's current byte order for that view.

Example with an `int` view:

```java
VarHandle ints = MethodHandles.byteBufferViewVarHandle(
    int[].class, ByteOrder.nativeOrder());
ByteBuffer buffer = ByteBuffer.allocate(8);

ints.set(buffer, 0, 10);       // Offset 0, aligned for int
ints.getAndAdd(buffer, 1, 1);  // Offset 1 is unaligned
```

In the example above, `getAndAdd` at offset `1` throws `IllegalStateException`. If the buffer is read-only, `set` throws `ReadOnlyBufferException`.

## 8. Comparison table of common errors

| Situation | Common exception | How to handle |
| --- | --- | --- |
| Passed value cannot adapt to variable type | `WrongMethodTypeException` | Check `varType()` and `accessModeType(mode)`. |
| Missing/extra coordinate or incompatible coordinate type | `WrongMethodTypeException` | Check count and order of `coordinateTypes()`. |
| Receiver is an object of wrong runtime type | `ClassCastException` | Pass an instance of the class declaring the field. |
| Array reference is null | `NullPointerException` | Check the reference before accessing. |
| Array index out of range | `ArrayIndexOutOfBoundsException` | Verify `0 <= index < array.length`. |
| Mode not supported by VarHandle | `UnsupportedOperationException` | Check `isAccessModeSupported(mode)`. |
| Atomic access on unaligned `ByteBuffer` view | `IllegalStateException` | Compute alignment according to data type size. |
| Writing to a read-only `ByteBuffer` | `ReadOnlyBufferException` | Use a writable buffer or perform reads only. |

These exceptions stem from distinct conditions. Do not catch all of them with `RuntimeException` and ignore them, as doing so can hide programming bugs or silently corrupt data.

## 9. Complete program checking types, coordinates, and modes

The following program tests an `int` field, a `String` array element, a `final` field, and an `int` `ByteBuffer` view. Each case confirms the expected exception or outcome.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.lang.invoke.WrongMethodTypeException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.ReadOnlyBufferException;

public class Main {
    static final class Box {
        int count = 1;
        final int fixed = 9;
    }

    public static void main(String[] args) throws Exception {
        VarHandle count = MethodHandles.lookup()
            .findVarHandle(Box.class, "count", int.class);
        Box box = new Box();

        System.out.println("field variable type: "
            + count.varType().getTypeName());
        System.out.println("field coordinate types: "
            + count.coordinateTypes());

        count.set(box, 2);
        check((int) count.get(box) == 2, "valid field access");
        System.out.println("valid field access: 2");

        try {
            count.set(box, "wrong");
            throw new AssertionError("wrong value type was accepted");
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong field value type: WrongMethodTypeException");
        }

        try {
            int ignored = (int) count.get(new Object());
            throw new AssertionError("wrong receiver was accepted: " + ignored);
        } catch (ClassCastException expected) {
            System.out.println("wrong receiver object: ClassCastException");
        }

        VarHandle elements =
            MethodHandles.arrayElementVarHandle(String[].class);
        String[] names = {"Ada", "Lin"};
        System.out.println("array coordinate types: "
            + elements.coordinateTypes());
        System.out.println("array GET type: "
            + elements.accessModeType(VarHandle.AccessMode.GET));
        check("Lin".equals((String) elements.get(names, 1)),
            "valid array coordinate");
        System.out.println("valid array access: Lin");

        try {
            elements.get(names);
            throw new AssertionError("missing coordinate was accepted");
        } catch (WrongMethodTypeException expected) {
            System.out.println("missing array index: WrongMethodTypeException");
        }

        try {
            elements.get(names, 1L);
            throw new AssertionError("long index was accepted");
        } catch (WrongMethodTypeException expected) {
            System.out.println("long array index: WrongMethodTypeException");
        }

        try {
            String ignored = (String) elements.get(names, 2);
            throw new AssertionError("out-of-range index was accepted: " + ignored);
        } catch (ArrayIndexOutOfBoundsException expected) {
            System.out.println("out-of-range array index: ArrayIndexOutOfBoundsException");
        }

        try {
            String ignored = (String) elements.get(null, 0);
            throw new AssertionError("null array was accepted: " + ignored);
        } catch (NullPointerException expected) {
            System.out.println("null array coordinate: NullPointerException");
        }

        VarHandle.AccessMode add = VarHandle.AccessMode.GET_AND_ADD;
        System.out.println("String[] supports GET_AND_ADD: "
            + elements.isAccessModeSupported(add));
        try {
            elements.getAndAdd(names, 0, "x");
            throw new AssertionError("unsupported numeric update was accepted");
        } catch (UnsupportedOperationException expected) {
            System.out.println("GET_AND_ADD on String[]: UnsupportedOperationException");
        }

        VarHandle fixed = MethodHandles.lookup()
            .findVarHandle(Box.class, "fixed", int.class);
        System.out.println("final field supports SET: "
            + fixed.isAccessModeSupported(VarHandle.AccessMode.SET));
        try {
            fixed.set(box, 10);
            throw new AssertionError("write to final field was accepted");
        } catch (UnsupportedOperationException expected) {
            System.out.println("write to final field: UnsupportedOperationException");
        }

        VarHandle ints = MethodHandles.byteBufferViewVarHandle(
            int[].class, ByteOrder.nativeOrder());
        ByteBuffer buffer = ByteBuffer.allocate(8);
        ints.set(buffer, 0, 10);
        System.out.println("ByteBuffer view value: "
            + (int) ints.get(buffer, 0));

        try {
            ints.getAndAdd(buffer, 1, 1);
            throw new AssertionError("misaligned atomic access was accepted");
        } catch (IllegalStateException expected) {
            System.out.println("misaligned atomic access: IllegalStateException");
        }

        try {
            ints.set(buffer.asReadOnlyBuffer(), 0, 20);
            throw new AssertionError("read-only buffer accepted a write");
        } catch (ReadOnlyBufferException expected) {
            System.out.println("write to read-only buffer: ReadOnlyBufferException");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout on JDK 17:

```text
field variable type: int
field coordinate types: [class Main$Box]
valid field access: 2
wrong field value type: WrongMethodTypeException
wrong receiver object: ClassCastException
array coordinate types: [class [Ljava.lang.String;, int]
array GET type: (String[],int)String
valid array access: Lin
missing array index: WrongMethodTypeException
long array index: WrongMethodTypeException
out-of-range array index: ArrayIndexOutOfBoundsException
null array coordinate: NullPointerException
String[] supports GET_AND_ADD: false
GET_AND_ADD on String[]: UnsupportedOperationException
final field supports SET: false
write to final field: UnsupportedOperationException
ByteBuffer view value: 10
misaligned atomic access: IllegalStateException
write to read-only buffer: ReadOnlyBufferException
```

The example uses current VarHandle APIs with no external library dependencies. It intentionally triggers each error to illustrate the cause and confirm the exception type; in real applications, check preconditions before executing operations.

## 10. Systematic diagnostic workflow

When an access mode throws an exception, inspect in this order:

1. **Confirm which variable the VarHandle points to:** check `varType()` and how the VarHandle was created.
2. **Read coordinate types:** verify the exact count, order, and types of receiver/index/offset.
3. **Read access mode type:** use `accessModeType(mode)` to check both value parameters and return type.
4. **Check type conversions:** verify allowed primitive/reference conversions; do not rely solely on the compiler allowing the call to compile.
5. **Check runtime coordinates:** receiver has the right class and is non-null; array index or byte offset is within bounds.
6. **Check mode support:** call `isAccessModeSupported(mode)` before type-dependent or read-only-sensitive modes.
7. **Check specific preconditions:** is the `ByteBuffer` read-only, is the offset aligned, does the buffer have enough remaining capacity?
8. **Preserve meaningful exceptions:** distinguish input errors, programming errors, and environmental errors; translate exceptions only when the API contract requires it.

In a generic utility class using VarHandles, you can log `varType`, `coordinateTypes`, mode, and `accessModeType` at initialization. This helps detect misconfigurations early rather than waiting for a live request to trigger the failure.

## 11. Common mistakes

1. **Thinking the compiler fully type-checks access modes.** Signature-polymorphic methods are checked against the access mode type at runtime.
2. **Confusing variable type with coordinate type.** The variable type is the value read/written; coordinates locate the variable.
3. **Assuming every type error is `ClassCastException`.** Unadaptable descriptors cause `WrongMethodTypeException`; failed runtime reference casts can cause `ClassCastException`.
4. **Omitting the instance field coordinate.** Instance fields require a receiver; static fields have no receiver coordinate.
5. **Using `long` as an array index.** Array element VarHandles require an `int` coordinate; narrowing conversions are not applied automatically.
6. **Not checking array bounds.** Having the right coordinate type does not guarantee a valid index.
7. **Calling an unsupported mode and ignoring `UnsupportedOperationException`.** Check `isAccessModeSupported` and pick operations suitable for the variable type.
8. **Writing to a `final` field.** VarHandles for read-only variables do not support write or update modes.
9. **Calling `GET_AND_ADD` on an unsupported non-numeric type.** Numeric atomic updates apply only to types supported by the respective factory.
10. **Confusing `ByteBuffer` view byte offset with element index.** Offsets are measured in bytes and need enough space for the data type.
11. **Performing atomic accesses at unaligned offsets.** With byte-array/`ByteBuffer` view VarHandles, modes other than `GET` and `SET` may throw `IllegalStateException` when misaligned.
12. **Ignoring read-only buffers.** Writing to a read-only `ByteBuffer` throws `ReadOnlyBufferException`.
13. **Catching every `RuntimeException` and continuing.** This can mask type errors, data bugs, or violations of atomicity conditions.

## 12. Key takeaways

1. A `VarHandle` has its own `varType`, `coordinateTypes`, and per-operation access mode type.
2. `WrongMethodTypeException` reports that the call signature cannot match the access mode type.
3. `ClassCastException` can occur when a reference coordinate holds an object of the wrong runtime type.
4. Missing/extra or mistyped coordinates can throw `WrongMethodTypeException`; null and out-of-bounds indices have their own exceptions.
5. `isAccessModeSupported(mode)` reports whether a mode is supported; unsupported modes throw `UnsupportedOperationException`.
6. `final` fields are read-only; write and update modes are unsupported.
7. `ByteBuffer` views use byte offsets; misaligned atomic access throws `IllegalStateException`, while writing to a read-only buffer throws `ReadOnlyBufferException`.
8. Check metadata, coordinates, bounds, and modes before calling access modes in generic APIs.