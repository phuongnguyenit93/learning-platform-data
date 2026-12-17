# Distinguishing Java References, Native Addresses, and Object Identity

In Java, a reference-type variable points to an object according to the language and JVM model. That does not mean the variable's value is always a physical memory address that a programmer can read, store, or perform pointer arithmetic on. The JVM is free to choose how references are represented, relocate objects when garbage collection (GC) runs, and optimize so that certain objects do not need to exist as separate memory regions.

Three concepts need to be separated: **Java reference**, **native memory address**, and **object identity**. A reference is a value used to access an object in Java; a native address is the location of a memory region in the process's address space; object identity identifies a specific object under Java semantics. They relate to one another at the implementation layer, but are not interchangeable.

## 1. Three concepts and the purpose of each

| Concept | Meaning | Who manages it? | What can it be used for? |
|---|---|---|---|
| Java reference | A value referencing an object or `null` in the Java/JVM model. | The JVM and runtime; Java code only manipulates it via reference semantics. | Reading fields, calling methods, passing objects, comparing same object with `==`. |
| Native address | Address of a memory region in the process's address space, typically represented by a native pointer. | Memory allocator, native library, or memory-management API. | Accessing native memory while the address remains valid and under proper ownership. |
| Object identity | Identity of a specific instance, distinct from other instances even if data matches. | The JVM guarantees semantics; programs observe it via `==` and certain APIs. | Checking whether two references point to the same object; building identity-based comparisons. |

For example, two variables `first` and `second` can reference the same object. They are two variables, yet there is only one object identity. Conversely, two objects can contain identical data while still having different identities. The internal address the JVM uses to access an object is not a Java contract for applications to identify objects.

```mermaid
flowchart TD
    A[Variable first: Java reference] --> O[Object X on heap]
    B[Variable second: Java reference] --> O
    C[Variable third: Java reference] --> P[Object Y on heap]
    O --> I[Object identity X]
    P --> J[Object identity Y]
    N[Native pointer] --> R[Separate native memory region]
```

`first` and `second` both reference object X, so `first == second` is `true`. Object Y may have the same field values as X yet is a different instance, so `first == third` is `false`. The native pointer in the diagram points to a separate native memory region; it is not implicitly the address of X or Y.

## 2. A Java reference is an abstract value, not a manipulable C pointer

### 2.1 How Java uses references

In Java code, variables of class, interface, or array type are reference variables. A variable can hold `null` or a reference to an instance compatible with its declared type.

```java
class Customer {
    String name;
}

Customer first = new Customer();
Customer second = first;

second.name = "Lan";
System.out.println(first.name); // Lan
```

`first` and `second` are two reference variables. The assignment `second = first` copies the reference value; it does not copy the object. Because both point to the same instance, modifying the object via `second` is also visible when reading via `first`.

Java does not provide reference addition/subtraction like pointer arithmetic in C/C++. You cannot write `first + 1` to move to the next object on the heap, nor can you dereference an arbitrary integer into a valid object.

### 2.2 The JVM does not mandate a specific reference representation

The JVMS defines the semantics of reference values, bytecode, and runtime data areas; it does not mandate that a reference must be a direct native address of fixed size. An implementation may use direct pointers, compressed references, handles, or other internal representations.

In 64-bit HotSpot, **Compressed Oops** can represent some object references as compressed values instead of full 64-bit pointers. The JVM decodes the value when it needs to access the object. Whether this mechanism is enabled depends on heap configuration, architecture, and build.

Therefore, you should not assume:

- Every Java reference is always 4 or 8 bytes long.
- A reference value can be printed as a meaningful native address.
- Two references with the same bit pattern at one point in time will retain that same bit pattern after GC or across runs.
- Object header layout, field offsets, and class pointer encoding are identical across all JVMs.

These are implementation details. When you need to understand object sizes for footprint analysis, use tools appropriate for the exact JVM and version running, and treat the results as a description of that implementation rather than a language rule.

### 2.3 The JIT can eliminate physical objects while preserving semantics

The JVM does not always have to allocate a heap object for every `new` expression. The JIT can apply escape analysis and scalar replacement: if an object does not escape the required scope and its fields can be decomposed into separate values, the runtime can eliminate the physical allocation.

Example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int sumCoordinates() {
    Point point = new Point(10, 20);
    return point.x + point.y;
}
```

If the JIT proves `point` does not escape and can replace the object with the two values `x` and `y`, it may avoid creating a physical object. Observable behavior must still remain equivalent to a valid Java program. This shows that not every object identity in source code corresponds to an observable heap address at all times.

## 3. Object identity differs from content and address

### 3.1 `==` checks for the same instance

For two reference-type expressions, `==` checks whether both reference the same object or both are `null`.

```java
String a = new String("JVM");
String b = new String("JVM");
String c = a;

System.out.println(a == b); // false: two separate objects
System.out.println(a == c); // true: same object
System.out.println(a.equals(b)); // true: equal content
```

`a` and `b` have the same string content yet are two distinct instances. `c` is merely another reference to the instance that `a` points to.

### 3.2 `equals()` usually expresses domain/business equality

`equals()` is a method that can be overridden to define when two objects are considered equal by content or business rules. For example, two `Money` objects with the same currency and amount may be considered equal even though created as two separate instances.

```java
String left = new String("runtime");
String right = new String("runtime");

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // true
```

Do not use `equals()` when the real question is "is this the exact original object instance?". Conversely, do not use `==` to compare string contents or object values if the type's contract requires logical equality.

### 3.3 `System.identityHashCode()` is neither an address nor a unique ID

`System.identityHashCode(object)` returns the object's identity hash code, even if the class overrides `hashCode()`. For the same object during its lifetime, the identity hash code value stays stable per the API contract.

However, the identity hash code:

- Is not a memory address.
- Is not guaranteed to be unique across different objects; collisions are allowed.
- Is not a stable ID across JVM runs.
- Should not be used as a unique key for storing objects in external systems.

Example:

```java
Object one = new Object();
Object two = new Object();

int oneHash = System.identityHashCode(one);
int sameOneHash = System.identityHashCode(one);

System.out.println(oneHash == sameOneHash); // true
System.out.println(one == two);             // false
```

There is no guarantee that `oneHash != System.identityHashCode(two)`. Two different objects can have the same identity hash code. If you need to check identity, use `==`; if you need a business or distributed ID, generate a dedicated ID such as a UUID or database key.

### 3.4 `IdentityHashMap` uses identity instead of `equals()`

`IdentityHashMap` is a specialized collection that uses `==` to compare keys instead of `equals()`. It suits algorithms needing to distinguish instances, such as traversing object graphs, detecting cycles, or storing metadata per exact object identity.

```java
import java.util.IdentityHashMap;
import java.util.Map;

Map<Object, String> labels = new IdentityHashMap<>();

String first = new String("same");
String second = new String("same");

labels.put(first, "object-1");
labels.put(second, "object-2");

System.out.println(labels.size()); // 2
```

With `HashMap`, these two string keys are considered equal by `equals()`, so the second entry would replace the first entry's value. With `IdentityHashMap`, they are two distinct instances, so both entries are kept.

Object identity also differs from **class identity**. Two objects can be two distinct instances of the same `Class<?>`; conversely, two objects can have the same binary class name yet different `Class<?>` objects if defined by different class loaders. `object.getClass()` returns the object's class identity, whereas `object == other` compares the identity of two instances.

## 4. GC can relocate objects while identity is preserved

### 4.1 Collectors can move objects

Some GCs use copying, compaction, or evacuation to move live objects to another memory region. Relocating helps reclaim free space, reduce fragmentation, or serve heap management strategies.

```mermaid
flowchart LR
    subgraph Before[Before GC]
        A1[Object A at region X]
        B1[Object B at region Y]
    end
    subgraph After[After relocation]
        A2[Object A at region Z]
        B2[Object B at region W]
    end
    A1 -. GC relocate .-> A2
    B1 -. GC relocate .-> B2
```

After an object is moved, the JVM updates references managed by the runtime so the application continues accessing the right object. To the Java program, the object remains the same instance: `==` between references to that object retains its semantics, field state is preserved, and per contract the identity hash code does not turn into the identity of a different object.

Not every GC moves every object; some collectors or heap regions do not move objects. However, Java applications must not rely on an assumption that an object will always stay at the same address. The JVM implementation has the right to choose its GC strategy.

### 4.2 Why is keeping an object address in native code dangerous?

If native code obtains an internal address of an object and saves it, GC may move the object while native code still holds the old address. The pointer could then point to memory that has been reused or no longer holds the original object.

This is one reason JNI does not define `jobject` as a plain C pointer to the object layout. A JNI reference is an opaque handle managed by the JVM. Native code must use JNI APIs to access and retain references rather than interpreting them directly as object addresses.

## 5. What is a native address?

### 5.1 An address belonging to the process's memory space

A native address is the location of a memory region within the process's virtual address space. Native code can represent addresses with pointers such as `void*`, `char*`, or typed pointers.

That memory region may come from:

- `malloc()`/`free()` or a native library allocator.
- Direct buffer memory allocated off-heap by the JVM/runtime.
- OS APIs such as memory mapping.
- The Foreign Function & Memory API in modern Java.
- A native memory region passed in from a device, library, or external runtime.

A native address is meaningful only within the process's address space and while the memory region remains allocated. You cannot persist that address as a long-term ID, pass it to another process, and assume it still points to the same data.

### 5.2 A native address is not synonymous with an object address

A direct `ByteBuffer` is a Java object on the heap, yet the data region it represents may reside off-heap. The native address obtained from the buffer is the address of the native data region, not the address of the `ByteBuffer` object.

```text
Java heap                          Native memory
----------                         -------------
ByteBuffer object  --------------> byte data region
  position                         address P
  limit                            capacity
  capacity
  metadata
```

The Java object holds metadata and access to the data region; the native address points to the payload bytes. The two lifecycles are related yet distinct: the wrapper object can become unreachable, while the native region must be freed according to the management mechanism of the buffer/runtime or the owning API.

### 5.3 Object addresses cannot be obtained via standard Java APIs

Java SE does not provide a portable API to obtain the native address of an object on the heap. Techniques relying on `Unsafe`, reflection into internal fields, or inferring from object headers are implementation-dependent, can break across versions, and risk memory errors.

`Instrumentation.getObjectSize()` (if an agent is present) estimates the shallow size of an object per implementation; it does not return the object address and does not include the entire referenced object graph.

Tools such as JOL can help inspect the object layout of a specific JVM. The results describe only the running build, flags, and architecture; observed offsets or headers must not be used as an application contract.

## 6. JNI references are opaque handles, not object pointers

### 6.1 `jobject` and types of JNI references

When Java calls a native method, object arguments are passed to native code as JNI references such as `jobject`, `jclass`, `jstring`, or related subtypes. These are opaque handles managed by the JVM. Native code must not dereference them as structs containing object fields.

JNI has three main reference kinds:

| Kind | Lifetime | Usage |
|---|---|---|
| Local reference | Typically valid during the current native method call; automatically freed when the native method returns. | Accessing objects within the scope of a JNI call. |
| Global reference | Persists across multiple native method calls until `DeleteGlobalRef` is called. | Keeping an object alive when native code needs a reference beyond a single call. |
| Weak global reference | Does not keep the object alive; can be cleared by GC when the object is no longer strongly reachable. | Caches or native links that must not prevent object reclamation. |

JNI references should not be compared with the C pointer operator `==` to conclude two handles represent the same object. Use `IsSameObject`:

```c
if ((*env)->IsSameObject(env, refA, refB)) {
    /* Two JNI references represent the same object or both are null. */
}
```

Two distinct handles can still represent the same object. Conversely, how the JVM represents handles is not something native code is permitted to rely on.

### 6.2 Local references in loops

Local references are automatically freed when a native method returns, but if a native method creates many local references in a long loop, they can accumulate and exhaust the local reference table.

You can proactively delete references:

```c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(env, array, i);
    if (item == NULL) {
        continue;
    }

    process_item(env, item);
    (*env)->DeleteLocalRef(env, item);
}
```

Or use `PushLocalFrame`/`PopLocalFrame` to manage a group of local references within a nested scope. For global references, native code must call `DeleteGlobalRef` when keeping the object alive is no longer needed.

### 6.3 Keeping an object across multiple native calls

If native code needs to retain an object after the native method returns, do not save a local reference and reuse it in a later call. Create a global reference instead:

```c
jobject global = (*env)->NewGlobalRef(env, localObject);
if (global == NULL) {
    /* Handle reference allocation failure or pending exception. */
}

/* Store global in a lifecycle-managed native structure. */

/* When no longer needed: */
(*env)->DeleteGlobalRef(env, global);
```

A global reference keeps the object reachable from the GC's perspective. Forgetting to delete a global reference prevents the object and objects it retains from being collected, causing a memory leak. This is why the lifecycle of a JNI reference must be tied to the lifecycle of the native resource.

A weak global reference can be cleared by GC. Before using it, native code must check using the appropriate JNI API and never assume the referent still exists.

## 7. Accessing native memory regions via direct ByteBuffer

`ByteBuffer.allocateDirect()` creates a buffer whose data is stored off-heap according to runtime mechanisms. JNI can obtain the data region's address via `GetDirectBufferAddress()` if the implementation supports that direct buffer.

Java:

```java
import java.nio.ByteBuffer;

public class NativeBridge {
    static native void consume(ByteBuffer buffer);

    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024);
        buffer.putInt(42);
        buffer.flip();
        consume(buffer);
    }
}
```

Native code (JNI illustration):

```c
#include <jni.h>
#include <stdint.h>

JNIEXPORT void JNICALL
Java_NativeBridge_consume(JNIEnv *env, jclass type, jobject buffer) {
    void *address = (*env)->GetDirectBufferAddress(env, buffer);
    jlong capacity = (*env)->GetDirectBufferCapacity(env, buffer);

    if (address == NULL || capacity < 0) {
        return; /* Buffer is not direct or runtime does not support access. */
    }

    /* For ByteBuffer, capacity is measured in bytes. */
    if (capacity > 0) {
        unsigned char *bytes = (unsigned char *) address;
        consume_bytes(bytes, (size_t) capacity);
    }
}
```

The returned address is the address of the direct buffer's data, not the address of the `ByteBuffer` object. Native code must respect capacity bounds, alignment, byte order, and data synchronization between Java and native. Do not access past buffer bounds and do not free memory owned by the runtime.

If native code needs to hold onto the pointer after the native method ends, there must be a clear ownership design: retain a global reference to the buffer when the wrapper must stay alive, and define when the buffer/native memory is released. Do not save a pointer and assume the data region will exist indefinitely.

## 8. Java arrays and native pointers

JNI provides APIs such as `GetIntArrayElements`, `GetByteArrayElements`, or `GetPrimitiveArrayCritical` to access primitive array data. These APIs may return a direct pointer to the data region or a temporary copy, depending on the implementation.

Therefore, native code must always call the corresponding release function:

```c
jboolean isCopy = JNI_FALSE;
jbyte *elements = (*env)->GetByteArrayElements(env, array, &isCopy);
if (elements == NULL) {
    return; /* There may be a pending exception. */
}

jsize length = (*env)->GetArrayLength(env, array);
process_bytes(elements, length);

(*env)->ReleaseByteArrayElements(env, array, elements, 0);
```

The `mode` parameter of `ReleaseByteArrayElements` determines how changes are synchronized if the API returned a copy; `0` requests copy-back if needed and frees the copy. `JNI_ABORT` discards changes on a copy; `JNI_COMMIT` commits changes without necessarily freeing the temporary buffer immediately. Read the API contract carefully and always release appropriately.

`GetPrimitiveArrayCritical` and `GetStringCritical` have stricter constraints. The JVM may need to pin data or return a copy; inside a critical section, native code must avoid blocking/long operations or calling disallowed JNI functions. Keep critical sections short and always call the matching release function.

Do not assume a pointer from `GetByteArrayElements` is the address of the array object on the heap or can be retained after release. After calling release, the pointer is no longer valid to use.

## 9. Native memory and the Foreign Function & Memory API

Modern Java provides the Foreign Function & Memory (FFM) API for working with native memory regions that have explicit lifetimes and access permissions. In modern JDKs, `MemorySegment` represents a memory region and `Arena` manages the scope/lifetime of that region.

Example using the API standardized in JDK 22:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(1024);
            segment.set(java.lang.foreign.ValueLayout.JAVA_INT, 0, 42);

            int value = segment.get(java.lang.foreign.ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        } // Arena closes: native memory in scope is freed.
    }
}
```

`MemorySegment` is a Java object describing a memory region; it is neither a Java reference to a heap object in the ordinary sense nor an object ID. `Arena` defines the lifetime of the native memory region. When the arena closes, subsequent accesses through segments belonging to that scope are rejected per API rules.

The FFM API enforces lifetimes and access permissions more clearly than storing arbitrary raw pointers. Even so, you must still avoid accessing segments after scope closure, out-of-bounds accesses, or sharing memory under an invalid thread-access mode.

## 10. Object identifiers in diagnostic tools

### 10.1 Heap dumps and object IDs

Some heap dump formats or analysis tools display an object ID, object address, or internal identifier to link nodes within the same snapshot. These values serve the tool, not as Java references usable in an application.

You should not:

- Save an object ID from a heap dump and use it to locate an object in another run.
- Compare IDs across two heap dumps to conclude with certainty that two objects are the same instance.
- Interpret an address value in a heap dump as a pointer that can be dereferenced from native code.

When analyzing a heap dump, use retained size, dominator tree, GC roots, classes, and reference paths to understand the object graph. If you need to identify an object in application logic, add a business ID or purposeful logging rather than relying on memory addresses.

### 10.2 JFR and logs

Java Flight Recorder can record allocation samples, classes, stack traces, and related runtime events. This data is useful for finding where many objects are created or retained long-term, yet you should not treat an address displayed by a tool as a persistent object ID across GCs or recordings.

To inspect identity in code, you can log:

```java
static void logObject(String label, Object value) {
    System.out.printf(
            "%s class=%s identityHash=%08x%n",
            label,
            value == null ? "null" : value.getClass().getName(),
            System.identityHashCode(value));
}
```

This log only assists diagnostics. Identity hashes can collide; if you need to verify with certainty that two references in the same process point to the same object, compare them with `==` where both are accessible.

## 11. Common native bugs when confusing references and addresses

| Bug | Cause | Prevention |
|---|---|---|
| Use-after-free | Native code uses a pointer after memory was freed or its scope closed. | Tie pointer to clear owner/lifetime; never use after `free`, `close`, or closing `Arena`. |
| Double free | Two components both think they own the memory and free it twice. | Establish a single owner or an explicit ownership-transfer contract. |
| Native memory leak | Memory allocated via a native allocator is never freed. | Use RAII/`AutoCloseable`, FFM `Arena`, or matching cleanup. |
| JNI local reference leak | Creating too many local references in a long native method. | `DeleteLocalRef`, `PushLocalFrame`, and `PopLocalFrame`. |
| JNI global reference leak | Creating global references without calling `DeleteGlobalRef`. | Manage global refs alongside resource/object lifecycle. |
| Stale object pointer usage | Holding internal heap object addresses across GC or after invalidation. | Do not take/save object addresses; use JNI handles and standard APIs. |
| Corrupted array data | Retaining pointer after `Release...` or forgetting to release. | Pair Get/Release calls and follow mode/copy semantics. |
| Direct memory exhaustion | Creating many direct buffers or retaining buffers/native regions too long. | Monitor direct memory, bound allocations, and manage buffer lifetimes. |

## 12. Workflow for choosing the right concept in design

When a Java/native component needs to exchange data, clarify the requirement first:

1. **Need to access a Java object?** Hold a Java reference in Java code; in JNI use `jobject`/`jclass` and JNI APIs. Do not convert object references into homemade addresses.
2. **Need to know if two variables hold the same instance?** Use `==`; use `IdentityHashMap` if a data structure needs equality by identity.
3. **Need to compare values/business equality?** Use `equals()` or a clearly defined business key.
4. **Need to log an identifying hint for an object?** You may use `System.identityHashCode()` as supporting info, but do not treat it as a unique ID or address.
5. **Need native code to access bytes?** Use direct `ByteBuffer`, JNI array access, or FFM `MemorySegment`; obtain addresses only through APIs designed for that native region.
6. **Need to retain memory longer than one call?** Keep a valid owner, use a global reference if a Java object must remain alive, and have an explicit close/free procedure.
7. **Need to understand footprint or object layout?** Use heap dumps/JFR/JOL and tools appropriate for the running JVM; do not embed internal layout results into portable logic.

## 13. Key points to remember

- A Java reference is a reference value under the JVM model, not a C/C++ pointer on which applications can do pointer arithmetic.
- The JVM does not mandate reference representation; compressed oops, handles, or JIT optimizations can cause physical addresses/sizes to differ.
- Object identity is instance identity; `==` checks same object, whereas `equals()` usually checks content or business equality.
- `System.identityHashCode()` is not an address and is not guaranteed unique; collisions are permitted.
- GC can move objects and update runtime-managed references; object identity is still preserved under Java semantics.
- A native address points to a memory region in the process, usually with its own owner and lifetime; a direct buffer address points to the native payload, not the wrapper object's address.
- JNI `jobject` is an opaque handle. Use `IsSameObject`, manage local/global/weak global references properly, and do not dereference handles as pointers.
- JNI array/string access may return direct pointers or copies; always release via the proper API and do not use pointers after release.
- FFM `MemorySegment` and `Arena` provide an explicit scope/lifetime model for native memory; do not confuse a segment with an object reference.
- Heap dump object IDs, JFR data, and identity hashes are diagnostic data; do not use them as addresses or persistent IDs across runs.
