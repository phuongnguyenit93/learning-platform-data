# Designing short JNI critical sections and releasing resources promptly

A JNI critical section is the interval during which native code holds a pointer to data located in the Java heap after calling `GetPrimitiveArrayCritical` or `GetStringCritical`, ending when the corresponding `Release` function is called. Proper design requires preparing all operations that might call JNI or wait before acquiring the pointer, doing only a short amount of CPU work inside the critical section, and releasing the pointer immediately afterward.

JDK 22 introduced JEP 423, *Region Pinning for G1*, into G1 so that garbage collection can continue operating while native code holds certain objects. This is a G1 implementation change, not a preview API or a new JNI API. The JNI critical functions have been official APIs since JNI 1.2 and remain in the JDK 27 JNI Specification. As of 2026-11-25, JDK 27 is the latest feature release and JDK 25 is the latest LTS.

## 1. Why must the duration of a critical section be limited?

When native code needs to access elements of a primitive array or the contents of a Java `String`, JNI may return a direct pointer to the data or a copy created by the VM. If a direct pointer is returned, the VM must ensure that address does not change while native code uses it. With a moving garbage collector, this may require keeping the object or the heap region containing it in place.

Before G1 region pinning, a critical section could force G1 to delay garbage collection to keep the native pointer valid. JEP 423 changes how G1 handles this: G1 can pin the region containing the object currently used by native code and continue collecting other regions. As a result, a JNI critical section no longer means halting all G1 garbage collection activity.

However, pinning still has a cost. If a region has a pinned object, G1 cannot move that object during the corresponding evacuation. The region may hit `Evacuation Failure: Pinned`, become temporarily unavailable for allocation, and be placed on a list to retry evacuation in later GCs. Thus, G1 region pinning reduces heap-wide impact, but does not make long critical sections free.

## 2. The JNI critical API pairs

Two common API pairs are:

| Acquire pointer API | Release API | Data |
| --- | --- | --- |
| `GetPrimitiveArrayCritical` | `ReleasePrimitiveArrayCritical` | Elements of primitive arrays such as `byte[]`, `int[]`, `float[]`. |
| `GetStringCritical` | `ReleaseStringCritical` | UTF-16 characters of a Java `String`, type `jchar`. |

Example signatures of the array pair:

```c
void *GetPrimitiveArrayCritical(
    JNIEnv *env,
    jarray array,
    jboolean *isCopy
);

void ReleasePrimitiveArrayCritical(
    JNIEnv *env,
    jarray array,
    void *carray,
    jint mode
);
```

`GetPrimitiveArrayCritical` may return the address of the original data or a copy. If you need to know whether the VM created a copy, pass the address of a `jboolean` variable in `isCopy`; if that information is not needed, pass `NULL`. You must not assume the function always returns a direct pointer.

If the function returns `NULL`, acquiring the pointer failed. JNI may have set an exception such as `OutOfMemoryError`; the native method should return immediately so the pending exception is delivered back to Java. Do not call `Release` when no pointer was acquired.

`GetStringCritical` returns `const jchar *`, because Java `String` contents are immutable. This pointer is not a NUL-terminated C string; use the length obtained beforehand via `GetStringLength` and do not call `strlen` on it.

## 3. Mandatory rules inside a critical section

The JNI Specification requires native code not to run for too long between `Get` and `Release`. During this interval:

- Do not call other JNI functions. The corresponding `Release` function is the operation that ends the critical section.
- Do not make system calls that could cause the current thread to block and wait for another Java thread.
- Do not retain the pointer after calling `Release`.
- Do not let the pointer escape to another thread, an asynchronous callback, or a global structure for later use.
- Do not perform work with unbounded duration such as I/O, lock waits, condition variable waits, or network response waits.

In practice, keep the code between the two calls minimal: a bounded CPU-bound loop, a `memcpy` with a known size, or a simple calculation. You should also avoid memory allocation, logging, and operations that may contend on locks during this interval, even though they are not always directly forbidden system calls.

Perform tasks such as input validation, fetching array/string length, computing buffer sizes, allocating native buffers, and looking up required metadata before acquiring. If you need to check errors or create a Java exception, do so after releasing.

## 4. Example: computing the checksum of a `byte[]`

Suppose an application has a native method that computes the unsigned sum of bytes in an array. Java validates the input before calling native code:

```java
package demo;

import java.util.Objects;

public final class ImageOps {
    static {
        System.loadLibrary("imageops");
    }

    private ImageOps() { }

    public static long checksum(byte[] data) {
        Objects.requireNonNull(data, "data");
        return checksum0(data);
    }

    private static native long checksum0(byte[] data);
}
```

The C side fetches the length before entering the critical section, acquires the pointer, performs a fast calculation, and releases:

```c
#include <jni.h>

JNIEXPORT jlong JNICALL
Java_demo_ImageOps_checksum0(JNIEnv *env, jclass clazz, jbyteArray data) {
    (void) clazz;

    // Prepare before the critical section.
    const jsize length = (*env)->GetArrayLength(env, data);

    // Begin critical section.
    jbyte *elements = (jbyte *) (*env)->GetPrimitiveArrayCritical(
            env, data, NULL);

    if (elements == NULL) {
        // OutOfMemoryError may be pending; let the exception return to Java.
        return 0;
    }

    // Perform only bounded, CPU-bound work.
    jlong sum = 0;
    for (jsize i = 0; i < length; i++) {
        sum += (unsigned char) elements[i];
    }

    // Read-only access, so no need to copy data back to the Java array.
    (*env)->ReleasePrimitiveArrayCritical(
            env, data, elements, JNI_ABORT);

    // Critical section has ended; JNI can be called from here if needed.
    return sum;
}
```

Sequence of the example:

1. `GetArrayLength` runs before acquiring the pointer, so it does not violate the rule forbidding other JNI calls inside a critical section.
2. `GetPrimitiveArrayCritical` starts the critical section. If the result is `NULL`, the function returns immediately; there is no pointer to release.
3. The loop only reads bytes and adds them to a local native variable. There are no JNI calls, allocations, I/O, or waiting on other threads.
4. `ReleasePrimitiveArrayCritical` ends the critical section. After this call, `elements` is no longer used.
5. The function returns the result to Java.

Java `byte` is signed, so the example casts each element to `unsigned char` before adding. If a checksum with a different rule is desired, change the conversion accordingly.

## 5. Choosing the right release mode for the access intent

`ReleasePrimitiveArrayCritical` takes a `mode`. When the VM returns a copy, `mode` decides whether data is copied back to the Java array and whether the copy buffer is freed. If the VM returned a direct address, `mode` is ignored.

| Mode | If `Get` returned a copy | When to use |
| --- | --- | --- |
| `0` | Copies contents back to the Java array and frees the copy. | Data was modified and the Java array should be updated; also the simple choice for operations that may modify data. |
| `JNI_ABORT` | Frees the copy without copying changes back. | Read-only access, or when discarding changes made to the copy. |
| `JNI_COMMIT` | Copies data back without freeing the copy yet. | Use only when multi-phase committing is genuinely needed; a final `Release` call is still required to free the copy. |

In the checksum example, `JNI_ABORT` fits because the code only reads. If native code modifies elements and wants Java to see the changes, use mode `0`:

```c
// After modifying elements inside the critical section:
(*env)->ReleasePrimitiveArrayCritical(env, data, elements, 0);
```

Do not use `JNI_COMMIT` as a final release call if the VM created a copy. With a copy, `JNI_COMMIT` only copies contents back while keeping the buffer; another `ReleasePrimitiveArrayCritical` call with `0` or `JNI_ABORT` is required to free the buffer. In most cases, `0` or `JNI_ABORT` is clearer and less error-prone.

`JNI_ABORT` is not a rollback operation for the original data. If the VM returned a direct pointer (`isCopy == JNI_FALSE`), native code's writes went directly into the Java array; `mode` is ignored and those changes cannot be undone with `JNI_ABORT`. Rely on `JNI_ABORT` to discard changes only when you know the VM returned a copy.

## 6. Designing cleanup for every path

A native method with multiple execution branches must ensure every path after acquiring passes through exactly one release call. If an error needs to be reported during processing, save the error status in a native variable, release first, and only then call JNI to create an exception.

Example cleanup structure in C:

```c
const jsize length = (*env)->GetArrayLength(env, data);

// Check all error-reporting conditions before acquiring.
if (length > MAX_SUPPORTED_LENGTH) {
    jclass exceptionClass = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (exceptionClass != NULL) {
        (*env)->ThrowNew(env, exceptionClass, "Input is too large");
    }
    return 0;
}

jbyte *elements = (jbyte *) (*env)->GetPrimitiveArrayCritical(
        env, data, NULL);
if (elements == NULL) {
    return 0;
}

jlong result = 0;
jboolean failed = JNI_FALSE;

// Critical section: no JNI calls and no blocking.
if (!calculate_bounded_value(elements, length, &result)) {
    failed = JNI_TRUE;
}

(*env)->ReleasePrimitiveArrayCritical(env, data, elements, JNI_ABORT);
elements = NULL; // Do not reuse pointer after release.

// Outside the critical section; exceptions can now be created.
if (failed) {
    jclass exceptionClass = (*env)->FindClass(
            env, "java/lang/IllegalArgumentException");
    if (exceptionClass != NULL) {
        (*env)->ThrowNew(env, exceptionClass, "Input is too large");
    }
    return 0;
}

return result;
```

`calculate_bounded_value` in the example simply represents a time-bounded native computation. It must not call JNI, wait on I/O, or retain the pointer after returning. If the computation can fail, return a status code or record the error in a native variable and run cleanup before converting the error into a Java exception.

In C++, you can use a scope guard whose destructor calls the matching `Release` function to reduce the risk of forgetting to release when multiple branches exist. The destructor should only perform the corresponding release operation; do not let C++ exceptions escape across the JNI boundary. In plain C, a single cleanup label also helps avoid `return` branches that skip release.

## 7. `GetStringCritical` needs the same discipline

For a Java `String`, get the length first and then acquire the character pointer:

```c
const jsize length = (*env)->GetStringLength(env, text);
const jchar *chars = (*env)->GetStringCritical(env, text, NULL);

if (chars == NULL) {
    return 0; // Preserve any exception already set by the VM.
}

// Read at most length jchar elements; no JNI calls or blocking.
jlong checksum = 0;
for (jsize i = 0; i < length; i++) {
    checksum += chars[i];
}

(*env)->ReleaseStringCritical(env, text, chars);
return checksum;
```

`jchar` represents a UTF-16 code unit, not a UTF-8 byte and not necessarily one Unicode code point. If you need to process code points, handle surrogate pairs properly after retrieving the data. Do not use `strlen` or assume a NUL terminator ends the character buffer.

If you only need to copy string contents for longer processing, consider `GetStringChars`/`ReleaseStringChars` or an appropriate copying API. Regardless of which API you choose, always release with the matching pair used to acquire.

## 8. G1 region pinning in modern JDKs

JEP 423 was integrated in JDK 22 so G1 can continue garbage collection while a JNI critical section holds references to Java objects. G1 pins the region containing objects native code needs to access; other regions can still be processed within the same GC cycle.

This does not turn pinning into a mechanism that keeps the entire heap fixed, nor does it eliminate all evacuation failures. In JDK 27, the G1 documentation still describes the `Pinned` case:

- `Pinned`: G1 could not move an object held fixed for native code use, e.g., via `GetPrimitiveArrayCritical`.
- If G1 cannot move all objects out of a region, that region is temporarily not used for allocation.
- G1 makes regions that suffered evacuation failure candidates to retry evacuation in subsequent GCs.
- If GC cannot reclaim enough memory, G1 may still have to run a Full GC; pinning does not guarantee the application avoids Full GCs.

G1 is the default garbage collector in JDK 27. JEP 423 is an internal G1 change, has no separate JNI flag to enable critical sections, and does not alter the JNI programming contract. When using another collector, do not infer that it shares G1's region pinning behavior.

## 9. Diagnostics and observability

In test environments, the following modern options can be used:

```bash
java -Xcheck:jni -Xlog:gc -jar application.jar
```

- `-Xcheck:jni` helps detect many JNI usage errors. If native code calls other JNI functions within the scope of `Get/ReleasePrimitiveArrayCritical` or `Get/ReleaseStringCritical`, HotSpot may print a warning.
- `-Xlog:gc` displays GC information. When G1 encounters an evacuation failure due to a pinned object, the log may contain `Evacuation Failure: Pinned`.
- Correlate native critical section durations with GC logs and request latency to identify which native call holds pointers too long.

Do not look at a single `Pinned` line and conclude the application has a JNI bug. It is a signal that G1 encountered an immovable object during that evacuation. Locate the corresponding native call, measure acquire-to-release duration, and verify every path releases completely.

## 10. When should you avoid the critical APIs?

The critical APIs are appropriate when native code needs fast access to a primitive array or string and can finish its operation in a very short, bounded interval. If the work needs I/O, lock waits, calling potentially blocking libraries, or running long algorithms, choose another approach:

- Use `GetByteArrayRegion`, `GetIntArrayRegion`, or the corresponding `Get<Type>ArrayRegion` function to copy the needed data slice to a native buffer, then process outside any critical section.
- Use `Set<Type>ArrayRegion` to write a region of data back to a Java array after finishing work in native memory.
- If the application controls native memory design, consider direct `ByteBuffer`s or the Foreign Function & Memory API to manage native memory with explicit lifetimes. FFM is a standard API since Java 22; it is a different architectural choice, not a drop-in replacement for getting a pointer into a Java heap array.

Do not switch to `Get<Type>ArrayElements` merely to dodge critical section constraints without considering pointer lifetimes and copy/pinning costs. Standard `Get`/`Release` pairs must also be released properly; choose an API based on access requirements and processing duration.

## Key takeaways

- `GetPrimitiveArrayCritical`/`ReleasePrimitiveArrayCritical` and `GetStringCritical`/`ReleaseStringCritical` have been stable JNI APIs since JNI 1.2, not Java 22 preview APIs.
- Critical sections must be short. Do not call other JNI functions, wait on I/O/locks, or make system calls that can block waiting for Java threads.
- Fetch lengths, validate inputs, allocate buffers, and prepare state before acquiring the pointer.
- Check for `NULL` after `Get`; every successful acquire must have exactly one matching release across all paths.
- `0` copies changes back to the Java array and frees the copy; `JNI_ABORT` discards changes on the copy; `JNI_COMMIT` copies back without freeing the copy yet.
- Do not use the pointer after release and do not pass it to another thread.
- JEP 423 brought region pinning to G1 in JDK 22. JDK 27 still records `Evacuation Failure: Pinned`; pinning does not make long critical sections free.
- Use `-Xcheck:jni` and `-Xlog:gc` to assist diagnostics in testing and operations.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423)
- [Oracle JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22all-relnotes.html)
- [Java Native Interface Specification, JDK 27 — JNI Functions](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html)
- [Java SE 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Java SE 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
