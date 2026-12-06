# The happens-before Ordering in the Java Memory Model

In a multithreaded Java program, one thread writing data does not mean another thread will see that data in time or in the exact order the programmer predicts. The **Java Memory Model (JMM)** defines synchronization relationships and memory observation rules so that a program behaves consistently across different JVMs and hardware.

The central concept is **happens-before (HB)**: an ordering relationship between actions. If action A happens-before action B, the memory effects of A are guaranteed to be observable according to JMM rules at B. This relationship is the foundation for understanding `volatile`, `synchronized`, `Lock`, `Thread.start()`, `Thread.join()`, and concurrency APIs such as `ExecutorService`/`Future`.

The JMM was standardized in Java 5 and remains the foundation of modern Java. Optimizations by the compiler, JIT, and CPU are permitted to change internal execution order, as long as the observable behavior still complies with the JMM. Therefore, programmers need to design synchronization based on **happens-before relationships**, not on guesses about physical instruction order.

## 1. What Is Happens-before?

Happens-before is a **partial order** relationship between actions in a program. It is not a wall-clock timer, nor does it mean all actions across all threads are arranged in a single global line.

If A happens-before B:

- A is ordered before B according to the memory model.
- Write operations performed before A can be guaranteed to be visible after B if they are connected by appropriate HB relationships.
- The compiler/JIT/CPU must not produce observable results that violate those guarantees.

Without an HB relationship between two actions, merely looking at source line order or the expected timing of threads is **not enough** to conclude which value the other thread will see.

### 1.1. Two Sources of happens-before Relationships

An HB relationship can be constructed from two groups of edges:

1. **Program order:** within a single thread, an earlier action happens-before a later action in that thread's program order.
2. **Synchronizes-with:** certain synchronization operations create a relationship between threads, such as unlock/lock on the same monitor or write/read on the same `volatile` variable.

The HB relationship is **transitive**: if A HB B and B HB C, then A HB C.

```text
Program order trong thread A:
  write(data) ──HB──> write(flag)
                            |
                            | synchronizes-with
                            v
Program order trong thread B:
                       read(flag) ──HB──> read(data)

Suy ra: write(data) happens-before read(data).
```

In the diagram, the synchronization edge connects the two threads; the program order edges lie within each thread. This combination together with transitivity creates the visibility guarantee.

## 2. Important synchronizes-with Rules

The JMM specifies many operations that create a synchronizes-with edge. The following rules are the common cases in Java applications:

| Synchronization Operation | Relationship Created |
| --- | --- |
| Writing a `volatile` variable | A write to a `volatile` variable happens-before subsequent reads of that same variable in synchronization order |
| Exiting a monitor via `synchronized` (unlock) | Happens-before every subsequent entry into the monitor (lock) on the **same monitor** |
| Calling `Thread.start()` | A call to `start()` happens-before any action in the started thread |
| Thread termination | Actions of a thread happen-before another thread detects that the thread has terminated, e.g. `join()` returning |
| Calling `interrupt()` | Calling interrupt happens-before the point where another thread detects the interrupted state according to JMM rules |
| Default field initialization | Writing default values (0, `false`, `null`) happens-before the first action of each thread |

Concurrency APIs in `java.util.concurrent` also define specific **memory consistency effects**. For example, submitting a task and retrieving the result via `Future.get()` create the HB guarantees described in Section 8.

### 2.1. Program Order Is Not Enough to Synchronize Two Threads

Within one thread, the order:

```java
int data = 42;
boolean ready = true;
```

is preserved according to program order. However, if another thread reads `ready` and `data` without a synchronization mechanism, the program order of the writing thread **does not automatically create an HB edge to the reading thread**.

This is why an ordinary flag variable is not enough to pass information between threads.

## 3. Data Race Example: Writing Data Then Setting an Ordinary Flag

Consider the program:

```java
class UnsafePublication {
    static int data;
    static boolean ready;

    static void writer() {
        data = 42;
        ready = true;
    }

    static void reader() {
        if (ready) {
            System.out.println(data);
        }
    }
}
```

If `writer()` and `reader()` run on two different threads, the program has no synchronization relationship between writing `ready` and reading `ready`. If the reader observes `ready == true`, the JMM **does not guarantee** that it will observe `data == 42` from the corresponding write. This is a data race: two threads access the same variable `ready`, at least one operation is a write, yet the operations are not ordered by HB.

Do not draw conclusions based on a single run appearing to work on a development machine. Behavior can vary depending on JIT, CPU, optimizations, execution mode, and system load.

### 3.1. Fixing with a volatile Flag

```java
class SafePublication {
    static int data;
    static volatile boolean ready;

    static void writer() {
        data = 42;
        ready = true; // volatile write
    }

    static void reader() {
        if (ready) { // volatile read
            System.out.println(data); // Bảo đảm thấy 42 nếu nhánh này chạy.
        }
    }
}
```

Explanation following the HB chain:

1. In `writer`, `data = 42` happens-before `ready = true` by program order.
2. Writing `ready = true` is a volatile write; reading `ready` and observing `true` is the corresponding volatile read, creating synchronizes-with.
3. In `reader`, reading `ready` happens-before reading `data` by program order.
4. By transitivity, `data = 42` happens-before reading `data`.

Therefore, when the reader enters the `if (ready)` branch, it sees the data published before the corresponding volatile write.

```text
Writer: data = 42 ──HB──> volatile write ready = true
                                     |
                                     | synchronizes-with
                                     v
Reader:                         volatile read ready
                                     |
                                     | HB
                                     v
                                read data
```

**Important condition:** the reader must actually observe the volatile write that published the data (in the example there is only a single write of `true`). If there are multiple resets/updates, a clear state protocol must be designed; do not generalize this example into a multi-version data transfer protocol without corresponding synchronization rules.

## 4. Monitors: synchronized Creates HB Across the Same Lock

`synchronized` provides both mutual exclusion and a memory relationship. An **unlock** of a monitor happens-before the **subsequent lock** on the same monitor.

```java
class SharedState {
    private int data;
    private boolean ready;
    private final Object lock = new Object();

    void publish(int value) {
        synchronized (lock) {
            data = value;
            ready = true;
        } // Unlock lock.
    }

    int readIfReady() {
        synchronized (lock) {
            if (!ready) {
                return -1;
            }
            return data;
        } // Lock cùng object lock.
    }
}
```

When a thread leaves the `synchronized (lock)` block in `publish`, the unlock operation creates a synchronizes-with edge to the next lock on the **exact same `lock` object**. The writes to `data` and `ready` before the unlock are therefore ordered before the reads inside the subsequent synchronized block.

### 4.1. The Lock Must Be the Same Monitor

Two `synchronized` blocks locking two different objects do not automatically create an HB relationship with each other:

```java
private final Object writerLock = new Object();
private final Object readerLock = new Object();

void write() {
    synchronized (writerLock) {
        shared = 10;
    }
}

int read() {
    synchronized (readerLock) {
        return shared;
    }
}
```

Without another synchronization mechanism, merely writing `synchronized` in both places is not enough: the writer and reader are locking **two different monitors**. To use a monitor to protect state, all related read/write paths must coordinate on the same lock.

### 4.2. Locking on this vs. Locking on the Class

The following two forms lock two different monitors:

```java
synchronized void update() {
    // Khóa monitor của this.
}

static synchronized void refresh() {
    // Khóa object Class tương ứng.
}
```

An instance synchronized method locks `this`; a static synchronized method locks the class's `Class` object. Do not assume they are mutually exclusive. Choose a consistent locking policy for the state that needs protection.

## 5. Volatile Guarantees Visibility/Order, Not Atomicity of Compound Operations

`volatile` is suitable for publishing simple state or values across threads. A volatile write and a corresponding volatile read create a synchronization relationship, but a multi-step read-modify-write operation can still be interleaved.

Incorrect example if accurate counting is needed:

```java
class UnsafeCounter {
    volatile int count;

    void increment() {
        count++; // read, cộng 1, write; không phải một thao tác atomic.
    }
}
```

Two threads can both read `count == 5`, both compute `6`, and then each write `6`. The final result is `6` even though two increments occurred. `volatile` guarantees visibility/order for volatile reads and writes, but **does not turn `count++` into an atomic increment**.

If concurrent counter increments are needed, use `AtomicInteger`:

```java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int value() {
        return count.get();
    }
}
```

`AtomicInteger` provides atomic update operations for a single value. If a business invariant involves multiple fields or multiple operations, a single atomic does not replace a lock enclosing the entire state.

## 6. Thread.start and Thread.join Also Create happens-before

A thread started with `start()` will see the actions that occurred before the `start()` call in the thread that created it.

```java
class StartJoinExample {
    private int initialValue = 10;

    public static void main(String[] args) throws InterruptedException {
        StartJoinExample example = new StartJoinExample();

        Thread worker = new Thread(() -> {
            System.out.println(example.initialValue); // 10
        });

        // Ghi initialValue đã xảy ra trước start().
        worker.start();
        worker.join();
    }
}
```

According to the JMM, actions before `worker.start()` happen-before any action in the `worker` thread. Therefore, the worker sees the value assigned before `start`.

When `worker` finishes, the worker's actions happen-before another thread detects that it has terminated. A normal return from `join()` is a common way to wait for and observe completion:

```java
class ResultAfterJoin {
    private int result;

    void runAndRead() throws InterruptedException {
        Thread worker = new Thread(() -> result = 42);
        worker.start();
        worker.join();

        System.out.println(result); // 42
    }
}
```

After `join()` returns, the calling thread can observe the result written by the worker before terminating. Without waiting or using another synchronization mechanism, you must not assume the result has been safely published.

## 7. Object Initialization, final Fields, and Safe Publication

An object created in one thread and shared with another thread needs to be **safely published**. If the reference is shared without an appropriate HB relationship, the reading thread may observe state that has not been published as the programmer expects.

### 7.1. Publishing via a volatile Reference

```java
class Config {
    final int port;
    String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigHolder {
    private volatile Config current;

    void publish() {
        current = new Config(8080, "api.internal");
    }

    Config read() {
        return current;
    }
}
```

Writing the `current` reference is a volatile write. A thread reading the reference via a corresponding volatile read receives publication guarantees for initialization operations before that write. Both `port` and `host` are initialized before the reference is published.

### 7.2. Publishing via synchronized

```java
class ConfigRegistry {
    private Config current;

    synchronized void publish(Config config) {
        current = config;
    }

    synchronized Config read() {
        return current;
    }
}
```

Both methods lock the same `this` monitor, so the unlock after `publish` happens-before the subsequent lock in `read`. This is a simple way to publish state when all accesses follow the same lock.

### 7.3. Final Fields Have Special Guarantees

The JMM has special rules for `final` fields: if an object is properly constructed and `this` does not escape before the constructor completes, other threads can receive guarantees about the values set for `final` fields when accessing that object. However:

- The `final` rule does not replace all safe publication requirements for non-final mutable fields.
- Do not let `this` escape from the constructor before initialization completes.
- If the object is modified after the constructor, those modifications still need appropriate synchronization for other threads to observe safely.

For typical designs, prefer immutable objects and publish via `volatile`, locks, static initialization, or concurrency mechanisms with explicit memory consistency contracts. `final` fields support immutability of state set in the constructor, but do not replace synchronization for subsequent mutable changes.

## 8. Happens-before in ExecutorService and Future

Java 5 introduced high-level concurrency APIs such as `ExecutorService` and `Future`. They not only help manage threads; their memory consistency contracts also create useful happens-before relationships.

According to the `ExecutorService` contract:

1. Actions in a thread **prior to submitting** a `Runnable` or `Callable` happen-before actions inside that task.
2. Actions of the task happen-before actions following the successful retrieval of the result via `Future.get()` by another thread.

Example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FutureVisibility {
    public static void main(String[] args) throws Exception {
        int input = 40;

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> future = executor.submit(() -> input + 2);

            int result = future.get();
            System.out.println(result); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example, `future.get()` waits for the task to finish if needed and returns the result. The actions of the task are ordered before subsequent actions of the thread receiving the result via `get()`. There is no need to create your own `volatile` flag just to read the result returned via `Future`.

`Future.get()` can throw `InterruptedException` or `ExecutionException`; the example declares `throws Exception` to focus on memory consistency. Production code should handle interruption properly and handle task failures according to the contract.

### 8.1. Lock from java.util.concurrent.locks

Implementations of `Lock` must provide memory synchronization semantics equivalent to monitor operations:

- `unlock()` on a lock happens-before the next successful `lock()` on the same lock.
- Use the same lock instance for read/write paths that need coordination.
- `tryLock()` creates a synchronization effect only if the lock is actually acquired per the implementation's contract; do not treat a failed attempt as having entered the protected region.

Example:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

class LockedState {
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
}
```

`finally` ensures the lock is released whether the block completes normally or throws an exception. If you forget `unlock`, other threads can be blocked indefinitely.

## 9. Operations That Do Not Automatically Create happens-before

Not every API that looks like “waiting” or “yielding the CPU” creates a memory synchronization relationship.

| Operation | Automatically Creates HB to Publish Data Between Two Threads? | Explanation |
| --- | --- | --- |
| `Thread.sleep(...)` | No | Only pauses the thread; does not synchronize shared data |
| `Thread.yield()` | No | Scheduler hint; not a memory barrier |
| Reading/writing an ordinary variable without synchronization | No | Can create a data race |
| Calling an arbitrary method on the same object | Not automatically | Requires the method's specific synchronization contract |
| Locking two different objects | No | Different monitors do not create a corresponding unlock/lock edge |
| `volatile` on variable A, reading variable B | Not automatically | Must read the exact volatile variable creating the publication edge |
| Writing then calling `println` | Not a general publication mechanism | Do not rely on I/O side effects instead of synchronization |

Incorrect example:

```java
static int data;
static boolean ready;

static void writer() {
    data = 42;
    ready = true;
}

static void reader() throws InterruptedException {
    while (!ready) {
        Thread.sleep(10); // Không làm ready/data trở nên an toàn.
    }
    System.out.println(data);
}
```

Adding `sleep` to the loop does not fix the data race. If state polling is needed, at minimum the state variable must have an appropriate publication mechanism; in many cases it is better to use `BlockingQueue`, `CountDownLatch`, `Future`, `Condition`, or an appropriate concurrency abstraction.

## 10. Data Race, Race Condition, and Sequential Consistency

These three concepts are related but not synonymous:

- **Data race:** two conflicting actions on the same variable (at least one is a write), performed by different threads, and not ordered by happens-before.
- **Race condition:** program outcome depends on the interaction order/timing between operations; can happen even when each individual access is atomic or there is no data race.
- **Sequential consistency (SC):** a program executes as if all actions had a global order consistent with the program order of each thread.

The JMM guarantees that **a correctly synchronized program** can be observed as sequentially consistent. More precisely, a correctly synchronized program is one in which every sequentially consistent execution is free of data races. This is why designing to avoid data races is so important: programmers can reason about outcomes based on program order and explicit synchronization more reliably.

Not every race condition disappears merely by adding `volatile`. For example, checking and then updating a variable in two separate operations can still be non-atomic:

```java
if (balance >= amount) {
    balance -= amount;
}
```

If multiple threads execute this code concurrently, one thread can check the balance before another thread updates it. Protecting one variable with `volatile` does not make the entire “check + subtract” sequence an atomic operation. You need to use the same lock for the entire invariant or design an appropriate atomic operation.

## 11. How to Analyze a Visibility Problem Using HB

When reading a piece of multithreaded code, you can analyze it in order:

1. **Identify shared data:** which fields are read/written by multiple threads? Are there read-modify-write cases or multi-field invariants?
2. **List actions:** identify writes, reads, locks, unlocks, submits, gets, starts, and joins.
3. **Find program order:** connect actions in order within each thread.
4. **Find synchronizes-with:** identify the exact volatile variable, same monitor, same lock, or API memory consistency contract.
5. **Apply transitivity:** check whether the write operation happens-before the read operation that needs protection.
6. **Check atomicity separately:** HB guarantees visibility/order, but does not automatically make a multi-operation sequence atomic.
7. **Check publication path and lifecycle:** does a reference escape before the constructor finishes, is a thread joined/gotten, or does a queue/future guarantee data handoff?

### Quick Analysis Example

```java
class Message {
    int payload;
    volatile boolean published;
}

// Thread A
message.payload = 99;
message.published = true;

// Thread B
if (message.published) {
    use(message.payload);
}
```

If thread B reads `published == true` from the publishing write, we have:

```text
write payload
   -> program order
write volatile published
   -> synchronizes-with
read volatile published
   -> program order
read payload
```

Therefore, the write `payload = 99` happens-before the read of `payload`, so thread B sees the published value. If thread A later continues to modify `payload` without new synchronization, this simple example does not protect subsequent updates; a synchronization protocol must be designed for the full lifecycle of the data.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Assuming a write line that executes earlier in time will be seen by another thread | Without an HB relationship there is no visibility guarantee | Create an explicit synchronization edge |
| Using a normal boolean flag to signal data readiness | Can create a data race and lack visibility | Use `volatile`, a monitor, or an appropriate synchronization primitive |
| Using `volatile` to replace atomic `count++` | `count++` consists of read, compute, write | Use `AtomicInteger` or a lock |
| Locking reads with object A, locking writes with object B | No synchronizes-with across the same monitor | Use the same lock |
| Calling `sleep()` to “wait for memory to update” | Sleep does not create HB | Use wait/notify, lock, latch, queue, or Future per contract |
| Assuming `Future` is only a holder for a result | `get()` has memory consistency effects | Leverage submit/get properly without adding unnecessary flags |
| Letting `this` escape from a constructor | The object may be observed before complete initialization | Avoid escape in constructor; publish safely |
| Thinking `final` protects all fields inside an object | Final-field semantics do not make mutable fields thread-safe | Design immutable objects or synchronize accesses to mutable state |
| Thinking no exception means no data race | Data races can manifest as stale reads or lost updates | Analyze under the JMM, not just by logs or a single test run |

## 13. Practice Exercises

### Exercise 1 — Find the happens-before Edge

Given:

```java
int data;
volatile boolean ready;

// Writer
data = 7;
ready = true;

// Reader
if (ready) {
    System.out.println(data);
}
```

**Question:** if the reader reads `ready == true`, why is it guaranteed to see `data == 7`?

**Answer:** writing `data` HB writing volatile `ready` by program order; the volatile write synchronizes-with the corresponding volatile read; the volatile read HB reading `data` by program order. Transitivity creates HB from the write of `data` to the read of `data`.

### Exercise 2 — Why Is sleep Not Enough?

One thread writes `value = 10`, then writes `ready = true`. Another thread loops `while (!ready) Thread.sleep(1)` and then reads `value`. `ready` is a regular boolean.

**Answer:** `sleep` only pauses the thread and does not create synchronizes-with. The two threads still have a data race on `ready` and lack an HB relationship protecting `value`. Use `volatile`, `synchronized`, or an appropriate synchronization primitive.

### Exercise 3 — Do the Locks Share the Same Monitor?

Thread A writes `state` inside `synchronized(lockA)`. Thread B reads `state` inside `synchronized(lockB)`, where `lockA != lockB`.

**Answer:** they are two different monitors, so A's unlock does not synchronize-with B's lock. Both reads and writes must be protected with the same monitor or another synchronization mechanism.

### Exercise 4 — Is Volatile Enough for a Counter?

A `volatile int count` field has `count++` called on it by 10 threads concurrently. Is the result guaranteed to equal the total number of calls?

**Answer:** no. `count++` is not atomic. Use `AtomicInteger.incrementAndGet()` or protect the increment with the same lock.

### Exercise 5 — How Does Future Publish Results?

A thread submits a `Callable<Integer>` to `ExecutorService`, then calls `future.get()`. How do actions inside the task relate to the thread receiving the result?

**Answer:** actions before submitting happen-before actions in the task; actions in the task happen-before actions after retrieving the result via `Future.get()`. Therefore, updates made by the task are published to the thread retrieving the result per the memory consistency contract.

## Key Takeaways

- **Happens-before** is a partial ordering relationship constructed from program order, synchronizes-with, and transitivity.
- **Volatile write/read** on the same variable, **unlock/lock** on the same monitor or lock, **start/join**, and the memory consistency effects of concurrency APIs create important HB edges.
- When a write operation happens-before a read operation, memory effects prior to the write are published according to JMM rules.
- `volatile` guarantees visibility/order for that variable, but does not make `count++` atomic; use an atomic or a lock for updates requiring atomicity.
- `Thread.sleep()` and `Thread.yield()` do not automatically create HB relationships.
- `ExecutorService` and `Future.get()` have memory consistency contracts; leverage high-level APIs rather than building your own shared flags unnecessarily.
- Design to avoid data races, publish objects safely, and protect all shared invariants with a single consistent synchronization mechanism.
