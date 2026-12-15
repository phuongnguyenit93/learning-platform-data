# Creating VarHandle with Lookup and arrayElementVarHandle in Java

## 1. What is VarHandle?

VarHandle is a standard API in `java.lang.invoke` introduced in Java 9. It provides a typed reference to a variable or an element location, enabling reads, writes, and atomic operations with well-defined memory semantics.

A VarHandle can represent:

- An instance field of an object.
- A static field of a class.
- An element in a primitive array or reference array.
- A location in a data structure supported by another VarHandle API.

Unlike ordinary reflection field access, VarHandle provides access modes such as `get`, `set`, `getVolatile`, `setRelease`, and `compareAndSet`. These operations let you choose the appropriate synchronization level without relying on internal APIs such as `sun.misc.Unsafe`.

Two key ways to create handles covered in this guide:

- Using `MethodHandles.Lookup.findVarHandle` or `findStaticVarHandle` to look up a class field.
- Using `MethodHandles.arrayElementVarHandle` to create a handle for accessing array elements.

VarHandle does not automatically make all operations on a variable atomic. Atomicity and memory ordering depend on the access mode invoked.

## 2. What is Lookup?

`MethodHandles.Lookup` is an object carrying information about the class performing the lookup and the access privileges that class holds. Lookup is used to find fields, methods, constructors, or create a corresponding VarHandle.

Create a Lookup for the current class:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
~~~

`lookup()` returns a Lookup bound to the calling class. This Lookup has access permissions in the context of that class, including the ability to access private members of the class itself according to language and module rules.

Several ways to obtain a Lookup:

| API | Scope |
|---|---|
| `MethodHandles.lookup()` | Access privileges of the calling class |
| `MethodHandles.publicLookup()` | Public access only |
| `MethodHandles.privateLookupIn(target, lookup)` | Creates a Lookup with private access to `target` when module/access conditions are met |
| `lookup.in(target)` | Switches the lookup class and adjusts permissions per Lookup rules; does not grant additional privileges |

Lookup is not a way to bypass access control. Finding a field remains subject to visibility, module readability, and package openness.

## 3. Creating a VarHandle for an instance field with findVarHandle

`Lookup.findVarHandle` finds an instance field by class, field name, and exact data type:

~~~java
VarHandle findVarHandle(
    Class<?> recv,
    String name,
    Class<?> type
)
~~~

Example class with a private field:

~~~java
public class Counter {
    private int value;
}
~~~

If the Lookup creation is performed inside the `Counter` class itself, it can look up the private `value` field:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

VarHandle valueHandle = lookup.findVarHandle(
    Counter.class,
    "value",
    int.class
);
~~~

This handle has one coordinate: the `Counter` object. When reading or writing, pass that object first:

~~~java
Counter counter = new Counter();

valueHandle.set(counter, 10);
int value = (int) valueHandle.get(counter);
~~~

The return value of `varType()` is the field type—in this example, `int`. `coordinateTypes()` describes the argument types that locate the variable; for an instance field, the coordinate list contains `Counter`.

The field name and type must match the actual declaration. If no matching field is found, the method throws `NoSuchFieldException`. If the Lookup lacks access permissions, the method throws `IllegalAccessException`.

## 4. Creating a VarHandle for a static field with findStaticVarHandle

A static field is not tied to a specific object instance. Use `Lookup.findStaticVarHandle`:

~~~java
VarHandle findStaticVarHandle(
    Class<?> decl,
    String name,
    Class<?> type
)
~~~

Example:

~~~java
public class Settings {
    private static long total;
}
~~~

Create the handle:

~~~java
VarHandle totalHandle = MethodHandles.lookup().findStaticVarHandle(
    Settings.class,
    "total",
    long.class
);
~~~

Reading and writing do not require passing a receiver:

~~~java
totalHandle.set(100L);
long total = (long) totalHandle.get();
~~~

Differences in coordinates:

| Variable kind | Lookup method | Coordinates when calling |
|---|---|---|
| Instance field | `findVarHandle` | Object containing the field |
| Static field | `findStaticVarHandle` | No receiver |
| Array element | `arrayElementVarHandle` | Array and index |

Do not pass an object to a static VarHandle. Conversely, omitting the receiver when calling an instance VarHandle causes an invocation type mismatch.

## 5. Private access permissions and privateLookupIn

If the calling class is not the class declaring the private field, a regular Lookup may not be able to access that field. Java 9 provides `MethodHandles.privateLookupIn` to create a Lookup with private access to the target class when module access conditions are met.

~~~java
MethodHandles.Lookup privateLookup =
    MethodHandles.privateLookupIn(Target.class, MethodHandles.lookup());

VarHandle handle = privateLookup.findVarHandle(
    Target.class,
    "value",
    int.class
);
~~~

For a class in another module, the calling module must read the target module and the package containing the target class must be open (`opens`) to the calling module. Access permissions also depend on the original Lookup having the required access modes.

An example module declaration can open a package to a specific module:

~~~java
module target.module {
    opens com.example.model to consumer.module;
}
~~~

If the application runs on the classpath or modules do not impose additional restrictions, the requirements may be simpler. Even so, do not assume `privateLookupIn` will always succeed in every environment.

When only public member access is needed, prefer a Lookup suited for public permissions. Only open packages or grant private access when the architecture genuinely requires accessing those members.

## 6. Creating a VarHandle for array elements with arrayElementVarHandle

`MethodHandles.arrayElementVarHandle` creates a VarHandle for elements of an array type:

~~~java
VarHandle arrayHandle =
    MethodHandles.arrayElementVarHandle(int[].class);
~~~

The parameter is the `Class` of the entire array—such as `int[].class` or `String[].class`—not the class of an individual element.

For `int[]`:

- `varType()` is `int.class`.
- `coordinateTypes()` consists of `int[]` and `int`.
- The first coordinate is the array.
- The second coordinate is the element index.

Reading and writing:

~~~java
int[] numbers = {10, 20, 30};

int second = (int) arrayHandle.get(numbers, 1);
arrayHandle.set(numbers, 1, 99);
~~~

After writing, `numbers[1]` holds the value `99`.

For a reference array, the element type is derived from the component type:

~~~java
VarHandle namesHandle =
    MethodHandles.arrayElementVarHandle(String[].class);

String[] names = {"An", "Binh"};
namesHandle.set(names, 0, "Chi");
String firstName = (String) namesHandle.get(names, 0);
~~~

Arrays still obey standard type checking and bounds checking. Passing `null`, an out-of-bounds index, or a value incompatible with the element type can throw `NullPointerException`, `IndexOutOfBoundsException`, or `ClassCastException`/`ArrayStoreException` depending on the operation.

`arrayElementVarHandle` is a standalone factory; no Lookup is needed to create a handle for array elements.

## 7. Checking the type and coordinates of a VarHandle

A VarHandle holds information about the variable type and the coordinates needed to locate the variable.

Two useful methods:

~~~java
Class<?> variableType = handle.varType();
List<Class<?>> coordinates = handle.coordinateTypes();
~~~

Examples:

- Instance field `Counter.value`: `varType` is `int`, coordinate is `Counter`.
- Static field `Settings.total`: `varType` is `long`, no coordinates.
- Element of `int[]`: `varType` is `int`, coordinates are `int[]` and `int` respectively.

These methods help validate handles when building generic data access libraries. However, do not replace compile-time type checking by relying solely on runtime metadata.

`get`/`set` calls are signature-polymorphic. Types at the call site must be compatible with the handle's types. Using incompatible types can throw `WrongMethodTypeException` or `ClassCastException`.

## 8. Access modes: reading, writing, and atomic operations

VarHandle provides multiple access modes. Each mode defines access and memory ordering semantics.

| Access mode | Meaning |
|---|---|
| `get` / `set` | Plain read or write |
| `getOpaque` / `setOpaque` | Opaque semantics, guaranteeing consistency at the opaque level |
| `getAcquire` / `setRelease` | Acquire on read and release on write |
| `getVolatile` / `setVolatile` | Volatile semantics |
| `compareAndSet` | Atomic compare and update |
| `compareAndExchange` | Atomic compare and exchange, returning the observed value |
| `getAndSet` | Atomically reads the old value and replaces it with a new value |
| `getAndAdd` | Atomically adds a value and returns the old value |

Choose a mode based on synchronization requirements:

~~~java
handle.getVolatile(target);
handle.setVolatile(target, 20);

boolean updated = handle.compareAndSet(target, 20, 30);
~~~

Plain `get`/`set` does not automatically provide volatile guarantees. If multiple threads access the variable concurrently and data publication or memory coordination is required, choose an appropriate mode or use another synchronization mechanism.

Not every access mode is supported by every kind of VarHandle. You can check beforehand:

~~~java
boolean supported = handle.isAccessModeSupported(
    VarHandle.AccessMode.GET_AND_ADD
);
~~~

If an unsupported mode is called, VarHandle throws `UnsupportedOperationException`. Check the contract and variable type rather than assuming every handle supports all atomic operations.

## 9. compareAndSet and atomic updates

`compareAndSet(expected, newValue)` updates only if the current value equals `expected`. The comparison and write are performed atomically:

~~~java
boolean success = handle.compareAndSet(target, 10, 11);
~~~

If the current value is `10`, the operation writes `11` and returns `true`. If the value has changed, the operation does not write and returns `false`.

With an array:

~~~java
int[] values = {1, 2, 3};
VarHandle elements =
    MethodHandles.arrayElementVarHandle(int[].class);

boolean success = elements.compareAndSet(values, 1, 2, 20);
~~~

If `values[1]` is currently `2`, it is updated to `20`.

`compareAndSet` is often the building block for lock-free update loops, but a single CAS call does not by itself guarantee an entire lock-free algorithm. You must consider contention, retries, the ABA problem, and state correctness.

If you only need to update a single integer variable, `AtomicInteger` may be simpler. VarHandle fits when multiple memory modes, direct operations on fields/arrays, or integration into custom data structures are needed.

## 10. Creating handles for other array types

`arrayElementVarHandle` supports both primitive arrays and reference arrays:

~~~java
VarHandle ints = MethodHandles.arrayElementVarHandle(int[].class);
VarHandle longs = MethodHandles.arrayElementVarHandle(long[].class);
VarHandle booleans = MethodHandles.arrayElementVarHandle(boolean[].class);
VarHandle strings = MethodHandles.arrayElementVarHandle(String[].class);
VarHandle objects = MethodHandles.arrayElementVarHandle(Object[].class);
~~~

The array type determines the variable type on which the handle operates. For example, `long[]` has a `varType` of `long`, whereas `String[]` has a `varType` of `String`.

For multidimensional arrays, an element handle for `String[][]` operates on an element of type `String[]` at an index of the outer array. To access an inner `String` element, first retrieve the subarray and then use a corresponding handle for `String[]`.

Do not pass `int.class` instead of `int[].class`. The factory requires the array class type to accurately determine the element type and coordinates.

## 11. Complete example: Lookup, static field, and arrayElementVarHandle

This example uses `Lookup` to create handles for a private instance field and a private static field of the current class, as well as a handle for `int[]` elements.

**File `VarHandleCreationDemo.java`:**

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleCreationDemo {
    private int count;
    private static long total;

    public static void main(String[] args) throws ReflectiveOperationException {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        VarHandle countHandle = lookup.findVarHandle(
                VarHandleCreationDemo.class, "count", int.class);
        VarHandle totalHandle = lookup.findStaticVarHandle(
                VarHandleCreationDemo.class, "total", long.class);
        VarHandle arrayHandle =
                MethodHandles.arrayElementVarHandle(int[].class);

        VarHandleCreationDemo target = new VarHandleCreationDemo();
        countHandle.set(target, 10);
        System.out.println("field initial: " + (int) countHandle.get(target));
        System.out.println("field CAS: "
                + countHandle.compareAndSet(target, 10, 15));
        System.out.println("field after CAS: " + (int) countHandle.get(target));

        totalHandle.set(100L);
        System.out.println("static total: " + (long) totalHandle.get());

        int[] values = {3, 6, 9};
        arrayHandle.set(values, 1, 12);
        System.out.println("array element: "
                + (int) arrayHandle.get(values, 1));
        System.out.println("array CAS: "
                + arrayHandle.compareAndSet(values, 1, 12, 18));
        System.out.println("array final: " + values[1]);
        System.out.println("array coordinates: "
                + arrayHandle.coordinateTypes().size());
        System.out.println("array var type: "
                + arrayHandle.varType().getSimpleName());
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all VarHandleCreationDemo.java
java VarHandleCreationDemo
~~~

Output:

~~~text
field initial: 10
field CAS: true
field after CAS: 15
static total: 100
array element: 12
array CAS: true
array final: 18
array coordinates: 2
array var type: int
~~~

The example shows that the three handle types accept coordinates differently. The instance field takes an object, the static field takes no object, and the array element takes both the array and the index.

The `compareAndSet` call updates the value only when the current value matches the expected value. `coordinateTypes()` and `varType()` expose the handle's type structure.

## 12. Common mistakes

- **Passing the wrong type to `findVarHandle`:** the field name and `Class` type must match exactly; a wrong type can result in `NoSuchFieldException`.
- **Using a Lookup with insufficient privileges:** private access can throw `IllegalAccessException`. Create the Lookup in the proper context and verify module rules.
- **Confusing `lookup.in` with granting private access:** `in()` does not automatically grant additional access privileges.
- **Using `publicLookup` for a private field:** `publicLookup` only has public access permissions.
- **Using `arrayElementVarHandle(int.class)`:** an array class such as `int[].class` must be passed.
- **Omitting coordinates:** instance fields require a receiver; array elements require an array and an index; static fields require no receiver.
- **Using the wrong primitive type:** signature-polymorphic calls require compatible types, otherwise `WrongMethodTypeException` may be thrown.
- **Assuming all access modes are supported:** check `isAccessModeSupported` when needed.
- **Using plain `get`/`set` for shared data requiring synchronization:** choose `volatile`, acquire/release, or atomic modes according to the memory model.
- **Treating `get` followed by `set` as atomic:** when conditional updates are needed, use `compareAndSet` or an appropriate atomic access mode.
- **Forgetting array bounds:** array handles still perform null and index checks like regular array access.
- **Treating VarHandle as an automatic locking mechanism:** VarHandle provides access modes; it does not automatically lock an entire block of code or algorithm.

## 13. Choosing the right API for your needs

| Need | API |
|---|---|
| Create a handle for an instance field | `Lookup.findVarHandle` |
| Create a handle for a static field | `Lookup.findStaticVarHandle` |
| Create a handle for an array element | `MethodHandles.arrayElementVarHandle` |
| Create a Lookup for the current class | `MethodHandles.lookup` |
| Look up public members only | `MethodHandles.publicLookup` |
| Request private access for a target class | `MethodHandles.privateLookupIn` |
| Inspect the variable type | `VarHandle.varType` |
| Inspect coordinates | `VarHandle.coordinateTypes` |
| Check access mode support | `VarHandle.isAccessModeSupported` |
| Plain read/write | `get` / `set` |
| Volatile read/write | `getVolatile` / `setVolatile` |
| Atomic conditional update | `compareAndSet` |
| Atomic numeric update | `getAndAdd` |

## 14. Key takeaways

VarHandle is the standard API since Java 9 for accessing fields and array elements using access modes with well-defined memory semantics. Use `MethodHandles.lookup()` to obtain a Lookup with the calling class's privileges, `findVarHandle` for instance fields, and `findStaticVarHandle` for static fields. Use `MethodHandles.arrayElementVarHandle(int[].class)` to create a handle for array elements; its coordinates are the array and the index. Always verify access permissions, types, and supported access modes. Plain `get`/`set` does not replace `volatile` or atomic operations; use `compareAndSet` or an appropriate mode when safe updates across multiple threads are required.