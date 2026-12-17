# `volatile` and Access Guarantees vs. Compound Operations

In Java, the `volatile` keyword helps threads see the latest writes to a field and places ordering constraints on accesses under the Java Memory Model (JMM). However, `volatile` does not turn a sequence of read, compute, and write operations into an uninterruptible single action. Thus, `volatile int count` does not make `count++` an atomic increment.

To choose the right synchronization mechanism, three properties must be separated:

- **Visibility:** whether one thread observes data written by another thread.
- **Ordering:** how the JMM restricts reordering of memory operations between threads.
- **Atomicity:** whether an operation is observed as an indivisible unit that cannot be interleaved.

`volatile` provides visibility and ordering for reads/writes of the volatile field; each individual volatile read or write is an atomic action. However, a compound operation such as `count++`, `if (state == READY) state = BUSY`, or `balance += amount` consists of multiple actions and does not become atomic merely because the field is declared `volatile`.

This lesson explains happens-before rules, how `volatile` publishes data between threads, its limits with read-modify-write and check-then-act, and alternatives such as `AtomicInteger`, `AtomicReference`, and `synchronized`.

## 1. Three Properties to Distinguish

A multithreaded program can encounter three different types of issues:

| Property | Question | Example bug |
|---|---|---|
| Visibility | Does Thread B see the data Thread A wrote? | Thread B keeps reading the stale value of a stop flag |
| Ordering | Are operations observed in the required order? | Thread B sees the "ready" flag before seeing the data prepared earlier |
| Atomicity | Can a compound operation be interleaved by another thread? | Two threads concurrently increment a counter and lose an increment |

One mechanism can solve some properties without solving all of them. For example, `volatile` guarantees visibility/ordering for volatile accesses, yet does not make an arbitrary read-modify-write atomic.

~~~mermaid
flowchart TD
    A["Shared operation across multiple threads"] --> B{"What needs to be guaranteed?"}
    B --> C["Visibility / ordering"]
    B --> D["Atomic read-modify-write"]
    B --> E["Multiple operations preserving invariant"]
    C --> F["volatile or suitable synchronization mechanism"]
    D --> G["AtomicInteger / AtomicReference / lock"]
    E --> H["synchronized / Lock / atomic state design"]
~~~

## 2. The Java Memory Model and Happens-Before

The JMM defines which relationships between memory actions a multithreaded program is allowed to observe. It does not require developers to control CPU caches directly or reason from a specific hardware architecture.

A key relationship is **happens-before** (HB). If action A happens-before action B, the effects of A are guaranteed to be visible under JMM rules when executing B.

Common HB rules:

- **Program order:** within a single thread, actions are ordered by program order with corresponding JMM constraints.
- **Monitor unlock/lock:** an unlock operation on a monitor happens-before subsequent lock acquisitions on the same monitor.
- **Volatile write/read:** a write to a `volatile` field synchronizes-with corresponding volatile reads in synchronization order; synchronizes-with creates happens-before.
- **Thread start:** calling `Thread.start()` happens-before actions in the started thread.
- **Thread termination/join:** all actions in a thread happen-before another thread successfully completes `join()` on that thread.
- **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

Happens-before is a relationship of correctness and observability. It does not mean the CPU must execute every instruction strictly in source order as long as transformations preserve semantics permitted by the JMM.

## 3. What Does `volatile` Guarantee?

Declaring a `volatile` field:

~~~java
class SharedState {
    volatile boolean ready;
}
~~~

When one thread writes `ready = true` and another thread reads `ready`, the volatile accesses participate in synchronization order. A volatile read observes an appropriate volatile write in synchronization order, and normal operations before the volatile write can be seen by a thread performing a subsequent volatile read.

You can think of `volatile` as a state-publication mechanism across threads:

- A volatile write has release semantics: operations before the write are not allowed to move past the boundary in a way that breaks the publication relationship.
- A volatile read has acquire semantics: operations after the read are not allowed to move ahead of the boundary in a way that breaks the data-receipt relationship.

Release/acquire is a helpful interpretation of ordering. Java's formal rules remain the JMM and the synchronizes-with/happens-before relationships.

### 3.1. Example: Stop Flag

~~~java
class Worker {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    void run() {
        while (!stopRequested) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Process one unit of work.
    }
}
~~~

The control thread calls `requestStop()`; the worker thread repeatedly reads the `volatile` field. Volatile writes and reads allow the worker to observe the stop flag under the JMM. If the field were just a plain `boolean` without any other synchronization mechanism, the program would have a data race; the compiler/runtime could optimize the read such that the loop never observes the write as the developer expects.

In real code, ensure the worker cannot get stuck indefinitely inside `doOneUnitOfWork()`. A `volatile` flag does not automatically interrupt I/O or wake a thread waiting on a queue.

### 3.2. `volatile` Is Not Simply a "Flush Cache" Command

Do not explain `volatile` merely as "writing straight to RAM" or "re-reading from RAM". CPUs have cache coherence, compilers perform optimizations, and JVMs emit architecture-specific memory barriers. The JMM defines observable results, while the implementation chooses how to realize them.

A correct program must rely on JMM semantics, not on assumptions that every thread reads/writes physical RAM line by line as written in source code.

## 4. `volatile` Publishes Prepared Data

`volatile` is useful when one thread prepares data and then publishes that the data is ready.

~~~java
class MessageBox {
    private int message;
    private volatile boolean ready;

    void publish(int value) {
        message = value;
        ready = true;
    }

    int receive() {
        while (!ready) {
            Thread.onSpinWait();
        }
        return message;
    }
}
~~~

If the receiving thread reads `ready == true` via a volatile read, that read synchronizes with the volatile write publishing the state. By program order and transitivity:

1. The sending thread writes `message`.
2. Next, the sending thread performs the volatile write `ready = true`.
3. The receiving thread performs a volatile read of `ready` and sees `true`.
4. After that read, the receiving thread reads `message`.

Writing `message` happens-before reading `message`, so the receiving thread must see the published value. The example assumes a single publish and a single receive; if `MessageBox` must be reused for multiple messages, a state protocol must be designed so data is not overwritten before the reader consumes it.

~~~mermaid
sequenceDiagram
    participant A as Sending thread
    participant B as Receiving thread
    A->>A: message = value
    A->>A: volatile ready = true
    B->>B: volatile read ready
    Note over A,B: volatile write/read creates synchronizes-with
    B->>B: read message
~~~

### 4.1. Publishing an Object via a `volatile` Reference

~~~java
class Config {
    final String endpoint;
    int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

class ConfigHolder {
    private volatile Config current;

    void reload() {
        Config next = new Config("https://api.example", 3000);
        current = next;
    }

    Config current() {
        return current;
    }
}
~~~

Object initialization operations occur before the volatile write `current = next`. A thread reading `current` via a volatile read sees the published object and the values written before that publication under the HB relationship.

This does not make subsequent mutations on the object automatically thread-safe. If one thread continues changing `timeoutMillis` after publication while another thread reads that field, a synchronization mechanism is needed for those subsequent mutations.

### 4.2. A `volatile` Reference Does Not Make a Mutable Object Volatile

~~~java
class Holder {
    volatile int[] values;
}
~~~

`volatile` applies to the reference field `values`: replacing the array reference has volatile semantics. The elements `values[i]` do not automatically become volatile. If multiple threads read/write array elements concurrently, an appropriate synchronization mechanism or data structure is required.

Similarly, `volatile List<Item> items` does not make fields inside `List` or `Item` volatile. It guarantees publication/replacement of the reference under the JMM, rather than turning the entire object graph into a thread-safe structure.

## 5. Each Volatile Read/Write Is Atomic, but Compound Operations Are Not

This is the most important point when using `volatile`.

~~~java
class Counter {
    private volatile int count;

    void increment() {
        count++;
    }
}
~~~

A developer might think that because `count` is `volatile`, `count++` is safe across multiple threads. In reality, `count++` is a read-modify-write:

1. Read the current value of `count`.
2. Add 1 in the current thread.
3. Write the result back to `count`.

Two threads can read the same value and then write the same result. One increment is lost.

Example when initially `count = 0`:

| Step | Thread A | Thread B |
|---|---|---|
| 1 | Read count = 0 | |
| 2 | | Read count = 0 |
| 3 | Compute 1 | |
| 4 | | Compute 1 |
| 5 | Write count = 1 | |
| 6 | | Write count = 1 |

The final result is 1 despite two calls to `increment`. Each individual volatile read and write is still atomic; the entire read-add-write sequence is not a single atomic operation.

### 5.1. Illustrative Bytecode

An instance field increment can be represented by the Java compiler using bytecode similar to:

~~~text
aload_0
dup
getfield      # count
iconst_1
iadd
putfield      # count
~~~

The `getfield` and `putfield` bytecodes access the `volatile` field according to the field's volatile semantics. Yet between the read and the write, there is still a window in which another thread can execute the same increment.

Actual bytecode depends on source, compiler, and context. The takeaway is that the increment consists of multiple actions, not a single indivisible instruction.

### 5.2. Compound Operations Prone to Race Conditions

Not only `++`, the following expressions are also read-modify-write or check-then-act:

~~~java
volatile int balance;
balance += amount;

volatile boolean initialized;
if (!initialized) {
    initialize();
    initialized = true;
}

volatile State state;
if (state == State.IDLE) {
    state = State.RUNNING;
}
~~~

`volatile` does not make these sequences atomic. Two threads can both pass the condition, both initialize, or overwrite each other's state.

## 6. Check-Then-Act and Multi-Field Invariants

A compound operation may involve reading state, checking a condition, and updating. If the steps are not protected as a single unit, multiple threads can act on the same stale state.

Example:

~~~java
class ConnectionGate {
    private volatile boolean connected;

    void connectIfNeeded() {
        if (!connected) {
            openConnection();
            connected = true;
        }
    }

    private void openConnection() {
        // Open connection.
    }
}
~~~

Two threads can both read `connected == false`, and then both call `openConnection()`. The volatile write afterward only publishes state; it does not ensure only one thread performs the action.

If "connect only once" is required, protect the entire check-then-act with a lock or use a suitable state machine/CAS design.

### 6.1. Two `volatile` Fields Do Not Form an Atomic Snapshot

~~~java
class Range {
    volatile int lower;
    volatile int upper;
}
~~~

Each field has its own volatile semantics, yet updating the pair `lower` and `upper` is not a transaction. A reader can observe `lower` from a new version and `upper` from an old version if the two fields are updated separately.

If an invariant requires `lower <= upper` in every snapshot, bundle the state into an immutable object and publish via a single `volatile` reference, or use a lock:

~~~java
record Bounds(int lower, int upper) {}

class BoundsHolder {
    private volatile Bounds bounds = new Bounds(0, 10);

    void update(int lower, int upper) {
        bounds = new Bounds(lower, upper);
    }

    Bounds snapshot() {
        return bounds;
    }
}
~~~

The reader grabs a single reference and sees a consistent snapshot of both values. Ensure the published object is immutable or not mutated after publication.

## 7. When Should `volatile` Be Used?

`volatile` is suitable when the following conditions hold:

- State is represented by a single independent field.
- One thread writes and other threads read, or writes do not need to coordinate into compound operations.
- No atomic invariant needs to be maintained across multiple fields.
- Each individual read/write is sufficient for the logic.

Typical cases:

- A stop-request flag.
- A flag toggling a pre-configured feature.
- Publishing an immutable snapshot via a `volatile` reference.
- Replacing a reference to an immutable configuration or lookup table.
- Publishing a simple status after related data has been prepared.

Do not use `volatile` alone for:

- Counters requiring accurate increments from multiple threads.
- Balances requiring concurrent additions/subtractions.
- Check-then-act needing a guarantee that only one thread executes.
- Updating multiple fields as a single transaction.
- Mutable collections with multiple coordinated operations.
- Queues or complex producer-consumer protocols.

## 8. `AtomicInteger` and Atomic Classes

When atomic read-modify-write is needed for a single numeric variable, `AtomicInteger`, `AtomicLong`, or an appropriate atomic class can be used.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class Counter {
    private final AtomicInteger count = new AtomicInteger();

    int increment() {
        return count.incrementAndGet();
    }

    int current() {
        return count.get();
    }
}
~~~

`incrementAndGet()` performs the increment as an atomic operation. Two threads calling it concurrently do not lose increments.

### 8.1. Compare-And-Set (CAS)

Atomic classes commonly provide a CAS operation:

~~~java
boolean compareAndSet(int expectedValue, int newValue)
~~~

CAS updates the value if the current value still equals `expectedValue`. The comparison and update are executed atomically.

Example:

~~~java
AtomicInteger state = new AtomicInteger(0);

boolean acquired = state.compareAndSet(0, 1);
if (acquired) {
    // This thread transitioned state from 0 to 1.
}
~~~

Only one thread can succeed in transitioning `state` from 0 to 1 if threads contend on the same `AtomicInteger` and nothing resets `state` to 0 in between.

### 8.2. `updateAndGet` and Update Functions

~~~java
AtomicInteger count = new AtomicInteger();
int updated = count.updateAndGet(value -> value + 1);
~~~

The update function may be re-executed when CAS fails. Therefore, lambdas passed to methods such as `updateAndGet` should have no external side effects and must not assume they are called only once.

### 8.3. `AtomicReference` for Composite State

~~~java
record AccountState(long balance, long version) {}

class Account {
    private final AtomicReference<AccountState> state =
        new AtomicReference<>(new AccountState(1000, 0));

    AccountState snapshot() {
        return state.get();
    }

    boolean withdraw(long amount) {
        for (;;) {
            AccountState current = state.get();
            if (amount < 0 || current.balance() < amount) {
                return false;
            }

            AccountState next = new AccountState(
                current.balance() - amount,
                current.version() + 1
            );

            if (state.compareAndSet(current, next)) {
                return true;
            }
        }
    }
}
~~~

Instead of updating two fields individually, the example creates a new immutable state and CAS-swaps the reference. If another thread updates first, CAS fails and the loop reads the new state again. This keeps both `balance` and `version` in a single snapshot.

CAS can fail repeatedly under high contention; throughput and starvation should be evaluated under real workloads. For multi-step logic or protecting multiple objects, a lock may be simpler and more suitable.

## 9. `LongAdder` When Throughput Is Needed for Statistical Counters

If many threads update a statistical counter under high contention, `LongAdder` can spread updates across multiple cells and sum them on read:

~~~java
import java.util.concurrent.atomic.LongAdder;

class RequestMetrics {
    private final LongAdder requests = new LongAdder();

    void recordRequest() {
        requests.increment();
    }

    long totalRequests() {
        return requests.sum();
    }
}
~~~

`LongAdder` typically suits statistical metrics with many writers where reading the total does not need to be a single atomic snapshot while updates are occurring.

Do not use `LongAdder` for logic needing an exact value inside a compare-and-update, such as checking remaining capacity and allocating resources up to a hard limit. That case requires an atomic operation or a lock protecting the invariant.

## 10. `synchronized` When Protecting a Sequence of Operations

`synchronized` provides mutual exclusion on a monitor and a happens-before relationship between unlock and the next lock on the same monitor.

~~~java
class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int current() {
        return count;
    }
}
~~~

Only one thread at a time executes synchronized code on the same monitor. Because both reads and writes use the same monitor, `count++` is protected as a single unit.

You can synchronize on a private lock:

~~~java
class Inventory {
    private final Object lock = new Object();
    private int available;

    boolean reserve(int quantity) {
        synchronized (lock) {
            if (quantity <= 0 || available < quantity) {
                return false;
            }
            available -= quantity;
            return true;
        }
    }
}
~~~

Here, checking and updating `available` occur inside the same critical section. The lock protects the invariant between the condition and the subtraction.

### 10.1. How `synchronized` and `volatile` Differ

| Characteristic | `volatile` | `synchronized` |
|---|---|---|
| Visibility | Yes, for volatile accesses and corresponding HB relationships | Yes, via monitor unlock/lock |
| Ordering | Has JMM constraints for volatile reads/writes | Has constraints via monitor |
| Atomic field read/write | Yes | Yes, when accessed within appropriate critical sections |
| Atomic read-modify-write | Not automatically guaranteed | Yes, if the entire sequence is protected by the same monitor |
| Mutual exclusion | No | Yes |
| Protecting multi-field invariants | Not automatically guaranteed | Yes, if all related accesses use the same lock |
| Cost / contention | Often fits simple state, non-locking | May block under contention; requires measurement |

Do not choose `volatile` simply because you heard it is "faster than synchronized". Choose by required semantics first, then measure performance.

## 11. Double-Checked Locking and `volatile`

Double-checked locking (DCL) illustrates that `volatile` can be necessary even when `synchronized` is present:

~~~java
class ServiceProvider {
    private static volatile Service instance;

    static Service getInstance() {
        Service result = instance;
        if (result == null) {
            synchronized (ServiceProvider.class) {
                result = instance;
                if (result == null) {
                    result = new Service();
                    instance = result;
                }
            }
        }
        return result;
    }
}
~~~

`volatile` on `instance` guarantees that reference publication has the required semantics. The reader does not acquire the lock on the fast path, yet performs a volatile read of the reference. After observing the published reference, the reader sees the initialized state prior to the volatile write.

Without `volatile`, classic DCL is unsafe under the JMM: another thread can observe the reference in a situation where object initialization operations have not been published in the proper order.

In many cases, the initialization-on-demand holder idiom is simpler:

~~~java
class ServiceProvider {
    private ServiceProvider() {}

    private static class Holder {
        static final Service INSTANCE = new Service();
    }

    static Service getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Class initialization is synchronized by the JVM under JMM rules, so the holder idiom is usually a clean choice for lazily initialized singletons.

## 12. `volatile` Does Not Make All Primitive Variables Inherently Safe

For primitive fields, distinguish the atomicity of a single read/write from the atomicity of a compound operation.

- Reading/writing a `volatile` field is atomic under the JMM, including `long` and `double`.
- For non-volatile `long` or `double` fields, the JLS permits some implementations to treat reads/writes as two 32-bit actions; do not rely on their atomicity without synchronization.
- For `int`, `boolean`, references, and other primitives, a single read/write has corresponding atomic semantics, yet compound operations can still race.

For example, `volatile long total; total += delta;` is still non-atomic even though individual `long` reads and writes are atomic.

## 13. `volatile` and `final` Do Not Replace Each Other

`final` fields have special semantics tied to object construction. If an object is properly constructed (without letting `this` escape the constructor), other threads have special guarantees when observing `final` fields after the object is created.

However, `final` does not allow a field to change to publish new state. `volatile` is for fields that can be updated and require visibility/ordering across threads.

| Keyword | Primary purpose |
|---|---|
| `final` | Field value cannot be reassigned after constructor finishes; has special safety semantics for `final` fields |
| `volatile` | Allows field updates and establishes visibility/ordering between volatile accesses |
| `synchronized` | Mutual exclusion and visibility via monitors |
| `Atomic*` | Atomic operations on values or references |

A field cannot simultaneously be declared `final volatile` in Java because the two modifiers serve incompatible purposes for the same field.

## 14. `VarHandle` and Memory Access Modes

Since Java 9, `VarHandle` provides ways to access fields or array elements with multiple memory ordering modes:

- `getPlain` / `setPlain`: semantics close to ordinary accesses, adding no inter-thread synchronization.
- `getOpaque` / `setOpaque`: guarantees coherence for a single variable, with weaker ordering than acquire/release.
- `getAcquire` / `setRelease`: acquire/release semantics.
- `getVolatile` / `setVolatile`: volatile semantics.
- `compareAndSet`, `compareAndExchange`, and variants: atomic conditional update operations.

Example:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

class Flag {
    private int state;
    private static final VarHandle STATE;

    static {
        try {
            STATE = MethodHandles.lookup()
                .findVarHandle(Flag.class, "state", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        STATE.setRelease(this, value);
    }

    int read() {
        return (int) STATE.getAcquire(this);
    }
}
~~~

`VarHandle` is useful for concurrent libraries or data structures needing specific ordering. It makes the API more complex; use it only when you clearly understand memory semantics and have appropriate benchmarks/concurrency tests. For simple state, `volatile` or `Atomic` classes are usually easier to read.

## 15. Data Races and Race Conditions

These two terms are often used closely together, yet are not identical:

- **Data race:** two conflicting actions on the same variable, at least one a write, performed by different threads and not ordered by happens-before.
- **Race condition:** the program's outcome depends on timing/interleaving between threads. It can occur even when individual variable accesses have no data race, if the protocol or compound operation is not properly protected.

Data race example:

~~~java
class UnsafeFlag {
    boolean ready;
}
~~~

One thread writes `ready`, another reads without synchronization. The program has no HB between those two actions.

Race condition example with a `volatile` field:

~~~java
class UnsafeOnce {
    volatile boolean initialized;

    void initializeOnce() {
        if (!initialized) {
            doInitialize();
            initialized = true;
        }
    }

    void doInitialize() {
        // Can be executed concurrently by multiple threads.
    }
}
~~~

Volatile accesses have visibility/ordering, yet check-then-act is not atomic. Therefore, a race condition still exists even though the field is `volatile`.

## 16. Properly Testing Concurrency

Concurrency bugs depend on interleaving, so they may not appear in a single run. A test using `Thread.sleep()` to "give time" does not prove a happens-before relationship.

Tools and approaches:

- Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to coordinate start/finish points.
- Run tests repeatedly across multiple threads and iterations.
- Use **jcstress** to explore JMM-permitted outcomes for small code snippets.
- Use code review to identify all read/write paths of shared state.
- Use thread dumps/JFR when investigating contention or waiting states in an application.

### 16.1. Testing Check-Then-Act Logic

Example testing a counter:

~~~java
var counter = new Counter();
int workers = 8;
int incrementsPerWorker = 100_000;

// Each worker performs incrementsPerWorker calls to increment().
// Use CountDownLatch to synchronize start and wait for completion.
// Expected result: workers * incrementsPerWorker.
~~~

With a counter using `volatile int` and `count++`, the result can be lower than expected. With `AtomicInteger.incrementAndGet()` or a synchronized method, the result must be exact if all updates go through that mechanism.

This illustrates the testing idea; in an actual test, create an executor, latches, handle worker exceptions, and shut down the executor in `finally`.

### 16.2. jcstress

`jcstress` is OpenJDK's harness for testing concurrency interactions and JMM behavior. It runs multiple actors under different interleavings and classifies observed outcomes.

For example, with one plain variable and one `volatile` variable, a test can be designed to check which states a reader can observe. Do not replace `jcstress` with a hand-written stress loop and conclude all interleavings were tested.

## 17. Choosing a Mechanism by Problem Type

| Problem | Commonly suitable choice | Reason |
|---|---|---|
| Worker stop flag | `volatile boolean` or interrupt per contract | Simple single state, frequently read |
| Publish immutable config | `volatile Config` | Publishes new reference and initialized data |
| Exact multi-writer counter | `AtomicLong` or lock | Needs atomic increment |
| High-contention telemetry counter | `LongAdder` | Improves throughput, accepts non-atomic `sum` snapshot |
| Check then update multiple fields | `synchronized` or `Lock` | Protects entire invariant |
| CAS state machine | `AtomicReference` or `VarHandle` | Conditional atomic state transition |
| Producer-consumer queue | Concurrent collection or `BlockingQueue` | Protocol and coordination already implemented |

These are starting suggestions, not rigid rules. Evaluate semantics, contention, fairness, latency, and application consistency requirements.

## 18. Common Design Mistakes

### 18.1. Using `volatile` for a Counter

~~~java
private volatile int requests;

void record() {
    requests++;
}
~~~

Wrong if multiple threads write concurrently and exact counting is needed. Use `AtomicInteger`/`LongAdder` or a lock depending on requirements.

### 18.2. Using `volatile` for Check-Then-Act

~~~java
if (!started) {
    started = true;
    startService();
}
~~~

Even when `started` is `volatile`, multiple threads can still read `false` before any thread writes `true`. Protect both check and action with a lock or a CAS state transition.

### 18.3. Making Only One Field `volatile` Without a Protocol for Related Fields

If a `volatile` field acts as a publication flag, ensure the writer writes the data before the flag and the reader reads the data after seeing the flag. Reversing the order or updating data after publication can break the intent.

### 18.4. Publishing an Object and Mutating It Without Synchronization

A `volatile` reference only guarantees publishing the object at the moment the reference is written. Subsequent mutations require their own synchronization mechanism, or the object should be immutable.

### 18.5. Using Multiple `volatile` Fields to Represent One State

Multiple `volatile` fields do not provide an atomic snapshot for the group. If an invariant spans multiple values, use an immutable holder behind a single reference or a lock.

## 19. Observing Synchronization at Runtime

JMM correctness cannot be proved solely from a thread dump or a JFR recording, but runtime tools are useful when finding contention and actual behavior.

### 19.1. Thread Dumps

A thread dump can be captured with:

~~~bash
jcmd <pid> Thread.print
~~~

Or:

~~~bash
jstack <pid>
~~~

Thread dumps help locate:

- Threads `BLOCKED` waiting for a monitor.
- Threads in `WAITING` or `TIMED_WAITING`.
- Stack traces pointing to critical sections or lock acquisitions.
- Deadlocks detected by the JVM.

A thread dump does not prove a `volatile` field is used properly or that there is no data race. It is a snapshot of thread state at the moment of capture.

### 19.2. JFR Monitor and Thread Events

JFR can record monitor contention, thread parks, execution samples, and related events. You can start a recording:

~~~bash
jcmd <pid> JFR.start name=concurrency settings=profile duration=120s filename=concurrency.jfr
~~~

Open the recording with Java Mission Control to find lock contention, park durations, and CPU usage. Specific events and detail levels depend on the JDK and recording settings.

### 19.3. Reading Bytecode

To inspect a class's bytecode:

~~~bash
javap -c -p -v Counter.class
~~~

Bytecode helps identify the load/add/store sequence in `count++`. However, bytecode does not show all memory barriers or native instructions the JIT will emit. To inspect compiler behavior, use compilation logs or appropriate JIT assembly tools.

## 20. Summary Comparison Table

| Mechanism | Visibility | Ordering | Atomic read-modify-write | Mutual exclusion |
|---|---|---|---|---|
| Unsynchronized plain field | No general inter-thread guarantee | No HB between threads | No | No |
| `volatile` field | Yes, for volatile accesses per HB | Yes | Not automatically | No |
| `AtomicInteger`/`AtomicReference` | Yes, per API memory semantics | Yes | Yes, for provided atomic operations | Does not lock monitor |
| `synchronized` | Yes, via unlock/lock | Yes, via monitor HB | Yes, if entire sequence is protected by the same monitor | Yes |
| `Lock` | Yes, via lock/unlock | Yes, per `Lock` contract | Yes, if operations are inside critical section | Yes |
| `LongAdder` | Yes, per concurrent class contract | Yes, for class operations | Atomic increment per cell; reading sum is not a global atomic snapshot | Not a lock protecting invariants |

"Atomic read-modify-write" in the table refers to specific API operations; it does not mean arbitrary multi-operation sequences on an atomic class automatically form a transaction.

## 21. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `volatile` makes `count++` atomic | Individual volatile reads/writes are atomic; read-modify-write consists of multiple actions |
| `volatile` is only for booleans | `volatile` applies to fields of many types, including references and primitives |
| `volatile` writes directly to RAM | The JMM defines visibility/ordering; implementations use cache coherence and appropriate memory barriers |
| Reading `volatile` is enough to protect all other fields | Requires proper publication order and HB relationships; post-publication mutations need separate synchronization |
| A `volatile` reference makes the object graph thread-safe | Only that reference field has volatile semantics; mutable internal objects need their own mechanisms |
| Two `volatile` fields form a consistent snapshot | Each field is accessed separately; the pair is not updated as a single transaction |
| `AtomicInteger` is just a `volatile int` | Atomic classes provide read-modify-write operations such as CAS/increment |
| `LongAdder` replaces `AtomicLong` everywhere | `LongAdder` suits high-contention statistical counters; `sum` is not an atomic snapshot for invariants |
| `synchronized` is always slower than `volatile` | The two mechanisms have different semantics; choose correctness first, then benchmark |
| `Thread.sleep` creates happens-before | `sleep` does not establish a synchronization relationship between two threads |
| Failing to reproduce a race in tests means no race exists | Buggy interleavings can be rare; use `jcstress` and JMM analysis |
| `volatile` fixes check-then-act | Requires atomic state transitions or a lock protecting the whole sequence |

## Key Takeaways

`volatile` guarantees visibility and ordering for reads and writes of a volatile field under the Java Memory Model. A volatile write and a corresponding volatile read create a synchronizes-with relationship, thereby forming happens-before with preceding and subsequent operations in program order. This is useful for stop flags, publishing immutable snapshots, and publishing prepared data.

Each individual volatile read or write is atomic, yet compound operations such as `count++`, `balance += amount`, and check-then-act can still be interleaved. Use `AtomicInteger` or `AtomicReference` for appropriate atomic updates; use `LongAdder` for multi-writer statistical counters when a non-atomic `sum` snapshot is acceptable; use `synchronized` or `Lock` when protecting a sequence of operations or multi-field invariants. Choose the mechanism according to required semantics, then verify contention and performance under realistic workloads.
