# Callback Lifetimes, Multithreaded Access, and Preventing Exceptions from Escaping the Native Boundary

The Foreign Function & Memory API (FFM) lets native code call back into a Java method via an *upcall stub*. This is how callbacks are implemented when calling C/C++ libraries: Java creates a function pointer representing a method handle, then passes that pointer to the native function. The callback may be invoked immediately during a synchronous downcall or stored by the native library to be invoked later.

Callbacks introduce three safety responsibilities that must be managed together:

- **Lifetime:** the upcall stub and the data the callback uses must remain valid for the entire duration native code might invoke the callback.
- **Multithreaded access:** the native library may invoke the callback from another thread or concurrently from multiple threads; Java code must follow the library's threading contract.
- **Exceptions:** exceptions must never escape a method handle invoked through an upcall stub. Under the FFM contract, if the target throws an exception, the JVM may terminate abruptly.

The examples in this lesson use the Foreign Function & Memory API finalized in JDK 22 (`java.lang.foreign`). They do not use old incubator or preview APIs.

## 1. What Is an Upcall?

A *downcall* occurs when Java calls a native function. An *upcall* occurs when a native function calls back into Java. FFM builds the bridge for this reverse direction using `Linker.upcallStub`.

To create a stub, three components are needed:

1. **Method handle:** represents the Java method that will handle the callback.
2. **Function descriptor:** accurately describes the return type and parameters according to the native ABI.
3. **Arena:** manages the lifetime of the memory holding the upcall stub.

For example, if a C library declares a callback as:

```c
typedef int (*value_callback)(int value);
```

then the corresponding descriptor in Java is:

```java
FunctionDescriptor callbackDescriptor = FunctionDescriptor.of(
        ValueLayout.JAVA_INT,
        ValueLayout.JAVA_INT);
```

`JAVA_INT` maps Java's `int` type to the corresponding C integer type on the ABI supported by the linker. When a callback takes a pointer, the parameter layout is typically `ValueLayout.ADDRESS`, whose Java carrier is `MemorySegment`. You must verify the actual C declaration, data type sizes, and platform ABI; do not infer signatures from function names alone.

## 2. Creating an Upcall Stub and Keeping Signatures Consistent

The following example creates a method handle for a Java method with signature `int onValue(int value)`, then creates an upcall stub from the corresponding descriptor:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class SimpleCallback {
    private static final FunctionDescriptor CALLBACK_DESCRIPTOR =
            FunctionDescriptor.of(
                    ValueLayout.JAVA_INT,
                    ValueLayout.JAVA_INT);

    private static final MethodHandle CALLBACK;

    static {
        try {
            CALLBACK = MethodHandles.lookup().findStatic(
                    SimpleCallback.class,
                    "onValue",
                    MethodType.methodType(int.class, int.class));
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private static int onValue(int value) {
        return value * 2;
    }

    public static MemorySegment createStub(Arena arena) {
        return Linker.nativeLinker().upcallStub(
                CALLBACK,
                CALLBACK_DESCRIPTOR,
                arena);
    }
}
```

The method handle's type must be compatible with the type inferred from `FunctionDescriptor`. If C expects `int (*)(int)` but Java creates a stub with a different return type or parameter types, the call may fail or cause undefined behavior at the native boundary. `upcallStub` is a restricted method; the application must enable native access for the module calling the API, such as `--enable-native-access=ALL-UNNAMED` when running on the classpath.

`upcallStub` returns a `MemorySegment` of size 0 whose address is the native function pointer. Pass this segment directly to a downcall handle with an `ADDRESS` parameter; do not read or write bytes through that segment as if it were a regular buffer.

## 3. Lifetimes of Callbacks and Upcall Stubs

An upcall stub is tied to the arena passed into `Linker.upcallStub`. When the arena closes, the stub's memory is freed and the pointer becomes invalid. Any native code still holding that pointer could jump into freed memory, leading to severe errors or a JVM crash.

For callbacks invoked only synchronously within a single downcall, the arena can be short-lived:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment callbackStub = SimpleCallback.createStub(arena);

    // Call the native function synchronously and pass callbackStub to it.
    // The native function must complete all callbacks before the downcall returns.
    invokeNativeOperation(callbackStub);
}
```

This is the same pattern as the comparator callback invoked by `qsort` during sorting. Only after the downcall finishes and the native function no longer retains or uses the pointer can the arena be safely closed.

Asynchronous callbacks have longer lifetimes. For example, a library registers a callback and later invokes it on its own worker threads. In that case, you cannot close the arena right after the registration function returns. The management workflow must include these steps:

1. Create the arena and upcall stub.
2. Register the stub with the native library.
3. Keep the arena alive for the entire duration the native library is allowed to invoke the callback.
4. Instruct the native library to stop emitting callbacks and unregister.
5. Wait for in-flight callbacks to finish, or use a native API that guarantees unregistration drains all running callbacks.
6. Close the arena only after ensuring no further calls can start or are still running.

The pattern below illustrates the lifecycle order. `registerCallback`, `unregisterCallback`, `awaitNativeWork`, and `awaitCallbacksToFinish` represent downcalls or synchronization mechanisms provided by the native library, not built-in FFM methods:

```java
try (Arena callbackArena = Arena.ofShared()) {
    MemorySegment callbackStub = SimpleCallback.createStub(callbackArena);

    registerCallback(callbackStub);
    try {
        awaitNativeWork();
    } finally {
        unregisterCallback(callbackStub);
        // Must wait for running callbacks to finish before exiting the arena.
        awaitCallbacksToFinish();
    }
}
```

Simply calling an `unregister` function may not be enough. Some libraries only prevent new callbacks, while callbacks already queued may still execute. Read the native API's contract to know whether unregistration waits for active callbacks. If not, you must have a drain, join, or equivalent step.

Any other memory regions used by the callback, such as context pointers, buffers, or native structs, must also remain valid for the same duration. Keeping the stub alive while freeing the context prematurely is still a lifetime bug.

## 4. Callbacks Can Run on Multiple Threads

Do not assume a callback always executes on the thread that registered it. With synchronous callbacks like `qsort`, the callback typically runs on the downcall's execution thread. With asynchronous APIs, the native library may invoke the callback from its own native thread, or concurrently from multiple threads. The exact rules depend on the library's contract.

This affects both arenas and Java state:

- `Arena.ofConfined()` restricts segment access to the thread that created the arena. It suits data used only within a single synchronous task on the owning thread. If a callback from another thread needs to read or write a segment belonging to a confined arena, the operation can throw `WrongThreadException`.
- `Arena.ofShared()` allows segment access from multiple threads and can be closed from another thread. It is typically the right choice for buffers/contexts shared by asynchronous callbacks. However, you must still wait for callbacks to finish before closing the arena.
- A shared arena does not automatically make Java objects or native data thread-safe. If callbacks update shared state concurrently, the application needs synchronization via locks, atomics, or concurrent data structures.

For example, a callback that may be invoked concurrently should use state that supports concurrent access:

```java
import java.util.concurrent.atomic.LongAdder;

public final class ConcurrentCallbackState {
    private static final LongAdder CALLBACK_COUNT = new LongAdder();

    private static int onValue(int value) {
        CALLBACK_COUNT.increment();
        return value * 2;
    }

    public static long callbackCount() {
        return CALLBACK_COUNT.sum();
    }
}
```

`LongAdder` fits counters updated concurrently from multiple threads. For state with dependencies across multiple fields, use locks or a suitable synchronization construct rather than relying on callbacks appearing sequential during testing.

Beyond concurrency, account for *reentrancy*: a callback may call back into a native function, and that native function may invoke the callback again before the initial callback finishes. Avoid holding locks across native calls if native code can call back into Java and require the same lock; such designs easily cause deadlocks.

## 5. Never Let Exceptions Escape the Native Boundary

The target method handle of an upcall stub must not throw exceptions. The API documentation explicitly states that if the target throws an exception, the JVM terminates abruptly. This differs from normal Java method calls: the native caller has no Java exception mechanism to catch and process that exception.

Therefore, callbacks should catch errors themselves, record them in a thread-safe manner, and return a value within the callback's contract. The example below uses a concurrent queue to store failures from multiple callback threads:

```java
import java.util.concurrent.ConcurrentLinkedQueue;

public final class SafeCallback {
    private static final int CALLBACK_ERROR = -1;
    private static final ConcurrentLinkedQueue<Throwable> FAILURES =
            new ConcurrentLinkedQueue<>();

    private static int onValue(int value) {
        try {
            return processValue(value);
        } catch (Throwable failure) {
            FAILURES.add(failure);
            return CALLBACK_ERROR;
        }
    }

    public static void checkCallbackFailures() {
        Throwable failure = FAILURES.poll();
        if (failure != null) {
            throw new IllegalStateException(
                    "Native callback failed", failure);
        }
    }

    private static int processValue(int value) {
        return Math.multiplyExact(value, 2);
    }
}
```

`CALLBACK_ERROR` is valid only if the native protocol reserves that value to signal failure. If there is no special return value, store the error in a queue or separate result state and let Java inspect it once the native operation finishes. Never rethrow exceptions from `onValue`.

After the downcall finishes and callbacks have drained, Java code can call `checkCallbackFailures()` to handle errors in normal Java control flow. For long-lived callbacks, design an error reporting channel, an unregistration policy, and a way to forward errors to a coordinating thread. Even when catching `Throwable` at the callback boundary to prevent escaping exceptions, the application should still classify errors and decide how to react on the Java side; recording an error does not mean every error can be ignored.

You can use `MethodHandles.catchException` to wrap a method handle and route exceptions to a handler with the same matching return type. Whether using a combinator or direct `try`/`catch`, the ultimate requirement is that the target passed to `upcallStub` never lets an exception escape.

## 6. Common Design Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Closing the arena immediately after registering the callback | Native code invokes a freed upcall stub. | Keep the arena alive until unregistered and all callbacks have completed. |
| Unregistering without waiting for running callbacks | A callback may continue using the stub or context while the arena closes. | Use drain/join mechanisms or synchronization guarantees provided by the native API. |
| Using a confined arena's segment in a callback from another thread | May encounter `WrongThreadException`. | Use a shared arena for data needing cross-thread access or transfer data under proper ownership rules. |
| Assuming the native library invokes callbacks sequentially | Race conditions when multiple callbacks update shared state. | Design callbacks to be thread-safe per the library's concurrency contract. |
| Letting an exception escape the callback | The JVM may terminate abruptly. | Catch errors at the callback boundary, record them, and return a result per the native protocol. |
| Descriptor does not match the native declaration | Wrong calling convention, bad data, or JVM crash. | Verify the ABI, parameter types, return type, and layouts before creating the stub. |
| Holding locks while calling native code that may call back | Deadlocks or hard-to-control reentrancy. | Minimize lock-held regions and avoid calling native code while holding locks needed by callbacks. |

## 7. Callback Implementation Checklist

- Verify that the C signature and `FunctionDescriptor` match the target ABI exactly.
- Create a method handle with a type compatible with the descriptor.
- Use `Linker.upcallStub` and enable native access for the module calling the restricted method.
- Choose an arena based on how long native code retains the callback and which threads may invoke it.
- Keep the stub and any related context/buffers alive until after the final callback.
- Unregister the callback and wait for running callbacks to complete before closing the arena.
- Design Java state safely when callbacks are concurrent or reentrant.
- Catch all exceptions at the callback target; propagate errors via return codes or a separate error channel.
- Process recorded errors after returning to Java control flow.

Native callbacks form both a resource boundary and an execution boundary. When an application manages the upcall stub's lifetime properly, identifies which threads can invoke the callback, and blocks exceptions right at the target method handle, calling back from native code into Java becomes predictable and safe.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API finalized in JDK 22.
- [Linker, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html) — `upcallStub`, callback signatures, lifetimes, and exception requirements.
- [Arena, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html) — confined/shared arenas and lifecycle management.
- [Upcalls: Passing Java Code as a Function Pointer to a Foreign Function](https://docs.oracle.com/en/java/javase/25/core/upcalls-passing-java-code-function-pointer-foreign-function.html) — upcall examples and passing callbacks to native functions.
- [Linker, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Linker.html) — reference for current API and safety limits of upcall stubs.
