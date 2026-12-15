# The happens-before Relationship and Data Publication in Java

The Java Memory Model (JMM) specifies when one thread is guaranteed to see changes made by another thread. The central rule is the **happens-before** relationship: if action A happens-before action B, the effects of A are guaranteed to be visible and ordered with respect to B according to the JMM.

A program can construct an object completely correctly in one thread and still fail when passing a reference to that object to another thread without a safe publication mechanism. The receiving thread may see the reference without being guaranteed to see the state previously written by the creating thread.

This article presents the happens-before relationship, Java's current synchronization edges, data races, safe publication, final field semantics, and how to choose an appropriate synchronization mechanism.

## 1. Visibility, Ordering, and Atomicity

When multiple threads access the same data, three concerns must be distinguished:

- **Visibility:** whether one thread sees values written by another thread.
- **Ordering:** the order in which memory operations are permitted to be observed across threads.
- **Atomicity:** whether an operation is executed as an indivisible unit that cannot be interleaved.

For example:

~~~java
int count = 0;
count++;
~~~

An increment actually consists of a read, a computation, and a write. If two threads execute it concurrently without synchronization, an increment can be lost. Merely guaranteeing visibility of the new value does not automatically make a read-modify-write sequence atomic.

Similarly, one thread finishing writing an object does not automatically guarantee that another thread sees every initialized field. A synchronization relationship is needed to establish ordering and visibility between both sides.

## 2. What Is Happens-Before?

Happens-before (HB) is a memory ordering relationship defined by the JMM. It is not simply a wall clock across two threads indicating which action occurred earlier in real time.

There are two primary foundations:

1. **Program order:** within a single thread, each action that precedes another in program order happens-before the action that follows it.
2. **Synchronizes-with:** certain synchronization operations establish a relationship between threads, such as unlocking and locking the same monitor or writing and reading the same volatile variable.

Happens-before is the transitive closure of these relationships. If A happens-before B and B happens-before C, then A happens-before C.

~~~text
Thread 1                         Thread 2
---------                         ---------
write payload = 42
      |
      | program order
      v
write volatile ready = true
      |
      | synchronizes-with
      v
                                  read volatile ready == true
                                            |
                                            | program order
                                            v
                                  read payload == 42
~~~

In the example above, the write to `payload` happens-before the read of `payload`. The receiving thread is guaranteed to see the published value, even though `payload` is not volatile.

HB is a guarantee about observable outcomes under the JMM. It does not require the CPU to physically execute every instruction in exact source order; the compiler and CPU are still permitted to optimize as long as the observable outcome conforms to the JMM.

## 3. Important Synchronizes-With Edges

### Unlock and Lock on the Same Monitor

An unlock on a monitor happens-before every subsequent lock on that same monitor:

~~~java
final class SharedState {
    private int value;

    public synchronized void publish(int newValue) {
        value = newValue;
    }

    public synchronized int read() {
        return value;
    }
}
~~~

When thread A exits the synchronized method `publish`, it releases the monitor. Thread B later enters `read` and acquires the same monitor. The write to `value` in A is guaranteed to be visible to B.

All threads must coordinate on the same monitor. If one thread writes outside `synchronized` while another thread only locks the monitor when reading, there is no unlock/lock edge covering that write.

### Write and Read on the Same Volatile Variable

A write to a volatile variable synchronizes-with subsequent reads of that same variable in synchronization order:

~~~java
private static int payload;
private static volatile boolean ready;

// Producer thread
payload = 42;
ready = true;

// Consumer thread
if (ready) {
    System.out.println(payload);
}
~~~

If the consumer reads `ready == true`, that volatile write establishes a synchronization edge to the read. By program order and transitivity, the write to `payload` happens-before the read of `payload`.

This edge is tied to the same volatile variable. A different volatile variable does not automatically create an equivalent relationship between two operations.

### start() and the First Action of a Thread

Every action in a thread that calls `Thread.start()` before the start succeeds happens-before the first action in the newly started thread:

~~~java
int initialValue = 42;

Thread worker = new Thread(() ->
    System.out.println(initialValue)
);

worker.start();
~~~

Initializing `initialValue` before `start()` is published to `worker` under this rule. If the parent thread continues modifying data after calling `start()`, another synchronization mechanism is required for subsequent modifications.

### Thread Termination and join()

All actions in a thread happen-before another thread detects that the thread has terminated, such as by `join()` returning successfully:

~~~java
int[] result = new int[1];

Thread worker = new Thread(() -> result[0] = 99);
worker.start();
worker.join();

System.out.println(result[0]); // 99
~~~

There is no need to make `result[0]` volatile in this example: `join()` establishes the required relationship between the write in `worker` and the read after `join()`.

### Default Initialization

Default values of variables (`0`, `false`, `null`, ...) are published before other actions of the program under the JMM's default initialization rule. This does not mean that writes performed after default initialization are also automatically published between threads.

### Interrupt

A call to `interrupt()` on a thread synchronizes-with the point where another thread detects that it has been interrupted. This rule supports coordinating interrupt status; it does not turn interrupt into a mechanism for publishing arbitrary data if the application lacks an appropriate synchronization relationship.

### Class Initialization

The initialization of a class or interface is synchronized by the JVM. Actions in a static initializer are safely published to threads that use the class after initialization completes. This is the foundation of the initialization-on-demand holder idiom.

## 4. Data Races and Correctly Synchronized Programs

A data race occurs when two conflicting actions access the same variable, at least one of them is a write, and the two actions are not ordered by happens-before.

Example with a data race:

~~~java
final class UnsafeCounter {
    int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

If multiple threads call `increment()` and `get()` concurrently without a lock, volatile, atomic, or other synchronization mechanism, the conflicting accesses are unordered.

Consequences can include:

- Reading stale values or failing to observe expected updates.
- Lost updates due to non-atomic read-modify-write operations.
- Observing partial state when an object is concurrently initialized or mutated.
- Compiler/CPU optimizations that are valid under the JMM but cause surprising behavior if the program assumes an ordering that was never established.

Do not rely on tests frequently producing the expected result. A data race may only surface under load, on a different CPU, or after an optimization change.

A correctly synchronized program can be understood under a sequentially consistent model for inter-thread actions. Good design typically eliminates data races on shared mutable state rather than trying to predict how a data race will manifest.

## 5. Safe Publication

Publication is the act of making a reference to an object obtainable by another thread. Safe publication guarantees that initializing writes happen-before the receiving thread uses the object.

The typical goals are:

1. Construct the object and establish its initial state.
2. Establish a happens-before edge from the creating thread to the receiving thread.
3. The receiving thread obtains the reference after that edge and uses the initialized state.
4. If the object remains mutable, synchronize all mutations after publication.

### Publication via a Volatile Reference

~~~java
final class Config {
    final int version;
    int limit;

    Config(int version, int limit) {
        this.version = version;
        this.limit = limit;
    }
}

private static volatile Config published;

// Producer thread
published = new Config(9, 100);

// Consumer thread
Config config = published;
if (config != null) {
    System.out.println(config.limit);
}
~~~

The volatile reference write occurs after the constructor completes. A thread reading the reference via a volatile read will observe the initializing writes that preceded that volatile write.

It is not necessary to make every field in `Config` volatile. A publication edge can publish ordinary writes that occurred earlier. However, if the producer continues modifying `limit` after publication, the new modifications must be synchronized separately.

### Publication via synchronized

~~~java
final class ConfigRegistry {
    private Config config;

    public synchronized void publish(Config value) {
        config = value;
    }

    public synchronized Config get() {
        return config;
    }
}
~~~

Writing and reading the reference under the same monitor creates an unlock/lock relationship. This is appropriate when publication is part of a larger state update that must be protected by a lock.

### Publication via Static Initialization

~~~java
final class Defaults {
    static final Config CONFIG = new Config(9, 100);
}
~~~

When the `Defaults` class is initialized for the first time, the JVM guarantees that threads using the class after initialization completes see the state established in the static initializer.

Initialization-on-demand holder:

~~~java
final class ServiceProvider {
    private ServiceProvider() {
    }

    private static class Holder {
        static final Service INSTANCE = new Service();
    }

    static Service getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

This is a safe lazy initialization pattern based on the JVM's class initialization mechanism; there is no need to write locks or volatile checks manually.

### Publication via Thread Start

If a parent thread creates an object and passes it to a child thread before calling `start()`, the writes before `start()` are published to the new thread:

~~~java
Config config = new Config(9, 100);
Thread worker = new Thread(() -> use(config));
worker.start();
~~~

Do not continue modifying `config` from the parent thread concurrently with `worker` without a coordination mechanism.

### Publication via Concurrency Libraries

JDK concurrency APIs define memory consistency effects. You can rely on their contracts rather than building your own synchronization flags:

| Mechanism | Coordination Guarantee |
|---|---|
| `BlockingQueue` | Writes before placing an element into a queue happen-before actions subsequent to the access or removal of that element in another thread |
| `ConcurrentMap` | Writes before placing an object into a map happen-before the corresponding access/removal in another thread |
| `ExecutorService` | Actions prior to submitting a task happen-before the task begins execution; actions in a task happen-before its result is retrieved via `Future.get` |
| `Future.get()` | Asynchronous computation happens-before actions following the return of `get` in another thread |
| `CountDownLatch` | Actions prior to `countDown` happen-before actions following a successful return from `await` |
| Atomic variables | Operations have memory effects specified like `volatile` or according to their corresponding access mode |

Using the right high-level abstraction is generally easier to verify and maintain than hand-rolling a protocol with multiple flags.

## 6. Final Field Semantics

Java has special rules for `final` fields. When a constructor finishes, a freeze action is applied to final fields. If an object is properly constructed and `this` does not escape before the constructor finishes, another thread can receive stronger guarantees about the final values set in the constructor, even if the object reference is passed without conventional safe publication.

Example:

~~~java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
~~~

If a thread sees a reference to a properly constructed `Point`, the JMM guarantees it sees the final values `x` and `y` assigned in the constructor. Final-field rules also provide guarantees regarding state reachable through final references at the time the constructor completes.

However, final-field semantics have a specific scope:

- They do not automatically make all other mutable fields in the object safe.
- They do not synchronize changes occurring after the constructor.
- They do not replace safe publication when the object has shared mutable state.
- They depend on the constructor not allowing `this` to escape before completion.

Therefore, prefer immutable objects with final fields and still publish via `volatile`, a lock, a queue, an executor, or an explicit synchronization mechanism.

## 7. Constructor Escape: Publishing Before Initialization Completes

Do not let `this` escape from a constructor. If a reference is shared before fields are fully established, another thread may observe the object in an incomplete state and final-field guarantees are weakened.

Dangerous example:

~~~java
final class Listener {
    private final int id;
    private int state;

    Listener(Registry registry) {
        registry.register(this); // this escapes prematurely
        id = 10;
        state = 1;
    }
}
~~~

The registry may hand the reference to another thread immediately upon registration. That thread could invoke a callback before the constructor finishes assigning `id` and `state`.

The safe approach is to complete initialization first and then register:

~~~java
Listener listener = new Listener();
registry.register(listener);
~~~

If you need to pass a callback or start a thread, do so after the constructor finishes and after the state to be published is stable.

## 8. Double-Checked Locking and volatile

Double-checked locking is only safe when the singleton reference is declared `volatile`:

~~~java
final class Singleton {
    private static volatile Singleton instance;

    private Singleton() {
    }

    static Singleton getInstance() {
        Singleton local = instance;
        if (local == null) {
            synchronized (Singleton.class) {
                local = instance;
                if (local == null) {
                    local = new Singleton();
                    instance = local;
                }
            }
        }
        return local;
    }
}
~~~

The volatile write publishes the object after the constructor finishes. Threads reading `instance` via volatile read have the ordering needed to observe the initialized state.

If `volatile` is omitted—using `synchronized` only on the creation branch while reading `instance` outside the lock—publication is not guaranteed under this pattern. In many cases, the initialization-on-demand holder shown earlier is simpler.

## 9. Approaches That Do Not Establish Happens-Before

Several operations are commonly mistaken for synchronization mechanisms:

- `Thread.sleep()` only pauses the thread; it does not itself create a happens-before relationship with another thread.
- `Thread.yield()` is only a hint to the scheduler; it does not publish data.
- Reading/writing an ordinary field multiple times does not automatically create inter-thread ordering.
- One thread usually finishing first by wall-clock observation is insufficient without a synchronization edge.
- `System.out.println()` should not be used as a publication protocol for application data.
- A volatile flag does not protect any data if the receiving thread does not read that flag or does not use the same shared volatile variable.

When coordination is needed, use `volatile`, the same monitor, thread start/join, a latch, a queue, a `Future`, or a concurrency abstraction with a memory consistency contract.

## 10. Choosing an Appropriate Publication Mechanism

| Requirement | Mechanism to Consider |
|---|---|
| Publishing a simple state or reference | `volatile` field or `AtomicReference` |
| Updating multiple fields as a single invariant | `synchronized` or `Lock` |
| Passing data between producer and consumer | `BlockingQueue` or a concurrent collection |
| Submitting work and retrieving a result | `ExecutorService` and `Future.get` |
| Waiting for multiple steps to complete | `CountDownLatch`, `Phaser`, or an appropriate synchronizer |
| Immutable object, initialized once | `final` fields and safe publication |
| Lazy singleton | Initialization-on-demand holder or volatile double-checked locking |
| Low-level protocol requiring specific ordering | `VarHandle` with an appropriate access mode |

Do not choose `volatile` simply because you want it to be "faster than `synchronized`". First identify the data invariants, which threads read/write, and which happens-before edge protects each access.

## 11. Runnable Java Example: Safe Publication with volatile

The program below creates a `Config` in a producer thread and publishes the reference via a `volatile` variable. The reader waits for the reference to appear and reads both the final field and the ordinary field assigned in the constructor.

~~~java
public class HappensBeforeExample {
    private static volatile Config published;

    private static final class Config {
        final int version;
        int limit;

        Config(int version, int limit) {
            this.version = version;
            this.limit = limit;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Thread reader = new Thread(() -> {
            Config config;
            while ((config = published) == null) {
                Thread.yield();
            }
            System.out.println("version=" + config.version);
            System.out.println("limit=" + config.limit);
        });

        Thread writer = new Thread(() -> {
            Config config = new Config(9, 100);
            published = config;
        });

        reader.start();
        writer.start();

        writer.join();
        reader.join();

        System.out.println("published=" + (published != null));
    }
}
~~~

Save this in `HappensBeforeExample.java`, compile, and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all HappensBeforeExample.java
java HappensBeforeExample
~~~

Exact stdout output:

~~~text
version=9
limit=100
published=true
~~~

Explanation:

1. The producer creates `Config` and writes `version` and `limit` in the constructor.
2. After the constructor, the producer writes the reference to the volatile variable `published`.
3. The reader repeatedly reads `published`. When it reads a non-null reference, the volatile write and volatile read establish a synchronizes-with relationship.
4. The writes inside the constructor precede the volatile write in program order; by transitivity, they happen-before the field reads in the reader.
5. `Thread.yield()` is not the synchronization mechanism in this example. The publication mechanism is the volatile read/write.
6. `join()` tells the main thread that `writer` and `reader` have terminated before `main` proceeds.

The example does not depend on whether `reader` runs before or after `writer`. If `writer` runs first, `reader` immediately reads the published reference; if `reader` runs first, it continues reading the volatile variable until it observes the reference.

## 12. Common Pitfalls

- **Assuming real-time order automatically creates visibility:** a JMM happens-before edge is required.
- **Thinking `volatile` makes all compound operations atomic:** `count++` is still read-modify-write; use atomic variables or a lock when needed.
- **Using two different volatile variables to publish without a relationship:** a volatile edge is tied to the corresponding variable being written/read.
- **Locking on reads but not on writes:** both sides must coordinate on the same monitor or lock.
- **Using `sleep` to wait for another thread to finish writing:** `sleep` does not establish happens-before.
- **Publishing `this` inside a constructor:** listeners or other threads may observe incomplete state.
- **Assuming `final` replaces all synchronization:** final-field semantics do not protect mutations after the constructor.
- **Publishing a volatile reference and then mutating the object without synchronization:** `volatile` only publishes state prior to the reference write; later changes need a separate mechanism.
- **Using a plain shared flag to wait:** threads might not observe updates; use `volatile`, a lock, or a synchronization primitive.
- **Building a multi-flag protocol when JDK abstractions exist:** `BlockingQueue`, `Future`, `CountDownLatch`, and executors already have memory consistency contracts.
- **Thinking every field must be volatile for safe reading:** a single publication edge can publish multiple ordinary fields written beforehand; only subsequent mutable changes need separate coordination.

## 13. Official References

- [Java Language Specification — Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): memory model, program order, synchronizes-with, happens-before, data races, and final-field semantics.
- [JLS §12.4.2: Detailed Initialization Procedure](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.4.2): synchronization and publication of class initialization results.
- [java.util.concurrent package — Memory Consistency Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects of executors, queues, synchronizers, and concurrent collections.
- [Future — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): happens-before relationships of asynchronous computation and `Future.get`.