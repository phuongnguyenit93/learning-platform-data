# Atomicity, Visibility, and Ordering

When multiple threads access the same data, a program's outcome does not depend solely on the order of lines of code in each method. The compiler and CPU can change how instructions are executed for optimization, and each thread can observe memory at different times. The Java Memory Model (JMM) defines which relationships must be guaranteed so that a multithreaded program still behaves correctly.

Three properties must be distinguished: **atomicity**, **visibility**, and **ordering**. An operation can be atomic without guaranteeing that another thread sees it immediately; a value can be safely published while a multi-step update is still lost; and a sequence of instructions can be correct within each thread yet lack the inter-thread ordering the developer expects.

The JMM provides rules such as program order, synchronizes-with, and happens-before. Java mechanisms such as `volatile`, `synchronized`, `Thread.start()`, `Thread.join()`, atomic classes, and `VarHandle` create specific guarantees. When used properly, they help prevent data races and allow reasoning about a program according to a consistent ordering.

This lesson moves from the memory model to practical examples, points out the limits of each mechanism, and then guides you through diagnosing visibility, lost update, and reordering bugs using JFR, thread dumps, stress testing, and JVM tools.

## Learning Objectives

After this lesson, you can:

1. Explain how the JMM specifies observable behavior across threads.
2. Distinguish atomicity, visibility, and ordering with examples.
3. Describe program order, synchronizes-with, and happens-before.
4. Identify data races and understand the data-race-free sequential consistency guarantee.
5. Explain why `count++` is not atomic, even when `count` is `volatile`.
6. Use `volatile` to publish state and data under a release/acquire relationship.
7. Use monitor locks to guarantee mutual exclusion, visibility, and ordering.
8. Explain guarantees from `Thread.start()`, `join()`, interrupt, and concurrency utilities.
9. Safely publish objects and understand the special role of `final` fields.
10. Choose among `synchronized`, atomic classes, `LongAdder`, and `VarHandle`.
11. Recognize bugs such as stale reads, lost updates, reordering, and unsafe publication.
12. Build concurrency tests and investigate bugs using JFR, thread dumps, and jcstress.

## 1. What Problem Does the Java Memory Model Solve?

### 1.1. Each Thread Can Observe Memory Differently

A Java program can have multiple threads reading and writing the same field:

~~~java
class SharedState {
    int value;
    boolean ready;
}
~~~

Thread A writes:

~~~java
state.value = 42;
state.ready = true;
~~~

Thread B reads:

~~~java
if (state.ready) {
    System.out.println(state.value);
}
~~~

Developers often expect that if thread B sees `ready == true`, it must also see `value == 42`. However, if the two fields are accessed without an appropriate synchronization relationship, the JMM does not guarantee that.

The issue is not only that CPUs have private caches. The compiler can keep values in registers, eliminate repeated reads, swap independent operations, or optimize code under the assumption that there are no data races. The CPU can also execute or publish memory operations in an order different from source code order.

### 1.2. The JMM Is a Behavioral Contract, Not a RAM Diagram

The JMM specifies which outcomes a multithreaded program is permitted to observe. It does not require every JVM to use the same cache coherence protocol, the same memory barriers, or the same field storage layout.

A JVM can run on x86-64, ARM64, or another CPU architecture. The compiler and runtime are allowed to optimize as long as they adhere to the JMM's guarantees.

Therefore, you should not write code based on assumptions such as:

- The CPU always executes instructions strictly in source code order.
- Writing a field makes it immediately visible to other threads.
- Reading a field will always reload from RAM.
- `sleep()` makes another thread see data.
- A program that runs correctly on a development machine is guaranteed to be correct on every CPU.

The right approach is to establish explicit synchronization relationships using the mechanisms specified by Java.

### 1.3. Intra-thread Semantics and Inter-thread Semantics

Within a single thread, Java preserves program semantics according to language rules. The compiler can reorder or eliminate operations as long as the behavior observable within that thread remains correct.

Across multiple threads, source code order in one thread does not automatically create an observable order in another thread. The JMM uses synchronization relationships to determine what must happen before what.

This is an important distinction: an optimization may preserve the result when running on a single thread yet produce a different result if the program has a data race. Synchronization mechanisms help establish the necessary constraints across threads.

## 2. Three Properties: Atomicity, Visibility, and Ordering

### 2.1. Atomicity

An atomic operation is observed as a single action that cannot be interleaved in a way that exposes a partial state of that operation itself.

For example, writing an `int` value is atomic under the JMM. A thread reading an `int` field will not see half of the new bytes and half of the old bytes from the same write.

However, the atomicity of a single read or write does not mean a read-modify-write sequence of operations is atomic.

~~~java
count++;
~~~

The statement above is conceptually equivalent to:

~~~java
int oldValue = count;
int newValue = oldValue + 1;
count = newValue;
~~~

Two threads can both read 10, both compute 11, and both write 11. The final result is 11 despite two increments. This is a lost update.

### 2.2. Visibility

Visibility is the guarantee that a thread can observe data writes performed by another thread.

If thread A writes `value = 42` and thread B reads `value`, yet there is no appropriate happens-before relationship between the two operations, the JMM does not guarantee B will observe the new value at the expected time.

Mechanisms such as `volatile`, monitor locks, thread start/join, and concurrency utilities can create synchronization relationships to publish data.

### 2.3. Ordering

Ordering determines which operations must be observed in which order across threads.

Example:

~~~java
data = 42;
ready = true;
~~~

In source code, writing `data` comes before writing `ready`. Yet without synchronization, another thread is not guaranteed to observe the two writes in that exact order.

A volatile write/read or monitor unlock/lock can create an ordering relationship so that operations prior to the publication point are seen after the receiving point.

### 2.4. Three Properties Are Related but Do Not Replace Each Other

| Property | Question to answer | Example mechanisms |
|---|---|---|
| Atomicity | Can an operation be observed in a partial state or lose updates due to interleaving? | `AtomicInteger.incrementAndGet()`, `synchronized` |
| Visibility | Does the reading thread see the data published by the writing thread? | `volatile`, unlock/lock, `Future.get()` |
| Ordering | Are operations guaranteed a before-and-after relationship? | happens-before via volatile or monitor |

A single solution can guarantee multiple properties at once. For example, `synchronized` on the same monitor guarantees mutual exclusion for the critical section while also establishing visibility and ordering between an unlock and a subsequent lock.

## 3. Program Order, Synchronizes-With, and Happens-Before

### 3.1. Program Order

Within a single thread, actions are ordered by program order. The JMM guarantees that the thread's behavior conforms to single-threaded semantics, but does not require every physical operation to execute strictly in source code order.

Example:

~~~java
int a = 1;
int b = 2;
int c = a + b;
~~~

The compiler can reorder or optimize operations as long as doing so does not alter the specified single-threaded behavior.

Program order only describes ordering within a single thread. It does not by itself create visibility between two threads.

### 3.2. Synchronizes-With

Certain synchronization actions create a synchronizes-with relationship. Important relationships include:

| Preceding action | Subsequent action | Relationship |
|---|---|---|
| Write to a `volatile` variable | Subsequent read of the same `volatile` variable in synchronization order | Write synchronizes-with read |
| Unlock monitor M | Subsequent lock on the same monitor M | Unlock synchronizes-with lock |
| Calling `Thread.start()` | Actions in the new thread | Start synchronizes-with actions of the started thread |
| Actions of a terminating thread | Another thread detecting that the thread has terminated, e.g., `join()` returning | Termination synchronizes-with detection |
| Calling `interrupt()` | Target thread detecting the interrupt | Interrupt synchronizes-with detection |

These relationships are defined in the Java Memory Model. Note that the monitor must be the exact same lock object, and the volatile read must read the relevant same volatile variable.

### 3.3. Happens-Before

Happens-before (HB) is a memory ordering relationship built from program order and synchronizes-with, then extended by transitivity.

Three core rules:

1. If action A precedes B in the program order of the same thread, A happens-before B.
2. If A synchronizes-with B, A happens-before B.
3. If A happens-before B and B happens-before C, A happens-before C.

~~~mermaid
flowchart LR
    A["Write data: data = 42"] -->|"Program order"| B["Volatile write: ready = true"]
    B -->|"Synchronizes-with"| C["Volatile read: ready"]
    C -->|"Program order"| D["Read data: data"]
~~~

In the diagram, writing `data` happens-before reading `data` through the chain of relationships. A reading thread that sees the `ready` flag published via volatile will see the writes that occurred before the volatile write, provided no other write intervenes under a valid ordering.

### 3.4. Happens-Before Is Not Wall-Clock Time

Happens-before does not state that because one thread ran earlier in real time, all of its writes are automatically seen by another thread.

An action having a smaller timestamp does not automatically create an HB relationship. You need program order combined with a synchronization edge recognized by the JMM.

Similarly, thread A calling `sleep(100)` before thread B does not create a happens-before relationship. `sleep()` and `yield()` are not data publication mechanisms.

### 3.5. Additional Synchronization Rules to Remember

Beyond volatile and monitors, the JMM defines other useful relationships:

- Default field values (`0`, `false`, `null`) are set before any other actions of the program.
- Actions before calling `Thread.start()` happen-before actions in the new thread.
- Actions of a thread happen-before another thread detects that the thread has terminated, e.g., when `join()` returns.
- Calling `interrupt()` happens-before the target thread detects the interrupted state.
- Concurrency APIs have memory consistency effects explicitly stated in their contracts.

These form the foundation for publishing configuration to worker threads, collecting task results, or coordinating multiple threads without having to invent an error-prone custom memory ordering mechanism.

## 4. Data Races and the Sequential Consistency Guarantee

### 4.1. What Is a Data Race?

A data race occurs when two actions access the same variable from different threads, at least one action is a write, and the two actions are not ordered with respect to each other by happens-before.

Example:

~~~java
class Counter {
    int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

If multiple threads call `increment()` and `get()` without synchronization, the accesses can create a data race. Outcomes can include lost updates or reading stale values.

A data race is not just two threads writing simultaneously. One thread writing and another thread reading without synchronization can also be a data race.

### 4.2. Programs with Data Races Still Have JMM Rules

Java does not treat a data race as license for all behavior to become completely arbitrary like some interpretations of undefined behavior in other languages. The JMM still restricts valid outcomes, though those outcomes can be very counterintuitive and depend on JVM optimizations.

You should not rely on an outcome accidentally observed on one machine. A race may disappear in debug mode and then reappear under production load or on a different CPU.

### 4.3. Data-Race-Free Guarantee

A properly synchronized program can be reasoned about as a sequential execution consistent with the program order of each thread. This is commonly called the data-race-free sequential consistency guarantee (DRF-SC).

In other words, if all conflicting accesses are ordered by happens-before, the program can be understood as a valid sequential interleaving, rather than having to reason about strange outcomes caused by data races.

This is why clear synchronization design is usually more important than trying to guess how the CPU or compiler will reorder instructions.

## 5. Atomicity of Reads, Writes, and Updates

### 5.1. Reads/Writes of Primitives and References

The JMM guarantees that reads and writes of reference variables, along with most primitive fields, are atomic. Non-volatile `long` and `double` have an exception in the specification: a single read/write may be treated as two separate 32-bit operations. `volatile long` and `volatile double` are guaranteed atomic.

Modern HotSpot JVMs on 64-bit platforms typically perform aligned `long`/`double` accesses as 64-bit operations, but an implementation observation should not be taken as a portable JMM guarantee.

### 5.2. Read-Modify-Write Is Not Automatically Atomic

The following expressions typically consist of multiple steps:

~~~java
count++;
count += delta;
balance = balance - amount;
if (state == READY) {
    state = RUNNING;
}
~~~

Even when `count`, `balance`, or `state` is `volatile`, the read-modify-write sequence can still be interleaved by another thread.

Example of two threads incrementing concurrently:

~~~java
volatile int count = 0;

// Thread A                 // Thread B
int a = count;              int b = count;
count = a + 1;              count = b + 1;
~~~

Both individual reads and writes are atomic, yet the final result can be 1 instead of 2.

### 5.3. When Atomic Updates Are Needed

If the operation only protects a single numeric variable, an atomic class can be used:

~~~java
AtomicInteger count = new AtomicInteger();

count.incrementAndGet();
~~~

If the operation updates multiple fields that must preserve an invariant, you typically need a lock or an immutable state design where a single reference to a new state is atomically replaced.

For example, two fields `available` and `reserved` must always sum to `capacity`. Using two separate `AtomicInteger` instances does not guarantee updating the pair as an atomic transaction.

## 6. Visibility and Ordering with `volatile`

### 6.1. What Does `volatile` Provide?

A volatile write has a synchronizes-with relationship with subsequent reads of the same variable in synchronization order. This creates visibility and ordering between the writing thread and reading thread.

This can be understood through the release/acquire model:

- **Volatile write** has release effect: operations preceding it in the thread are not allowed to be published after the release point in a way that violates the JMM.
- **Volatile read** has acquire effect: operations following it are not allowed to be observed as having occurred before the acquire point.
- A matching write/read pair creates a happens-before relationship.

### 6.2. Example: Publishing Data with a `volatile` Flag

~~~java
class MessageBox {
    private int payload;
    private volatile boolean ready;

    void publish() {
        payload = 42;
        ready = true;
    }

    int consume() {
        if (ready) {
            return payload;
        }
        return -1;
    }
}
~~~

When the reading thread sees `ready == true` from the corresponding volatile write, it also sees `payload = 42` performed before that volatile write.

Order:

1. Writing thread updates `payload`.
2. Writing thread performs volatile write `ready = true`.
3. Reading thread performs volatile read of `ready`.
4. If it reads `true`, the thread reads `payload`.

The HB relationship flows from step 1 through steps 2 and 3 to step 4.

### 6.3. `volatile` Does Not Create Mutual Exclusion

Multiple threads can read and write a volatile field concurrently. `volatile` does not guard a critical section and does not prevent two threads from performing computations based on an old value.

~~~java
volatile int requests = 0;

void record() {
    requests++; // can still lose updates
}
~~~

If you need an exact counter increment, use `AtomicInteger`, `LongAdder` depending on requirements, or `synchronized`.

### 6.4. `volatile` Suits Simple State Flags

Example of a stop flag:

~~~java
class Worker implements Runnable {
    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

    @Override
    public void run() {
        while (!stopped) {
            doWork();
        }
    }
}
~~~

The thread running the loop re-reads volatile `stopped` according to volatile semantics. When another thread writes `true`, the worker can observe the change under the synchronization relationship.

If a plain field were used, the compiler could optimize the loop assuming no synchronized inter-thread write occurs, causing the worker not to observe the change as expected.

### 6.5. Publishing an Object via a `volatile` Reference

~~~java
class Configuration {
    final String endpoint;
    final int timeoutMillis;

    Configuration(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

class ConfigHolder {
    private volatile Configuration current;

    void reload() {
        Configuration next =
                new Configuration("https://service.example", 2_000);
        current = next;
    }

    Configuration get() {
        return current;
    }
}
~~~

The thread constructs the object before writing the volatile reference. A thread reading the volatile reference afterward can see the values initialized prior to publication.

After publication, if the object continues to be modified, those mutations still require an appropriate synchronization mechanism. A volatile reference does not turn the entire object graph immutable or automatically synchronize mutable internal fields.

### 6.6. When Is `volatile` Not Enough?

Do not use `volatile` alone if you need to:

- Update a variable with read-modify-write without losing updates.
- Maintain an invariant across multiple fields.
- Execute multiple operations as a single critical section.
- Protect a mutable collection from concurrent updates.
- Ensure a check-then-act sequence is atomic.

In those cases, consider locks, appropriate atomic operations, or immutable state.

## 7. Mutual Exclusion, Visibility, and Ordering with `synchronized`

### 7.1. Monitor Locks

Every Java object can be used as a monitor:

~~~java
synchronized (lock) {
    // critical section
}
~~~

At any given time, only one thread can own the same monitor. When a thread exits a synchronized block, it releases the monitor. A thread that later acquires the same monitor will see the writes performed before the corresponding unlock.

### 7.2. Unlock and Lock Create Happens-Before

JMM rule:

**An unlock operation on monitor M synchronizes-with every subsequent lock operation on the same monitor M in synchronization order.**

This means:

- Writes inside the critical section before unlock are published.
- A thread acquiring the same lock can see those writes.
- Critical sections using the same monitor are ordered with respect to one another.
- Two threads using two different lock objects do not automatically create this synchronization relationship.

### 7.3. Example: Protecting a Counter

~~~java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

Both `increment()` and `get()` synchronize on the same `this`. The increment is inside the critical section so two threads cannot perform read-modify-write concurrently. Lock release/acquire also publishes the new value to subsequent reading threads.

Another approach uses a private lock:

~~~java
class SafeCounter {
    private final Object lock = new Object();
    private int value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public int get() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

A private lock prevents external code from inadvertently synchronizing on the same object and altering the class's locking behavior.

### 7.4. All Related Accesses Must Follow the Same Protocol

If one method writes a field inside `synchronized` but another method reads the field outside the lock, the reader does not automatically receive a visibility guarantee simply because the writer is synchronized.

~~~java
class State {
    private int value;

    synchronized void update(int next) {
        value = next;
    }

    int read() {
        return value; // does not acquire the same lock
    }
}
~~~

`read()` does not establish a matching unlock/lock edge. If you want to use a lock to protect a field, every related read/write path must follow the same protocol. You can synchronize the read or choose `volatile` if the field's semantics fit.

### 7.5. Synchronized Methods and Synchronized Blocks

Instance method:

~~~java
synchronized void update() {
    // locks on this
}
~~~

Static method:

~~~java
static synchronized void updateGlobal() {
    // locks on the Class object of the class
}
~~~

Block:

~~~java
synchronized (privateLock) {
    // locks on privateLock
}
~~~

A `synchronized` instance method uses the instance's monitor; a static synchronized method uses the `Class` object's monitor. They do not automatically synchronize with each other unless the code explicitly uses the same monitor.

## 8. Other Mechanisms Creating Happens-Before

### 8.1. `Thread.start()`

Operations occurring before calling `start()` happen-before all actions in the new thread.

~~~java
int[] input = {1, 2, 3};

Thread worker = new Thread(() -> {
    System.out.println(input[0]);
});

worker.start();
~~~

Values written into `input` before `start()` are published to the new thread. However, if the initiating thread continues to modify `input` concurrently after `start()`, those modifications require their own synchronization mechanism.

### 8.2. `Thread.join()`

When thread A terminates, actions of A happen-before thread B detects that A has terminated, such as when `join()` returns successfully.

~~~java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 42;
});

worker.start();
worker.join();

System.out.println(result[0]); // sees 42
~~~

`join()` both waits for the thread to finish and creates a visibility relationship under the JMM. Simply polling a plain flag variable without synchronization cannot replace `join()` with an arbitrary polling loop.

### 8.3. Interrupt

Calling `interrupt()` synchronizes-with the action the target thread uses to detect the interrupted state.

~~~java
Thread worker = new Thread(() -> {
    try {
        blockingOperation();
    } catch (InterruptedException e) {
        cleanup();
    }
});

worker.start();
worker.interrupt();
~~~

Interruption is a cooperative signaling/cancellation mechanism. It does not automatically stop a thread immediately and does not replace safe shared-state design.

### 8.4. `ExecutorService` and `Future`

Standard concurrency APIs specify memory consistency effects. For example, actions before submitting a task to an `ExecutorService` happen-before actions in that task; actions in the task happen-before retrieving the result via `Future.get()`.

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

int[] input = {7};
Future<Integer> future = executor.submit(() -> input[0] * 2);

int result = future.get();
executor.shutdown();
~~~

The result is retrieved via `Future.get()` under the API's memory consistency contract. If data is modified concurrently after submission, proper synchronization is still needed for those updates.

### 8.5. `BlockingQueue` and Synchronization Primitives

APIs such as `BlockingQueue`, `CountDownLatch`, `Semaphore`, `CyclicBarrier`, `Phaser`, and concurrent collections provide synchronization guarantees documented in their API contracts.

Example with a latch:

~~~java
CountDownLatch ready = new CountDownLatch(1);
int[] config = new int[1];

Thread producer = new Thread(() -> {
    config[0] = 99;
    ready.countDown();
});

producer.start();
ready.await();

System.out.println(config[0]);
~~~

Actions before `countDown()` are published to the thread after `await()` returns according to the memory consistency guarantee of `CountDownLatch`.

Prefer standard synchronization primitives when they fit the problem. They keep protocols readable and reduce the risk of inventing a broken custom memory ordering mechanism.

## 9. Safe Publication and `final` Fields

### 9.1. What Is Publication?

Publication is the act of making an object/reference accessible to another thread. An object can be published by:

- Assigning to a volatile field.
- Assigning to a field under a monitor while readers acquire the same monitor.
- Assigning to a static field during class initialization.
- Passing through a thread prior to `start()`.
- Placing into a concurrent collection or blocking queue.
- Returning through an API with a memory consistency guarantee.

If a reference is published without an appropriate mechanism, a reading thread may observe the object in an unguaranteed state.

### 9.2. Safe Publication with `volatile`

~~~java
class Holder {
    private volatile Config config;

    void initialize() {
        Config next = new Config();
        next.setEndpoint("https://api.example");
        config = next;
    }

    Config current() {
        return config;
    }
}
~~~

Initialization operations prior to the volatile write are published to reading threads after the volatile read. If `Config` continues to be mutated after publication, an appropriate lock/volatile/atomic protocol is needed for those mutations.

### 9.3. Safe Publication with `synchronized`

~~~java
class Holder {
    private Config config;

    synchronized void initialize() {
        config = new Config();
    }

    synchronized Config current() {
        return config;
    }
}
~~~

The writer unlocks the monitor when the method exits. The reader acquires the same monitor before reading. The happens-before relationship ensures the reader sees the state published earlier.

### 9.4. Final Field Semantics

The JMM provides a special guarantee for `final` fields when an object is properly constructed. When the constructor completes without leaking `this` during construction, threads observing the object can receive the final values set in the constructor according to final-field semantics.

~~~java
final class Endpoint {
    private final String host;
    private final int port;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
~~~

Final fields make immutable objects easier to reason about. However, `final` is not a general replacement for safe publication of all mutable state.

### 9.5. Do Not Let `this` Escape the Constructor

Unsafe example:

~~~java
class BrokenConfig {
    static volatile BrokenConfig shared;
    final int limit;

    BrokenConfig() {
        shared = this; // published before construction finishes
        limit = 100;
    }
}
~~~

Another thread can read `shared` before the constructor finishes. Publishing `this` prematurely breaks the safe-initialization assumption for final fields.

Fully initialize the object first, then publish it using an appropriate synchronization mechanism.

### 9.6. Static Initialization and the Initialization-on-Demand Holder

Class initialization is synchronized by the JVM. This makes the holder idiom a simple and safe way to perform lazy initialization:

~~~java
final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE =
                new ServiceRegistry();
    }

    static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

The `Holder` class is initialized when used for the first time. The class initialization mechanism guarantees that threads observe the initialization result after initialization completes.

This is a suitable option for a lazy singleton when complex lifecycle management or dependency injection is not required.

## 10. Atomic Classes and Compare-and-Set

### 10.1. `AtomicInteger` and `AtomicLong`

Atomic classes provide atomic operations on a single variable:

~~~java
AtomicInteger count = new AtomicInteger();

int current = count.incrementAndGet();
boolean changed = count.compareAndSet(0, 1);
~~~

`incrementAndGet()` performs the increment as an atomic operation. `compareAndSet(expected, update)` updates only when the current value matches `expected`.

Atomic classes do not just guarantee atomicity; their methods also have specified memory effects for coordinating with other threads.

### 10.2. Compare-and-Set (CAS)

CAS can be modeled as:

1. Read the current value.
2. Compare with `expected`.
3. If equal, update to `update` as a single atomic operation.
4. If not equal, do not update and return failure.

~~~mermaid
flowchart TD
    A["Read current value"] --> B{"current == expected?"}
    B -->|Yes| C["CAS writes update atomically"]
    B -->|No| D["Return failure"]
    C --> E["Success"]
    D --> F["Re-read / retry if needed"]
~~~

CAS is often the foundation of lock-free algorithms and atomic updates. However, code using CAS must still handle retries, contention, and memory ordering properly.

### 10.3. Atomic Update Functions Can Be Called Multiple Times

Methods such as `updateAndGet()` or `getAndUpdate()` may re-evaluate the update function if CAS fails due to contention.

~~~java
atomic.updateAndGet(value -> value + 1);
~~~

The update function should be pure and produce no external side effects. If the function sends an email, increments another counter, or writes business logs, the side effect may occur multiple times even though only one atomic update succeeds.

### 10.4. The ABA Problem

CAS compares the current value with `expected`. If a variable changes from A to B and back to A, CAS can see A and succeed even though the state changed in between. This is the ABA problem.

For algorithms where change history matters, `AtomicStampedReference` or `AtomicMarkableReference` can be used to attach a version/marker alongside the reference.

Not every atomic update suffers from a harmful ABA issue. It only matters when correctness depends on detecting every intermediate change.

### 10.5. `LongAdder` for High-Contention Counters

`LongAdder` distributes updates across multiple cells under high contention, then sums them when `sum()` is called:

~~~java
LongAdder requests = new LongAdder();

void recordRequest() {
    requests.increment();
}

long totalRequests() {
    return requests.sum();
}
~~~

It fits throughput statistics or metrics where updates are frequent. `sum()` is not a strictly atomic snapshot while threads are concurrently updating. If you need an exact linearizable value for control logic, `AtomicLong` or a lock is more suitable.

## 11. `VarHandle` and Memory Access Levels

### 11.1. What Is `VarHandle`?

Introduced in Java 9, `VarHandle` provides access to fields, array elements, or variables under various memory ordering modes. It supports atomic operations such as compare-and-set without always needing a wrapper atomic object.

Example:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

class State {
    int value;

    static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(State.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
~~~

### 11.2. Primary Access Modes

| Access mode | General meaning |
|---|---|
| Plain (`get`, `set`) | Access with ordinary semantics; adds no inter-thread ordering |
| Opaque (`getOpaque`, `setOpaque`) | Guarantees coherence for the same variable, but very weak ordering with respect to other variables |
| Acquire (`getAcquire`) | Operations after acquire cannot be observed before the acquire point |
| Release (`setRelease`) | Operations before release are ordered before the release point |
| Volatile (`getVolatile`, `setVolatile`) | Ordering and visibility matching volatile semantics |

`VarHandle` also provides atomic operations such as `compareAndSet`, `getAndAdd`, and variants with different memory orderings. Choose a mode based on the synchronization protocol, not simply because a name sounds faster.

### 11.3. Release/Acquire Publication

A producer can write a shared variable using release:

~~~java
VALUE.setRelease(state, 42);
~~~

A consumer reads the same variable using acquire:

~~~java
int value = (int) VALUE.getAcquire(state);
~~~

The example above illustrates release/acquire on the same `value` variable. If using a flag to publish a payload in another field, the producer must write the payload before `setRelease(flag, ...)`; the consumer must read the published state via `getAcquire(flag)` before reading the payload. The consumer receives that guarantee only when the acquire observes the value published by the producer. An acquire that reads an old value does not automatically make new data appear.

### 11.4. Memory Fences

`VarHandle` provides fences such as `acquireFence()`, `releaseFence()`, and `fullFence()` for advanced scenarios.

Fences place ordering constraints on memory operations according to their semantics. However, simply inserting fences into two threads does not automatically create a synchronization relationship between them. You still need a communication mechanism or appropriate synchronization variable so the receiving thread knows the data has been published.

Unless you truly need custom memory ordering, prefer `volatile`, `synchronized`, atomic classes, and concurrency utilities. They are easier to verify and maintain.

## 12. Reordering: Why Source Code Order Is Not Enough

### 12.1. Compilers and CPUs Can Reorder

The compiler can reorder operations if doing so does not alter single-threaded semantics and still adheres to the JMM. The CPU can also execute independent operations in an order different from program order.

For example, two independent writes:

~~~java
x = 1;
y = 1;
~~~

Without a synchronization relationship, another thread is not guaranteed to observe `x` before `y`. The compiler or CPU can cause the observed order to differ.

### 12.2. Message Passing Without `volatile`

~~~java
class Message {
    int data;
    boolean ready;
}

// Writer
message.data = 42;
message.ready = true;

// Reader
if (message.ready) {
    use(message.data);
}
~~~

Without synchronization, the reader may see `ready == true` yet not see the new value of `data`. The reader may also fail to observe the `ready` change at the expected time.

Fix with a `volatile` flag:

~~~java
class Message {
    int data;
    volatile boolean ready;
}
~~~

The writer writes `data` before the volatile write; the reader reads the volatile flag before reading `data`. The volatile write/read pair establishes happens-before.

### 12.3. Store Buffering Litmus Test

A classic example using two variables initially equal to 0:

~~~java
int x = 0;
int y = 0;

// Thread 1
x = 1;
int r1 = y;

// Thread 2
y = 1;
int r2 = x;
~~~

Without synchronization, `r1 == 0` and `r2 == 0` is an outcome permitted by the JMM. Each thread can read the old value of the variable written by the other thread.

If both `x` and `y` are `volatile`, synchronization order must be consistent with each thread's program order. The combination where both reads see 0 is no longer a valid outcome in this model.

This example shows that visibility and ordering must be explicitly designed and cannot be inferred merely from the order of statements in source code.

### 12.4. `sleep()` Does Not Fix Reordering

Example:

~~~java
while (!ready) {
    Thread.sleep(10);
}
~~~

If `ready` is a plain field without synchronization, `sleep()` does not create happens-before. The thread may still fail to observe updates as expected.

Use `volatile`, a lock, a latch, or an appropriate synchronization primitive. Do not use delays to "wait for memory to update".

## 13. Choosing a Mechanism Matching the Requirements

| Requirement | Commonly suitable mechanism | Reason |
|---|---|---|
| Simple status flag, one writer and multiple readers | `volatile` | Visibility and ordering for reads/writes |
| Critical section updating multiple fields | `synchronized` or `Lock` | Mutual exclusion and visibility |
| Atomic increment/decrement counter | `AtomicInteger` / `AtomicLong` | Atomic read-modify-write |
| High-contention statistics counter | `LongAdder` | Improves scalability; accepts non-atomic sum snapshot |
| Publishing an immutable snapshot | `volatile` reference or lock | Publishes already-constructed object |
| Running tasks and collecting results | `ExecutorService` + `Future` | Has memory consistency guarantee |
| Producer-consumer | `BlockingQueue` | Combines data transfer and synchronization |
| Simple lazy singleton | Initialization-on-demand holder | Safe class initialization |
| Custom memory ordering, low-level API | `VarHandle` | Choose plain/opaque/acquire/release/volatile/CAS |

Do not choose a primitive solely on theoretical performance. Start with clear semantics, then measure contention and latency before dropping to lower-level mechanisms.

## 14. Common Concurrency Bugs

### 14.1. Stale Read

One thread writes a plain field; another thread reads it without HB. The reader may observe an old value or fail to observe updates in the expected timeframe.

Fix: `volatile`, a lock, or a synchronization primitive with an appropriate contract.

### 14.2. Lost Update

Two threads both execute `count++`, each overwriting the other's result.

Fix: `synchronized`, `AtomicInteger.incrementAndGet()`, or `LongAdder` if only statistics are needed.

### 14.3. Non-Atomic Check-Then-Act

~~~java
if (cache.get(key) == null) {
    cache.put(key, load(key));
}
~~~

Two threads can both see the cache entry missing and both call `load`. If single initialization is required, you need `computeIfAbsent`, a lock, or an appropriate synchronization mechanism. `ConcurrentHashMap` provides atomic operations under its contract, though the mapping function must also be properly designed.

### 14.4. Double-Checked Locking Missing `volatile`

The following pattern is unsafe in Java if `instance` is not `volatile`:

~~~java
if (instance == null) {
    synchronized (Lock.class) {
        if (instance == null) {
            instance = new Service();
        }
    }
}
~~~

A reader outside the lock can observe a published reference without the required visibility/ordering guarantees for the initialized state.

If using double-checked locking, declare:

~~~java
private static volatile Service instance;
~~~

Or use the holder idiom where appropriate.

### 14.5. Using Different Locks for the Same State

If the writer synchronizes on `lockA` while the reader synchronizes on `lockB`, the two sides do not establish an unlock/lock synchronizes-with edge on the same monitor.

Fix: unify the lock protocol and keep locks private whenever possible.

### 14.6. Publishing an Object Before Construction Finishes

Do not place `this` into a static field, callback, thread, or listener inside a constructor before invariants are established. Finish construction first, then publish with a safe mechanism.

### 14.7. Assuming a Thread-Safe Collection Makes Stored Objects Thread-Safe

A concurrent collection protects collection operations according to its contract. It does not automatically make mutable objects stored inside it thread-safe. If multiple threads concurrently modify a value object, that object still needs its own synchronization.

## 15. Hands-On: Identifying Atomicity, Visibility, and Ordering

### 15.1. Lost Update Experiment

~~~java
import java.util.concurrent.CountDownLatch;

public class LostUpdateDemo {
    private static int count;

    public static void main(String[] args) throws Exception {
        int workers = 4;
        int increments = 100_000;

        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] threads = new Thread[workers];

        for (int t = 0; t < workers; t++) {
            threads[t] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }

                for (int i = 0; i < increments; i++) {
                    count++;
                }
            });
            threads[t].start();
        }

        ready.await();
        start.countDown();

        for (Thread thread : threads) {
            thread.join();
        }

        System.out.println("expected = " + (workers * increments));
        System.out.println("actual   = " + count);
    }
}
~~~

The actual result is usually lower than the expected value because many increments are lost. `join()` ensures the main thread observes the completed actions of the workers, but it does not fix lost updates that already happened inside the loop.

Try replacing `count++` with `synchronized` or `AtomicInteger.incrementAndGet()` and compare.

### 15.2. Visibility Experiment with a `volatile` Flag

~~~java
class StopDemo {
    private volatile boolean stopped;

    void requestStop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doSmallWork();
        }
    }

    private void doSmallWork() {
        // Illustrative work
    }
}
~~~

Compare with a version without `volatile`. Do not use `sleep()` as a fix. When testing, set a time limit and have a way to terminate the process to avoid an infinitely running thread.

### 15.3. Publication Experiment

Create an object with multiple fields initialized in its constructor. Publish the object via:

- A plain field.
- A `volatile` reference.
- The same monitor lock.
- A `BlockingQueue`.

Observe and explain which mechanism creates happens-before. Do not conclude that one run without errors means unsynchronized publication is safe; races can be hard to reproduce.

### 15.4. Using jcstress for Litmus Tests

`jcstress` is OpenJDK's concurrency testing tool, designed to explore possible execution outcomes in small multithreaded programs.

A test typically defines:

- Shared state.
- Concurrent actors.
- Expected, acceptable, or forbidden outcomes.
- Many runs across different runtimes and architectures.

`jcstress` is useful for testing memory model assumptions such as store buffering, publication, CAS, and `VarHandle` ordering. It does not replace proper JMM design and does not prove every production workload is safe.

## 16. Diagnosing Visibility and Ordering Bugs in Applications

### 16.1. Start from Shared Variables and Protocols

When encountering a bug that appears only under load:

1. Identify fields or objects accessed by multiple threads.
2. List all read and write sites.
3. Determine which lock, `volatile`, atomic, or concurrent API protects each access.
4. Check whether writers and readers use the same synchronization protocol.
5. Look for non-atomic read-modify-write or check-then-act operations.
6. Check whether objects are published before construction completes.

Do not start by adding `volatile` to every field. You must identify the exact property that is missing.

### 16.2. Thread Dumps

You can capture a thread dump with:

~~~bash
jcmd PID Thread.print
~~~

Thread dumps are useful for seeing:

- Where threads are running or waiting.
- Whether threads are `BLOCKED` on a monitor.
- Whether there is a deadlock or lock contention.
- Whether a worker pool is saturated.
- Whether threads are waiting on a latch, queue, or future.

A thread dump does not prove whether a field has proper visibility. It is a snapshot of thread states and stacks, not a direct detector for every data race.

### 16.3. JFR

JFR can record events such as monitor contention, thread parking, thread scheduling, execution samples, and certain synchronization events depending on configuration/JDK.

Start a recording:

~~~bash
jcmd PID JFR.start name=concurrency settings=profile duration=60s filename=concurrency.jfr
~~~

View summary:

~~~bash
jfr summary concurrency.jfr
~~~

JFR helps locate contention and understand thread behavior over time. It is not a general data race detector and does not prove happens-before relationships for every access.

### 16.4. Logs and Timing Can Mask Bugs

Adding logging, breakpoints, or `sleep` can change timing and make a race disappear. Some logging APIs also have internal synchronization, unintentionally altering observed behavior.

When a bug disappears after adding logs, do not conclude the bug is fixed. Find the actual synchronization protocol and retest under controlled workloads.

### 16.5. Distinguishing Visibility Bugs from Deadlocks

| Symptom | Likely cause | Tool / check |
|---|---|---|
| Thread keeps reading stale flag | Visibility or broken protocol | Check `volatile`/lock/HB |
| Counter lower than expected | Lost update | Check read-modify-write; use atomic/lock |
| Requests hang, threads `BLOCKED` | Lock contention or deadlock | Thread dump, JFR monitor events |
| Object has default fields despite visible reference | Unsafe publication or constructor escape | Check safe publication / `final` fields |
| Behavior changes across CPUs/JDKs | Race or invalid ordering assumption | jcstress, JMM reasoning, protocol audit |
| Slow only under load | Contention or oversynchronization | JFR, lock profiling, throughput/latency |

## 17. Process for Designing and Reviewing Multithreaded Code

Before deploying shared-state code to production, answer:

1. Which variables are accessed from multiple threads?
2. Does at least one thread write to that variable?
3. Are all conflicting accesses ordered by happens-before?
4. Does an operation consist of multi-step read-modify-write?
5. Do multiple fields form an invariant that must be updated together?
6. Are objects published after construction completes?
7. Does any thread read a field outside a lock while the writer uses a lock?
8. Is `volatile` sufficient for the semantics, or is mutual exclusion required?
9. Can an atomic update function have side effects and be invoked multiple times?
10. Can a concurrent collection, latch, queue, or `Future` replace a custom-built protocol?
11. Is a consistent snapshot needed, or only a near-real-time statistics counter?
12. Are there concurrency tests or `jcstress` tests for critical assumptions?

Prefer immutable state and simple protocols. If mutable state must be shared, encapsulate access behind an abstraction with clear locks or atomic operations. Avoid spreading a hard-to-understand memory ordering protocol across multiple classes.

## 18. Pitfalls to Avoid

1. **Assuming source code order is the order every thread will observe.** Reordering is permitted as long as it complies with the JMM.
2. **Assuming an atomic `int` write means `count++` is atomic.** Read-modify-write consists of multiple operations.
3. **Assuming `volatile` provides both visibility and mutual exclusion.** `volatile` does not lock critical sections.
4. **Assuming a `volatile` counter does not lose updates.** Two threads can still read the same value and overwrite each other.
5. **Assuming `sleep()` or `yield()` creates happens-before.** They are not memory synchronization mechanisms.
6. **Assuming any unlock synchronizes with any lock.** Both operations must involve the same monitor.
7. **Assuming a synchronized writer makes every reader see the data.** Readers must acquire the same lock or use another visibility mechanism.
8. **Assuming any action occurring earlier in real time happens-before.** HB requires program order and JMM-recognized synchronization edges.
9. **Assuming `final` fields replace `volatile` for all state.** Final-field semantics do not make mutable objects thread-safe.
10. **Assuming an atomically written object reference means the object was safely published.** An atomic reference write does not automatically publish all fields if a synchronization relationship is missing.
11. **Assuming a concurrent collection makes objects inside it thread-safe.** It only guarantees the semantics of collection operations.
12. **Assuming CAS always solves every race.** CAS on one variable does not automatically protect multi-field invariants and can suffer from ABA.
13. **Assuming `LongAdder.sum()` is an atomic snapshot during concurrent updates.** It suits statistics, not all control logic.
14. **Assuming a standalone fence synchronizes two threads.** A communication protocol is needed to connect operations.
15. **Assuming JFR or thread dumps can prove there are no data races.** They assist diagnosis but do not replace JMM reasoning.
16. **Assuming a test run repeatedly without reproducing a bug proves code is correct.** Races can depend on timing, CPU, and JIT.
17. **Assuming adding logging fixed a race if the bug disappears.** Logging can alter timing and mask symptoms.
18. **Assuming every field should be `volatile` to be safe.** Choose mechanisms based on invariants and required semantics.

## Conclusion

Atomicity, visibility, and ordering are three distinct facets of multithreaded correctness. Atomicity protects an operation from partial observation or lost updates; visibility ensures reading threads observe published data; ordering establishes the required order between operations. A single primitive can provide one or more properties, yet you must not infer the remaining properties if the API does not guarantee them.

The JMM uses program order, synchronizes-with, and happens-before to define inter-thread relationships. `volatile` suits publishing state and data under release/acquire; `synchronized` suits critical sections needing mutual exclusion; atomic classes and CAS suit atomic updates; concurrency utilities provide ready-made protocols; and `VarHandle` is for cases needing lower-level memory ordering control.

When reviewing code, identify every shared variable, conflicting access, and invariant to preserve. Establish explicit happens-before edges, avoid non-atomic read-modify-write, and publish objects after construction finishes. Use `jcstress` to test memory model assumptions, JFR and thread dumps to investigate contention or thread state, and verify with representative workloads.
