# Transitivity of happens-before

## 1. Why Is Transitivity Important?

In a multi-threaded Java program, one thread writing data before another thread reads it **in the chronological order we observe** is not enough to guarantee that the reading thread sees the new value. The compiler, JIT, and CPU may optimize or reorder certain operations while preserving valid single-threaded behavior. The Java Memory Model (JMM) defines ordering and visibility relationships between threads so that concurrent programs have clear semantics.

The central concept is **`happens-before` (hb)**. If action `A` happens-before action `B`, then according to the Java Memory Model, the effects of `A` are ordered before `B`. This allows reasoning about data visibility and avoiding data races when conflicting accesses are properly ordered.

The key point of this lesson is **transitivity**:

```text
Nếu A happens-before B
và B happens-before C
thì A happens-before C.
```

Thanks to this property, a synchronization chain across multiple threads can propagate data visibility guarantees from the first thread to the last thread. Not every pair of threads needs to directly lock the same monitor or read the same volatile variable; it only requires a chain of `happens-before` relationships connecting the actions.

This lesson belongs to the **Memory Model** chapter of the `JAVA_VERSION_JAVA5` module. The JMM principles introduced in Java 5 remain the foundation of modern Java, including the concurrency APIs used today.

After this lesson, you will be able to:

1. Distinguish `program order`, `synchronizes-with`, and `happens-before`.
2. Explain why the `happens-before` relationship is transitive.
3. Chain multiple synchronization edges to prove that data is safely published.
4. Identify operations that **do not automatically create** a `happens-before` relationship, such as `sleep` or `yield`.
5. Understand data races, safe publication, and the limits of `volatile`.
6. Apply the memory guarantees of APIs such as `ExecutorService`, `Future`, `CountDownLatch`, and `BlockingQueue`.

## 2. Three Concepts That Must Be Distinguished

### 2.1. Program order: Order Within a Single Thread

Within the same thread, actions are ordered according to the execution rules of the program. The JMM calls this relationship **program order**. If one action precedes another action in program order, the earlier action happens-before the later action.

Example:

```java
int payload = 42;       // A
int copy = payload;     // B
System.out.println(copy); // C
```

Within the same thread, `A hb B` and `B hb C`, so `A hb C`. The compiler can optimize internal execution, but must not alter observable single-threaded behavior under the language rules.

Program order **does not automatically connect different threads**. If Thread A writes a field and Thread B reads that field, simply having A run before B by system clock time does not create a program order between the two threads.

### 2.2. Synchronizes-with: Synchronization Edges Between Threads

The JMM defines certain synchronization actions that create a **synchronizes-with** (sw) relationship. These edges connect actions in different threads or thread lifecycle milestones.

Some important cases:

| Synchronization action | Created relationship |
| --- | --- |
| Unlocking a monitor with `unlock` | Synchronizes with the subsequent lock on the **same monitor** |
| Writing a `volatile` variable | Synchronizes with subsequent reads of the **same volatile variable** in synchronization order |
| Calling `Thread.start()` | Synchronizes with the first action in the newly started thread |
| Thread termination | The final action of the thread synchronizes with an action in another thread that detects termination, such as `join()` returning successfully |
| Calling `Thread.interrupt()` | Synchronizes with the point where another thread detects that the thread was interrupted |
| Default initialization of an object's fields | Default initialization synchronizes with the first action of every thread |

Two points to note:

- Unlocking monitor `M` does not synchronize with locking a different monitor `N`. Both operations must refer to the **same monitor**.
- Writing `volatile a` does not directly synchronize with reading `volatile b` if `a` and `b` are two different variables. To propagate guarantees across multiple variables, there must be a valid chain of program order and synchronizes-with.

### 2.3. Happens-before: Relationship Formed by Transitivity

`happens-before` includes program order and synchronizes-with relationships, along with their **transitive closure**. Therefore, if:

- `A hb B`,
- `B hb C`,

then `A hb C`.

`synchronizes-with` is a source that creates `happens-before` edges, while `happens-before` is the broader relationship that can link multiple edges across different threads and actions.

Diagram:

```mermaid
flowchart LR
    A["A: ghi payload"] -->|"program order"| B["B: volatile write"]
    B -->|"synchronizes-with"| C["C: volatile read"]
    C -->|"program order"| D["D: đọc payload"]
    A -. "happens-before theo tính bắc cầu" .-> D
```

The diagram illustrates a chain that can be used for safe reasoning: write data before the volatile write; another thread reads the volatile flag; only after that read does it read the data. The transitive edge links the payload write to the payload read.

## 3. Formal Rule: happens-before Is a Partial Order

`happens-before` is **transitive**, but it is not a total order across all actions in all threads.

This means:

- If there is an `hb` path connecting `A` to `B`, the JMM knows `A` precedes `B`.
- If there is no such path, you cannot infer which action precedes the other merely from source code order or execution timing.
- Two independent actions in two threads may not be ordered by `hb`.

Example:

```java
class Shared {
    int left;
    int right;
}

Shared shared = new Shared();

// Thread A
shared.left = 10;

// Thread B
shared.right = 20;
```

If two operations have no synchronization relationship or shared program order, they do not automatically create a `happens-before` edge between them. Simply having both threads started does not make the write in A automatically precede the write in B.

### 3.1. Not Equivalent to Wall-Clock Time

The name `happens-before` can easily lead learners to think that as long as an event occurs earlier in real time, it must be visible in another thread. This is a misunderstanding.

The JMM defines a **semantic** relationship to determine memory ordering. A log entry with a smaller timestamp, a thread created earlier, or a thread that happens to run earlier on the CPU does not automatically create an `hb` edge.

### 3.2. Does Not Force Every Operation to Execute Sequentially on the CPU

When a program has a `happens-before` relationship, the JMM places constraints on observable behavior. It does not require the JVM to turn the entire program into a physically sequential execution trace. The JVM and CPU can still optimize as long as observed results do not violate the memory model.

Therefore, when reading concurrent code, prove the **memory relationships**, rather than inferring from a test run that looks correct.

## 4. Basic Example: volatile Safely Publishes Data

Consider an object containing a regular data field and a `volatile` flag:

```java
final class Message {
    int payload;
    volatile boolean ready;
}
```

The producer writes the payload first, then publishes the flag:

```java
message.payload = 42;
message.ready = true;
```

The consumer waits for the flag and then reads the data:

```java
while (!message.ready) {
    Thread.onSpinWait();
}

System.out.println(message.payload); // 42
```

JMM reasoning:

1. In the producer, `message.payload = 42` precedes `message.ready = true` in program order.
2. The volatile write `ready = true` synchronizes-with the subsequent volatile read of `ready` that the consumer observes.
3. In the consumer, the successful volatile read precedes the read of `message.payload` in program order.
4. By transitivity, the payload write happens-before the payload read.

Therefore, if no other write to `payload` intervenes, the consumer reads the published value `42`.

**Key point:** `payload` does not need to be declared `volatile` in this pattern because the volatile flag creates the synchronization edge, and program order connects the operations before and after the flag. However, all other writes/reads to `payload` must also follow a compatible protocol; a single flag cannot legitimize other unsynchronized access paths.

### 4.1. `Thread.onSpinWait()` Does Not Create Memory Guarantees

`Thread.onSpinWait()` is a hint to the runtime/processor inside a busy-wait loop in modern Java. It is **not** a volatile operation, a monitor lock, or a memory barrier that replaces synchronization.

In the example, the guarantee comes from `ready` being volatile. You can remove `onSpinWait()` and still preserve the memory relationship; the loop is simply less optimal in terms of CPU hints.

### 4.2. What If volatile Is Removed?

If `ready` is a regular boolean field and the two threads access it without other synchronization:

```java
final class BrokenMessage {
    int payload;
    boolean ready;
}

// Producer
broken.payload = 42;
broken.ready = true;

// Consumer
while (!broken.ready) {
    // Có data race trên ready.
}
System.out.println(broken.payload);
```

There is no `synchronizes-with` edge between the two threads. The consumer is not guaranteed to see updates to `ready` or `payload`. The compiler/JIT may optimize repeated reads; the wait loop might never terminate as the author intended.

You must not rely on “my machine always prints 42” to conclude the code is safe. One observed run does not prove that every valid execution produces the same result.

## 5. Transitivity Across Three Threads

Transitivity becomes clearer when data passes through an intermediate thread. The example below uses two volatile flags to link three threads:

```java
final class RelayState {
    int payload;
    volatile boolean firstReady;
    volatile boolean secondReady;
}

RelayState state = new RelayState();

Thread producer = new Thread(() -> {
    state.payload = 42;
    state.firstReady = true;
});

Thread relay = new Thread(() -> {
    while (!state.firstReady) {
        Thread.onSpinWait();
    }
    state.secondReady = true;
});

Thread consumer = new Thread(() -> {
    while (!state.secondReady) {
        Thread.onSpinWait();
    }
    System.out.println(state.payload);
});

producer.start();
relay.start();
consumer.start();

consumer.join();
relay.join();
producer.join();
```

Assuming the threads complete normally, the consumer prints `42`. The relationship chain:

| Step | Action | Relationship |
| --- | --- | --- |
| 1 | Producer writes `payload = 42` | `P1` |
| 2 | Producer writes `firstReady = true` | `P1 hb P2` by program order |
| 3 | Relay reads `firstReady` and sees `true` | `P2 sw R1` |
| 4 | Relay writes `secondReady = true` | `R1 hb R2` by program order |
| 5 | Consumer reads `secondReady` and sees `true` | `R2 sw C1` |
| 6 | Consumer reads `payload` | `C1 hb C2` by program order |

Combining them:

```text
P1 hb P2
P2 sw R1  => P2 hb R1
R1 hb R2
R2 sw C1  => R2 hb C1
C1 hb C2

Suy ra: P1 hb C2.
```

The producer does not lock the same monitor as the consumer, and the consumer does not directly read `firstReady`. However, the relay forms a bridge by reading the first flag and then writing the second flag. **Transitivity connects the entire chain into a data visibility guarantee.**

The example uses a busy-wait loop to make the relationships clear; in real applications, consider `CountDownLatch`, `BlockingQueue`, `Future`, or appropriate waiting mechanisms so you do not burn CPU.

## 6. Transitivity Through Monitor Locks

`synchronized` creates synchronization relationships through monitors. Unlocking a monitor synchronizes-with subsequent lock operations on the same monitor.

Example:

```java
final class SharedConfig {
    int port;
    boolean configured;
    final Object lockA = new Object();
    final Object lockB = new Object();
}
```

Thread A writes the configuration and unlocks `lockA`:

```java
synchronized (config.lockA) {
    config.port = 8080;
    config.configured = true;
}
```

Thread B locks `lockA`, reads the configuration, and then publishes a volatile flag:

```java
synchronized (config.lockA) {
    if (config.configured) {
        configReady = true; // Giả sử configReady là volatile.
    }
}
```

Thread C waits for `configReady` and then reads `config.port`:

```java
while (!configReady) {
    Thread.onSpinWait();
}
System.out.println(config.port);
```

Chain:

1. The writes to `port` and `configured` precede the unlock of `lockA` in program order.
2. Unlocking `lockA` synchronizes-with B's subsequent lock of `lockA`.
3. B reads the data after locking, then writes `configReady` before exiting the block in program order.
4. The volatile write to `configReady` synchronizes-with C's corresponding volatile read.
5. C reads `port` after the successful volatile read.

Therefore, A's write to `port` happens-before C's read of `port`. The `configReady` flag here must be volatile and published after B reads the configuration.

**Do not replace B's `lockA` with another monitor `lockB` and still claim there is an unlock/lock edge.** The monitor relationship requires the exact same monitor; if monitors differ, another synchronization edge is needed to connect the chain.

## 7. Important happens-before Edges in Java

This table lists foundational mechanisms commonly used for reasoning. Exact method names and detailed contracts are defined in the JLS/API.

| Mechanism | Synchronization edge or memory consistency guarantee | Scope |
| --- | --- | --- |
| Program order | Earlier action in the same thread hb later action | Single thread |
| Monitor | Monitor unlock sw subsequent lock on the same monitor | Threads sharing the same monitor |
| Volatile | Volatile write sw subsequent volatile read of the same variable | Threads sharing the same volatile variable |
| Thread start | Actions before calling `start()` hb first action in new thread | Creating thread and new thread |
| Thread join | Actions of terminated thread hb actions after another thread detects termination, such as `join()` returning | Terminated thread and joining thread |
| Interrupt | `interrupt()` call sw point where another thread detects interrupted status | Involved threads |
| Executor | Actions before submitting task hb when task starts running | Producer and worker |
| Future | Actions in computation hb actions after `Future.get()` returns successfully | Worker and result-receiving thread |
| CountDownLatch | Actions before `countDown()` hb actions after `await()` returns successfully | Signaling thread and waiting thread |
| BlockingQueue | Actions before placing element in queue hb operation accessing/removing that element in another thread | Producer and consumer |

The rows related to concurrency APIs are **memory consistency effects** published by the API documentation. They allow reasoning about data visibility without manually building every edge from monitors or volatile.

### 7.1. Thread.start(): Publishing Data to a New Thread

```java
final class TaskInput {
    int value;
}

TaskInput input = new TaskInput();
input.value = 7;

Thread worker = new Thread(() -> {
    System.out.println(input.value); // 7
});

worker.start();
```

Actions in the creating thread before calling `start()` happen-before the first action of the new thread. Thus, data written before `start()` is safely published to the new thread, provided there is no other competing write path.

Creating a thread does not synchronize updates that occur **after** the `start()` call. If main continues modifying `input.value` while the worker reads it, an additional synchronization mechanism is required.

### 7.2. Thread.join(): Receiving Results After a Thread Terminates

```java
final class Result {
    int value;
}

Result result = new Result();

Thread worker = new Thread(() -> {
    result.value = 99;
});

worker.start();
worker.join();

System.out.println(result.value); // 99
```

When `join()` returns after the worker terminates, the worker's actions happen-before subsequent actions in the thread calling `join()`. This is a simple way to receive data produced by a finished thread.

If `join(timeout)` returns due to timeout while the thread is still running, no thread-termination edge can be inferred. You must check the termination status or use a result mechanism with an explicit contract.

### 7.3. ExecutorService and Future

Executor APIs also define memory consistency effects:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class Input {
    int value;
}

Input input = new Input();
input.value = 123;

ExecutorService executor = Executors.newSingleThreadExecutor();
try {
    Future<Integer> future = executor.submit(() -> input.value * 2);

    int result = future.get();
    System.out.println(result); // 246
} finally {
    executor.shutdown();
}
```

Two useful edges:

1. Actions in a thread before submitting a `Runnable`/`Callable` happen-before task execution begins.
2. Actions in the computation represented by a `Future` happen-before actions after `Future.get()` returns successfully in another thread.

Thanks to this, `input.value` written before `submit` is visible to the worker, and the task result is received by the thread calling `get()` after the computation completes. You do not need to mark `input.value` as volatile just to pass data that is immutable after submission in this pattern.

If main still modifies `input.value` after submitting, or multiple tasks modify the data together, the edges above do not automatically resolve that new race.

### 7.4. CountDownLatch

`CountDownLatch` provides an explicit synchronization point:

```java
import java.util.concurrent.CountDownLatch;

final class SharedData {
    int value;
}

SharedData data = new SharedData();
CountDownLatch ready = new CountDownLatch(1);

Thread producer = new Thread(() -> {
    data.value = 55;
    ready.countDown();
});

Thread consumer = new Thread(() -> {
    try {
        ready.await();
        System.out.println(data.value); // 55
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

producer.start();
consumer.start();
```

Writing `data.value` before `countDown()` happens-before actions after `await()` returns successfully. If the consumer is interrupted before the latch opens, it is not allowed to continue reading data as if it had received the signal; the example restores the interrupt status and exits the handling branch.

## 8. Which Data Is Guaranteed to Be Visible?

If a write `W` happens-before a read `R` on the same variable and there is no other intervening write according to JMM rules, the read must obey that order. Saying “happens-before guarantees visibility” must be understood together with rules about valid executions and other writes.

Simple example with only a single write:

```java
class Box {
    int number;
}

Box box = new Box();

// Thread A
box.number = 10;
ready = true; // volatile

// Thread B
if (ready) {  // đọc volatile và thấy true
    System.out.println(box.number); // 10
}
```

Here the write `number = 10` happens-before the read of `number`. If there are multiple writers, the ordering of each write must also be determined; one should not infer that every read always gets “the latest value by the wall clock”.

### 8.1. Happens-before Does Not Make Operations Atomic

Example:

```java
volatile int count;

// Hai thread cùng thực hiện:
count++;
```

`count++` is a sequence of read, add, and write, not a single atomic operation. `volatile` provides visibility/ordering for volatile reads/writes, but does not turn read-modify-write operations into atomic ones. Two threads can read the same value and overwrite each other's results.

Use `AtomicInteger.incrementAndGet()` or an appropriate lock if atomic updates are needed:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger count = new AtomicInteger();
count.incrementAndGet();
```

An atomic API has its own atomicity contract and memory effects; choose the right operation for the requirement. Do not replace a compound update with volatile and assume transitivity will automatically prevent lost updates.

## 9. Data Races and How happens-before Eliminates Them

Two actions are considered **conflicting** if they access the same variable and at least one action is a write. If two conflicting actions are not ordered by `happens-before`, the program has a data race under the JMM.

Example:

```java
class Counter {
    int value;
}

// Thread A
counter.value++;

// Thread B
counter.value++;
```

Both operations read/write `value` without synchronization. They can interleave, causing lost updates. This is a data race and the increment is not atomic.

One way to protect it:

```java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Calls to `increment()` and `get()` use the same monitor of the `SafeCounter` object. Unlocking after entering synchronized sw the next lock on the same monitor, creating the necessary ordering between operations. The increment executes inside the critical section, so two threads do not update it concurrently in a way that loses data.

Another way is to use `AtomicInteger` if the semantics fit:

```java
final class AtomicCounter {
    private final java.util.concurrent.atomic.AtomicInteger value =
            new java.util.concurrent.atomic.AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

The key point is to **identify conflicting access pairs** and prove they have appropriate synchronization/atomic relationships, not merely look for a few lines containing `volatile`.

## 10. Operations That Do Not Automatically Create happens-before

Some APIs are often mistaken for memory synchronization simply because they alter execution scheduling:

| Operation | Automatically creates `happens-before` edge? | Explanation |
| --- | --- | --- |
| `Thread.sleep(...)` | No | Pauses the thread, does not publish data |
| `Thread.yield()` | No | Hints the scheduler, not memory synchronization |
| `Thread.onSpinWait()` | No | Hints a busy-wait loop, does not replace volatile/lock |
| Creating a normal object | Does not connect threads sharing the object | Object initialization and publication are two separate concerns |
| Printing logs to console | Not a general synchronization mechanism for application data | Do not rely on logger side effects to publish state |
| Calling a normal method | Does not create an edge between threads | Only program order within the same thread |
| Waiting for a fixed duration | No | Elapsed time does not create memory relationships |

Incorrect example:

```java
// Thread A
shared.value = 10;

// Thread B
Thread.sleep(100);
System.out.println(shared.value);
```

`sleep(100)` does not guarantee Thread A has run, nor does it create a `happens-before` edge from A to B. Even if A completes within 100 ms on a specific machine, that is still not a memory contract.

Replace it with volatile, monitor, latch, queue, future, or a synchronization API with an explicit contract.

## 11. Safe Publication: Using happens-before Chains to Publish Objects

**Safe publication** is the way to make an object created in one thread visible with its properly initialized state in another thread through a mechanism with memory guarantees.

Some commonly used safe publication techniques:

- Assigning the reference to a `volatile` field and having the reader read that volatile field.
- Writing the reference inside a `synchronized` region and having the reader read under the same monitor.
- Publishing via `final static` or class initialization mechanisms according to Java rules.
- Passing the object through a `BlockingQueue` or concurrent collection per memory consistency effects.
- Creating the object before `Thread.start()` and having the new thread read after starting.
- Passing data via `ExecutorService`/`Future` under the submission and completion contracts.

Example of publishing a reference via volatile:

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigHolder {
    private volatile Config current;

    void publish(Config config) {
        current = config;
    }

    Config read() {
        return current;
    }
}
```

When the producer thread assigns `current` and the consumer thread reads the same volatile field, the volatile write/read creates a `happens-before` edge. Object initialization actions before the reference write are also connected to actions after the reference read via transitivity.

This assumes the object is properly constructed and is not subsequently modified without synchronization after publication. A volatile reference **does not make the entire object graph thread-safe for later mutations**.

### 11.1. Final Fields Have Special Rules

`final` fields have special JMM initialization guarantees if the object is properly constructed and `this` does not escape before the constructor completes. This helps other threads observe final values assigned in the constructor even in some publication situations without ordinary synchronization.

However:

- Final-field guarantees do not replace all safe publication requirements for mutable fields.
- Do not let `this` escape in the constructor, such as registering listeners or starting threads using the object itself before initialization finishes.
- If the object contains mutable structures, modifications after the constructor still require proper synchronization.

Do not lump final-field semantics into a simplistic rule like “final means everything is thread-safe”. This is a separate part of the JMM, and you should read the JLS when designing immutable classes or publishing objects.

## 12. Transitivity Through High-Level Concurrent APIs

Applications do not always need to hand-write volatile flags or synchronized blocks. Standard concurrent APIs publish memory consistency effects for programmers to use as edges in `happens-before` chains.

### 12.1. BlockingQueue: Producer Passes Data to Consumer

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

final class WorkItem {
    int id;
    String description;
}

BlockingQueue<WorkItem> queue = new LinkedBlockingQueue<>();

// Producer
WorkItem item = new WorkItem();
item.id = 7;
item.description = "rebuild-index";
queue.put(item);

// Consumer
WorkItem received = queue.take();
System.out.println(received.id + ": " + received.description);
```

Actions in the producer before placing an element into `BlockingQueue` happen-before actions after another thread accesses or removes that very element. Therefore, the consumer sees the fields set before `put` in the example.

After the consumer receives the object, if the producer continues modifying `item.description` concurrently, those changes still need a separate synchronization protocol.

### 12.2. Concurrent Collections

Standard concurrent collections provide memory consistency effects when passing elements between threads. For example, actions before placing an object into a concurrent collection happen-before actions after another thread accesses or removes that element according to the API contract.

This is a natural way to publish objects when the data model fits a concurrent map/set/queue. It does not mean every operation on the object stored in the collection is automatically atomic or thread-safe.

### 12.3. CountDownLatch Creating a Multi-Stage Chain

Multiple processing stages can be chained using latches:

```java
CountDownLatch loaded = new CountDownLatch(1);
CountDownLatch validated = new CountDownLatch(1);

// Thread A
loadData();
loaded.countDown();

// Thread B
loaded.await();
validateData();
validated.countDown();

// Thread C
validated.await();
publishResult();
```

Actions before `countDown()` in one stage happen-before actions after the corresponding `await()` returns successfully in the next stage. Combined with program order inside each thread, we get a transitive chain from `loadData()` to `publishResult()`.

This pattern describes memory ordering; in real applications, `InterruptedException`, stage failures, and latch release when the pipeline fails must be handled to avoid threads waiting indefinitely.

## 13. Misconceptions to Eliminate

| Misconception | Correct understanding |
| --- | --- |
| If A finishes before B on the wall clock, then A hb B | Requires program order or a synchronization edge defined by JMM/API |
| Happens-before means the CPU must execute strictly sequentially | It is a semantic relationship about ordering and visibility, not a ban on all optimizations |
| A hb B and B hb C say nothing about A/C | The relationship is transitive, so A hb C |
| Two threads reading any volatile synchronize with each other | Must be the same volatile variable and corresponding read/write relationship |
| Any unlock synchronizes with any lock | Must be the same monitor |
| `sleep` is enough for another thread to see data | Sleep does not create memory synchronization |
| `volatile int count; count++` is atomic | Volatile does not turn a read-modify-write into an atomic operation |
| One run printing the expected result proves code has no data race | Must prove all conflicting accesses are ordered |
| Putting an object into any collection publishes it safely | Requires an API with memory consistency effects; not all collections are concurrent |
| `Future.get()` only waits for results and has no memory meaning | Computation completion has a memory consistency effect with actions after a successful get |
| A final field makes the entire object graph thread-safe | Final-field semantics have their own scope; mutable state still needs synchronization |
| Having a volatile flag makes all fields in the object always thread-safe | Only actions connected by the publication protocol are guaranteed; later mutations need separate handling |

## 14. How to Prove a happens-before Chain

When reviewing multi-threaded code, write down the concrete actions and connect the edges. Do not just write “used synchronized so it is safe”.

A useful workflow:

1. **Pick the write to publish:** e.g., `payload = 42` in Thread A.
2. **Pick the read to protect:** e.g., `int x = payload` in Thread C.
3. **Find program order before/after:** writing payload precedes the release operation; reading payload follows the acquire operation.
4. **Find the synchronizes-with edge or memory consistency effect:** same monitor, same volatile, start/join, latch, queue, future, etc.
5. **Chain the edges:** if there is a sequence `A hb B`, `B hb C`, apply transitivity.
6. **Check for bypass paths:** does another thread write to payload outside the protocol?
7. **Check compound operations:** do reads/writes require separate atomicity?
8. **Test under load and multiple schedules:** additional testing is helpful but does not replace a JMM proof.

Example tabular reasoning:

| Thread | Action | Next relationship |
| --- | --- | --- |
| Producer | `data = value` | Program order to `queue.put(item)` |
| Producer | `queue.put(item)` | Memory consistency effect with consumer receiving the element |
| Consumer | `queue.take()` returns element | Program order to `read data` |

From this, the write before `put` happens-before the read after `take`. If the consumer passes the object to another thread via a subsequent Future/latch, an edge must be added for the new stage; transitivity continues connecting the entire chain.

## 15. Testing and Tools

The JMM specifies multiple valid outcomes when a program has a data race. Thus, a test passing 10,000 times without error does not prove the program is correct.

Helpful approaches:

- Write tests with deterministic synchronization to verify publication/visibility contracts.
- Test code paths with multiple threads and shutdown/interruption scenarios.
- Use specialized concurrency testing tools such as **OpenJDK jcstress** when exploring permitted execution outcomes of a memory pattern.
- Use profilers/logging to find operational issues, but do not treat log timestamps as proof of happens-before.
- Review the JMM and the memory consistency contracts of the APIs being used.

`Thread.sleep` in tests does not replace latches/barriers; tests should use signals with explicit contracts to determine when threads pass through each stage.

## 16. Self-Assessment Exercises

### Exercise 1: Chaining volatile

Thread A executes:

```java
data = 10;
flagA = true; // volatile
```

Thread B waits for `flagA` and then executes `flagB = true`; Thread C waits for `flagB` and then reads `data`. Suppose each flag has only one writer and readers observe the value `true`.

**Question:** Why can C read `data = 10` even though it does not directly read `flagA`?

**Answer:** Writing `data` hb writing `flagA` by program order; writing `flagA` sw B's successful read; B reading `flagA` hb writing `flagB`; writing `flagB` sw C's successful read; reading `flagB` hb reading `data`. Transitivity connects the initial write to the final read.

### Exercise 2: Is Sleep Enough?

Thread A assigns `shared.value = 1`. Thread B calls `Thread.sleep(100)` and then reads `shared.value`. Why can't we conclude B will read 1?

**Answer:** Sleep only pauses the thread; it does not create a synchronizes-with edge. There is no shared program order or synchronization mechanism connecting A and B, so there is no happens-before guarantee.

### Exercise 3: Two Different Monitors

Thread A writes data inside `synchronized(lockA)`; Thread B reads inside `synchronized(lockB)`. Both monitors are locked properly. Is there an unlock/lock edge connecting the two regions?

**Answer:** No, because the monitor must be the same object. Using two different locks does not create a synchronizes-with edge between them.

### Exercise 4: Volatile and Increment

Two threads call `count++` on the same volatile field. Why can updates still be lost?

**Answer:** `count++` is a read-modify-write consisting of multiple operations. Volatile guarantees volatile read/write semantics, but does not make the whole sequence a single atomic operation. Use `AtomicInteger` or synchronized.

### Exercise 5: Start and join

Main assigns `input = 5` before `worker.start()`. Worker reads `input`, then writes `result = 10` and terminates. Main calls `worker.join()` successfully and then reads `result`. Which edges guarantee the two values are transferred?

**Answer:** Writing input before `start()` hb the first action of the worker; the worker reads input after starting. Worker actions, including writing result, hb actions after join returns successfully. Transitivity links writing input to reading input and writing result to reading result.

### Exercise 6: Future

Thread A initializes an object and then submits a task using that object. Thread A calls `future.get()` successfully and reads the task result. State the two relevant memory consistency effects.

**Answer:** Actions before submit hb task execution starting; actions in the computation hb actions after `Future.get()` returns successfully. If there are other concurrent writes outside the protocol, separate synchronization is still required.

### Exercise 7: No Connecting Path

Thread A writes `x = 1`; Thread B writes `y = 2`. There is no synchronization and the two fields are independent. Can we claim A hb B or B hb A?

**Answer:** No. The two actions are in different threads and have no program order/synchronizes-with edge connecting them; the hb relationship is a partial order.

## 17. Checklist for Applying in Java Projects

Before concluding that a shared variable is safe:

1. Identify all threads that may read/write the variable and the associated object graph.
2. Mark conflicting access pairs, especially all writes.
3. Identify the concrete release/acquire mechanism: monitor, volatile, thread lifecycle, or concurrent API.
4. Check that operations before release and after acquire are in the right positions in program order.
5. Connect the chain using transitivity; do not rely on real-time timing or logs.
6. Confirm all write/read paths follow the same protocol, with no alias bypass.
7. Distinguish visibility/ordering from atomicity of compound operations.
8. Check that publication and post-publication mutation are treated as two separate issues.
9. Handle interruption, cancellation, timeout, and shutdown without breaking the synchronization contract.
10. Use concurrent APIs with documented memory consistency effects when appropriate.
11. Do not use sleep/yield to “fix” a data race.
12. Add concurrency tests; for sensitive patterns, consider jcstress and JMM review.

## 18. References

- [Java Language Specification `17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): defines program order, synchronizes-with, and transitivity of happens-before.
- [Java Language Specification `17.4.4 — Synchronization Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.4): ordering of synchronization actions and synchronizes-with relationships.
- [Java Language Specification `17.4.7 — Well-Formed Executions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.7): constraints on valid executions, reads/writes, and happens-before consistency.
- [Java SE 25 API — `java.util.concurrent` package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects of executors, futures, concurrent collections, and concurrency APIs.
- [Java SE 25 API — `CountDownLatch`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): memory guarantees between `countDown()` and `await()`.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): memory guarantees when transferring elements between producer and consumer.
- [OpenJDK jcstress](https://openjdk.org/projects/code-tools/jcstress/): tool supporting testing of concurrency and memory model behaviors.

**Takeaway:** `happens-before` is a transitive memory ordering relationship. Find the first edge from program order or synchronizes-with, connect the edges across each thread, and then conclude about visibility at the final read point. If there is no connecting path, do not infer from timestamps, sleep, or a single test run.
