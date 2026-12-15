# JNI critical regions via `GetPrimitiveArrayCritical` and `GetStringCritical`

JNI allows native code to access primitive array and `String` data in the Java heap through two function pairs: `GetPrimitiveArrayCritical` / `ReleasePrimitiveArrayCritical` and `GetStringCritical` / `ReleaseStringCritical`. These functions can help avoid copying large amounts of data, but in return they create a *critical region* with strict constraints: the region must be kept very short, arbitrary JNI functions must not be called, and operations that may block must not be performed.

In JDK 22, G1 was enhanced via JEP 423 so it can continue garbage collection while a JNI critical region is active through region pinning. Two layers of knowledge should be distinguished: the JNI critical functions have existed since JDK 1.2 and remain in the current JNI Specification; the JDK 22 change is how G1 handles objects whose pointers are held by native code. Region pinning is an implementation detail of G1 and does not remove the constraints of the JNI contract.

## 1. What is a JNI critical region?

A Java object is typically moved by the garbage collector when collecting and compacting the heap. If native code holds a raw pointer to elements of a Java array or the contents of a `String`, that pointer can become invalid if the object is moved.

JNI provides function pairs to acquire and release pointers:

```text
Java heap object
      |
      | GetPrimitiveArrayCritical / GetStringCritical
      v
Native pointer
      |
      | native code reads or processes data briefly
      v
ReleasePrimitiveArrayCritical / ReleaseStringCritical
      |
      v
VM is notified that native code no longer holds the pointer
```

The interval from a `Get...Critical` call to its corresponding `Release...Critical` call is called a critical region or critical section. The VM may return the direct address of the data if possible, or create a copy and return a pointer to that copy. Therefore, a program must not assume that the pointer always points directly to the original memory of the Java object.

A critical region is designed for a short piece of native code, primarily reading or processing data in memory. It is not a mechanism for holding pointers across multiple native calls, storing pointers in global variables, performing I/O, or running long-running tasks.

## 2. The two JNI function pairs to know

### 2.1. Primitive array

JNI signatures:

```c
void * GetPrimitiveArrayCritical(
        JNIEnv *env,
        jarray array,
        jboolean *isCopy);

void ReleasePrimitiveArrayCritical(
        JNIEnv *env,
        jarray array,
        void *carray,
        jint mode);
```

`GetPrimitiveArrayCritical` takes a Java primitive array such as `jintArray`, `jbyteArray`, or `jdoubleArray`. It returns a pointer to the array elements, or `NULL` if a pointer cannot be obtained. The `isCopy` parameter may be `NULL`; if passed, the VM sets it to `JNI_TRUE` when a copy is returned and `JNI_FALSE` when no copy is made.

The pointer is valid only until the corresponding `ReleasePrimitiveArrayCritical` call. When releasing, you must pass the exact array and pointer received from that acquire call.

### 2.2. Java String

JNI signatures:

```c
const jchar * GetStringCritical(
        JNIEnv *env,
        jstring string,
        jboolean *isCopy);

void ReleaseStringCritical(
        JNIEnv *env,
        jstring string,
        const jchar *carray);
```

`GetStringCritical` returns a read-only pointer to the `jchar`s of a Java `String`. A `jchar` is a 16-bit UTF-16 code unit. If a character lies outside the Basic Multilingual Plane, it is represented as a surrogate pair, so the number of `jchar`s is not synonymous with the number of Unicode code points.

The function does not return a UTF-8 or modified UTF-8 string. Native code must use the length obtained via `GetStringLength` and handle UTF-16 code units properly. Obtain the length before entering the critical region; do not call `GetStringLength` while holding the critical pointer.

Unlike a primitive array pointer, the pointer from `GetStringCritical` is `const jchar *`: you must not modify the string contents through this pointer. Java `String` is also immutable.

## 3. Why must critical regions be restricted?

The JNI Specification requires native code not to run for too long between acquire and release. Inside a critical region:

- Do not call arbitrary JNI functions. Call only the corresponding release function to end the critical region.
- Do not make system calls or call APIs that may block and wait for another Java thread.
- Do not wait on I/O, network, locks, condition variables, semaphores, or other tasks.
- Do not call back into Java, create Java objects, or perform work that may trigger runtime processing.
- Do not retain the pointer after calling release.

A dangerous example is acquiring a pointer with `GetPrimitiveArrayCritical`, then waiting to read data from a pipe that only another Java thread can write to. If the Java thread needs GC or needs to make progress to complete the operation, the native thread can cause the system to stall or deadlock.

Inside a critical region, perform only short memory operations with predictable execution time, such as summation loops, comparisons, copies, or simple data transformations. If an algorithm needs to call potentially blocking libraries, perform complex allocations, or run for a long time, use a different array/string access API.

## 4. Example: reading a primitive array in a critical region

The following example sums an `int[]` in native code. The array length is obtained before entering the critical region; after acquiring the pointer, native code only iterates over the data and releases immediately.

```c
#include <jni.h>

static jlong sum_int_array(JNIEnv *env, jintArray array) {
    /* array must be non-NULL, as required by this helper's contract. */
    jsize length = (*env)->GetArrayLength(env, array);

    jint *elements = (jint *) (*env)->GetPrimitiveArrayCritical(
            env, array, NULL);
    if (elements == NULL) {
        /* A VM exception may already be pending, for example OOME. */
        return 0;
    }

    jlong sum = 0;
    for (jsize i = 0; i < length; i++) {
        sum += elements[i];
    }

    (*env)->ReleasePrimitiveArrayCritical(
            env, array, elements, JNI_ABORT);
    return sum;
}
```

`GetArrayLength` is called before `GetPrimitiveArrayCritical`, because it is another JNI function and should not be called inside a critical region. If acquiring returns `NULL`, there is no pointer to release; the example returns immediately while the VM may have already set a pending exception.

The example only reads the array, so it passes `JNI_ABORT`. When the pointer is a copy, this mode tells the VM to discard the copy without copying data back to the original array. If the VM pinned and returned a direct pointer, the mode cannot undo changes already written to the original memory. Since the example does not write data, there is no difference in outcome.

## 5. Release modes for primitive arrays

`ReleasePrimitiveArrayCritical` accepts `mode` just like the `Release<PrimitiveType>ArrayElements` family of functions:

| Mode | If the VM returned a copy | If the VM returned a direct pointer |
| --- | --- | --- |
| `0` | Copies contents back to the original array and frees the copy. | Unpins and ends access. |
| `JNI_COMMIT` | Copies contents back to the original array but keeps the copy; a final release is still needed to free it. | Mode is ignored; the pointer still refers to the original data. |
| `JNI_ABORT` | Frees the copy without copying changes back to the original array. | Mode is ignored; changes written directly still remain. |

In most cases, `0` is the most straightforward choice if native code modifies the array and wants to write results back to Java. `JNI_ABORT` is appropriate when only reading or when you do not want to copy a copy's data back to the array. Do not use `JNI_ABORT` as a rollback operation: if the VM returned a direct pointer and native code modified the data, the changes have already occurred in the original array.

`JNI_COMMIT` is not a final release when the VM has created a copy. After committing, native code must still call `ReleasePrimitiveArrayCritical` again with `0` or `JNI_ABORT` to end access and free the buffer.

## 6. Example: reading a Java String in a critical region

The following example sums the UTF-16 code units of a string. The length is read before acquiring; the pointer is used for the exact number of elements and released immediately after the loop.

```c
#include <jni.h>

static jlong sum_string_code_units(JNIEnv *env, jstring text) {
    /* text must be non-NULL, as required by this helper's contract. */
    jsize length = (*env)->GetStringLength(env, text);

    const jchar *characters = (*env)->GetStringCritical(
            env, text, NULL);
    if (characters == NULL) {
        /* A VM exception may already be pending. */
        return 0;
    }

    jlong sum = 0;
    for (jsize i = 0; i < length; i++) {
        sum += characters[i];
    }

    (*env)->ReleaseStringCritical(env, text, characters);
    return sum;
}
```

Do not use `strlen()` or search for a NUL byte on this pointer. `GetStringCritical` returns a sequence of `jchar`s with a known length, not a C string. Iterating using `GetStringLength` also avoids reading out of bounds of the string.

`GetStringCritical` has no release mode parameter. Always call `ReleaseStringCritical` with the exact `jstring` and pointer received. Do not substitute `ReleaseStringChars` or `ReleaseStringUTFChars`; each release function must match its corresponding acquire function.

## 7. G1 region pinning since JDK 22

Before JDK 22, a collector could have to delay or temporarily disable certain garbage collection activities while native code held a critical pointer, depending on the VM implementation. This could cause long critical regions to impact GC latency.

JEP 423 introduced *Region Pinning for G1* in JDK 22. With G1, the VM can keep objects referenced by native code in a safe location during a critical region while still collecting other heap regions. G1 does not need to disable all garbage collection just because a JNI critical region is active.

Practical implications:

- GC can still run and process unpinned regions.
- Objects currently used by native code are not moved for as long as the pointer needs protection.
- A region containing a pinned object might not be evacuated during a GC pause; G1 can attempt to collect that region in subsequent cycles.
- The GC log may record `Evacuation Failure: Pinned` when G1 cannot move a pinned object.

Region pinning does not turn critical regions into something that can be held for a long time. Pinned objects still restrict region evacuation, can reduce memory reclamation efficiency in a pause, and create extra work for later GCs. Therefore, the rule of keeping critical regions very short remains important.

### Collector and implementation limitations

JEP 423 is an improvement to G1 in HotSpot. It is not a Java API for applications to manually pin/unpin objects, nor does it change the JNI contract. You should not infer that every collector, JVM vendor, or runtime handles critical regions the same way G1 does. The JNI Specification still allows the VM to return either a direct pointer or a copy and still requires native code to obey critical region constraints.

## 8. Monitoring pinning and diagnosing JNI

When investigating GC latency or JNI issues, GC logging can be used:

```bash
java -Xlog:gc -jar app.jar
```

With G1, the log may contain `Evacuation Failure: Pinned`. This indicates that G1 encountered an immovable object during that evacuation; it may relate to a pointer held via `GetPrimitiveArrayCritical` or a similar JNI call. Do not rely on a single log line alone to conclude the entire cause of performance behavior; also examine pause times, GC frequency, heap occupancy, and how long native code holds pointers.

`-Xcheck:jni` helps detect some suspicious JNI usages, including making other JNI calls within a critical region:

```bash
java -Xcheck:jni -jar app.jar
```

On HotSpot JDK 27, certain severe JNI errors detected by `-Xcheck:jni` can cause the JVM to terminate with a fatal error, including calling other JNI functions inside a critical region. This option degrades performance, so it is primarily used during testing and diagnostics. It does not replace reviewing native code. Inspect all exit paths after acquire to ensure the pointer is released exactly once and no error branch holds the pointer past its intended lifetime.

## 9. When should other APIs be used?

The critical APIs are suitable when native code needs to access large data, performs short, non-blocking operations, and can complete immediately within a small section of code. If those conditions are not met, consider the following alternatives:

| Need | API to consider | Characteristics |
| --- | --- | --- |
| Only need a small slice of a primitive array | `Get<PrimitiveType>ArrayRegion` / `Set<PrimitiveType>ArrayRegion` | Copies a region of data into/out of a native buffer; does not hold a critical pointer. |
| Need an array pointer, but the operation cannot meet critical constraints | `Get<PrimitiveType>ArrayElements` / `Release<PrimitiveType>ArrayElements` | VM may pin or make a copy; must still be released properly. |
| Need to read a Java String with longer processing time | `GetStringChars` / `ReleaseStringChars` or `GetStringUTFChars` / `ReleaseStringUTFChars` | May return a copy; does not have the special restrictions of a critical region. |
| Need to copy String contents into a self-managed buffer | `GetStringRegion` or `GetStringUTFRegion` | Copies by region; does not hold a pointer to the Java String. |
| Building new native integration from modern Java | Foreign Function & Memory API | Standard API since JDK 22; enables calling native functions and managing foreign memory without JNI in many cases. |

Note that `GetStringUTFChars` uses JNI **modified UTF-8**, which is not always equivalent to standard UTF-8. If the native library requires standard UTF-8, explicit transcoding or an appropriate byte/length protocol is needed.

## 10. Common mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Forgetting to call the release function | The VM continues treating the data as held by native code; pinning/copying is not ended properly. | Ensure every branch after acquire calls release. |
| Calling another JNI function inside a critical region | Violates JNI constraints, risking deadlock or affecting GC. | Prepare data before acquire; only process the pointer and release. |
| Waiting on I/O or locks | The critical region is prolonged and may wait on a Java thread that needs to make progress. | Do not block; move I/O outside the critical region. |
| Retaining the pointer after release | The pointer is no longer valid; accessing it may cause memory corruption. | Do not store pointers in global state or use them after release. |
| Not checking `NULL` from the acquire function | May dereference an invalid pointer after an allocation failure. | Check the pointer before reading/writing. |
| Using `JNI_ABORT` to undo direct writes | If the VM pinned the object, changes were already written to the original array. | Only rely on `JNI_ABORT` to discard a copy; do not use it as a rollback. |
| Using `strlen()` on `GetStringCritical` | Reads the wrong data type and may read past the end of the string. | Use `GetStringLength` obtained beforehand and iterate by `jchar` count. |
| Assuming G1 pinning allows holding pointers for a long time | GC is still affected by pinned regions/objects and may incur evacuation failures. | Keep critical regions short regardless of the collector. |

## 11. Safe usage workflow

When you genuinely need to use JNI critical APIs, follow this order:

1. **Validate inputs** before acquiring; do not pass a null array or string.
2. **Fetch needed metadata** such as array/string length before the critical region.
3. **Acquire the pointer** using the right `Get...Critical` function; check for `NULL` immediately.
4. **Process very briefly** in native code; do not call other JNI functions, do not block, do not perform I/O, and do not call back into Java.
5. **Release immediately** with the right release function and matching object/pointer.
6. **Use results only after release**; never keep or access the old pointer.
7. **Benchmark on the target collector**; do not assume G1's pinning behavior applies to every JVM.

## 12. API status on current JDKs

As of 2026-11-25, JDK 27 is the latest feature release and JDK 25 is the latest LTS. The Java SE 27 JNI Specification still lists `GetPrimitiveArrayCritical`, `ReleasePrimitiveArrayCritical`, `GetStringCritical`, and `ReleaseStringCritical`; the documentation notes these functions have existed since JDK/JRE 1.2. They are not preview APIs or incubator APIs and remain part of current JNI, though they should be used only when critical access is truly needed and the accompanying constraints can be satisfied.

The new Java 22 feature in this topic is JEP 423: G1 Region Pinning. JEP 423 changes how G1 handles objects held by native code in JNI critical regions; it does not introduce those two JNI function pairs and does not relax JNI usage rules.

## 13. Key takeaways

- `GetPrimitiveArrayCritical` and `GetStringCritical` provide time-bounded pointers; the corresponding release function must be called.
- The VM may return either a direct pointer or a copy; always check the acquire result and do not rely on `isCopy` to alter logic.
- Critical regions must be short; no arbitrary JNI functions, no I/O, no lock waiting, and no blocking.
- `GetStringCritical` returns `const jchar *` containing UTF-16 code units, not a C string or UTF-8.
- Release mode `JNI_ABORT` cannot undo changes if the VM returned a direct pointer.
- JDK 22 JEP 423 enables G1 to continue GC via region pinning; pinned objects can still prevent a region from being evacuated during a pause.
- Region pinning is a G1 implementation detail, not a general guarantee for every collector/JVM.
- The JNI critical APIs still exist in the Java SE 27 JNI Specification; they are not preview or deprecated APIs.
- For long or potentially blocking operations, prefer region-copy APIs, `Get/Release...Elements`, string accessors, or the FFM API depending on the native contract.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423) — G1 change in JDK 22 to continue garbage collection during JNI critical regions.
- [Java Native Interface Specification — GetPrimitiveArrayCritical and ReleasePrimitiveArrayCritical (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html#GetPrimitiveArrayCritical,-ReleasePrimitiveArrayCritical) — signatures, pointers, critical region constraints, and release modes.
- [Java Native Interface Specification — GetStringCritical and ReleaseStringCritical (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html#GetStringCritical,-ReleaseStringCritical) — UTF-16 string access and critical constraints.
- [JNI Design Overview — Accessing Primitive Arrays (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/design.html#accessing-primitive-arrays) — rationale for pinning/copying and array access options.
- [Garbage-First (G1) Garbage Collector — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — pinned objects, evacuation failure, and how G1 handles immovable regions.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#extra-options-for-java) — behavior and diagnostic limits of `-Xcheck:jni`.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — standard API option for new native integration since JDK 22.
- [Java Downloads — Oracle](https://www.oracle.com/java/technologies/downloads/) — confirms JDK 27 is the latest release and JDK 25 is the latest LTS as of the article update.
