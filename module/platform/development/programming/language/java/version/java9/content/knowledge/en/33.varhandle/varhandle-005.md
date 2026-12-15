# Static Fields, Instance Fields, and Array Elements with VarHandle in Java

## Objective

Java 9 introduces **VarHandle** in the **java.lang.invoke** package to access and update variables using a set of access modes with explicit type and memory ordering rules. A VarHandle can represent an object instance field, a static field, or an array element.

VarHandle lets you combine regular reads/writes with atomic operations such as compare-and-set and get-and-add. As a result, code can operate directly on fields or array elements without wrapping every value in a separate Atomic object.

This guide focuses on the three location types in the topic: **instance fields**, **static fields**, and **array elements**; how to create VarHandles, coordinate types, access modes, memory ordering, access permissions, and how to check support on modern Java.

## 1. What is VarHandle?

**VarHandle** is a typed reference to a variable. That variable can be:

- An instance field belonging to an object.
- A static field belonging to a class.
- An element of an array.

VarHandle provides read, write, and atomic update operations with multiple memory ordering levels. These operations are called **access modes**.

For example, the same VarHandle can provide:

- **get()** and **set()** for regular reading and writing.
- **getVolatile()** and **setVolatile()** for volatile semantics.
- **compareAndSet()** to update if the current value matches the expected value.
- **getAndAdd()** to atomically add and return the value before addition.

A VarHandle is not a copy of a value. It represents the storage location; each access mode invocation reads or updates that location.

### When should you use it?

VarHandle is suitable when you need to operate on existing fields or array elements with specific concurrency guarantees. If you only need a standalone counter, **AtomicInteger** or **AtomicLong** may be simpler. If you need direct access across multiple location types or want to choose memory ordering, VarHandle offers greater flexibility.

## 2. Three ways to create a VarHandle

Common factory methods live in **MethodHandles**.

### Instance field: findVarHandle()

Use **Lookup.findVarHandle()** to obtain a handle to a non-static field:

```java
VarHandle handle = MethodHandles.lookup()
        .findVarHandle(Counter.class, "value", int.class);
```

Parameters include:

1. The class declaring the field.
2. The field name.
3. The exact field type.

When used, the handle requires the object owning the field as its first coordinate:

```java
Counter counter = new Counter();

handle.set(counter, 10);
int current = (int) handle.get(counter);
```

If the field does not exist, finding the handle can throw **NoSuchFieldException**. If the Lookup lacks permission to access the field, it can throw **IllegalAccessException**.

### Static field: findStaticVarHandle()

Use **Lookup.findStaticVarHandle()** for static fields:

```java
VarHandle handle = MethodHandles.lookup()
        .findStaticVarHandle(Counter.class, "total", int.class);

handle.set(20);
int current = (int) handle.get();
```

A static field belongs to the class, not a specific instance. Consequently, access modes on this handle do not take an object as a coordinate.

Do not use **findVarHandle()** for static fields or **findStaticVarHandle()** for instance fields. Choose the factory method matching the field kind.

### Array element: arrayElementVarHandle()

Use **MethodHandles.arrayElementVarHandle()** to get a handle for elements of an array type:

```java
VarHandle handle = MethodHandles.arrayElementVarHandle(int[].class);

int[] values = {10, 20, 30};
int current = (int) handle.get(values, 1);

handle.set(values, 1, 25);
```

The coordinates are the array and the element index. The passed array type must be the actual array type to access, such as **int[].class**, **long[].class**, or **String[].class**.

An out-of-bounds index will cause an array access error. VarHandle does not bypass array bounds checking rules.

## 3. Coordinate types of each VarHandle

An access mode accepts the coordinates identifying the variable location, followed by the value to write or the expected/new values.

| Location kind | How created | Read coordinates | Write coordinates |
|---|---|---|---|
| Instance field | **findVarHandle()** | Object owning the field | Object, new value |
| Static field | **findStaticVarHandle()** | None | New value only |
| Array element | **arrayElementVarHandle()** | Array, index | Array, index, new value |

For example, the same **get()** operation is called differently:

```java
int instanceValue = (int) INSTANCE_HANDLE.get(counter);
int staticValue = (int) STATIC_HANDLE.get();
int arrayValue = (int) ARRAY_HANDLE.get(values, index);
```

With **set()**, the value to write is placed after the coordinates:

```java
INSTANCE_HANDLE.set(counter, 12);
STATIC_HANDLE.set(40);
ARRAY_HANDLE.set(values, index, 99);
```

This is important to keep in mind when reading type or argument count errors: the three handle kinds do not share the same coordinate list.

You can inspect a handle's type information via **varType()** and **coordinateTypes()**. For example, a handle to an instance field has the owning class as its coordinate; a static handle has no coordinates; an array element handle has the array and an `int` index as coordinates.

## 4. Access modes: read, write, and update

VarHandle provides multiple access modes for the same location.

### Regular read and write

Basic operations:

- **get(coordinates...)** reads the value.
- **set(coordinates..., value)** writes the value.

These correspond to plain access and do not automatically form an atomic read-modify-write sequence. If multiple threads update a counter by reading and writing separately, updates can be lost.

### Opaque, acquire/release, and volatile

Access modes carry different memory ordering levels:

| Group | Representative methods | Core meaning |
|---|---|---|
| Plain | **get()**, **set()** | Normal access, provides no extra synchronization guarantees |
| Opaque | **getOpaque()**, **setOpaque()** | Maintains access coherence for the same variable with weaker ordering than volatile |
| Acquire/release | **getAcquire()**, **setRelease()** | Acquire prevents later operations from moving before it; release prevents earlier operations from being pushed after it |
| Volatile | **getVolatile()**, **setVolatile()** | Provides volatile ordering and visibility semantics |

Acquire/release is useful for publishing data: the writing thread finishes updating data fields and then performs a release write on a coordination variable; a reading thread observing that value via an acquire read can observe the writes published prior to the release.

Do not choose memory ordering based only on method names. Determine the synchronization relationships required by the algorithm. When unsure, volatile or a higher-level synchronization construct is usually easier to reason about.

### Atomic read-modify-write operations

Several access modes perform atomic updates:

- **compareAndSet(expected, newValue)** writes the new value only if the current value equals expected; returns a `boolean`.
- **compareAndExchange(expected, newValue)** performs a conditional exchange and returns the observed value.
- **getAndSet(newValue)** replaces the value and returns the old value.
- **getAndAdd(delta)** atomically adds `delta` and returns the old value.

For instance fields, these operations take the object as a coordinate; for static fields, no object is needed; for arrays, they take the array and index before the update operands.

Example with an instance field:

```java
int previous = (int) VALUE_HANDLE.getAndAdd(counter, 5);
boolean changed = VALUE_HANDLE.compareAndSet(counter, 15, 16);
```

**getAndAdd()** is useful for shared counters. **compareAndSet()** is useful when an algorithm needs to change a value only if the state remains as expected.

## 5. Checking whether an access mode is supported

Not every variable type supports every access mode. For example, **getAndAdd()** is not applicable to all reference types.

Use **isAccessModeSupported()** before calling an optional mode:

```java
if (handle.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD)) {
    int previous = (int) handle.getAndAdd(counter, 1);
} else {
    throw new UnsupportedOperationException(
            "GET_AND_ADD is not supported for this variable");
}
```

If an unsupported access mode is invoked, the operation throws **UnsupportedOperationException**. Check support when a handle may represent different field kinds or data types.

VarHandle also provides **accessModeType(mode)** to inspect the method type of an access mode. This is useful in frameworks or generic code that needs to check operation signatures.

## 6. Access permissions and data types

A VarHandle is created through a **MethodHandles.Lookup**. The Lookup determines whether the calling code has permission to look up a handle for that field.

Example:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

VarHandle handle = lookup.findVarHandle(
        Counter.class,
        "value",
        int.class);
```

Java access rules still apply. If a private field belongs to another class, the current Lookup may lack sufficient permissions. Java 9 provides **MethodHandles.privateLookupIn()** to create a Lookup with private access when access and module conditions permit.

Do not open access permissions broadly just to avoid errors. Limit Lookup scope to where operations are genuinely needed and respect the application's module boundaries.

The field type passed when looking up a handle must match the actual declared type. Access modes are signature-polymorphic: the parameter types and return type at the call site determine the linked signature. With an `int` field, read examples typically cast the result to `int`:

```java
int value = (int) handle.get(counter);
```

Passing the wrong coordinate type or value type can lead to type errors such as **WrongMethodTypeException** or **ClassCastException**. Keep declared types consistent and pass the exact number of coordinates.

## 7. Memory ordering and concurrency safety

VarHandle provides atomic operations on a single variable location. However, that does not mean a sequence of operations across multiple variables automatically becomes an atomic transaction.

For example, **getAndAdd()** ensures the addition on the variable itself is handled atomically. If an algorithm must update two fields together as an indivisible state, using two separate VarHandles alone does not guarantee the pair changes simultaneously.

It is also important to distinguish:

- **Atomicity**: a specific update operation cannot be observed in a half-completed state.
- **Visibility**: other threads can observe published data.
- **Ordering**: the relative order of read/write operations is guaranteed across threads.

Choose an access mode matching all three requirements. When complex coordination is needed, consider `synchronized`, `Lock`, `AtomicReference`, or higher-level concurrency constructs instead of building hard-to-verify custom memory ordering protocols.

VarHandle does not make the object it references immutable or thread-safe in every respect. If a field holds a reference to a mutable `List`, atomically updating that reference does not automatically protect operations that mutate the `List`.

## 8. Complete Java example: instance, static, and array

The following example creates three VarHandles:

- **VALUE** for an instance field of `Box`.
- **TOTAL** for a static field of `Box`.
- **ELEMENT** for elements of an `int` array.

The program demonstrates reads/writes, get-and-add, and compare-and-set.

Create the file **VarHandleStaticInstanceArrayDemo.java**:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleStaticInstanceArrayDemo {
    static final class Box {
        int value;
        static int total;
    }

    private static final VarHandle VALUE;
    private static final VarHandle TOTAL;
    private static final VarHandle ELEMENT;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            VALUE = lookup.findVarHandle(Box.class, "value", int.class);
            TOTAL = lookup.findStaticVarHandle(Box.class, "total", int.class);
            ELEMENT = MethodHandles.arrayElementVarHandle(int[].class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) {
        Box box = new Box();
        VALUE.set(box, 10);
        int previousValue = (int) VALUE.getAndAdd(box, 5);

        TOTAL.set(20);
        int previousTotal = (int) TOTAL.getAndAdd(1);

        int[] numbers = {1, 2, 3};
        ELEMENT.set(numbers, 1, 7);
        int previousElement = (int) ELEMENT.getAndAdd(numbers, 1, 3);

        boolean swapped = VALUE.compareAndSet(box, 15, 16);

        System.out.println("instance previous: " + previousValue);
        System.out.println("instance current: " + VALUE.get(box));
        System.out.println("static previous: " + previousTotal);
        System.out.println("static current: " + TOTAL.get());
        System.out.println("array previous: " + previousElement);
        System.out.println("array current: " + ELEMENT.get(numbers, 1));
        System.out.println("compare and set: " + swapped);
        System.out.println("instance after CAS: " + VALUE.get(box));
        System.out.println("getAndAdd supported: "
                + VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD));
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 VarHandleStaticInstanceArrayDemo.java
java VarHandleStaticInstanceArrayDemo
```

Exact stdout:

```text
instance previous: 10
instance current: 16
static previous: 20
static current: 21
array previous: 7
array current: 10
compare and set: true
instance after CAS: 16
getAndAdd supported: true
```

In the example, the instance field is accessed with a `Box` object, the static field is accessed without an object, and the array element is accessed using the array and an index. The compare-and-set succeeds because the instance value after get-and-add is `15`.

The example runs sequentially for readable output. Atomic access modes can still be used when multiple threads update a variable concurrently, though the entire algorithm and memory ordering must be verified under real concurrency scenarios.

## 9. Comparing VarHandle with reflection and AtomicInteger

| Tool | Primary purpose | Characteristics |
|---|---|---|
| Reflection Field | Read/write fields based on metadata | Reflective API; does not provide the full set of atomic and ordering access modes like VarHandle |
| AtomicInteger | Manage a standalone atomic `int` value | Simple for a dedicated counter or `int` state |
| VarHandle | Typed access to fields or array elements | Provides plain, opaque, acquire/release, volatile, and atomic update modes |

Use Reflection when metadata discovery or generic field-name-based operations are needed. Use `AtomicInteger` when a standalone atomic variable is sufficient. Use VarHandle when you want to apply controlled access modes directly to fields or array elements.

## 10. Common mistakes

1. **Using `findVarHandle` for a static field**: use `findStaticVarHandle` for static fields and `findVarHandle` for instance fields.
2. **Passing an extra object to a static handle**: static handles have no receiver coordinate.
3. **Forgetting the array or index coordinate**: array element handles require the array and index before the value.
4. **Passing the wrong field type**: the `Class` type passed when creating the handle must match the field's declared type.
5. **Assuming `get` followed by `set` is atomic**: two separate operations can be interleaved by another thread. Use `compareAndSet` or `getAndAdd` when appropriate.
6. **Assuming every access mode supports every type**: check `isAccessModeSupported` before using optional modes.
7. **Choosing memory ordering arbitrarily**: plain, opaque, acquire/release, and volatile carry different guarantees. Choose according to the required synchronization relationship.
8. **Confusing atomic update of one field with a multi-field transaction**: VarHandle does not make multiple locations update together automatically.
9. **Ignoring Lookup access permissions**: finding a handle can fail due to access control or module boundaries. Grant permissions with proper scope.
10. **Assuming VarHandle makes a mutable object thread-safe**: the handle only controls the variable location; the referenced object requires its own synchronization policy.

## Conclusion

VarHandle enables accessing instance fields with **findVarHandle()**, static fields with **findStaticVarHandle()**, and array elements with **arrayElementVarHandle()**. Each kind has its own coordinates: instance needs a receiver, static needs no receiver, and arrays need the array and an index.

Access modes determine how reads, writes, memory synchronization, and atomic updates behave. Choose the right factory method, pass the right coordinates and types, verify supported modes, and select memory ordering according to actual concurrency requirements.