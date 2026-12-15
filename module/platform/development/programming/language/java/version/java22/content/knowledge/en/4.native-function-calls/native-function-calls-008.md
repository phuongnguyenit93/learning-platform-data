# Creating Upcall Stubs for Native Libraries to Call Back into Java

## What Is an Upcall?

When Java calls a function in a C/C++ library, that is a *downcall*. The reverse direction — native code calling a Java method — is called an *upcall*.

A native library might need a callback to report progress, handle events, request data from the application, or customize an operation. A classic example is the C library function `qsort`: it sorts an array while letting the caller supply a function that compares two elements. Java can implement that comparison function and pass it to `qsort` as a function pointer.

The Foreign Function & Memory API (FFM) provides `Linker.upcallStub(...)` to turn a Java `MethodHandle` into a function pointer that native code can invoke. The FFM API became standard in JDK 22 under JEP 454; the examples in this lesson use the stable API from JDK 22 onward without needing preview flags.

## Workflow

```text
Java code                         Native library
    |                                   |
    | 1. Create MethodHandle            |
    | 2. Describe signature via         |
    |    FunctionDescriptor             |
    |                                   |
    | 3. Linker.upcallStub(...)         |
    |---------------------------------->| function pointer
    |                                   |
    | 4. Call native function (downcall)|
    |---------------------------------->| qsort(..., callback)
    |                                   |
    |                         5. Native invokes callback
    |<----------------------------------|
    |                                   |
    | 6. JVM translates call into       |
    |    MethodHandle invocation        |
    |                                   |
    | 7. Java returns result            |
    |---------------------------------->| native continues
    |                                   |
    | 8. Native finishes                |
    |<----------------------------------|
```

`upcallStub` generates a small piece of intermediate code matching the platform ABI. The address of that stub acts as a native function pointer. When the library calls the pointer, the JVM converts the arguments per the ABI into the corresponding Java values and executes the registered `MethodHandle`.

## Three Required Components

| Component | Role |
|---|---|
| `MethodHandle` | Represents the Java method to be executed when native code invokes the callback. |
| `FunctionDescriptor` | Describes the function signature per ABI rules: return type and layout of each native parameter. |
| `Arena` | Manages the lifetime of the upcall stub. Closing the arena frees the stub and invalidates the function pointer. |

The primary method has the form:

```java
MemorySegment Linker.upcallStub(
        MethodHandle target,
        FunctionDescriptor function,
        Arena arena,
        Linker.Option... options);
```

The result is a `MemorySegment` of size 0 that holds the address of the upcall stub. This segment is passed to native code as a function pointer; do not read or write data through that segment.

The `MethodHandle` signature must be compatible with the Java types inferred from `FunctionDescriptor`. For example, `JAVA_INT` corresponds to `int`, while `ADDRESS` corresponds to `MemorySegment`. If an address has a target layout, the segment received inside the callback has size equal to `targetLayout.byteSize()`.

## Example: Using a Java Comparator with C's `qsort`

### Native Function to Call

The standard C function `qsort` has the signature:

```c
void qsort(
    void *base,
    size_t nmemb,
    size_t size,
    int (*compar)(const void *, const void *)
);
```

Its parameters are:

- `base`: address of the first element in the array.
- `nmemb`: number of elements.
- `size`: size of each element in bytes.
- `compar`: pointer to a comparison function for two elements. The function returns a negative number, 0, or a positive number depending on the ordering relation.

We will let `qsort` run the sorting algorithm in native code while writing the comparison function in Java.

### Writing the Java Callback

Each C `const void *` parameter points to an `int` integer. In FFM, pointers are represented by `MemorySegment`; `ValueLayout.ADDRESS.withTargetLayout(ValueLayout.JAVA_INT)` indicates that the address points to an `int` value.

```java
private static int compareInts(MemorySegment left, MemorySegment right) {
    int a = left.get(ValueLayout.JAVA_INT, 0L);
    int b = right.get(ValueLayout.JAVA_INT, 0L);
    return Integer.compare(a, b);
}
```

`Integer.compare` returns a negative number if `a` is less than `b`, 0 if equal, and a positive number if `a` is greater than `b`. This avoids `a - b` subtraction, which can overflow and cause the comparator to return an incorrect ordering.

### Describing the Callback Signature

```java
FunctionDescriptor comparatorDescriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.ADDRESS.withTargetLayout(ValueLayout.JAVA_INT),
        ValueLayout.ADDRESS.withTargetLayout(ValueLayout.JAVA_INT));
```

The descriptor models a C function returning `int` and taking two pointers to `int`. You can derive the corresponding `MethodType` directly from the descriptor to obtain the `MethodHandle`:

```java
MethodHandle comparatorHandle = MethodHandles.lookup().findStatic(
        QsortWithJavaComparator.class,
        "compareInts",
        comparatorDescriptor.toMethodType());
```

The inferred Java type is:

```java
int (MemorySegment, MemorySegment)
```

Because each address has target layout `JAVA_INT`, each `MemorySegment` passed into the callback can read an `int` value at offset `0L`. If you describe the parameter using only `ValueLayout.ADDRESS` without a target layout, the received segment has size 0; in that case, you cannot read data directly via `get` without supplying valid memory bounds through another mechanism.

### Creating the Upcall Stub and Calling `qsort`

Complete example:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.util.Arrays;

public class QsortWithJavaComparator {

    private static int compareInts(MemorySegment left, MemorySegment right) {
        int a = left.get(ValueLayout.JAVA_INT, 0L);
        int b = right.get(ValueLayout.JAVA_INT, 0L);
        return Integer.compare(a, b);
    }

    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        // qsort signature: void(void*, size_t, size_t, function pointer).
        // This example assumes a 64-bit ABI where size_t is represented by JAVA_LONG.
        MethodHandle qsort = linker.downcallHandle(
                linker.defaultLookup().findOrThrow("qsort"),
                FunctionDescriptor.ofVoid(
                        ValueLayout.ADDRESS,
                        ValueLayout.JAVA_LONG,
                        ValueLayout.JAVA_LONG,
                        ValueLayout.ADDRESS));

        // C callback signature: int(const int*, const int*).
        FunctionDescriptor comparatorDescriptor = FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.ADDRESS.withTargetLayout(ValueLayout.JAVA_INT),
                ValueLayout.ADDRESS.withTargetLayout(ValueLayout.JAVA_INT));

        MethodHandle comparatorHandle = MethodHandles.lookup().findStatic(
                QsortWithJavaComparator.class,
                "compareInts",
                comparatorDescriptor.toMethodType());

        int[] values = {9, 3, 7, 1, 4};

        // The stub and native array only need to live while qsort executes.
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment array = arena.allocateArray(ValueLayout.JAVA_INT, values);

            MemorySegment comparatorStub = linker.upcallStub(
                    comparatorHandle,
                    comparatorDescriptor,
                    arena);

            // Native qsort calls back into comparatorStub whenever it needs to compare.
            qsort.invokeExact(
                    array,
                    (long) values.length,
                    (long) ValueLayout.JAVA_INT.byteSize(),
                    comparatorStub);

            int[] sorted = array.toArray(ValueLayout.JAVA_INT);
            System.out.println(Arrays.toString(sorted));
        }
    }
}
```

Output:

```text
[1, 3, 4, 7, 9]
```

In this example, `qsort` is a downcall from Java to the C library. While `qsort` runs, it invokes the `comparatorStub` function pointer; that is an upcall from native code back into Java's `compareInts` method.

The sample uses `JAVA_LONG` for the two `size_t` parameters, matching a 64-bit ABI. If you need to support other ABIs, retrieve the canonical layout from `linker.canonicalLayouts().get("size_t")` instead of assuming every platform represents `size_t` as `long`.

## Running the Program and Granting Native Access

`Linker.upcallStub(...)` is a restricted method. In the example, `Linker.downcallHandle(...)` and `AddressLayout.withTargetLayout(...)` are also restricted methods. These methods allow interacting with code outside the JVM and can cause crashes or memory corruption if the ABI is declared incorrectly.

For applications running on the classpath, enable native access when launching:

```shell
javac QsortWithJavaComparator.java
java --enable-native-access=ALL-UNNAMED QsortWithJavaComparator
```

If the application runs as a named module, replace `ALL-UNNAMED` with the name of the module requiring native access:

```shell
java --module-path mods --enable-native-access=my.application --module my.application/com.example.Main
```

In JDK 24 and later, accessing restricted methods without native access enabled emits a warning by default and still permits execution under `warn` mode; `deny` mode throws `IllegalCallerException`. Explicitly enable permission for modules that genuinely need to call native code and test with `--illegal-native-access=deny` to uncover missing configurations. This is a native access permission, not a preview flag.

## Managing the Lifetime of an Upcall Stub

An upcall stub is allocated inside the `Arena` passed to `Linker.upcallStub`. When the arena closes, the stub's memory is freed and the function pointer becomes invalid.

In the `qsort` example, the callback is only invoked synchronously during the `qsort` call. Therefore, you can create the stub in `Arena.ofConfined()`, call `qsort`, read the result, and close the arena.

For libraries that register a callback to invoke later, stricter lifecycle management is required:

1. Create an arena whose lifetime spans the entire callback registration period.
2. Pass the function pointer to the native library and retain a reference to the stub/arena in the registration manager object.
3. When finished, instruct the native library to unregister the callback.
4. Wait for or confirm that no callbacks are still executing.
5. Only then close the arena.

Closing the arena while native code still holds and might invoke the function pointer can cause the program to jump into a freed stub region, resulting in undefined behavior or a JVM crash. Do not rely on the garbage collector to determine when it is safe to release a callback held by native code.

Choose an `Arena` based on lifetime and threading model:

| Arena | When Appropriate |
|---|---|
| `Arena.ofConfined()` | The callback is only used within a synchronous native call and processing stays on one thread, as in the `qsort` example. |
| `Arena.ofShared()` | The stub or related segments need to be accessed in a multithreaded design; the application must still synchronize shared data. |
| `Arena.ofAuto()` | Garbage-collector-managed lifetime is acceptable and explicit closing is unnecessary. You must keep a Java reference to the stub for as long as native code retains the function pointer; do not use this to replace callback unregistration. |
| `Arena.global()` | Only when the stub truly needs to live for the entire process lifetime; this arena cannot be closed. |

The arena controls the lifetime and access rights of segments tied to it. A shared arena does not automatically make a callback thread-safe, nor does it replace the native registration/unregistration protocol.

## Handling Exceptions Inside Callbacks

A Java method bound to an upcall stub **must not allow exceptions to escape**. Under the contract of `Linker.upcallStub`, if the target `MethodHandle` throws an exception when native code invokes the callback, the JVM terminates abruptly.

If a callback can fail, catch errors directly inside the Java method, record the error into a safe per-registration channel, and return a fallback value dictated by the C contract. After the native call completes, Java inspects the error state and rethrows or converts it into a Java exception on the calling side. For callbacks that can run concurrently, the error state must be thread-safe and should not use a single shared variable across unrelated registrations.

Example illustrating the handling pattern:

```java
import java.util.concurrent.atomic.AtomicReference;

private static final AtomicReference<Throwable> CALLBACK_FAILURE = new AtomicReference<>();

private static int compareInts(MemorySegment left, MemorySegment right) {
    try {
        int a = left.get(ValueLayout.JAVA_INT, 0L);
        int b = right.get(ValueLayout.JAVA_INT, 0L);
        return Integer.compare(a, b);
    } catch (Throwable failure) {
        CALLBACK_FAILURE.compareAndSet(null, failure);
        // 0 is the qsort comparator fallback in this example.
        return 0;
    }
}

private static void checkCallbackFailure() {
    Throwable failure = CALLBACK_FAILURE.getAndSet(null);
    if (failure != null) {
        throw new IllegalStateException("Java comparator failed", failure);
    }
}
```

Call `checkCallbackFailure()` right after `qsort` returns. This is an error-handling variant for a single `qsort` call at a time. In an application that may run multiple callbacks concurrently, create separate error state per registration and attach it to the `MethodHandle` by binding arguments or using an equivalent management mechanism. Parameter types, return type, and fallback value must match the native contract exactly; `return 0` cannot be used for every callback type.

## Common Errors

| Issue | Cause and Resolution |
|---|---|
| `IllegalCallerException` when creating stub | The module has not been granted native access. Add `--enable-native-access` for the appropriate module. |
| `IllegalArgumentException` when calling `upcallStub` | The `MethodHandle` signature is incompatible with `FunctionDescriptor`, or the descriptor is unsupported by the linker. Compare `target.type()` against `descriptor.toMethodType()` and check the ABI. |
| `IndexOutOfBoundsException` when reading pointer parameters | The address layout lacks an appropriate target layout, or the target layout describes the wrong data size. |
| `WrongThreadException` | A segment belonging to a confined arena is accessed from another thread. Use a shared arena when the access model truly requires multiple threads and synchronize data. |
| JVM crash or memory corruption | Function pointer called after the stub was freed, descriptor mismatched the native signature, or native code passed an invalid pointer. |
| JVM terminates when callback fails | An exception escaped the target method handle. Catch and handle errors inside the callback. |

## Limits and Safety Principles

- **Describe the ABI accurately.** Return type, parameter order, layouts, alignment, pointer types, and calling convention must match the actual C declaration. The linker cannot fully verify that a function pointer passed to native code has the right type.
- **Keep the stub alive long enough.** Native code must not retain the function pointer after the arena has closed. For long-lived registered callbacks, unregister and wait for running callbacks to finish before closing the arena.
- **Do not throw exceptions across the native boundary.** All errors must be caught and conveyed via status or an error channel designed by the application.
- **Do not return expired pointers.** If a callback returns a `MemorySegment` as an address, the memory that address points to must remain valid after the callback finishes per the native contract.
- **Avoid unexpected deadlocks and reentrancy.** The native library might invoke the callback while holding internal locks. Keep callbacks brief and avoid calling back into APIs that could contend on the same resources or re-enter the library in unsupported ways.
- **Verify library version and ABI.** Having the same function name does not guarantee the same signature across library versions or platforms.

## When Should You Use an Upcall Stub?

An upcall stub is appropriate when a native API requires an application-supplied function pointer, such as:

- Comparators or predicates for native algorithms like `qsort`.
- Progress or event callbacks from C/C++ libraries.
- Data-processing functions invoked by a native framework according to a defined protocol.
- Registering callbacks for an event loop, device library, or OS API.

If the library only needs to receive a data region or return a result directly, a regular downcall may suffice. When a callback is needed, clearly establish who owns the function pointer, whether the callback is synchronous or asynchronous, which thread it executes on, and when it can be unregistered. Those details dictate how the arena is created and how Java state is managed.

## References

- [JEP 454 — Foreign Function & Memory API (JDK 22)](https://openjdk.org/jeps/454)
- [Java SE 27 API — `Linker.upcallStub`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html)
- [Java SE 27 API — `FunctionDescriptor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
- [Java SE 27 API — `AddressLayout.withTargetLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/AddressLayout.html)
- [Oracle Java 27 Core Libraries Guide — Upcalls: Passing Java Code as a Function Pointer to a Foreign Function](https://docs.oracle.com/en/java/javase/27/core/upcalls-passing-java-code-function-pointer-foreign-function.html)
- [Oracle Java 27 Core Libraries Guide — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
