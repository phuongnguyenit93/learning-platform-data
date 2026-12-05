# Limitations of volatile for Read-Modify-Write Operations

## 1. The problem: seeing the new value does not mean atomic updates

In the Java Memory Model (JMM), the `volatile` keyword helps threads see new writes according to synchronization rules and establishes the necessary memory ordering. Therefore, it is suitable for simple state flags, such as notifying a thread that a task needs to stop.

However, `volatile` **does not turn a read–compute–write sequence into an atomic operation**. This is a particularly important limitation for the expression:

```java
private volatile int count;

void increment() {
    count++;
}
```

At first glance, since `count` is volatile, it might seem that every increment is visible. In reality, `count++` still consists of multiple steps: reading the value, adding 1, and writing the result. Two threads can read the same value and write the same result, causing an increment to be lost (*lost update*).

This lesson focuses on Java knowledge that still applies in modern applications:

- Distinguishing **visibility**, **ordering**, and **atomicity**.
- Understanding the *happens-before* relationship of a volatile write and read.
- Identifying read–modify–write and check–then–act operations that are not atomically protected.
- Choosing `AtomicInteger`, `synchronized`, `Lock`, or `LongAdder` for the right purpose.
- Knowing when volatile is sufficient and when a state consisting of multiple variables needs to be protected.

## 2. What does volatile guarantee?

A volatile field is a variable with special access rules under the JMM. When one thread writes to a volatile field and another thread reads that field after the write in synchronization order, the read can observe the written value and the memory operations before the write are published according to the *happens-before* relationship.

Three concepts need to be separated:

| Concept | Question | Does volatile support it? |
| --- | --- | --- |
| **Visibility** | Can another thread observe the written value? | Yes, through volatile read/write rules and happens-before |
| **Ordering** | Can preceding/following memory operations be observed out of order? | Yes, volatile imposes memory ordering constraints |
| **Atomicity** | Does an entire multi-step computation occur as a single unit? | No, if it is a read–modify–write or check–then–act operation |

### 2.1. A volatile read and a volatile write

```java
class SharedState {
    volatile boolean ready;
    int result;
}
```

One thread prepares the data and publishes the flag:

```java
// Luồng producer
state.result = 42;
state.ready = true;
```

Another thread waits for the flag and reads the data:

```java
// Luồng consumer
if (state.ready) {
    System.out.println(state.result); // quan sát 42
}
```

When the consumer thread reads the write `ready = true`, that volatile write *synchronizes-with* the corresponding volatile read. Operations before the write in the producer *happens-before* operations after the read in the consumer. Therefore, the `result` value written before publishing the flag can be read correctly in the consumer thread.

Relationship diagram:

```text
Producer                         Consumer
--------                         --------
result = 42
    |
ready = true  -----------------> đọc ready == true
  volatile write                 volatile read
    |                                  |
    +---------- happens-before -------+
                                       |
                                  đọc result
```

This example has a single publication of data, with no other thread continuing to modify `result` concurrently. If there are multiple updates to `result` after publication, synchronization must be designed for those updates; the initial volatile flag does not automatically protect all future accesses.

### 2.2. volatile does not lock threads

Volatile reads and writes are synchronization actions under the JMM, but they **do not create a mutually exclusive critical section** like a `synchronized` monitor or a lock. Multiple threads can still interleave execution of code blocks using the same volatile variable.

Therefore, volatile can solve the problem of a thread not seeing a stop flag, but it is not enough to protect a counter incremented concurrently by multiple threads.

## 3. Why is count++ not atomic?

Consider the declaration:

```java
private volatile int count = 0;

void increment() {
    count++;
}
```

In meaning, the increment is equivalent to the sequence of operations:

```text
1. Đọc count vào một giá trị tạm.
2. Tính giá trị tạm + 1.
3. Ghi giá trị mới trở lại count.
```

Each read and write of the volatile field still follows volatile rules. However, **all three steps are not a single operation**.

### 3.1. Lost update scenario

Initially `count = 0`, two threads both call `increment()`:

| Time | Thread A | Thread B | Value in field |
| --- | --- | --- | ---: |
| 1 | Read `count` → 0 | | 0 |
| 2 | | Read `count` → 0 | 0 |
| 3 | Compute 0 + 1 → 1 | | 0 |
| 4 | | Compute 0 + 1 → 1 | 0 |
| 5 | Write `count = 1` | | 1 |
| 6 | | Write `count = 1` | 1 |

Two threads performed two increments, yet the final value is 1. One thread's update was overwritten by a result computed from the stale value read by the other thread.

`volatile` ensures each individual read/write of a volatile field obeys memory rules; it **does not merge** reading, computing, and writing into an uninterruptible unit.

### 3.2. Similar forms that are also non-atomic

Not only `++`; the following expressions are also read–modify–write or check–then–act sequences:

```java
volatile int balance;
volatile boolean initialized;
volatile String state;

balance += 100;                 // đọc, cộng, ghi
balance = balance + 100;        // tương tự
initialized = !initialized;     // đọc, phủ định, ghi
state = state + "-ready";       // đọc tham chiếu, tạo chuỗi, ghi

if (balance >= 100) {
    balance -= 100;             // kiểm tra và trừ không nguyên tử cùng nhau
}
```

A single assignment such as `balance = 100` is one volatile write. However, that does not make a multi-step business condition atomic. When the requirement is “only deduct money if the balance is sufficient”, **both the check and the update** must be protected within the same synchronization region.

## 4. Example reproducing a volatile counter with lost updates

The example below uses `ExecutorService` and `CountDownLatch` (concurrency APIs available since Java 5). The exact result depends on scheduling; the program can produce a value smaller than the expected total number of increments.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VolatileCounterDemo {
    static final class Counter {
        private volatile int value;

        void increment() {
            value++;
        }

        int get() {
            return value;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int threadCount = 8;
        int incrementsPerThread = 100_000;
        Counter counter = new Counter();

        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        CountDownLatch done = new CountDownLatch(threadCount);

        for (int i = 0; i < threadCount; i++) {
            pool.execute(() -> {
                try {
                    for (int j = 0; j < incrementsPerThread; j++) {
                        counter.increment();
                    }
                } finally {
                    done.countDown();
                }
            });
        }

        try {
            done.await();
        } finally {
            pool.shutdown();
        }

        int expected = threadCount * incrementsPerThread;
        System.out.println("Expected: " + expected);
        System.out.println("Actual:   " + counter.get());
    }
}
```

The expected total is 800,000, but it cannot be claimed that the program will always print a specific number less than 800,000: execution schedules can vary across runs and environments. What needs to be demonstrated is that **volatile does not provide an atomicity guarantee for incrementing**; a run that happens to produce the right result does not prove the code is safe.

In the example, `done.await()` waits for all tasks to finish. That ensures reading the result happens after the tasks have completed; it does not fix the lost update bugs that occurred during the `increment()` calls.

## 5. Approach 1: using AtomicInteger for a single counter

If the state to be updated is an independent integer and common operations are incrementing, decrementing, or adding, `AtomicInteger` is a direct choice:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        return value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

`incrementAndGet()` performs the increment and returns the post-increment value as a single atomic operation. Other useful methods:

| Method | Meaning |
| --- | --- |
| `get()` | Read the current value |
| `set(newValue)` | Write the value |
| `getAndIncrement()` | Increment by 1, return the value before incrementing |
| `incrementAndGet()` | Increment by 1, return the value after incrementing |
| `addAndGet(delta)` | Add delta, return the value after adding |
| `getAndAdd(delta)` | Add delta, return the value before adding |
| `compareAndSet(expected, update)` | Update only if the current value equals expected |
| `updateAndGet(function)` | Compute and update using a function, return the new value |

Example:

```java
AtomicInteger count = new AtomicInteger();
count.incrementAndGet();
count.addAndGet(5);

System.out.println(count.get()); // 6
```

There is no need to declare the `AtomicInteger` reference variable as volatile in the example above because it is a `final` field initialized at object construction and never replaced; the atomic object itself provides synchronized operations on the internal value.

### 5.1. Compare-and-set (CAS)

CAS is an atomic operation: compare the current value with an expected value; if they are equal, replace it with the new value; if not equal, do not update.

```java
AtomicInteger stock = new AtomicInteger(10);

boolean reserved = stock.compareAndSet(10, 9);
System.out.println(reserved);    // true nếu giá trị lúc CAS là 10
System.out.println(stock.get()); // 9
```

If another thread already changed `stock` before the CAS, the comparison fails and does not overwrite the new state. The caller can re-read, recompute, and retry according to business policy.

### 5.2. Update functions can be called multiple times

Methods such as `updateAndGet` or `getAndUpdate` may have to retry when CAS fails. Therefore, the update function should **have no side effects**:

```java
AtomicInteger quantity = new AtomicInteger(10);
int updated = quantity.updateAndGet(current -> current + 5);
```

Do not send emails, write to a database, or increment an external counter inside the update function, because the function may be evaluated multiple times before a single update succeeds. Perform side effects after the atomic operation has returned with a definite result.

## 6. Approach 2: synchronized when an entire business operation must be protected

If a multi-step requirement must be treated as a single unit, `synchronized` is often the readable and safe approach:

```java
final class SynchronizedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
```

Each call to a `synchronized` method on the same object must acquire the object's monitor. At any one time, only one thread holds that monitor, so the read–increment–write sequence in `increment()` cannot be entered concurrently by another thread in the critical section.

An entire business condition can be synchronized:

```java
final class Account {
    private long balance;

    Account(long initialBalance) {
        if (initialBalance < 0) {
            throw new IllegalArgumentException("negative balance");
        }
        this.balance = initialBalance;
    }

    synchronized boolean withdraw(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    synchronized long balance() {
        return balance;
    }
}
```

The condition `balance >= amount` and the subtraction are protected under the same monitor. If only `volatile long balance` were used, two threads could still both see sufficient balance and both subtract, leading to a negative balance or lost updates.

A monitor unlock (exiting synchronized) *happens-before* the next monitor lock on the same monitor. Thus `synchronized` provides both mutual exclusion and the necessary visibility and ordering.

## 7. Approach 3: Lock when explicit lock control is needed

`Lock` and `ReentrantLock` (Java 5) allow explicit control over acquiring and releasing locks. Use them when capabilities such as `tryLock`, interruptible waiting, or multiple `Condition` variables are needed.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final Lock lock = new ReentrantLock();
    private int value;

    void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

`unlock()` must be placed in `finally`; if the code throws an exception before releasing the lock, other threads could be blocked forever.

Do not choose `Lock` merely because it seems more flexible. For a simple critical section, `synchronized` usually requires less code and automatically releases the monitor when exiting the block, even when an exception occurs.

## 8. Choosing a tool by state type

| Need | Typically suitable tool | Reason |
| --- | --- | --- |
| A stop/ready flag, one writer thread and other reader threads | `volatile boolean` | Simple read/write, needing visibility and ordering |
| A single counter or balance with atomic updates | `AtomicInteger`, `AtomicLong` | Provides atomic read-modify-write operations |
| Statistical counter with many updating threads, prioritizing throughput | `LongAdder` | Distributes updates to reduce contention |
| Check-then-update across multiple fields that must stay consistent | `synchronized` or `Lock` | Protects the entire invariant in the same critical section |
| Conditionally updating a reference | `AtomicReference` | CAS on references |
| Modifying multiple fields like an in-memory transaction | A shared lock or an immutable/atomic state object design | Individual atomics do not protect multiple fields simultaneously |

### 8.1. LongAdder does not replace AtomicLong in every case

`LongAdder` is suitable for statistics with high update contention, such as total processed events. It often increases throughput when many threads call `increment()` or `add()` concurrently.

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder requests = new LongAdder();
requests.increment();
requests.add(5);
long snapshot = requests.sum();
```

`sum()` returns the total at the time of reading, but while concurrent updates are still occurring, the result is not an atomic snapshot in the sense that all increments are locked into a single point in time. If a single value with clearly linearizable read-modify-write semantics is needed, or if the result is used in synchronization decisions, `AtomicLong` is usually more suitable.

Do not use `LongAdder` as a sequence ID that requires uniqueness and strict allocation order; choose `AtomicLong.getAndIncrement()` or a suitable numbering mechanism.

## 9. volatile on a reference does not make inner fields volatile

A volatile reference field only applies volatile rules to **reads/writes of the reference**:

```java
final class Config {
    int timeoutSeconds;
}

volatile Config currentConfig;
```

When assigning `currentConfig = new Config()`, the reference is published via volatile. Object initialization operations before the volatile write can be seen by a thread reading the reference afterward. However, if a thread continues to modify `currentConfig.timeoutSeconds` and another thread reads that field concurrently, modifications to `timeoutSeconds` do not automatically become volatile.

Similarly:

- `volatile int[] values` guarantees volatile reads/writes of the **array reference**.
- It does not turn each `values[index]` into a volatile variable.
- `volatile List<String> items` does not make `add` and `remove` operations on the list thread-safe.

Example:

```java
volatile int[] values = new int[1];

// Việc thay mảng được công bố qua volatile:
values = new int[] {10};

// Nhưng phép tăng phần tử vẫn là read-modify-write:
values[0]++;
```

On the last line, volatile only protects the read of the `values` reference; fetching the element, adding, and writing back the element is not an atomic operation. Use concurrent data structures, atomic elements, or locks depending on the contract that needs to be protected.

## 10. Atomicity of a single access differs from atomicity of an expression

The JMM specifies that reading/writing a volatile field is a synchronization action. Volatile reads/writes are not torn into smaller pieces in a way that corrupts the observed value; that still does not make an expression composed of multiple accesses atomic.

Distinguish:

```java
volatile int state;

state = 3;           // một lần ghi volatile
int current = state; // một lần đọc volatile

state++;              // đọc volatile + tính toán + ghi volatile
state += 2;           // đọc volatile + tính toán + ghi volatile
```

For a `volatile long` or `volatile double`, the JMM also guarantees individual reads/writes are atomic. However, `volatileLong++` is still not atomic because it is a read–modify–write sequence.

Do not confuse the atomicity rule of **a single variable access** with the atomicity of **a business operation**.

## 11. Some advanced options in modern Java

### 11.1. AtomicReference for object state

If multiple fields must be replaced together, they can be grouped into an immutable object and managed via an atomic reference:

```java
import java.util.concurrent.atomic.AtomicReference;

record Limits(int min, int max) {
    Limits {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
    }
}

AtomicReference<Limits> limits =
        new AtomicReference<>(new Limits(1, 10));

limits.updateAndGet(old -> new Limits(old.min(), old.max() + 5));
```

Replacing the reference is atomic, so readers see either the old or the new `Limits` object, never half-updated fields. An important condition is that the published object must be immutable or not modified after being placed in the atomic reference.

The update function of `updateAndGet` can be invoked again if CAS fails, so the constructor and update function should not produce external side effects.

### 11.2. VarHandle

`VarHandle` (Java 9) provides a flexible API to operate on fields, array elements, and variables under different memory modes, including volatile access and compare-and-set. It is useful when building libraries or data structures that require lower-level control than the `Atomic*` classes.

However, using `VarHandle` does not make a read–modify–write sequence automatically atomic. You must call the right atomic operation such as `compareAndSet`, `getAndAdd`, or design a CAS loop. For typical applications, `AtomicInteger`, `AtomicLong`, `AtomicReference`, `synchronized`, and `Lock` are usually easier to read.

## 12. How to check whether a piece of code needs atomics

When reviewing concurrent code, ask these questions:

1. Does one thread only **write a value**, and other threads only need to see the new value? Volatile might be enough.
2. Are there expressions like `++`, `+=`, `x = f(x)`, or `if (condition) update()`? These are signs of multi-step operations; check atomicity requirements.
3. Does only a single numeric variable need atomic updates? Consider `AtomicInteger` or `AtomicLong`.
4. Must multiple fields maintain a shared invariant? Use a lock enclosing the entire check and update.
5. Do you only need high-throughput statistics without requiring an exact point-in-time snapshot? Consider `LongAdder`.
6. Does a CAS update function have side effects? If so, move the side effects outside.
7. Is a mutable object modified after being published via a volatile/atomic reference? If so, separate synchronization is needed for its internal state.

A quick identification example:

| Code | Is volatile alone enough? | Reason |
| --- | --- | --- |
| `volatile boolean stopped; stopped = true;` | Usually enough for a simple stop flag | Single write, other threads read |
| `volatile int count; count++;` | No | Read–increment–write is not atomic |
| `volatile int state; if (state == 0) state = 1;` | No | Check-then-act can be executed concurrently by two threads |
| `AtomicInteger count; count.incrementAndGet();` | Yes for single-variable increment | Atomic RMW |
| `synchronized` surrounding updates to `balance` and `reserved` | Yes if all related accesses use the same monitor | Protects multi-field invariant |
| `volatile List<?> list; list.add(x);` | No | Volatile applies only to the reference, does not protect the list structure |

## 13. Self-check exercises

### Exercise 1: Predict whether the result is guaranteed

```java
volatile int counter = 0;

// Hai luồng, mỗi luồng gọi 1000 lần:
counter++;
```

**Question:** Is the final value guaranteed to be 2000?

**Answer:** No. Each increment consists of reading, computing, and writing. Two threads can read the same value and write the same result, losing an increment. Use `AtomicInteger.incrementAndGet()` or a shared lock.

### Exercise 2: Choosing a tool for a stop flag

One thread runs a loop, and another thread needs to signal it to stop by assigning `running = false`. There are no read-modify-write operations on the flag. What should you choose?

**Answer:** `volatile boolean running` is usually suitable if it is an independent flag with one writer and readers on the other side. If the flag is part of a complex state consisting of multiple fields, the entire state must be synchronized.

### Exercise 3: Account balance

Two threads simultaneously execute “if balance is sufficient, deduct money”. Can `volatile long balance` be used?

**Answer:** No. Checking and deducting must be an atomic business operation. Use `synchronized` or `Lock` to protect both the condition and the update on the same account.

### Exercise 4: Statistics counter

A metric only needs the total number of processed requests, with hundreds of threads updating it. There is no need to obtain a unique sequence number for each request. What can be considered?

**Answer:** `LongAdder` is suitable for statistical counters under high contention. If each increment needs a unique, linearizable value for issuing IDs, use `AtomicLong`.

### Exercise 5: Atomic update with side effects

```java
AtomicInteger value = new AtomicInteger();
value.updateAndGet(old -> {
    sendNotification();
    return old + 1;
});
```

Why is this design dangerous?

**Answer:** The function passed to `updateAndGet` can be executed multiple times when CAS must retry. Notifications may be sent multiple times even though only one update succeeds. Only compute the new value inside the function; perform the notification after the atomic operation completes.

### Exercise 6: volatile reference

A `volatile int[] values` field is used by multiple threads. One thread executes `values[0]++`. Is this operation atomic?

**Answer:** No. volatile applies to the array reference, not turning element `values[0]` into a volatile variable. Incrementing the element is still a read–modify–write. Use a lock, an appropriate atomic structure, or replace the entire array with an immutable snapshot via the volatile reference.

## 14. Reference materials

- [Java Language Specification — `17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): happens-before relationship, synchronization order, and memory rules.
- [Java Language Specification — `8.3.1.4 volatile Fields](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.3.1.4): volatile field semantics.
- [Java SE 25 API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations, CAS, and updates.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): atomic reference updates.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): cumulative counter for multi-threaded environments.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): explicit locking contract.
- [Java SE 25 API — VarHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/VarHandle.html): variable operations with memory access modes.

**Remember:** volatile solves visibility and ordering for volatile accesses, but does not protect a read–modify–write sequence. For a single variable requiring atomic updates, use an atomic class; for invariants involving multiple operations or multiple fields, protect the entire critical section with `synchronized` or `Lock`.
