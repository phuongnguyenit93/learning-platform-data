# Happens-Before and Reasoning About Data Passing Between Threads

In Java, having one thread write data before another thread in wall-clock time is not enough to guarantee that the reading thread sees the new data. To reason accurately about data passing, you must determine the **happens-before (HB)** relationship between actions. This relationship is the foundation of the Java Memory Model (JMM): it tells us which writes are published to which reads, and which operations must be observed in order.

Happens-before is constructed from program order within each thread and synchronization edges such as volatile write/read, monitor unlock/lock, thread start/join, and concurrency APIs with memory consistency guarantees. By combining edges through transitivity, we can prove that a write in a data-producing thread is visible in a data-consuming thread.

This lesson focuses on reading and constructing happens-before graphs. You will learn how to identify synchronization edges, trace data-passing chains, distinguish memory ordering from real time, check for intervening writes, and apply this to common handoff patterns such as volatile flags, locks, queues, latches, and Futures.

## Learning Objectives

After this lesson, you can:

1. Define happens-before and explain why it is a transitive memory ordering relationship.
2. Distinguish program order, synchronizes-with, and happens-before.
3. Identify HB edges created by `volatile`, monitors, thread lifecycle, and concurrency utilities.
4. Construct an HB graph from multithreaded code.
5. Reason about when a write is published to a plain field read.
6. Detect cases where HB exists yet an earlier write is no longer the value read because another write intervened.
7. Choose an appropriate handoff mechanism for producer-consumer, worker tasks, and shared state.
8. Analyze stale reads, lost updates, unsafe publication, and data races.
9. Understand the limits of `sleep`, logging, timestamps, and thread dumps when investigating memory visibility.
10. Write and review multithreaded code based on HB relationships rather than guessing CPU behavior.

## 1. What Is Happens-Before?

### 1.1. A Memory Ordering Relationship Between Actions

Happens-before is a memory ordering relationship defined by the JMM. If action A happens-before action B, Java's memory guarantees require B to be treated as occurring after A in the memory model.

For example, within the same thread:

~~~java
int payload = 42;
boolean ready = true;
~~~

The write to `payload` precedes the write to `ready` in program order. Therefore, writing `payload` happens-before writing `ready`.

However, that only establishes a relationship within the writing thread. If another thread reads `ready` and `payload`, we still need a synchronization edge connecting the writing thread to the reading thread.

### 1.2. Three Building Blocks of HB Relationships

You can reason about HB using three rules:

1. **Program order:** within the same thread, an earlier action in program order happens-before a later action.
2. **Synchronizes-with:** certain pairs of synchronization actions create an edge from the publishing action to the receiving action.
3. **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

~~~mermaid
flowchart LR
    A["A: write payload"] -->|"Program order"| B["B: publish status"]
    B -->|"Synchronizes-with"| C["C: receive status"]
    C -->|"Program order"| D["D: read payload"]
    A -. "Happens-before via transitivity" .-> D
~~~

If A is the write to `payload`, B is the volatile write of the flag, C is the volatile read seeing that write, and D is the read of `payload`, then A happens-before D.

### 1.3. Happens-Before Is a Partial Order

HB is not a global timeline forcing every action of every thread into a single total order.

If two actions are not connected by program order or synchronization edges along a valid chain, they may not be ordered by HB. We call them unordered or concurrent with respect to the memory relationship, even if in reality one action occurred earlier by the wall clock.

Example:

~~~java
// Thread A
x = 1;

// Thread B
y = 1;
~~~

Without communication or synchronization between the two threads, the two writes have no HB relationship with each other. The JMM does not require thread A to be considered as running before thread B.

### 1.4. Happens-Before Is Not Real Time

Suppose logs record:

~~~text
10:00:00.001 Thread A: write value
10:00:00.003 Thread B: read value
~~~

The timestamps show that the write was logged before the read. Yet timestamps do not automatically create a happens-before edge. Clocks can have coarse resolution, logs can be buffered, and logging itself can occur at a different time from the memory access.

To conclude visibility, you must find the synchronization mechanism in the code and API contract.

### 1.5. Happens-Before Is Not a RAM Flush Command

HB is a semantic contract. The JVM may implement it using memory barriers, cache-coherence operations, compiler constraints, or other mechanisms depending on the architecture.

Developers do not need to manually flush caches. The code's job is to use the proper Java mechanisms that create HB relationships.

## 2. Program Order: The First Edge in the Graph

### 2.1. Ordering Within One Thread

Actions of a single thread have program order under Java semantics. Example:

~~~java
void publish() {
    int a = 10;        // A
    int b = a + 5;     // B
    state = b;         // C
}
~~~

We have A HB B and B HB C; by transitivity, A HB C.

The compiler can optimize or reorder machine instructions as long as it preserves behavior permitted by the JMM. Program order describes the semantic ordering of actions, not a requirement that the CPU emit physical instructions strictly in source code order.

### 2.2. Program Order Does Not Connect Two Threads

~~~java
// Thread A
payload = 42;

// Thread B
int value = payload;
~~~

Each thread has its own program order, but there is no synchronization edge between these two actions yet. Just because thread A finished before thread B in one debugging observation is not enough to prove B must see 42.

### 2.3. Build the Graph Per Thread First

When reading multithreaded code, first separate actions by thread:

~~~text
Thread A:  A1 -> A2 -> A3
Thread B:  B1 -> B2 -> B3
Thread C:  C1 -> C2
~~~

Arrows in each row represent program order. Only then add synchronizes-with edges between threads. Once the graph has sufficient edges, use transitivity to deduce the remaining HB relationships.

This approach avoids seeing two nearby lines of code and assuming they share a memory relationship.

## 3. Important Synchronizes-With Edges

### 3.1. Volatile Write and Volatile Read

A write to a `volatile` variable synchronizes-with subsequent reads of the same variable in synchronization order.

~~~java
class Mailbox {
    int payload;
    volatile boolean ready;

    void send() {
        payload = 42;   // A
        ready = true;   // B: volatile write
    }

    int receive() {
        if (ready) {    // C: volatile read
            return payload; // D
        }
        return -1;
    }
}
~~~

If C reads the `true` value published by B, we have:

- A HB B by program order.
- B synchronizes-with C because B is a volatile write and C is the matching volatile read.
- C HB D by program order.
- Therefore A HB D.

Thus, the reader sees the `payload` written before that publication.

A volatile read returning `false` does not prove the producer has not run; the reader may have read the old value before the producer published. Code must handle the not-ready state.

### 3.2. Each `volatile` Variable Creates Its Own Protocol

If the producer writes `ready` yet the consumer reads a different `volatile` variable, the two operations cannot be automatically linked:

~~~java
volatile boolean ready;
volatile boolean started;

// Writer
payload = 42;
ready = true;

// Reader
if (started) {
    use(payload);
}
~~~

Reading `started` does not receive data published through `ready`. Two different `volatile` variables do not create a synchronization edge merely because both are `volatile`.

Use the same variable as the handoff point or a synchronization primitive with an appropriate contract.

### 3.3. Monitor Unlock and Lock

An unlock operation on monitor M synchronizes-with subsequent lock operations on the same monitor M in synchronization order.

~~~java
class SharedBox {
    private final Object lock = new Object();
    private int payload;

    void write(int value) {
        synchronized (lock) {
            payload = value; // A
        } // B: unlock lock
    }

    int read() {
        synchronized (lock) { // C: lock same object
            return payload;   // D
        }
    }
}
~~~

We have A HB B, B synchronizes-with C, and C HB D. Therefore A HB D.

The reader must use the exact same monitor object. If the writer locks `lockA` while the reader locks `lockB`, this unlock/lock edge does not exist.

### 3.4. Synchronized Methods

An instance synchronized method locks the monitor of `this`:

~~~java
synchronized void update() {
    state = READY;
}
~~~

A static synchronized method locks the corresponding `Class` object:

~~~java
static synchronized void updateGlobal() {
    globalState = READY;
}
~~~

An instance method and a static method do not automatically synchronize with each other because they use different monitors.

### 3.5. `ReentrantLock`

`ReentrantLock` provides lock/unlock with corresponding memory synchronization effects. Unlocking the lock and a subsequent successful lock on the same lock create a visibility relationship under the `Lock` contract.

~~~java
private final Lock lock = new ReentrantLock();
private int value;

void write(int next) {
    lock.lock();
    try {
        value = next;
    } finally {
        lock.unlock();
    }
}

int read() {
    lock.lock();
    try {
        return value;
    } finally {
        lock.unlock();
    }
}
~~~

Always place `unlock` in `finally` to avoid holding the lock if an exception occurs. Reader and writer must use the same lock instance.

### 3.6. `Thread.start()`

Every action occurring before calling `Thread.start()` happens-before every action in the new thread.

~~~java
int[] input = {10, 20};

Thread worker = new Thread(() -> {
    System.out.println(input[0]);
});

input[0] = 42;  // A
worker.start(); // B
~~~

A happens-before actions in `worker`. Therefore `worker` sees the data written before `start`.

If `main` continues modifying `input[0]` after `start` while `worker` reads it, the new modification is not protected by the initial `start` edge; additional synchronization is needed.

### 3.7. Thread Termination and `join()`

Actions of a thread happen-before another thread detects that the thread has terminated, for instance when `join()` returns successfully.

~~~java
int[] result = new int[1];

Thread worker = new Thread(() -> {
    result[0] = 99; // A
});

worker.start();
worker.join();      // B
System.out.println(result[0]); // C
~~~

A happens-before B and B precedes C in the program order of the `main` thread. Therefore A happens-before C.

`join()` both waits for the thread to finish and provides a visibility relationship. A polling loop on a plain field does not carry the same guarantee.

### 3.8. Interrupt and Interrupt Detection

Calling `interrupt()` synchronizes-with the action the target thread uses to detect the interrupted state.

Detection can occur via `Thread.interrupted()`, `isInterrupted()`, or an `InterruptedException` in an appropriate blocking API.

Interrupt is a cooperative signal to stop or cancel work. It does not automatically stop a thread, does not guarantee the thread has finished cleanup, and does not replace protocols protecting mutable data.

### 3.9. Class Initialization

Class/interface initialization is synchronized by the JVM. Actions in static initializers occur before another thread uses the class after initialization completes.

~~~java
final class Defaults {
    static final Map<String, String> VALUES = loadDefaults();

    private static Map<String, String> loadDefaults() {
        Map<String, String> values = new HashMap<>();
        values.put("mode", "safe");
        return Collections.unmodifiableMap(values);
    }
}
~~~

Threads using `Defaults.VALUES` after class initialization completes observe the initialization results. This is the basis of the initialization-on-demand holder idiom.

### 3.10. Default Initialization

Default values of fields (`0`, `false`, `null`) are set before other actions of the program. This does not mean every subsequent write is automatically published to all threads; publishing later changes still requires HB.

## 4. Concurrency APIs Also Create HB Relationships

Not every data-passing protocol needs to be written manually with `volatile` or monitors. APIs in `java.util.concurrent` have memory consistency effects described in their contracts.

### 4.1. `ExecutorService` and `Future`

Actions prior to submitting a task to an `ExecutorService` happen-before actions in that task. Actions in the task happen-before successfully retrieving the result via `Future.get()`.

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

int input = 21; // A
Future<Integer> future = pool.submit(() -> input * 2); // B
int result = future.get(); // C

pool.shutdown();
~~~

A happens-before actions in the task. Actions in the task happen-before C when `get()` completes retrieving the result. Thus the task's result is published to the caller.

If a variable is modified concurrently after submission, those modifications need a separate protocol.

### 4.2. `CountDownLatch`

Actions prior to `countDown()` happen-before actions after a corresponding `await()` returns successfully.

~~~java
CountDownLatch ready = new CountDownLatch(1);
int[] config = new int[1];

Thread producer = new Thread(() -> {
    config[0] = 8080; // A
    ready.countDown(); // B
});

producer.start();
ready.await();         // C
System.out.println(config[0]); // D
~~~

A HB B, B is published through the latch to C, and C HB D. The main thread sees the value 8080.

If the latch has a count greater than 1, each `countDown()` decrements the count. `await()` returns only when the count reaches 0; the protocol must ensure every producer finishes writing data before its corresponding `countDown()`.

### 4.3. `BlockingQueue`

Actions prior to placing an object into a `BlockingQueue` happen-before actions after another thread removes or accesses that object according to the queue's memory consistency guarantee.

~~~java
BlockingQueue<Message> queue = new ArrayBlockingQueue<>(10);

Thread producer = new Thread(() -> {
    Message message = new Message();
    message.setPayload("hello");
    queue.put(message);
});

Thread consumer = new Thread(() -> {
    try {
        Message message = queue.take();
        System.out.println(message.getPayload());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

producer.start();
consumer.start();
~~~

The producer finishes configuring `message` before `put()`. The consumer retrieves `message` with `take()` and then reads the payload. The queue acts as the handoff point and provides the necessary synchronization for the data placed into it.

After placing into the queue, if the producer continues mutating the same object while the consumer reads it, that constitutes a new shared mutable state protocol requiring separate synchronization. The queue does not lock the payload object forever.

### 4.4. `Semaphore`

A `release()` on a `Semaphore` has a memory consistency relationship with a subsequent successful `acquire()` on the same semaphore.

~~~java
Semaphore gate = new Semaphore(0);
int[] result = new int[1];

Thread producer = new Thread(() -> {
    result[0] = 7;
    gate.release();
});

producer.start();
gate.acquire();
System.out.println(result[0]);
~~~

`release()` releases a permit and synchronizes previously written data; `acquire()` obtains the permit. `Semaphore` is typically used to limit concurrent operations, yet it also has memory consistency effects.

Distinguish a successful `acquire()` from non-waiting permit inspection operations such as `availablePermits()`. Merely relying on an observed permit count without acquiring does not create the same handoff protocol.

### 4.5. `CyclicBarrier` and `Phaser`

Actions prior to a thread calling `await()` on a `CyclicBarrier` happen-before the barrier action, if any, and actions after the barrier action happen-before actions after `await()` returns in other threads.

`Phaser` provides similar synchronization guarantees per phase. They fit scenarios where multiple workers must complete one phase before moving together to the next.

### 4.6. `Exchanger`

With `Exchanger`, actions prior to one thread calling `exchange()` happen-before actions after the other thread receives the corresponding exchanged object.

This is a useful two-way handoff mechanism when two threads swap buffers or state by turns.

### 4.7. Concurrent Collections

Concurrent collections provide memory consistency guarantees for inserting and accessing elements according to their API contracts. For example, actions prior to placing an object into a concurrent collection happen-before actions accessing or removing that object in another thread.

However, a thread-safe collection does not automatically turn mutable objects stored inside it into thread-safe objects. If an object continues to be modified after publication, an additional protocol is needed for those mutations.

## 5. Happens-Before Reasoning Process

When analyzing a piece of code, follow these steps.

### Step 1: Identify Shared State

List fields, arrays, objects, and collections accessed by multiple threads. For each piece of state, note:

- Which thread writes?
- Which thread reads?
- Is there any read-modify-write?
- Must multiple fields preserve a joint invariant?
- Is the object mutated after publication?

### Step 2: Label Important Actions

Name key actions: W for write, R for read, S for start, U for unlock, L for lock, VW for volatile write, VR for volatile read.

Example:

~~~text
Producer:
  P1: payload = 42
  P2: ready = true (volatile write)

Consumer:
  C1: read ready (volatile read)
  C2: read payload
~~~

### Step 3: Add Program Order Edges

In producer: P1 -> P2.

In consumer: C1 -> C2.

### Step 4: Add Synchronizes-With Edges

If C1 reads the value published by P2 on the same volatile variable, add P2 -> C1.

If you cannot prove C1 reads that value, do not arbitrarily add this edge.

### Step 5: Apply Transitivity

From P1 -> P2 -> C1 -> C2, deduce P1 HB C2.

### Step 6: Check for Intervening Writes

If there is another write W2 to the same field and W1 HB W2 HB R, the read R can see W2 instead of W1. HB guarantees ordering and visibility per the relationship; it does not force a reader to always see a specific historical value when a newer write exists.

### Step 7: Check Every Conflicting Access Pair

For each field, if two threads access it and at least one access is a write, determine whether they are ordered by HB. If not, a data race may exist.

### Step 8: Evaluate Invariants and Atomicity

Even when every individual read/write has visibility, a multi-step operation can still be interleaved. For example, `balance -= amount` and `balance += amount` are not automatically atomic just because the field is `volatile`.

### Step 9: Choose the Simplest Protocol

Prefer:

- Safely published immutable objects.
- A queue or `Future` for data handoff.
- Latch/barrier for phased coordination.
- `volatile` for simple state.
- Locks for multi-field invariants or critical sections.
- Atomic/`VarHandle` for well-scoped atomic operations.

## 6. Detailed HB Graph Construction Examples

### 6.1. Handoff via a `volatile` Flag

~~~java
class Packet {
    int code;
    String text;
    volatile boolean ready;

    void produce() {
        code = 200;           // P1
        text = "OK";          // P2
        ready = true;         // P3
    }

    String consume() {
        if (!ready) {         // C1
            return "WAIT";
        }
        return code + ":" + text; // C2
    }
}
~~~

If C1 reads `true` from P3, we have:

| Edge | Reason |
|---|---|
| P1 -> P2 | Program order |
| P2 -> P3 | Program order |
| P3 -> C1 | Volatile synchronizes-with |
| C1 -> C2 | Program order |

Hence P1 HB C2 and P2 HB C2. The consumer sees both `code` and `text` written prior to that publication.

This example assumes the producer publishes one packet and does not overwrite the fields while the consumer reads. If reusing the same object for multiple packets, you must design a multi-state protocol or use a queue.

### 6.2. Handoff via Monitor

~~~java
class PacketBox {
    private final Object lock = new Object();
    private Packet packet;

    void put(Packet next) {
        synchronized (lock) {
            packet = next;
        }
    }

    Packet get() {
        synchronized (lock) {
            return packet;
        }
    }
}
~~~

Writing `packet` inside the critical section happens-before reading inside the critical section after acquiring the same lock. If the producer fully constructs `next` before calling `put`, construction actions also precede the unlock and are published through the lock.

### 6.3. Handoff via Queue

~~~java
BlockingQueue<Packet> queue = new LinkedBlockingQueue<>();

void producer() throws InterruptedException {
    Packet packet = new Packet();
    packet.setCode(200);
    packet.setText("OK");
    queue.put(packet);
}

Packet consumer() throws InterruptedException {
    return queue.take();
}
~~~

The queue transfers ownership by application convention: the producer finishes writing before `put`; the consumer reads after `take`. The producer should not continue modifying the payload concurrently after `put` unless an additional protocol exists.

### 6.4. Handoff via `Future`

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

Future<Report> future = executor.submit(() -> {
    Report report = buildReport();
    return report;
});

Report report = future.get();
~~~

Actions building the report inside the task happen-before the caller receives the result via `get()`. If `Report` is mutable and shared among multiple threads after receipt, subsequent mutations must be protected.

## 7. When Is a Write Seen?

### 7.1. Practical Reasoning Rule

For a plain field, the JMM's read rules examine all HB relationships between writes and reads. A write W cannot be bypassed to read an older write if W happens-before read R. However, if there is another write not ordered with respect to R, merely knowing W HB R is insufficient to conclude R is guaranteed to return W. To conclude a specific value, you must inspect all competing writes and prove that write is the final valid value R can observe under the JMM.

We can summarize:

~~~text
W: write value = 42
       |
       | happens-before
       v
R: read value
~~~

If W is the only write observable at R under the program's HB relationships, the reader sees 42. When there are writes unordered with R, analyze them separately; do not oversimplify the problem to just one HB path.

### 7.2. When a Write Intervenes

~~~text
W1: value = 42
       |
       v
W2: value = 99
       |
       v
R: read value
~~~

If W1 HB W2 and W2 HB R, read R can see 99. You should not say "HB forces the reader to see W1"; HB guarantees that actions are ordered, while the value read depends on the relevant writes and JMM rules.

### 7.3. Two Writes Without HB Ordering

If two threads write the same field without an HB relationship, the code has a data race. You cannot infer a stable order between the two values merely from timestamps or log order.

The fix is typically to use the same lock, an atomic update, or a clearly ordered publish/consume protocol.

### 7.4. Unsynchronized Reads Can Be Stale

~~~java
class Shared {
    int value;
}

Shared shared = new Shared();

// Thread A
shared.value = 42;

// Thread B
int seen = shared.value;
~~~

Without an HB edge connecting the write to the read, the reader may observe an old value. One run showing 42 does not prove the code is safe; one run showing 0 does not guarantee the bug will always reproduce.

## 8. Happens-Before and Data Races

### 8.1. Data Race

A data race exists when two actions access the same variable from different threads, at least one action is a write, and the two actions are not ordered by happens-before.

Example:

~~~java
class UnsafeCounter {
    int count;

    void increment() {
        count++;
    }

    int get() {
        return count;
    }
}
~~~

If multiple threads call these methods without synchronization, there is a race on `count`.

### 8.2. Data-Race-Free Sequential Consistency

A properly synchronized program with no data races can be reasoned about as a valid sequential execution order preserving each thread's program order. This is the data-race-free guarantee commonly called DRF-SC.

This does not mean every synchronized program yields the desired business outcome. It only enables consistent execution-order reasoning; the algorithm can still have logic bugs, deadlocks, or starvation.

### 8.3. Happens-Before Does Not Automatically Protect Multi-Step Operations

Suppose one thread reads `balance`, computes a new balance, and writes it back. Another thread does the same. Even though individual reads/writes may see each other, without an appropriate critical section or atomic update, updates can still be lost.

Visibility and ordering do not replace atomicity.

### 8.4. Not Every Access Needs `volatile` If a Consistent Lock Is Used

If every access to a field resides inside critical sections protected by the same monitor, the lock already provides mutual exclusion and visibility. There is no need to also mark that field `volatile` just to force reads from RAM.

Conversely, if one access bypasses the lock, the protocol is broken. Every access path must be checked, not just writers.

## 9. Common Cases of Faulty Reasoning

### 9.1. `sleep` Does Not Create an HB Edge

~~~java
// Thread A
payload = 42;

// Thread B
Thread.sleep(100);
System.out.println(payload);
~~~

`sleep` only affects scheduling. It does not create synchronizes-with with thread A.

### 9.2. `yield` Does Not Create an HB Edge

`Thread.yield()` is only a scheduler hint. Do not use it to publish data or wait for another thread to complete.

### 9.3. Logging Is Not a Memory Protocol

Logging can use internal locks or queues, shifting timing. If adding logs makes a bug disappear, that does not prove the code has proper HB.

### 9.4. Timestamps Do Not Replace Synchronizes-With

A log in thread A appearing before a log in thread B does not create an HB relationship. You must find the actual synchronization point in code or APIs.

### 9.5. Different `volatile` Variables Do Not Synchronize With Each Other

Writing volatile `a` and reading volatile `b` does not create a volatile write/read edge on the same variable. To pass data, both sides must coordinate through the same handoff point.

### 9.6. Atomic Reference Write Does Not Mean Safe Publication

A non-torn reference write does not guarantee the object's fields have been published. Use a `volatile` reference, monitor, thread start, or a defined handoff mechanism to publish objects safely.

### 9.7. Reader Acquires the Wrong Lock

Writer locks `this`; reader locks a different object. Two different monitors do not create an unlock/lock relationship. Use a shared private lock across all related accesses.

### 9.8. Using `volatile` for Check-Then-Act

~~~java
if (!initialized) {
    initialized = true;
    initializeResource();
}
~~~

Even if `initialized` is `volatile`, two threads can both see `false` and both enter initialization. If initialization must happen only once, you need `synchronized`, proper CAS, or a dedicated initialization mechanism.

### 9.9. Mutable Object After Being Placed in a Queue

A queue publishes actions before `put`. If the producer modifies the object after `put` while the consumer is reading, that is a new mutable-state access. Safe handoff does not mean the object is locked forever.

### 9.10. `final` Fields Have Their Own Semantics but Do Not Solve All Mutations

`final` fields carry special guarantees when the constructor finishes properly and `this` does not escape. Other mutable fields in the object still require appropriate publication and synchronization.

## 10. Safe Publication and Passing Objects

### 10.1. Publish After Initialization Completes

~~~java
final class Config {
    final String host;
    final int port;

    Config(String host, int port) {
        this.host = host;
        this.port = port;
    }
}
~~~

Create the object first, then publish the reference through a `volatile` field:

~~~java
class ConfigHolder {
    private volatile Config current;

    void reload() {
        Config next = new Config("api.example", 8443);
        current = next;
    }

    Config get() {
        return current;
    }
}
~~~

Volatile write/read creates HB for publication. `final` fields also carry their own initialization semantics. Combining immutable objects with safe publication simplifies reasoning.

### 10.2. Do Not Let `this` Escape

Do not register listeners, submit tasks using `this`, call callbacks that might publish `this`, or assign `this` to a static field before the constructor finishes.

~~~java
class Dangerous {
    final int limit;

    Dangerous(Registry registry) {
        registry.register(this); // this escape
        limit = 100;
    }
}
~~~

The registry can make the object available to another thread before the constructor completes. Finish initialization first, then register the object.

### 10.3. Immutable Snapshots

If a configuration has multiple related fields, create an immutable snapshot and swap a single `volatile` reference:

~~~java
record Settings(String host, int port, boolean tls) {}

class SettingsStore {
    private volatile Settings current =
            new Settings("localhost", 8080, false);

    Settings get() {
        return current;
    }

    void update(Settings next) {
        current = next;
    }
}
~~~

The reader grabs one snapshot reference. The record's fields are `final`, and the `volatile` reference publishes the new snapshot. Each reader uses the snapshot it retrieved; updates replace it with another object. Record syntax requires Java 16 or later.

## 11. Handoff and Ownership Between Producer and Consumer

### 11.1. A Handoff Should Have a Clear Transfer Point

Producer-consumer code is easy to reason about when there is a single point marking data as ready:

- `volatile` flag: producer publishes, consumer observes.
- Monitor/lock: producer unlocks, consumer locks.
- `BlockingQueue`: producer puts, consumer takes.
- `Future`: task completes, caller gets.
- `CountDownLatch`: producer counts down, consumer awaits.

Avoid unnecessary multiple flags or multiple locks for the same protocol.

### 11.2. Transferring Ownership by Convention

A safe design pattern is for the producer to stop mutating the object after handoff, making the consumer the sole thread processing that object. When ownership is clear, concurrent accesses and lock needs are reduced.

If the object must be returned to the producer for reuse, establish a separate synchronized reverse handoff.

### 11.3. Buffer Reuse Needs a Two-Way Protocol

For example, a buffer is written by a producer and then read by a consumer. The producer must not overwrite the buffer before the consumer finishes. Two queues can be used: one holding empty buffers and one holding full buffers.

~~~text
Producer:
  take empty buffer
  fill buffer
  put into full queue

Consumer:
  take full buffer
  process buffer
  put back into empty queue
~~~

Each put/take is a handoff point. There is not only the producer -> consumer edge; there is also the consumer -> producer edge when the buffer is returned.

### 11.4. Avoid Holding Locks When Calling External Code If Unnecessary

If a critical section invokes callbacks, I/O, or uncontrolled code, the lock can be held for a long time and cause deadlocks or contention. Copy a snapshot under the lock, then process outside if semantics permit.

## 12. Hands-On: Constructing HB Graphs

### 12.1. Exercise 1 — `volatile` Flag

Given code:

~~~java
int data = 0;
volatile boolean ready = false;

// Producer
data = 7;
ready = true;

// Consumer
if (ready) {
    print(data);
}
~~~

Answer:

1. Which program order edge exists in the producer?
2. Which program order edge exists in the consumer?
3. What is the condition for synchronizes-with?
4. When the consumer reads `true` from the corresponding write, is `data` published?
5. If the producer writes `data = 8` after setting `ready`, is the consumer guaranteed to see `8`?

Answer: the producer has `data = 7` HB `ready = true`; if the consumer's volatile read sees the `true` published, the volatile write synchronizes-with the read; read `ready` HB read `data`. Therefore `data = 7` is published. A write `data = 8` occurring after the volatile write is not prior to that publication point, so it is not guaranteed by this edge.

### 12.2. Exercise 2 — Two Different Monitors

~~~java
Object lockA = new Object();
Object lockB = new Object();
int value;

// Writer
synchronized (lockA) {
    value = 10;
}

// Reader
synchronized (lockB) {
    System.out.println(value);
}
~~~

The writer unlocks `lockA`; the reader locks `lockB`. There is no unlock/lock edge because the monitors differ. `value` has a data race.

Fix by using the same lock object for both reads and writes.

### 12.3. Exercise 3 — `start` and `join`

~~~java
int[] result = new int[1];

Thread t = new Thread(() -> result[0] = 123);
t.start();
t.join();
System.out.println(result[0]);
~~~

Writing to `result` happens in thread `t`. The thread terminates; `main` detects termination via `join`. The write happens-before operations after `join`, so `main` sees `123`.

### 12.4. Exercise 4 — `CountDownLatch`

~~~java
int[] values = new int[2];
CountDownLatch done = new CountDownLatch(2);

// Worker 1
values[0] = 10;
done.countDown();

// Worker 2
values[1] = 20;
done.countDown();

// Main
done.await();
consume(values);
~~~

Each worker writes its own element before `countDown`. `main` proceeds only after the count reaches 0. Actions prior to the corresponding `countDown` calls are published to `main` after `await`. `main` can read both elements.

### 12.5. Exercise 5 — Intervening Write

~~~java
int value = 0;
volatile boolean ready = false;

// Thread A
value = 1;
ready = true;

// Thread B
if (ready) {
    value = 2;
}

// Thread C
if (ready) {
    print(value);
}
~~~

Assume `ready` is `volatile`. Thread C seeing `true` from Thread A establishes HB from writes before A's volatile write to actions after C's volatile read. However, Thread B can write `value = 2` on another path. To determine which value C sees, you need to know the HB relationship of B's write and how B was triggered. You cannot simply say "ready is true so value is always 1".

### 12.6. Exercise 6 — `Future`

~~~java
int[] state = new int[1];

Future<?> future = executor.submit(() -> {
    state[0] = 55;
});

future.get();
System.out.println(state[0]);
~~~

The task writes `state` before completing. `Future.get()` returns after the task finishes and establishes a memory consistency effect, so `main` sees `55`.

## 13. Diagnosing Data-Passing Issues at Runtime

### 13.1. Start with the Code Path

When a thread reads a stale value or sees an incompletely initialized object:

1. Identify shared variables and objects.
2. Find all writers and readers.
3. Identify publish/handoff points.
4. Construct program order within each thread.
5. Find matching synchronizes-with edges.
6. Trace transitive chains to the read.
7. Look for other writes that might intervene.
8. Check whether every conflicting access is ordered by HB.

This is code-level and JMM-level analysis. A runtime tool cannot replace this reasoning step.

### 13.2. Thread Dumps

Capture a thread dump:

~~~bash
jcmd PID Thread.print
~~~

Thread dumps help detect threads `BLOCKED` on monitors, deadlocks, and threads waiting on conditions, queues, or Futures. They show thread states and stacks at capture time.

Thread dumps do not enumerate all happens-before relationships and do not prove a field has proper visibility.

### 13.3. JFR

You can capture a short recording:

~~~bash
jcmd PID JFR.start name=handoff settings=profile duration=60s filename=handoff.jfr
jfr summary handoff.jfr
~~~

JFR helps inspect monitor contention, thread parking, scheduling, and execution samples depending on JDK/configuration. It is useful for spotting synchronization overhead or blocked threads.

JFR is not a general data race detector. Having no contention events does not mean the HB protocol is correct.

### 13.4. Stress Testing and `jcstress`

A memory ordering bug can be very hard to reproduce. Stress tests raise the probability of triggering a race, yet failing to reproduce the bug does not prove the code is safe.

`jcstress` is designed to explore execution outcomes of small concurrency litmus tests. Use it to verify assumptions about `volatile`, `final` fields, CAS, publication, and memory ordering across multiple runtimes/architectures.

### 13.5. Logging Can Alter Timing

When adding logs, breakpoints, or `sleep`, a race may disappear because the execution schedule shifts. Never treat a bug failing to reproduce after adding logs as proof of a fix. Inspect the synchronization protocol in code.

## 14. Process for Reviewing a Data-Passing Protocol

Use the following checklist when reviewing code:

1. Which state is shared across threads?
2. Who is the producer and who is the consumer?
3. What exact action is the publish/handoff point?
4. What exact action is the data-receiving point?
5. Which synchronizes-with edge connects those two points?
6. Do data-producing operations precede publication in program order?
7. Do data-reading operations follow acquire/receive in program order?
8. Can write HB read be deduced by transitivity?
9. Are there other writes to the same field between the write and the read?
10. Does the object remain mutable after handoff?
11. Are there multi-field invariants needing protection by the same lock or snapshot?
12. Do all access paths adhere to the same protocol?
13. Can timeouts, cancellation, or interruption bypass the handoff point?
14. Are there stress tests or `jcstress` tests for critical assumptions?

If you cannot draw an HB path from producer to consumer, treat the protocol as missing a synchronization edge.

## 15. Pitfalls to Avoid

1. **Assuming that if a thread runs earlier by wall clock, another thread automatically sees the data.** Real time does not create HB.
2. **Assuming one thread's program order extends across to another thread.** Synchronizes-with or an API memory consistency effect is needed.
3. **Assuming all `volatile` variables synchronize with one another.** A volatile write/read edge applies to the same variable.
4. **Assuming any lock can receive data from any unlock.** You must use the same monitor or the same lock per contract.
5. **Assuming `sleep()` or `yield()` creates visibility.** They only affect scheduling.
6. **Assuming a log appearing earlier proves write happens-before read.** Timestamps and log order are not JMM edges.
7. **Assuming HB always forces a reader to see a specific write.** Another write may sit between the write and read under HB.
8. **Assuming `volatile` solves lost updates.** `volatile` does not make read-modify-write atomic.
9. **Assuming an object placed into a queue can be mutated arbitrarily.** Mutations after handoff need their own protocol.
10. **Assuming a concurrent collection protects every field of stored objects.** It only guarantees collection operations and handoff per the API.
11. **Assuming `join()` only waits for time.** It also provides a memory consistency guarantee upon detecting thread termination.
12. **Assuming interrupt means the thread has already stopped.** Interrupt is a cooperative signal; wait for completion if final results are needed.
13. **Assuming `final` fields replace all safe publication.** Final semantics have a specific scope and require the constructor not to escape.
14. **Assuming a single run without stale reads proves there is no data race.** Races can be rare and depend on runtime/CPU.
15. **Assuming thread dumps or JFR prove there are no HB bugs.** They help observe state and contention, not replace JMM analysis.
16. **Assuming all concurrency APIs have identical memory effects.** You must read the contract of the exact API and exact operation.

## Conclusion

Happens-before is the tool used to prove that data is passed safely between threads. Start with program order within each thread, add synchronizes-with edges produced by `volatile`, monitors, thread lifecycle, or concurrency APIs, and then apply transitivity to connect writes to reads. Without an HB path, you cannot rely on timestamps, `sleep`, or a passing run to claim visibility.

When analyzing the value read, also inspect intervening writes on the same variable. HB establishes ordering and publication capability; it does not make an older value always win over newer writes. At the same time, HB does not automatically make a read-modify-write sequence atomic.

In application design, prefer clear handoff protocols: a `volatile` flag for simple state, the same lock for critical sections, `BlockingQueue` for producer-consumer, `Future` for task results, and latches/barriers for phased coordination. Sketch the HB graph in code reviews, check whether objects remain mutable after handoff, and use `jcstress`, JFR, and thread dumps appropriately according to each tool's role.
