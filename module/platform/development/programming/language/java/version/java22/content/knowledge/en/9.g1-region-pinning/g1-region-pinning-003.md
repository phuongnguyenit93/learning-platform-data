# How G1 keeps pinned regions in place while still collecting other regions

## Objectives

After this lesson, you will be able to:

- Explain why JNI critical regions need to keep the addresses of certain Java objects stable.
- Describe how G1 pins a region containing an object accessed by native code and continues collecting other regions.
- Recognize the limitations of region pinning and how to observe evacuation failures in GC logs.

## Status of the feature on modern JDKs

JEP 423, *Region Pinning for G1*, was integrated in JDK 22. It is an internal change in the G1 garbage collector that allows GC to keep operating when native code is inside a JNI critical region. The feature is still described in the Java SE 27 Garbage-First GC documentation; G1 also continues to be the default garbage collector in JDK 27.

Region pinning is not a new Java API, is not preview or incubator, and does not need to be enabled with a separate JVM flag. Applications benefit automatically when running on HotSpot with G1 and using the appropriate JNI critical functions. It is a G1 implementation mechanism, not a general guarantee for every garbage collector.

## Why does JNI need to pin objects?

G1 divides the Java heap into equal-sized *regions*. When collecting a set of regions, G1 typically moves live objects to destination regions. Moving compacts live data together and frees the source regions for reuse.

Native code sometimes needs direct access to the data of a Java primitive array or string for a short period. JNI provides function pairs such as:

- `GetPrimitiveArrayCritical()` and `ReleasePrimitiveArrayCritical()` to access primitive array elements.
- `GetStringCritical()` and `ReleaseStringCritical()` to access string data.

When native code receives a pointer to Java data, that address must remain valid until the corresponding release function is called. If GC moves the object during this time, the native pointer could point to the old address and no longer be safe. Therefore, GC must protect objects being accessed by native code from movement.

Before JEP 423, G1 could have to delay collection while a JNI critical region was active. If critical regions lasted long or occurred frequently, this waiting could slow down GC and increase memory pressure.

## G1's region pinning mechanism

JEP 423 changes how G1 handles the situation above. When native code obtains a pointer to Java data using a JNI critical function, G1 records the heap region containing that object as a *pinned region*. The object whose address must stay fixed is preserved for the entire time native code holds the pointer.

While the region containing a pinned object cannot yet be completely freed, G1 can still run collection cycles on other regions. GC does not have to delay a cycle simply because a thread is in a JNI critical region. Other objects in the pinned region can still be processed when safe; the object referenced by native code must keep its address.

Region pinning does not eliminate G1's inherent stop-the-world pauses. The change here is that G1 can perform the required collection work even while a JNI critical region still exists, because the object used by native code is already protected from movement.

When native code calls the corresponding `Release...Critical()` function, the time requiring the pointer to stay fixed ends. G1 can consider that region in subsequent collections. Releasing does not mean the region will be reclaimed immediately; collection decisions still depend on G1's cycles and policies.

The process can be visualized as follows:

```text
Java thread                         G1
     |                               |
     | GetPrimitiveArrayCritical()   |
     |------------------------------>|
     |                         Marks region as pinned
     |                               |
     | Native code reads/writes data | GC still collects other regions
     |                               | Pinned object keeps its address
     |                               |
     | ReleasePrimitiveArrayCritical()|
     |------------------------------>|
     |                         Ends pinning duration
     |                               | Can reclaim region in a later GC
```

The core point is that G1 scopes the portion of the heap affected by the native pointer. The region containing the pinned object may temporarily fail to be reclaimed completely, while the remaining regions still participate in collection.

## JNI critical region example

The JNI functions in the example below have existed for a long time and remain in the Java SE 27 JNI Specification. JEP 423 does not create these functions; it improves how G1 handles objects accessed through them.

On the Java side, declare a native method that receives a byte array:

```java
import java.util.Objects;

public final class NativeChecksum {
    static {
        System.loadLibrary("nativechecksum");
    }

    public static long sum(byte[] values) {
        Objects.requireNonNull(values, "values");
        return sumNative(values);
    }

    private static native long sumNative(byte[] values);
}
```

On the C side, you can obtain a pointer to the array data, perform a short computation, and return the pointer to the JVM:

```c
#include <jni.h>

JNIEXPORT jlong JNICALL
Java_NativeChecksum_sumNative(JNIEnv *env, jclass type, jbyteArray values) {
    (void) type;

    // Make required JNI calls before the critical region.
    jsize length = (*env)->GetArrayLength(env, values);

    jbyte *bytes = (*env)->GetPrimitiveArrayCritical(env, values, NULL);
    if (bytes == NULL) {
        // Some VMs may return NULL without setting a pending exception.
        if (!(*env)->ExceptionCheck(env)) {
            jclass error = (*env)->FindClass(
                env, "java/lang/OutOfMemoryError"
            );
            if (error != NULL) {
                (*env)->ThrowNew(
                    env, error, "GetPrimitiveArrayCritical failed"
                );
            }
        }
        return 0;
    }

    jlong sum = 0;
    for (jsize i = 0; i < length; i++) {
        sum += (unsigned char) bytes[i];
    }

    // Read-only access, so JNI_ABORT avoids requesting a copy back to the array.
    (*env)->ReleasePrimitiveArrayCritical(
        env, values, bytes, JNI_ABORT
    );

    return sum;
}
```

The code between `GetPrimitiveArrayCritical()` and `ReleasePrimitiveArrayCritical()` is the critical region. `GetArrayLength()` is called before acquiring the pointer. Once the pointer is acquired, the example only iterates over the data and computes the sum; it makes no additional JNI function calls and performs no operations that could block the thread.

`GetPrimitiveArrayCritical()` may return a pointer to the original data or a copy, depending on how the VM represents the data. Therefore, native code must check for a `NULL` result and always call the corresponding release function after successfully acquiring a pointer. In this example, `JNI_ABORT` is appropriate because native code only reads the array and does not need to copy changes back to the Java heap.

This example illustrates how to use the JNI critical API, not code to control region pinning. Applications have no Java call to manually pin a region; HotSpot and G1 manage that when needed.

## Limitations that must still be observed

Region pinning allows G1 to continue collecting while native code holds a valid pointer. It does not remove the rules of JNI critical regions:

- Native code must not call other JNI functions inside a critical region.
- Do not make system calls that can block the thread and wait for another Java thread.
- Do not hold the pointer for a long time. Finish the needed work and call the corresponding release function as soon as possible.
- Do not use the pointer after it has been released.
- Always check the result of `GetPrimitiveArrayCritical()` or the corresponding critical function. The VM may still return a copy instead of the original address; pinning does not guarantee avoiding copies.

A pinned object cannot be moved for as long as native code needs to keep the address fixed. If G1 cannot move all live objects out of a region, that region is temporarily unavailable for allocation. Prolonged pinning or pinning across many regions can increase heap pressure and cause evacuation failures. If GC cannot reclaim enough memory in the worst case, G1 may still have to run a Full GC.

## Observing pinning via GC logs

You can enable unified logging to view GC activity:

```bash
java -Xlog:gc -jar application.jar
```

The Java SE 27 G1 documentation describes that an evacuation failure log can include the reason `Pinned`, for example:

```text
[info][gc] GC(26) Pause Young (Normal) (G1 Evacuation Pause)
    (Evacuation Failure: Allocation/Pinned) ...
```

Meaning of the two common reasons:

| Reason | Meaning |
|---|---|
| `Pinned` | G1 could not move an object kept at a fixed address for native code use, such as via `GetPrimitiveArrayCritical()` or a similar JNI call. |
| `Allocation` | G1 could not find enough space in destination regions to move objects. |

A log line containing both `Allocation` and `Pinned` indicates that both situations occurred during that evacuation. This is diagnostic information about objects that could not be moved during that GC, not that all garbage collection has been disabled. G1 puts regions that experienced evacuation failures into the candidate group to continue collecting in later GCs.

When investigating an issue, examine the frequency of `Pinned`, the duration of critical regions in the native library, heap usage, and other evacuation failures. Do not draw conclusions from a single log line; correlate with the full GC log and application behavior.

## When is this knowledge useful?

Region pinning is especially useful when operating or optimizing Java applications that use native libraries, such as image processing, audio, data compression, or numerical computation libraries that use JNI to access primitive arrays. It explains why modern G1 can continue collecting most of the heap even while native code holds a pointer to Java data.

When designing new native integrations, consider the Foreign Function & Memory API (FFM), an official API since JDK 22. FFM has its own function-calling and native memory management model and does not use the JNI critical regions shown in this example. Region pinning is primarily useful when operating or optimizing existing applications that use JNI. Whichever mechanism you choose, you still need to properly manage the lifetimes of pointers and native memory.

## Self-check

1. Why must G1 keep the address of an object unchanged while native code is accessing it via `GetPrimitiveArrayCritical()`?
2. How does region pinning help G1 continue collecting the heap when a region contains a pinned object?
3. Why must native code still call `ReleasePrimitiveArrayCritical()` early even though G1 does not need to stop all GC?
4. What does `Evacuation Failure: Pinned` in a GC log indicate? Does it mean all GC has stopped?
5. Why might a region containing a pinned object not be reclaimed immediately after native code releases the pointer?

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423)
- [Java SE 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Java SE 27 — JNI Functions: GetPrimitiveArrayCritical and ReleasePrimitiveArrayCritical](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html)
- [JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
