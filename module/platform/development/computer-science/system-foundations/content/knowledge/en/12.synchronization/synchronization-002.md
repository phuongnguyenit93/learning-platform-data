# Atomic Operations, Visibility, and Data Observation Ordering

In the **Computer Science System Foundations** module, synchronization helps learners understand how threads and processes coordinate when accessing shared resources. When multiple CPU cores run concurrently, one thread may update data while another thread is reading it. For a concurrent program to be correct, we need to know whether an operation is executed as an indivisible unit, whether data written by one thread is observed by another thread in time, and whether the order of operations is guaranteed.

These three ideas are commonly called **atomicity**, **visibility**, and **memory ordering**. They are closely related but do not substitute for one another. A counter increment can be atomic without publishing other data; a value can be read accurately while operations across multiple variables are still observed in an unexpected order. Understanding the memory model helps choose appropriately between atomics, mutexes, and other synchronization mechanisms.

## Learning Objectives

After this lesson, learners can:

- Explain atomicity and distinguish a single write from a read-modify-write operation.
- Explain why concurrent access to unsynchronized data can create a data race.
- Explain the practical meaning of visibility and the `happens-before` relation.
- Describe why compilers and CPUs can reorder execution while preserving single-threaded behavior.
- Distinguish `relaxed`, `acquire`, `release`, and `sequentially consistent` in C++.
- Choose atomics or mutexes depending on the invariant and relationships among protected data.
- Recognize common misconceptions about atomics, caches, `volatile`, and memory barriers.

## 1. Why Is a Memory Model Needed for Concurrent Programs?

In a single-threaded program, programmers typically reason according to the order of statements in source code. With multiple threads, each thread may run on a different core, and the system may interleave their operations. Additionally, compilers and processors can optimize or reorder operations when doing so does not change the observable results in a single-threaded context.

For example, one thread executes:

```cpp
data = 42;
ready = true;
```

Another thread executes:

```cpp
if (ready) {
    use(data);
}
```

The author might expect that if the second thread sees `ready == true`, it will also see `data == 42`. However, if both variables are accessed concurrently without an appropriate synchronization mechanism, the program has no such guarantee. In C++, unsynchronized conflicting accesses can create a **data race**, and a data race leads to *undefined behavior*.

A programming language's memory model defines what guarantees are provided when threads communicate. It spares programmers from relying on assumptions about a specific CPU, write sizes, or how caches operate on a particular machine.

## 2. What Is Atomicity?

An **atomic operation** is observed as a unit that cannot be split apart by other conflicting operations on the same object. To other threads, an atomic operation takes effect as a single event according to the rules of the memory model.

This is especially important for **read-modify-write** operations. An expression like `counter++` on an ordinary integer variable usually consists of several steps:

1. Read the current value of `counter`.
2. Compute the new value as the old value plus one.
3. Write the new value back to memory.

If two threads concurrently increment the variable from `10`, both may read `10`, both compute `11`, and both write `11`. The final result only increases by one despite two increment requests. This is a *lost update* bug.

In C++, `std::atomic` can be used to perform atomic operations on an object:

```cpp
#include <atomic>

std::atomic<int> counter{0};

void record_event() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
```

`fetch_add` is an atomic read-modify-write operation. If multiple threads call the function concurrently, every increment is accounted for in `counter`. For this independent counter example, `memory_order_relaxed` suffices to guarantee the counter's atomicity; the section on memory ordering will explain why.

### Atomic Does Not Mean Always Executed in a Single CPU Instruction

An atomic API guarantees semantics according to the language's memory model. Depending on the data type, architecture, and platform, the compiler may use a dedicated hardware instruction or another supporting mechanism. Not every atomic type is guaranteed to be *lock-free*. Therefore, one should not assume that using `std::atomic` is always faster than a mutex.

Atomicity also typically applies to **a specific atomic object**. Two atomic writes to two separate variables do not automatically become a single transaction. If an invariant involves multiple fields, a mechanism protecting that entire relationship must be considered.

## 3. Visibility and Data Races

In inter-thread communication, **visibility** refers to whether one thread can observe updates made by another thread according to synchronization rules. This is not simply a matter of "has the data been written down to RAM yet?". CPUs have caches, compilers can keep values in registers, and architectures have their own rules regarding observation order. The language's memory model specifies how threads are permitted to observe those operations.

In C++, two conflicting actions on the same memory location, belonging to different threads, where at least one action is non-atomic and they are not ordered by a `happens-before` relation, create a data race. A data race makes program behavior undefined. The fact that a variable appears to be read or written by a single machine operation does not automatically eliminate a data race.

The following example is unsafe:

```cpp
int data = 0;
bool ready = false;

// Thread A
void producer() {
    data = 42;
    ready = true;
}

// Thread B
void consumer() {
    if (ready) {
        use(data);
    }
}
```

Both threads can access `ready` concurrently, including a write operation, so `ready` itself has a data race. `data` can also be written in Thread A and read in Thread B without a synchronization relation, creating another data race. Statement order within each function creates no guarantee between the two threads.

Merely changing `ready` to atomic with relaxed memory order is still not enough:

```cpp
int data = 0;
std::atomic<bool> ready{false};

// Thread A
void producer() {
    data = 42;
    ready.store(true, std::memory_order_relaxed);
}

// Thread B
void consumer() {
    if (ready.load(std::memory_order_relaxed)) {
        use(data); // still no synchronization protecting data
    }
}
```

The `ready` variable is now accessed atomically, but `relaxed` does not establish a synchronization relation to publish `data`. Reading and writing `data` are still not ordered by `happens-before`; if they occur concurrently, they still create a data race.

## 4. The `happens-before` Relation

In C++, **sequenced-before** describes the order between operations within a single thread according to language rules. **Synchronizes-with** describes certain synchronization relations between threads, such as a `release` write and an `acquire` read that observes the value published by that release. From these relations, the memory model forms the **happens-before** relation.

If operation A *happens-before* operation B, the memory model's guarantees require B to observe A according to that relation. This can be visualized as:

```text
Producer thread                        Consumer thread
----------------                       ----------------
write payload = 42
      |
      | sequenced-before
      v
ready.store(true, release)  ------->  ready.load(acquire) reads true
                                            |
                                            | sequenced-before
                                            v
                                      read payload

       release/acquire creates synchronizes-with
       which forms happens-before for payload
```

The key point is that the acquire operation must read the value published by the release operation (or a value in an appropriate release sequence). Merely placing a release store somewhere and an acquire load elsewhere does not automatically synchronize if the load does not read the related value.

## 5. Release and Acquire: Safely Publishing Data

The **release/acquire** pattern is commonly used when one thread prepares data and notifies another thread that the data is ready.

```cpp
#include <atomic>

struct Message {
    int value;
};

Message payload;
std::atomic<bool> ready{false};

// Producer thread
void producer() {
    payload.value = 42;
    ready.store(true, std::memory_order_release);
}

// Consumer thread
void consumer() {
    while (!ready.load(std::memory_order_acquire)) {
        // Wait for notification that data is ready.
    }

    use(payload.value); // reads the published value
}
```

When `consumer` reads `true` from `producer`'s release store, the acquire operation synchronizes with the release operation. The writes to `payload.value` before the release store *happen-before* the read of `payload.value` after the acquire load. Consequently, `payload` can be ordinary data without needing to be declared atomic, provided the following assumptions hold:

- Only the producer writes `payload` before publishing `ready`.
- The consumer only reads `payload` after the acquire observes the `true` notification.
- No thread continues modifying `payload` concurrently with the consumer after publication.
- The lifetimes of `payload` and the threads are properly managed.

This is a *one-time publication* mechanism. If the buffer needs to be reused for multiple messages or there are multiple producers/consumers, appropriate state, ownership, and synchronization must be designed; a single boolean flag may not suffice.

### Mutexes Also Provide Visibility Guarantees

A mutex does more than prevent two threads from entering a critical section simultaneously. In C++, unlocking a mutex synchronizes with the next successful lock on the same mutex. Thus, updates made before unlocking can be observed by the thread that acquires the lock later under the `happens-before` relation.

```cpp
#include <mutex>

std::mutex mutex;
int shared_value = 0;

void writer() {
    std::lock_guard<std::mutex> lock(mutex);
    shared_value = 42;
}

void reader() {
    std::lock_guard<std::mutex> lock(mutex);
    use(shared_value);
}
```

As long as all conflicting accesses to `shared_value` follow the same locking rule, the mutex protects both mutual exclusion and update visibility. For multi-field state or maintaining a shared invariant, a mutex is usually easier to reason about and maintain than crafting a custom atomic protocol.

## 6. Memory Ordering

**Memory ordering** specifies the ordering constraints that atomic operations establish between threads. Within a single thread, the compiler and CPU can reorder internal operations as long as they preserve the observable behavior allowed in a single-threaded program. When communication occurs between threads, programmers must use synchronization operations to establish the necessary constraints.

Common memory orders in C++ include:

| Memory order | Primary guarantee | Common use cases |
|---|---|---|
| `memory_order_relaxed` | Operations on the atomic object remain atomic and follow that object's own modification order; creates no synchronization with other threads | Independent statistics counters where no other data needs publishing |
| `memory_order_release` | A release store publishes operations preceding it in the current thread | Producer marking data as ready |
| `memory_order_acquire` | An acquire load prevents subsequent operations from being observed before it; creates synchronization if reading a release-published value | Consumer receiving notification and reading published data |
| `memory_order_acq_rel` | An atomic read-modify-write operation has both acquire and release semantics | Atomic updates needing to receive prior state and publish new state |
| `memory_order_seq_cst` | Provides appropriate acquire/release semantics and places `seq_cst` operations into a single consistent total order | When an easier-to-reason-about ordering model or safe initial default is needed |

### Relaxed: Atomic Without Publishing Other Data

`relaxed` still guarantees that operations on the same atomic object are not torn and have a consistent modification order for that specific object. However, it creates no `synchronizes-with` relation with relaxed operations in other threads and guarantees no ordering for related ordinary data.

The event counter example at the beginning can use relaxed because its sole goal is accurately counting increments. If the counter value is used to signal that another data structure is ready, additional synchronization is required.

### Acquire/Release: Establishing Publication and Consumption Relations

Release is typically used on the writer side to publish state; acquire is used on the reader side to receive that state. When an acquire load reads a value published by a release store, operations before the release are ordered before operations after the acquire.

Acquire/release does not establish a global total order across all atomics in the entire system. It only establishes necessary relations through linked operations. Therefore, one must accurately identify which variable acts as the signal and which loads can observe the corresponding stores.

### Sequentially Consistent: An Easier Total Order to Reason About

`memory_order_seq_cst` is commonly called sequential consistency. `seq_cst` atomic operations participate in a single total order consistent with `happens-before` relations. This model is typically easier to reason about when multiple atomic variables participate in an algorithm.

In return, stronger ordering can restrict certain optimizations and affect performance. One should not pick a weaker memory order simply assuming it is faster; first verify the algorithm is correct under that ordering, then measure performance in a real environment.

## 7. Observation Order Can Differ from Source-Code Order

Consider two atomic variables initialized to `0`:

```cpp
#include <atomic>
#include <thread>

std::atomic<int> x{0};
std::atomic<int> y{0};
int r1 = 0;
int r2 = 0;

std::thread first([&] {
    x.store(1, std::memory_order_relaxed);
    r1 = y.load(std::memory_order_relaxed);
});

std::thread second([&] {
    y.store(1, std::memory_order_relaxed);
    r2 = x.load(std::memory_order_relaxed);
});

first.join();
second.join();
```

A potentially surprising outcome is `r1 == 0` and `r2 == 0`. This is permitted under relaxed ordering. The first thread can read `y` before observing the second thread's store; the second thread can also read `x` before observing the first thread's store. Each atomic object still follows its own modification order, but there is no mandatory total order across relaxed operations on `x` and `y`.

If all four atomic operations in the example are changed to `memory_order_seq_cst`, the outcome where both reads equal `0` is disallowed. The `seq_cst` total order must respect the order within each thread; assuming both reads see `0` would create a contradictory ordering cycle.

This example shows that per-variable atomicity does not imply a unified observation order across multiple variables. When an algorithm depends on relationships between multiple operations, a memory order providing sufficient constraints must be chosen.

## 8. Atomics Do Not Replace Every Mutex

Atomics are suitable when state can be represented by well-defined atomic operations, such as counters, status flags, or a safely published pointer. However, an invariant often spans multiple fields.

For example, an account has `balance` and `transaction_count`. If both fields must be updated together, using two separate atomics does not automatically guarantee readers always observe a consistent pair of values. A reader might see the new balance with the old transaction count, or vice versa.

For multi-field state, a mutex is usually the simpler choice:

```cpp
#include <mutex>

struct AccountState {
    long long balance;
    unsigned long transaction_count;
};

std::mutex account_mutex;
AccountState account{1000, 0};

void apply_transaction(long long amount) {
    std::lock_guard<std::mutex> lock(account_mutex);
    account.balance += amount;
    ++account.transaction_count;
}
```

In this example, both fields are updated under the same lock. Any thread reading the pair of state values also needs to acquire the same lock to observe a consistent snapshot. For large data structures or high load, alternative designs may be considered, but the correctness of the entire protocol must be proven.

## 9. `volatile` Is Not a Thread Synchronization Mechanism

In C++, the `volatile` keyword is primarily used for accesses with observable side effects required by the environment, such as certain device register regions or memory modified outside the normal execution flow. `volatile` does not make read-modify-write operations atomic, does not establish a `happens-before` relation, and does not prevent data races between threads.

Therefore, the `ready` flag example cannot be fixed merely by declaring `volatile bool ready`. To synchronize between C++ threads, use atomics, mutexes, condition variables, or other appropriate synchronization primitives.

Note: the meaning of `volatile` differs across languages. In Java, a `volatile` field has visibility and memory ordering rules defined in the Java Memory Model; a volatile write can establish a happens-before relation with a corresponding volatile read. Even so, Java `volatile` also does not make a multi-step sequence like `count++` an atomic increment. Classes like `AtomicInteger` or locks must be used when safe read-modify-write is required.

## 10. Memory Barriers and the Role of the Compiler/Runtime

A **memory barrier** or **fence** is a mechanism that places ordering constraints between memory operations. In application programming, it is usually best to use the language's atomic APIs and synchronization primitives to express desired constraints. The compiler maps them to appropriate instructions and mechanisms for the target architecture.

One should not arbitrarily insert a barrier instruction and assume the program is safe. A fence is only meaningful when properly combined with atomic operations and synchronization relations according to the memory model. It does not turn an ordinary variable into an atomic one, nor does it fix an algorithm with a broken invariant.

In C++, atomic operations and mutexes are defined at the language level. The compiler, runtime, and hardware must cooperate to uphold those guarantees. Programmers should prefer expressing intent using `std::atomic`, `std::mutex`, and standard primitives rather than relying on assumptions about caches or specific machine instructions.

## 11. How to Choose Primitives and Memory Orders

When designing inter-thread communication, follow these steps:

1. **Identify shared data:** list variables, structures, and which threads can read or write them.
2. **State the invariant:** describe what must always hold true after a complete operation.
3. **Identify communication:** which thread publishes data, which thread receives notifications, and which notification confirms the data is ready.
4. **Choose primitives:** use a mutex for multi-field state regions or complex operations; use atomics for independent variables or well-designed atomic protocols.
5. **Choose memory orders:** start with `seq_cst` when simple reasoning is needed; only use relaxed or acquire/release when you can clearly explain the required relations.
6. **Check for data races:** all conflicting accesses to non-atomic data must be ordered by happens-before or protected by a synchronization mechanism.
7. **Check lifetimes and liveness:** ensure data is not read before publication, buffers are not reused prematurely, and no deadlock or infinite waiting is introduced.
8. **Measure performance after correctness:** check lock overhead, cache-line contention, retry counts, and concurrency levels under realistic load.

When reading concurrent code, do not just ask "is this variable atomic?". Ask further: "which operation publishes the data?", "which operation receives the data?", "what happens-before relation is created?", and "which invariant is protected?". These questions help uncover bugs that ordinary testing might miss.

## Key Takeaways

Atomicity ensures an operation on an atomic object is not torn under the memory model. Visibility and observation order depend on synchronization relations such as release/acquire, mutexes, and happens-before. `relaxed` preserves atomicity without publishing other data; acquire/release establishes a relation between publishing and receiving operations; `seq_cst` provides an easier-to-reason-about total order. Individual atomics do not protect multi-field invariants, and `volatile` in C++ does not replace synchronization primitives. Clearly identify shared data, invariants, and communication relations before choosing a synchronization mechanism.
