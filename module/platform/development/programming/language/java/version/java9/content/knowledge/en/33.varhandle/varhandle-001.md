# Typed Access to Fields and Array Elements with VarHandle

Java 9 introduces `java.lang.invoke.VarHandle` to access a variable with a type known at handle creation time. A VarHandle can represent an instance field, a static field, or an array element. Through the same handle object, a program can read, write, apply memory ordering, or perform atomic update operations such as compare-and-set.

VarHandle is designed for variable access operations with type checking and explicit memory semantics. It provides a lower-level API than utility classes like `AtomicInteger`, while avoiding reliance on internal mechanisms such as `sun.misc.Unsafe`.

## 1. What is VarHandle?

`VarHandle` is a typed reference to a variable. The accessed variable can be:

- A non-static field of an object.
- A static field of a class.
- An element in an array.
- Certain forms of variables supported by other platform APIs.

A handle is not a copy of a value. It represents the storage location and allows direct operations on that variable.

Example:

~~~java
VarHandle valueHandle =
    MethodHandles.lookup().findVarHandle(
        Counter.class, "value", int.class
    );
~~~

The handle above represents the `value` field of type `int` on a `Counter` object. The same handle can be used with multiple instances of that class; each access passes the target instance as a coordinate.

VarHandle is immutable and thread-safe, so it can be stored in a `static final` field and shared across multiple threads. The thread safety of the handle itself does not automatically make all accessed data thread-safe; the application must still choose appropriate access modes and synchronization design.

## 2. Creating a VarHandle with MethodHandles.Lookup

A VarHandle is typically created via `MethodHandles.Lookup`. The Lookup checks access permissions at handle creation time according to the calling class and Java's access rules.

### Instance field: findVarHandle

~~~java
VarHandle field = MethodHandles.lookup().findVarHandle(
    Counter.class,
    "value",
    int.class
);
~~~

The parameters are:

1. The class declaring the field.
2. The field name.
3. The exact type of the field as a `Class`.

A handle for an instance field requires a receiver coordinate upon access. For example, if the field belongs to `Counter`, the call takes the form `field.get(counter)` or `field.set(counter, 10)`.

If the field name does not exist or the declared type does not match, handle creation fails with `NoSuchFieldException`. If the Lookup lacks access permissions, an `IllegalAccessException` may be thrown.

### Static field: findStaticVarHandle

~~~java
VarHandle total = MethodHandles.lookup().findStaticVarHandle(
    Counter.class,
    "total",
    int.class
);
~~~

Static fields do not require a receiver. Therefore, the access modes of this handle take no object coordinate:

~~~java
total.set(10);
int current = (int) total.get();
~~~

### Accessing private fields

If the calling class does not have direct access to a private field, Java 9 provides `MethodHandles.privateLookupIn`:

~~~java
MethodHandles.Lookup privateLookup =
    MethodHandles.privateLookupIn(
        Account.class,
        MethodHandles.lookup()
    );

VarHandle balance = privateLookup.findVarHandle(
    Account.class,
    "balance",
    long.class
);
~~~

`privateLookupIn` creates a Lookup with private access to the target class if module access conditions are met. The caller's module must read the target module, and the package containing the target class must be open to the caller's module. If the package is not open, the operation may fail with `IllegalAccessException`.

In modular applications, you can declare `opens` for the package requiring access or design a public API to avoid opening private access more broadly than necessary. `privateLookupIn` should not be viewed as a way to bypass all module boundaries.

## 3. Accessing array elements

Use `MethodHandles.arrayElementVarHandle(arrayClass)` to create a handle for elements of an array:

~~~java
VarHandle element =
    MethodHandles.arrayElementVarHandle(int[].class);
~~~

For `int[]`, the handle takes two coordinates:

1. The array to access.
2. The index of the element.

~~~java
int[] values = {10, 20, 30};

element.set(values, 1, 99);
int second = (int) element.get(values, 1);

System.out.println(second); // 99
~~~

This approach also applies to reference arrays:

~~~java
VarHandle names =
    MethodHandles.arrayElementVarHandle(String[].class);

String[] data = {"Java", "Flow"};
names.set(data, 0, "VarHandle");
String first = (String) names.get(data, 0);
~~~

The component type of the array is the variable type accessed by the handle. The array must be non-null and the index must be within valid bounds. An invalid index causes an array access error; passing a class that is not an array class causes `arrayElementVarHandle` to throw `IllegalArgumentException`.

An array VarHandle does not resize the array or create a new array. It only accesses an existing element.

## 4. Variable type and access coordinates

Two methods help inspect the structure of a handle:

~~~java
Class<?> variableType = handle.varType();
List<Class<?>> coordinates = handle.coordinateTypes();
~~~

- `varType()` returns the type of the accessed variable.
- `coordinateTypes()` returns the coordinate types that must be passed to an access mode.

Common coordinate counts:

| Handle kind | Coordinates |
|---|---|
| Instance field | Receiver object |
| Static field | None |
| Array element | Array and `int` index |

For example, a handle to the `int value` field of `Counter` has a variable type of `int` and one coordinate `Counter`. A handle to `int[]` has a variable type of `int` and two coordinates: `int[]` and `int`.

You can inspect the invocation type of an access mode using:

~~~java
MethodType getType =
    handle.accessModeType(VarHandle.AccessMode.GET);
~~~

This information is useful when building generic libraries, validating handles at initialization time, or converting an access mode into a `MethodHandle`.

## 5. Read and write access modes

VarHandle provides multiple access modes. Choose a mode based on the required memory semantics, not just the method name.

| Access mode | Method | Semantics |
|---|---|---|
| Plain read | `get` | Normal read |
| Plain write | `set` | Normal write |
| Opaque read | `getOpaque` | Guarantees access order consistency on the same variable |
| Opaque write | `setOpaque` | Write with opaque semantics |
| Acquire read | `getAcquire` | Read with acquire ordering |
| Release write | `setRelease` | Write with release ordering |
| Volatile read | `getVolatile` | Volatile read semantics |
| Volatile write | `setVolatile` | Volatile write semantics |

### Plain

~~~java
handle.set(receiver, 10);
int value = (int) handle.get(receiver);
~~~

Plain mode corresponds to normal variable access, adding no strong memory ordering such as volatile or acquire/release. Use it when the application already has another synchronization mechanism or does not need cross-thread ordering.

### Opaque

~~~java
handle.setOpaque(receiver, 10);
int value = (int) handle.getOpaque(receiver);
~~~

Opaque guarantees access order consistency for the same variable, but does not provide cross-variable ordering like acquire/release. This is a weaker ordering level than volatile.

### Acquire and release

~~~java
handle.setRelease(receiver, 10);
int value = (int) handle.getAcquire(receiver);
~~~

Release ensures that memory operations prior to the write are published in the proper order; acquire ensures that operations following the read are not reordered before that read. When an acquire read observes a value written by a corresponding release write, data written before the release becomes visible after the acquire.

A data publication example:

~~~java
final class Message {
    int payload;
    int ready;
}

VarHandle READY = MethodHandles.lookup().findVarHandle(
    Message.class, "ready", int.class
);

// Producer thread
message.payload = 42;
READY.setRelease(message, 1);

// Consumer thread
if ((int) READY.getAcquire(message) == 1) {
    System.out.println(message.payload); // sees 42
}
~~~

This snippet illustrates the release/acquire relationship; both threads must share the same `Message` object and the consumer must only read `payload` after the acquire read observes the published state.

### Volatile

~~~java
handle.setVolatile(receiver, 10);
int value = (int) handle.getVolatile(receiver);
~~~

Volatile read/write has semantics corresponding to `volatile` read/write operations in the Java Memory Model. This is the right choice when stronger cross-thread ordering and visibility than plain or opaque are needed.

These modes do not require the field to be declared with the `volatile` keyword. VarHandle determines the semantics of each individual access. However, all threads accessing the same variable must coordinate using a consistent strategy; mixing plain and volatile arbitrarily can make logic hard to reason about.

## 6. Atomic updates: compare-and-set and get-and-add

Beyond reading and writing, VarHandle provides atomic read-modify-write operations.

### compareAndSet

~~~java
boolean changed = handle.compareAndSet(
    receiver,
    expectedValue,
    newValue
);
~~~

The operation compares the current value with `expectedValue` and writes `newValue` only if the current value matches. The entire check and update is a single atomic operation:

- Returns `true` if the update succeeds.
- Returns `false` if the current value is no longer equal to `expectedValue`.

Example:

~~~java
int value = (int) handle.get(receiver);
boolean updated = handle.compareAndSet(receiver, value, value + 1);
~~~

Do not split a read and write into two separate steps when an atomic update is required. Two threads could read the same value and both write back the result, losing an update. CAS combines the check and modification in a single operation.

### compareAndExchange

`compareAndExchange` also compares and updates atomically, but returns the value observed at the time of the operation:

~~~java
int witness = (int) handle.compareAndExchange(
    receiver,
    expectedValue,
    newValue
);
~~~

If `witness` equals `expectedValue`, the update succeeded. Otherwise, the returned value indicates the current value observed by the operation. The `compareAndExchangeAcquire` and `compareAndExchangeRelease` variants provide the corresponding memory ordering.

### getAndAdd

~~~java
int previous = (int) handle.getAndAdd(receiver, 1);
~~~

`getAndAdd` atomically adds a value to the variable and returns the value prior to the update. Similar operations include `getAndSet`, `getAndBitwiseOr`, `getAndBitwiseAnd`, and `getAndBitwiseXor`, along with the ordering variants supported by the API.

Atomic operations only guarantee atomicity for the accessed variable. They do not automatically create transactions across multiple fields. If a business invariant depends on multiple variables changing together, use a lock or an appropriate atomic data structure.

## 7. Weak compare-and-set and update loops

VarHandle includes weak compare-and-set access modes such as `weakCompareAndSetPlain`, `weakCompareAndSetAcquire`, and `weakCompareAndSetRelease`.

Weak CAS can suffer spurious failures, even when the current value still equals the expected value. Therefore, if an algorithm needs to retry until the update succeeds, a loop must be used:

~~~java
int current;
do {
    current = (int) handle.getVolatile(receiver);
} while (!handle.weakCompareAndSet(receiver, current, current + 1));
~~~

When special optimization is not needed and simpler logic is preferred, `compareAndSet` is usually easier to use because it has no spurious failure under the strong CAS contract.

Do not call weak CAS once and assume `false` definitely means another thread modified the value. A `false` result may be caused by a spurious failure.

## 8. Checking whether an access mode is supported

Not every VarHandle supports every access mode. Support depends on the variable type and how the handle was created.

~~~java
boolean supportsAdd = handle.isAccessModeSupported(
    VarHandle.AccessMode.GET_AND_ADD
);
~~~

If an unsupported access mode is called, the operation throws `UnsupportedOperationException`.

For example, regular get/set may be supported while a specific atomic update operation is not supported for that variable type. For a `final` field, the handle only supports read modes; write and update modes are unsupported.

When writing a generic library, check `isAccessModeSupported` before selecting a strategy. Do not assume every handle can use CAS or `getAndAdd`.

## 9. Signature-polymorphic methods and type checking

Access methods such as `get`, `set`, and `compareAndSet` are signature-polymorphic. Although the Java declaration displays a varargs signature, the compiler generates the invocation type according to the actual types at the call site.

Example with an `int` field:

~~~java
int value = (int) handle.get(receiver);
handle.set(receiver, 20);
boolean changed = handle.compareAndSet(receiver, 20, 21);
~~~

The receiver, index, and value types must match the types expected by the handle. Calling with mismatched types can cause `WrongMethodTypeException` or `ClassCastException`. For primitives, pass the exact primitive type; do not mistakenly pass a wrapper or a different numeric type expecting automatic conversion.

Access modes can also be converted to a `MethodHandle`:

~~~java
MethodHandle getter =
    handle.toMethodHandle(VarHandle.AccessMode.GET);
~~~

This is useful when integrating with `MethodHandle`-based APIs or building dynamic operation pipelines. For ordinary application code, calling the access mode directly is usually more readable.

## 10. Access permissions, final fields, and common mistakes

### Access permissions are checked at handle creation

The Lookup must have permission to access the field or array. You cannot use an ordinary Lookup to access arbitrary private fields in another module unless the package is opened according to module rules.

Create the handle where appropriate permissions exist and share the handle if the application design allows. Do not open packages globally just to work around access errors.

### Final fields

A `final` field cannot be modified using VarHandle's standard write/update access modes. The handle can provide appropriate read modes, while write modes are unsupported.

If mutable state is needed, use a mutable field and a clear synchronization design; do not attempt to write to a `final` field using reflection or internal mechanisms.

### Common mistakes

- **Confusing a VarHandle with the field's value:** a handle represents the access location, not a stored copy of the value.
- **Omitting the receiver for an instance field:** an instance field requires passing the target object as a coordinate.
- **Passing a receiver to a static field:** a static field has no receiver coordinate.
- **Assuming an array handle only takes an index:** both the array and the index must be passed.
- **Passing the wrong field type:** the `Class` type at handle creation must match the field type exactly.
- **Using plain mode when cross-thread ordering is needed:** plain get/set does not replace volatile or acquire/release.
- **Assuming CAS updates multiple fields at once:** CAS is only atomic on the handle's target variable.
- **Using weak CAS as strong CAS:** weak CAS can fail spuriously and generally requires a retry loop.
- **Assuming every access mode is supported:** check `isAccessModeSupported` when the variable type can vary.
- **Attempting to write to a final field:** write/update modes are not supported for `final` fields.
- **Ignoring module permissions:** `privateLookupIn` requires module readability and an appropriately opened package.
- **Mixing memory modes arbitrarily:** choose a clear synchronization contract for all threads accessing the variable.

## 11. Runnable Java example

The following example creates VarHandles for an instance field, a static field, and an `int[]` element. The program uses plain access, release/acquire, CAS, and get-and-add to demonstrate the operation types.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleExample {
    public static final class Counter {
        public int value;
        public static int total;
    }

    private static final VarHandle VALUE;
    private static final VarHandle TOTAL;
    private static final VarHandle ELEMENT;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            VALUE = lookup.findVarHandle(
                Counter.class, "value", int.class
            );
            TOTAL = lookup.findStaticVarHandle(
                Counter.class, "total", int.class
            );
            ELEMENT = MethodHandles.arrayElementVarHandle(int[].class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        VALUE.set(counter, 10);
        System.out.println("field get=" + (int) VALUE.get(counter));

        VALUE.setRelease(counter, 12);
        System.out.println("field acquire="
            + (int) VALUE.getAcquire(counter));

        System.out.println("field cas="
            + VALUE.compareAndSet(counter, 12, 13));
        System.out.println("field after cas=" + (int) VALUE.get(counter));

        System.out.println("field add previous="
            + (int) VALUE.getAndAdd(counter, 2));
        System.out.println("field after add=" + (int) VALUE.get(counter));

        TOTAL.set(7);
        System.out.println("static get=" + (int) TOTAL.get());

        int[] values = {4, 5, 6};
        ELEMENT.set(values, 1, 50);
        System.out.println("array get=" + (int) ELEMENT.get(values, 1));

        System.out.println("array cas="
            + ELEMENT.compareAndSet(values, 1, 50, 51));
        System.out.println("array after cas=" + values[1]);

        System.out.println("field coordinate count="
            + VALUE.coordinateTypes().size());
        System.out.println("static coordinate count="
            + TOTAL.coordinateTypes().size());
        System.out.println("array coordinate count="
            + ELEMENT.coordinateTypes().size());
        System.out.println("array varType="
            + ELEMENT.varType().getSimpleName());
        System.out.println("getAndAdd supported="
            + VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD));
    }
}
~~~

Save in `VarHandleExample.java`, compile, and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all VarHandleExample.java
java VarHandleExample
~~~

Exact stdout output:

~~~text
field get=10
field acquire=12
field cas=true
field after cas=13
field add previous=13
field after add=15
static get=7
array get=50
array cas=true
array after cas=51
field coordinate count=1
static coordinate count=0
array coordinate count=2
array varType=int
getAndAdd supported=true
~~~

Explanation:

1. `VALUE` accesses the instance field `Counter.value`; every operation passes the `counter` object as the receiver.
2. `setRelease` and `getAcquire` demonstrate two access modes with memory ordering.
3. `compareAndSet` updates from 12 to 13 only if the current value is still 12.
4. `getAndAdd` atomically adds 2 and returns the pre-addition value of 13.
5. `TOTAL` accesses a static field, so no receiver is passed.
6. `ELEMENT` accesses the second element of the array using two coordinates: the array and the index.
7. `coordinateTypes` shows the different coordinate counts across instance fields, static fields, and array elements.

## 12. Official references

- [VarHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html): access modes, variable type, coordinates, memory ordering, and atomic operations.
- [MethodHandles — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): creating array element handles and Lookup utilities.
- [MethodHandles.Lookup — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findVarHandle`, `findStaticVarHandle`, and `privateLookupIn`.
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193): design goals and access modes introduced in Java 9.