# Read and Write Semantics of volatile Fields

## 1. Why Understand volatile?

In a single-threaded program, we usually read statements in the order they are written in the source code. When multiple threads access data concurrently, the compiler and processor may perform optimizations or reorder operations while preserving single-threaded behavior. Without an appropriate synchronization relationship, one thread may fail to observe updates performed by another thread.

Since Java 5, the **Java Memory Model (JMM)** specifies how reads, writes, and synchronization operations across threads produce observable behavior. The **`volatile`** keyword is a fundamental synchronization mechanism of the JMM for fields:

- A **volatile write** creates a synchronization relationship with subsequent volatile reads of the same field.
- That relationship establishes **happens-before**, allowing writes performed before publication to be seen by a reading thread after receiving the signal.
- Individual reads and writes of a volatile field are atomic under Java's contract.
- Volatile does not turn a sequence of operations like `count++` into an atomic operation; nor does it replace all needs for locking.

This lesson belongs to the **Memory Model** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on the read and write semantics of volatile fields that still apply in modern Java, how to use them to publish state and data, and the limitations to recognize when designing multithreaded programs.

## 2. Which Fields Does volatile Apply To?

`volatile` is a modifier for a **field** (an instance field or a static field):

~~~java
class WorkerState {
    private volatile boolean running = true;
    private static volatile int activeWorkers;
}
~~~

- `running` is a volatile field specific to each `WorkerState` object.
- `activeWorkers` is a shared volatile field at the class level.
- When multiple threads access the same volatile field on the same object (or the same static field), the synchronization rules of the JMM take effect.

Local variables, method parameters, or loop variables cannot be declared volatile:

~~~java
class InvalidExample {
    // Không hợp lệ:
    // void work() {
    //     volatile int local = 0;
    // }
}
~~~

A field also cannot be both `final` and `volatile`. `final` describes assigning a value once according to Java's rules; `volatile` describes synchronized read/write semantics for a field that can be updated.

`volatile` is not a separate data type. A field still has type `boolean`, `int`, a reference type, or other types permitted by Java; this modifier adds access semantics to the field.

## 3. The synchronizes-with and happens-before Relationships

The core rule of the JMM is:

**A write to a volatile field synchronizes-with every subsequent read of that same field in synchronization order.**

The `synchronizes-with` relationship produces a **happens-before** relationship. If action A happens-before action B, the effects of A are guaranteed to be visible according to memory rules when B executes.

Example:

~~~java
class Signal {
    int data;
    volatile boolean ready;
}

// Luồng ghi:
signal.data = 42;
signal.ready = true;

// Luồng đọc:
if (signal.ready) {
    System.out.println(signal.data);
}
~~~

If the reading thread observes `signal.ready == true` from the writing thread's write of `true`, then writing `data = 42` occurred before the volatile write `ready = true`; that volatile write synchronizes-with reading `ready`; reading `ready` occurred before reading `data` in the reading thread.

The relationships connect as follows:

~~~text
Luồng ghi:
data = 42
    |
    v
ready = true  ------------------+
    |                           |
    | program order             | synchronizes-with
    |                           v
    |                      đọc ready == true
    |                           |
    |                           | program order
    |                           v
    +----------------------> đọc data
                         happens-before
~~~

Therefore, if the `if` branch is executed after reading `ready == true`, the reading thread must see the value of `data` written before the volatile write that published the signal.

### Practical Meaning

A volatile field is often used as a **state publication point**:

1. The producer thread finishes preparing the data.
2. That thread performs a volatile write to signal that the data is ready.
3. The consumer thread performs a volatile read and sees the signal.
4. The consumer thread reads the published data.

There is no need to make every data field volatile if they are written before the publishing write and only read after the corresponding volatile read. However, data modifications occurring **after** publication still require a separate synchronization mechanism.

## 4. Runnable Example: Thread Stop Flag

A classic scenario is one thread needing to ask another thread to terminate a loop. The shared flag field must have appropriate read/write semantics:

~~~java
public class VolatileStopDemo {

    private static volatile boolean running = true;

    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(new Runnable() {
            public void run() {
                while (running) {
                    // Thực hiện một phần công việc ngắn.
                }
                System.out.println("Worker đã nhận tín hiệu dừng");
            }
        });

        worker.start();

        Thread.sleep(100);
        running = false;

        worker.join();
        System.out.println("Main kết thúc");
    }
}
~~~

`running` is a static volatile field, so the write of `false` from the main thread is synchronized with the subsequent volatile read by the worker. The worker is not allowed to keep using a stale `true` value indefinitely merely because the compiler optimizes the loop.

`join()` makes the main thread wait for the worker to finish; after `join()` returns, the worker's operations occurring before thread termination also happen-before subsequent operations in the main thread.

### Limitations of Busy-Wait Loops

The example above only illustrates volatile flag semantics. An empty loop can consume CPU continuously. In real applications:

- If a worker is waiting for a task, consider `BlockingQueue`, `Condition`, `CountDownLatch`, or an appropriate waiting mechanism.
- If a worker is in a blocking operation that supports interruption, you can use `Thread.interrupt()` and handle `InterruptedException` per the contract.
- Volatile only solves state publication; it does not put a thread to sleep or wake up a blocked thread.

Design thread lifecycles using cooperative signaling, interruption, and modern synchronization constructs.

## 5. volatile Guarantees Visibility, Not Locking

Suppose a thread writes a volatile field:

~~~java
class Configuration {
    volatile String endpoint;

    void update() {
        endpoint = "https://service.example";
    }
}
~~~

Another thread reading `endpoint` will observe the published value according to volatile rules. However, volatile **does not lock** a code region between two operations and does not prevent other threads from running concurrently.

Differences:

| Property | volatile | synchronized |
|---|---|---|
| Publication/visibility of field updates | Yes, per volatile relationship | Yes, via unlock/lock on the same monitor |
| Creates happens-before relationship | Volatile write → subsequent volatile read of the same field | Monitor unlock → subsequent monitor lock on the same monitor |
| Individual field read/write | Atomic according to field type | Serialized by monitor inside the locked region |
| Protects multi-step operation sequences | Not automatically | Yes if the entire sequence uses the same lock |
| Can block waiting for a lock | No | Yes |
| Use for a simple status flag | Usually suitable | Can be suitable but may be heavier than needed |
| Use for multi-field invariants | Insufficient without an additional protocol | Suitable when all related accesses follow the same lock |

Example of updating two fields that must remain consistent:

~~~java
class Account {
    private int balance;
    private int transactionCount;

    public synchronized void deposit(int amount) {
        balance += amount;
        transactionCount++;
    }

    public synchronized int getBalance() {
        return balance;
    }

    public synchronized int getTransactionCount() {
        return transactionCount;
    }
}
~~~

The two fields form a related business state. If each field were merely declared volatile, a reader could still observe a combination of values that does not represent a complete update. A shared lock ensures updates and reads follow the same protocol.

`volatile` is suitable when an independent field is read/written, or when it acts as a publication signal for prepared data. When a multi-step invariant is needed, a lock or an appropriate atomic mechanism is required.

## 6. Why Does volatile Not Make count++ Atomic?

The `count++` operation looks like a single statement, but semantically it is a sequence of operations:

1. Read the current value of `count`.
2. Compute the new value by adding one.
3. Write the new value back.

If two threads execute concurrently, both can read the same old value and overwrite each other's result.

~~~java
class Counter {
    volatile int count;

    void increment() {
        count++;
    }
}
~~~

Even though `count` is volatile, `increment()` is still not an atomic read-modify-write operation.

One possible execution schedule:

~~~text
Giá trị ban đầu: count = 5

Luồng A                         Luồng B
-------                         -------
đọc count -> 5
                                đọc count -> 5
tính 6
                                tính 6
ghi count = 6
                                ghi count = 6

Kết quả cuối: 6
Số lần tăng mong đợi: 2
~~~

One increment was lost. Volatile guarantees the semantics of individual reads and writes, not combining them into a single transaction.

### Fixing with synchronized

~~~java
class SynchronizedCounter {
    private int count;

    public synchronized void increment() {
        count++;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

Both the increment and read operations use the same object monitor. Calls to `increment()` are serialized; two threads cannot concurrently read and overwrite inside the update region.

### Fixing with AtomicInteger

`AtomicInteger` belongs to `java.util.concurrent.atomic`, introduced in Java 5, and remains the standard choice for an atomic counter:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public void increment() {
        count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
~~~

`incrementAndGet()` performs an atomic update. If the requirement is only counting or atomically updating a single value, an atomic class usually expresses intent more clearly than combining volatile and retry logic yourself.

## 7. volatile Guarantees Atomicity for Single Reads/Writes

The JMM guarantees that a single volatile read or write is atomic. That applies to:

- Primitive types such as `boolean`, `int`, `long`, `double`.
- Object references.
- Reading/writing a volatile field as a single unit, without observing a torn value broken into smaller parts.

In particular, `long` and `double` can have different atomicity rules from non-volatile fields in the Java specification; **a volatile `long` or `double` field is guaranteed to be read/written atomically**.

~~~java
class Measurement {
    private volatile long latestTimestamp;
    private volatile double latestValue;

    public void publish(long timestamp, double value) {
        latestTimestamp = timestamp;
        latestValue = value;
    }
}
~~~

However, this example **does not guarantee that the two fields are updated as an atomic pair**. A reading thread may read `latestTimestamp` from a new update and `latestValue` from a different point in time. If two values must be mutually consistent, publish an immutable object through a single volatile field or use a lock.

### Atomicity Differs from Visibility and Ordering

| Concept | Question | How Does volatile Help? |
|---|---|---|
| Atomicity | Can a single operation be observed partially? | Guarantees individual reads/writes of the volatile field are atomic |
| Visibility | Do other threads see published updates? | A volatile write synchronizes-with subsequent volatile reads of the same field |
| Ordering | Can prior/subsequent operations be observed out of order? | Creates happens-before relationships and corresponding ordering constraints |

Do not infer that a volatile field makes **every computation using that field** atomic. Only the individual read or write of the field is guaranteed under volatile semantics.

## 8. Safe Object Publication via a volatile Reference

A volatile field can be used to publish an already initialized object to other threads:

~~~java
final class AppConfig {
    private final String endpoint;
    private final int timeoutSeconds;

    AppConfig(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }

    String getEndpoint() {
        return endpoint;
    }

    int getTimeoutSeconds() {
        return timeoutSeconds;
    }
}

class ConfigHolder {
    private volatile AppConfig current;

    public void reload() {
        AppConfig next =
            new AppConfig("https://api.example", 15);
        current = next;
    }

    public AppConfig current() {
        return current;
    }
}
~~~

The updating thread creates the object first and then writes the reference into `current`. The reading thread obtains the reference from the volatile field. If it reads the published reference, the initialization operations that occurred before the volatile write are guaranteed to be visible through the happens-before relationship.

This design is clearer than updating multiple separate mutable fields without a synchronization protocol.

### Using a Snapshot in the Reading Thread

~~~java
AppConfig snapshot = holder.current();

if (snapshot != null) {
    sendRequest(
        snapshot.getEndpoint(),
        snapshot.getTimeoutSeconds()
    );
}
~~~

Taking a snapshot into a local variable ensures both the operation using the endpoint and the timeout refer to the same configuration object. If `holder.current()` is read multiple times within one long expression, a reload could cause each read to receive a different version.

### A volatile Reference Does Not Make a Mutable Object Automatically Safe

Suppose:

~~~java
class MutableSettings {
    int timeout;
    String endpoint;
}

class SettingsHolder {
    volatile MutableSettings current;
}
~~~

Writing `current = settings` and then reading `current` publishes the initialization operations that occurred before the volatile write. However, if a thread **modifies `settings.timeout` after it has been published**, that modification is not automatically synchronized simply because the `current` reference is volatile.

To keep data easy to reason about:

- Prefer immutable configuration objects.
- Construct a complete object and replace the entire volatile reference.
- If the object needs to modify its contents after publication, use a lock, separate volatile fields, or an appropriate synchronization mechanism for those modifications themselves.

**Volatile protects the access semantics of the reference field, not turning the entire object graph into volatile data.**

## 9. Double-Checked Locking and volatile

An application may need lazy initialization of a shared object. The double-checked locking pattern is only correct when the shared reference is declared volatile:

~~~java
public final class ServiceRegistry {

    private static volatile ServiceRegistry instance;

    private ServiceRegistry() {
    }

    public static ServiceRegistry getInstance() {
        ServiceRegistry result = instance;

        if (result == null) {
            synchronized (ServiceRegistry.class) {
                result = instance;
                if (result == null) {
                    result = new ServiceRegistry();
                    instance = result;
                }
            }
        }

        return result;
    }
}
~~~

Here:

1. The read of `instance` outside the lock is a volatile read.
2. If not yet initialized, the thread enters synchronized and checks again under the lock.
3. One thread constructs the object and writes the reference into the volatile `instance`.
4. Subsequent threads performing volatile reads observe the published reference along with initialization operations before that write.

Since Java 5, the JMM defines sufficient semantics for the double-checked locking pattern with a volatile field to work correctly. If `volatile` is omitted, the check outside the lock lacks the same safe publication guarantee.

### Should This Pattern Be Used for Every Singleton?

No. For a simple singleton, initialization-on-demand holder is usually shorter and easier to verify:

~~~java
public final class ServiceRegistry {

    private ServiceRegistry() {
    }

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Class initialization is synchronized by the JVM according to its own JMM rules. This example does not need a volatile field to publish the instance. Double-checked locking is useful for understanding volatile and lazy initialization; choose the simpler pattern if there is no specific reason to control initialization.

## 10. volatile on Arrays: The Reference and Elements Are Two Different Things

Java allows declaring a volatile array reference field:

~~~java
class SampleBuffer {
    private volatile int[] values = new int[10];

    public void replace(int[] next) {
        values = next;
    }
}
~~~

Writing `values = next` is a volatile write to the **array reference**. Reading `values` is a volatile read of the reference.

However, the following operations are not volatile accesses:

~~~java
values[0] = 10;
int first = values[0];
~~~

`values[0]` is an array element, not a separate volatile field. Declaring `volatile int[] values` does not make every `int` element inside the array volatile.

If threads need to update elements concurrently, a separate synchronization mechanism must be used, such as locks, atomic arrays, or a suitable immutable snapshot replacement design. Merely replacing the array reference when publishing a new version does not solve element modifications on the same shared array.

## 11. volatile Does Not Replace High-Level Synchronization Constructs

Modern Java provides many abstractions in `java.util.concurrent` to express synchronization goals more clearly:

| Need | Suitable Tool | Why |
|---|---|---|
| Publish a simple state | `volatile` field | Concise for independent reads/writes |
| Atomic increment/decrement counter | `AtomicInteger`, `AtomicLong` | Provides atomic read-modify-write operations |
| Update multiple fields as a transaction | `synchronized` or `Lock` | Protects shared invariants |
| Multiple threads waiting on a condition | `Condition`, `BlockingQueue`, `CountDownLatch` | Supports waiting/signaling by contract |
| Publish a new immutable configuration | `volatile` reference | Swaps an initialized snapshot |
| Multiple states and complex coordination | High-level concurrency abstractions | Avoids building hard-to-verify memory protocols yourself |

Example using `AtomicBoolean` for state requiring an atomic compare-and-set operation:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

class OneTimeJob {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startOnce() {
        return started.compareAndSet(false, true);
    }
}
~~~

If only `volatile boolean started` were used with `if (!started) started = true`, two threads could still both see `false` and both start the job. `compareAndSet` combines checking and updating into a single atomic operation.

Volatile is an important foundation, yet **choosing an abstraction matching the business operation to be guaranteed** makes code easier to understand and safer.

## 12. Common Misconceptions

| Misconception | Reality | How to Handle |
|---|---|---|
| Declaring volatile makes all operations on the object thread-safe | Only the volatile field is accessed with volatile semantics | Synchronize separately for other mutable fields |
| `volatile count++` does not lose updates | `++` is read-modify-write, not atomic | Use atomic or a lock |
| volatile automatically locks out other threads | There is no mutual exclusion | Use `synchronized` or `Lock` when mutual exclusion is needed |
| volatile on an array makes elements volatile | Only the array reference is volatile | Synchronize elements or use a specialized structure |
| Reading any volatile lets you see all updates | The synchronizes-with relationship is tied to matching volatile writes/reads and synchronization order | Identify the exact publishing field and happens-before path |
| `static volatile` applies to every instance field | It is simply a shared class-level static field | Identify the exact shared variable |
| `volatile final` is the safest field declaration | The two modifiers cannot be combined on the same field | Use `final` for immutable state or `volatile` for an updated reference |
| volatile makes algorithms faster | Not guaranteed; depends on contention and architecture | Measure performance; choose the semantically right mechanism |

### Do Not Use sleep to Replace Synchronization

`Thread.sleep(...)` only pauses the calling thread; it **does not establish a happens-before relationship** between threads and does not guarantee that data is published. If a program “runs correctly” only because it slept for some duration, that is not proof of memory correctness.

Use volatile, monitors, locks, or an appropriate synchronization construct to establish relationships defined by the JMM.

## 13. Practical Example: Publishing a Configuration Snapshot

Problem: a system reads connection configuration across multiple threads. One thread can load a new configuration version; request-handling threads need to use a consistent snapshot for each request.

~~~java
public final class ConfigSnapshotDemo {

    static final class Config {
        private final String endpoint;
        private final int timeoutMillis;

        Config(String endpoint, int timeoutMillis) {
            if (endpoint == null || timeoutMillis <= 0) {
                throw new IllegalArgumentException("Cấu hình không hợp lệ");
            }
            this.endpoint = endpoint;
            this.timeoutMillis = timeoutMillis;
        }

        String getEndpoint() {
            return endpoint;
        }

        int getTimeoutMillis() {
            return timeoutMillis;
        }
    }

    static final class ConfigStore {
        private volatile Config current;

        ConfigStore(Config initial) {
            current = initial;
        }

        void reload(String endpoint, int timeoutMillis) {
            Config next = new Config(endpoint, timeoutMillis);
            current = next;
        }

        Config snapshot() {
            return current;
        }
    }

    public static void main(String[] args) {
        ConfigStore store = new ConfigStore(
            new Config("https://old.example", 1000)
        );

        store.reload("https://new.example", 2000);

        Config requestConfig = store.snapshot();

        System.out.println(requestConfig.getEndpoint());
        System.out.println(requestConfig.getTimeoutMillis());
    }
}
~~~

In the example:

- `Config` is immutable: `private final` fields, no setters.
- `reload` creates the complete object before writing to `current`.
- `current` is volatile, so a read after seeing the new reference can observe initialization values written before publication.
- `snapshot()` reads the field once; the request holds the same configuration object for the entire processing.

When multiple threads call `reload`, the last operation writing to `current` determines the active snapshot. If reloads must follow version order or must not overwrite one another, additional coordination rules are needed; volatile only guarantees publication semantics, not business policy.

## 14. Self-Check Exercises

### Exercise 1 — Thread Stop Flag

A `boolean running` field is read inside a worker's loop and changed from `true` to `false` by the main thread. Why should it be declared `volatile` if no lock is used?

**Answer:** the volatile write of `false` synchronizes-with subsequent volatile reads of the same field. The worker can observe the stop signal per the JMM, instead of depending on optimizations or caching stale values. This does not make a busy-wait loop CPU-efficient; choose an appropriate waiting mechanism if the worker is not performing continuous work.

### Exercise 2 — Is volatile Enough for a Counter?

~~~java
volatile int total = 0;

void add() {
    total++;
}
~~~

If two threads each call `add()` once, is `total == 2` guaranteed?

**Answer:** No. `total++` consists of read, add, and write; both threads can read `0`, both compute `1`, and both write `1`. Use `AtomicInteger.incrementAndGet()` or protect the method with the same lock.

### Exercise 3 — happens-before

Thread A executes `data = 100; ready = true;`, where `ready` is volatile. Thread B executes `if (ready) { use(data); }`. If B reads `ready == true` from A's write, what is guaranteed?

**Answer:** `data = 100` happens-before the volatile write `ready = true`; that write synchronizes-with the corresponding read of `ready`; that read happens-before `use(data)`. By transitivity of happens-before, the write to `data` is published to the subsequent read.

### Exercise 4 — volatile Reference and a Mutable Object

A `volatile Settings current` field points to an object with an `int timeout` field. After publishing `current`, one thread modifies `current.timeout = 500`. Is another thread that only reads `current` via volatile guaranteed to see the new timeout modification?

**Answer:** There is no guarantee solely from reading the volatile reference. Writing the reference publishes operations that occurred before it; changing `timeout` after publication requires a separate synchronization mechanism. Prefer immutable objects and replace snapshots via a volatile reference.

### Exercise 5 — Volatile Field on an Array

~~~java
volatile int[] values = new int[4];
~~~

Do `values = new int[4]` and `values[0] = 10` have the same volatile semantics?

**Answer:** No. Assigning `values = ...` is a volatile write to the array reference. Assigning `values[0] = 10` is an ordinary array element write and does not become volatile.

### Exercise 6 — Choosing a Synchronization Mechanism

Choose the appropriate mechanism:

- A. One thread publishes the `ready` state, multiple threads read it.
- B. Multiple threads increment the same counter.
- C. An operation updating `balance` and `transactionCount` must be consistent.
- D. Multiple workers wait for work to appear in a queue.

**Suggested answer:** A uses a volatile flag if the protocol only needs state publication; B uses `AtomicInteger` or a lock; C uses `synchronized`/`Lock` to protect the invariant; D uses `BlockingQueue` instead of writing a polling loop yourself.

## 15. Key Takeaways for Modern Java

**A volatile write and a subsequent volatile read on the same field create a synchronizes-with relationship, thereby establishing happens-before.** This is the basis for publishing prepared state or data to other threads. An individual volatile read/write is atomic, while operation sequences such as `count++`, check-then-update, or updating multiple fields still require an appropriate coordination mechanism.

Use volatile for status flags, immutable snapshot references, and independent fields with clear read/write protocols. Use `AtomicInteger`/`AtomicBoolean` for atomic operations, `synchronized` or `Lock` for multi-step invariants, and `java.util.concurrent` constructs when threads need to wait or coordinate. Always distinguish a **volatile field** from mutable state inside the object that field references.
