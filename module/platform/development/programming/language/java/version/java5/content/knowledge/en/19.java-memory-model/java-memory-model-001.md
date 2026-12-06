# Atomicity, Visibility, and Execution Ordering Across Threads

## 1. Why Do Multithreaded Programs Need a Memory Model?

A Java program can run multiple threads accessing the same data region simultaneously. One thread writes state while another reads state; one thread initializes an object while another receives the reference; or multiple threads increment a counter concurrently. Looking at the source code, the statement order may seem clear, but the compiler and CPU are allowed to optimize how execution occurs. Without an appropriate synchronization relationship, a reading thread does not necessarily observe what a writing thread just performed in the order the programmer expects.

The **Java Memory Model (JMM)** defines the guarantees about how memory operations across threads can observe one another. The modern JMM was standardized in Java 5 via JSR 133 and remains the foundation of modern Java. The core concepts are:

- **Atomicity:** whether an operation takes place as a single unit that cannot be observed in an incomplete state.
- **Visibility:** whether a write operation by one thread is guaranteed to be seen by another thread.
- **Ordering:** what before-and-after relationships among operations are guaranteed across threads.

These three concepts are related but not synonymous. A read/write operation can be atomic yet still not be guaranteed to be visible in the way the application needs; a variable can be properly visible on individual reads/writes while a multi-step update remains non-atomic.

After this lesson, you will be able to:

1. Identify a data race and understand why source code order within a single thread is not enough to synchronize multiple threads.
2. Use the **happens-before** relationship to reason about visibility and ordering.
3. Choose `volatile`, `synchronized`, `Lock`, or `Atomic*` classes based on the type of guarantee needed.
4. Safely publish objects to other threads and avoid letting `this` escape from a constructor.
5. Understand the memory guarantees of `Thread`, `ExecutorService`, `Future`, and concurrency utilities.

## 2. Atomicity: A Single Write Differs from an Update Operation

An atomic operation is observed as one complete unit. For example, reading or writing a single `int` variable is atomic according to the JMM. However, the expression:

```java
count++;
```

is not an atomic operation. It includes at minimum the steps of reading the current value, adding one, and writing the new value. Two threads can both read the same value before either writes the result, causing one increment to be lost.

### 2.1. Lost Update Example

```java
public class UnsafeCounter {
    private int count;

    public void increment() {
        count++;
    }

    public int value() {
        return count;
    }
}
```

Suppose two threads simultaneously call `increment()` when `count == 10`:

```text
Thread A: đọc count = 10
Thread B: đọc count = 10
Thread A: tính 11
Thread B: tính 11
Thread A: ghi count = 11
Thread B: ghi count = 11

Kết quả: 11, trong khi hai lần tăng đáng lẽ tạo ra 12
```

This is a **lost update**. The fact that individual reads and writes of an `int` variable are atomic does not turn the entire read–modify–write sequence into an atomic operation.

### 2.2. `volatile` Does Not Make `count++` Atomic

```java
public class StillUnsafeCounter {
    private volatile int count;

    public void increment() {
        count++; // Vẫn là read-modify-write, không nguyên tử
    }

    public int value() {
        return count;
    }
}
```

`volatile` guarantees that reads and writes of this variable have visibility and ordering semantics under the JMM. It does not lock the read–add–write sequence and does not prevent two threads from executing that sequence concurrently. Therefore, if a multithreaded counter is needed, use `AtomicInteger` or an appropriate lock.

### 2.3. Single Reads/Writes and the Case of `long` and `double`

The JMM guarantees that reads and writes of reference-type variables and most single primitive types are atomic. One exception to be aware of in the specification is **non-`volatile` `long` or `double` variables**: the JLS allows a read/write to be treated as two separate 32-bit operations. If atomicity is required for a shared `long` or `double` variable, declare it `volatile` or use an appropriate synchronization mechanism.

On many modern JVMs, ordinary `long` and `double` reads and writes are also performed atomically in practice, but applications should not rely on behavior outside the JLS guarantees.

## 3. Visibility: Does a Reading Thread See Written Data?

Consider two fields:

```java
class WorkerState {
    boolean ready;
    String message;
}
```

One thread writes:

```java
state.message = "finished";
state.ready = true;
```

Another thread reads:

```java
if (state.ready) {
    System.out.println(state.message);
}
```

If the two threads have no synchronization relationship, the program has a **data race** on `ready` and `message`. The reading thread has no guarantee that it will see `ready == true`; even if it sees `true`, the JMM does not establish the visibility relationship needed to conclude it must see the new value of `message`.

You should not explain this problem merely by saying “the CPU has a cache so the other thread does not see the data.” The root cause is the lack of a synchronization relationship under the JMM; the compiler and hardware are permitted to optimize, cache, and reorder operations within the bounds allowed by the specification.

## 4. Ordering and the happens-before Relationship

The JMM uses the **happens-before** (abbreviated HB) relationship to express which operations are guaranteed to occur before others in terms of memory semantics. If operation A happens-before operation B, the memory effects of A are guaranteed to be visible to B according to JMM rules.

Happens-before is not simply wall-clock time. Two operations may happen close together or in an observed chronological order, yet without an appropriate relationship edge, the JMM does not automatically create a visibility guarantee.

Important rules:

1. **Program order:** within the same thread, each action happens-before every action that follows it in the thread's program order.
2. **Monitor lock:** an unlock operation on a monitor happens-before every subsequent lock operation on that same monitor.
3. **Volatile:** a write to a `volatile` variable happens-before every subsequent read of that same variable in synchronization order.
4. **Thread lifecycle:** a call to `Thread.start()` happens-before any action in the started thread; every action in a thread happens-before another thread detects that the thread has terminated via `join()`.
5. **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.
6. **Default initialization:** assigning default values to variables happens-before any other actions of the program.

Diagram of a visibility relationship:

```text
Thread ghi                         Thread đọc
-----------                        ----------
message = "ready"
      |
ready = true (volatile write)
      |                                  |
      +---- happens-before ------------> ready (volatile read)
                                         |
                                         v
                                   đọc message

Kết quả: nếu luồng đọc quan sát ready == true,
thì ghi message trước volatile write được hiển thị
trước thao tác đọc message sau volatile read.
```

The HB relationship is **transitive**. Because of this, a regular data write before a synchronization operation can be seen by a thread that performs the corresponding synchronization operation and then reads the data.

### 4.1. What Is a Data Race?

A program has a data race when there are at least two conflicting accesses to the same variable, at least one access is a write, and the two accesses are not ordered by happens-before. For example, two threads reading/writing the same ordinary field without a lock, without `volatile`, or an equivalent synchronization mechanism.

Concurrent reads of a variable with no competing writes do not by themselves create a data race. A write and a read protected by the same monitor also do not create a data race if the unlock/lock relationship establishes HB.

The JMM has an important guarantee often called the **data-race-free guarantee**: a properly synchronized program with no data races has observable behavior corresponding to a sequential execution order consistent with the program order of each thread (sequential consistency). This allows programmers to reason using logical order without having to simulate individual CPU optimizations.

Do not interpret this as “every program with a race will always fail immediately.” A program with a data race may run correctly in some test runs and fail in others; the issue is that it lacks the guarantees the code relies on.

## 5. Using `volatile` for Simple Shared State

`volatile` is suitable when one thread publishes state and other threads need to observe that state, while each update is a simple read/write without needing to combine multiple operations into a single transaction.

### 5.1. Stop Flag Example

```java
public class Worker implements Runnable {
    private volatile boolean running = true;

    public void requestStop() {
        running = false;
    }

    @Override
    public void run() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Xử lý một phần công việc
    }
}
```

The thread calling `stop()` writes `running = false`; the running thread reads the same `volatile` variable. When the read observes the new value, it can exit the loop. If `volatile` is omitted and there is no other synchronization, the JMM does not guarantee that the running thread will see the update in a timely manner.

This example only illustrates a status flag. For real tasks, you can use an appropriate cancellation mechanism such as `Thread.interrupt()`, `Future.cancel(true)`, or an executor lifecycle management API, and the processing code must properly fulfill the interrupt/cancellation contract.

### 5.2. Publishing Data with volatile

```java
public class MessageBox {
    private String message;
    private volatile boolean published;

    public void publish(String value) {
        message = value;
        published = true;
    }

    public String readIfPublished() {
        if (published) {
            return message;
        }
        return null;
    }
}
```

Write `message` before writing `published`; read `published` and see `true` before reading `message`. The volatile relationship creates HB from the operations before the write to `published` to the operations after the read that observes that value.

The contract of this example requires a single publication and a message that is not modified after publication. If multiple threads write concurrently or an entire group of fields needs to change as a single unit, use an immutable object published via `volatile`, or an appropriate lock.

### 5.3. When Should volatile Not Be Used?

Do not use `volatile` as a general-purpose solution for:

- Increment/decrement counters that must not lose updates.
- Check-then-update conditions across multiple variables as a transaction.
- Data structures with multiple interdependent modification steps.
- Protecting invariants that multiple threads must observe and modify concurrently.

In those situations, use `synchronized`, `Lock`, `Atomic*` classes, or a concurrent structure with an appropriate contract.

## 6. Using synchronized to Protect Critical Sections

`synchronized` provides both **mutual exclusion** on the same monitor and a visibility relationship:

- Only one thread can hold the monitor at a time.
- When a thread leaves the synchronized region, it unlocks the monitor.
- The next lock on the same monitor occurs after that unlock in synchronization order and establishes happens-before.

Counter example:

```java
public class SynchronizedCounter {
    private int count;

    public synchronized void increment() {
        count++;
    }

    public synchronized int value() {
        return count;
    }
}
```

Both synchronized methods on the same instance use the monitor of the `this` object. The increment and read operations are protected by the same lock, so two increments cannot contend inside the critical section.

You can use a synchronized block with a private lock:

```java
public class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            balance += amount;
        }
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
```

A private `lock` helps scope the synchronization region to internal state, avoiding accidentally locking on `this` or an object that external code could use as a monitor.

### 6.1. The Lock Must Be the Same

The following snippet does not protect the same data:

```java
private final Object lockA = new Object();
private final Object lockB = new Object();

void write() {
    synchronized (lockA) {
        sharedValue = 10;
    }
}

int read() {
    synchronized (lockB) {
        return sharedValue;
    }
}
```

The two blocks use two different monitors, so there is no unlock/lock relationship on the same monitor. Having the `synchronized` keyword on both is not enough to create HB between them. All threads accessing the state must follow the same locking convention or another synchronization mechanism.

### 6.2. Do Not Hold Locks Longer Than Necessary

A synchronized block should protect only the shared state and be kept short. Avoid calling network services, waiting on I/O, executing untrusted callbacks, or performing long-running work inside a lock, as that can reduce the progress of other threads and increase the risk of deadlock.

## 7. Using Lock and Atomic for Specific Needs

### 7.1. `Lock` Has Memory Semantics Corresponding to Monitors

The `Lock` interface and implementations such as `ReentrantLock` allow more flexible lock control: `tryLock()`, timed locking, interruptible locking, and multiple `Condition` objects. When locking and unlocking succeed according to the contract, an unlock operation has a visibility relationship with the next successful lock on the same lock.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class LockedCounter {
    private final Lock lock = new ReentrantLock();
    private int count;

    public void increment() {
        lock.lock();
        try {
            count++;
        } finally {
            lock.unlock();
        }
    }

    public int value() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

Always unlock in `finally` after acquiring the lock successfully, so that an exception does not leave the lock held forever. If using `tryLock()`, only call `unlock()` when the thread actually acquired the lock.

For simple critical sections, `synchronized` is often easier to read and less error-prone. Choose `Lock` when you need a specific feature of the API, not merely out of an assumption that it is faster by default.

### 7.2. `AtomicInteger` for Atomic Operations on a Single Variable

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int value() {
        return count.get();
    }
}
```

`incrementAndGet()` is an atomic read–update–write operation. Classes in the `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, `AtomicReference` group and the array/field updater variants provide atomic operations appropriate for each data type.

A simple update operation can use an atomic updater function:

```java
AtomicInteger count = new AtomicInteger();
int updated = count.updateAndGet(current -> current + 1);
System.out.println(updated); // 1
```

Functions passed to this kind of update method should be pure and free of side effects, because in some situations the update operation may be retried. If you need to check a condition and accurately report whether a reservation succeeded or failed, use a CAS loop:

```java
static boolean reserveOne(AtomicInteger stock) {
    while (true) {
        int current = stock.get();
        if (current <= 0) {
            return false;
        }
        if (stock.compareAndSet(current, current - 1)) {
            return true;
        }
    }
}
```

CAS (compare-and-set) updates only if the current value still equals the value that was read. If another thread changes it first, the loop re-reads and retries.

### 7.3. Atomic Does Not Automatically Protect Multiple Variables as a Transaction

If an invariant depends on two fields—for example, `available` and `reserved` must always sum to the initial total inventory—using two separate `AtomicInteger` instances does not automatically guarantee that the pair changes together. Use a shared lock, an immutable state object replaced atomically via `AtomicReference`, or design a structure suited to the invariant.

## 8. happens-before Relationships from Thread and Concurrency APIs

The JMM does not only define `volatile` and monitors. Thread and task management APIs also publish important memory guarantees.

### 8.1. `Thread.start()` and `Thread.join()`

Operations in the thread calling `start()` happen-before any actions of the started thread. Similarly, all actions in a thread happen-before another thread detects that the thread has terminated via `join()`.

```java
public class ThreadHappensBeforeDemo {
    private int result;

    public static void main(String[] args) throws InterruptedException {
        ThreadHappensBeforeDemo demo = new ThreadHappensBeforeDemo();

        Thread worker = new Thread(() -> demo.result = 42);
        worker.start();
        worker.join();

        System.out.println(demo.result); // 42
    }
}
```

The main thread calls `join()` and only continues after the worker finishes. The write `result = 42` in the worker happens-before the read after `join()` returns. In this example, there is no need to declare `result` as `volatile` just to pass the result after `join` completes.

### 8.2. `ExecutorService` and `Future.get()`

Modern Java typically uses executors instead of manually managing each thread's lifecycle. The memory contract of `ExecutorService` states that operations in a thread before submitting a task happen-before operations inside the task; operations inside the task happen-before successfully retrieving the result via `Future.get()`.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureHappensBeforeDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            int input = 20; // Được thiết lập trước khi submit

            Future<Integer> future = executor.submit(() -> input * 2);
            int result = future.get();

            System.out.println(result); // 40
        } finally {
            executor.shutdown();
        }
    }
}
```

`Future.get()` waits for the task to complete if necessary and returns the result. The API's happens-before guarantee allows the thread receiving the result to observe the operations the task performed before completion. There is no need to add a separate volatile flag variable just to publish the result of the `Future` itself.

### 8.3. Other Concurrency Utilities

Constructs such as `CountDownLatch`, `Semaphore`, `CyclicBarrier`, `Phaser`, `BlockingQueue`, and concurrent collections all have their own synchronization/memory contracts. When using them, read the API documentation of that specific mechanism instead of adding volatile flags around every operation.

For example, `BlockingQueue` does not only transfer data between producer and consumer; inserting and removing elements also establish visibility relationships according to the concurrent collection's contract. If a producer initializes an object before putting it into the queue, a consumer taking the element via the queue mechanism has a guarantee of seeing the operations performed before the element was inserted.

## 9. Safe Object Publication

An object that is fully initialized in one thread whose reference is passed to another thread without an appropriate synchronization relationship may be observed unsafely. The reader may not have a guarantee of seeing the fully initialized state as the code intends.

Common ways to publish safely:

- Assign the reference to a `volatile` field after initialization is complete.
- Assign and read the reference under the same `synchronized`/`Lock` lock.
- Publish through a concurrency construct with a clear memory contract, such as a concurrent collection or `Future`.
- Initialize via a static initializer or static field initialization following JVM class initialization rules.
- Use an immutable object with `final` fields, properly constructed without letting `this` escape from the constructor.

Example of publishing via volatile:

```java
final class Configuration {
    final String endpoint;
    final int timeoutSeconds;

    Configuration(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }
}

class ConfigurationHolder {
    private volatile Configuration current;

    void reload() {
        Configuration next =
                new Configuration("https://service.example", 10);
        current = next; // volatile write công bố đối tượng
    }

    Configuration current() {
        return current; // volatile read
    }
}
```

A reading thread observing the reference via a volatile read will have an HB relationship with the volatile write that published that reference. Fields initialized before the publication operation can be observed under this relationship.

### 9.1. Do Not Let `this` Escape from the Constructor

Dangerous example:

```java
class UnsafeListener {
    private final int id;

    UnsafeListener(Registry registry, int id) {
        registry.register(this); // this thoát ra khi constructor chưa kết thúc
        this.id = id;
    }
}
```

If `register` publishes the reference to another thread, that thread may observe the object before initialization completes. In particular, the special guarantee for `final` fields requires the object to be properly constructed without letting `this` escape during the constructor.

A better pattern is to finish initialization first, then register afterward:

```java
class Listener {
    private final int id;

    Listener(int id) {
        this.id = id;
    }
}

Listener listener = new Listener(7);
registry.register(listener); // công bố sau constructor
```

Registering after the constructor still requires a safe publication mechanism if the registry is accessed from multiple threads; for example, a synchronized registry or an appropriate concurrent collection.

### 9.2. `final` Fields Do Not Make a Mutable Object Thread-Safe

```java
final class Settings {
    final java.util.List<String> names = new java.util.ArrayList<>();
}
```

The `names` reference cannot be reassigned after initialization, but the contents of the list can still be modified. `final` supports initialization guarantees and prevents reference reassignment; it does not automatically create mutual exclusion or make every referenced object immutable.

If you need to share stable configuration, use an immutable structure, an unmodifiable copy, or synchronize all reads/writes of mutable state under the same contract.

## 10. Distinguishing the Three Guarantees Through Examples

| Mechanism | Atomicity | Visibility | Ordering |
| --- | --- | --- | --- |
| Single read/write of an `int` variable | Yes for the single operation | Does not automatically create cross-thread relationship | Does not automatically create HB |
| `volatile int value` | Single read/write is atomic | Yes via corresponding volatile write/read | Has synchronization rules and ordering constraints |
| `volatile int count; count++` | **No** for the entire increment | Yes for reads/writes of the volatile variable | Yes, but does not prevent lost updates |
| `synchronized` on the same monitor | Critical section is mutually excluded | Yes via unlock/lock | Has HB relationship |
| `AtomicInteger.incrementAndGet()` | Yes for atomic increment | Yes per atomic contract | Has memory semantics of an atomic operation |
| `Future.get()` after task completes | Does not automatically turn all operations into one transaction | Guarantees seeing task's operations before getting result | Has HB relationship per executor/future contract |

No single keyword replaces every mechanism. Choose based on the **unit of data to protect** and the **type of guarantee required**.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “If source code is written earlier, another thread is guaranteed to see it first.” | Order within one thread does not automatically create an HB relationship with another thread. |
| “A volatile variable makes every operation on the variable atomic.” | Single reads/writes are guaranteed; compound operations like `++` remain non-atomic. |
| “Synchronized in any two places synchronizes with each other.” | Must lock on the same monitor (or the same corresponding locking mechanism) to create the needed relationship. |
| “Sleeping for a moment ensures the other thread sees the data.” | `Thread.sleep()` does not establish happens-before. |
| “Printing to console automatically makes data visible.” | Do not use side effects like logging to replace a synchronization mechanism with a contract. |
| “All long/double fields are always atomic per JLS.” | Non-volatile variables have a specification exception; use volatile or synchronization if guarantees are needed. |
| “Final means the entire object is immutable.” | Final prevents reassigning the variable; the referenced object can still be mutable. |
| “Future only returns a result and is unrelated to the JMM.” | The executor/future contract has explicit happens-before relationships. |
| “A data race is only when two threads both write.” | A conflicting read and write not ordered by HB can also be a data race. |
| “Seeing no errors in testing means the code is safe.” | Data races can depend on JVM, CPU, optimizations, and execution scheduling; you must reason according to the JMM. |

## 12. Process for Choosing a Synchronization Mechanism

When designing shared state, answer in order:

1. **Is mutable state shared?** If not, prefer local data or immutable objects.
2. **Is a single read/write sufficient?** If only publishing an independent state like a stop flag or a snapshot reference, consider volatile.
3. **Are there read–modify–write operations or multi-field invariants?** Use an appropriate atomic for a single variable, or a shared lock for a group of state fields.
4. **Is there waiting, cancellation, or task coordination?** Use `ExecutorService`, `Future`, `BlockingQueue`, `CountDownLatch`, or concurrency APIs by contract instead of rolling your own flags and wait loops.
5. **How is the object published?** Explicitly specify volatile, same monitor, concurrent collection, future, or another safe mechanism.
6. **Is there one rule for all read/write paths?** A field protected by different locks or both volatile and modified without following a rule is hard to reason about.

Do not use `volatile` or `synchronized` just to “try to make the race go away.” Describe the invariant, identify the operations needing HB relationships, and choose the smallest mechanism that can be proven to satisfy the contract.

## 13. Self-Check Exercises

1. Two threads concurrently call `count++` on an `int` field. Explain the read–modify–write steps and why updates can be lost.
2. Change that field to `volatile int`. What improves? Why is there still no atomic increment?
3. Write an example with a `ready` flag and `message` data; add `volatile` to the flag and determine the required write/read ordering.
4. Write a counter using `synchronized`, `ReentrantLock`, and `AtomicInteger`. Compare the unit of state each mechanism protects.
5. Create a worker that writes a result and terminates; the main thread calls `join()`. Explain why the result can be read after join without needing the result variable to be volatile just for this transfer.
6. Submit a task to `ExecutorService`, get a `Future`, and call `get()`. Identify the happens-before edges among the submitting thread, the task, and the thread receiving the result.
7. Write a configuration class with final fields and publish it via volatile. Then try letting `this` escape in the constructor; explain which guarantee is affected.
8. Give an example where two fields must change together. Why are two separate `AtomicInteger` instances insufficient to protect the pair's invariant?

## References

- [Java Language Specification, Java SE 25 – Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html) — memory model, data races, happens-before, volatile, monitors, and final-field semantics.
- [Java Language Specification – §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4) — synchronization relationships and the data-race-free guarantee.
- [Java Language Specification – §17.7 Non-Atomic Treatment of double and long](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.7) — non-atomic read/write exception for non-volatile long/double.
- [Java SE 25 API – `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) and [`Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — memory relationships when submitting tasks and retrieving results.
- [Java SE API – `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — memory synchronization semantics of lock/unlock operations.
- [Java SE 25 API – `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — atomic update operations.
- [JSR 133: Java Memory Model and Thread Specification](https://www.cs.umd.edu/~pugh/java/memoryModel/jsr-133-faq.html) — background and explanation of the memory model standardized in Java 5.
