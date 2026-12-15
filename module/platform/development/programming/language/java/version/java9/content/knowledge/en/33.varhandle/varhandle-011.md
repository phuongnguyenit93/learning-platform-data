# Choosing `VarHandle` When Built-in Atomic Classes Are Not Suitable

`AtomicInteger`, `AtomicLong`, and `AtomicReference` are convenient choices when an application needs a standalone variable with atomic operations. However, sometimes the state already resides in an existing field or array element, multiple memory ordering modes are required, or a lower-level access operation is needed that pre-packaged atomic classes cannot express directly. In those cases, `VarHandle` is worth considering.

`VarHandle` was added in Java 9. It provides a typed reference to a field, array element, or variable with an appropriate access structure; from the same handle, a program can choose plain, opaque, acquire, release, volatile, or atomic update access modes. It is a low-level tool for controlling how variables are accessed, not a reason to replace every atomic class in an application.

## 1. Start from requirements, not from the API

Before choosing a synchronization tool, determine exactly which state needs protection and which operations must be atomic.

- If you only need a standalone counter, `AtomicInteger` or `AtomicLong` is usually simpler and easier to read.
- If you need to replace a standalone reference, `AtomicReference<T>` typically expresses intent clearly.
- If the state already lives in an object's field or in an array and you do not want to change the data structure just to wrap it in an atomic holder, `VarHandle` can access that location directly.
- If you need to choose different memory orderings for individual reads/writes, `VarHandle`'s access modes provide fine-grained control.
- If an invariant spans multiple fields that must be updated transactionally, one `VarHandle` per field does not automatically produce a multi-field atomic update; consider a lock or replacing an immutable state object via CAS on a reference.

Choose the API based on invariants and required contracts. Do not pick `VarHandle` merely because it offers more access modes.

## 2. When are built-in atomic classes suitable?

`java.util.concurrent.atomic` provides specialized classes with higher-level APIs:

| API | When suitable |
| --- | --- |
| `AtomicInteger`, `AtomicLong`, `AtomicBoolean` | A standalone primitive value requiring atomic updates |
| `AtomicReference<T>` | A standalone reference requiring replacement or CAS |
| `AtomicIntegerArray`, `AtomicLongArray`, `AtomicReferenceArray<T>` | Atomic arrays with explicit per-element APIs |
| `AtomicIntegerFieldUpdater<T>`, `AtomicLongFieldUpdater<T>`, `AtomicReferenceFieldUpdater<T,V>` | Updating an eligible field in an existing object via a dedicated updater |
| `LongAdder` | Statistical counters updated by many threads; `sum()` is not an instantaneous atomic snapshot |

Example with a standalone counter:

```java
AtomicInteger requests = new AtomicInteger();
int current = requests.incrementAndGet();
```

The snippet shows clear intent: atomically increment a counter. There is no need to manually create a `VarHandle`, write a CAS loop, or choose a memory mode. For simple state like this, a specialized atomic class is usually the better choice.

Field updaters can also fit if the existing field is `volatile` and only the operations provided by the updater are needed. However, updaters have their own access contracts and type requirements; `VarHandle` lets you create a directly typed handle and offers more access modes, including acquire/release and compare-and-exchange variants.

## 3. When `VarHandle` solves what atomic holders do awkwardly

### Accessing an existing field

Suppose an object already has a `count` field and multiple components need to update it. Wrapping the field with `AtomicInteger` might force changing data types, altering object structure, or refactoring many places that use the field. A `VarHandle` can directly access the existing field without turning the field into an atomic holder.

This is useful in libraries, frameworks, data structures, or code that needs to preserve object layout. Even so, the handle must still be created via a valid lookup and access modes must match the variable type.

### Accessing array elements

`MethodHandles.arrayElementVarHandle(arrayType)` creates a handle for elements of an array type. Access coordinates consist of the array and index, followed by the access mode's arguments. This enables CAS or atomic operations on array elements without allocating a separate atomic object per element.

```java
int[] values = {5};
VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
boolean changed = element.compareAndSet(values, 0, 5, 9);
```

In this example, the coordinates are `values` and `0`; `5` is the expected value and `9` is the update value. If the element at that position still equals `5` at the atomic instant, it is changed to `9`.

### Selecting memory ordering per operation

Atomic classes provide convenient operations with predefined semantics. `VarHandle` is helpful when an algorithm needs to clearly distinguish plain, opaque, acquire, release, and volatile accesses, or coordinate operations with a designed and verified data publication protocol.

This is a substantial technical reason to use `VarHandle`; changing an access mode simply because you assume it is faster can break cross-thread visibility or ordering.

## 4. Creating a VarHandle for a field

For an instance field, use `MethodHandles.Lookup.findVarHandle()`:

```java
VarHandle handle = MethodHandles.lookup().findVarHandle(
        Counter.class, "count", int.class);
```

For a static field, use `findStaticVarHandle()`. For array elements, use `arrayElementVarHandle()` as shown in the previous example.

Coordinate types depend on the handle kind:

| Variable kind | Coordinates when calling an access mode |
| --- | --- |
| Instance field | Object containing the field |
| Static field | No coordinates |
| Array element | Array and element index |

Lookup is subject to Java access permission checks. If the field is not accessible via the current lookup, handle creation can throw `IllegalAccessException`; an incorrect field name or type can result in `NoSuchFieldException`. When accessing a private member of another class, `MethodHandles.privateLookupIn()` may be needed, and access is also governed by module rules: the target module's package must be appropriately open to the calling module.

Do not use reflection or lookup to bypass application access policies. Create handles once in the responsible location and reuse them; avoid repeating lookups for every update.

## 5. Access modes are part of the contract

A `VarHandle` provides multiple access modes. They are not just different names for the same operation:

| Access mode group | Examples | Primary meaning |
| --- | --- | --- |
| Plain | `get`, `set` | Normal access, adds no synchronization ordering |
| Opaque | `getOpaque`, `setOpaque` | Guarantees access coherence at the opaque level; weaker ordering than acquire/release |
| Acquire/release | `getAcquire`, `setRelease` | Coordinates data publication via acquire/release relationships |
| Volatile | `getVolatile`, `setVolatile` | Has volatile visibility and ordering semantics |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndAdd` | Performs atomic updates appropriate for the variable |

`compareAndSet()` and `compareAndExchange()` default to volatile read/write semantics. Variants such as `compareAndExchangeAcquire()` and `compareAndExchangeRelease()` let you choose weaker ordering when the algorithm only requires the corresponding ordering.

Choose weaker access modes only after establishing happens-before relationships and data visibility requirements. Without a clear reason, use semantics that are easy to understand and verify first; do not optimize memory ordering by guesswork.

Not every handle necessarily supports every access mode. You can check with `isAccessModeSupported(VarHandle.AccessMode.COMPARE_AND_SET)`; invoking an unsupported mode throws `UnsupportedOperationException`. Variable type, alignment, and handle kind affect which modes are available.

## 6. Complete example: atomic holder, existing field, and array element

The example below places three approaches side by side. `AtomicInteger` manages a standalone value. `VarHandle` directly accesses the `count` field inside a `Counter` object. Another handle atomically updates an element of an `int[]` array.

Create the file `VarHandleChoiceDemo.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.concurrent.atomic.AtomicInteger;

public class VarHandleChoiceDemo {
    private static final class Counter {
        private int count;
        private static final VarHandle COUNT;

        static {
            try {
                COUNT = MethodHandles.lookup().findVarHandle(
                        Counter.class, "count", int.class);
            } catch (ReflectiveOperationException ex) {
                throw new ExceptionInInitializerError(ex);
            }
        }

        void increment() {
            int current = (int) COUNT.getVolatile(this);
            while (!COUNT.compareAndSet(this, current, current + 1)) {
                current = (int) COUNT.getVolatile(this);
            }
        }

        int get() {
            return (int) COUNT.getVolatile(this);
        }
    }

    public static void main(String[] args) {
        AtomicInteger standalone = new AtomicInteger(10);
        System.out.println("AtomicInteger update: " + standalone.incrementAndGet());

        Counter counter = new Counter();
        counter.increment();
        counter.increment();
        System.out.println("Existing field via VarHandle: " + counter.get());

        int[] values = {5};
        VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);
        boolean changed = element.compareAndSet(values, 0, 5, 9);
        System.out.println("Array element CAS: " + changed);
        System.out.println("Array value: " + values[0]);
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all VarHandleChoiceDemo.java
java VarHandleChoiceDemo
```

Stdout output:

```text
AtomicInteger update: 11
Existing field via VarHandle: 2
Array element CAS: true
Array value: 9
```

In the example, the `count` field remains a regular `int`. `VarHandle` selects `getVolatile()` and `compareAndSet()` for each access; the field does not need to be declared `volatile` for the handle's access modes to have volatile semantics. This shows that memory semantics belong to the invoked access mode.

The CAS loop re-reads the value when another thread updates concurrently. The example runs in a single thread so it does not exhibit contention; in a multi-threaded application, test invariant correctness and measure performance under realistic load.

## 7. Why not use VarHandle for everything?

`VarHandle` offers lower-level control and requires the author to understand the memory model well. Using it for a simple counter can make code more verbose without offering benefits.

Prefer a specialized atomic class when:

- State is a standalone variable and built-in APIs suffice.
- You want concise code with clear intent and lower risk of memory ordering bugs.
- You need a specialized construct such as `LongAdder` for high-contention statistics.
- There is no requirement to access an existing field/array or use specialized access modes.

Prefer `VarHandle` when:

- Atomic operations are needed directly on an existing field or array element.
- You do not want to alter data layout just to add an atomic wrapper.
- Specific access modes or memory orderings are required.
- You are building low-level libraries/data structures and need a typed handle for multiple operation kinds.

## 8. Crucial limitation: multiple fields do not form a transaction

A `VarHandle` only guarantees semantics for operations on the variable the handle represents. If an object has two fields `balance` and `version`, calling CAS separately on each field does not make the pair of updates atomic. Another thread can observe an intermediate state between the two updates.

If an invariant depends on multiple fields, you can use:

- `synchronized` or `Lock` to protect the entire update region.
- An immutable state object holding all related values, then use `AtomicReference<State>` or a VarHandle on the reference to replace the entire state via CAS.
- A specialized data structure with an appropriate synchronization contract.

Do not try to stitch independent CAS calls into a transaction without a complete synchronization protocol. That commonly produces hard-to-verify race conditions.

## 9. Reference comparison, ABA, and retries

For reference variables, compare-and-set operations compare reference identity, not `equals()`. Two objects with equal contents that are distinct instances are not treated as the same expected reference.

CAS also does not detect ABA automatically: a value can change from A to B and back to A; the final comparison still sees A and can succeed. If change history matters, include a version/stamp in the state or choose a synchronization structure that supports versioning.

A retry loop must have a termination condition and recompute from the latest observed value. Under high contention, a thread may retry many times; never assume a CAS loop always completes in a fixed number of steps.

## 10. Data types and common runtime errors

VarHandle is a signature-polymorphic API. Argument and result types at the call site must match the handle's access mode type. For primitives, explicit casts are typically needed when retrieving results, such as `(int) handle.getVolatile(receiver)`.

Common errors include:

- Looking up the wrong field name or type: `NoSuchFieldException`.
- Lookup lacking access permissions: `IllegalAccessException`.
- Mismatched argument or coordinate types at the call site: may cause `WrongMethodTypeException` or `ClassCastException`.
- Calling an unsupported access mode: `UnsupportedOperationException`.
- Passing a receiver not belonging to the handle's expected class or an out-of-bounds index: operation fails per the corresponding type/array contract.

You can use `varType()`, `coordinateTypes()`, and `accessModeType(mode)` to inspect a handle's types when building frameworks or generic code. In ordinary application code, keeping handle types concrete and calling them directly is usually easier to read.

## 11. Performance and lock-free behavior

`VarHandle` is designed to provide typed access and efficient atomic operations, yet the API name is not a promise that every access mode is lock-free on every architecture or runtime. Performance also depends on the JVM, CPU, contention level, cache coherence, and how the algorithm is written.

Do not choose VarHandle solely on an assumption that it is always faster than `AtomicInteger`. Benchmark with representative workloads, multiple threads, realistic data sizes, and target hardware. Measure throughput, latency, allocation, and contention levels, while keeping a simpler version of the code for comparison.

## 12. Selection workflow

1. Identify the invariants and scope of state requiring atomic updates.
2. If there is only a single standalone variable, try `AtomicInteger`, `AtomicLong`, or `AtomicReference` first.
3. If you need to access an existing field/array, consider `VarHandle` and identify its coordinate types.
4. Create the handle using a valid lookup; check access permissions and module boundaries.
5. Choose the access mode according to atomicity, visibility, and ordering requirements; do not use a weaker mode without proving correctness.
6. If an invariant spans multiple fields, use a lock or CAS on a state object instead of separate disjoint CAS calls.
7. Handle ABA, retries, contention, and call-site types.
8. Test with multiple threads and benchmark before making performance-driven decisions.

`VarHandle` fits when you need direct atomic access control over an existing field or array, or memory ordering that simple atomic holders cannot conveniently express. For a single standalone value, a specialized atomic class remains the clearer choice; for multi-variable invariants, use a synchronization mechanism protecting the entire state.