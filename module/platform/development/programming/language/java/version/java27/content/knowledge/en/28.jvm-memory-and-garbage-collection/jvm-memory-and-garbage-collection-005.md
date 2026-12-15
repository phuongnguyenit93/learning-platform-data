# Reachability, weak references, and object lifecycles

In Java 27, the **garbage collector (GC)** automatically manages most memory for objects. Developers usually do not have to call a function to free each object individually as in manual memory-management systems. However, **the GC cannot guess whether an object is still useful to business logic**: it primarily checks whether the object is still reachable from live reference sources (*reachability*).

The gap between **an object still being referenced** and **an object actually being needed** produces many subtle bugs, such as unbounded caches, unregistered listeners, tasks holding onto request data, or off-heap resources left unclosed. Java provides the **java.lang.ref** package to express different reference strengths, among which **WeakReference**, **ReferenceQueue**, **PhantomReference**, and **Cleaner** are key tools.

This lesson belongs to the **JVM, memory, and garbage collection** chapter of **Java 27 and related topics**, focusing on mechanisms that **remain applicable in Java 27**. Building cleanup around **finalize()** is not recommended, as finalization is marked *deprecated for removal*. Examples use standard APIs without preview features.

## 1. First: GC manages memory, not every kind of resource

A Java object can hold data on the heap, such as a **String**, **byte[]**, **List**, **Map**, or a record. When no longer needed under the JVM's reachability model, the object's memory can be reclaimed by GC.

Yet a Java object may also represent a resource outside the heap:

- File descriptors, sockets, database connections.
- Native memory or memory regions allocated outside the Java heap.
- Handles to devices or native libraries.
- Locks or resource permits that must be released per application contract.

The GC does not guarantee closing these resources at the exact time you need. Therefore, the design principle is:

**An object becoming unreachable** and **a resource being safely closed** are **two separate concerns**.

For closeable resources, prefer **AutoCloseable** and **try-with-resources**:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

try (var reader = Files.newBufferedReader(Path.of("data.txt"))) {
    System.out.println(reader.readLine());
}
~~~

A **try-with-resources** block calls **close()** upon leaving scope, even when an exception occurs. You do not wait for GC to close the file.

## 2. Reachability: can an object still be accessed?

Picture objects on the heap as a **graph**:

- Each object is a node.
- A field, array element, or variable can hold a reference to another object.
- The JVM has starting reference sources (*GC roots*) used to trace live reachable objects.

~~~mermaid
flowchart TD
    R["GC root (e.g. live stack/variable)"] --> A["Service"]
    A --> B["Cache"]
    B --> C["Entry #1"]
    C --> D["byte[] data"]
    X["Detached object"] --> Y["Child object"]
~~~

In the diagram, **Service → Cache → Entry → byte[]** still has a path from a root through ordinary references. Conversely, if **X → Y** has no path from any root and no special reference mechanism retains them, both objects become candidates for reclamation.

### 2.1. What makes up GC roots?

The exact set depends on the JVM and collector, though conceptually GC starts from sources such as:

- Live references in executing threads.
- Static fields currently considered reachable by the JVM.
- References held by the runtime and native/JNI code.
- Structures required by the JVM to manage active execution.

Do not treat this as a fixed list identical across every JVM implementation. **Reachability is the ability to be accessed in ongoing computations**, not simply "a variable declared in a method."

### 2.2. An object can become unreachable before a method ends

The JIT can determine that the program **no longer uses** a reference, even before the variable's lexical scope finishes.

~~~java
byte[] buffer = new byte[1024 * 1024];
int size = buffer.length;

System.out.println(size);

// No further operation needs buffer.
// The JVM may treat buffer as no longer essential here.
~~~

Therefore:

- You cannot assume an object always stays alive until the end of the block/method.
- Setting a variable to **null** is not mandatory for GC to recognize an object is no longer needed.
- For resources with observable cleanup, **Reference.reachabilityFence(...)** is sometimes needed to mark the end of strong reachability; this is explained later.

## 3. Strong references: ordinary references

Strong references are what you use every day in Java:

~~~java
class Payload {
    private final byte[] bytes = new byte[1024];

    int size() {
        return bytes.length;
    }
}

Payload payload = new Payload();
System.out.println(payload.size());
~~~

While **payload** remains in use as a strong reference, GC is not permitted to reclaim the **Payload** object simply because memory is tight.

Likewise, a field inside a reachable object continues keeping whatever that field references alive:

~~~java
import java.util.ArrayList;
import java.util.List;

final class Repository {
    private final List<byte[]> history = new ArrayList<>();

    void save(byte[] data) {
        history.add(data);
    }
}
~~~

If **Repository** lives for the lifetime of the server and **history** has no removal/size limit, stored byte arrays stay **strongly reachable**, even if the app never touches individual arrays again.

**This is unnecessary application-level memory retention**, not a GC bug. The JVM is doing its job by keeping data the application can still reach.

### 3.1. "Memory leaks" in a garbage-collected language

In Java, a memory leak usually means **objects that are no longer useful yet remain reachable**.

| Cause | Strong reference path |
|---|---|
| Unbounded cache | Static cache → Map → value |
| Unregistered listener | Publisher → listener → service |
| Completed task still retained | Collection → Future → task data |
| Uncleaned ThreadLocal | Thread → ThreadLocal value |
| Callback/lambda capturing large object | Live callback → captured object |
| Unreleased ClassLoader | Registry → classloader / class / plugin objects |
| Ever-growing collection | Root → List/Map → every added element |

The fix is usually **redesigning lifecycles and eviction policies**, not trying to force GC to run more often.

## 4. Reachability levels in java.lang.ref

Java defines multiple reachability strengths from strongest to weakest:

1. **Strongly reachable**: reachable from a root without passing through any Reference object's referent.
2. **Softly reachable**: no strong path remains, but a path exists through a soft reference.
3. **Weakly reachable**: neither strongly nor softly reachable, yet reachable through a weak reference.
4. **Phantom reachable**: none of the above, and observed via a phantom reference under reference-processing rules.
5. **Unreachable**: no longer reachable via any of the relations above.

Conceptual diagram:

~~~mermaid
flowchart LR
    A["Strong"] --> B["Soft"]
    B --> C["Weak"]
    C --> D["Phantom"]
    D --> E["Unreachable"]
    E --> F["Memory eligible for GC reclamation"]
~~~

This diagram **is not a mandatory state machine** every object traverses sequentially. An object referenced only strongly can transition straight to unreachable once those references are dropped.

| Reference kind | Representative API | Meaning |
|---|---|---|
| **Strong** | Standard Java reference | Keeps object alive while a reachable path exists |
| **Soft** | **SoftReference<T>** | GC may clear in response to memory demand |
| **Weak** | **WeakReference<T>** | Does not prevent GC from clearing referent once only weakly reachable |
| **Phantom** | **PhantomReference<T>** | Tracks final lifecycle stage; cannot retrieve referent |
| **Queue** | **ReferenceQueue<T>** | Receives notification of reachability changes when reference is enqueued |
| **Cleaner** | **Cleaner** | Manages cleaning actions based on phantom reachability |

**Note on finalization:** Some detailed descriptions in Javadoc/JLS mention *finalization* as a historical part of lifecycle definitions. That **does not** mean you should write new **finalize()** methods. Java 27 treats finalization as a mechanism slated for removal; use explicit resource lifecycles and Cleaner/PhantomReference where appropriate.

## 5. WeakReference<T>: holding weak access to an object

**java.lang.ref.WeakReference<T>** is a wrapper object holding a weak reference to a *referent*.

Example:

~~~java
import java.lang.ref.WeakReference;

Object value = new Object();

WeakReference<Object> weak = new WeakReference<>(value);

System.out.println(weak.get() == value); // true

value = null;

// After this point, if no other strong/soft path exists,
// GC may identify the referent as weakly reachable.
~~~

**new WeakReference<>(value)** does not copy **value**. It creates an independent **WeakReference** object holding a weak reference relationship.

### 5.1. get() can return null whenever the referent is cleared

~~~java
Object strong = weak.get();

if (strong != null) {
    // Within this block, strong holds a strong reference to the retrieved object.
    System.out.println(strong.getClass().getSimpleName());
} else {
    System.out.println("Referent was cleared");
}
~~~

**weak.get()** can return **null** once the referent has been cleared by GC or via **weak.clear()** called by the program.

Do not rely on it becoming **null** after a fixed wait time. The GC decides when to run based on memory pressure, collector, configuration, and scheduling.

### 5.2. Call get() once and keep a local strong reference

Conceptually racy pattern:

~~~java
// Avoid calling get() twice and assuming the result cannot change.
if (weak.get() != null) {
    System.out.println(weak.get().toString());
}
~~~

Between the two calls, the referent could be cleared if no other strong reference holds it.

Correct pattern:

~~~java
Object object = weak.get();

if (object != null) {
    System.out.println(object.toString());
}
~~~

Once **get()** returns a non-null object, the variable **object** holds a strong reference for subsequent operations, preventing mid-use reclamation while it is actually needed.

### 5.3. A WeakReference is not a weak field

Example:

~~~java
final class Holder {
    final WeakReference<Object> payload;

    Holder(Object value) {
        this.payload = new WeakReference<>(value);
    }
}
~~~

**Holder** itself may live long, while field **payload** strongly retains only the **WeakReference object**, **not the referent** inside it.

If **Holder** also has a strong field pointing to the same referent:

~~~java
final class AccidentalRetention {
    final Object strongValue;
    final WeakReference<Object> weakValue;

    AccidentalRetention(Object value) {
        strongValue = value;
        weakValue = new WeakReference<>(value);
    }
}
~~~

Then **weakValue** provides virtually no reclamation benefit while **strongValue** stays reachable.

## 6. Runnable example: understanding weak.get() and clear()

To test **WeakReference.get()** deterministically, call **clear()** explicitly. This example **does not try to prove GC ran**.

Create **WeakReferenceDemo.java**:

~~~java
import java.lang.ref.WeakReference;

public class WeakReferenceDemo {

    record ImageData(String name, byte[] pixels) {}

    public static void main(String[] args) {
        ImageData image = new ImageData(
            "cover",
            new byte[1024]
        );

        WeakReference<ImageData> weak =
            new WeakReference<>(image);

        ImageData firstRead = weak.get();

        System.out.println(firstRead != null);
        System.out.println(firstRead.name());

        weak.clear();

        ImageData afterClear = weak.get();

        System.out.println(afterClear == null);
        System.out.println(firstRead.name());
    }
}
~~~

Compile and run:

~~~bash
javac WeakReferenceDemo.java
java WeakReferenceDemo
~~~

Output:

~~~text
true
cover
true
cover
~~~

**Key explanation:**

- **clear()** makes the **WeakReference** wrapper stop pointing to its referent.
- It **does not destroy the object** strongly held by **image** or **firstRead**.
- Calling **weak.clear()** does not signal that GC reclaimed memory.
- While **firstRead** retains the data, the final line still accesses **name()** normally.

This is a suitable test for **API semantics**. Do not turn this test into a hypothesis about GC timing.

## 7. Why not test using System.gc()?

Online examples often write:

~~~java
Object value = new Object();
WeakReference<Object> weak = new WeakReference<>(value);

value = null;

System.gc();
System.out.println(weak.get()); // No guarantee this is null.
~~~

**System.gc()** only sends a request/hint to the JVM to consider running GC. It may be ignored or behave differently depending on JVM options and the collector.

Even when GC runs, other references or JVM optimizations can make results diverge from naive guesses.

**Principles:**

- Unit-test weak reference logic by controlling **clear()** and application state.
- When observing actual GC, use dedicated integration tests and accept non-deterministic timing.
- Never use **Thread.sleep(1000)** or repeated **System.gc()** calls to turn non-determinism into a CI pass/fail condition.
- Never use **Runtime.freeMemory()** alone to conclude a specific object was collected.

## 8. ReferenceQueue<T>: observing when a reference is enqueued

**ReferenceQueue<T>** lets a program receive Reference objects processed by GC according to each reference type's rules.

A **WeakReference** can be registered with a queue:

~~~java
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;

ReferenceQueue<Object> queue = new ReferenceQueue<>();

Object value = new Object();
WeakReference<Object> reference =
    new WeakReference<>(value, queue);
~~~

When the referent becomes weakly reachable and is processed:

1. GC can clear the weak reference.
2. The registered reference can be enqueued into the queue.
3. Application code can retrieve Reference objects via **queue.poll()**, or block via **queue.remove()**.

### 8.1. poll() and remove()

| API | Behavior |
|---|---|
| **queue.poll()** | Returns an enqueued Reference if available, or **null** if none |
| **queue.remove()** | Waits until a Reference is available |
| **queue.remove(timeoutMillis)** | Waits up to the specified millisecond timeout per API |
| **reference.get()** | For WeakReference, returns referent if not cleared, otherwise **null** |
| **reference.clear()** | Clears the reference; **does not enqueue** the Reference automatically |

To avoid blocking indefinitely, prefer **poll()** at appropriate processing points or **remove(timeout)** under an explicit lifecycle policy.

### 8.2. A queue does not keep every registered Reference object alive

An easily overlooked detail: **ReferenceQueue does not strongly retain every WeakReference registered with it** to guarantee later enqueueing.

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();

new WeakReference<>(new Object(), queue);

// WeakReference object is not held in any variable/collection.
// This wrapper itself can also become unreachable.
~~~

If you want to ensure the program still has the chance to receive and process a Reference object, **strongly retain the Reference object itself** in a separate structure until tracking finishes.

This is also why caches/registries often map from the WeakReference wrapper to cleanup metadata.

## 9. ReferenceQueue example with separately retained metadata

A simple tracker wants to label cleared objects without letting metadata accidentally keep those objects alive forever.

Save as **WeakQueueDemo.java**:

~~~java
import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.util.IdentityHashMap;
import java.util.Map;

public class WeakQueueDemo {

    static final class Tracker<T> {
        private final ReferenceQueue<T> queue =
            new ReferenceQueue<>();

        private final Map<Reference<? extends T>, String> labels =
            new IdentityHashMap<>();

        void track(T referent, String label) {
            WeakReference<T> reference =
                new WeakReference<>(referent, queue);

            labels.put(reference, label);
        }

        void drainQueue() {
            Reference<? extends T> reference;

            while ((reference = queue.poll()) != null) {
                String label = labels.remove(reference);

                if (label != null) {
                    System.out.println(
                        "Reference enqueued: " + label
                    );
                }
            }
        }

        int trackedCount() {
            return labels.size();
        }
    }

    public static void main(String[] args) {
        Tracker<byte[]> tracker = new Tracker<>();

        byte[] data = new byte[4096];
        tracker.track(data, "buffer-A");

        System.out.println("Tracked: " + tracker.trackedCount());

        data = null;
        tracker.drainQueue();

        System.out.println(
            "Remaining (GC-dependent): " + tracker.trackedCount()
        );
    }
}
~~~

Compile:

~~~bash
javac WeakQueueDemo.java
java WeakQueueDemo
~~~

**There is no guarantee** this short run will print **"Reference enqueued"**. An object whose strong reference was just dropped may not yet be processed by GC.

### 9.1. Why use IdentityHashMap?

The **Reference object** serves as the key here, with identity based on **the wrapper instance itself**. **IdentityHashMap** expresses that intent directly.

**labels** strongly retains the Reference wrapper so it stays alive to be retrieved from the queue. The **String label** holds no strong reference to the referent, so it does not prevent GC from reclaiming the referent.

This tracker is a **non-thread-safe educational sample**. If multiple threads invoke **track** and **drainQueue**, synchronize or use an appropriate concurrent structure. If an app runs a long time without GC, the tracker can also retain wrappers/metadata longer than expected; establish removal, closing, or lifecycle limits.

### 9.2. Is a queue a callback executed right at GC time?

**No.** ReferenceQueue only provides a place to observe Reference objects that have been enqueued. It does not guarantee arrival timing and runs no business code on your behalf.

Never use ReferenceQueue as a deadline scheduler or to close sockets/preserve critical transactions.

## 10. WeakHashMap: weak keys, not weak values

**java.util.WeakHashMap<K,V>** is a Map whose **keys are held weakly**. Once a key is no longer strongly held elsewhere, GC may reclaim the key and its entry can disappear from the map.

~~~java
import java.util.Map;
import java.util.WeakHashMap;

Map<Object, String> descriptions = new WeakHashMap<>();

Object key = new Object();

descriptions.put(key, "Temporary");

System.out.println(descriptions.get(key)); // Temporary

key = null;

// Entry may be removed later after GC processes the key.
~~~

**Do not rely on descriptions.size() dropping right after key = null.** WeakHashMap reacts to GC and queue processing; observed size can change independently of direct put/remove calls.

### 10.1. Suitable use cases

- Attaching auxiliary metadata to an object without wanting that metadata to keep the object alive forever.
- Certain canonicalization or registry patterns where key lifecycles are managed elsewhere.
- Cases that tolerate entries disappearing at non-deterministic times.

Do not use WeakHashMap to store data that **must remain present** until a transaction or payment completes.

### 10.2. Big trap: the value can retain the key

WeakHashMap is weak only on **keys**. It holds **values** via ordinary strong references.

~~~java
import java.util.Map;
import java.util.WeakHashMap;

record Value(Object owner) {}

Map<Object, Value> map = new WeakHashMap<>();

Object key = new Object();

map.put(key, new Value(key));

key = null;
~~~

The retaining path remains:

~~~text
Strong reference to map
    |
    v
Map entry --strong--> Value
                      |
                      +--strong--> key
~~~

Even though the map uses weak keys, **Value(owner)** holds a strong reference to **key**, keeping key reachable via the value itself. The entry may never vanish as long as the map lives.

The fix is **never letting the value strongly reference the key**, directly or through another object chain. Inspect the full reference graph, not only the declared Map type.

### 10.3. Other limitations of WeakHashMap

- **WeakHashMap is not thread-safe**.
- Entries may disappear when GC runs, so never store mandatory business data there.
- Keys are compared by Map **equals/hashCode** rules, not necessarily object identity.
- Using keys such as **interned Strings**, enums, or objects long retained by the JVM/app can prevent reclamation as expected.
- When you need bounded capacity, expiration times, stats, and predictable eviction policies, use an explicit **bounded cache** rather than relying solely on GC and weak keys.

### 10.4. Why not use WeakHashMap for every cache?

For an ordinary cache, you might want to:

- Keep data for 5 minutes.
- Keep at most 10,000 entries.
- Prefer evicting least-used entries.
- Track hit/miss rates and footprint.
- Avoid losing a result actively shared across requests.

WeakHashMap provides none of those policies. It solves only a specific key-reachability relationship.

## 11. SoftReference: caching and memory pressure

**SoftReference<T>** is a soft reference. It allows GC to retain the referent for a while when resources permit, and clear it when memory demand requires.

~~~java
import java.lang.ref.SoftReference;

byte[] decoded = new byte[1024 * 1024];

SoftReference<byte[]> cached =
    new SoftReference<>(decoded);

decoded = null;

byte[] candidate = cached.get();

if (candidate == null) {
    // Must recompute data once cache entry is cleared.
}
~~~

### 11.1. No guarantee on survival duration

You **cannot** claim:

- SoftReference will definitely survive at least 10 seconds.
- GC clears soft references only when the heap is nearly full.
- SoftReference guarantees avoiding every **OutOfMemoryError**.
- Every collector/JDK option clears soft references at the same time and order.

These are over-assumptions. Soft-reference clearing depends on the GC and memory pressure; the JVM clears them at its discretion.

Thus, **SoftReference** is a poor tool for deterministic TTLs or cache capacities. It remains a supported API suited for recomputable data, yet **explicitly bounded caches** are preferable when business logic demands predictability.

## 12. PhantomReference: observing an object's final stage

**PhantomReference<T>** is a weaker reference aimed at tracking reference processing/lifecycle completion rather than letting the application retrieve the referent.

~~~java
import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;

ReferenceQueue<Object> queue = new ReferenceQueue<>();

Object referent = new Object();

PhantomReference<Object> phantom =
    new PhantomReference<>(referent, queue);

System.out.println(phantom.get() == null); // true
~~~

Unlike **WeakReference**, **PhantomReference.get()** **always returns null**, even right after creation.

When GC detects the referent in the appropriate state, the phantom reference can be placed onto the **ReferenceQueue**.

### 12.1. Never use PhantomReference to invoke methods on the referent

This path does not exist:

~~~java
Object value = phantom.get(); // always null
value.toString();              // NullPointerException
~~~

The point of PhantomReference is **not** "keep the object around a bit longer to finish using it." It delivers a signal for management actions after the object has passed normal usability.

### 12.2. Comparing weak and phantom references

| Criterion | WeakReference | PhantomReference |
|---|---|---|
| **get()** before clearing | May return referent | Always **null** |
| Primary purpose | Access object if still alive; weak-key/canonicalizing | Track final stage to coordinate cleanup |
| ReferenceQueue | Optional | Typical |
| Retrieve object for business logic | Possible, if **get() != null** | No |
| GC processing time | Non-deterministic | Non-deterministic |
| Suitable as exact scheduler | No | No |

For ordinary cleanup needs, **Cleaner** offers a higher-level abstraction that avoids managing phantom references and queues manually.

## 13. Cleaner: fallback cleanup based on phantom reachability

**java.lang.ref.Cleaner** manages pairs of:

- A tracked object.
- A **Runnable cleaning action** invoked at most once after the object becomes phantom reachable, or when the application calls **Cleanable.clean()** explicitly.

**Cleaner** uses PhantomReference and ReferenceQueue under the hood.

### 13.1. Most important rule: the cleaning action must not retain the object

Broken design:

~~~java
Cleaner.Cleanable cleanable = cleaner.register(
    this,
    () -> this.releaseResource()
);
~~~

The lambda captures **this**, meaning the action holds a **strong reference** to the registered object. While Cleaner holds the action, the object may **never become phantom reachable**, so automatic cleanup never triggers.

This is one of the most critical lifecycle bugs when using Cleaner.

Solution: put the state needing cleanup into **a separate object**, such as a **static nested class** implementing **Runnable** with no back-reference to the owner object.

### 13.2. Runnable example: Cleaner + AutoCloseable

Save to **CleanerResourceDemo.java**:

~~~java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicBoolean;

public class CleanerResourceDemo {

    static final class SimulatedResource implements AutoCloseable {
        private static final Cleaner CLEANER = Cleaner.create();

        // State holds no reference to SimulatedResource.
        private static final class State implements Runnable {
            private final AtomicBoolean released =
                new AtomicBoolean();

            @Override
            public void run() {
                if (released.compareAndSet(false, true)) {
                    // Demo: simulate releasing a handle.
                    System.out.println("Release simulated handle");
                }
            }

            boolean isReleased() {
                return released.get();
            }
        }

        private final State state = new State();

        private final Cleaner.Cleanable cleanable =
            CLEANER.register(this, state);

        void use() {
            if (state.isReleased()) {
                throw new IllegalStateException(
                    "Resource has already been closed"
                );
            }

            System.out.println("Using simulated handle");
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    public static void main(String[] args) {
        try (var resource = new SimulatedResource()) {
            resource.use();
        }

        System.out.println("Closed explicitly");
    }
}
~~~

Compile and run:

~~~bash
javac CleanerResourceDemo.java
java CleanerResourceDemo
~~~

Output:

~~~text
Using simulated handle
Release simulated handle
Closed explicitly
~~~

### 13.3. Why is this example deterministic?

The example uses **try-with-resources**, so **close()** is guaranteed by the language contract when exiting the block; **cleanable.clean()** executes the action immediately.

We are **not** relying on GC to produce the right output.

If a developer forgets **close()**, Cleaner may invoke the action **later** if the object becomes phantom reachable and the program has a chance to process it. **There is no timing guarantee or promise that the action runs before JVM exit.**

### 13.4. Notes when applying Cleaner to real resources

- The action **must not reference** the referent.
- The action must be **idempotent** so repeated calls cause no duplicate cleanup or corruption.
- Keep it fast and non-blocking, since a Cleaner may run actions on a single thread.
- Exceptions thrown from a cleaning action are not a reliable mechanism for reporting errors to business threads.
- Never depend on Cleaner to close sockets, commit data, or release locks by a hard deadline.
- For real resources like files/sockets, explicit **close()** must be the primary path; Cleaner is only a safety net if a library truly needs one.

### 13.5. Is Cleaner just a new version of finalize()?

Do not think of it that way.

**finalize()** allowed objects to run arbitrary cleanup logic at unspecified times, bringing severe issues in safety, performance, object resurrection, and lifecycle complexity.

**Cleaner** separates the cleaning action from the object being cleaned and uses modern reference processing. Even though safer when used appropriately, Cleaner **does not** replace **AutoCloseable** and offers no resource-closing deadlines.

## 14. Object lifecycle and resource lifecycle: two distinct axes

Consider a file reader:

~~~java
var reader = java.nio.file.Files.newBufferedReader(path);
~~~

It can pass through business states:

1. Created and open.
2. Reading data.
3. Done reading, no longer needed.
4. Closed via **close()**.
5. Later, the wrapper object becomes unreachable.
6. A future GC may reclaim the wrapper's memory.

Here, **step 4 does not depend on step 6**. The wrapper may remain reachable even after being closed. That is normal.

With **try-with-resources**, Java handles closing resources deterministically along the program flow:

~~~java
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    // May throw IOException during read.
    System.out.println(reader.readLine());
} // reader.close() is invoked on scope exit.
~~~

Exceptions thrown by **close()** must also be handled; **try-with-resources** preserves **suppressed exceptions** when both the try body and close fail.

### 14.1. Should close() call System.gc()?

No. **close()** must release resources per the API contract, not ask the entire JVM to run GC.

~~~java
@Override
public void close() {
    // Release handle/connection/file owned by this object.
    // Do not call System.gc() as a cleanup strategy.
}
~~~

## 15. Reference.reachabilityFence: keeping an object alive until a defined point

An important current Java API is **Reference.reachabilityFence(Object)**.

It ensures the passed object stays **strongly reachable at least until after this call**, regardless of how the JIT optimizes object usage.

Conceptual pattern:

~~~java
import java.lang.ref.Reference;

static void useExternalHandle(NativeWrapper wrapper) {
    try {
        // Hypothetical function performing native work via the handle
        // owned by NativeWrapper.
        NativeApi.use(wrapper.nativeHandle());
    } finally {
        Reference.reachabilityFence(wrapper);
    }
}
~~~

**NativeWrapper** and **NativeApi** are hypothetical application/native integration classes, not JDK classes. The example illustrates fence placement when wrapper cleanup can run independently of native operations.

### 15.1. Why does the fence matter?

Suppose:

- Wrapper A owns a native handle.
- A Cleaner is registered to close the handle once wrapper A becomes phantom reachable.
- A method extracts the **long handle** and passes it to a native API.
- After extraction, the JIT sees no further need to keep wrapper A alive.

If Cleaner observes A as unreachable and closes the handle **before the native operation finishes**, the program could use a freed handle.

Placing **Reference.reachabilityFence(wrapper)** at the appropriate endpoint prevents the wrapper from being deemed reclaimable prematurely within that scope.

### 15.2. What does a fence NOT do?

- Does not trigger GC.
- Does not free an object.
- Does not force all other objects to remain alive.
- Does not replace synchronization locks, general memory ordering, or concurrency control.
- Does not replace **close()**.
- Does not rescue a native handle design with broken concurrent access contracts.

Use a fence only when a concrete reachability requirement exists, especially with **native resources/Cleaner/reference processing**. Do not sprinkle **reachabilityFence** into ordinary methods.

## 16. API operations to understand accurately

### 16.1. Reference.clear()

~~~java
WeakReference<Object> weak =
    new WeakReference<>(new Object());

weak.clear();

System.out.println(weak.get() == null); // true
~~~

**clear()** removes the referent from the Reference wrapper. It **does not enqueue** the wrapper into its ReferenceQueue and does not mean the object's memory is immediately freed.

### 16.2. Reference.refersTo(Object)

Since Java 16, **refersTo** tests referent identity without extracting and strongly referencing the referent.

~~~java
Object a = new Object();
Object b = new Object();

WeakReference<Object> weak = new WeakReference<>(a);

System.out.println(weak.refersTo(a)); // true
System.out.println(weak.refersTo(b)); // false
~~~

When you already hold **a** strongly and simply need to test whether a Reference currently points to **a**, **refersTo** states that intent cleanly.

### 16.3. isEnqueued() is no longer the modern choice

**Reference.isEnqueued()** was deprecated in Java 16 because it is unsuitable for reliably checking state as its name suggests. Do not build new coordination logic on it.

To process queues, use **ReferenceQueue.poll()** or **remove(...)** with an appropriate design and lifecycle.

### 16.4. Do not depend on weak/soft reference presence as a business identifier

A WeakReference can be cleared and its referent can vanish from the system. If the application needs a stable ID to look up users/orders, use a persistent **business identifier**, not the survival of a WeakReference as proof of business state.

## 17. When should you use which reference type?

| Need | Suitable choice | Why |
|---|---|---|
| Object must survive throughout a transaction | **Strong reference** within proper scope | Guarantees data stays usable |
| Auxiliary metadata tied to an object key's lifetime | **WeakHashMap** or similar structure | Metadata does not keep key alive forever |
| Recomputable data droppable at any time | **SoftReference** when carefully evaluated | Lets GC clear when memory demand calls for it |
| Notification when referent is processed by GC | **WeakReference + ReferenceQueue** | Deadline-free queue observation |
| Tracking final object lifecycle stage | **PhantomReference + ReferenceQueue** | Never revives object; signal only |
| Safety-net cleanup driven by reachability | **Cleaner** | Abstraction over phantom references |
| File, socket, database resource with close() | **AutoCloseable + try-with-resources** | Deterministic scope-based closing |
| Cache with TTL, size cap, eviction policy | **Bounded cache with explicit policies** | Predictable behavior |
| Wrapper combining Cleaner and long native work | **reachabilityFence** where appropriate | Prevents premature cleanup |

No single Reference type fits every problem. Choose based on **data lifecycle** and **the guarantees the application must uphold**.

## 18. Weak references and concurrency

In multithreaded programs, GC can clear a WeakReference between two observations.

### 18.1. Accessing the referent safely

~~~java
WeakReference<Session> weakSession = obtainWeakReference();

Session session = weakSession.get();

if (session != null) {
    session.performWork();
}
~~~

**Session** and **obtainWeakReference** here are hypothetical application components. The point is that **session** holds a strong reference throughout its use.

Calling **weakSession.get()** repeatedly can yield null on the second call even after returning non-null on the first.

### 18.2. WeakHashMap is not synchronized

An ordinary **WeakHashMap** is **not thread-safe**. If multiple threads update the map, you need synchronization or an appropriate concurrent structure.

Even with **Collections.synchronizedMap(new WeakHashMap<>())**, iteration must obey the wrapper's synchronization contract. GC can also cause entries to vanish between observations.

When you need a thread-safe, bounded cache with stable semantics, usually prefer a purpose-built concurrent cache with explicit eviction rather than combining weak references with ad-hoc concurrency assumptions.

### 18.3. Never use cleanup callbacks as business events

A ReferenceQueue/Cleaner callback is not a reliable place to:

- Confirm a user has logged out.
- Debit funds, commit, or roll back a transaction.
- Renew a lease with a deadline.
- Release a semaphore permit needed at a specific time.
- Update data requiring consistency guarantees.

Those actions must follow **business lifecycle orchestration**, independent of whether GC runs.

## 19. Distinguishing heap usage, GC, and retained size

A tiny object can **keep an entire huge object graph alive**.

Example:

~~~java
import java.util.HashMap;
import java.util.Map;

final class CacheOwner {
    private static final Map<String, byte[]> CACHE =
        new HashMap<>();

    static void remember(String key, byte[] bytes) {
        CACHE.put(key, bytes);
    }
}
~~~

Although one HashMap entry holds only a few fields, it can retain a tens-of-MB **byte[]**. Incident analysis must inspect **retained size**: memory kept reachable solely because of a specific object/retaining path, not just the shallow size of the entry itself.

### 19.1. Questions to investigate

- Is GC actually running, yet post-GC heap still climbs?
- Which objects consume the most memory/instances?
- What is the path from GC roots to large objects?
- Is a static map, listener list, callback queue, or ThreadLocal retaining data?
- Is there an off-heap leak, such as direct buffers, native handles, or OS resources?
- Is heap growth legitimate load demand or data failing to release on lifecycle completion?

Do not conclude "GC is buggy" just because the heap grows. A valid cache grows up to a stable plateau; a leak typically exhibits a growing retained graph beyond expectations.

### 19.2. Memory leak vs. memory pressure

- **Memory pressure**: the volume of genuinely needed objects is large; GC works hard or heap is insufficient.
- **Memory leak**: objects are no longer needed yet remain reachable due to logic or data structures.

Raising **-Xmx** can ease symptoms temporarily, without replacing a fix to retention logic.

## 20. Observation and diagnostics on Java 27

Current JDK tools help pinpoint retention bugs before changing code.

### 20.1. GC logging

Example enabling Unified Logging when running an app:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags MyApplication
~~~

**MyApplication** is the main class of a real program. This log reveals GC frequency and statistics, but **does not pinpoint which Java field retains an object**.

If detailed reference-processing logs are needed, inspect the Unified Logging tags supported by your JVM:

~~~bash
java -Xlog:help
~~~

Do not enable extreme logging continuously in production without assessing storage, overhead, and sensitive details exposed in logs.

### 20.2. jcmd and class histograms

For a Java process authorized for diagnostics:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Replace **<pid>** with the actual program PID. A class histogram shows instance counts and byte totals per class, though not **retaining paths from GC roots**.

Depending on the situation, a heap dump lets tools like Eclipse Memory Analyzer trace retained objects/GC roots:

~~~bash
jcmd <pid> GC.heap_dump heap.hprof
~~~

**Operational note:** heap dumps can be huge, trigger pauses/I/O pressure, and contain **passwords, tokens, personal data, or customer records**. Capture only when authorized, in a secure location, and under your organization's sensitive-data handling procedures.

### 20.3. Java Flight Recorder

A JFR observation option:

~~~bash
java -XX:StartFlightRecording=filename=recording.jfr,dumponexit=true MyApplication
~~~

JFR helps analyze allocations, GC activity, and runtime metrics. Cross-check enabled events and recording settings rather than inferring a memory leak from a single chart.

### 20.4. Do not force GC in production to "check for leaks"

Inserting **System.gc()** on request paths is not a sustainable diagnostic strategy. If a static map still holds strong references, GC cannot reclaim those objects even when triggered.

Find the **retaining references** and fix the holder, or configure capacity/eviction.

## 21. Safer cache design

Instead of letting GC arbitrarily decide when cached entries vanish, many scenarios call for explicit policies:

- **Maximum size/weight**: stay within allocated capacity.
- **Time to live (TTL)**: expire values over time.
- **Explicit invalidation**: remove when source data changes.
- **Concurrency policy**: manage concurrent loads and avoid duplicate recomputation.
- **Monitoring**: hit rate, miss rate, eviction, and footprint.

A very simple Map bounded by entry count (illustrative of policy only, **not thread-safe**):

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

final class BoundedCache<K, V>
        extends LinkedHashMap<K, V> {

    private final int maxEntries;

    BoundedCache(int maxEntries) {
        super(16, 0.75f, true);

        if (maxEntries <= 0) {
            throw new IllegalArgumentException("maxEntries > 0");
        }

        this.maxEntries = maxEntries;
    }

    @Override
    protected boolean removeEldestEntry(
            Map.Entry<K, V> eldest
    ) {
        return size() > maxEntries;
    }
}
~~~

Usage example:

~~~java
BoundedCache<String, byte[]> cache =
    new BoundedCache<>(100);

cache.put("img-1", new byte[1024]);
cache.put("img-2", new byte[2048]);
~~~

This cache uses strong references and bounds only **entry count**, not total byte size. Yet the policy evicting past 100 entries is **predictable**, unlike waiting for GC to clear SoftReference/WeakReference.

In production apps where value sizes vary widely, bound by **weight/bytes**, add expiration, and use proper concurrency mechanisms.

## 22. Common pitfalls when using weak references and Cleaner

| Error/misconception | Consequence | Fix |
|---|---|---|
| "Setting var = null frees the object immediately" | Wrong GC model | Understand reachability and GC scheduling |
| "GC waits until the method returns" | Inaccurate under JIT optimizations | Understand last use and reachabilityFence if needed |
| Using WeakReference while keeping a strong field to referent | Referent stays alive | Audit the full reference graph |
| Calling **weak.get()** twice assuming same result | Second call may return null | Store in a local strong reference |
| Using **System.gc()** as a unit test condition | Flaky tests | Test semantics via clear(); isolate GC tests |
| Confusing **clear()** with "object GC'd" | Misread lifecycle | clear only severs the reference link |
| Assuming ReferenceQueue retains wrappers forever | Missing notifications | Strongly retain tracked Reference wrappers |
| Polling queue expecting events by an exact deadline | Events may arrive late or never | Never use GC as a scheduler |
| WeakHashMap value retains its key | Key cannot be reclaimed | Remove strong back-references from values |
| Using WeakHashMap for mandatory data storage | Entries can disappear | Use strong references with explicit lifecycles |
| Using SoftReference as a 5-minute TTL | No fixed lifetime | Bounded TTL cache |
| Calling PhantomReference.get() to retrieve object | Always null | Use solely to observe final stage |
| Cleaner action captures **this** | Object never becomes phantom reachable | Use static nested State holding no referent ref |
| Treating Cleaner as a guaranteed close() | Resources close too late or never | AutoCloseable + try-with-resources |
| Overriding **finalize()** to release resources | Relies on API deprecated for removal | Drop finalization; use close/Cleaner if needed |
| Believing a memory leak proves GC is broken | Misdiagnosed root cause | Find retaining paths and retention policies |
| Taking production heap dumps carelessly | Risk of exposing secrets, long pauses | Follow controlled security/diagnostic procedures |

## 23. Hands-on exercises

### Exercise A — Observing strong references and weak references

Create a record:

~~~java
record Thumbnail(String id, byte[] data) {}
~~~

Write a program that:

1. Creates a **Thumbnail** with a 1 MiB array.
2. Creates a **WeakReference<Thumbnail>**.
3. Verifies **get()** is non-null while a strong reference exists.
4. Calls **weak.clear()** and verifies **get() == null**.
5. Verifies the **Thumbnail** itself remains usable via the retained strong variable.
6. Explains why this program does not prove GC timing.

### Exercise B — Inverted retention in WeakHashMap

Write:

~~~java
Map<Object, Object> map = new WeakHashMap<>();

Object key = new Object();

map.put(key, new Object() {
    final Object owner = key;
});
~~~

Note: in a real program, a **key** variable captured by an anonymous class must be effectively final. To simulate dropping the caller's strong reference to key, use a dedicated value type taking key via constructor, such as record **Value(Object owner)** in section 10.2.

Trace the retention path **map → value → key**, then redesign so the value no longer retains the key.

### Exercise C — Intentional cleanup

Modify **CleanerResourceDemo**:

- Call **close()** twice and verify the action prints "Release" only once.
- Call **use()** after **close()** and verify **IllegalStateException**.
- Keep resource release logic inside **State** without referencing **SimulatedResource**.
- Explain why test output must depend on **close()**, not GC.

### Exercise D — Tracing retained objects

Suppose a service adds 500 objects per minute to a static Map with no removal mechanism.

Answer:

1. After one day, roughly how many entries accumulate if keys never collide?
2. Which objects form the retaining path?
3. Why does calling **System.gc()** not fix the issue?
4. Should you use TTL, max weight, explicit invalidation, or WeakHashMap?
5. Which metrics/JFR events/heap dump views help confirm your hypothesis?

## 24. Self-check questions

1. Why can an object that is "no longer useful" still be strongly reachable?
2. What is the difference between strongly retaining a **WeakReference** and strongly retaining its referent?
3. When **weak.get()** returns an object, what must you do to use it safely?
4. Why does **weak.clear()** not mean GC has freed memory?
5. Does **ReferenceQueue.poll()** block until GC processes a reference?
6. Why does ReferenceQueue alone not guarantee keeping Reference wrappers alive?
7. Under what circumstances does WeakHashMap fail to release a key as expected?
8. Does **SoftReference** guarantee a TTL or prevent all OOMEs?
9. Why does **PhantomReference.get()** always return null?
10. What problem arises when a Cleaner action captures **this**?
11. When is **Reference.reachabilityFence** necessary?
12. Why is **AutoCloseable** better than GC-based cleanup for sockets and files?
13. Why is raising **-Xmx** not a fix for a retention leak?
14. What data must be protected when capturing heap dumps?
15. Why should new Java 27 code never override **finalize()**?

## 25. Key takeaways

- **Reachability** describes accessibility from live reference sources; it does not tell whether an object is still useful.
- **Strong references** keep objects reachable. Unbounded collections/static fields retaining unneeded data are the classic Java memory leak.
- **WeakReference** does not strongly retain its referent; **get()** can return null once cleared.
- When **get()** returns non-null, store the result in a local strong reference throughout the operation.
- Never use **System.gc()**, **Thread.sleep()**, or fixed delays to test whether GC cleared a weak reference.
- **ReferenceQueue** lets you observe enqueued References without timing guarantees and without strongly retaining registered wrappers.
- **WeakHashMap** holds keys weakly and values strongly; a value pointing back to its key prevents the entry from disappearing.
- **SoftReference** has no TTL; **PhantomReference.get()** always returns null.
- **Cleaner** is a safety net built on phantom reachability; cleaning actions must never capture the object being cleaned.
- **AutoCloseable/try-with-resources** is the preferred way to close resources on time.
- **Reference.reachabilityFence** helps in native/Cleaner scenarios where a wrapper must stay alive until an operation finishes.
- **finalize()** is deprecated for removal; avoid it in new Java 27 designs.
- When suspecting a memory leak, analyze **retained objects and paths from GC roots** instead of blindly raising heap or forcing GC.
- Choose cache structures with **explicit capacity, TTL, and eviction policies** whenever predictable behavior is required.

## References

- [Java SE 27 API — java.lang.ref](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/package-summary.html)
- [Java SE 27 API — Reference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Reference.html)
- [Java SE 27 API — WeakReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/WeakReference.html)
- [Java SE 27 API — ReferenceQueue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/ReferenceQueue.html)
- [Java SE 27 API — SoftReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/SoftReference.html)
- [Java SE 27 API — PhantomReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/PhantomReference.html)
- [Java SE 27 API — Cleaner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Java SE 27 API — WeakHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/WeakHashMap.html)
- [Java SE 27 API — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE 27 — Garbage Collection Tuning Guide: Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html)
- [Java SE 27 — Java Virtual Machine Guide](https://docs.oracle.com/en/java/javase/27/vm/java-virtual-machine-guide.html)
- [Java Language Specification — §12.6 Finalization of Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.6)
- [OpenJDK JEP 421 — Deprecate Finalization for Removal](https://openjdk.org/jeps/421)
