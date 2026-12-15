# JEP 423: G1 region pinning and the problem when native code holds heap memory

JEP 423 was introduced in JDK 22 to improve how the Garbage-First Garbage Collector (G1) handles memory regions being accessed by native code through the Java Native Interface (JNI). Previously, a JNI critical region could force G1 to wait before performing garbage collection (GC). With region pinning, G1 can continue collecting other heap regions while keeping the data currently used by native code in place.

This is a garbage collector improvement, not new Java syntax or a preview API. The mechanism is still described in the GC documentation of current JDKs; therefore, this knowledge remains useful when operating applications that use G1 and native libraries.

## 1. Why does G1 need to know when a memory region is pinned?

G1 divides the Java heap into many regions. During a collection, G1 selects a set of regions to process, often called the *collection set*. G1 moves live objects from these regions to other regions. After moving succeeds, the source regions can be freed and reused. This process of moving objects is called *evacuation*.

Regular Java code works with object references managed by the JVM. The JVM can update references when GC moves objects. Native code can work directly with memory addresses. For example, JNI provides `GetPrimitiveArrayCritical` to obtain a pointer to the data of a primitive array. This pointer is valid only for the period before calling the corresponding `ReleasePrimitiveArrayCritical` function.

When possible, the JVM returns a direct pointer to the data in the heap. In other cases, the JVM may create a copy and return a pointer to the memory of that copy. If native code is holding a direct pointer while GC moves the array, the native pointer will no longer point to a valid data location. G1 must therefore protect data currently being accessed by native code.

Before JEP 423, this protection could force G1 to wait for the critical region to end before performing GC. If native code held a critical region longer than expected, GC was delayed. While waiting, the application could still continue allocating objects and increase pressure on the heap.

## 2. How does JEP 423 solve the problem?

JEP 423 adds a *region pinning* mechanism to G1. When native code obtains a direct pointer to data in the heap via a JNI critical API, G1 marks the region containing that data as pinned. G1 keeps the object accessed by native code in place so that the pointer remains valid.

Meanwhile, G1 can still perform GC on unpinned regions. As a result, a critical region no longer forces all G1 GC activity to wait for completion. After native code calls the corresponding release function, the pinned state is removed; the region can be considered for evacuation in subsequent GC cycles.

General flow:

```mermaid
flowchart TD
    A["Java code passes primitive array to native method"] --> B["GetPrimitiveArrayCritical"]
    B --> C{"Does JVM return a direct pointer?"}
    C -->|"Yes"| D["G1 pins the region containing the data"]
    C -->|"No, returns a copy"| E["Native code operates on the copy"]
    D --> F["G1 still collects unpinned regions"]
    E --> G["G1 can manage the original region normally"]
    F --> H["ReleasePrimitiveArrayCritical"]
    G --> H
    H --> I["Unpin or free the copy"]
    I --> J["Region can be evacuated in a later GC"]
```

The key point is that G1 pins at the **region** level, not just locking a single object individually. The region containing data accessed by native code must be protected from being moved or reclaimed in a way that invalidates the pointer. Therefore, a region may temporarily fail to be completely freed even if most of the data in it is no longer needed. G1 can continue collecting other areas and retry evacuation once the pinning condition no longer holds.

`GetPrimitiveArrayCritical` does not guarantee that it will always return the direct address of the array. The JVM may still return a copy, for example when the internal data representation is not suitable for providing a direct pointer. The `isCopy` parameter, if passed, indicates whether the JVM made a copy. Native code should not assume that every call leads to pinning a region.

## 3. Example of using a JNI critical region

Suppose an application needs to multiply each element of a `double` array by a factor in native code.

Java declaration:

```java
package com.example;

public final class NativeScaler {
    private NativeScaler() {}

    public static native void multiply(double[] values, double factor);
}
```

JNI implementation in C:

```c
#include <jni.h>

JNIEXPORT void JNICALL
Java_com_example_NativeScaler_multiply(JNIEnv *env, jclass clazz,
                                       jdoubleArray values, jdouble factor) {
    /* Get the length before entering the critical region. */
    const jsize length = (*env)->GetArrayLength(env, values);

    jdouble *elements =
        (*env)->GetPrimitiveArrayCritical(env, values, NULL);

    if (elements == NULL) {
        /* The JVM may have set a pending exception. */
        return;
    }

    /* Operate only on the pointer; do not make arbitrary JNI calls or perform I/O. */
    for (jsize i = 0; i < length; ++i) {
        elements[i] *= factor;
    }

    (*env)->ReleasePrimitiveArrayCritical(env, values, elements, 0);
}
```

In this example:

- `GetArrayLength` is called before entering the critical region.
- If `GetPrimitiveArrayCritical` returns `NULL`, the native function exits and lets the JVM handle any pending exception.
- Between the pointer-acquiring function and the release function, native code operates only on the received data region.
- `ReleasePrimitiveArrayCritical` with mode `0` requests copying the data back to the Java array if the JVM created a copy, and frees that copy. If the JVM returned a direct pointer, this call ends the critical region access and allows G1 to unpin accordingly.

This example illustrates short-lived usage of the JNI critical API. Region pinning does not change the contract for using these JNI functions.

## 4. Limitations that must still be observed

Region pinning allows G1 to continue collecting other regions, but it does not turn a critical region into an arbitrary native execution zone. According to the JNI Specification, native code within a `GetPrimitiveArrayCritical` / `ReleasePrimitiveArrayCritical` pair must obey the following rules:

- Keep the critical region as short as possible and call the corresponding release function immediately when the pointer is no longer needed.
- Do not call arbitrary JNI functions inside a critical region.
- Do not make system calls that could cause the current thread to block and wait for another Java thread.
- Do not retain or continue using the pointer after calling the release function.
- Check the returned pointer; do not assume the call always succeeds or always returns direct heap data.

These restrictions help the JVM safely manage memory and avoid deadlocks. JEP 423 changes how G1 coordinates with critical regions; it does not relax the JNI rules.

In addition, region pinning does not eliminate all GC limitations:

- An object currently accessed by native code cannot be moved by G1 while it remains pinned.
- If G1 encounters a region with a pinned object and cannot fully evacuate it, that GC may record an *evacuation failure* with the reason `Pinned`.
- A region that experiences an evacuation failure may temporarily be unavailable for allocation. G1 can consider evacuating it again in subsequent GCs.
- Pinning too many regions or holding pins for too long can still increase heap pressure and affect memory reclamation.
- JEP 423 is an improvement for G1. This behavior should not be generalized to other garbage collectors.

## 5. Observations during operation

You can select G1 and enable GC logging when running the application to observe the collector's behavior:

```bash
java -XX:+UseG1GC -Xlog:gc -jar app.jar
```

When G1 cannot evacuate a region because of a pinned object, the GC log may show the reason `Pinned` in the evacuation failure section. This is a signal to inspect JNI critical call paths and how long native code holds pointers. This signal by itself does not prove the application has a bug; it indicates that G1 had to retain immovable data during that collection.

When evaluating the impact of JEP 423, you should measure on a realistic workload that uses JNI critical APIs. Monitor pause times, GC frequency, heap usage, and how long native code holds pointers. Pure Java applications that do not use JNI critical regions typically see no direct performance change from this mechanism.

## 6. When is this knowledge useful?

Region pinning is worth paying attention to when an application uses G1 and native libraries need to access primitive array data in the Java heap. Examples include image processing, audio, data compression, or numerical computation where part of the processing is implemented via JNI.

If the application does not use JNI critical APIs, or if the native library works only with off-heap memory without obtaining pointers to Java heap data in this way, JEP 423 may make no direct difference. In all cases, identify which collector is running and measure on a realistic workload instead of assuming all native calls benefit equally.

| Aspect | Before JEP 423 | With G1 region pinning |
|---|---|---|
| Native code holds a direct pointer to heap data | G1 might have to wait for the critical region to end before GC | G1 keeps the region containing the data in place and can collect other regions |
| Scope affected | GC could be delayed for the duration of the critical region | The pinned region has movement restrictions; other regions can still be collected |
| After native code releases the pointer | GC could resume after the wait | The region is unpinned and can be evacuated in subsequent GCs |
| JNI rules | Critical regions must be short, make no arbitrary JNI calls, and must not block | These rules remain unchanged |

## 7. Conclusion

JEP 423 improves G1 latency when native code holds pointers to data in the Java heap. G1 pins the region containing that data to preserve the pointer while continuing to collect unpinned regions. This mechanism is useful for applications with JNI critical regions, but it is no substitute for proper pointer management: critical regions still need to be short, non-blocking, and always ended with the corresponding release function.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423)
- [Oracle JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
- [Oracle Java 26 Garbage-First (G1) Garbage Collector — Evacuation Failure](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html)
- [Java Native Interface Specification — JNI Functions](https://docs.oracle.com/en/java/javase/26/docs/specs/jni/functions.html)
