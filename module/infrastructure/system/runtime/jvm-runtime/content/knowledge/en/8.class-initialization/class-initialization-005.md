# Class Initialization Locking Under Concurrent Thread Access

When multiple threads first use a class concurrently, the JVM must ensure that the class's static initialization runs only once and that other threads only proceed to use the class after initialization has completed successfully. The JVM achieves this via an internal synchronization mechanism attached to each class or interface, commonly referred to as the **initialization lock**.

This lock is part of the class initialization protocol in the JVM. It protects the initialization state, coordinates contending threads, and ensures that static values established during initialization are visible to threads using the class afterward. Understanding this mechanism explains why a thread may block on the first static call, why a static initializer should not wait on work that depends back on the same class, and why circular dependencies between two classes can cause deadlock.

## Objectives

After this lesson, you will be able to:

- Explain why the JVM needs to synchronize the initialization process of a class.
- Describe initialization states and how the JVM handles concurrent access from multiple threads.
- Distinguish recursive access from the initializing thread itself versus access from another thread.
- Explain visibility of static data after successful initialization.
- Identify initialization failure errors, deadlocks caused by circular dependencies, and indicators in thread dumps.
- Apply safe and diagnosable static initializer design practices.

## 1. Why Does Class Initialization Need Its Own Lock?

A class can contain static fields, field initializer expressions, and static blocks:

~~~java
public class DatabaseConfig {
    static final String URL = System.getProperty("db.url");
    static final ConnectionPool POOL = createPool(URL);

    static {
        System.out.println("DatabaseConfig initialized");
    }

    private static ConnectionPool createPool(String url) {
        return new ConnectionPool(url);
    }
}
~~~

The first time a thread performs an active action such as invoking a static method or accessing a non-constant static field, the JVM may need to initialize the class. Meanwhile, another thread may perform the same action concurrently.

If both threads executed static assignments simultaneously, they could create two connection pools, overwrite each other's data, or observe partially initialized state. The JVM needs a protocol to guarantee:

- Only one thread performs the class initialization process at a time.
- Other threads wait for the outcome of the ongoing initialization.
- When initialization succeeds, all threads continuing to use the class see the established state.
- If initialization fails, the JVM records the error state and does not silently re-run the initializer as a fresh initialization attempt.

That is the role of the initialization lock.

## 2. How Is the Initialization Lock Attached to a Class?

Each class or interface has an initialization state and an internal lock that the JVM uses to coordinate the process. This lock belongs to the class identity within a JVM, meaning the class defined by a specific class loader.

This implies:

- Two threads using the same `Class` object share the same initialization state of that class.
- Two different class loaders can define two distinct classes even if their binary names are identical. Each class has its own initialization state and lock.
- The initialization lock is an internal JVM mechanism; Java programs have no API to acquire or release this lock directly.

### 2.1. The Initialization Lock Is Not the Class Object's Monitor

Do not confuse the initialization lock with the monitor obtainable via:

~~~java
synchronized (DatabaseConfig.class) {
    // Application-initiated synchronization
}
~~~

The `synchronized` block above locks the monitor of the `Class` object accessible to the application. The JVM uses a separate internal lock for the initialization protocol. The specification does not require these two locks to be the same object.

Similarly, a `static synchronized` method synchronizes on the `Class` object, but that does not mean it holds the initialization lock. These are two synchronization mechanisms with different purposes and lifecycles.

### 2.2. Class Initialization States

To understand multithreaded behavior, initialization state can be modeled as four states:

| State | Meaning |
|---|---|
| Uninitialized | The class has been loaded and linked as needed, but initialization has not started |
| Being initialized | A thread has been recorded as the thread performing initialization |
| Initialized | The initialization process completed normally |
| Erroneous | The initialization process ended abnormally and the class is marked erroneous |

This state is attached to the class, not to individual threads calling methods. Thus, once the class is initialized successfully, other threads do not re-run static initializers when continuing to use the class.

### 2.3. Which Actions Can Trigger Initialization?

Before analyzing thread contention, you need to know which actions actually require the JVM to initialize a class. Under Java rules, common active actions include:

- Creating an instance using the `new` operator.
- Invoking a static method declared by the class.
- Reading or writing a static field declared by the class, if that field is not a constant variable.
- Certain reflection operations requiring class initialization, such as `Class.forName(name)` with default initialization mode.

Using a class literal such as `SomeType.class` or merely checking a type with `instanceof` does not itself initialize the class under active use rules. Reading a constant variable also does not trigger initialization of the class declaring that constant.

If multiple threads concurrently perform one of these active actions before the class is initialized, they enter the JVM's initialization protocol.

## 3. How Does the JVM Handle Contending Threads?

The JVM specification describes a protocol based on the initialization lock. It can be summarized in the following steps:

1. A thread wishing to initialize a class acquires that class's initialization lock.
2. The JVM checks the current state.
3. If the class is already initialized, the thread releases the lock and proceeds.
4. If the class is currently being initialized by this same thread, the recursive active use request completes normally without waiting; the class state remains being initialized until the outer initializer finishes.
5. If another thread is initializing the class, the current thread waits until notified and then re-checks the state.
6. If the class is uninitialized, the JVM records the current thread as the initializing thread, transitions the state to being initialized, and releases the lock.
7. The JVM performs required initialization steps, including the superclass and interfaces with default methods per Java rules, and then runs the class initializer if present.
8. Upon normal completion, the JVM records the initialized state and wakes up waiting threads.
9. If an error occurs, the JVM records the erroneous state and also wakes up waiting threads so they can handle the new state.

The key point is that the JVM does not need to hold the initialization lock for the entire duration of running static initializer code. The JVM records the state and the owning thread of the initialization process, then executes the initializer according to the protocol. Other threads wait for the initialization outcome via the class's state.

### 3.1. The First Thread Starts Initialization

Suppose `Thread-A` is the first thread to call:

~~~java
DatabaseConfig.connect();
~~~

If `DatabaseConfig` is not yet initialized, `Thread-A` is recorded as the initializing thread. It performs the class initialization steps and executes the code in the class initializer (typically the special `<clinit>` method).

During that time, if `Thread-B` also calls `DatabaseConfig.connect()`, the JVM sees that the class is being initialized by `Thread-A`. `Thread-B` must wait for the outcome of that process.

### 3.2. Waiting Threads Proceed Only After an Outcome

If `Thread-A` initializes successfully, the JVM marks the class as initialized and wakes up waiting threads. `Thread-B` re-checks the state, sees that the class is initialized, and then proceeds with its call.

Static initializer code runs only once for that class. Subsequent calls to static methods do not re-run the static block.

~~~text
Thread-A                         Thread-B
   |                                |
   | active use DatabaseConfig      | active use DatabaseConfig
   v                                v
Uninitialized                  Check state
   |                                |
Selected to initialize         Sees A is initializing
   |                                |
Run <clinit>                   Wait for result
   |
Completed successfully
   |
Mark initialized
   |
Wake B ---------------------------->|
                                    |
                               Re-check state
                                    |
                               Continue using class
~~~

The order of application instructions after the two threads resume may vary. What the JVM guarantees is that class initialization has completed before the threads proceed to use the class under this protocol.

## 4. Example of Two Threads Accessing a Class for the First Time

The following example uses `CountDownLatch` to make two threads start nearly simultaneously. Class `Shared` is only initialized when a thread calls `Shared.ping()`.

~~~java
import java.util.concurrent.CountDownLatch;

public class ClassInitRace {
    static final class Shared {
        static {
            System.out.println("init start: " +
                    Thread.currentThread().getName());
            pause();
            System.out.println("init end: " +
                    Thread.currentThread().getName());
        }

        static void ping() {
            System.out.println("ping: " +
                    Thread.currentThread().getName());
        }

        private static void pause() {
            try {
                Thread.sleep(700);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new ExceptionInInitializerError(e);
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Runnable task = () -> {
            ready.countDown();
            try {
                start.await();
                Shared.ping();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };

        Thread first = new Thread(task, "worker-A");
        Thread second = new Thread(task, "worker-B");
        first.start();
        second.start();

        ready.await();
        start.countDown();
        first.join();
        second.join();
    }
}
~~~

One possible observable output:

~~~text
init start: worker-A
init end: worker-A
ping: worker-A
ping: worker-B
~~~

`worker-B` could be the thread executing the initializer instead of `worker-A`. The two `ping` lines could also swap order. However, `init start` and `init end` appear only once because `Shared` is initialized only once within the current class loader.

The pause in the example makes the race window easier to observe. In real applications, static initializers generally should not perform slow work such as network waits or sleeping.

## 5. Recursive Access from the Initializing Thread Itself

A special case occurs when code inside an initializer calls back into a method or accesses data of the same class. The thread performing initialization must not wait for itself. The JVM recognizes the recursive request and allows the thread to proceed.

This prevents self-deadlock, but can cause code to observe partially initialized state.

~~~java
public class RecursiveInit {
    static int first = readSecond();
    static int second = 42;

    static int readSecond() {
        return second;
    }

    public static void main(String[] args) {
        System.out.println("first = " + first);
        System.out.println("second = " + second);
    }
}
~~~

When `RecursiveInit` is initialized:

1. The JVM has prepared both `first` and `second` with default value `0`.
2. Initializing `first` calls `readSecond()`.
3. `readSecond()` reads `second` while the same thread is still performing initialization of `RecursiveInit`.
4. The recursive initialization request does not block the thread; `second` has not yet been assigned `42`, so `readSecond()` returns `0`.
5. `first` receives `0`, and only afterward does `second = 42` run.

Output:

~~~text
first = 0
second = 42
~~~

This is why static initializers should avoid calling methods that may read static state that has not yet been set up. The locking mechanism ensures only one thread initializes, but it cannot automatically fix ordering bugs or data dependencies within the initializer.

## 6. Successful Initialization and Cross-Thread Visibility

An important goal of the initialization protocol is ensuring that threads using a class after initialization see the state established by the initializer.

Example:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public class RuntimeRegistry {
    static final Map<String, String> VALUES;

    static {
        Map<String, String> values = new HashMap<>();
        values.put("mode", "production");
        values.put("region", "ap-southeast");
        VALUES = Collections.unmodifiableMap(values);
    }
}
~~~

When initialization completes normally, other threads accessing `RuntimeRegistry.VALUES` will see the reference and contents established during initialization. The JVM's synchronization mechanism provides the necessary guarantees for publishing class state after initialization.

This does not mean all static data is automatically thread-safe afterward. If the application continues modifying a mutable `HashMap` after the class has initialized, concurrent reads/writes still require proper synchronization mechanisms. The initialization guarantee applies to publishing the state established during initialization; it does not replace synchronization rules for later mutations.

### 6.1. Initialization-on-Demand Holder Idiom

A nested class can be used to defer singleton initialization until first access:

~~~java
public class ServiceLocator {
    private ServiceLocator() { }

    private static class Holder {
        static final ServiceLocator INSTANCE = new ServiceLocator();
    }

    public static ServiceLocator getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

`Holder` is only initialized when `getInstance()` accesses `Holder.INSTANCE`. The thread-safe class initialization protocol both guarantees that only one instance is created and safely publishes the instance to subsequent calling threads.

This pattern avoids hand-writing double-checked locking for simple lazy initialization singletons. However, if the constructor or static initializer creates circular dependencies between classes, the possibility of deadlock still needs to be considered as in other cases.

## 7. What Happens When Initialization Fails?

If code in a static initializer terminates abnormally, the JVM does not mark the class as initialized. Instead, the class transitions to the erroneous state.

Key handling rules:

- If the initializer throws an `Error` object, the initializing thread typically receives that `Error` itself.
- If the initializer throws a non-`Error` throwable, the JVM wraps the error in `ExceptionInInitializerError` and throws it to the initializing thread.
- The JVM marks the class erroneous and wakes up waiting threads.
- When other threads resume and discover the class is in the erroneous state, they receive `NoClassDefFoundError`.
- The JVM does not re-run `<clinit>` as a retry for the same class already marked erroneous.

Example:

~~~java
public class BrokenSettings {
    static final int PORT = Integer.parseInt("invalid");
}
~~~

The first time a thread triggers initialization, `NumberFormatException` occurs in `<clinit>` and is typically wrapped in `ExceptionInInitializerError`. If another thread was waiting, it is woken up and sees the failed class; subsequent uses can receive `NoClassDefFoundError`.

### 7.1. Why Do Errors Appear in Different Places?

The first thread receives the original error or `ExceptionInInitializerError`. Subsequent threads or accesses may receive `NoClassDefFoundError`. Therefore, stack traces on different threads may look different even though the cause originated in the same static initializer.

When investigating, locate the first initialization attempt and the cause chain of `ExceptionInInitializerError`. Looking only at `NoClassDefFoundError` in a later call may not reveal the root cause.

## 8. Deadlocks Caused by Circular Dependencies Between Classes

The initialization lock is managed per class. Consequently, two classes can be initialized concurrently by two different threads. If each class's static initializer needs the other class, the two threads can wait on each other indefinitely.

Suppose:

~~~java
class Alpha {
    static {
        Beta.touch();
    }

    static void touch() { }
}

class Beta {
    static {
        Alpha.touch();
    }

    static void touch() { }
}
~~~

An execution sequence can produce a deadlock if two threads start initializing two different classes at the same time:

~~~text
Thread-A                                  Thread-B
   |                                         |
Start Alpha initialization              Start Beta initialization
   |                                         |
Run Alpha.<clinit>                      Run Beta.<clinit>
   |                                         |
Call Beta.touch()                       Call Alpha.touch()
   |                                         |
See Beta being initialized by B         See Alpha being initialized by A
   |                                         |
Wait for Beta to finish                 Wait for Alpha to finish
   |                                         |
   +--------------- DEADLOCK ---------------+
~~~

There is no need to assume `Thread-A` holds the Java monitor of `Alpha` for the entire static initializer. The JVM has recorded that `Alpha` is being initialized by `A`; similarly `Beta` is being initialized by `B`. Each thread needs the other class to finish, yet that class is waiting for the other thread to finish its initializer.

### 8.1. Waiting on Another Thread Inside a Static Initializer Can Also Deadlock

A common variant:

1. Thread A starts initializing class `Registry`.
2. The static initializer spawns a worker thread and calls `join()` to wait for the worker.
3. The worker needs to call `Registry.lookup()`.
4. The worker must wait for `Registry` initialization to finish.
5. Thread A is waiting for the worker, while the worker is waiting for Thread A to finish initialization.

This is a deadlock caused by a circular dependency between class initialization and asynchronous work. Similarly, waiting on a `Future`, latch, or callback inside `<clinit>` can cause problems if the awaited work needs to use the class currently being initialized.

### 8.2. Reducing Deadlock Risk

- Keep static initializers short, simple, and predictable.
- Avoid performing network I/O, accessing remote services, or waiting on external resources in `<clinit>`.
- Avoid calling into classes with reverse dependency relationships if initialization order is not well understood.
- Do not call `join()`, `Future.get()`, or wait on latches in an initializer if the worker might access the class being initialized.
- Separate heavy resource creation into an explicit initialization method with clear lifecycle and error handling.
- When using a lazy holder, inspect the class dependency graph to avoid creating cycles on first access.

## 9. Distinguishing the Initialization Lock from Other Synchronization Mechanisms

| Mechanism | Scope | Purpose |
|---|---|---|
| Initialization lock | One class/interface within one class loader | Coordinates initialization state and threads accessing the class for the first time |
| Class object monitor | The `Class` object | Application synchronization using `synchronized` on the `Class` object or `static synchronized` methods |
| Instance monitor | A specific object | Synchronizes `synchronized` blocks on that instance |
| `volatile` | A single variable | Guarantees visibility and ordering rules for reads/writes of the volatile variable |
| `Lock`/`ReentrantLock` | Application-managed lock object | Provides explicit locking, wait conditions, and other locking policies |

Do not use `synchronized(ClassName.class)` to try to control or replace the class initialization lock. Applications cannot directly interfere with the JVM's internal initialization state.

## 10. Reading Thread Dumps When Suspecting Threads Are Waiting on Class Initialization

When an application hangs on its first static call, a thread dump helps identify which thread is executing the initializer and which threads are stuck in the dependency chain.

You can capture a thread dump on HotSpot with:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

Where PID is the Java process ID under investigation. On HotSpot starting from JDK 9, unified logging can be enabled to record class initialization events:

~~~bash
java -Xlog:class+init=info -jar service.jar
~~~

Depending on the JDK version and implementation, wait descriptions and log details may vary. When reading a dump:

1. Find threads with stack frames inside `<clinit>` or code called from a static initializer.
2. Check which classes, methods, or resources that initializer is calling.
3. Find other threads whose stack traces are stopped at active uses of the involved classes.
4. Cross-reference the dependency chain between classes to look for wait cycles.
5. If an initializer is waiting on a `Future`, `join`, or latch, find the awaited thread and determine whether it needs to use the class currently being initialized.

Do not conclude a deadlock solely because you see a thread waiting. A thread may be legitimately waiting for initialization and will resume as soon as the initializer finishes. Look for dependency cycles or a hung initializer to confirm a true deadlock.

### 10.1. Common Indicators

- One thread is running static initializer code while multiple other threads are stopped at accessing the class.
- Two threads are inside initializers of two different classes and each initializer calls the other class.
- An initializer thread waits on a worker, yet the worker needs to invoke a static method or read a static field of the class being initialized.
- No progress despite low CPU, because threads are waiting on completion conditions rather than performing useful work.

A thread dump is only a snapshot at a single point in time. If the state is unclear, take additional dumps after a short interval and compare stack traces to see whether threads are making progress.

## 11. Designing Safe Static Initialization

The initialization lock ensures consistency of the initialization process, yet it does not make all static code safe. Initializer design still determines application startup reliability and diagnosability.

Do:

- Only perform simple assignments, small data setup, and deterministic initialization inside static initializers.
- Declare dependencies clearly and avoid circular dependencies between classes.
- Use immutable objects or unmodifiable collections if data needs to be shared after initialization.
- Move I/O work or resource initialization that can fail into an explicit startup method.
- Log sufficient context when initialization can fail, while avoiding creating reverse logging dependencies back into the class being initialized.
- Use the holder idiom when lazy initialization is needed for a simple object with a controlled dependency graph.

Avoid:

- Waiting on other threads inside `<clinit>`.
- Calling remote services or performing slow I/O inside initializers.
- Calling across many classes that could loop back to the class currently being initialized.
- Relying on arbitrary thread ordering to complete an initializer.
- Using `synchronized` on a `Class` object expecting to control the initialization lock.

If a resource needs closing, retrying, or reloading, a static initializer is usually not the right place. A component with an explicit lifecycle such as an application lifecycle manager can handle start, failure, retry, and shutdown much better.

## 12. Workflow for Investigating a Hung Initialization

When an application hangs on first class access, follow this workflow:

1. Capture a thread dump using `jcmd` or `jstack` and record the timestamp.
2. Find the thread running `<clinit>` or inside a method invoked from an initializer.
3. Identify that class and other classes invoked along the initialization chain.
4. Find threads waiting on active use of the class or running initializers of dependent classes.
5. Check blocking operations such as `join`, `Future.get`, latches, I/O, or application-managed locks.
6. Draw the dependency chain between threads and classes to detect cycles.
7. If an initializer already terminated with an error, locate the first `ExceptionInInitializerError` and its root cause.
8. After identifying the cause, move heavy or blocking work to an explicit lifecycle method, and retest concurrent startup scenarios.

If multiple consecutive thread dumps show the exact same stack chain with no progress, the likelihood of an infinitely waiting or deadlocked initializer increases. Correlate with startup logs to identify the last operation before the process stalled.

## 13. Common Misconceptions

1. **"Each thread gets a copy of the class initializer."** Incorrect. Initialization is managed per class; only one thread runs the process for a given class identity.
2. **"A second thread can read static fields as soon as the first thread starts the initializer."** Not under normal active use. The second thread must wait for the class to complete initialization; the separate exception to understand is recursive access from the initializing thread itself.
3. **"The initializing thread holds the Class object's monitor for the entire duration of `<clinit>`."** Incorrect. The initialization lock is a separate internal lock; the protocol does not require holding that lock for the entire execution of the initializer.
4. **"`synchronized (MyClass.class)` is the initialization lock."** Incorrect. That is the monitor of the `Class` object accessible to the application.
5. **"The initialization lock prevents all deadlocks."** Incorrect. Initializers of multiple classes can form circular dependencies across threads.
6. **"If the same thread calls back into the class currently being initialized, it will wait."** Incorrect. The JVM handles recursive requests from that same thread without waiting for itself; code may observe unassigned static values.
7. **"A failed initializer will be automatically retried by the JVM on the next call."** Incorrect. The class is marked erroneous; subsequent active uses may receive `NoClassDefFoundError`.
8. **"Thread-safe initialization means static data is always safe to mutate."** Incorrect. Initialization guarantees publication of state created during initialization; later mutations still require appropriate synchronization.

## Conclusion

The JVM uses an internal initialization lock attached to each class or interface to coordinate initialization when multiple threads access it concurrently for the first time. One thread is recorded as the thread executing the initializer; other threads wait for the outcome. When initialization succeeds, the JVM marks the class initialized and wakes waiting threads. When it fails, the class transitions to the erroneous state and subsequent uses may receive `NoClassDefFoundError`.

Recursive access from the thread currently initializing does not cause self-waiting, but it can observe unassigned static data. Circular dependencies between initializers or waiting on workers inside `<clinit>` can cause deadlock. When investigating, combine thread dumps, `<clinit>` stack frames, startup logs, and the dependency graph between classes and threads. Short, deterministic static initializers that do not wait on external work make application startup far more reliable.
