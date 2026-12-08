# Hardware Memory Models, Language Memory Models, and Synchronization Contracts

When multiple threads access memory concurrently, each thread executing instructions in source-code order does not suffice to guarantee they observe data in the same order. Compilers can reorder instructions for optimization, CPUs can execute out of order, and processor cores can hold copies of data in private caches. If a program does not use the right synchronization mechanism, one thread may see a state the other thread never anticipated.

To write correct concurrent programs, one must understand three cooperating layers: the **hardware memory model**, specifying which access orderings the CPU architecture guarantees; the **language memory model**, specifying what programs are permitted to observe and how compilers may optimize; and the **synchronization mechanism contract**, specifying what relations a lock, unlock, or atomic access creates between threads.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect knowledge of CPUs, memory, processes, threads, and operating systems to explain synchronization and reliability. This lesson focuses on how these three layers coordinate to protect shared data, prevent race conditions, and create consistent observation orders across threads.

## Learning Objectives

After this lesson, learners can:

- Distinguish *cache coherence* from *memory consistency*.
- Explain why compilers and CPUs can alter the observable order of memory operations.
- Describe the roles of hardware memory models and programming-language memory models.
- Explain *sequenced-before*, *synchronizes-with*, and *happens-before* relations in the C++ model.
- Distinguish atomicity, visibility, and ordering of synchronization operations.
- Select suitable memory-ordering levels for mutexes, atomics, and data-publication scenarios.
- Identify common bugs such as data races, using `volatile` instead of atomics, and waiting on conditions without rechecking predicates.

## 1. Why Does Memory Access Order Matter?

Suppose one thread prepares data and sets a flag signaling the data is ready:

1. Write contents into a data variable.
2. Write `1` into a flag variable.
3. Another thread reads the flag variable.
4. If the flag equals `1`, that thread reads the data.

Programmers often expect that if the second thread sees the flag equal to `1`, it will also see the new data contents. That expectation holds only when the program establishes an appropriate synchronization relation.

Without this relation, operations may be observed in a different order. The reading thread may see the updated flag yet still read stale data. On some architectures, processors may delay making a write visible to other cores. Compilers may also move operations if doing so does not change behavior guaranteed by the language model for a single-threaded program.

Therefore, separate three questions:

- **Atomicity:** is an operation observed as an untorn unit?
- **Visibility:** is one thread's write observed by another thread under a synchronization relation?
- **Ordering:** how are operations before and after a synchronization point constrained relative to one another?

An operation can be atomic without creating the required ordering relation with another operation. Clearly separating these three questions avoids misinterpreting what declaring a variable atomic guarantees.

## 2. Hardware Memory Models

### 2.1. Multiple Storage Layers Participate

CPUs do not necessarily read from and write directly to RAM on every instruction. Data can pass through registers, core store buffers, and multiple cache levels. In multicore systems, each core may have private caches while some cache levels are shared.

A simplified view of the data path:

~~~text
Execution thread
       |
    Registers
       |
 Core store buffer
       |
   L1/L2 Cache
       |
  Shared cache
       |
      RAM
~~~

This is a conceptual diagram; exact structures depend on CPU microarchitecture. Storage layers reduce latency and increase throughput, yet also require hardware protocols to coordinate accesses across cores.

### 2.2. Cache Coherence Does Not Equal Memory Consistency

**Cache coherence** addresses multiple cores holding copies of the same memory location. Coherence protocols prevent cores from continuing to use stale copies in ways that violate consistency rules for that single location. For example, when one core writes to a cache line, corresponding copies on other cores may be invalidated or updated per protocol.

**Memory consistency** governs the order in which reads and writes across multiple memory locations can be observed by threads. This is a broader question: if one core writes to variable A and then variable B, must another core observe the write to A before the write to B?

Coherence primarily concerns observed values and ordering for each individual memory location. Consistency concerns how orderings across multiple locations combine into observable execution schedules. A cache-coherent system can still allow operations on two different addresses to be observed in an order differing from source-code order.

### 2.3. CPUs and Compilers Can Alter Observation Order

To boost performance, CPUs can execute instructions out of order whenever data dependencies allow. Final architectural results must still obey the CPU's published memory model, yet that model may permit observable orderings differing from source order.

Compilers also perform optimizations. In single-threaded programs, if moving an operation does not change language-guaranteed behavior, the compiler can perform that optimization. Under concurrent access, the language memory model's rules determine which operations must stay ordered and which cannot be used for synchronization.

Consequently, a program cannot rely on assumptions that every write is immediately flushed to RAM or that every core always observes all operations in source order.

### 2.4. CPU Architectures Have Different Memory Models

Some architectures offer relatively strong memory ordering; others allow more reordering patterns.

- x86 is commonly described by the TSO (*Total Store Order*) model, providing stronger ordering guarantees than weaker architectures.
- ARM and several other architectures allow more observable reorderings unless the program uses appropriate instructions or synchronization mechanisms.

Do not write multithreaded programs relying on incidental behavior of a specific CPU. Programs must use synchronization primitives defined by the language or platform; the compiler then maps them to suitable CPU instructions.

### 2.5. A Memory Barrier Is Not Simply "Flushing Data to RAM"

A memory barrier or fence places ordering constraints on memory operations. It can prevent certain reads or writes from being observed across the barrier in disallowed ways.

Barriers do not necessarily write the entire cache out to RAM, nor do they refresh every copy in memory. In cache-coherent systems, cores can exchange state via cache protocols without every piece of data traveling to RAM on each synchronization point.

Also distinguish:

- **Compiler barrier:** restricts the compiler from moving operations across it.
- **CPU memory barrier:** restricts observable hardware ordering.
- **Cache flush or persistence operation:** operations with different goals, such as pushing data to a durable storage domain per platform requirements.

Using the wrong barrier type or placing a barrier without a complete synchronization relation can still leave a program broken.

## 3. Programming Language Memory Models

A language memory model defines the behavior of programs with multiple threads accessing shared memory. It is a contract among the programmer, compiler, and runtime platform.

The model answers questions such as:

- When are two operations considered ordered?
- When is one thread's write guaranteed visible to another thread?
- Which values can an atomic operation observe?
- When does a program have a data race where behavior is no longer guaranteed by the language?

Languages have different models. The following sections use C++ as an example because C++ explicitly defines memory-ordering levels for atomics. Java also has its own memory model with happens-before, `volatile`, and monitors; never extrapolate one language's semantics to another merely because they share a keyword like `volatile`.

### 3.1. `sequenced-before`

Within a single thread, the **sequenced-before** relation describes the order between evaluations or operations per language rules.

Example:

~~~cpp
int x = 10;
int y = x + 5;
~~~

The write to `x` is sequenced before reading `x` to compute `y` in the same thread. The compiler can still optimize machine code, provided it preserves the behavior specified by the language model.

### 3.2. `synchronizes-with`

The **synchronizes-with** relation links a synchronization operation in one thread to a corresponding operation in another thread. For example, in C++, an atomic write with memory order `release` can synchronize with an atomic read with memory order `acquire` if that read observes the value from the release write or a matching release sequence.

A successful mutex lock following a previous unlock on the same mutex also creates a synchronization relation per the mutex contract.

### 3.3. `happens-before`

The **happens-before** relation combines intra-thread ordering with inter-thread synchronization relations. It is transitively closed: if A happens-before B and B happens-before C, then A happens-before C.

This is a primary tool for reasoning about correctness. When a data write happens-before the corresponding data read, the language model guarantees the ordering required for that read.

This can be visualized as:

~~~text
Thread A                        Thread B
  write data
      |
  sequenced-before
      |
  store release  -------- synchronizes-with -------- load acquire
                                                        |
                                                   sequenced-before
                                                        |
                                                     read data

  write data ------------- happens-before ----------> read data
~~~

The happens-before arrow does not mean the CPU necessarily executes the two instructions close together in real time. It represents an ordering relation guaranteed by the language for reasoning about program behavior.

### 3.4. Data Races in C++

In C++, a data race occurs when two threads perform conflicting accesses to the same memory location, at least one access is a write, at least one access is non-atomic, and the accesses are not ordered by `happens-before`.

A data race gives the program **undefined behavior**. This means the compiler is not required to preserve any specific result; the program may yield unexpected outputs or be optimized in ways the author never anticipated.

Unsafe example:

~~~cpp
int counter = 0;

// Thread A
counter = counter + 1;

// Thread B
counter = counter + 1;
~~~

Both threads read and write `counter` without synchronization. Incrementing involves reading, computing, and writing; operations can interleave. In C++, this is a data race, not merely a "lost update" case.

It can be fixed with a mutex:

~~~cpp
std::mutex m;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(m);
    ++counter;
}
~~~

All potentially conflicting accesses to `counter` must obey the same mutex. If a thread reads `counter` without locking the mutex, a data race can still exist.

## 4. The Contract of a Synchronization Mechanism

A synchronization mechanism is an interface carrying specific guarantees. When selecting a mechanism, know what it guarantees and what remains the programmer's responsibility.

### 4.1. Mutex: Mutual Exclusion and Ownership Transfer

A mutex ensures only one thread holds the lock at a time under the mutex contract. A thread acquiring the lock after a previous thread unlocks the same mutex receives the corresponding synchronization relation.

Example:

~~~cpp
std::mutex m;
int balance = 0;

void deposit(int amount) {
    std::lock_guard<std::mutex> guard(m);
    balance += amount;
}
~~~

The mutex both protects the update from interleaving and establishes the ordering needed for subsequent lock-acquiring threads to observe the changes. Lock scope must cover all conflicting accesses to the protected state.

A mutex does not automatically protect data if some access paths bypass the lock. Nor does it automatically guarantee deadlock freedom; multi-lock acquisition order must still be designed consistently.

### 4.2. Atomic: Untorn Operations

Atomics provide atomic operations on a supported object. Reads, writes, or read-modify-write operations on that object are coordinated by the language model under atomic rules.

Example:

~~~cpp
std::atomic<int> counter{0};

void increment() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Each `fetch_add` is an atomic update, so two increments never overwrite each other's result. Here `counter` only counts; it publishes no other data, so `relaxed` can suffice.

Atomics do not automatically make all related variables safe. If an atomic flag signals that an ordinary variable is ready, an appropriate memory order must be chosen to establish ordering between writing the ordinary variable and reading it.

### 4.3. Condition Variable: Waiting on a Protected Condition

A condition variable lets a thread sleep while a condition is false and wake up when another thread may have changed state. The actual condition (*predicate*) is typically protected by a mutex.

~~~cpp
std::mutex m;
std::condition_variable cv;
bool ready = false;

void consumer() {
    std::unique_lock<std::mutex> lock(m);
    cv.wait(lock, [] { return ready; });
    // Use state after predicate is true.
}

void producer() {
    {
        std::lock_guard<std::mutex> lock(m);
        ready = true;
    }
    cv.notify_one();
}
~~~

The `wait` form taking a predicate is equivalent to checking the condition in a loop. This is necessary because condition variables can suffer *spurious wakeups*, or another thread can change the condition before the waiting thread reacquires the mutex. `notify` signals do not replace mutexes and predicates.

### 4.4. Semaphore: Coordinating Access Counts

A semaphore maintains a permit counter. `acquire` takes a permit or waits when none are available; `release` returns a permit. Semaphores are useful for bounding concurrent tasks or signaling counts of available resources.

Semaphores differ from mutexes in purpose: mutexes usually protect an exclusive state region, whereas semaphores coordinate counts of access rights. Do not substitute them arbitrarily for one another.

### 4.5. Contracts to Read in API Documentation

When using a synchronization primitive, determine:

- Which operations serve as acquire and release points?
- Which `synchronizes-with` or `happens-before` relations does it create?
- What scope of data is protected?
- Can it block, wake spuriously, time out, or fail?
- Does it guarantee fairness or progress, or does that depend on CPU scheduling?
- Who is responsible for maintaining the predicate and object lifetimes?

Reading API contracts prevents assuming that an operation named "atomic", "volatile", "signal", or "barrier" automatically guarantees every form of synchronization.

## 5. Memory Ordering Levels in C++

C++ allows specifying memory ordering levels for many atomic operations. These levels balance ordering constraints against performance.

| Ordering level | Primary guarantee | Common scenarios |
|---|---|---|
| `memory_order_relaxed` | Atomic operation stays untorn and follows object's own consistent order; creates no sync to publish other data | Independent counters, statistics |
| `memory_order_release` | Places release constraint on write or RMW; prior operations can be published to matching acquire | Publishing state or data |
| `memory_order_acquire` | Places acquire constraint on read or RMW; if reading from matching release, ops before release precede ops after acquire | Receiving published data |
| `memory_order_acq_rel` | Combines acquire and release on RMW operations | Bidirectional atomic state exchange |
| `memory_order_seq_cst` | Carries suitable acquire/release semantics and `seq_cst` ops participate in a total order consistent with model rules | When easier-to-reason global order is needed |

### 5.1. `relaxed`: Atomic Without Publishing Other Data

With `relaxed`, threads still never observe an atomic update as torn. Each atomic object has its own modification order, yet relaxed operations create no `synchronizes-with` relation to order accesses to other non-atomic variables.

Thus, `relaxed` suits independent counters, metrics, or state where atomicity is the sole requirement. It is insufficient if an author intends to use an atomic as a signal publishing ordinary data.

### 5.2. `release` and `acquire`: Publishing and Receiving Data

`release` is typically used on the publishing side. `acquire` is used on the receiving side. If an acquire operation reads a value from a matching release operation or release sequence, operations before the release `happen-before` operations after the acquire.

Example:

~~~cpp
int payload = 0;
std::atomic<bool> ready{false};

// Sender thread
void publish() {
    payload = 42;
    ready.store(true, std::memory_order_release);
}

// Receiver thread
void consume() {
    if (ready.load(std::memory_order_acquire)) {
        // When load reads true from the release store,
        // writing payload happens-before this read.
        assert(payload == 42);
    }
}
~~~

The crucial condition is that the acquire load must read the value published by the release store (or an appropriate release sequence). Then, writing `payload` is ordered before reading `payload`. If the load returns `false`, the receiver is not allowed to use `payload` assuming data is ready.

### 5.3. Why Is `relaxed` Insufficient for the Publication Example?

If both operations on `ready` are changed to `relaxed`, atomic `ready` remains atomic yet establishes no synchronization relation with `payload`. A safe variant to illustrate the problem makes both `payload` and `ready` atomic:

~~~cpp
std::atomic<int> payload{0};
std::atomic<int> ready{0};

// Sender thread
payload.store(42, std::memory_order_relaxed);
ready.store(1, std::memory_order_relaxed);

// Receiver thread
if (ready.load(std::memory_order_relaxed) == 1) {
    int value = payload.load(std::memory_order_relaxed);
    // value can still be 0.
}
~~~

The receiver can see `ready` equal to `1` yet still read `payload` as `0`, because two relaxed operations establish no publication ordering between two atomic objects. If `payload` were an ordinary variable, unsynchronized access could lead to a data race and undefined behavior in C++.

### 5.4. Acquire-Release on Read-Modify-Write Operations

An operation like `compare_exchange`, `exchange`, or `fetch_add` can both read and write an atomic object. With `memory_order_acq_rel`, the operation has an acquire part receiving prior published changes and a release part publishing its own changes for subsequent acquires.

Choose the ordering level matching the operation's actual role. Using `acq_rel` for every atomic can add unnecessary constraints; using `relaxed` where data publication is needed drops guarantees.

### 5.5. Sequential Consistency

`memory_order_seq_cst` is easier to reason about in many cases because `seq_cst` operations participate in a single total order while still obeying `happens-before` and other C++ model constraints.

This total order applies only within the scope of `seq_cst` operations and fences as defined by the model. Do not interpret it as every instruction in the entire program executing in a single global wall-clock order.

`seq_cst` is usually a good starting choice when prioritizing clarity and before evidence shows stronger ordering is a performance bottleneck. Only weaken ordering after proving correctness and measuring benefits.

## 6. Example: Building a Data Publication Contract

A common pattern has one thread construct an object or payload and then publish that it is ready. Receiving threads use the payload only after observing the publication signal.

~~~cpp
#include <atomic>
#include <cassert>

struct Message {
    int value = 0;
};

Message message;
std::atomic<bool> published{false};

void producer() {
    message.value = 2026;
    published.store(true, std::memory_order_release);
}

void consumer() {
    if (published.load(std::memory_order_acquire)) {
        assert(message.value == 2026);
    }
}
~~~

Contract of the example:

1. Producer writes `message.value` before the release operation.
2. Consumer performs an acquire on the same `published` flag.
3. If acquire reads `true` published by release, the two operations synchronize with each other.
4. Writing `message.value` happens-before reading `message.value`.
5. Consumer reads `message.value` only after observing the publication signal.

This example assumes a single publication and that `message` is not modified after publication. If there are multiple updates or multiple producers, additional ownership, lifetime, and data-reuse protocols must be designed. Release/acquire does not by itself resolve two producers writing to `message` simultaneously or a producer overwriting while a consumer reads.

## 7. Differences Between Hardware Models and Language Models

Hardware models and language models are closely related yet do not replace each other.

| Aspect | Hardware memory model | Language memory model |
|---|---|---|
| Defined by | CPU architecture and platform | Language and library specifications |
| Primary subjects | Machine instructions, CPU cores, caches, and observation order | Program operations, threads, and synchronization relations |
| Constraints | Orderings the CPU must guarantee or permits | Guaranteed program behaviors and allowed optimizations |
| Mechanisms | Load/store instructions, atomic instructions, barriers | Mutexes, atomics, language `volatile`, happens-before |
| Programmer | Should generally not depend directly on CPU specifics | Must follow when writing concurrent programs |

The compiler maps language-model guarantees to appropriate instructions and barriers on the target architecture. An acquire operation may map differently on x86 and ARM, yet the program still relies on the same language-level contract.

This explains why a program running correctly on one machine does not prove correctness on every architecture. A particular CPU may happen to provide stronger ordering than the program requested; when moved to another CPU, bugs surface.

## 8. Common Misconceptions and Bugs

### 8.1. Assuming Atomic Means All Related Data Is Safe

Atomics only protect operations on the atomic object per its contract. Other ordinary variables still require ordering or protection. A relaxed atomic flag does not automatically publish an ordinary data structure.

### 8.2. Using `volatile` Instead of Atomics or Mutexes

In C++, `volatile` does not make operations atomic and does not establish `happens-before` relations between threads. It serves specific special-access cases such as memory-mapped device registers, per platform rules.

In Java, `volatile` has specified memory-synchronization semantics. Therefore, never apply conclusions about C++ `volatile` to Java or vice versa. Always check the semantics of the exact language in use.

### 8.3. Thinking Cache Coherence Eliminates Data Races

Cache coherence does not replace language-level synchronization rules. Two threads concurrently writing an ordinary variable without synchronization can still create a data race in C++, even when the CPU uses a very strong cache-coherence protocol.

### 8.4. Locking Only on the Write Side

If writer threads use a mutex yet reader threads access the same data without a mutex or equivalent synchronization, reads can still conflict with writes. All potentially conflicting access paths must obey the same protection contract.

### 8.5. Treating `notify` as Condition Data

A condition variable only signals that state may have changed. Woken threads must recheck the predicate under the mutex. Never treat a `notify` as proof that the condition remains true at the moment the thread resumes.

### 8.6. Thinking Memory Barriers Always Flush RAM

Barriers impose ordering constraints. They are not commands to "clear cache", "write all of RAM", or "refresh every variable." Choosing barriers must rely on the memory model contract, not simplified physical mental images.

### 8.7. Optimizing Memory Orders Before Proving Correctness

Switching `seq_cst` to `relaxed` or placing manual fences can make programs harder to reason about and introduce rare, hard-to-reproduce bugs. Identify desired `happens-before` relations first, then pick the weakest ordering level that still satisfies the contract.

## 9. Verifiable Synchronization Design Process

When designing a data structure or protocol across threads, follow these steps:

1. **Identify shared data:** list variables, structures, and memory regions multiple threads can read or write.
2. **Define ownership:** decide which thread may write, which may read, and when ownership transfers.
3. **Identify conflicts:** find pairs of read/write operations that can run concurrently on the same data.
4. **Choose mechanisms:** use a mutex for state regions needing mutual exclusion; use atomics when atomic operations are needed and ordering can be clearly described; use condition variables or semaphores for waiting and coordination.
5. **Write ordering relations:** specify which operations must `happen-before` which. For atomics, specify `release`/`acquire` or required ordering levels.
6. **Check all access paths:** ensure no read or write path bypasses the protection contract.
7. **Check lifetimes and liveness:** check deadlock, starvation, timeouts, cancellation, and memory reclamation timing.
8. **Test and analyze:** use ThreadSanitizer or suitable race detectors, test diverse schedules, and consider model checkers for complex concurrent algorithms.

Testing can catch some bugs yet cannot prove every execution schedule is right. Data-race detectors also do not automatically prove an algorithm is deadlock-free or meets liveness requirements. Combine contract-based reasoning with testing.

## 10. Application Scenarios

### Shared Counters

Multiple threads only need to increment a counter and need not publish other data. Atomics with `relaxed` generally meet atomicity requirements without adding unnecessary ordering constraints.

### Multi-Field Data Queues

A producer writes item contents and publishes the item to consumers. A synchronization contract is needed to ensure consumers read only after data is published. A mutex with condition variables, or a lock-free queue with a designed and verified `release`/`acquire` protocol, can be used.

### Read-Only Configuration After Initialization

One thread initializes configuration and publishes a pointer or readiness flag. Other threads read only after receiving the matching acquire signal. Beyond memory ordering, the program must ensure the object is not freed or replaced while readers remain active.

### Communicating with Devices

Device-mapped memory can have dedicated access rules and require primitives supplied by the OS or platform. One cannot assume standard mutexes, ordinary atomics, or language `volatile` alone suffice to drive hardware properly.

## 11. Knowledge Self-Check

1. How do cache coherence and memory consistency differ? Why does cache coherence not eliminate data races?
2. Does a `relaxed` atomic operation guarantee atomicity? Does it automatically publish prior writes to ordinary variables?
3. In C++, when does a `release` store synchronize with an `acquire` load?
4. Why can a data race on an ordinary variable lead to undefined behavior instead of merely losing one update?
5. Why must condition variables typically wait inside a loop checking a predicate?
6. Does a memory barrier mean writing all data down to RAM?
7. When can `relaxed` be chosen for an atomic counter? When is `release`/`acquire` needed?
8. Why can a program running correctly on x86 still fail on ARM?

**Answer hints:**

1. Coherence handles consistency of copies at a single location; consistency governs observed ordering across multiple operations. Data races are an issue of the language model and access contracts, not solved by coherence alone.
2. Yes, operations on the atomic object remain atomic; no, `relaxed` creates no synchronization relation to publish other variables.
3. When the `acquire` load reads a value from a matching `release` store or an appropriate release sequence.
4. Because the C++ model defines data races as undefined behavior, so the compiler need not preserve any particular outcome.
5. Because spurious wakeups can occur or the predicate can change before the thread reacquires the mutex.
6. No. Barriers constrain observable ordering and do not necessarily flush the entire cache to RAM.
7. `relaxed` fits independent atomic updates; `release`/`acquire` is needed when the atomic operation transfers visibility of other data across threads.
8. Because ARM may permit memory orderings that x86 typically does not; a program relying on stronger behavior than its contract will expose bugs.
