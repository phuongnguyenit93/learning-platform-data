# Designing Lazy Initialization and Diagnosing Deadlocks During Application Loading

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish class loading, linking, and initialization; identify which operations cause the JVM to initialize a class.
- Explain the execution order of static field initializers and static initializer blocks.
- Choose an appropriate lazy initialization approach using the initialization-on-demand holder, enum, or double-checked locking.
- Explain why the JVM's class initialization mechanism is thread-safe across multiple threads and how it publishes initialized state.
- Identify deadlocks caused by two threads cross-initializing classes or by static initializers holding application locks.
- Use thread dumps, class initialization logs, and Java Flight Recorder to investigate applications that hang during startup.
- Design short, predictable static initializers and avoid circular dependencies between classes.

## 1. Loading, Linking, and Initialization Are Distinct Stages

The JVM does not run static initializers as soon as it locates a `.class` file. A class passes through three general stages:

- **Loading:** a class loader locates the class bytes and the JVM creates the corresponding class definition.
- **Linking:** the JVM verifies the class file, prepares static data, and resolves symbolic references as needed.
- **Initialization:** the JVM executes static field assignments that have initializer expressions and static initializer blocks in the specified order.

Thus, a class can be loaded without yet being initialized. For example, a class loader may locate `DatabaseClient.class` when the application starts, yet the class's static initializer only runs when an active operation uses that class.

```mermaid
flowchart TD
    A[Class loader reads bytes] --> B[Loading]
    B --> C[Linking]
    C --> D[Verification]
    D --> E[Preparation: static fields receive default values]
    E --> F[Resolution: symbolic references]
    F --> G[Wait until active use]
    G --> H[Initialization: run static initializers]
    H --> I[Class ready for use]
```

Resolution may be performed eagerly or deferred until a symbolic reference is used. This does not change the rule that initialization has specific triggers. Understanding this boundary helps distinguish class loading logs from class initialization logs and avoids falsely concluding that every loaded class has executed its static initializer.

## 2. When Does the JVM Initialize a Class?

Under Java rules, a class is initialized immediately before the first occurrence of one of the following active uses:

- Creating an instance of the class with `new`.
- Invoking a static method declared by the class.
- Assigning a static field declared by the class.
- Reading a static field declared by the class, except when the field is a *constant variable* as defined by Java.
- Certain reflection operations requiring class initialization, such as `Class.forName(name, true, loader)`.

Example:

```java
final class FeatureFlags {
    static {
        System.out.println("FeatureFlags initialized");
    }

    static boolean enabled() {
        return true;
    }
}

public class Startup {
    public static void main(String[] args) {
        System.out.println("before");
        FeatureFlags.enabled();
        System.out.println("after");
    }
}
```

When `FeatureFlags.enabled()` is called for the first time, the JVM initializes `FeatureFlags` before executing the static method body. Logs will appear in order: `before`, `FeatureFlags initialized`, and then `after`.

### 2.1. Constant Variables Are an Important Exception

A `static final` primitive or `String` initialized with a constant expression can be a *constant variable*:

```java
final class BuildInfo {
    static final int API_LEVEL = 3;
    static final String NAME = "checkout";

    static {
        System.out.println("BuildInfo initialized");
    }
}
```

Reading `BuildInfo.API_LEVEL` or `BuildInfo.NAME` from another class does not necessarily initialize `BuildInfo`. The compiler can embed constant values directly into the client's bytecode. Therefore, do not use reading a constant variable as a trigger mechanism for lazy initialization.

Conversely, a `static final` field whose value is computed via a method call or non-constant expression normally requires class initialization to obtain its value:

```java
final class RuntimeConfig {
    static final String ENDPOINT = System.getenv("APP_ENDPOINT");
}
```

`ENDPOINT` is not a constant variable in the JLS sense. Reading this field requires ensuring the class has been initialized.

### 2.2. Superclass and Superinterface Initialization

When a class is initialized, the JVM first initializes its superclass. The JVM must also initialize superinterfaces that declare default methods according to JLS rules. This ensures required default methods are ready before the subclass initializes.

Initializing an interface on its own does not automatically initialize all of its superinterfaces. This differs from class inheritance and frequently matters when reading initialization logs in systems with many interfaces.

## 3. Execution Order of Static Initializers

Within a class, static field assignments with initializer expressions and static initializer blocks execute in textual order within the class, after required parent initialization steps complete.

```java
final class RuntimeSettings {
    static String mode = readMode();

    static {
        System.out.println("mode=" + mode);
    }

    static int retries = 3;

    static String readMode() {
        System.out.println("readMode");
        return "safe";
    }
}
```

When `RuntimeSettings` initializes, the order is:

1. The JVM prepares static fields with default values (`null`, `0`, `false`...).
2. Executes the initializer expression `mode = readMode()`.
3. Executes the static block and prints the value of `mode`.
4. Assigns `retries = 3`.

Not all static fields receive their final values immediately during preparation. Preparation only provides default values; initializer expressions in Java code execute during initialization.

### 3.1. Recursive Access While a Class Is Initializing

If the very thread currently initializing a class requests initialization of that class again, the JVM recognizes this as a same-thread recursive request and does not wait on itself. However, subsequent code may observe static fields that have not yet been assigned their final values.

```java
final class Registry {
    static final String NAME = lookupName();

    static String lookupName() {
        return NAME == null ? "default" : NAME;
    }
}
```

In this example, when `lookupName()` runs, `NAME` still holds its default value `null` because the assignment expression has not completed. Reading a field during recursive initialization does not necessarily cause a deadlock, yet can create confusing initialization state.

Avoid calling back and forth across multiple classes inside static initializers. If multiple components need coordination, move the logic into an explicit initialization method after classes have initialized.

## 4. Why Is the Class Initialization Mechanism Thread-Safe Across Multiple Threads?

The JVM synchronizes the initialization process of a class or interface. For a given class:

- One thread performs initialization.
- Other threads needing to use the class while initialization is in progress must wait for the result.
- When initialization succeeds, waiting threads can proceed to use the initialized class.
- Initialization writes are safely published according to memory model rules; threads using the class after initialization completes observe the established state.

This is the foundation for lazy initialization patterns based on static nested classes. Applications do not need to manually add `synchronized` around JVM-managed class initialization.

The JVM uses an initialization lock attached per class/interface per the specification model. Specific lock implementation details belong to the JVM; do not assume this lock always appears as an ordinary object monitor in every type of thread dump.

### 4.1. Multiple Threads Requesting a Class Simultaneously

Suppose two threads call `ServiceRegistry.instance()` concurrently for the first time:

1. Thread A begins initializing class `ServiceRegistry`.
2. Thread B also needs this class and must wait for initialization to finish.
3. Thread A finishes the static initializer.
4. Thread B proceeds and observes the initialized state.

There are never two concurrent executions of the static initializer of the same class. This is a JVM guarantee, not chance behavior depending on CPU speed.

### 4.2. Successful Initialization and Safe Publication

Static fields assigned during class initialization are safely published to threads that use the class after initialization finishes. Thus, an object created and assigned to a `static final` field inside an initializer can be shared without needing extra locks solely to publish the initial reference.

This does not make a mutable object thread-safe. If the object is shared afterward and multiple threads mutate its state concurrently, the application still needs synchronization or appropriate immutable/concurrent design.

## 5. Designing Lazy Initialization

Lazy initialization defers creating an object or resource until it is actually needed. It is useful when:

- A component is expensive in time or memory and not every execution path uses it.
- An application has multiple run modes, plugins, or optional features.
- Object creation depends on configuration only available after a startup phase.
- Work on the critical startup path needs to be reduced.

Lazy initialization also carries costs: more complex state, object creation errors surfacing later, the first request incurring latency, and improper design potentially causing race conditions or deadlocks.

Do not default to making every dependency lazy. For small, immutable objects that are always used, eager initialization is usually simpler and more predictable.

## 6. Initialization-on-Demand Holder Idiom

This is usually the cleanest choice for creating a lazy, thread-safe singleton without writing manual locks.

```java
public final class MetricsRegistry {
    private MetricsRegistry() {
        // Initialize registry.
    }

    private static class Holder {
        static final MetricsRegistry INSTANCE = new MetricsRegistry();
    }

    public static MetricsRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

When `MetricsRegistry` is loaded, the nested `Holder` class does not yet need to be initialized. On the first call to `instance()`, the JVM must read `Holder.INSTANCE`, which triggers initialization of `Holder`. The JVM guarantees only one thread performs initialization while other threads wait. The object is created exactly once if initialization succeeds.

### 6.1. Advantages

- Truly lazy: `Holder` is only initialized when `instance()` is invoked.
- Thread-safe via the JVM's class initialization mechanism.
- No `volatile`, double-check, or locking needed on every access.
- Short, readable, and easy to inspect.

### 6.2. Limitations

- Suited for static singletons or resources whose lifecycle is tied to the class loader.
- If the constructor or static initializer fails, `Holder` is marked erroneous; the JVM does not automatically retry the initializer on subsequent calls.
- If reset, configuration reload, or controlled retries are needed, a separate lifecycle management abstraction is required instead of relying on class initialization.
- Each class loader has its own `MetricsRegistry` definition and therefore its own instance; singleton here means singleton per class definition within a class loader.

## 7. Enum Singleton

If a simple singleton is needed, an enum is often a safe and concise option:

```java
public enum ApplicationClock {
    INSTANCE;

    public long now() {
        return System.currentTimeMillis();
    }
}
```

Enums initialize via the JVM's class initialization mechanism. The constant `INSTANCE` is created when the enum initializes, so first access is lazy per class initialization rules. Java also provides special serialization and reflection semantics for enum singletons.

Enums work well when the singleton does not need to extend another class and does not require custom instantiation logic. They are not suitable for every kind of dependency that requires configuration, resetting, or per-request/application-context lifecycles.

## 8. Double-Checked Locking with `volatile`

When lazy initialization is needed for a static or instance field without locking on every read, double-checked locking (DCL) can be used. This approach is only safe when the reference is declared `volatile` under the modern Java Memory Model.

```java
public final class ExpensiveClient {
    private static volatile ExpensiveClient instance;

    private ExpensiveClient() {
        // Create connections or internal structures.
    }

    public static ExpensiveClient instance() {
        ExpensiveClient result = instance;
        if (result == null) {
            synchronized (ExpensiveClient.class) {
                result = instance;
                if (result == null) {
                    result = new ExpensiveClient();
                    instance = result;
                }
            }
        }
        return result;
    }
}
```

### 8.1. Why Are Two Checks Needed?

- The outer check outside the lock avoids entering `synchronized` on subsequent calls once the object exists.
- If the object does not exist yet, the thread acquires the lock.
- The inner check inside the lock prevents the thread from creating the object again if another thread just finished creating it.
- The thread creating the object assigns it to the `volatile` field; threads reading the field afterward receive a reference published per `volatile` semantics.

### 8.2. Why Is `volatile` Mandatory?

Object creation involves multiple steps: allocating memory, setting fields, and publishing the reference. Without a proper publication mechanism, another thread could observe the reference before observing the fully initialized state under the memory model.

`volatile` establishes the visibility and ordering relationships required for DCL. DCL without `volatile` is a broken pattern in modern Java; do not use older versions of this pattern.

### 8.3. When Should DCL Be Used?

DCL is useful when lazy initialization of a field is required and the post-initialization read path is very hot. However, the code is more complex than the holder idiom. Without specific lifecycle or performance requirements, the holder idiom is usually easier to maintain for static singletons.

## 9. Lazy Initialization via Synchronized Accessor

Another simple approach is synchronizing the entire accessor method:

```java
public final class FormatterCache {
    private static FormatterCache instance;

    private FormatterCache() {}

    public static synchronized FormatterCache instance() {
        if (instance == null) {
            instance = new FormatterCache();
        }
        return instance;
    }
}
```

This approach is easy to understand and thread-safe. Every call to the accessor acquires the class monitor, even after the instance exists. For many applications, this overhead is negligible; only switch to DCL after measuring actual contention or overhead.

For instance fields, synchronize on a private lock or use an appropriate abstraction. Avoid synchronizing on public objects that external code could lock arbitrarily.

## 10. Lazy Initialization Is Not Automatic Retry

Patterns built on class initialization share an important characteristic: if initialization fails, the class is marked erroneous. The JVM does not re-run the static initializer on the next access.

Example:

```java
final class RemoteSettings {
    static final String VALUE = loadFromRemoteService();

    static String loadFromRemoteService() {
        throw new IllegalStateException("service unavailable");
    }
}
```

The first active use can throw `ExceptionInInitializerError` because the original error is a non-`Error` exception. Subsequent active uses can throw `NoClassDefFoundError` with a message such as `Could not initialize class RemoteSettings`.

If initialization depends on the network, a database, or an external service, a static initializer is usually not the right place. A transient error can render the class uninitializable within that class loader.

Use a state management component with explicit retry support:

```java
public final class RemoteSettingsProvider {
    private volatile RemoteSettings current;

    public RemoteSettings get() {
        RemoteSettings result = current;
        if (result == null) {
            synchronized (this) {
                result = current;
                if (result == null) {
                    result = loadWithTimeoutAndRetryPolicy();
                    current = result;
                }
            }
        }
        return result;
    }

    private RemoteSettings loadWithTimeoutAndRetryPolicy() {
        // Implement loading with timeout, retry, and clear error handling.
        return new RemoteSettings();
    }
}
```

This is an illustrative skeleton for a provider with a retry policy; a real implementation needs to specify timeouts, backoff, retry counts, interrupt handling, and how configuration is refreshed. Avoid holding a lock while performing a long-running network call whenever possible.

## 11. Class Initialization Deadlocks

### 11.1. Concurrent Class Initialization Is Not Automatically a Deadlock

If multiple threads need to initialize one class simultaneously, the JVM picks one thread to perform it and the rest wait. That is normal synchronization. Deadlock only occurs when there is a wait cycle: each thread holds a resource needed by another thread while waiting for a resource held by the other thread.

With class initialization, a cycle can occur when:

- Thread A is initializing class `Alpha` and holds `Alpha`'s initialization lock.
- Thread B is initializing class `Beta` and holds `Beta`'s initialization lock.
- `Alpha`'s static initializer needs to call a static method on `Beta`, so A must wait for `Beta` to initialize.
- `Beta`'s static initializer needs to call a static method on `Alpha`, so B must wait for `Alpha` to initialize.
- A waits for B and B waits for A; neither thread completes its initializer to break the wait.

```mermaid
flowchart LR
    A[Thread A: initialize Alpha] -->|Needs to initialize Beta| B[Wait for Beta]
    B -->|Being initialized by Thread B| C[Thread B]
    C -->|Needs to initialize Alpha| D[Wait for Alpha]
    D -->|Being initialized by Thread A| A
```

This is a deadlock between two class initialization processes. It can make part of an application hang indefinitely at startup, even with low CPU usage and no obvious exception.

### 11.2. Example Reproducing a Cross-Class Deadlock

The following snippet intentionally creates a deadlock. Run it in an isolated test process, since the two threads will eventually wait on each other and `join()` will not return.

```java
import java.util.concurrent.CountDownLatch;

public class ClassInitDeadlockDemo {
    private static final CountDownLatch ready = new CountDownLatch(2);
    private static final CountDownLatch go = new CountDownLatch(1);

    private static void meetBeforeCrossCall() {
        ready.countDown();
        try {
            go.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new ExceptionInInitializerError(ex);
        }
    }

    static class Alpha {
        static {
            meetBeforeCrossCall();
            Beta.touch();
        }

        static void touch() {}
    }

    static class Beta {
        static {
            meetBeforeCrossCall();
            Alpha.touch();
        }

        static void touch() {}
    }

    public static void main(String[] args) throws InterruptedException {
        Thread a = new Thread(() -> Alpha.touch(), "init-alpha");
        Thread b = new Thread(() -> Beta.touch(), "init-beta");
        a.start();
        b.start();

        ready.await();
        go.countDown();

        a.join();
        b.join();
    }
}
```

Sequence of events:

1. Thread `init-alpha` starts initializing `Alpha`, enters the static block, and waits on latch `go`.
2. Thread `init-beta` starts initializing `Beta`, enters the static block, and also waits on `go`.
3. The main thread only opens the latch after both have entered their static initializers.
4. `init-alpha` calls `Beta.touch()` while `Beta` is being initialized by the other thread.
5. `init-beta` calls `Alpha.touch()` while `Alpha` is being initialized by the other thread.
6. Both threads wait on the other class's initialization lock and deadlock.

`CountDownLatch` merely makes the example reproduce reliably. In real applications, wait cycles typically emerge from startup order, callbacks, static registries, logging, drivers, or plugin-loading frameworks.

### 11.3. Same-Thread Recursion Differs from Cross-Thread Deadlock

If `Alpha`'s initializer calls `Beta`, and `Beta` calls back into `Alpha` on the same thread initializing `Alpha`, the JVM recognizes the recursive request from that thread itself. It does not wait on itself. However, code in `Beta` may observe `Alpha`'s fields in default or incomplete states.

Cross-class deadlock requires different threads holding different initialization locks and waiting on each other in a cycle. Distinguishing these two situations prevents misdiagnosing every circular dependency among static initializers as a deadlock.

## 12. Deadlocks Caused by Static Initializers and Application Locks

Not every startup deadlock involves only class initialization locks. A static initializer can acquire an application lock, invoke a callback, or wait on another thread. Example:

```java
final class PluginRegistry {
    static final Object LOCK = new Object();

    static {
        synchronized (LOCK) {
            PluginLoader.loadAll();
        }
    }
}
```

If `PluginLoader.loadAll()` calls into another framework, that framework might wait on a thread needing `PluginRegistry` or another lock. When a resource cycle forms, the application can deadlock even without two class initializers calling each other directly.

Dangerous operations inside static initializers include:

- Waiting on `Thread.join()`, `Future.get()`, latches, semaphores, or conditions where the awaited thread may need the class being initialized.
- Acquiring an application lock while callbacks may acquire locks in the reverse order.
- Calling extension code, plugins, or externally provided callbacks.
- Initializing logging, drivers, dependency injection, or service registries that have circular dependency chains.
- Performing network I/O or long-running database access without timeouts.

Static initializers should focus on setting up simple, deterministic class state. Work that can block or depends on the environment should move to an explicit startup/lifecycle step where the application can configure timeouts, log progress, and handle errors/retries.

## 13. Diagnosing Deadlocks During Startup

### 13.1. Application Symptoms

Some symptoms:

- The process remains alive, yet health checks or readiness probes never transition to ready.
- Startup logs stall on the same class, plugin, or service registry.
- CPU usage is low, while startup threads are in waiting states.
- Multiple threads have stack traces inside `<clinit>`, `Class.forName`, class loaders, or static method calls.
- A group of threads wait on each other on monitors, conditions, or class initialization locks.

Low CPU usage does not prove the application is deadlocked; the application may be waiting on I/O or an external dependency. Combine multiple thread dumps and logs to identify wait cycles.

### 13.2. Capturing Thread Dumps

For a running process, you can use:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Look for threads whose stack traces pass through:

- `<clinit>`: a class's static initializer.
- `Class.forName`, `ClassLoader.loadClass`, or framework class loaders.
- `ClassLoader.defineClass` or class loading/definition paths.
- `CountDownLatch.await`, `Future.get`, `Thread.join`, `LockSupport.park`.
- `synchronized` or locking methods inside libraries.

Cross-reference the thread holding a lock with the thread waiting for that lock. If the dump contains a `Found one Java-level deadlock` section, inspect the cycle detected by the JVM. Some initialization locks are JVM internal details, so how they appear in dumps depends on the version and implementation; not every class initialization deadlock is presented identically to an ordinary Java monitor deadlock.

### 13.3. Capturing Multiple Dumps Over Time

A single dump only shows state at one moment. Capturing two or three dumps spaced briefly apart can help confirm threads are making no progress:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
```

Then repeat at subsequent timestamps and compare:

- Do threads keep the exact same stack traces?
- Do threads change states?
- Do the awaited locks or resources change?
- Do the threads form a stable wait cycle?

If a thread is waiting on I/O, stack traces may look identical across multiple dumps even though the cause is not a deadlock. Check socket timeouts, dependency health, and external logs before concluding.

### 13.4. Enabling Class Initialization Logs

On HotSpot in JDK 9 and later, unified logging can record class initialization events:

```bash
java -Xlog:class+init=trace -jar application.jar
```

This log reveals which classes started or finished initialization, depending on log level and JDK version. If log volume is too large, use a lower level or filter by appropriate tags/outputs. You can list supported JVM tags and log levels with:

```bash
java -Xlog:help
```

Class loading logs and class initialization logs are two different pieces of information. `-Xlog:class+load=info` shows class loading activity; it does not replace initialization logs when determining whether a static initializer has started or finished.

### 13.5. Java Flight Recorder

JFR can help correlate startup timing with thread and lock activity. Depending on recording settings, inspect relevant events such as:

- Java Monitor Enter and Java Monitor Wait.
- Thread Park and thread state sampling.
- Class Load and runtime events related to classes.
- CPU load, execution samples, and I/O events if enabled in settings.

JFR does not always have a dedicated event describing every step of class initialization in full detail. Combine the recording with class initialization logs and thread dumps to reconstruct the timeline.

A recording can be started via `jcmd` in supported environments:

```bash
jcmd <pid> JFR.start name=startup-diagnosis settings=profile duration=90s filename=startup-diagnosis.jfr
```

The command illustrates capturing a 90-second recording. Verify the JDK and process attach permissions; the `profile` recording incurs overhead, and JFR files can contain operational data that must be protected.

## 14. Workflow for Resolving Startup Deadlocks

When an application hangs during startup, follow these steps in order:

1. **Identify the stall point:** record the last log lines, startup duration, readiness probe status, and the dependency being initialized.
2. **Capture a thread dump:** find the main/startup threads and related threads; identify `<clinit>` frames, class loaders, locks, or wait calls.
3. **Capture follow-up dumps:** confirm whether threads are progressing and whether awaited locks form a cycle or merely a transient wait.
4. **Enable class initialization logs:** find classes that started initializing without finishing, and cross-reference initialization order across threads.
5. **Build a wait graph:** clearly mark which thread is initializing/holding which resource and waiting on which class, monitor, or thread.
6. **Find circular dependencies:** check whether static initializers, callbacks, plugins, logging, DI containers, and service registries call back into each other.
7. **Fix the design:** eliminate cross-calls inside static initializers, move resource creation to explicit lifecycle steps, establish consistent lock ordering, or use a lazy holder where appropriate.
8. **Verify again:** run startup with appropriate logging and timeouts, confirming readiness completes and no threads remain blocked long-term.

Do not merely increase health check timeouts to mask a startup deadlock. Longer timeouts make incidents harder to detect and prolong recovery time. Eliminate the wait cycle or blocking point first.

## 15. Principles for Safe Initialization Design

- Keep static initializers short, deterministic, and independent of networks/databases.
- Avoid calling callbacks, plugins, or externally supplied code inside `<clinit>`.
- Avoid waiting on other threads inside static initializers if those threads might need the class being initialized.
- Avoid circular dependencies across static initializers of multiple classes.
- If a lazy singleton is needed, prefer the holder idiom; use DCL with a `volatile` field when there is a clear reason.
- If retry, reload, or shutdown is required, use a lifecycle-managing component rather than a static initializer.
- Do not share mutable objects before constructors and state setup steps complete.
- Set timeouts for I/O and startup operations that can block.
- Log progress across major initialization steps to make it easy to see where startup stalled.
- Test cold starts and concurrent startup in a production-like environment.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Once a class is loaded, its static initializer has run | Loading and initialization are two distinct stages |
| Reading any `static final` field triggers class initialization | Constant variables can be inlined and do not trigger initialization |
| All superinterfaces are always initialized with the class | Special rules apply to superinterfaces declaring default methods |
| Multiple threads initializing a class run initializers in parallel | The JVM synchronizes; one thread executes while others wait |
| Same-thread recursive initialization always deadlocks | Same-thread re-entry is recognized by the JVM; the issue can be reading incomplete state |
| The holder idiom needs `volatile` | JVM class initialization already provides synchronization and safe publication |
| DCL does not need `volatile` | DCL requires `volatile` to guarantee visibility and ordering |
| A lazy holder retries automatically if the constructor fails | Failed class initialization marks the class erroneous; the JVM does not re-run the initializer |
| Every startup hang is a class initialization deadlock | It may be I/O, a monitor deadlock, a `Future` wait, or an external dependency |
| JFR always has a dedicated event for every class initializer | Combine JFR with class-init logs and thread dumps; events depend on configuration |

## 17. Post-Lesson Self-Check

1. Distinguish loading, linking, and initialization. Why can a class be loaded while its static initializer has not yet run?
2. Which operations trigger class initialization? Why does reading a constant variable not necessarily trigger it?
3. In what order do static field initializers and static blocks run?
4. Why does the holder idiom create a lazy, thread-safe singleton without needing `volatile`?
5. Which checks does DCL require and why must the field be `volatile`?
6. If a static initializer throws an exception on the first attempt, what can happen on the next use of the class?
7. Describe the deadlock cycle when Thread A initializes `Alpha`, Thread B initializes `Beta`, and each initializer calls a static method on the other class.
8. Why should static initializers not wait on `Future.get()` or perform network calls without timeouts?
9. How are `jcmd Thread.print -l` and `-Xlog:class+init=trace` used to determine which class started initializing without finishing?
10. When should a lifecycle manager with retry support be used instead of a static holder?

## Key Takeaways

Class initialization occurs when a class is actively used and is safely synchronized across threads by the JVM. This forms the basis for lazy holder and enum singletons; double-checked locking is only safe when the reference is declared `volatile`. A failed static initializer can render a class erroneous and will not automatically retry. Startup deadlocks emerge when threads hold initialization locks or other resources and wait on one another in a cycle. Keep `<clinit>` short, avoid cross-calls and waiting on external tasks; when startup hangs, combine thread dumps, class initialization logs, and JFR to identify the wait cycle before changing the design.
