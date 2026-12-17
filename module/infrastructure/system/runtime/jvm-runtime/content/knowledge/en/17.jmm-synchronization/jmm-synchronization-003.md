# Data Races, Reordering, and the Limits of Repeated Test Runs

A Java program can run correctly across thousands of test runs and still contain a concurrency bug. The reason is that a single run only observes one specific execution schedule; meanwhile, the Java Memory Model (JMM) permits many different ways of ordering and observing operations if the program does not establish sufficient synchronization relationships. An outcome that does not appear during testing does not prove that the outcome is forbidden by the JMM.

Three concepts need to be understood together: **data race**, **reordering**, and **happens-before**. A data race occurs when conflicting accesses to the same variable are not ordered by happens-before. Reordering is how the compiler, JIT, or CPU alters internal execution order within the bounds permitted by the JMM. Happens-before is the relationship a program uses to publish data and constrain the observed order between threads.

This lesson belongs to the **JMM and Synchronization** chapter of the RUNTIME_JVM_RUNTIME module. The content focuses on identifying data races, understanding valid outcomes under the JMM, choosing synchronization mechanisms, and accurately assessing the limits of stress testing.

## 1. What Is a Data Race?

According to the JMM, two operations accessing the same variable conflict if at least one operation is a write. A **data race** exists when there are two conflicting operations that are not ordered by a happens-before relationship.

Here, a variable can be:

- An instance field of an object.
- A static field.
- An element of an array.
- A variable accessed through multiple object references that in fact point to the same storage location.

Example:

    class Counter {
        int value;
    }

    Counter counter = new Counter();

    // Thread A
    counter.value = 10;

    // Thread B
    int current = counter.value;

If two threads can execute these two operations without a happens-before relationship and without using an appropriate synchronization mechanism, the conflicting write and read create a data race. Thread B has no guarantee of observing the value 10 merely because Thread A performed the assignment earlier in real time as seen by an observer.

A data race is a memory model concept. It does not require two operations to execute at the exact same instant on two CPU cores. What matters is that there is no happens-before relationship ordering the conflicting accesses.

### 1.1 Data Race vs. Race Condition

The two terms are related, but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Data race | Conflicting accesses to the same variable that are not ordered by happens-before. | One thread writes a plain field while another thread reads that field without synchronization. |
| Race condition | Business outcome depends on the order or timing of concurrent operations. | Two requests both check remaining quantity and then both deduct inventory. |

A program can avoid data races and still have a business-level race condition. For example, individual operations on `ConcurrentHashMap` are thread-safe, yet the sequence `containsKey` followed by `put` can still be non-atomic if two threads execute it concurrently. Conversely, a data race can make outcomes indeterminate relative to the developer's expectations even when no business error has yet been observed in testing.

### 1.2 Not Every Share Creates a Data Race

Multiple threads concurrently reading immutable state after it has been safely published do not create a data race because there are no competing write operations. Data sharing can be safe if:

- The object is immutable and safely published.
- Mutable accesses are protected by the same monitor.
- Appropriate fields are declared `volatile`.
- Data is managed using atomic or concurrent utilities that have memory consistency contracts.
- Ownership is partitioned so that each piece of mutable state is accessed by only one thread.

The goal is not to avoid all data sharing, but to make clear who is allowed to read/write, when data is published, and which mechanism orders the operations.

## 2. The JMM, Program Order, and Happens-Before

The JMM specifies which values a read may observe in a multithreaded program. The JVM can optimize, but the results must conform to the rules of the memory model.

### 2.1 Program Order

Within a single thread, operations execute according to sequential program semantics. The JMM calls the ordering relationship within one thread program order. The compiler can reorder machine instructions if doing so does not change the behavior observable by that thread under Java semantics and does not violate inter-thread JMM constraints.

Example:

    int first = 1;
    int second = 2;
    int total = first + second;

The compiler can keep values in registers, fold computations, or reorder machine instructions, as long as the observable result for the thread remains equivalent to a valid Java program.

### 2.2 Happens-Before

Happens-before is a memory ordering relationship. If operation A happens-before operation B, the effects of A are guaranteed to be observable at B under the JMM rules.

This relationship is formed from:

1. **Program order:** each operation in a thread happens-before operations that follow it in the same thread.
2. **Synchronizes-with:** certain synchronization operations create edges between threads.
3. **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

Some important synchronizes-with relationships:

| Mechanism | Relationship |
|---|---|
| Volatile | A write to a volatile field synchronizes-with subsequent reads of the same field in synchronization order. |
| Monitor | Unlocking a monitor synchronizes-with the subsequent lock on the same monitor. |
| Thread start | Operations before calling `Thread.start()` happen-before operations in the new thread. |
| Thread termination | Operations in a thread happen-before another thread detects that the thread has terminated, for example when `join()` returns. |
| Class initialization | Completion of class initialization is synchronized with subsequent uses of the class according to Java rules. |
| Concurrent utilities | APIs such as `BlockingQueue`, `ExecutorService`, `Future`, and concurrent collections define their own memory consistency effects. |

Happens-before is not wall-clock time. Two operations can occur earlier/later in real time and still have no happens-before relationship if the program does not create an appropriate synchronization edge.

### 2.3 Default Initialization Is a Separate Guarantee

The JMM specifies that default initialization of an object occurs before the first action of any thread. Therefore, fields and array components have type-appropriate default values, not random uninitialized data.

That does not automatically publish the values written later by a constructor or a thread. For another thread to observe those business values, safe publication through happens-before is required.

## 3. Reordering: Why Observed Order Can Differ from Source Code

### 3.1 Reordering Is Not Necessarily the CPU Swapping Two Instructions

Reordering is a general term for optimizations that can make the observed order across threads differ from reading source code sequentially line by line. It can come from:

- The compiler optimizing expressions, eliminating redundant loads/stores, or keeping values in registers.
- The JIT compiling based on assumptions and profiling, then changing how memory is accessed.
- The CPU executing instructions internally in an order different from program order, using store buffers or cache coherence protocols.
- The memory subsystem and hardware architecture providing different levels of ordering.

There is no need to prove which specific swap a CPU performed. The question to ask is: is that observed outcome allowed by the JMM when the program lacks happens-before?

### 3.2 The JMM Protects Properly Synchronized Programs, Not All Optimizations

When a program is properly synchronized, the JMM imposes constraints so that critical operations are observed in the required order. When a data race exists, many outcomes that defy sequential intuition can become valid.

This does not mean the JVM is allowed to arbitrarily return any imaginable value. Outcomes must still obey read/write rules, program order, synchronization order, causality, and other JMM constraints. However, if code has a data race, you cannot rely on a specific order that the program has not established.

### 3.3 The Compiler Can Keep Values in Registers

Example:

    class StopFlag {
        boolean done;

        void run() {
            while (!done) {
                // wait for another thread to set done = true
            }
        }
    }

    StopFlag flag = new StopFlag();

    // Reader thread
    flag.run();

    // Writer thread
    flag.done = true;

The `done` field is not volatile and is not protected by a monitor. The reader has a data race with the writer. The JIT can optimize the loop under the assumption that no synchronized write modifies the value the thread is reading; the program may keep looping even after the writer has assigned `true`.

Declare `volatile`:

    class StopFlag {
        volatile boolean done;

        void run() {
            while (!done) {
                Thread.onSpinWait();
            }
        }
    }

`volatile` makes the reads actually participate in the synchronization rules of the JMM. When the reader observes the volatile write setting `done` to `true`, it can exit the loop in accordance with the contract.

## 4. Litmus Test: Message Passing

A litmus test is a small example designed to ask whether a specific observed outcome is permitted by the memory model. It is useful for understanding the JMM, but running a manual test many times is not complete proof of all possible behaviors.

### 4.1 Unsynchronized Version

    class Message {
        int data = 0;
        boolean ready = false;
    }

    Message message = new Message();

    // Writer thread
    message.data = 42;
    message.ready = true;

    // Reader thread
    if (message.ready) {
        System.out.println(message.data);
    }

A developer might expect that if the reader sees `ready` as `true`, then `data` must definitely be `42`. However, `ready` and `data` are both plain fields. Reading `ready` as `true` does not create a synchronizes-with edge with the writer. There is no happens-before guaranteeing that constructor writes or the `data` write are published through `ready`.

The outcome where the reader sees `ready = true` but `data = 0` is an outcome permitted by the JMM. The cause can be explained through visibility or reordering; there is no reason to assume that source code actually executes strictly in line-by-line order at every layer.

### 4.2 Fixing with a `volatile` Flag

    class Message {
        int data = 0;
        volatile boolean ready = false;
    }

    Message message = new Message();

    // Writer thread
    message.data = 42;
    message.ready = true; // volatile write

    // Reader thread
    if (message.ready) {  // volatile read
        System.out.println(message.data);
    }

If the reader reads the `true` value published by the writer's volatile write, the volatile write synchronizes-with the corresponding volatile read. By transitivity:

    writer: data = 42
        happens-before
    writer: volatile write ready = true
        synchronizes-with
    reader: volatile read ready == true
        happens-before
    reader: read data

Therefore, the reader observes `data = 42`. The `volatile` flag publishes operations that occurred before the volatile write; it does not automatically protect mutations that occur afterward.

### 4.3 Fixing with a Monitor

    class Message {
        int data;
        boolean ready;
    }

    final Object lock = new Object();
    Message message = new Message();

    // Writer
    synchronized (lock) {
        message.data = 42;
        message.ready = true;
    }

    // Reader
    synchronized (lock) {
        if (message.ready) {
            System.out.println(message.data);
        }
    }

The writer's monitor unlock happens-before the reader's subsequent lock on the same monitor. Because both threads use the same lock, the reader observes the writes performed before the writer unlocked.

If the writer and reader use two different lock objects, this relationship is not created. Merely having the `synchronized` keyword in both places is not enough; they must synchronize on the same monitor or use a mechanism with an equivalent contract.

## 5. Litmus Test: Store Buffering

Another well-known example shows that two threads can both read initial values even though each thread wrote one variable before reading the other.

    int x = 0;
    int y = 0;
    int r1 = -1;
    int r2 = -1;

    // Thread 1
    x = 1;
    r1 = y;

    // Thread 2
    y = 1;
    r2 = x;

With `x` and `y` as plain fields, the outcome `r1 = 0` and `r2 = 0` is permitted by the JMM. One intuitive explanation is that each thread can read the old value of the variable written by the other thread while its own store has not yet been observed by the other thread.

If both `x` and `y` are `volatile`:

    volatile int x = 0;
    volatile int y = 0;

    // Thread 1
    x = 1;
    r1 = y;

    // Thread 2
    y = 1;
    r2 = x;

The outcome where both `r1 = 0` and `r2 = 0` is no longer valid under the synchronization order of `volatile`. For both reads to see `0`, the required ordering would form a cycle contradicting the total synchronization order and program order.

This example shows that `volatile` is not just "re-reading from RAM". It participates in the JMM's ordering rules and constrains the outcomes threads can observe.

## 6. Mechanisms That Create Happens-Before

### 6.1 Volatile

`volatile` is suitable when you need to publish a single state or value whose read/write operations have appropriate semantics.

    class ServiceState {
        private volatile boolean running = true;

        void stop() {
            running = false;
        }

        void work() {
            while (running) {
                doOneUnit();
            }
        }
    }

A volatile write has release semantics and a volatile read has acquire semantics in common interpretation. Reading the same volatile field after a volatile write creates a synchronization relationship under the JMM.

`volatile` does not make a sequence of operations atomic. For example:

    volatile int count;
    count++; // not an atomic operation

The increment consists of reading, adding, and writing. Two threads can read the same value and write the same result, losing one increment. Use `AtomicInteger.incrementAndGet()` or protect with a monitor when atomic updates are needed.

### 6.2 Synchronized

`synchronized` protects a critical section with a monitor:

    class SafeCounter {
        private int count;

        synchronized void increment() {
            count++;
        }

        synchronized int get() {
            return count;
        }
    }

Calls on the same instance use the same monitor. The unlock of one call happens-before the next lock on that monitor. Accesses protected by the same lock have ordering and atomicity at the critical-section level.

If the same state is accessed outside `synchronized`, the guarantee can be broken. A consistent rule is needed: every access to mutable state must follow the same protection mechanism.

### 6.3 Atomic Classes

Classes such as `AtomicInteger`, `AtomicLong`, and `AtomicReference` provide atomic operations along with documented memory effects. They typically use compare-and-set (CAS) to update state without locking a monitor at the API layer.

    AtomicInteger counter = new AtomicInteger();

    int next = counter.incrementAndGet();

Atomic does not mean every multi-step business sequence is automatically atomic. If you need to check and update multiple fields together, consider an immutable state object swapped via `AtomicReference`, or use an appropriate lock.

### 6.4 Thread Start, Join, and Concurrent Utilities

Operations before `Thread.start()` happen-before operations in the new thread. Operations in a thread happen-before another thread detects that the thread has terminated, for example when `join()` returns.

Concurrent utilities have memory consistency effects:

- Putting an object into a `BlockingQueue` and taking an object from the queue creates a publication relationship according to the API contract.
- `ExecutorService` guarantees that operations before submitting a task are published to the task.
- `Future.get()` has a memory consistency effect between the computation and the thread retrieving the result.
- Concurrent collections specify the relationship between updating and observing entries.

Do not infer that any collection is thread-safe merely because multiple threads can call its methods. You must read the API contract and ensure the entire business operation sequence is properly coordinated.

## 7. Safe Publication and Immutable Objects

An object initialized in thread A and then shared with thread B needs to be published through a mechanism that creates happens-before. Common approaches:

- Write the reference to a `volatile` field and have another thread read the same field.
- Write and read the reference inside critical sections using the same monitor.
- Initialize the object before `Thread.start()` and pass the reference to the new thread.
- Place the object into a concurrent queue or collection with a memory consistency contract.
- Use a static holder / class initialization for a suitable lazy singleton.

Immutable objects help reduce the need for synchronization after publication. `final` fields must be assigned in the constructor, and `this` must not escape before the constructor completes to receive the special initialization safety of `final` fields.

Example:

    final class Endpoint {
        final String host;
        final int port;

        Endpoint(String host, int port) {
            this.host = host;
            this.port = port;
        }
    }

If an object is safely published and undergoes no mutation after the constructor, multiple threads can read it concurrently without locking for each read. `final` does not make the referenced object immutable if the field points to a mutable collection.

## 8. Why Repeated Test Runs Do Not Prove a Program Is Safe

A stress test can be useful for finding bugs, but it cannot replace JMM analysis. There are many reasons a data race may not reproduce during testing.

### 8.1 Tests Only Observe a Subset of Execution Schedules

The scheduler decides which thread runs, how long it runs, and when it is preempted. One million runs still explore only a subset of possible execution schedules. A rare interleaving may appear only under load, a different CPU count, GC timing, or other runtime conditions.

No finite number of iterations proves by itself that every interleaving has been checked. If code lacks happens-before, tests cannot turn unguaranteed behavior into guaranteed behavior.

### 8.2 Hardware Can Mask Bugs

A CPU architecture with stronger ordering than another can make certain programs with data races appear to run stably. For example, code might rarely exhibit failures on an x86 machine yet expose them on ARM or another platform.

This does not mean the JMM changes per CPU. The JMM is the Java contract; CPUs and JVMs simply have different implementations within the bounds of that contract. Correct code must rely on happens-before, not on an accidental ordering level of current hardware.

### 8.3 JIT and Compilation State Change Observed Behavior

A short-running test may run mostly in the interpreter or low-tier compiled code. After warmup, the JIT can inline, hoist loads, keep values in registers, or optimize loops in ways that make visibility bugs more likely to surface.

Conversely, adding logging, breakpoints, or a debugger can alter timing and make the bug temporarily disappear. Disabling the JIT or enabling a debug flag is also not a fix for a data race; it merely changes execution conditions.

### 8.4 Sleep, Yield, and Println Do Not Create Happens-Before

The following are not data publication mechanisms:

    Thread.sleep(10);
    Thread.yield();
    System.out.println("ready");

`sleep` and `yield` affect scheduling; they do not create memory synchronization relationships between business operations. `println` may use internal locks or synchronized I/O in its implementation, but you should not rely on that side effect to publish objects or protect state.

If a test adds `sleep` between writer and reader and sees the right result, that only indicates one specific schedule occurred. It does not prove the reader always sees fresh data.

### 8.5 Tests Can Accidentally Fix the Bug

A test harness can add unintended synchronization:

- Using `CountDownLatch` or a Barrier to control order.
- Using `synchronized` in a helper or assertion.
- Reading results after joining all workers.
- Logging through a logger that uses locks.
- Using thread-safe collections while production uses plain fields.

These mechanisms can create happens-before and make test behavior differ from production. That does not make the test useless; you simply need to understand which protocol the test is checking and which synchronization mechanisms were added.

## 9. Targeted Concurrency Testing

### 9.1 Unit Tests for a Synchronized Protocol

If the goal is to test an intentional protocol, use a latch, barrier, semaphore, or executor to explicitly control ordering. This test verifies logic when steps occur in the designed sequence.

Example:

    CountDownLatch published = new CountDownLatch(1);
    AtomicReference<Config> shared = new AtomicReference<>();

    Thread writer = new Thread(() -> {
        shared.set(new Config(8080));
        published.countDown();
    });

    Thread reader = new Thread(() -> {
        try {
            published.await();
            Config config = shared.get();
            assertEquals(8080, config.port());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    });

`countDown`/`await` and `AtomicReference` have synchronization contracts. The test verifies a safe publication path; it does not prove that an unsynchronized plain field would also be safe.

### 9.2 Stress Testing with Multiple Threads and Iterations

Stress tests can increase the chance of hitting rare interleavings by repeating workloads, varying worker counts, and running across multiple environments. They are useful for finding bugs, but a negative result is not proof that there is no data race.

When designing a stress test:

1. Keep the workload close to production code paths.
2. Avoid adding synchronization that is not present in the code under test.
3. Explicitly state expected, acceptable, and forbidden outcomes.
4. Run multiple forks/processes if needed to reduce the influence of stale JVM state.
5. Test across representative JDK versions, architectures, and load levels.
6. Use timeouts and safe shutdown mechanisms so tests do not hang indefinitely.
7. When an anomalous result is found, record the seed, configuration, logs, and reproduction steps.

### 9.3 Using OpenJDK jcstress

`jcstress` is a harness dedicated to testing concurrency and JMM-related behaviors. It allows defining actors, state, and acceptable or forbidden outcomes, then runs many execution combinations on the JVM.

Example skeleton for store buffering:

    @JCStressTest
    @State
    @Outcome(id = "0, 0", expect = Expect.ACCEPTABLE)
    @Outcome(id = "0, 1", expect = Expect.ACCEPTABLE)
    @Outcome(id = "1, 0", expect = Expect.ACCEPTABLE)
    @Outcome(id = "1, 1", expect = Expect.ACCEPTABLE)
    public class PlainStoreBuffering {
        int x;
        int y;

        @Actor
        public void actor1(II_Result result) {
            x = 1;
            result.r1 = y;
        }

        @Actor
        public void actor2(II_Result result) {
            y = 1;
            result.r2 = x;
        }
    }

This is an illustrative skeleton; a `jcstress` project requires appropriate dependencies and build configuration. With plain variables, the `0,0` outcome is acceptable. If you change both `x` and `y` to `volatile`, `0,0` becomes a forbidden outcome under volatile ordering rules.

`jcstress` increases confidence when examining a small behavior, but it does not prove an entire application is correct. Nor does it replace code review, ownership analysis, API contract checks, and system testing.

### 9.4 Distinguishing Testing Tools and Diagnostic Tools

| Tool | Useful for | Cannot prove |
|---|---|---|
| Unit test | Business logic and defined synchronization protocols. | Absence of data races across all execution schedules. |
| Stress test | Finding rare bugs across many runs and varied schedules. | That every unobserved outcome is forbidden by the JMM. |
| jcstress | Testing small concurrency/JMM outcomes. | That the entire application and all data paths are thread-safe. |
| Thread dump | Stacks, thread states, deadlocks, and lock waits at capture time. | That a write has been observed by another thread. |
| JFR | Scheduling, lock contention, thread parking, and runtime events. | Proving a field has no data race. |
| Debugger/logging | Investigating control flow and observed data. | That production behavior is unaffected by instrumentation. |

## 10. Common Design Mistakes

### 10.1 Using `volatile` for a Counter and Assuming Increment Is Atomic

    class RequestCounter {
        volatile int count;

        void increment() {
            count++;
        }
    }

Two threads can both read 10, both add 1, and both write 11. One increment is lost. `volatile` guarantees visibility/ordering for individual reads/writes, but does not combine read-modify-write into a single atomic operation.

Fix with `AtomicInteger`:

    class RequestCounter {
        private final AtomicInteger count = new AtomicInteger();

        void increment() {
            count.incrementAndGet();
        }
    }

Or use `synchronized` if multiple fields need to be updated as a shared invariant.

### 10.2 Check-Then-Act Across Multiple Separate Operations

    if (!cache.containsKey(key)) {
        cache.put(key, loadValue(key));
    }

Even when `cache` is a `ConcurrentHashMap`, the two operations `containsKey` and `put` do not form a transaction. Two threads can both see the key is absent and both call `loadValue`.

If the semantics fit, use `computeIfAbsent` or another synchronization protocol. Note that the mapping function must adhere to the collection's contract and avoid inappropriate side effects.

### 10.3 Sharing Mutable Objects Without Defining Ownership

An object can be safely published initially, yet multiple threads mutate its fields afterward. Safe publication does not make all subsequent mutations automatically safe.

Design approaches:

- Use immutable objects and swap the entire reference on update.
- Have one thread own the state while other threads send messages.
- Use locks to protect the entire invariant.
- Use atomic state if the operation fits CAS.
- Use concurrent collections for data structures supported by the API.

### 10.4 Relying on Source Code Order to Infer Visibility

Seeing a writer assign a field before assigning a reference does not mean the reader is guaranteed to see both writes. You must find a happens-before edge between writer and reader. Without an edge, source order in one thread does not automatically become a visibility guarantee for another thread.

## 11. Process for Analyzing a Suspected Data Race

When a bug appears only intermittently or a shared variable holds a stale value, analyze in order:

1. **Identify the specific variable:** which field, array element, or reference is accessed by multiple threads?
2. **List every read/write:** find accessors, callbacks, listeners, lambdas, and reflection paths if any.
3. **Find conflicts:** is there at least one write and another thread reading/writing the same variable?
4. **Find happens-before:** does `volatile`, the same monitor, `start`/`join`, a concurrent API, or another mechanism create an edge?
5. **Check transitivity:** is there a synchronization chain connecting the write operation to the read operation?
6. **Check compound operations:** does a business operation consist of multiple reads/writes where individual operations are not sufficiently atomic?
7. **Evaluate ownership:** is the object shared or does `this` escape before initialization completes?
8. **Choose a fix mechanism:** immutable object, `volatile`, `synchronized`, atomic, concurrent utility, or message passing.
9. **Write targeted tests:** unit tests for the protocol, stress tests/`jcstress` for concurrency outcomes.
10. **Re-measure performance:** synchronization can add contention; only optimize after preserving correct semantics.

A simple happens-before diagram can help check:

    Thread A:
      write field
        |
      volatile write / unlock / queue put
        |
        | synchronizes-with
        v
    Thread B:
      volatile read / lock / queue take
        |
      read field

If you cannot point to a path connecting the write to the read, do not assume the data has been published.

## 12. Things You Cannot Conclude from a Test Run

| Observation | Cannot conclude that |
|---|---|
| Test passes 100,000 times | No remaining execution schedule can expose a data race. |
| Fails only on ARM machines | The JMM has different rules on ARM; this may be a difference in how implementations expose the bug. |
| Adding `sleep` makes the bug disappear | `sleep` fixed visibility or created happens-before. |
| Adding `println` makes the bug disappear | Logging is a valid synchronization mechanism for application state. |
| Works when running with the interpreter | The JIT is the sole cause; disabling the JIT is a valid fix. |
| Reading a reference atomically | The object is safely published and internal fields are always visible. |
| Using a `volatile` reference | Mutable fields inside the object are automatically thread-safe. |
| Every method of a concurrent collection is individually thread-safe | A sequence of multiple methods forms an atomic business operation. |
| Thread dump shows no error | There is no data race; thread dumps are not a JMM proof tool. |

## 13. Checklist Before Concluding Code Is Thread-Safe

- Each mutable field has a clear ownership rule.
- Every pair of conflicting accesses is ordered by happens-before or protected by an equivalent mechanism.
- Data publication does not rely on timing, `sleep`, `yield`, `println`, or source code order.
- Read-modify-write operations requiring atomicity are performed using locks or atomic operations.
- Objects are published after their constructor completes; `this` does not escape.
- `final` fields are properly assigned in the constructor; mutable child objects have their own protection mechanism.
- Concurrent utilities are used according to their memory consistency contracts.
- Tests do not accidentally add synchronization that alters the protocol under test.
- Stress tests and `jcstress` are treated as bug-finding tools, not absolute proofs.
- Conclusions are based on the JMM and API contracts, not on whether bugs appeared across some number of runs.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| If the writer runs before the reader in real time, the reader must see the write. | Happens-before is required; observed time does not automatically create memory relationships. |
| A data race only occurs when two threads write the same variable. | One write and one read not ordered by happens-before is sufficient to create a data race. |
| Reordering is always the CPU swapping instructions. | It can be caused by the compiler/JIT, CPU, or representation optimizations; what matters is the observable JMM outcome. |
| `volatile` makes all operations on an object atomic. | `volatile` provides visibility/ordering for the volatile field; compound operations and other fields still need protection. |
| Atomic read/write means there is no race condition. | A sequence of business operations can still be non-atomic. |
| `Thread.sleep()` gives another thread time to see the data. | `sleep` does not create happens-before. |
| The longer a test runs, the more it proves correctness. | Tests only explore finitely many execution schedules; they do not replace memory model reasoning. |
| Running cleanly on x86 is enough. | Other architectures may expose JMM outcomes that were already permitted. |
| The JIT causes data races. | The JIT must obey the JMM; the data race lies in how the program accesses/shares state. |
| `jcstress` proves the entire application is thread-safe. | `jcstress` examines specific concurrency tests; it does not cover all application behavior. |

## 15. Self-Check

**Scenario 1:** Thread A writes a plain field; Thread B reads that field. There is no lock or `volatile`. Is there a data race?

**Hint:** Yes, if the two conflicting accesses are not ordered by happens-before.

**Scenario 2:** The writer sets `data = 42` then `ready = true`; the reader sees `ready = true` but `data = 0`. Can this outcome be permitted when both fields are plain?

**Hint:** Yes. Reading `ready` does not create a synchronizes-with edge if `ready` is not `volatile` and there is no other synchronization mechanism.

**Scenario 3:** What does changing `ready` to `volatile` accomplish?

**Hint:** Volatile write/read creates synchronizes-with; operations before the write are published to operations after the read.

**Scenario 4:** Two threads both execute `count++` on a `volatile int`. Can updates be lost?

**Hint:** Yes. Read-modify-write is not a single atomic operation; use `AtomicInteger` or a monitor.

**Scenario 5:** A stress test runs one million times without seeing a stale value. Can we conclude there is no data race?

**Hint:** No. Finite tests do not cover all schedules; happens-before analysis is required.

**Scenario 6:** Does adding `Thread.sleep()` after the write fix a visibility bug?

**Hint:** No. `sleep` does not create happens-before.

**Scenario 7:** Why does a bug not appear on an x86 machine yet appear on ARM?

**Hint:** Two platforms may differently expose outcomes that the JMM already permits when code lacks synchronization. Fix it with happens-before rather than depending on hardware ordering.

## Conclusion

A data race is a conflicting read/write not ordered by happens-before. When a data race exists, the compiler, JIT, and CPU may perform valid optimizations that make observed order differ from source-reading intuition. `volatile`, `synchronized`, atomic classes, thread lifecycle, and concurrent utilities provide synchronization mechanisms with specific memory consistency contracts. Repeated test runs, `sleep`, logging, or a debugger can help find bugs, but they do not prove code has no data race. Identify every conflicting access, trace the happens-before path, and choose a synchronization mechanism based on the semantics that need protection.
