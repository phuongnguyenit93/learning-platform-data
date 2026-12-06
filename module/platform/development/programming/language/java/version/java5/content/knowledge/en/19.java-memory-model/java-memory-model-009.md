# Safe Object Publication Using Synchronization Mechanisms

## 1. What is safe object publication?

In a multi-threaded program, an object can be created in one thread and then handed off to another thread for use. **Object publication** is the action of making a reference to an object accessible to other threads, such as assigning it to a shared field, placing it into a shared collection, or passing it to a task in an executor.

**Safe object publication** guarantees that the receiving thread not only sees the reference, but also sees the state that was initialized before publication according to the rules of the Java Memory Model (JMM).

Java 5 introduced important foundations for the modern JMM, including `volatile`, `synchronized`, `Lock`, `AtomicReference`, and concurrency APIs. These mechanisms remain the foundation for designing Java applications today.

Example of a configuration object:

```java
final class AppConfig {
    final String endpoint;
    final int timeoutMillis;

    AppConfig(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}
```

An initializing thread creates `AppConfig`, then publishes the reference for other threads to use. If publication does not establish an appropriate synchronization relationship, a reading thread may observe the reference in a way not guaranteed by the JMM; with mutable objects, it can also observe state that is not yet fully visible.

Three questions must be distinguished:

1. **Has the object been created?** Has the constructor finished running yet?
2. **Has the other thread seen the reference?** Does passing the reference have an appropriate memory relationship?
3. **Are other threads allowed to modify it concurrently?** Safe publication does not automatically make a mutable object thread-safe.

The goal of this lesson is to understand and choose the right synchronization mechanism to publish objects, while identifying unsafe publication cases.

## 2. Foundation: happens-before in the Java Memory Model

The JMM defines **happens-before** (occurring before in memory order) to determine when one thread's write operations are guaranteed to be observable by another thread in the appropriate order.

If action A happens-before action B, the memory effects of A are guaranteed to be visible to B according to JMM rules. This relationship is not simply wall-clock time order; it is established by synchronization rules of the language and libraries.

Some important relationships:

| Mechanism | Happens-before relationship related to publication |
| --- | --- |
| `synchronized` monitor | Unlocking a monitor happens-before the next lock on the same monitor |
| `volatile` | A write to a volatile field happens-before a subsequent read of that field |
| `Lock` | `unlock()` happens-before the next successful `lock()` on the same lock |
| Class initialization | Completion of class initialization happens-before synchronized uses of the class according to class initialization rules |
| `Thread.start()` | All actions before `start()` happens-before actions in the new thread |
| `Thread.join()` | Actions in a terminating thread happens-before another thread detects that thread has terminated via `join()` |
| Executor/Future | Actions before submitting a task happens-before the task starts; actions inside the task happens-before the result is retrieved via `Future.get()` |
| Concurrent collection | Actions before placing an object into a concurrent structure happens-before actions accessing/retrieving that corresponding object under the API contract |

A safe publication can be visualized as follows:

```text
Luồng tạo                         Luồng sử dụng
-----------                       -------------
Tạo đối tượng
Gán các trường
Hoàn tất khởi tạo
      |
      |  Cơ chế đồng bộ
      |  tạo happens-before
      v
Công bố tham chiếu  ------------> Đọc tham chiếu
                                  Đọc trạng thái đã khởi tạo
```

**Key point:** there must be a synchronization path from the initialization operations to reading the reference or state in the receiving thread. Just because the writing thread ran earlier in the programmer's intuition does not mean another thread is guaranteed by the JMM to see all those writes.

## 3. Safe publication using `synchronized`

A direct approach is to use the same monitor for both writing the reference and reading the reference. When the creating thread unlocks the monitor, another thread locking that same monitor later will see the operations before the unlock.

```java
final class ConfigRegistry {
    private AppConfig config;

    public synchronized void publish(AppConfig newConfig) {
        config = newConfig;
    }

    public synchronized AppConfig get() {
        return config;
    }
}
```

Usage:

```java
ConfigRegistry registry = new ConfigRegistry();

// Luồng tạo
registry.publish(new AppConfig("https://api.example", 3000));

// Luồng đọc
AppConfig config = registry.get();
if (config != null) {
    System.out.println(config.endpoint);
}
```

In a multi-threaded application, calls to `publish` and `get` can happen on different threads. Both methods synchronize on the **same `registry` object**, so writing the reference in `publish` is published via the monitor to the read in `get`.

Notes:

- Both the write operation and the read operation must use the same monitor. Synchronizing only the setter while the getter reads the field directly does not establish the same guarantee.
- `synchronized` protects the code block and creates a memory relationship; it does not automatically make a returned object immutable.
- If `AppConfig` is mutable and another thread modifies its fields after obtaining the reference, those modifications need their own synchronization policy.
- A `synchronized (lock)` block can be used instead of a synchronized method, provided all threads use the same lock object and do not expose the lock for arbitrary use by external code.

### 3.1. Mistake: synchronizing only on write

```java
final class UnsafeRegistry {
    private AppConfig config;

    public synchronized void publish(AppConfig value) {
        config = value;
    }

    public AppConfig get() {
        return config; // Đọc không dùng cùng monitor
    }
}
```

The getter above has no matching monitor unlock/lock relationship with the setter. Assigning a field inside a synchronized method does not automatically make the field volatile and does not make all unsynchronized reads safe.

Fix this by synchronizing the getter on the same monitor, or choosing another suitable publication mechanism such as a volatile reference or `AtomicReference`.

## 4. Publishing using a `volatile` field

A `volatile` field creates a memory relationship between a write operation and a subsequent read of that same field. This is a concise way when publishing a reference, especially if the object's state does not change after publication.

```java
final class VolatileConfigHolder {
    private volatile AppConfig current;

    public void publish(AppConfig config) {
        current = config;
    }

    public AppConfig current() {
        return current;
    }
}
```

If the creating thread fully constructs `AppConfig` before assigning it to `current`, and a reading thread obtains the reference through a volatile read, the initialization operations before the volatile write are published according to the happens-before relationship.

Model:

```text
Luồng ghi                         Luồng đọc
-----------                       -----------
config.endpoint = ...
config.timeout = ...
current = config;  -- volatile --> observed = current;
                                  đọc config.endpoint
                                  đọc config.timeout
```

`volatile` fits **replacing a reference per publication**:

```java
holder.publish(new AppConfig("https://new.example", 5000));
AppConfig snapshot = holder.current();
```

Each volatile field read can see the latest reference according to volatile rules. If the reference still points to the old object, the reading thread continues using the old object; publishing a new version does not automatically update local variables read earlier.

### 4.1. `volatile` does not make inner fields automatically volatile

Suppose:

```java
final class MutableConfig {
    String endpoint;
    int timeoutMillis;
}

private volatile MutableConfig current;
```

Writing the reference `current = config` publishes initialization operations that occurred before the volatile write. However, if a thread later modifies `config.timeoutMillis` and another thread reads that field concurrently, that mutable field still needs an appropriate synchronization rule.

**Safe publication guarantees the initial state is published; it does not solve all future mutable accesses.**

If data only changes per version, an easy-to-reason-about design is to create a new immutable configuration object and replace the volatile reference, instead of mutating individual fields of an object in use by multiple threads.

## 5. Publishing using `Lock` and `ReentrantLock`

The `java.util.concurrent.locks.Lock` API provides an explicit locking mechanism. In terms of memory guarantees, a successful `unlock()` happens-before the next successful `lock()` on the same lock.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedConfigRegistry {
    private final Lock lock = new ReentrantLock();
    private AppConfig config;

    public void publish(AppConfig value) {
        lock.lock();
        try {
            config = value;
        } finally {
            lock.unlock();
        }
    }

    public AppConfig get() {
        lock.lock();
        try {
            return config;
        } finally {
            lock.unlock();
        }
    }
}
```

`finally` is essential to ensure the lock is released even if an exception occurs in the code block. Do not call `unlock()` if the thread does not hold the lock.

When using `Lock`:

- Use the same lock instance for operations that must coordinate.
- Pair locks and unlocks properly; place `unlock()` in `finally`.
- If using `tryLock()`, only access the protected data region when the lock was successfully acquired.
- Do not assume an arbitrary `Lock` automatically synchronizes all other fields; guarantees are tied to lock/unlock operations according to the contract.

`synchronized` is usually simpler when only a small critical section is needed. `Lock` is suitable when you need try-locking, timed waiting, `Condition` variables, or other coordination options.

## 6. Class initialization and the holder pattern

The JVM synchronizes the class initialization process. Completion of a class's initialization happens-before uses of that class guaranteed by class initialization rules. Therefore, **static initialization** is a natural safe publication mechanism for shared objects created in static initializers.

```java
public final class GlobalConfig {
    private static final AppConfig INSTANCE =
            new AppConfig("https://api.example", 3000);

    private GlobalConfig() {
    }

    public static AppConfig instance() {
        return INSTANCE;
    }
}
```

If a class only needs to create a single shared instance and does not require dynamic initialization configuration, this approach is simple and safe. The JVM is responsible for synchronizing class initialization.

A variant is the **initialization-on-demand holder**:

```java
public final class ConfigProvider {
    private ConfigProvider() {
    }

    private static class Holder {
        static final AppConfig INSTANCE =
                new AppConfig("https://api.example", 3000);
    }

    public static AppConfig instance() {
        return Holder.INSTANCE;
    }
}
```

The nested `Holder` class is only initialized when referenced for the first time; the class initialization mechanism guarantees safe creation and publication of `INSTANCE` without manually writing locks.

These patterns fit shared objects with application-wide lifecycles. If you need to swap configurations at runtime, have multiple instances per tenant, or have dependencies managed by a container, use an appropriate lifecycle management and publication mechanism instead of forcing every case into a singleton.

## 7. Semantics of `final` fields: useful, but does not replace all publication mechanisms

The Java Memory Model provides a special guarantee for **final fields**. If an object is properly initialized and `this` does not escape before the constructor completes, threads seeing the object can rely on initialization guarantees for its `final` fields.

```java
final class ImmutableEndpoint {
    private final String host;
    private final int port;

    ImmutableEndpoint(String host, int port) {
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
```

Designing with `final` fields has these benefits:

- State is assigned once in the constructor.
- The object is easy to understand and less prone to unintended modification.
- The JMM's final-field semantics help protect observing properly initialized values, even in some situations where the reference is passed without a conventional synchronization relationship.

However, **final-field semantics should not be used as a general replacement for safe publication**:

- It does not make non-final fields safely published state.
- It does not make post-constructor object modifications thread-safe.
- It does not guarantee other program operations are ordered as when using volatile, monitors, or locks.
- The object must not let `this` escape from the constructor before initialization completes.

Practical principle: prefer immutable objects with `final` fields, do not expose `this` while the constructor is running, and still use an explicit publication mechanism when sharing references across threads.

## 8. Publishing via `AtomicReference`

`AtomicReference<T>` provides atomic operations on a reference and corresponding memory guarantees. It is suitable when a reference needs to be published or replaced without explicit locking.

```java
import java.util.concurrent.atomic.AtomicReference;

final class AtomicConfigRegistry {
    private final AtomicReference<AppConfig> current =
            new AtomicReference<>();

    public void publish(AppConfig config) {
        current.set(config);
    }

    public AppConfig get() {
        return current.get();
    }

    public boolean publishIfAbsent(AppConfig config) {
        return current.compareAndSet(null, config);
    }
}
```

`set` and `get` have appropriate memory effects for publishing references; `compareAndSet` enables conditional updates as an atomic operation.

Notes:

- `AtomicReference` protects **the reference** and update operations on the reference.
- It does not make mutable fields of the object atomic or thread-safe.
- If multiple threads update the configuration concurrently, define a win/loss policy and avoid unintentionally overwriting newer versions.
- When compare-and-set or other atomic operations are not needed, a volatile field can be simpler.

Example of creating an immutable snapshot and publishing it:

```java
AppConfig next = new AppConfig("https://v2.example", 4000);
registry.publish(next);
```

Each time a new version is created, the object completes initialization before being placed into `AtomicReference`; reading threads obtain the reference via `get()` according to the memory mechanism of atomic variables.

## 9. Publishing via Executor and Future

Java 5 added `ExecutorService`, `Callable`, and `Future` to organize task execution. These APIs do not merely coordinate threads; they also define important memory relationships:

- Actions in the submitting thread **before submission** happens-before actions of the task.
- Actions performed in the task happens-before another thread successfully retrieving the result via `Future.get()`.

Example:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FuturePublicationDemo {
    public static void main(String[] args) throws Exception {
        AppConfig config = new AppConfig("https://api.example", 3000);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Callable<String> task = () ->
                    config.endpoint + ":" + config.timeoutMillis;

            Future<String> future = executor.submit(task);

            // get() chờ kết quả và nhận kết quả sau khi task hoàn tất.
            System.out.println(future.get());
        } finally {
            executor.shutdown();
        }
    }
}
```

The `config` object is created before submission. Actions before `submit` are published to the task according to ExecutorService's memory consistency contract.

If the task returns an object instead of a string, actions inside the task before completion are also published to the thread receiving the result via `Future.get()`. Even so, if after `get()` one thread continues modifying a mutable object while another thread reads it, separate synchronization is required for those subsequent accesses.

**Do not confuse `Future.get()` with a plain reference read operation:** it is a synchronization point waiting for completion with API-defined memory guarantees.

## 10. Publishing via concurrent collections and BlockingQueue

The concurrent data structures in `java.util.concurrent` provide memory contracts for transferring objects between threads. For example, actions before placing an object into a concurrent collection happens-before actions accessing or retrieving that object in another thread according to the collection's contract.

### 10.1. `ConcurrentHashMap`

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapPublicationDemo {
    public static void main(String[] args) {
        ConcurrentMap<String, AppConfig> configs =
                new ConcurrentHashMap<>();

        AppConfig config =
                new AppConfig("https://service.example", 2500);

        configs.put("service-A", config);

        AppConfig received = configs.get("service-A");
        System.out.println(received.endpoint);
    }
}
```

`put` publishes the object through the concurrent map; a `get` observes the corresponding mapping according to the `ConcurrentMap` contract.

That does not permit arbitrarily modifying `config` after placing it into the map without synchronization. Concurrent collections protect operations on the map structure and establish memory relationships for objects transferred through them; they do not automatically make values immutable.

### 10.2. `BlockingQueue`

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueuePublicationDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<AppConfig> queue = new ArrayBlockingQueue<>(10);

        AppConfig config = new AppConfig("https://worker.example", 1500);
        queue.put(config);

        AppConfig received = queue.take();
        System.out.println(received.endpoint);
    }
}
```

`BlockingQueue` fits the producer-consumer model: the producer creates and puts the object into the queue, and the consumer takes the object out. The memory consistency contract guarantees that actions before putting the object into the queue happens-before actions after another thread accesses/retrieves that object.

If the producer continues modifying the object after `put`, the consumer can read the same object concurrently. Hand off ownership, use immutable objects, or synchronize subsequent modifications.

## 11. Constructor escape: a bug that breaks even well-designed publication

Even when using volatile or synchronized at the location storing the reference, letting `this` escape **before the constructor finishes** can allow another thread to observe the object during initialization.

Unsafe example:

```java
import java.util.function.Consumer;

class EscapingService {
    private final String name;

    EscapingService(Consumer<EscapingService> registrar) {
        registrar.accept(this); // this thoát ra khi constructor chưa xong
        name = "worker";
    }

    String name() {
        return name;
    }
}
```

If `registrar` stores and publishes the reference to another thread, that thread can call `name()` before the constructor assigns `name`. Whether the registry synchronizes the reference cannot turn a registration occurring **before the final assignment in the constructor** into a completed action.

Common forms of `this` escape:

- Registering a listener or callback passing `this` right inside the constructor.
- Starting a thread or submitting a task using `this` before the constructor finishes.
- Assigning `this` to a static field or shared collection inside the constructor.
- Calling an overridable method from the constructor, causing the subclass to be used before initialization completes.

Fix: complete initialization first, and only then register or publish the object:

```java
final class Service {
    private final String name;

    Service() {
        name = "worker";
    }

    void register(Consumer<Service> registrar) {
        registrar.accept(this); // Gọi sau khi constructor đã hoàn tất
    }
}
```

In the fixed example, the caller can only call `register` after receiving a completely constructed instance. You still need to ensure `registrar` publishes the reference via a synchronization mechanism if the callback is used on another thread.

## 12. Double-checked locking in modern Java

An example frequently mentioned when studying object publication is **double-checked locking** (DCL). The old DCL pattern without `volatile` is unsafe. Since Java 5, the JMM redefined volatile semantics so that DCL can be implemented properly when the reference is declared volatile.

Valid example:

```java
public final class LazyConfig {
    private static volatile AppConfig instance;

    private LazyConfig() {
    }

    public static AppConfig getInstance() {
        AppConfig result = instance;

        if (result == null) {
            synchronized (LazyConfig.class) {
                result = instance;

                if (result == null) {
                    result = new AppConfig("https://api.example", 3000);
                    instance = result;
                }
            }
        }

        return result;
    }
}
```

Role of `volatile`:

- Prevents reference reads/writes from being optimized in ways that break the publication relationship DCL requires.
- Writing the reference after the object is initialized publishes the preceding initialization operations.
- A thread performing a volatile read sees the published reference and guaranteed initialized state.

DCL still makes code more complex. If special conditional lazy initialization is not required, the **initialization-on-demand holder** in section 6 is usually shorter and less risky. Do not copy DCL patterns without volatile from old documentation.

## 13. Choosing a publication mechanism by scenario

| Scenario | Mechanism to consider | What must be ensured |
| --- | --- | --- |
| Configuration created once, shared application-wide | Static initialization or holder pattern | Let the JVM guarantee class initialization |
| Configuration reference that can be replaced | `volatile` field | Write first, read via the same volatile field |
| Conditional reference updates needed | `AtomicReference` | Use `set/get/compareAndSet` according to update policy |
| Multiple read/write operations must jointly protect an invariant | `synchronized` or `Lock` | All related accesses go through the same lock |
| Sending an object to a background task | `ExecutorService.submit` and `Future.get` | Complete initialization before submit; consume result via Future |
| Passing objects between producer and consumer | `BlockingQueue` | Put and take via the same queue |
| Storing values by key for multiple threads | `ConcurrentHashMap` | Access mappings via the concurrent map |
| Configuration object unchanging after creation | `final` fields combined with explicit publication | Constructor does not let `this` escape early |

There is no single mechanism that fits every case. Start from **object ownership and lifecycle**:

- Who creates the object?
- Who is allowed to modify it?
- Which threads receive the reference?
- Is it necessary to see new versions?
- Does a group of operations need to be atomic?

If the object is immutable and published once, the design is usually simpler. If the object is mutable and modified concurrently by multiple threads, a complete synchronization protocol is needed for the entire state, not just for the reference.

## 14. Common mistakes

| Mistake | Why it is unsafe or unintended | How to handle |
| --- | --- | --- |
| Assigning to a normal field and reading from another thread | No happens-before relationship for that read/write | Use volatile, the same monitor, lock, or concurrency mechanism |
| Synchronizing only the setter, leaving the getter unsynchronized | Getter does not lock the same monitor, lacking the corresponding synchronization relationship | Synchronize both sides or use volatile |
| Using a volatile reference and mutating object fields arbitrarily | Volatile publishes the reference, does not automatically synchronize subsequent mutations | Use immutable objects or synchronize mutable state |
| Thinking final fields make the entire object thread-safe | Final semantics protect initialization of final fields conditionally, not all state | Combine immutable design with proper publication |
| Exposing `this` outside from a constructor | Another thread can see the object before initialization completes | Finish the constructor before registering/publishing |
| Using DCL while forgetting volatile | Lacks the guarantees required for the DCL pattern | Use volatile properly or the holder pattern |
| Using a concurrent map while modifying mutable values without synchronization | The map protects the mapping, not object contents after retrieval | Use immutable values or separate locking |
| Checking and then taking from a queue in two separate operations | State can change between the check and the take | Use an appropriate atomic operation such as poll/take |
| Assuming submitting a task means modifications after submit are also published | The relationship only covers actions before submit | Finalize data before submit or use other synchronization |
| Thinking an unmodifiable collection is a safe publication mechanism | The wrapper only blocks modification through the view, does not create happens-before | Use a synchronization mechanism for passing the reference |

## 15. Practice exercises

**Exercise 1 — Identify unsafe publication.** Create a class with a normal `AppConfig config` field, an assignment method on thread A, and a read method on thread B. Explain why there is no visibility guarantee solely from the execution order you expect. Fix it using `volatile`.

**Exercise 2 — Synchronize on the same monitor.** Write a registry with `publish` and `get` using `synchronized` on the same object. Then remove `synchronized` from the getter and explain which happens-before relationship is lost.

**Exercise 3 — Replacing configuration.** Use `AtomicReference<AppConfig>` to publish a new version. Try `compareAndSet` to allow initialization only the first time. Compare with a volatile field if you only need to replace the reference.

**Exercise 4 — Future.** Create a configuration object, submit a `Callable` reading it, and retrieve the result with `Future.get()`. Identify which actions occur before submit and which actions are published when `get` returns the result.

**Exercise 5 — Constructor escape.** Create a class that registers `this` into a callback right inside the constructor. Move the registration to a method called after creating the instance. Explain why using volatile in the registry cannot fix the wrong initialization order.

**Exercise 6 — Choosing a mechanism.** For four scenarios: singleton configuration, replaceable configuration, a registry with multiple operations needing an invariant, and a producer-consumer queue; choose respectively the holder pattern, volatile/AtomicReference, synchronized/Lock, and BlockingQueue. Explain the limitations of each choice.

## 16. Remember

- **Safe publication** ensures the receiving thread sees the reference along with its published initialized state under the JMM; the core is establishing a **happens-before** relationship.
- Use the same monitor with `synchronized`, the same `Lock`, or write/read the same `volatile` field to publish references under the proper memory contract.
- Static initialization, the holder pattern, `AtomicReference`, Executor/Future, concurrent collections, and BlockingQueue all provide publication mechanisms with clear memory rules.
- Design immutable objects with `final` fields, let constructors finish before publishing, and **do not let `this` escape** during initialization.
- Safely publishing initial state **does not mean** a mutable object becomes thread-safe; subsequent writes/reads still require a synchronization protocol.
- Choose the mechanism based on lifecycle, ownership, and access pattern; do not use volatile, atomics, or concurrent collections as a universal solution for every race condition.
