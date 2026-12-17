# JNI Local/Global References and Their Impact on Object Reclamation

The Garbage Collector (GC) can only reclaim a Java object when that object is no longer reachable from GC roots. JNI can introduce additional reference paths from native code into the Java heap. If native code retains a global reference, the referenced object stays alive even when Java code no longer holds any variable pointing to it. A local reference also keeps an object alive within its valid scope. Consequently, JNI references directly affect object reclamation and can cause memory retention if their lifecycles are not managed properly.

A JNI reference is a handle managed by the JVM, not an ordinary C/C++ pointer. The three important kinds are local references, global references, and weak global references. Local references are short-lived; global references keep objects alive until explicitly deleted; weak global references do not keep objects alive and can be cleared by GC. Understanding these differences helps prevent leaks, expired-reference bugs, and accesses to reclaimed objects.

This lesson belongs to the JNI and native code chapter of the `RUNTIME_JVM_RUNTIME` module. The content explains GC roots and reachability, the lifecycle of each JNI reference type, how to create/delete references, managing local references in loops and native threads, the impact of global references on class loaders, and how to investigate object retention using heap dumps and JVM tools.

## Objectives

After this lesson, you will be able to:

- Explain GC roots, reachability, and the conditions under which an object can be reclaimed.
- Distinguish JNI local, global, and weak global references.
- Describe how local and global references keep objects alive.
- Create, use, and release JNI references with proper lifecycles.
- Manage local references in long loops and native-created threads.
- Use weak global references when native code needs to cache objects without strong ownership.
- Avoid comparing references by address or using local references on the wrong thread.
- Identify memory retention caused by global references and class loaders.
- Use heap dumps, GC root paths, and JNI tools for investigation.

## 1. GC Roots and Object Reclamation

GC does not reclaim an object merely because a Java method's local variable went out of scope or the developer no longer intends to use the object. GC determines whether an object is still reachable by starting from a set of root points called GC roots and traversing references from there.

An object becomes eligible for reclamation when there is no longer any strong reference path from any GC root, according to Java's reachability rules. Common GC roots include:

- References from active thread stacks.
- Live static references.
- Certain references held by the JVM/runtime.
- JNI local references and JNI global references.
- Other JVM-implementation-specific roots.

JNI references are part of the reachability graph. Native code can keep an object alive even after all ordinary Java variables have disappeared.

### 1.1. Reachability Illustration

~~~text
GC roots
   |
   +--> Java static field ------> Object A
   |
   +--> Java thread stack -----> Object B
   |
   +--> JNI local reference ---> Object C
   |
   +--> JNI global reference --> Object D

Object D may retain additional objects:
Object D --> Object E --> Object F

If the global reference to Object D has not been deleted,
Objects D, E, and F remain strongly reachable.
~~~

It is not only the object directly held by native code that is kept alive. The entire subgraph of objects reachable from it via strong reference fields can also be retained.

### 1.2. Objects Are Not Reclaimed Immediately When a Reference Disappears

When a local/global reference is deleted, the object may become eligible for garbage collection if no other strong reference paths remain. That does not mean GC must reclaim the object at the exact moment of deletion.

GC runs according to the JVM's policies and timing. Therefore, seeing an object still present immediately after `DeleteGlobalRef` does not prove the deletion failed. Check reachability and heap trends across GC cycles rather than expecting instant disappearance.

## 2. JNI References Are Handles, Not Raw Pointers

Types such as `jobject`, `jclass`, `jstring`, and `jobjectArray` represent reference handles managed by the JVM. Native code must not assume that a handle's value is the physical address of the object on the heap.

The JVM may move objects during GC. JNI handles allow the JVM to maintain valid object access under the contract without requiring native code to know where the object currently resides in memory.

### 2.1. Do Not Dereference Handles

Do not do the following:

- Cast `jobject` to a C/C++ struct and read fields via guessed offsets.
- Store a `jobject` value as a raw pointer after the reference expires.
- Compare two `jobject` handles with `==` to conclude they point to the same object.
- Pass a local reference to another thread.

Use the JNI API to access fields, methods, and object identity.

### 2.2. Comparing Identity with `IsSameObject`

To check whether two JNI references represent the same Java object, use:

~~~c
jboolean same = (*env)->IsSameObject(env, first, second);
~~~

Do not use C address comparison. Two different handles can represent the same object; a handle can also become invalid after its lifecycle ends.

### 2.3. Inspecting Reference Type

JNI provides `GetObjectRefType` to determine the kind of a reference during diagnostics:

~~~c
jobjectRefType type = (*env)->GetObjectRefType(env, reference);
~~~

The result indicates whether the reference is local, global, weak global, or invalid. This is a diagnostic aid, not a substitute for designing explicit ownership and lifetime rules.

## 3. Three Types of JNI References

| Type | Keeps Object Alive? | Lifecycle | How to Release |
|---|---|---|---|
| Local reference | Yes | Typically until the native method returns; on directly attached native threads, requires explicit local frame/reference management | `DeleteLocalRef` or `PopLocalFrame`; auto-freed when native method returns |
| Global reference | Yes, strongly held | Until deleted by native code | `DeleteGlobalRef` |
| Weak global reference | Does not keep object alive | Can be cleared by GC when object is no longer strongly reachable | `DeleteWeakGlobalRef` |

Choose the reference type based on purpose:

- Use local references for temporary operations within a single native call.
- Use global references when native code must retain an object across multiple native calls or callbacks.
- Use weak global references when native code needs a non-owning handle, such as a cache entry that can be dropped if the object is collected.

## 4. Local References

A local reference is typically created when a JNI function returns an object or when native code creates an object reference. It is valid within the scope of the current native method invocation.

Example:

~~~c
JNIEXPORT void JNICALL
Java_com_example_NativeWorker_process(
        JNIEnv *env,
        jobject self,
        jobject input) {

    jclass inputClass = (*env)->GetObjectClass(env, input);
    if (inputClass == NULL) {
        return;
    }

    /* Use inputClass within this native method. */

    (*env)->DeleteLocalRef(env, inputClass);
}
~~~

Local references created inside a native method are automatically freed by the JVM when the native method returns. However, deleting them early with `DeleteLocalRef` is useful when a method creates many references or holds a native frame for a long time.

### 4.1. Local References and GC

While a local reference remains valid, the object is kept alive by that reference. For example, if a native method receives a `jobject input`, that object remains reachable via the local reference for as long as the native method holds a valid reference.

When the method returns, the invocation's local references are freed. If no other strong references remain, the object becomes eligible for GC.

### 4.2. Deleting Local References Early

In a loop processing many objects, delete each reference after use:

~~~c
for (jsize i = 0; i < count; i++) {
    jobject item = (*env)->GetObjectArrayElement(
            env, items, i);
    if (item == NULL) {
        if ((*env)->ExceptionCheck(env)) {
            return;
        }
        /* Java element can be null; handle per business logic and continue. */
        continue;
    }

    /* Process item. */

    (*env)->DeleteLocalRef(env, item);
}
~~~

If not deleted, local references accumulate until the native method finishes. For large arrays or long loops, increasing reference counts can put pressure on the reference table and keep objects alive longer than necessary.

### 4.3. `PushLocalFrame` and `PopLocalFrame`

JNI provides `PushLocalFrame` and `PopLocalFrame` to manage groups of local references:

~~~c
if ((*env)->PushLocalFrame(env, 64) < 0) {
    return; /* Typically a pending exception exists if frame allocation fails. */
}

/* Create and use local references inside the frame. */

(*env)->PopLocalFrame(env, NULL);
~~~

`PopLocalFrame` frees all local references created inside the frame. If you need to retain one object reference to return outside the frame, pass that reference to `PopLocalFrame` per the API; the function returns a new local reference in the enclosing frame.

`PushLocalFrame` can fail if reference capacity cannot be allocated. Check for exceptions and do not continue as if the frame had been created.

### 4.4. `EnsureLocalCapacity`

`EnsureLocalCapacity` asks the JVM to ensure a certain number of local references can be created in the current native frame:

~~~c
jint result = (*env)->EnsureLocalCapacity(env, 32);
if (result < 0) {
    return;
}
~~~

This declares local reference capacity needs upfront. It does not replace deleting unneeded references or using local frames in loops that create many temporary objects.

## 5. Local References on Native-Created Threads

An easily overlooked point: local references created during a native method invocation are normally freed when the native method returns. However, a thread created by native code and attached to the JVM may call JNI outside any regular Java-to-native method invocation. Local references created on that thread are not automatically cleared after each JNI call; they may persist until the thread detaches.

If a long-lived native thread repeatedly calls JNI, local references can accumulate. Use `DeleteLocalRef` or `PushLocalFrame`/`PopLocalFrame` per unit of work.

### 5.1. Loop Pattern on an Attached Native Thread

~~~c
for (;;) {
    if ((*env)->PushLocalFrame(env, 32) < 0) {
        break;
    }

    /* Look up classes, create objects, or get temporary arrays. */
    /* Process one unit of work. */

    (*env)->PopLocalFrame(env, NULL);

    /* Wait for or fetch the next task. */
}
~~~

In this example, each iteration has its own local frame. When `PopLocalFrame` runs, temporary local references inside the frame are freed.

### 5.2. Local References Must Not Be Passed to Another Thread

A local reference is scoped to the thread and native frame that created it. Do not place a local reference onto a queue for another native thread to use. To share an object across threads, create a global reference and ensure the receiving thread is attached to the same JVM.

When the receiving thread uses a global reference, it can create its own local reference if needed to retain the object within a unit of work.

## 6. Global References

A global reference is created with `NewGlobalRef`:

~~~c
jobject global = (*env)->NewGlobalRef(env, localObject);
if (global == NULL) {
    /* Do not proceed using global; an exception may be pending. */
    return;
}
~~~

A global reference keeps the object alive until native code calls `DeleteGlobalRef`:

~~~c
(*env)->DeleteGlobalRef(env, global);
global = NULL;
~~~

Unlike local references, global references persist across multiple native method invocations and can be used from any thread attached to the same JVM.

### 6.1. Global References Are Strong GC Roots

When native code holds a global reference to object A:

~~~text
JNI global reference
        |
        v
     Object A
        |
        +----> Object B
        |
        +----> Object C
                  |
                  +----> Object D
~~~

Object A remains reachable from a GC root. Objects B, C, and D can also remain reachable through strong reference fields.

If native code forgets `DeleteGlobalRef`, the entire object graph behind it can be retained. This is a form of memory retention even when Java code no longer uses those objects.

### 6.2. Global References Must Have an Owner and Lifecycle

Every global reference needs explicit rules:

- Where the reference is created.
- Which component owns the reference.
- When the reference becomes active.
- When the reference is no longer used.
- Where `DeleteGlobalRef` is called.
- How initialization failure or application shutdown is handled.

Do not create global references for every object "just in case." Retain only objects that truly need to outlive the current native method call.

### 6.3. Example: Retaining a Callback

A native library may retain a callback object to invoke Java when work completes:

~~~c
static jobject callbackGlobal = NULL;

JNIEXPORT void JNICALL
Java_com_example_NativeBridge_registerCallback(
        JNIEnv *env,
        jobject self,
        jobject callback) {

    jobject replacement = (*env)->NewGlobalRef(env, callback);
    if (replacement == NULL) {
        return;
    }

    /* This simple example assumes calls are serialized.
       Production code needs synchronization when replacing or using the callback. */
    if (callbackGlobal != NULL) {
        (*env)->DeleteGlobalRef(env, callbackGlobal);
    }
    callbackGlobal = replacement;
}

JNIEXPORT void JNICALL
Java_com_example_NativeBridge_clearCallback(
        JNIEnv *env,
        jobject self) {

    if (callbackGlobal != NULL) {
        (*env)->DeleteGlobalRef(env, callbackGlobal);
        callbackGlobal = NULL;
    }
}
~~~

This example illustrates ownership, not a complete thread-safe implementation. If callbacks can be invoked concurrently with clearing or registration, you need a mutex and safe reference-retention rules during callback execution. Never delete a global reference while another thread is actively using it.

### 6.4. `DeleteGlobalRef` Does Not Force Immediate GC

After `DeleteGlobalRef`, the object only loses one strong root. If a Java static field, thread stack, another global reference, or another object still points to it, the object remains reachable.

If no strong path remains, the object becomes eligible for GC. Actual reclamation timing is determined by the collector.

## 7. Weak Global References

A weak global reference is created with `NewWeakGlobalRef`:

~~~c
jweak weak = (*env)->NewWeakGlobalRef(env, object);
if (weak == NULL) {
    return;
}
~~~

A weak global reference does not keep the object alive. If the object is no longer strongly reachable, GC can reclaim the object and the weak reference can become cleared. Native code must check its state before using it.

### 7.1. Promoting a Weak Reference to a Local Reference

The safe way to use a weakly referenced object is to create a local reference:

~~~c
jobject local = (*env)->NewLocalRef(env, weak);
if (local == NULL) {
    /* The object was reclaimed or the weak reference is no longer valid. */
    return;
}

/* Use local within the current scope. */

(*env)->DeleteLocalRef(env, local);
~~~

If `NewLocalRef` returns `NULL`, do not continue using the object as though it were alive. Creating a local reference establishes a strong reference within the local scope, preventing the object from being reclaimed while valid processing occurs.

### 7.2. Deleting Weak References

When native code no longer needs the weak handle:

~~~c
(*env)->DeleteWeakGlobalRef(env, weak);
weak = NULL;
~~~

A weak global reference is still a native handle resource that must be freed. Failing to delete it can grow the number of managed handles even though it does not keep the referent object alive.

### 7.3. When to Use Weak Global References

Typical use cases:

- A native cache holding handles to Java objects without letting the cache dictate object lifetime.
- The native side storing an optional callback that Java can discard when no longer used.
- Native code maintaining an observational link to an object that GC may collect.

Do not use a weak reference if a native operation requires the object to remain alive until completion. When object survival must be guaranteed, use a global reference or a local reference scoped to the operation.

### 7.4. Weak Global References vs. `java.lang.ref.WeakReference`

A weak global reference is JNI's native-side weak handle mechanism. `java.lang.ref.WeakReference` is a Java standard library abstraction. Neither keeps the referent alive in terms of strong reachability, yet their APIs, management, and observability differ.

Do not treat a weak JNI reference as a Java `WeakReference` object. Choose the mechanism based on which side owns and accesses the reference.

## 8. Comparing Local, Global, and Weak Global References

| Criterion | Local | Global | Weak Global |
|---|---|---|---|
| Keeps object alive | Yes | Yes | No |
| Survives native method return | No, for standard invocations | Yes | Handle can persist, but referent may be collected |
| Usable from other threads | No | Yes, if thread is attached to same JVM | Yes, but referent must be checked |
| Automatically freed | When native method returns; attached native threads require explicit management | No | No |
| Deletion API | `DeleteLocalRef`/`PopLocalFrame` | `DeleteGlobalRef` | `DeleteWeakGlobalRef` |
| Main risk | Accumulating local refs, out-of-scope usage | Unintentionally retaining objects/class loaders | Using referent after GC reclamation |
| Typical use case | Temporary objects during a native call | Callbacks or native state requiring strong retention | Non-owning caches/associations |

## 9. Impact on Class Loaders and Plugins

A global reference can keep alive not only a single object, but the entire class loader that defined that object's class.

For example, an application using a plugin class loader:

~~~text
Native global reference
        |
        v
Plugin callback object
        |
        v
Plugin class
        |
        v
Plugin ClassLoader
        |
        +--> Related classes and metadata
~~~

If a native library holds a global reference to a plugin's callback, the plugin class loader may fail to be reclaimed. Even after the application removes the plugin from the Java registry, the callback object remains pinned by the JNI global reference.

### 9.1. Why Is This a Class Loader Leak?

A class loader can only be reclaimed when no strong reference paths keep it or its classes/objects alive. A global reference to a plugin object creates a live retention path through class metadata back to the class loader.

Consequences:

- Class metadata is not reclaimed.
- Plugin objects continue to exist.
- Metaspace can grow across repeated reloads.
- Each plugin reload can leave behind an old class loader generation.

### 9.2. Do Not Rely on `JNI_OnUnload` to Free Global References Retaining a Class Loader

`JNI_OnUnload` may be invoked by the JVM when the class loader owning the native library is reclaimed. However, if a global reference held by that native library is keeping an object from that same class loader alive, the class loader may never become eligible for unloading. Waiting for `JNI_OnUnload` to delete the very reference blocking unloading creates a circular dependency.

Provide explicit lifecycle APIs such as `unregisterCallback`, `close`, or `destroy` so Java actively instructs native code to delete global references before discarding the plugin.

### 9.3. Safe Plugin Design

- Give each plugin its own native context if native state is required.
- On unload, stop accepting new callbacks.
- Wait for in-flight callbacks to complete.
- Delete global and weak global references.
- Release native state and threads.
- Only then drop Java references and the class loader.

Do not delete references while another native thread is still using them. Lifecycle transitions must be synchronized between Java and native code.

## 10. Common Reference Lifecycle Mistakes

### 10.1. Forgetting `DeleteGlobalRef`

Native code keeps a global reference after a request or plugin finishes. The object and its entire object graph can be kept alive indefinitely.

### 10.2. Using a Local Reference After the Native Method Returns

Storing a local reference in a C global variable and using it in a subsequent JNI call is invalid. The reference is out of scope. If retention across calls is required, create a global reference.

### 10.3. Using a Local Reference on Another Thread

A local reference belongs to the thread/frame that created it. Sharing it across threads can cause JNI errors or invalid behavior. Create a global reference to share objects among attached threads.

### 10.4. Using a Weak Reference Without Promoting to a Strong Local Reference

An object can be reclaimed by GC between operations if native code does not create a strong local reference. Promote a weak handle to a local reference before use and check for `NULL`.

### 10.5. Double Deletion or Use After Deletion

After `DeleteGlobalRef`, `DeleteWeakGlobalRef`, or `DeleteLocalRef`, do not continue using the deleted handle. Setting the native variable to `NULL` is a helpful convention to reduce accidental reuse, though it does not replace thread synchronization.

### 10.6. Global References Retaining Callbacks Across Shutdown

If shutdown does not unregister callbacks, native threads may keep calling into Java objects while the application is closing. This both keeps objects alive and can cause races or calls after dependencies have closed.

## 11. Investigating JNI-Related Object Retention

When the heap grows or class loaders fail to unload, identify which objects are retained and where their GC root paths begin.

### 11.1. Common Symptoms

- Post-GC heap occupancy steadily rises even as traffic drops.
- Callback or listener objects persist after unregistering.
- Each plugin reload leaves behind another old class loader.
- A group of objects has a dominator path originating from a JNI global reference.
- Native caches retain objects longer than their business lifecycle.

### 11.2. Heap Dumps

On HotSpot, you can capture a heap dump:

~~~bash
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Taking a heap dump can pause the process or consume substantial time and disk space depending on heap size and capture mechanism. Schedule it thoughtfully and protect the file, as it may contain sensitive data.

Open the dump in a heap analyzer such as Eclipse MAT and inspect:

- GC roots of suspected objects.
- Path to GC roots.
- Dominator tree and retained heap.
- JNI global references if the tool/runtime displays this root category.
- Which class loader retains which classes/objects.

If the root path starts at a JNI global reference, locate the native component owning that handle. A heap dump can show the root type, though it does not necessarily reveal the exact C/C++ variable or module that created the reference.

### 11.3. Class Histograms

You can inspect a class histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

A histogram helps identify classes with growing instance counts or shallow sizes. It does not explain the full retained heap and does not directly identify what is retaining the objects.

### 11.4. Auditing Native Source

Search for:

- `NewGlobalRef` and `NewWeakGlobalRef`.
- `DeleteGlobalRef` and `DeleteWeakGlobalRef`.
- Static/global variables storing `jobject`.
- Callback registries.
- Native context creation/destruction.
- `JNI_OnLoad`/`JNI_OnUnload`.
- Error paths missing cleanup.
- Shutdown paths missing unregistration.

Build a pairing table matching every reference creation site with its release site. Every error, timeout, and cancellation branch must have corresponding lifecycle cleanup.

## 12. JNI Verification Tools and Their Limits

### 12.1. `-Xcheck:jni`

In test environments, you can enable:

~~~bash
java -Xcheck:jni -jar application.jar
~~~

This option instructs HotSpot to perform additional checks for invalid JNI usage, such as certain reference or call violations. It adds overhead and does not detect every logic leak. Use it to catch API misuse early in testing, not as proof that JNI code is completely safe.

### 12.2. `GetObjectRefType`

`GetObjectRefType` can help identify a reference's type during debugging. It does not indicate how many roots are keeping an object alive or what other roots exist.

### 12.3. Heap Dumps and GC Roots

Heap dumps are effective for tracing object retention paths. If you see a JNI global root, trace the native component and its lifecycle. If not, still inspect Java roots, thread stacks, static fields, and other retention sources.

### 12.4. NMT Does Not Count JNI References

Native Memory Tracking categorizes parts of HotSpot's native memory. It is not a counter for local/global references and does not replace heap root analysis.

A single JNI global reference can keep a large Java object alive without a corresponding rise in native allocations. Conversely, native code can leak `malloc` memory without retaining any Java objects.

## 13. Example: Callback Retained After Plugin Unload

Suppose an application loads plugins through separate class loaders. A plugin registers a callback with a native library. Native code creates a global reference to invoke the callback when events arrive.

Failure sequence:

1. The plugin loads and creates a callback object.
2. Native code calls `NewGlobalRef` and stores the handle.
3. The application unregisters the plugin on the Java side but forgets to call native `clearCallback`.
4. The Java registry no longer holds the plugin, yet the JNI global reference still holds the callback.
5. The callback keeps the plugin's classes and class loader alive.
6. Operators reload the plugin multiple times; old class loaders remain alive.
7. Metaspace and heap grow after every reload.

Remediation sequence:

1. When starting an unload, mark the plugin to stop accepting new events.
2. Stop native callback dispatch and wait for any in-flight callback to finish.
3. Call native `clearCallback` to run `DeleteGlobalRef`.
4. Free the native context and stop native workers if any.
5. Drop Java references to the plugin.
6. Inspect a heap dump after appropriate GC cycles to confirm old class loaders have no remaining root paths.

Do not call `DeleteGlobalRef` immediately while a callback is still running. A synchronization protocol is required to prevent use-after-delete on the native side.

## 14. API Design Rules for Reference Management

A sound JNI API should make ownership explicit.

Conceptual lifecycle example:

~~~text
register(callback)
    |
    +--> NewGlobalRef(callback)
    |
    +--> store reference in native context

dispatch(event)
    |
    +--> use callback while context is active
    |
    +--> synchronize with close

close()
    |
    +--> stop new dispatches
    |
    +--> wait for in-flight callbacks
    |
    +--> DeleteGlobalRef(callback)
    |
    +--> release native context
~~~

### 14.1. `close` Must Be Idempotent

If a `close` API can be called multiple times, subsequent calls must not re-delete an already deleted reference or free a native handle a second time. Maintain a closed state and synchronize state transitions.

### 14.2. Handling Exceptions and Initialization Errors

If `NewGlobalRef` fails, do not store a `NULL` handle as if registration succeeded. Check pending exceptions and release previously allocated native resources.

If a second initialization step fails after creating a global reference, delete the reference on the cleanup path.

### 14.3. Synchronizing Callbacks and `close`

If callbacks can run concurrently with `close`, define:

- Are new callbacks allowed to start once `close` has been called?
- Does `close` wait for in-flight callbacks?
- What mechanism safely keeps the reference valid for the duration of a callback?
- Which thread is responsible for deleting the global reference?
- What happens if a callback throws a Java exception?

Never use an unsynchronized global `jobject` variable in a multithreaded application.

## 15. JNI Reference Management Checklist

- Every reference is classified as local, global, or weak global.
- Local references do not escape native frames without proper promotion.
- Local references in long loops are deleted or scoped via local frames.
- Native-created threads explicitly manage local references and detach properly.
- Local references are never shared across threads.
- Every global reference has an owner, lifecycle, and `DeleteGlobalRef` call site.
- Weak global references are validated before use.
- Weak references are promoted to local references when stable object access is needed during processing.
- References are compared with `IsSameObject` rather than pointer addresses.
- Handles are never used after `DeleteLocalRef`/`DeleteGlobalRef`/`DeleteWeakGlobalRef`.
- Callback unregistration and plugin unloading delete references before dropping class loaders.
- `close` synchronizes with running callbacks and is safe to call multiple times.
- Heap dumps and GC root analysis are used when retention is suspected.
- NMT is not treated as a JNI reference counter.

## 16. Common Misconceptions

1. **“Local references do not keep objects alive.”** False. They keep objects reachable as long as the local reference remains valid.
2. **“Global references expire automatically when a native method returns.”** False. They persist until native code calls `DeleteGlobalRef`.
3. **“Weak global references keep objects alive just like global references.”** False. GC can reclaim the referent of a weak global reference.
4. **“Deleting a global reference makes the object disappear immediately.”** False. The object simply becomes eligible for GC if no other strong paths exist.
5. **“`jobject` is a stable memory address.”** False. It is a JVM-managed handle.
6. **“Two `jobject` values are equal if their pointer values match.”** Do not rely on that. Use `IsSameObject`.
7. **“Local references can be passed to another native thread.”** False. Use global references to share across attached threads.
8. **“Local references on a native-created thread clean themselves up after each JNI call.”** Do not assume that. Manage local frames/references and detach according to thread lifecycle.
9. **“`JNI_OnUnload` will always free a global reference retaining a class loader.”** False. That very reference can prevent the class loader from becoming eligible for unloading.
10. **“NMT growth is required to prove a JNI reference leak.”** False. NMT does not count JNI references; heap root analysis is needed.
11. **“`-Xcheck:jni` catches all memory retention.”** False. It checks certain API misuses and does not replace reachability analysis.
12. **“`DeleteGlobalRef` is safe even while another callback is using the reference.”** False. Synchronize lifecycles and wait for in-flight operations to finish.

## Conclusion

JNI references participate directly in Java object reachability. Local references keep objects alive within a native call or local frame; global references strongly retain objects across calls until `DeleteGlobalRef` is called; weak global references do not keep objects alive and can be cleared by GC. Native code must properly manage reference types, scopes, threads, and deletion timing.

Forgotten global references can retain entire object graphs or class loaders beyond their business lifecycles. Accumulated local references in loops or attached native threads can also increase retention. Design explicit ownership, use local frames for repetitive operations, promote weak references to local references before use, synchronize callbacks with `close`, and inspect GC root paths when investigating. GC can only reclaim objects once all strong paths vanish; deleting one handle does not mean immediate reclamation.
