# Buffer Passing, Data Copying, and Resource Ownership

When Java calls native code via JNI, both sides must agree on where data resides, who is allowed to read/write it, how long the memory region remains valid, and who is responsible for freeing it. A JNI call may pass a `byte[]`, copy a data range into a native buffer, access a `DirectByteBuffer`, or wrap a native allocation as a Java `ByteBuffer`. These choices differ in copy cost, memory relocatability, lifetime, and ownership.

Common bugs are not limited to excessive copying. A native pointer may be used after a Java array has already been released; native code may hold the address of a direct buffer after the object is no longer reachable; Java may call `close()` while native code is still using the memory region; or both Java and C may free the same allocation. Such bugs lead to use-after-free, double-free, data corruption, off-heap crashes, or hard-to-trace memory leaks.

This lesson belongs to the **JNI and native code** chapter of the `RUNTIME_JVM_RUNTIME` module. The module explores JVM internals from execution, memory models, and GC to threads and resource management; this lesson focuses on passing buffers safely, understanding when JNI copies data, managing native allocations, and designing explicit ownership.

After this lesson, you will be able to:

- Choose between `Get/ReleaseByteArrayElements`, `Get/SetByteArrayRegion`, and direct buffers.
- Explain why `GetByteArrayElements` may pin or copy and must be properly released.
- Distinguish the release modes `0`, `JNI_COMMIT`, and `JNI_ABORT`.
- Use `GetPrimitiveArrayCritical` within its strict limits and avoid holding critical sections for long durations.
- Access `ByteBuffer.allocateDirect()` via `GetDirectBufferAddress` and `GetDirectBufferCapacity`.
- Understand that `NewDirectByteBuffer` only creates a Java view and does not automatically transfer ownership of native memory.
- Design safe ownership, lifetime, close/release, and native pointer handling.
- Avoid use-after-free, double-free, leaks, stale pointers, and races when Java and native code share buffers.
- Choose copy, zero-copy, or pooling based on workload and actual measurements.
- Test and diagnose JNI issues using JFR, NMT, sanitizers, and native debugging tools.

## 1. Four Questions You Must Answer When Passing Buffers Over JNI

Before choosing a JNI API, determine:

1. **Memory location:** does the data reside on the Java heap or in native memory?
2. **Copy semantics:** might JNI create a copy, or does native code access the same memory region?
3. **Lifetime:** until what point are pointers/references valid?
4. **Ownership:** which component is responsible for freeing the allocation?

A well-designed API documents these rules explicitly. Callers should never have to guess whether a pointer remains valid after a method returns or who must call `free()`.

### 1.1. Common Data Passing Approaches

| Passing Mechanism | Primary Memory | Copy Behavior | Who Manages Lifetime? |
|---|---|---|---|
| `byte[]` + `GetByteArrayElements` | Java heap or temporary native copy | JVM may pin or copy | JNI caller must call `ReleaseByteArrayElements` before ending the pointer-use scope. |
| `byte[]` + `Get/SetByteArrayRegion` | Java heap and native scratch buffer | Explicit range copy | Native code manages the scratch buffer; Java array is managed by GC. |
| `ByteBuffer.allocateDirect()` | Native/direct memory managed by JVM | Directly accessible via JNI | Java/JVM manages the buffer; native code only borrows the pointer within a guaranteed lifetime. |
| `NewDirectByteBuffer()` | Native memory allocated by native code | No payload copy when creating the view | The native owner must keep the memory alive and free it at the proper time. |

"Zero-copy" usually describes a data path that avoids making an extra payload copy at a specific boundary. It does not mean there are zero metadata, wrappers, synchronization, cache effects, or copies in other I/O layers.

## 2. Passing Java Primitive Arrays with `GetByteArrayElements`

JNI provides `GetByteArrayElements()` to obtain a pointer to the elements of a Java `byte[]`. The JVM may return a direct pointer to the array after pinning it, or allocate a native copy and return a pointer to that copy. Applications must never assume the JVM always picks one specific strategy.

Java example:

```java
public final class ArrayOps {
    static {
        System.loadLibrary("arrayops");
    }

    public static native void xorInPlace(byte[] data, byte key);
}
```

Native C:

```c
#include <jni.h>

JNIEXPORT void JNICALL
Java_ArrayOps_xorInPlace(JNIEnv *env, jclass type,
                         jbyteArray data, jbyte key) {
    if (data == NULL) {
        return; /* Java caller should validate null before invoking. */
    }

    jboolean is_copy = JNI_FALSE;
    jbyte *elements = (*env)->GetByteArrayElements(env, data, &is_copy);
    if (elements == NULL) {
        return; /* Usually there is a pending exception, e.g., OutOfMemoryError. */
    }

    jsize length = (*env)->GetArrayLength(env, data);
    for (jsize i = 0; i < length; i++) {
        elements[i] = (jbyte) (elements[i] ^ key);
    }

    (*env)->ReleaseByteArrayElements(env, data, elements, 0);
}
```

`ReleaseByteArrayElements(..., 0)` instructs the JVM to copy contents back to the Java array if it made a copy, and then free the copy or unpin the array according to the implementation. Because the code modifies the data, mode `0` is the right choice.

### 2.1. Why Must You Release?

Under the JNI contract, the returned pointer is valid only between `GetByteArrayElements` and `ReleaseByteArrayElements`. After release:

- Do not dereference the pointer again.
- Do not store the pointer in global/static state for later calls.
- Do not pass the pointer to a background thread and return from the JNI method before the background work finishes.
- Do not call release a second time on the same pointer.

If the JVM pinned the array, failing to release can prevent the object from moving and impact GC. If the JVM copied the array, failing to release leaks the native buffer.

### 2.2. What Does `isCopy` Mean?

The `isCopy` parameter can report whether JNI returned a copy. It is useful for diagnostics, but you must not write correctness logic that depends on whether the JVM chose to pin or copy. Code must be correct in both cases.

### 2.3. Reading Data Without Modifying the Array

If native code only reads data, it can release with `JNI_ABORT`:

```c
jbyte *elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    return;
}

long checksum = 0;
jsize length = (*env)->GetArrayLength(env, data);
for (jsize i = 0; i < length; i++) {
    checksum += (unsigned char) elements[i];
}

(*env)->ReleaseByteArrayElements(env, data, elements, JNI_ABORT);
```

For a copy, `JNI_ABORT` discards changes on the copy and frees it without copying back. If the JVM pinned the array directly, any writes made directly into the Java array cannot be "undone" by `JNI_ABORT`. Therefore, only use this mode when native code genuinely performs no writes that need discarding.

## 3. Release Modes: `0`, `JNI_COMMIT`, `JNI_ABORT`

`ReleaseByteArrayElements` and corresponding primitive array release functions accept a mode:

| Mode | If JNI Copied the Array | If JNI Pinned the Array |
|---|---|---|
| `0` | Copies data back to the Java array and frees the copy. | Unpins and finishes access. |
| `JNI_COMMIT` | Copies data back to the Java array without freeing the copy; a final release is still required. | Has no separate copy effect; the pointer must still be released afterward. |
| `JNI_ABORT` | Discards changes on the copy and frees the copy. | Unpins; writes made directly are not rolled back. |

### 3.1. Using `JNI_COMMIT` Properly

`JNI_COMMIT` is not a final release mode for a copied buffer. If you commit while keeping the pointer, you must still call `ReleaseByteArrayElements` again with an appropriate mode to end the access region.

Conceptual example:

```c
jbyte *elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    return;
}

/* Update part of the data. */
elements[0] = 42;
(*env)->ReleaseByteArrayElements(env, data, elements, JNI_COMMIT);

/* Can continue using pointer since JNI_COMMIT has not freed the copy. */
/* ... */

(*env)->ReleaseByteArrayElements(env, data, elements, 0);
```

Do not use `JNI_COMMIT` merely thinking it is "safer." If you only need a single read or write pass, `0` or `JNI_ABORT` is simpler and reduces the risk of forgetting the final release.

## 4. Explicit Copying with `Get/SetByteArrayRegion`

If you need an independent native buffer or only process a slice of an array, region APIs make copy semantics explicit:

- `GetByteArrayRegion`: copies a range from a Java array into caller-supplied native memory.
- `SetByteArrayRegion`: copies a range from native memory back into a Java array.

Example:

```c
#include <jni.h>
#include <stdlib.h>

JNIEXPORT void JNICALL
Java_ArrayOps_invertRegion(JNIEnv *env, jclass type,
                           jbyteArray data, jint offset, jint count) {
    if (data == NULL || offset < 0 || count < 0) {
        return;
    }

    jsize length = (*env)->GetArrayLength(env, data);
    if (offset > length || count > length - offset) {
        jclass ex = (*env)->FindClass(env, "java/lang/IndexOutOfBoundsException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Invalid array range");
        }
        return;
    }

    if (count == 0) {
        return;
    }

    jbyte *scratch = (jbyte *) malloc((size_t) count);
    if (scratch == NULL) {
        jclass ex = (*env)->FindClass(env, "java/lang/OutOfMemoryError");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Native scratch allocation failed");
        }
        return;
    }

    (*env)->GetByteArrayRegion(env, data, offset, count, scratch);
    if (!(*env)->ExceptionCheck(env)) {
        for (jint i = 0; i < count; i++) {
            scratch[i] = (jbyte) ~scratch[i];
        }
        (*env)->SetByteArrayRegion(env, data, offset, count, scratch);
    }

    free(scratch);
}
```

Region calls perform bounds checks per the JNI contract and can leave a pending exception. Code must check for exceptions before using results. Any scratch buffer allocated by native code must be freed via `free()` on every exit path after successful allocation.

### 4.1. When Are Region APIs Appropriate?

- Only a small slice of an array needs processing.
- You want explicit copy semantics independent of JVM pin/copy heuristics.
- Native code needs its own scratch buffer during synchronous processing.
- You do not want to keep a Java array pinned across a long processing step.

The trade-off is that copying consumes CPU and memory bandwidth. For small payloads or partial ranges, clarity and avoiding long pinning can outweigh copy avoidance.

## 5. `GetPrimitiveArrayCritical`: Restricted Critical Access

JNI provides `GetPrimitiveArrayCritical` and `ReleasePrimitiveArrayCritical` for certain primitive array access paths. Depending on implementation, the JVM may return a direct pointer or a copy. This API is designed for very brief critical regions where the JVM may restrict certain GC activities or pin objects.

Example:

```c
/* Assume data is a valid jbyteArray; fetch length before the critical region. */
jsize length = (*env)->GetArrayLength(env, data);
if ((*env)->ExceptionCheck(env)) {
    return;
}

jboolean is_copy = JNI_FALSE;
jbyte *bytes = (jbyte *) (*env)->GetPrimitiveArrayCritical(
        env, data, &is_copy);
if (bytes == NULL) {
    return;
}

/* Perform only short computation; do not block or call other JNI APIs. */
for (jsize i = 0; i < length; i++) {
    bytes[i] = (jbyte) (bytes[i] + 1);
}

(*env)->ReleasePrimitiveArrayCritical(env, data, bytes, 0);
```

Inside a critical region:

- Do not call other JNI functions, except for cases explicitly allowed by the JNI specification.
- Do not call code that can block, wait on I/O, hold locks long, or wait on other threads.
- Do not perform long or unbounded work.
- Always call `ReleasePrimitiveArrayCritical` as soon as possible.
- Never retain the pointer after release.

Critical access can interfere with GC progress. Never use it as a general-purpose technique to get a "zero-copy array" across an entire long-running task.

## 6. Java-Owned Direct Buffers

`ByteBuffer.allocateDirect()` creates a direct buffer with off-heap backing memory according to the JVM implementation. Java still manages the `ByteBuffer` object and the lifecycle of its backing memory. JNI can obtain the memory address via `GetDirectBufferAddress` and its capacity via `GetDirectBufferCapacity`.

Java:

```java
import java.nio.ByteBuffer;

public final class DirectOps {
    static {
        System.loadLibrary("directops");
    }

    private static native void invert(ByteBuffer buffer, int offset, int length);

    public static void run() {
        ByteBuffer buffer = ByteBuffer.allocateDirect(4096);
        buffer.position(128);
        buffer.limit(1024);

        int offset = buffer.position();
        int length = buffer.remaining();
        invert(buffer, offset, length);
    }
}
```

Native C:

```c
#include <jni.h>

JNIEXPORT void JNICALL
Java_DirectOps_invert(JNIEnv *env, jclass type,
                      jobject buffer, jint offset, jint length) {
    void *base = (*env)->GetDirectBufferAddress(env, buffer);
    jlong capacity = (*env)->GetDirectBufferCapacity(env, buffer);

    if (base == NULL || capacity < 0) {
        jclass ex = (*env)->FindClass(env, "java/lang/IllegalArgumentException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "A supported direct ByteBuffer is required");
        }
        return;
    }

    if (offset < 0 || length < 0 || (jlong) offset > capacity
            || (jlong) length > capacity - (jlong) offset) {
        jclass ex = (*env)->FindClass(env, "java/lang/IndexOutOfBoundsException");
        if (ex != NULL) {
            (*env)->ThrowNew(env, ex, "Invalid direct buffer range");
        }
        return;
    }

    jbyte *bytes = (jbyte *) base + offset;
    for (jint i = 0; i < length; i++) {
        bytes[i] = (jbyte) ~bytes[i];
    }
}
```

`GetDirectBufferAddress` returns the starting address of the direct buffer's memory region; JNI does not automatically apply Java's `position()` or `limit()` to the pointer. Therefore, code passes `offset` and `length` explicitly and validates them against `capacity`. Another option is creating a `slice()` on the Java side so the view starts at the desired region, though native code must still validate capacity and length.

### 6.1. Lifetime of Java-Owned Direct Buffers

During a synchronous JNI call, the `buffer` parameter keeps the Java object reachable for as long as the native method executes. Native code should only borrow the pointer for that call and not retain it after returning.

If native code needs to use the pointer after the JNI method returns, it must establish a different lifetime contract: keep a global reference to the Java buffer or use an explicit owner/lease, coordinate `close`, and ensure backing memory is not freed while a native worker is accessing it. Storing `void *` alone does not keep the Java object alive.

Never call `free()` on a pointer obtained from `GetDirectBufferAddress` for a buffer created via `ByteBuffer.allocateDirect()`. The JVM manages that backing memory.

### 6.2. Direct Buffers Are Not Automatically Faster

Direct buffers are useful when native I/O or native libraries can access the memory region directly. However, they carry allocation overhead, native memory pressure, lifecycle complexity, and may still require copying in other layers. For small or single-use payloads, `byte[]` can be simpler and faster.

## 7. `position`, `limit`, `capacity`, and Native Memory Regions

A Java `ByteBuffer` has three key attributes:

- `capacity`: total size of the buffer.
- `position`: current read/write starting index.
- `limit`: upper boundary of the active read/write window.

JNI direct-buffer functions provide the base address and capacity; they do not automatically translate `position`/`limit` into offset and length for native code.

For example, if `position=128` and `limit=1024`, the remaining data window has offset `128` and length `896`. Native code needs to receive both values, or Java must create a view:

```java
ByteBuffer window = buffer.slice();
nativeProcess(window, window.remaining());
```

`slice()` creates a view sharing backing memory with the original buffer, starting at the current position and having capacity equal to the remaining bytes. It does not copy the payload. When native code accesses the view, the pointer and capacity corresponding to that view are passed.

`duplicate()` also shares content while maintaining independent position/limit. `asReadOnlyBuffer()` creates a read-only view in the Java API; a native pointer is not automatically constrained to read-only just because the Java view is read-only. If native code has write access to the pointer, it can modify backing memory; access constraints must be enforced in the native API.

## 8. `NewDirectByteBuffer`: Wrapping Native Memory as a Java View

`NewDirectByteBuffer()` creates a Java direct `ByteBuffer` view over an existing memory region. It neither copies the payload nor transfers ownership of the native allocation to Java.

Native C:

```c
#include <jni.h>
#include <stdint.h>
#include <stdlib.h>

JNIEXPORT jobject JNICALL
Java_NativeRegion_wrap(JNIEnv *env, jclass type,
                       jlong address, jlong capacity) {
    if (address == 0 || capacity < 0) {
        return NULL;
    }

    void *memory = (void *) (intptr_t) address;
    return (*env)->NewDirectByteBuffer(env, memory, capacity);
}
```

Java can use the buffer like any direct `ByteBuffer`, yet the native owner must still keep the memory alive until no Java view or native consumer uses it.

### 8.1. Who Frees the Memory?

If native code allocated the memory with `malloc()`, the native owner must normally release it with `free()` exactly once. Creating a `ByteBuffer` view does not make `free()` automatic, nor does it teach Java GC how to release arbitrary allocations.

If the memory was allocated by another native API, you must use that API's paired release function; do not substitute `free()` unless the contract permits it.

### 8.2. Never Free While a Java View Is Still in Use

If the native owner calls `free()` while a Java `ByteBuffer` is still being read or written, Java may access freed memory. The result is memory corruption or a process crash; GC cannot repair this bug.

Conversely, if the native owner never releases the allocation, the memory leaks even after the Java wrapper becomes unreachable.

## 9. Ownership Models for Native Memory

Every API sharing native buffers should explicitly adopt one of these models:

| Model | Owner | What Can the Other Side Do? | Release Rule |
|---|---|---|---|
| Java-owned | JVM/Java direct buffer | Native borrows pointer during call or protected lease. | Never call `free()` from native code. |
| Native-owned | Native component | Java holds a view/handle to access it. | Native owner releases once after all consumers finish. |
| Caller-owned | Allocating caller | API receives buffer for synchronous use or under a lease. | Caller releases after API completes. |
| Transferred ownership | Recipient after transfer point | Sender stops using or releasing it. | Recipient is responsible for releasing per contract. |
| Shared reference-counted | An owner/manager tracking multiple consumers | Consumers acquire/release leases. | Free when reference/lease count reaches 0 and no operations are active. |

Avoid ambiguous "either side may free" designs. If ownership is transferred, the transfer point must be explicit and no old aliases may remain active under the previous contract.

### 9.1. Ownership and Lifetime Are Related but Distinct Concepts

Ownership designates the component responsible for releasing memory. Lifetime is the time span during which the memory region remains valid. A Java object may still be reachable after the native allocation was freed; conversely, a native allocation may persist even after the Java wrapper becomes unreachable.

Therefore, GC reachability alone is insufficient to determine whether a native pointer is valid. An explicit lifetime protocol is required.

## 10. `AutoCloseable` Wrapper Example for Native-Owned Memory

The following example demonstrates wrapping a native allocation in a direct `ByteBuffer`. The wrapper keeps the view private, exposes synchronized operations, and releases memory via `close()`. `Cleaner` acts only as a fallback if the caller forgets to close; the primary path remains explicit closing.

Java (placed in the default package so JNI symbol names in the C example remain concise):

```java
import java.lang.ref.Cleaner;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.atomic.AtomicLong;

public final class NativeRegion implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    static {
        System.loadLibrary("nativeregion");
    }

    private static final class Releaser implements Runnable {
        private final AtomicLong address;

        Releaser(long address) {
            this.address = new AtomicLong(address);
        }

        long address() {
            return address.get();
        }

        @Override
        public void run() {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                free0(value);
            }
        }
    }

    private final Releaser releaser;
    private final Cleaner.Cleanable cleanable;
    private final ByteBuffer view;
    private final int capacity;

    public NativeRegion(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        long address = allocate0(capacity);
        if (address == 0L) {
            throw new OutOfMemoryError("Native allocation failed");
        }

        ByteBuffer buffer = wrap0(address, capacity);
        if (buffer == null) {
            /* wrap0 frees the allocation itself if view creation fails. */
            throw new IllegalStateException("Cannot create direct ByteBuffer view");
        }

        this.releaser = new Releaser(address);
        this.cleanable = CLEANER.register(this, releaser);
        this.view = buffer.order(ByteOrder.nativeOrder());
        this.capacity = capacity;
    }

    private void ensureOpen() {
        if (releaser.address() == 0L) {
            throw new IllegalStateException("NativeRegion is closed");
        }
    }

    public synchronized void fill(byte value) {
        ensureOpen();
        fill0(releaser.address(), capacity, value);
    }

    public synchronized byte get(int index) {
        ensureOpen();
        return view.get(index);
    }

    public synchronized void put(int index, byte value) {
        ensureOpen();
        view.put(index, value);
    }

    @Override
    public synchronized void close() {
        cleanable.clean();
    }

    private static native long allocate0(long bytes);
    private static native ByteBuffer wrap0(long address, long bytes);
    private static native void fill0(long address, long bytes, byte value);
    private static native void free0(long address);
}
```

Native C (JNI symbols matching the class in the default package):

```c
#include <jni.h>
#include <stdint.h>
#include <stdlib.h>

JNIEXPORT jlong JNICALL
Java_NativeRegion_allocate0(JNIEnv *env, jclass type, jlong bytes) {
    if (bytes <= 0 || (uint64_t) bytes > (uint64_t) SIZE_MAX) {
        return 0;
    }

    void *memory = malloc((size_t) bytes);
    return (jlong) (intptr_t) memory;
}

JNIEXPORT jobject JNICALL
Java_NativeRegion_wrap0(JNIEnv *env, jclass type,
                        jlong address, jlong bytes) {
    if (address == 0 || bytes <= 0) {
        return NULL;
    }
    void *memory = (void *) (intptr_t) address;
    jobject buffer = (*env)->NewDirectByteBuffer(env, memory, bytes);
    if (buffer == NULL) {
        /* Ownership transferred into wrap0; failure path must free once. */
        free(memory);
    }
    return buffer;
}

JNIEXPORT void JNICALL
Java_NativeRegion_fill0(JNIEnv *env, jclass type,
                        jlong address, jlong bytes, jbyte value) {
    if (address == 0 || bytes < 0) {
        return;
    }

    jbyte *memory = (jbyte *) (intptr_t) address;
    for (jlong i = 0; i < bytes; i++) {
        memory[i] = value;
    }
}

JNIEXPORT void JNICALL
Java_NativeRegion_free0(JNIEnv *env, jclass type, jlong address) {
    if (address != 0) {
        free((void *) (intptr_t) address);
    }
}
```

In this wrapper, `wrap0` assumes cleanup responsibility if creating the Java view fails. Thus, the constructor does not call `free0()` again on `null`, avoiding double-free. If `NewDirectByteBuffer` leaves a pending exception, the native allocation is still freed before the exception propagates back to Java.

### 10.1. Why Doesn't the Wrapper Expose the View Externally?

If a public method returned the `ByteBuffer`, callers could retain that buffer after the wrapper was closed. Then `close()` would free the native memory while the buffer object still existed and could be read or written. The wrapper keeps the view private and only exposes operations synchronized with `close()`.

In real APIs, you can offer a lease or scoped callback so native/Java consumers use the buffer within a protected lifetime. Do not casually expose raw pointers or buffer views if you cannot prevent them from being retained.

### 10.2. Role of `Cleaner`

`Cleaner` serves as a fallback to release native memory if the wrapper is forgotten. The cleanup action must not retain a strong reference to `NativeRegion`, otherwise the object will never become unreachable. `Releaser` holds only an `AtomicLong` containing the address and calls `free0()` exactly once using `getAndSet(0)`.

`Cleaner` runs at non-deterministic times; it does not replace `try-with-resources` or explicit `close()`. Applications managing bounded native memory should close deterministically:

```java
try (NativeRegion region = new NativeRegion(4096)) {
    region.fill((byte) 7);
    region.put(0, (byte) 42);
    System.out.println(region.get(0));
}
```

### 10.3. Limitations of the Pointer-as-`long` Pattern

Passing a native pointer via `jlong` here is for illustrating ownership. This is a low-level technique requiring strict control over ABI, pointer width, validation, and access checks. Never expose addresses to untrusted inputs or allow Java code to fabricate arbitrary addresses. Production APIs are usually safer when using opaque handles managed by the native library and looked up in a handle table.

## 11. Asynchronous Native Work and Leases

If native code starts a worker thread and keeps using a buffer after the JNI method returns, lifetime is no longer protected by the local reference or the Java method invocation.

Dangerous example:

```c
JNIEXPORT void JNICALL
Java_NativeOps_startAsync(JNIEnv *env, jclass type, jobject buffer) {
    void *address = (*env)->GetDirectBufferAddress(env, buffer);
    start_native_worker(address); /* Worker retains pointer after function returns. */
}
```

Once the JNI method returns:

- The local reference `buffer` leaves scope.
- The Java object may become unreachable.
- The JVM may reclaim backing memory according to the direct buffer's lifecycle.
- The native worker may dereference an expired pointer.

### 11.1. Keeping a Global Reference Is Not Enough If `close` Is Still Allowed

Native code can call `NewGlobalRef` to keep the Java buffer object reachable and must call `DeleteGlobalRef` when the worker completes. This keeps the object alive, yet it does not stop the application from calling a separate native `close()` that frees native-owned memory, nor does it stop another API from mutating the same buffer.

Global references solve reachability; they do not automatically define ownership, exclusivity, or synchronization.

### 11.2. Designing Leases

A lease holds access rights to the memory region for the duration of an active operation. The owner releases the allocation only when:

1. No new leases are accepted.
2. All active operations have completed or been safely cancelled.
3. No Java/native consumer can dereference the pointer anymore.
4. The native allocation is released exactly once.

A common pattern is reference counting or an `OPEN → CLOSING → CLOSED` state machine. `close()` transitions to `CLOSING` and rejects new leases; when active leases reach 0, memory is freed. If cancellation cannot immediately stop the native operation, the owner must wait for completion before freeing.

### 11.3. Never Free While a Native Worker Is Still Running

A native worker may still be reading a buffer even after a Java task times out. Timing out on the Java side does not guarantee native work has stopped. A native library cancellation/completion API is needed, and the owner must wait for confirmation of no remaining access before freeing.

## 12. Copy, Pin, or Direct Access: Choosing by Workload

There is no single best buffer-passing mechanism for every payload.

| Workload | Often Suitable Choice | Rationale |
|---|---|---|
| Small payload, single JNI call | `byte[]` with region APIs or elements | Simple; copy cost may be lower than native buffer management overhead. |
| Reading/writing only a range of an array | `Get/SetByteArrayRegion` | Explicit copy, scoped data range. |
| Native synchronously processes an entire primitive array | `Get/ReleaseByteArrayElements` | JVM chooses pin or copy; code must release properly. |
| Very brief, non-blocking critical loop | `GetPrimitiveArrayCritical` if truly needed and benchmarked | May avoid copy but impacts GC; use cautiously. |
| Large or repeated I/O / native processing | Direct `ByteBuffer` | Can avoid copies at the specific Java/native boundary. |
| Native library allocates and manages long-lived buffers | Native-owned memory + explicit owner/lease | Ownership and lifecycle are explicitly modeled. |

### 12.1. Costs to Measure

- Bytes copied and copy count per request.
- Heap and native memory allocation rates.
- JNI transition time and native processing time.
- GC pauses or pinning/critical-section effects.
- Direct memory pressure and cleanup latency.
- Throughput, p95/p99 latency, and CPU utilization.
- Contention when multiple threads access buffers concurrently.

Zero-copy can reduce memory bandwidth while increasing ownership and lifetime complexity. If buffers are small or processing is brief, copying may be the better choice.

## 13. Thread Safety and Sharing Buffers

Java `ByteBuffer` is not thread-safe. `duplicate()` and `slice()` create views with independent position/limit that share backing memory. Native pointers obtained from those views also access the same memory region.

If Java thread A writes while native thread B reads, an explicit synchronization protocol is required:

- Single-writer/single-reader handoff with a happens-before relationship.
- Locks or atomic state to coordinate access rights.
- Ring buffers with proven producer/consumer indices and memory ordering.
- Never freeing or reusing a buffer while a consumer is still processing it.

Do not assume JNI calls automatically serialize accesses across threads. A JNI transition is not a lock on shared buffers.

### 13.1. Reuse and Pooling

Direct/native buffer pools can reduce allocation overhead, but a pool must have bounded capacity and an explicit lifecycle:

- Buffers may only return to the pool once all consumers finish.
- Never return a buffer to the pool while a native worker still holds its pointer.
- Zero or reset sensitive data before reuse when required.
- Bound total pooled bytes, not only buffer count.
- Include timeouts/eviction and metrics for leased, free, and pending buffers.

Improper pooling can turn allocation pressure into use-after-reuse bugs or long-term memory retention.

## 14. Exception Handling and Cleanup in JNI

JNI functions can leave a pending exception. While an exception is pending, native code must abide by JNI restrictions and must not keep calling arbitrary APIs as if no error occurred.

Guidelines:

- Check the results of allocations and JNI calls that can fail.
- Check `ExceptionCheck()` after operations that may throw when required.
- Clean up native allocations before returning.
- Do not overwrite a pending exception with another unless there is an explicit reason.
- Never call `Release...` with a pointer that was not successfully acquired.
- Ensure every return path after acquisition performs release.

A single-label cleanup pattern in C:

```c
jbyte *elements = NULL;
void *scratch = NULL;

elements = (*env)->GetByteArrayElements(env, data, NULL);
if (elements == NULL) {
    goto cleanup;
}

scratch = malloc(1024);
if (scratch == NULL) {
    /* OutOfMemoryError may be thrown here. */
    goto cleanup;
}

/* Process data. */

cleanup:
    free(scratch);
    if (elements != NULL) {
        (*env)->ReleaseByteArrayElements(env, data, elements, 0);
    }
```

This illustrates centralized cleanup; production code must select the appropriate release mode based on whether the array was modified and avoid invalid JNI calls while an exception is pending.

## 15. Common Ownership Mistakes

| Mistake | Cause | Consequence | Prevention |
|---|---|---|---|
| Forgetting `ReleaseByteArrayElements` | Acquire scope never ended. | Native copy leak or prolonged array pinning. | Ensure release on all cleanup paths. |
| Using pointer after release | Pointer lifetime expired per JNI contract. | Use-after-release/corruption. | Never retain pointers across release boundaries. |
| Using `JNI_ABORT` after pinning and writing, expecting rollback | Writes went directly into the array. | Java sees modified data. | Only use abort when commit is not needed; never rely on pin vs. copy choice. |
| Holding `GetPrimitiveArrayCritical` too long | Critical region restricts GC/runtime progress. | GC pauses/latency and starvation. | Keep extremely short, non-blocking, and avoid other JNI APIs. |
| Calling `free()` on pointer from `allocateDirect()` | Java/JVM owns backing memory. | Double-free or crash. | Never free Java-owned pointers. |
| Not freeing pointer wrapped with `NewDirectByteBuffer` | Mistaking Java view for memory ownership. | Native memory leak. | Native owner performs explicit close/release. |
| Freeing native memory while `ByteBuffer` is in use | Lifetimes unsynchronized. | Use-after-free. | Lease/close protocol and wait for consumers to finish. |
| Both Java and native calling free | Ambiguous ownership. | Double-free. | Only one owner is responsible for releasing. |
| Native async holding pointer after JNI return | Local reference/lifetime expired. | Stale pointer. | Global ref + lease/completion protocol; keep allocation alive. |
| Two threads reading/writing buffer unsynchronized | No ownership handoff. | Race/data corruption. | Locks, atomic protocol, or single-owner design. |
| Pool reuses buffer prematurely | Consumer not yet done. | Another request's data overwrites buffer. | Return to pool only after final lease ends. |

## 16. Diagnostic and Testing Tools

### 16.1. NMT

Native Memory Tracking helps track native allocations instrumented by HotSpot. However, JNI libraries calling `malloc()` directly or using custom allocators may not appear completely in NMT. Compare NMT against RSS/container memory and use a native allocator profiler when discrepancies exist.

### 16.2. JFR

JFR can record allocations, GC, threads, native method sampling, or other runtime events depending on JDK/profile. JFR does not replace ownership audits and is not guaranteed to observe every native allocation.

### 16.3. Sanitizers and Native Debuggers

In appropriate build/test environments:

- **AddressSanitizer (ASan):** detects out-of-bounds, use-after-free, and other memory errors.
- **UndefinedBehaviorSanitizer (UBSan):** detects certain undefined behaviors in C/C++.
- **Valgrind/Memcheck:** detects invalid accesses and leaks on supported platforms.
- **Native debuggers:** inspect stacks, pointers, and allocation/free paths when a process crashes.

Each tool has specific build/runtime requirements and overhead; not every production environment can run them.

### 16.4. Lifecycle Testing

Design tests covering:

1. Successful native calls.
2. Native allocation failures.
3. JNI calls throwing exceptions after buffer acquisition.
4. Callers closing a wrapper twice.
5. Two threads racing `close` and access.
6. Native operation running when caller calls `close`.
7. Cancellation/timeout occurring mid-native work.
8. Buffers reused from a pool.
9. Large buffers and high invocation counts.
10. Stress tests under GC pressure.

## 17. Workflow for Choosing a Buffer-Passing API

1. Determine payload size, transfer count, and JNI call frequency.
2. Determine whether native code needs to read, write, or retain the buffer after returning.
3. If data is small or processed once, try `byte[]` with region APIs first.
4. If a pointer to a primitive array is needed, use `Get/Release...` with the proper mode.
5. Use critical APIs only for very brief, non-blocking sections where benchmarks prove a benefit.
6. If direct access is needed for I/O or large processing, consider Java-owned direct buffers.
7. If native code allocates memory, wrap it in an owner with `close()` and a fallback cleanup.
8. If operations are asynchronous, design leases/completion and never free before consumers finish.
9. Define thread safety, offset/length, byte order, and read/write permissions.
10. Measure bytes copied, native memory, throughput, latency, and GC effects.
11. Test exceptions, cancellation, double close, use-after-free, and concurrent access.

## 18. Practice Lab: Comparing Array Copying and Direct Buffers

The goal is to understand API and lifetime differences, not to produce a universal benchmark for every JVM.

### 18.1. Test Array Elements

Create the `xorInPlace(byte[] data, byte key)` native method from Section 2. Call it repeatedly with payloads of varying sizes. Ensure release mode `0` after modifying data.

### 18.2. Test Region Copy

Write a method processing a slice of a `byte[]` using `GetByteArrayRegion` and `SetByteArrayRegion`. Compare with `GetByteArrayElements` on small and large payloads. Record bytes copied and actual execution time.

### 18.3. Test Java-Owned Direct Buffers

Create `ByteBuffer.allocateDirect(size)` and invoke a native method using `GetDirectBufferAddress`, passing explicit offset/length. Never free the native pointer and never retain the pointer after the JNI method returns.

### 18.4. Test Native-Owned Buffers

Use the `NativeRegion` wrapper from Section 10. Test `try-with-resources`, closing twice, and accessing after close. Expect `close` to be idempotent and post-close access to throw `IllegalStateException` from the wrapper.

### 18.5. Observations

- Heap allocation and direct/native memory growth.
- Throughput and p95/p99 latency.
- Bytes copied per API.
- GC activity and native memory usage.
- Behavior as payload grows from KB to MB.
- Behavior as the number of threads calling JNI increases.

Do not conclude direct buffers are always faster from a single run. Control for JIT warm-up, payload, concurrency, CPU, allocator, and I/O paths.

## 19. Review Checklist for Buffer-Passing JNI APIs

- Does the API state clearly whether the buffer is Java-owned or native-owned?
- If using `GetByteArrayElements`, do all exit paths release the pointer properly?
- Does the release mode match whether native code modifies the data?
- Does the code avoid relying on `isCopy` for correctness?
- Are critical regions extremely brief and non-blocking?
- Do region APIs validate offset/length and check exceptions?
- Are direct buffers validated as direct/supported?
- Does native code validate capacity and offset/length against overflow?
- Does the code account for JNI not applying `position`/`limit` automatically?
- Are pointers ever retained after JNI return? If so, where is the lifetime protocol?
- Is `NewDirectByteBuffer` mistakenly treated as transferring ownership?
- Is there a single clear owner responsible for freeing?
- Is `close()` idempotent and synchronized with active operations?
- Does async native work have completion/cancellation and leases?
- Do buffer pools have bounded capacity and reuse only after the final lease ends?
- Are there tests for allocation failure, exceptions, timeouts, double close, and use-after-free?

## 20. Self-Check

**Scenario 1:** Does `GetByteArrayElements()` always return a direct pointer into the Java heap?

**Hint:** No. The JVM may pin the array or return a native copy. Code must release properly and never depend on that choice.

**Scenario 2:** Native code only reads the array. Why can it release with `JNI_ABORT`?

**Hint:** If the JVM copied, abort discards changes on the copy and frees it. If the JVM pinned, any direct writes cannot be rolled back; hence only use when no commit is needed.

**Scenario 3:** Does `JNI_COMMIT` completely end the acquire scope?

**Hint:** Not necessarily. For a copy, commit copies back while keeping the copy; a final release is still needed.

**Scenario 4:** JNI obtains a pointer from `ByteBuffer.allocateDirect()`. Can you call `free(pointer)`?

**Hint:** No. Java/JVM owns the backing memory of that buffer.

**Scenario 5:** Native code calls `NewDirectByteBuffer()` over a `malloc` region. Will Java GC automatically call `free()`?

**Hint:** No. `NewDirectByteBuffer` creates a view; the native owner remains responsible for releasing the allocation.

**Scenario 6:** Java calls an async native method, and a native worker retains the pointer after the method returns. Will the local reference keep the buffer alive?

**Hint:** No. Local references go out of scope when the JNI call returns; a global reference/lease and ownership protocol are needed to keep backing memory alive until completion.

**Scenario 7:** `ByteBuffer.position()` is 128. Does `GetDirectBufferAddress()` automatically add 128 bytes?

**Hint:** No. Pass offset/length explicitly or use `slice()` to create a view with the proper base.

**Scenario 8:** Wrapper `close()` frees native memory while another native operation is still using the pointer. What bug occurs?

**Hint:** Use-after-free. `close()` must reject new leases and wait for all active operations to complete before releasing.

## Conclusion

Passing buffers over JNI is a problem of copy semantics, lifetime, and ownership. `Get/ReleaseByteArrayElements` lets the JVM pin or copy primitive arrays and mandates releasing with the right mode; region APIs copy an explicit range; critical APIs suit only very short, non-blocking sections; direct buffers give native code access to backing memory while requiring the Java owner to stay alive; `NewDirectByteBuffer` creates only a view over a native allocation without transferring ownership. Safe design requires a single owner, explicit close/release, leases for async work, offset/length bounds checks, synchronization for shared buffers, and testing for use-after-free/double-free. Choose zero-copy only when measurements show substantial gains over lifecycle complexity and native memory costs.
