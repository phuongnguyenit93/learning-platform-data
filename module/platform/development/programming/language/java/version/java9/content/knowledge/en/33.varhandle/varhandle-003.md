# Variable Type, Coordinate Types, and Access Mode Signatures in VarHandle

## 1. The VarHandle type model

`VarHandle` is a strongly typed reference to a variable, or a family of variables identified by coordinates. This API was added in Java 9 and belongs to the `java.lang.invoke` package.

A VarHandle describes two type components:

- **Variable type `T`**: the type of the value being read or written, such as `int`, `long`, or `String`.
- **Coordinate types `CT1, CT2, ...`**: the argument types used to identify exactly which variable is being accessed, such as the receiver of an instance field or an array and element index.

A VarHandle is neither a variable nor a wrapper holding a value. It is a capability for accessing a variable under supported modes. VarHandle instances are immutable; type information can be queried via `varType()` and `coordinateTypes()`.

For example, a VarHandle accessing the `int value` field of a `Counter` object has variable type `int` and coordinate type `Counter`.

## 2. Variable type: the type of the accessed value

The method:

~~~java
Class<?> type = handle.varType();
~~~

returns the class representing the type of the variable referenced by the handle.

Some examples:

| Accessed variable | Variable type |
|---|---|
| `int Counter.value` | `int.class` |
| `String Counter.name` | `String.class` |
| `long[]` element | `long.class` |
| `int` view over a ByteBuffer | `int.class` |

`VarHandle` does not declare a generic type parameter like `VarHandle<T>`. The variable type is held as a `Class<?>` and combined with coordinate types to form the signature for each access mode.

## 3. Coordinate types: identifying which variable is accessed

The coordinate list is retrieved via:

~~~java
List<Class<?>> coordinates = handle.coordinateTypes();
~~~

The returned list is unmodifiable. The number of coordinates depends on the variable kind and the factory that created the VarHandle.

| Variable kind | Coordinate types | Access example |
|---|---|---|
| Instance field of `Counter` | `[Counter]` | `handle.get(counter)` |
| Static field | `[]` | `handle.get()` |
| Element of `int[]` | `[int[], int]` | `handle.get(values, index)` |
| `int` view over a ByteBuffer | `[ByteBuffer, int]` | `handle.get(buffer, byteOffset)` |
| View over a byte array | `[byte[], int]` | `handle.get(bytes, byteOffset)` |

### Instance field

A non-static field requires a receiver to identify the object:

~~~java
VarHandle valueHandle = MethodHandles.lookup()
        .findVarHandle(Counter.class, "value", int.class);

int value = (int) valueHandle.get(counter);
valueHandle.set(counter, 10);
~~~

The coordinate type is `Counter`; the variable type is `int`.

### Static field

A static field does not require a receiver. Therefore, its coordinate list is empty:

~~~java
VarHandle totalHandle = MethodHandles.lookup()
        .findStaticVarHandle(Counter.class, "total", int.class);

int total = (int) totalHandle.get();
totalHandle.set(42);
~~~

### Array element

An array element requires both the array reference and an integer index:

~~~java
VarHandle elementHandle =
        MethodHandles.arrayElementVarHandle(int[].class);

int value = (int) elementHandle.get(values, 2);
elementHandle.set(values, 2, 99);
~~~

The coordinate types are `int[]` and `int`, respectively; the variable type is `int`.

### ByteBuffer view

`byteBufferViewVarHandle` factories create handles for accessing primitive data through a byte region of a `ByteBuffer`. The coordinate types are `ByteBuffer` and an `int` offset; the offset is measured in bytes. The byte order passed to the factory determines the byte ordering when interpreting the data.

~~~java
VarHandle ints = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());

int value = (int) ints.get(buffer, byteOffset);
~~~

Do not confuse the byte offset of a view with the element index of an `int[]`. The specific factory defines how coordinates are interpreted as well as access conditions such as bounds and alignment.

## 4. Access mode type: signature of each operation

A VarHandle supports multiple access modes. Each access mode corresponds to a signature-polymorphic method, such as:

- Reads: `get`, `getVolatile`, `getAcquire`, `getOpaque`.
- Writes: `set`, `setVolatile`, `setRelease`, `setOpaque`.
- Atomic updates: `compareAndSet`, `compareAndExchange`, `getAndSet`.
- Arithmetic updates: `getAndAdd`.
- Bitwise updates: `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor`.

An access mode signature begins with all coordinate types, followed by the operation-specific parameters.

Notation:

- `CT1, ..., CTn`: the coordinates.
- `T`: variable type.
- `expected`: expected value.
- `newValue`: new value.

| Access mode | General signature form | Return value |
|---|---|---|
| `get` | `(CT1, ..., CTn) -> T` | Variable value |
| `set` | `(CT1, ..., CTn, T) -> void` | None |
| `compareAndSet` | `(CT1, ..., CTn, T expected, T newValue) -> boolean` | Whether the update succeeded |
| `compareAndExchange` | `(CT1, ..., CTn, T expected, T newValue) -> T` | Observed witness value |
| `getAndSet` | `(CT1, ..., CTn, T newValue) -> T` | Value before update |
| `getAndAdd` | `(CT1, ..., CTn, T delta) -> T` | Value before addition |
| `getAndBitwiseOr` | `(CT1, ..., CTn, T mask) -> T` | Value before OR |

Example with instance field `int Counter.value`:

~~~text
GET:             (Counter) -> int
SET:             (Counter, int) -> void
COMPARE_AND_SET: (Counter, int, int) -> boolean
GET_AND_ADD:     (Counter, int) -> int
~~~

With static field `int Counter.total`, there are no coordinates:

~~~text
GET:             () -> int
SET:             (int) -> void
COMPARE_AND_SET: (int, int) -> boolean
~~~

With an `int[]` element:

~~~text
GET:             (int[], int) -> int
SET:             (int[], int, int) -> void
COMPARE_AND_SET: (int[], int, int, int) -> boolean
~~~

## 5. What does signature-polymorphic mean?

Access modes such as `get`, `set`, and `compareAndSet` are invoked directly on a VarHandle, yet they do not behave like ordinary Java method overloads.

At the source code level, a call might look like this:

~~~java
int value = (int) handle.get(receiver);
boolean updated = handle.compareAndSet(receiver, 10, 11);
~~~

The compiler records the argument types and return type at the call site. The JVM matches those types against the access mode type of the specific VarHandle being invoked.

For example, if a handle has:

~~~text
coordinateTypes = [Counter]
varType = int
~~~

then `get` has the signature `(Counter) -> int`, and `compareAndSet` has the signature `(Counter, int, int) -> boolean`.

This explains why the same method name `get` can accept a receiver for an instance field, take no coordinates for a static field, or accept an array and an index for an array element.

### Looking up signatures at runtime

You can retrieve the `MethodType` of an access mode:

~~~java
MethodType getType =
        handle.accessModeType(VarHandle.AccessMode.GET);

MethodType casType =
        handle.accessModeType(VarHandle.AccessMode.COMPARE_AND_SET);
~~~

`MethodType` contains the parameter type list and return type. The coordinate types form the prefix of the parameter list; the remaining parameters depend on the access mode.

Example:

~~~java
System.out.println(handle.varType());
System.out.println(handle.coordinateTypes());
System.out.println(handle.accessModeType(VarHandle.AccessMode.GET));
~~~

This is useful when writing generic libraries, testing factories, or diagnosing type errors.

## 6. Type checking and errors when calling access modes

When the call-site type is incompatible with the access mode type, the JVM may throw `WrongMethodTypeException`. When a passed reference type cannot be cast appropriately, `ClassCastException` may occur.

Certain access modes are also not supported for all variable types. Invoking an unsupported mode throws `UnsupportedOperationException`.

Use:

~~~java
boolean supported = handle.isAccessModeSupported(
        VarHandle.AccessMode.GET_AND_ADD);
~~~

to check support before invoking an optional operation.

For example, a VarHandle referencing a `String` field may support `get` and `set`, but not `getAndAdd`. Conversely, a handle for an `int` field can support atomic addition.

For read-only variables such as `final` fields, write and atomic update modes are not supported. `get` is always the baseline supported access mode.

VarHandle creation can also fail if the field does not exist or the code lacks access permission. `MethodHandles.Lookup` checks access permissions at handle creation time; the handle then acts as a capability for accessing the corresponding variable.

## 7. Memory ordering groups

An access mode defines not only the operation, but also the memory ordering:

| Group | Read | Write | Meaning |
|---|---|---|---|
| Plain | `get` | `set` | Normal access, adds no cross-thread ordering |
| Opaque | `getOpaque` | `setOpaque` | Guarantees coherence for the same variable, without establishing broad ordering like acquire/release |
| Acquire / Release | `getAcquire` | `setRelease` | Acquire prevents subsequent accesses from moving before the read; Release prevents prior accesses from moving after the write |
| Volatile | `getVolatile` | `setVolatile` | Total order across volatile accesses under the Java Memory Model |

Atomic update access modes such as compare-and-set and compare-and-exchange also carry their own memory semantics. Choose the mode based on synchronization requirements, not solely by operation name.

### Acquire and release

A producer can write data and then publish state with a release write; a consumer reads the state with an acquire read before reading the associated data:

~~~java
data = newData;
stateHandle.setRelease(this, READY);

// Consumer:
if ((int) stateHandle.getAcquire(this) == READY) {
    use(data);
}
~~~

Acquire/release establishes the proper ordering relationship when used correctly within the same synchronization protocol. It does not replace designing clear ownership and shared state boundaries.

### Access mode overrides declaration semantics

Memory semantics are chosen by the access mode. If a field is declared `volatile`, yet a VarHandle accesses it using `get` or `set`, that operation uses the plain semantics of the invoked access mode.

Therefore, avoid arbitrarily mixing plain, opaque, acquire/release, and volatile on the same variable. If multiple modes must be coordinated, explicitly establish the happens-before relationships and verify that the protocol is safe under the Java Memory Model.

## 8. Runnable Java example: variable type, coordinates, and signatures

The program below creates VarHandles for an instance field, a static field, an array element, and a ByteBuffer view. It prints the variable type, coordinate types, and `MethodType` of GET/SET/CAS, then executes several access modes.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.VarHandle;
import java.lang.invoke.WrongMethodTypeException;
import java.nio.ByteOrder;
import java.util.stream.Collectors;

public class VarHandleCoordinatesDemo {
    private static final class Counter {
        int value;
        static int total;
        String text;
    }

    private static void describe(String label, VarHandle handle) {
        String coordinates = handle.coordinateTypes().stream()
                .map(Class::getSimpleName)
                .collect(Collectors.joining(", ", "[", "]"));
        System.out.println(label + " variable type = "
                + handle.varType().getSimpleName());
        System.out.println(label + " coordinate types = " + coordinates);
        System.out.println(label + " GET signature = "
                + signature(handle.accessModeType(VarHandle.AccessMode.GET)));
        System.out.println(label + " SET signature = "
                + signature(handle.accessModeType(VarHandle.AccessMode.SET)));
        System.out.println(label + " CAS signature = "
                + signature(handle.accessModeType(
                        VarHandle.AccessMode.COMPARE_AND_SET)));
    }

    private static String signature(MethodType type) {
        String parameters = type.parameterList().stream()
                .map(Class::getSimpleName)
                .collect(Collectors.joining(", "));
        return "(" + parameters + ") -> " + type.returnType().getSimpleName();
    }

    public static void main(String[] args) throws Exception {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        VarHandle field = lookup.findVarHandle(
                Counter.class, "value", int.class);
        VarHandle staticField = lookup.findStaticVarHandle(
                Counter.class, "total", int.class);
        VarHandle array = MethodHandles.arrayElementVarHandle(int[].class);
        VarHandle byteBufferView = MethodHandles.byteBufferViewVarHandle(
                int[].class, ByteOrder.nativeOrder());

        describe("instance field", field);
        describe("static field", staticField);
        describe("array element", array);
        describe("ByteBuffer view", byteBufferView);

        Counter counter = new Counter();
        field.set(counter, 10);
        System.out.println("plain get = " + (int) field.get(counter));
        System.out.println("compareAndSet = "
                + field.compareAndSet(counter, 10, 11));
        System.out.println("getAndAdd previous = "
                + (int) field.getAndAdd(counter, 4));
        System.out.println("compareAndExchange witness = "
                + (int) field.compareAndExchange(counter, 15, 20));
        System.out.println("final field value = " + (int) field.get(counter));
        System.out.println("GET_AND_ADD supported = "
                + field.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD));

        field.setRelease(counter, 30);
        System.out.println("getAcquire after setRelease = "
                + (int) field.getAcquire(counter));

        staticField.set(42);
        System.out.println("static field value = " + (int) staticField.get());

        int[] values = new int[3];
        array.set(values, 1, 7);
        System.out.println("array getAndAdd previous = "
                + (int) array.getAndAdd(values, 1, 5));
        System.out.println("array element value = " + (int) array.get(values, 1));

        VarHandle textField = lookup.findVarHandle(
                Counter.class, "text", String.class);
        System.out.println("String GET_AND_ADD supported = "
                + textField.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD));
        try {
            textField.getAndAdd(counter, "suffix");
        } catch (UnsupportedOperationException ex) {
            System.out.println("unsupported GET_AND_ADD = UnsupportedOperationException");
        }
        try {
            String wrongType = (String) field.get(counter);
            System.out.println("unexpected value = " + wrongType);
        } catch (WrongMethodTypeException ex) {
            System.out.println("wrong call-site type = WrongMethodTypeException");
        }
    }
}
~~~

Save the source code in `VarHandleCoordinatesDemo.java`, compile, and run with Java 9 or later:

~~~bash
javac --release 9 -Xlint:all VarHandleCoordinatesDemo.java
java VarHandleCoordinatesDemo
~~~

Output:

~~~text
instance field variable type = int
instance field coordinate types = [Counter]
instance field GET signature = (Counter) -> int
instance field SET signature = (Counter, int) -> void
instance field CAS signature = (Counter, int, int) -> boolean
static field variable type = int
static field coordinate types = []
static field GET signature = () -> int
static field SET signature = (int) -> void
static field CAS signature = (int, int) -> boolean
array element variable type = int
array element coordinate types = [int[], int]
array element GET signature = (int[], int) -> int
array element SET signature = (int[], int, int) -> void
array element CAS signature = (int[], int, int, int) -> boolean
ByteBuffer view variable type = int
ByteBuffer view coordinate types = [ByteBuffer, int]
ByteBuffer view GET signature = (ByteBuffer, int) -> int
ByteBuffer view SET signature = (ByteBuffer, int, int) -> void
ByteBuffer view CAS signature = (ByteBuffer, int, int, int) -> boolean
plain get = 10
compareAndSet = true
getAndAdd previous = 11
compareAndExchange witness = 15
final field value = 20
GET_AND_ADD supported = true
getAcquire after setRelease = 30
static field value = 42
array getAndAdd previous = 7
array element value = 12
String GET_AND_ADD supported = false
unsupported GET_AND_ADD = UnsupportedOperationException
wrong call-site type = WrongMethodTypeException
~~~

The program was tested with both `javac --release 9 -Xlint:all` and `javac --release 17 -Xlint:all`; stdout matches the output above. `compareAndExchange` returns the witness value `15`, while `getAndAdd` returns the value before addition.

## 9. Common mistakes

- **Confusing variable type with coordinate type:** `int` is the type of the accessed value; `Counter` is the receiver type used to locate the instance field.
- **Passing a receiver for a static field:** static fields have no coordinates; the GET signature is `() -> T`.
- **Forgetting the array index:** array elements require both the array and the index; the GET signature is `(arrayType, int) -> T`.
- **Confusing byte offset with array index:** ByteBuffer views use offsets in bytes, not element indices of a primitive array.
- **Treating access modes as normal overloads:** signature-polymorphic calls are checked against the call-site descriptor and `accessModeType`.
- **Failing to check access mode support:** the variable type or read-only nature may prevent an operation from being supported; check with `isAccessModeSupported`.
- **Confusing `compareAndSet` and `compareAndExchange`:** CAS returns a `boolean`; compare-and-exchange returns the witness value.
- **Using `getAndAdd` with unsupported types:** arithmetic updates work only with types/factories that support the corresponding mode.
- **Confusing `equals` with CAS comparison for references:** atomic comparisons on references use identity semantics, not `equals`.
- **Mixing memory orderings arbitrarily:** the access mode dictates the operation's semantics; do not assume a `volatile` field declaration makes every mode volatile.

## 10. Checklist when creating and using a VarHandle

1. What is the variable's variable type?
2. Is the variable an instance field, static field, array element, or buffer view?
3. Which arguments does the `coordinateTypes` list require, and in what order?
4. What is the `MethodType` signature of the access mode being called?
5. Are the argument types and return type at the call site compatible with `accessModeType`?
6. Is that mode supported for the variable type and read-only characteristics?
7. Does the operation require plain, opaque, acquire/release, volatile, or atomic update semantics?
8. Are the `MethodHandles.Lookup` access permissions valid when creating the handle?
9. If using a CAS loop or weak CAS, does the code handle failures and retries properly?

## 11. References

- [VarHandle — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/VarHandle.html)
- [MethodHandles — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.html)
- [MethodHandles.Lookup — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/MethodHandles.Lookup.html)
- [VarHandle — Current Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html)