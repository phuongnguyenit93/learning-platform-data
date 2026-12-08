# Atomicity, Visibility, and Memory Ordering

When two threads access the same variable, whether a program is correct does not depend solely on the **value** computed. It also depends on **whether operations can be interleaved mid-way**, **whether threads see each other's changes**, and **which execution/observation orders are guaranteed by the language and hardware**.

Those three questions lead directly to three central concepts: **atomicity**, **visibility**, and **memory ordering**. They are closely related yet **not synonymous**. A 32-bit write may be atomic on a platform yet fail to ensure another thread sees the entire related data structure in a consistent state. A variable may be read repeatedly yet lack a synchronization relationship guaranteeing ordering relative to other operations. And code that appears to execute in source order can exhibit cross-thread behaviors counter to intuition when compilers and CPUs are permitted to optimize.

This lesson belongs to the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**: building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting how programs run on operating systems, CPUs, RAM, networks, databases, and practical problems.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **concurrency** from **parallelism**, and explain why interleaving creates bugs.
2. Describe the three properties **atomicity – visibility – ordering** using multi-threaded examples.
3. Identify **data races**, **race conditions**, and **lost updates**, without conflating all concurrent logic bugs.
4. Understand why an expression like **counter += 1** is typically a read–compute–write sequence rather than implicitly atomic.
5. Distinguish atomicity of **a single operation** from atomicity of **a multi-step workflow**.
6. Understand the ideas behind **compiler/CPU reordering**, **store buffers**, cache coherence, and limits of sequential models.
7. Explain **happens-before**, **synchronizes-with**, **data-race freedom**, and safe data publication.
8. Compare **relaxed, release, acquire, acq_rel, and sequentially consistent** orderings at a foundational level in the C++ model.
9. Write **mutex** and **atomic counter** examples with clear contracts.
10. Distinguish **volatile**, **atomic**, **memory fences**, **locks**, and **condition variables**, and when to use each.
11. Understand the limits of the **CPython GIL**, Python threads, processes, and coroutines.
12. Analyze races in caches, work queues, enrollment systems, and database updates.
13. Evaluate **contention**, false sharing, and lock-free/CAS/ABA characteristics.
14. Propose testing, observability, and design strategies that prevent concurrency bugs.

## 2. Concurrency and Parallelism Are Not the Same Concept

**Concurrency** is about managing multiple jobs making progress over time intervals that may overlap or interleave.

**Parallelism** is about multiple operations actually executing at the exact same moment on different execution resources.

~~~text
Concurrent on one core:
Time →
Thread A: [A1][  ][A2][  ][A3]
Thread B: [  ][B1][  ][B2][  ]

Parallel on two cores:
Time →
Core 1:   [A1][A2][A3]
Core 2:   [B1][B2][B3]
~~~

Concurrency can exist on a single core via OS thread switching. Parallelism usually requires multiple cores/execution units or hardware capable of independent simultaneous work.

### 2.1. Why Do Both Suffer Ordering Bugs?

When two tasks access shared data, outcomes can depend on **operation ordering** both under single-core interleaving and under truly parallel multi-core execution.

### 2.2. Common Execution Units

- **Thread:** shares an address space inside the same process under common OS models.
- **Process:** typically has an isolated address space and communicates via IPC/shared memory.
- **Coroutine/task:** can yield control at await/yield points.
- **Devices and external services:** operate asynchronously over networks/I/O.

You cannot look only at the words **async** or **thread** and conclude how many cores the code uses.

## 3. Three Core Properties

| Property | Question to answer | Example |
| --- | --- | --- |
| **Atomicity** | Is the operation observed as an uninterruptible unit at the contract level? | An atomic fetch_add |
| **Visibility** | When is one thread guaranteed to see another thread's changes? | Seeing data after acquire from release |
| **Ordering** | Which operations must be observed in a before–after relationship? | Writing payload before publishing ready |

### 3.1. Do Not Infer One Property from Another

Suppose a variable **ready** is updated via an atomic store. Another thread might read **ready=true** yet still lack any guarantee of seeing valid contents of a **non-atomic payload** variable, unless proper synchronization links the two threads.

**Atomic ready** protects only the operation on `ready` itself; publishing `payload` safely requires appropriate **memory ordering**, such as release/acquire in C++.

### 3.2. Operations vs. Transactions

An atomic update to **counter** does not automatically bundle permission checks, balance deduction, order insertion, and sending an email into one atomic transaction.

For atomicity, always ask: **atomic at what operation scope, in which system model, and to which observers?**

## 4. Race Conditions: Outcomes Depend on Execution Schedule

A **race condition** occurs when meaningful system behavior depends on the order/timing of concurrent jobs and can produce unwanted results.

Example of two learners enrolling in a course with one seat remaining:

~~~text
Initial state: 1 seat left

Request A reads: 1 seat left
Request B reads: 1 seat left
A decides: enrollment allowed
B decides: enrollment allowed
A writes result
B writes result
~~~

Without protection at the authoritative write point, the process can exceed capacity.

### 4.1. Race Conditions Are Broader Than Data Races

In C++ and some language models, **data race** has a technical definition concerning conflicting accesses lacking a required happens-before relation, including non-atomic accesses.

Two database transactions can **both read the same state and make wrong decisions** without any "C++ data race" in the language's memory model sense.

### 4.2. Races Do Not Always Fail

One execution schedule may happen to yield the right answer. That is why concurrency bugs are often **intermittent, hard to reproduce, and prone to vanishing when adding logs or a debugger**.

## 5. Lost Update: Illustrating Read–Compute–Write

Suppose a shared variable starts at 0 and two threads both aim to increment it by 1.

~~~text
Thread A                 Thread B
--------                 --------
Read counter = 0
                         Read counter = 0
Compute 0 + 1 = 1
                         Compute 0 + 1 = 1
Write counter = 1
                         Write counter = 1

Final result: 1
Expected: 2
~~~

This is a **lost update**: one increment disappears because both updates computed from the same stale state.

### 5.1. "One Line of Code" Does Not Mean "One Atomic Operation"

~~~python
counter += 1
~~~

Languages do not automatically guarantee the whole read, add, and write sequence is indivisible against other threads' operations.

### 5.2. Specify the Execution Model

In C/C++ programs accessing non-atomic variables across threads with unsynchronized conflicts, the problem is worse than "occasionally losing one increment": the program hits **undefined behavior** under the C++ memory model.

In Python, interpretation follows the specific language/runtime and operation, rather than copying C++ undefined-behavior rules verbatim.

## 6. Python Example Reproducing Lost Update with a Barrier

To expose the issue reliably without depending on whether **counter += 1** switches threads at a specific bytecode, we explicitly separate read and write:

~~~python
from threading import Barrier, Thread

counter = 0
both_read = Barrier(2)

def worker():
    global counter
    snapshot = counter        # Both threads read before either writes.
    both_read.wait()
    counter = snapshot + 1    # Both write 1.

a = Thread(target=worker)
b = Thread(target=worker)
a.start()
b.start()
a.join()
b.join()

print(counter)  # 1
~~~

**Barrier** ensures both threads reach the post-read checkpoint before proceeding. Here both get **snapshot=0**, because neither thread executed its write before the barrier.

### 6.1. Why Is This a Good Example?

It exposes the **update workflow flaw** rather than gambling on the scheduler interrupting mid-expression. This illustrates **lost update**, not a claim about how CPython bytecode scheduling behaves for `+=` on every run.

### 6.2. Why Does the Barrier Not Fix the Bug?

The barrier only coordinates **when the two threads proceed**. It does not turn the whole **read → add → write** sequence into a mutually exclusive operation.

Protecting `counter` requires a **lock** or an appropriate **atomic read-modify-write**.

## 7. Atomicity at the Machine and Language Levels

**Atomic** means an operation takes effect as an event never observed in an intermediate state within its guarantee scope.

Example in C++:

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

// An atomic read-modify-write:
counter.fetch_add(1, std::memory_order_relaxed);
~~~

**fetch_add** is an **atomic read-modify-write** under `std::atomic`'s contract. Two threads both calling `fetch_add` on the same `counter` will not "both read the same stale value and overwrite" as unsynchronized operations do.

### 7.1. Atomic Is Not Necessarily Free or Lock-Free

An atomic type may be implemented via hardware instructions or internal locks/runtime support depending on type, size, alignment, and platform.

**is_lock_free()** in C++ reports implementation characteristics of an atomic object; it does not make operations stronger in correctness.

### 7.2. Atomicity Does Not Create Multi-Field Invariants

~~~text
balance = 100
reserved = 0
~~~

Even if both variables are individually atomic, updating **balance minus 20** and **reserved plus 20** does not automatically form a two-field atomic transaction. A reader can observe the state between the two updates without an enclosing mechanism.

## 8. Atomic Load, Store, and Read-Modify-Write

In C++:

~~~cpp
#include <atomic>

std::atomic<int> value{0};

value.store(3, std::memory_order_relaxed);         // Atomic write
int x = value.load(std::memory_order_relaxed);     // Atomic read
int old = value.fetch_add(2, std::memory_order_relaxed);
// Without other threads: x=3, old=3, value=5.
~~~

### 8.1. An Atomic Store Is Not an Atomic Increment

Doing:

~~~cpp
int snapshot = value.load(std::memory_order_relaxed);
value.store(snapshot + 1, std::memory_order_relaxed);
~~~

consists of **two separate operations** that another thread can still interleave between; this is not an atomic increment.

### 8.2. Atomic Read-Modify-Write

**fetch_add**, **exchange**, and **compare_exchange** are RMW operations carrying atomic contracts on the target object.

### 8.3. Do Not Arbitrarily Mix Atomic and Non-Atomic Accesses

In C++, if the same memory location faces conflicting accesses across threads without synchronization, "sometimes using atomic, sometimes using a regular pointer to modify the same data" causes a data race and undefined behavior.

## 9. What Is Visibility?

One thread writes a value; another thread needs to see that change. Yet **when and under what conditions** is it guaranteed to be visible?

In concurrent programming models, visibility must never rely on claims like:

- "The CPU will flush caches after a few nanoseconds."
- "If I sleep long enough it will definitely read it."
- "RAM is shared so every value appears instantly."
- "Written earlier in source code means the other thread sees it first."

Instead, rely on **synchronization mechanisms and the language memory model**.

### 9.1. Publishing an Object

Suppose thread A prepares a struct:

~~~text
payload.name = "Course A"
payload.capacity = 100
ready = true
~~~

Thread B sees `ready=true` and reads `payload`. Both conditions must hold:

1. B sees the publication state.
2. The writes initializing `payload` before publication **happen-before** the corresponding reads of `payload` in B.

In C++, release/acquire is one way to establish that relation.

### 9.2. Visibility Depends on Synchronization Relations

Do not picture visibility as "a CPU hoarding secret data in cache forever." Hardware cache coherence and language memory models are different layers; compiler optimizations and execution rules can yield non-intuitive results when synchronization is absent.

## 10. Source Order Differs from Cross-Thread Observed Order

A thread writes:

~~~text
A: write payload = 42
B: write ready = true
~~~

In terms of **sequenced-before** within this thread, A precedes B. Whether another thread reading `ready` and then `payload` observes the intended values depends on **cross-thread synchronization relations**.

### 10.1. Why Can Compilers Reorder?

Compilers can optimize and reorder operations as long as single-thread observable behavior allowed by the language model holds. Never assume the compiler emits every load/store in exact source-line order.

### 10.2. Why Can Hardware Have Reordering Effects?

Modern CPUs use pipelines, store buffers, caches, and out-of-order execution. The ISA memory model specifies **which cross-thread outcomes may be observed**.

### 10.3. Not "CPUs Do Things Randomly"

Both compilers and CPUs are bound by language rules, ISA rules, and synchronization primitives. The point is that **those guarantees are weaker than naive sequential intuition** in certain cases.

## 11. Cache Coherence Does Not Equal Memory Ordering

**Cache coherence** coordinates copies of the same memory location across cores per the architecture's protocol.

However, per-location coherence **does not automatically guarantee ordering between operations on different locations** across all memory models.

~~~text
Thread A: write data = 42
          write ready = true

Thread B: sees ready = true
          read data
~~~

For B to read `data` safely, verify:

- **Is `data` accessed with proper synchronization?**
- **Does `ready` use a suitable publication mechanism?**
- **Is there a happens-before relation between writing and reading `data`?**

### 11.1. Why "Sharing RAM" Is Not Enough

Sharing an address/object enables exchange, yet is not a protocol governing **observation timing and global variable ordering**.

### 11.2. Caches Do Not Understand Business Rules

A coherence protocol ensures consistent cache-line states at the hardware level, yet knows nothing about two fields **balance** and **reserved** needing to change together under accounting rules.

## 12. Happens-Before: Expressing Required Ordering

**Happens-before** is a relation in a memory model defining which operations are guaranteed to precede others with respect to correctness guarantees.

In C++ (basic summary):

- Operations in one thread have a **sequenced-before** relation per language evaluation rules.
- Certain synchronization actions between two threads create a **synchronizes-with** relation.
- Combining appropriate relations yields transitive **happens-before**.

### 12.1. Release/Acquire Example

~~~text
Thread A                         Thread B
---------                        --------
data = 42
ready.store(true, release)   ->   ready.load(acquire) sees true
                                  value = data
~~~

If the acquire load reads the value published by the matching release store, **synchronizes-with** is established, implying:

~~~text
Write data = 42
   happens-before
Read data in Thread B
~~~

This supports sharing **non-atomic data** under a publish-once pattern, provided there are no other conflicting unsynchronized writes.

### 12.2. "Seeing True" Matters

An acquire load does not automatically synchronize with **any release store anywhere**. The relation depends on the specific atomic object and the value/release sequence the load actually reads from.

### 12.3. Always Specify the Model

Happens-before is a technical term defined specifically by languages like C++/Java. Do not transfer C++ details verbatim to Python, SQL, or a distributed system.

## 13. Data Races in C++ and Their Consequences

Under the C++ model, a **data race** occurs when actions from different threads access the same memory location with a conflict (at least one modification), not all are designated atomic operations, and there is no appropriate happens-before/synchronization relation.

A program containing such a data race has **undefined behavior**.

### 13.1. Dangerous Example

~~~cpp
int counter = 0;

void increment() {
    ++counter;  // Unsafe if multiple threads call concurrently without sync.
}
~~~

Two threads concurrently calling `increment` create conflicting non-atomic accesses.

### 13.2. Why Not Say "The Result Might Just Be Off by One"?

Because **undefined behavior** allows the compiler to optimize assuming the program obeys language rules. You cannot promise the outcome is merely 1 or 2 or just a stale read.

### 13.3. Ways to Avoid It

- Use a **mutex** protecting every access to the variable.
- Use **`std::atomic<int>`** with an appropriate read-modify-write.
- Partition data so no conflicting accesses exist.
- Pass messages/ownership instead of sharing mutable state.

## 14. C++ `std::atomic`: What Is the Contract?

**`std::atomic<T>`** provides operations with atomic semantics under the C++ model for supported types.

~~~cpp
#include <atomic>

std::atomic<int> counter{0};

void increment_once() {
    counter.fetch_add(1, std::memory_order_relaxed);
}
~~~

Here, **fetch_add** calls never lose updates on **counter** like separate load–store pairs, even under concurrent calls from multiple threads.

### 14.1. Atomicity and Ordering Are Two Choices

- **Operation kind:** load, store, fetch_add, exchange, compare_exchange.
- **Memory order:** relaxed, acquire, release, acq_rel, seq_cst depending on operation.

Not every order is valid for every operation. For instance, a plain **store** does not take `memory_order_acquire`; a plain **load** does not take `memory_order_release`.

### 14.2. Default Is Sequential Consistency

Many **`std::atomic`** APIs default to **`memory_order_seq_cst`** when no memory order is passed.

That is easier to reason about at an introductory level, yet you must still design **workflows** properly; `seq_cst` does not turn two operations on two different atomics into one transaction.

## 15. Memory Order Levels: Conceptual Map

In C++:

| Memory order | Core idea | Typical use case |
| --- | --- | --- |
| **relaxed** | Atomicity and modification order of the atomic itself; no release/acquire sync for other data | Standalone statistics counter |
| **release** | Publishes prior operations for observation by a matching acquire | Writing a ready flag |
| **acquire** | Receives data published via a matching release | Reading a ready flag |
| **acq_rel** | Both receives and publishes, typically for RMW | State handoff operations |
| **seq_cst** | Provides a stronger single global total order among seq_cst operations | Simple patterns needing intuitive reasoning |

### 15.1. Stronger Order Does Not Lock Multiple Variables

`seq_cst` is a **memory-order guarantee**, not "all statements in the function run like a critical section."

### 15.2. Relaxed Does Not Mean Torn Operations

A **relaxed atomic store** is still atomic for that atomic object. It simply does not establish **happens-before** for ordinary data written elsewhere.

### 15.3. Choosing an Ordering Level

Beginners should prefer **mutexes** or **`seq_cst`** unless there is a clear requirement for weaker orderings. Using relaxed/release/acquire requires proving **synchronization paths**, not just guessing because a test run seemed to work.

## 16. Relaxed Atomics: Counting Without Publishing Other Data

Example tracking completed job count:

~~~cpp
#include <atomic>

std::atomic<unsigned long long> completed{0};

void on_job_completed() {
    completed.fetch_add(1, std::memory_order_relaxed);
}
~~~

If `completed` is purely a **statistic counter** and is not used to signal that other job data is ready for readers, `relaxed` can suffice for **lossless counting**.

### 16.1. What Relaxed Still Guarantees

- Operations on the atomic itself have atomic semantics.
- A modification order exists per atomic object under the C++ model.
- Read-modify-writes like `fetch_add` coordinate updates on the same object.

### 16.2. What Relaxed Does Not Guarantee

- Does not publish values of a **non-atomic payload**.
- Does not enforce ordering across different atomics per application intent.
- Does not make a **multi-field invariant** atomic.

### 16.3. Flawed Reasoning Example

If thread A writes job data and then performs a relaxed counter increment, thread B seeing the counter increase **is not sufficient** to safely read that job's non-atomic data without another synchronization mechanism.

## 17. Release and Acquire: Publishing a Ready State

A common pattern has one thread prepare data and then publish a flag:

~~~text
Producer:
  write payload
  ready.store(true, release)

Consumer:
  wait ready.load(acquire) == true
  read payload
~~~

If the consumer reads the value written by the matching release, operations before the release in the producer **happen-before** operations after the acquire in the consumer under the C++ model.

### 17.1. One-Way Ordering

- **Release** sets a barrier so prior operations are not observed improperly relative to publication per contract.
- **Acquire** ensures subsequent operations are properly ordered after the published data received.

Do not describe release as "flushing all RAM to disk" or acquire as "reloading every cache line." They are **memory-model ordering semantics**, implemented appropriately by compilers and hardware.

### 17.2. Missing Matching Acquire

A relaxed load reading `ready=true` **does not establish the corresponding synchronizes-with edge** needed to safely read non-atomic payload.

### 17.3. When More Writers Exist

Publish-once patterns require a clear contract that **payload is not concurrently mutated** after publication in a conflicting way. If multiple producers keep modifying payload, a richer synchronization design is needed.

## 18. Complete C++ Example: Safe Publication

~~~cpp
#include <atomic>
#include <iostream>
#include <thread>

int main() {
    int payload = 0;
    std::atomic<bool> ready{false};

    std::thread producer([&]() {
        payload = 42;  // Plain write before publication.
        ready.store(true, std::memory_order_release);
    });

    std::thread consumer([&]() {
        while (!ready.load(std::memory_order_acquire)) {
            std::this_thread::yield();
        }

        // Acquire read the value published by release:
        std::cout << payload << '\n';
    });

    producer.join();
    consumer.join();
}
~~~

Expected output:

~~~text
42
~~~

### 18.1. Why Does Reading Payload Cause No Data Race Here?

- Producer writes `payload` **before** the release store.
- Consumer observes **`ready=true`** via the acquire load.
- The matching release store and acquire load create **synchronizes-with**.
- Writing `payload` happens-before reading `payload`.
- No thread mutates `payload` further after publication.

### 18.2. What If Acquire Changes to Relaxed?

The synchronization relation used to prove safe access to non-atomic `payload` disappears. The code cannot be deemed safe just because it routinely prints 42 on one specific CPU.

### 18.3. Why Is This Example Still Not Optimal for All Apps?

A **spin/yield** loop can waste CPU or add latency if waiting long. Real applications often use **`condition_variable`, semaphores, atomic wait/notify, or queues**.

This code focuses on illustrating **ordering**, not recommending busy waiting for every producer–consumer system.

## 19. Store Buffering Litmus Test

Two threads access two atomics initialized to 0:

~~~cpp
#include <atomic>

std::atomic<int> x{0};
std::atomic<int> y{0};

// Thread A:
x.store(1, std::memory_order_relaxed);
int r1 = y.load(std::memory_order_relaxed);

// Thread B:
y.store(1, std::memory_order_relaxed);
int r2 = x.load(std::memory_order_relaxed);
~~~

With `relaxed`, the outcome **r1=0 and r2=0** can be allowed: neither thread observes the other's write at its load under the guaranteed ordering rules.

### 19.1. Why Is That Surprising?

If you assume all instructions from both threads fit into a **single interleaved order** respecting each thread's program order, both loads cannot read 0 after both threads already stored 1 in source order.

Relaxed does not impose such a strong global sequential order.

### 19.2. What If All Operations Are `seq_cst`?

In the version where all corresponding stores/loads are **`memory_order_seq_cst`**, `r1=0` and `r2=0` is **forbidden** in this litmus test, because `seq_cst` operations share a single total order consistent with the relevant constraints.

### 19.3. "Allowed by the Model" Does Not Mean "Guaranteed to Happen"

An **allowed** outcome does not mean it occurs on every run or every CPU architecture. Repeating a test many times and never observing an outcome **does not prove** the model forbids it.

## 20. Mistakes with Release/Acquire

### 20.1. Placing Release Without Acquire

~~~cpp
// Producer
payload = 42;
ready.store(true, std::memory_order_release);

// Consumer
if (ready.load(std::memory_order_relaxed)) {
    // Missing matching acquire to justify safe plain payload read.
}
~~~

**A one-sided release does not establish full publish/receive synchronization** for non-atomic data in the example.

### 20.2. Acquiring a Different Variable

If the producer releases on **readyA** while the consumer acquires an unrelated **readyB**, there is no automatic reason to assume `payload` was synchronized.

### 20.3. Reading Flag Then Reading Payload with Mixed Accesses

Guarantees require examining the exact **atomic object**, **value read by the load**, **release sequences where relevant**, and any other operations on `payload`.

### 20.4. Using `memory_order_consume`

C++ includes **`memory_order_consume`**, which has a complex history and implementation support story. At an introductory level, focus on acquire/release/seq_cst rather than building logic around `consume`.

## 21. Mutexes: Preserving Multi-Operation Invariants

A **mutex** permits only one thread at a time to own the lock, thereby protecting a **critical section**.

~~~cpp
#include <mutex>

int counter = 0;
std::mutex counter_mutex;

void increment() {
    std::lock_guard<std::mutex> guard(counter_mutex);
    ++counter;
}
~~~

If **all conflicting accesses** to `counter` follow the same mutex, increments occur inside a mutually exclusive region.

### 21.1. What Does a Lock Solve?

- **Mutual exclusion:** no two owners enter the mutex-protected region at once.
- **Visibility/ordering:** lock/unlock carry appropriate synchronization semantics per language model.
- **Multi-operation invariants:** check-then-update can execute within one critical section.

### 21.2. Protecting Multiple Variables Under One Mutex

~~~cpp
#include <mutex>

int capacity = 100;
int enrolled = 0;
std::mutex enrollment_mutex;

bool enroll_one() {
    std::lock_guard<std::mutex> guard(enrollment_mutex);
    if (enrolled >= capacity) {
        return false;
    }
    ++enrolled;
    return true;
}
~~~

This illustrates **threads inside one process sharing these variables**. Across multiple processes/servers, an in-process mutex **does not protect shared database records across servers**.

### 21.3. The Lock Must Span the Whole Decision

Checking **`enrolled < capacity`** outside the lock and locking only during increment still lets two threads decide to enroll based on stale data.

## 22. Python Example: Using Lock to Protect a Counter

~~~python
from threading import Lock, Thread

counter = 0
counter_lock = Lock()

def increment_many(times):
    global counter
    for _ in range(times):
        with counter_lock:
            counter += 1

threads = [
    Thread(target=increment_many, args=(10_000,))
    for _ in range(4)
]

for thread in threads:
    thread.start()

for thread in threads:
    thread.join()

print(counter)  # 40000
~~~

### 22.1. Why Does `with lock` Matter?

Each increment sits inside a **mutually exclusive** region. Releasing the lock at block exit lets other threads continue and provides synchronization semantics per the library/runtime.

### 22.2. Protect All Access Paths

If another thread reads or writes `counter` outside that mechanism when consistency is needed, critical-section reasoning breaks down.

### 22.3. Locks Do Not Make Operations Faster

Locks add overhead and can make threads wait. The goal is **correctness first**, then optimizing if profiling shows significant contention.

## 23. Python and the GIL: What Is Guaranteed and What Is Not

In **traditional CPython versions**, the **Global Interpreter Lock (GIL)** limits multiple threads from executing Python bytecode concurrently in one interpreter under that model.

However, **the GIL does not mean every application-level operation is atomic or race-free**.

### 23.1. Why You Cannot Rely on the GIL to Protect Workflows

- High-level expressions can span multiple steps.
- Code can invoke native libraries, I/O, or functions releasing the GIL under applicable conditions.
- Threads can switch between execution points defined by the runtime.
- Semantics of compound structures and Python builds can differ.
- **Free-threaded** configurations/runtimes have different execution characteristics.

Therefore, sound design uses **Lock, Queue, Condition**, or documented synchronization structures rather than relying on an implementation detail of one build.

### 23.2. The GIL Differs from Application-Held Locks

- The GIL governs runtime bytecode execution.
- **`threading.Lock`** is an application tool protecting **specific data and invariants**.

The two serve different purposes.

### 23.3. Avoid Generalizing from One Passing Example

If **`counter += 1`** returns the right sum over thousands of runs on one CPython build, that does not prove correctness across all runtimes, operations, or when callbacks/extensions exist.

## 24. Asyncio Also Has Race Conditions

In common asyncio usage, multiple coroutines on the same event loop alternate execution. They can race across **`await`** points when mutating shared state.

~~~python
import asyncio

counter = 0

async def increment_bad():
    global counter
    snapshot = counter
    await asyncio.sleep(0)  # Yields control.
    counter = snapshot + 1

async def main():
    await asyncio.gather(increment_bad(), increment_bad())
    print(counter)  # 1 under the schedule produced here.

asyncio.run(main())
~~~

Both coroutines can read `snapshot=0` before updating. The result is a **lost update** without needing two Python threads running in parallel on two cores.

### 24.1. Fixing with `asyncio.Lock`

~~~python
import asyncio

counter = 0
counter_lock = asyncio.Lock()

async def increment_safe():
    global counter
    async with counter_lock:
        counter += 1

async def main_safe():
    await asyncio.gather(increment_safe(), increment_safe())
    print(counter)  # 2

asyncio.run(main_safe())
~~~

The example uses one event loop with the lock created/used in the appropriate context. **`asyncio.Lock` is neither an inter-process lock nor a lock for arbitrary OS threads**; choose tools matching the execution model.

### 24.2. Avoid Holding Locks Across Long I/O Unnecessarily

A coroutine using **`async with lock`** and awaiting the network inside the lock blocks other coroutines far longer than needed. Keep critical sections short while **still enclosing all operations requiring protection**.

## 25. Threads, Processes, and Shared Memory

A process usually has its **own address space**, whereas threads within a process usually share objects and memory regions.

### 25.1. Separate Processes Do Not Automatically Share a Counter

Two independent Python processes can both define a **`counter`** variable without sharing the same data object. Communicating requires IPC, shared memory, a database, or an external service.

### 25.2. Shared Memory Across Processes Needs Synchronization

If processes jointly access a shared region, conflicting operations still require atomic/lock mechanisms or suitable protocols.

### 25.3. A Lock on One Server Does Not Protect Other Servers

Suppose two API instances run on two machines. Each instance has its own mutex:

~~~text
Server A has mutex_A
Server B has mutex_B
Both update the enrollment table in the database
~~~

The two mutexes **do not coordinate with each other**. Shared data invariants must be protected at the shared authority, such as database transactions, unique constraints, or conditional updates.

## 26. Condition Variables: Wait for Conditions Rather Than Spinning

A **condition variable** pairs a shared condition with a mutex. A waiting thread typically:

1. Holds the lock and checks the condition.
2. If unsatisfied, calls `wait` to temporarily release the lock and sleep.
3. Upon waking, re-acquires the lock and **rechecks the condition**.
4. Proceeds only when the condition is actually true.

Python example:

~~~python
from threading import Condition, Thread

condition = Condition()
items = []

def take_one():
    with condition:
        while not items:
            condition.wait()
        return items.pop(0)

def put_one(value):
    with condition:
        items.append(value)
        condition.notify()

consumer = Thread(target=lambda: print(take_one()))
consumer.start()

put_one("job-1")
consumer.join()
~~~

### 26.1. Why Use `while`?

- A thread can wake even when the condition is unmet.
- Multiple consumers can compete after a notification.
- State may change before the thread re-acquires the lock.

**Notification does not replace the predicate**. Only when the predicate holds inside the critical section can execution safely proceed.

### 26.2. Avoiding Lost Wakeups

Checking the condition and waiting must follow the **check–wait under lock** protocol. Checking outside the lock before starting to wait leaves a window where a notification can arrive in between, causing the waiter to sleep even though work is ready.

### 26.3. Prefer Built-In Queues When Appropriate

For standard producer–consumer flows across Python threads, **`queue.Queue`** already encapsulates synchronization and queue management, and is usually simpler than rolling a custom Condition.

## 27. Compare-and-Swap (CAS): Conditional Updates

**Compare-and-swap / compare-and-exchange** is a family of atomic operations that checks the current value and updates it only if it matches an expected value.

Model:

~~~text
Read expected value
If current value == expected:
    write desired atomically
    report success
Else:
    report failure and update expected per interface
~~~

A simple C++ example for an enrollment counter inside **one process**:

~~~cpp
#include <atomic>

constexpr int capacity = 100;
std::atomic<int> enrolled{0};

bool try_enroll() {
    int current = enrolled.load(std::memory_order_relaxed);

    while (current < capacity) {
        if (enrolled.compare_exchange_weak(
                current,
                current + 1,
                std::memory_order_relaxed)) {
            return true;
        }
        // On failure, current is updated per API.
    }

    return false;
}
~~~

### 27.1. Why Does This Prevent Exceeding Capacity?

Multiple threads can observe **`current=99`**, yet only the CAS whose expected value still matches succeeds in flipping **99→100**. The remaining thread fails, observes the updated value, and stops.

### 27.2. Limitations of the Example

- **capacity** is an unchanging constant.
- **enrolled** is a shared atomic not modified outside the contract.
- Code maintains only a **count invariant** inside one process.
- No DB writes, duplicate-learner checks, or payments.
- Relaxed suffices for coordinating the counter itself, **not publishing other payloads**.

### 27.3. Why Is `compare_exchange_weak` in a Loop?

The **weak** variant may spuriously fail under the C++ contract. Looping with the updated expected value is standard practice with CAS.

## 28. The ABA Problem with CAS

CAS may compare only **current value** against **expected**.

Suppose a thread reads value A and pauses. Meanwhile another thread transforms the state:

~~~text
A -> B -> A
~~~

When the first thread resumes, CAS sees state is A again and can succeed, even though data underwent significant changes.

### 28.1. Conceptual Example

In a lock-free linked stack:

1. Thread 1 reads pointer `head=A`.
2. Thread 2 pops A, pops B, then pushes A back.
3. Thread 1 sees `head` still equals A, so CAS may miss that the underlying structure changed.

### 28.2. Possible Remedies

- Pointers tagged with **version/tag counters**.
- Hazard pointers, epoch-based reclamation, or suitable lifetime-safety mechanisms.
- Designing algorithms with strict node ownership and reuse rules.
- Using a mutex when complex lock-free structures bring no needed benefit.

**Atomic CAS does not automatically solve memory lifetimes or ABA.**

## 29. Lock-Free, Wait-Free, and "Without Mutexes"

A **lock-free** algorithm provides a system-wide progress guarantee under the relevant definition: under contention, not all threads stall permanently merely because one thread stops while holding a lock.

**Wait-free** is stronger: every operation is guaranteed to finish in a bounded number of steps per the algorithm's definition/assumptions.

### 29.1. Do Not Confuse with "Never Has to Wait"

Lock-free does not guarantee individual thread fairness. One thread can repeatedly fail CAS and suffer **starvation** while other threads keep completing operations.

### 29.2. Lock-Free Is Not Always Faster

Costs can include:

- Many failed CAS retries under high contention.
- Cache-line bouncing.
- Reclamation and ABA management.
- Complex retry logic.
- Testing and verification difficulty.

A simple mutex can outperform lock-free code when critical sections are short and contention is low.

## 30. Contention, False Sharing, and Cache-Line Bouncing

Even when two threads update **two separate variables**, performance can drop if those variables sit on the same cache line written alternately by multiple cores.

**False sharing** occurs when logically unshared data shares a **hardware coherence unit**, causing unnecessary cache-state transfers.

~~~text
Cache line X:
| counter_A | counter_B | ... |

Core 1 writes counter_A
Core 2 writes counter_B
Different variables, yet the same cache line must be coordinated.
~~~

### 30.1. Shared Atomic Counters Can Become Hotspots

A single counter hammered by dozens of threads forces all cores to contend over one cache line.

### 30.2. Options to Consider

- Thread-local counters merged periodically.
- Sharded counters.
- Aligning/separating memory after measuring false sharing.
- Lowering frequency of global state updates.
- Batching operations.

### 30.3. Tradeoffs in Results

Periodic merging yields statistics that are **not strictly instantaneous**. If exact point-in-time counts are needed, specify the snapshot/synchronization protocol.

Never alter semantics just to reduce contention without agreeing on requirements.

## 31. Deadlock, Starvation, and Lock Ordering

**Deadlock** can occur when two or more threads wait on each other in a resource dependency cycle.

~~~text
Thread A holds lock_1, waits for lock_2
Thread B holds lock_2, waits for lock_1
=> Neither progresses.
~~~

### 31.1. Enforce Consistent Lock Ordering

If all threads always acquire `lock_1` before `lock_2`, the risk of forming a cycle between those two locks is eliminated.

### 31.2. Keep Critical Sections Short

Avoid slow network I/O or unnecessary operations while holding a mutex if they can move outside while **preserving invariants**.

### 31.3. Starvation and Fairness

A thread can be delayed excessively even while the system makes progress. Mutexes do not automatically serve waiting threads in FIFO order; fairness policies depend on implementation.

### 31.4. Priority Inversion

A high-priority task needing a lock held by a low-priority task while other tasks preempt the CPU can create **priority inversion**. Real-time systems may need protocols like priority inheritance.

## 32. Volatile, Atomic, and Memory Fences Do Not Replace Each Other

### 32.1. `volatile` in C/C++

The **`volatile`** keyword in C++ carries semantics for observable accesses per language rules—such as certain hardware/device I/O cases—yet **does not make operations atomic and does not provide complete cross-thread synchronization**.

~~~cpp
volatile int shared_counter = 0;

// NOT a valid solution for multi-threaded increments:
void unsafe_increment() {
    ++shared_counter;
}
~~~

Using `volatile` as a "cure for races" is a common mistake.

### 32.2. `volatile` in Java

**`volatile` in Java** carries semantics defined by the **Java Memory Model**, including visibility and ordering/happens-before guarantees when writing/reading a volatile field. That still **does not mean** **`x++`** on a volatile field is an atomic read-modify-write.

Thus two languages sharing the keyword **volatile** do not share the same contract.

### 32.3. Memory Fences

A **fence** establishes memory ordering constraints, yet using fences properly is error-prone: you must analyze their interaction with atomic operations and the exact language model.

**Fences do not create mutual exclusion.** Two threads concurrently writing a plain non-atomic variable with arbitrary fences still have a data race.

### 32.4. Design Priority

If you simply need to protect a business invariant, start with **mutexes or library synchronization structures**. Turn to low-level fences only with an explicit model, proof, and verified performance need.

## 33. Immutability, Ownership, and Message Passing

One strategy to reduce races is **reducing shared mutable state**.

### 33.1. Immutable Data

If an object is safely initialized and never mutated afterward, multiple threads can read it without locking every read in many language models (initial **safe publication** is still required).

### 33.2. Ownership

Having one worker exclusively own a structure while other workers send modification request messages reduces direct concurrent mutation.

### 33.3. Message Passing

~~~text
Worker A ── message ──> Worker B
                      (owns state B)
~~~

This can use queues, channels, actors, or separate services.

Still, **message passing does not automatically make multi-step workflows atomic**, and queues may require retries, idempotency, or deduplication per contract.

### 33.4. Python Queue Example

~~~python
from queue import Queue
from threading import Thread

jobs = Queue()
results = []

def worker():
    while True:
        job = jobs.get()
        try:
            if job is None:
                return
            # Only one worker in this example owns results.
            results.append(job * 2)
        finally:
            jobs.task_done()

consumer = Thread(target=worker)
consumer.start()

for job in (1, 2, 3):
    jobs.put(job)

jobs.put(None)
jobs.join()
consumer.join()

print(results)  # [2, 4, 6]
~~~

This example has **one consumer**. If you increase workers and let all mutate `results`, re-examine ownership/result order and concurrency contracts. The queue synchronizes putting/getting jobs; **it does not automatically synchronize every object jobs touch**.

## 34. Safe Publication and One-Time Initialization

A common scenario:

1. Create a configuration structure.
2. Populate all fields.
3. Publish the structure to other threads.
4. Thereafter the structure is read-only.

### 34.1. Why Is Safe Publication Needed?

Without synchronization, another thread is not guaranteed to observe proper initialization under the language's memory semantics.

### 34.2. Two Common Patterns

- **Mutex:** the initializing thread publishes under lock; other threads acquire the same lock before reading.
- **Release/acquire:** publish via an atomic flag/pointer with proper data lifetime and ordering.

### 34.3. Once Initialization

Many languages/libraries offer **`call_once`/once flags** or concurrency-safe lazy initialization.

In C++:

~~~cpp
#include <mutex>

std::once_flag init_flag;

void initialize_resources();

void use_resources() {
    std::call_once(init_flag, initialize_resources);
    // Per call_once contract, matching calls synchronize properly.
}
~~~

This snippet is a skeleton; **`initialize_resources`** must be defined. Prefer standardized library mechanisms over rolling double-checked locking with plain unsynchronized variables.

### 34.4. What If Published Data Keeps Changing?

Safe publication of initial state **does not permit** subsequent concurrent reads/writes without a synchronization protocol. For hot-reloaded configuration, design immutable snapshots, locks, or atomic pointers with proper lifetime management.

## 35. Databases: Transaction Atomicity Differs from CPU Atomics

Suppose multiple servers handle course enrollment. The business rule is:

\[
0\le enrolled\le capacity.
\]

An atomic counter inside process A does not protect data in a database when process B runs on another machine.

### 35.1. Wrong Model: Independent Read Then Write

~~~text
A: SELECT enrolled, capacity -> 99/100
B: SELECT enrolled, capacity -> 99/100
A: UPDATE enrolled = 100
B: UPDATE enrolled = 100 or creates two enrollments
~~~

Depending on the data model, the counter may lose an update or actual enrollments can exceed capacity.

### 35.2. Conditional Update at the Authority Point

An illustrative PostgreSQL statement:

~~~sql
UPDATE courses
SET enrolled = enrolled + 1
WHERE id = $1 AND enrolled < capacity
RETURNING enrolled;
~~~

Conditional updates in a database protect count boundaries for applicable operations via DBMS concurrency control and transactions.

**Updating one number alone** is insufficient for the whole workflow if you must also insert an enrollment, prevent duplicate learners, handle payment, or emit events.

### 35.3. Transactions and Constraints

A sound workflow may need:

- Unique constraint on `(course_id, student_id)`.
- Transaction covering seat update and enrollment creation.
- Checking affected row counts.
- Appropriate isolation level and conflict retry handling.
- Idempotency keys if clients can retry requests.

### 35.4. Database Atomicity Is Not a `memory_order`

ACID atomicity concerns whether a **transaction** takes effect all-or-nothing under database contracts. C++ atomicity and `memory_order` concern **memory operations and thread ordering**.

Both layers share the idea of "not observed half-done," yet **mechanisms, scope, and costs differ vastly**.

## 36. Distributed Systems: Visibility and Ordering Over Networks

Across servers, messages can be delayed, lost, duplicated, or delivered out of order by protocol and network design.

### 36.1. No Automatic Shared-Memory Happens-Before

Thread A performing an atomic release on machine 1 and thread B performing an atomic acquire on another atomic on machine 2 **do not synchronize over the network** via normal C++ mechanics.

Distributed data requires **communication protocols, version ordering, consensus, or distributed transactions** depending on requirements.

### 36.2. Linearizability vs. Eventual Consistency

- **Linearizability:** for a given object/operation, actions behave as if occurring at instantaneous points respecting real-time order per definition.
- **Eventual consistency:** if updates cease and convergence assumptions hold, replicas drift toward an identical state over the long term.

Distributed systems trade off consistency levels; never equate an **atomic machine instruction** with a **linearizable distributed register**.

### 36.3. Emails and Outboxes

Sending an email after a database commit can fail. A **transactional outbox** records the event inside the same transaction, and a worker delivers it later with retries and deduplication/idempotency.

System correctness requires addressing both **database atomicity** and **reliable message delivery**.

## 37. Case Study: Parallel Submission Grading System

A learning platform accepts many submissions and runs multiple workers to grade them.

~~~mermaid
flowchart TD
    API["Submission intake API"] --> DB["DB stores submission"]
    DB --> Q["Job queue"]
    Q --> W1["Grading worker A"]
    Q --> W2["Grading worker B"]
    W1 --> RESULT["Write result via transaction"]
    W2 --> RESULT
    RESULT --> EVENT["Outbox / notification"]
~~~

### 37.1. Correctness Layers

| Boundary | Risk | Suitable mechanism |
| --- | --- | --- |
| Inside a multithreaded worker | Mutating shared state causes races | Mutex/atomic/ownership |
| In the job queue | Duplicate or redelivered jobs | Idempotency, job status |
| In the database | Two workers update the same submission concurrently | Transactions, versions, conditional updates |
| Over the network | Timeout obscures whether work finished | Idempotent retries |
| Generating reports | Reading incomplete state | Snapshots/transactions or published state |
| Sending notifications | DB commits yet send fails | Outbox and workers |

### 37.2. Avoid a Single "Global Lock" for the Entire System

An in-process global lock does not span servers. Distributed locks carry overhead and issues like lease expiry, paused workers, or split-brain depending on design. Prefer enforcing constraints at the **authoritative data store**.

### 37.3. Versioning Results

When a worker re-grades the same submission:

~~~text
Worker A processes version 1
Worker B processes version 2
A finishes after B
~~~

If results simply overwrite by **completion time**, version 1 can overwrite version 2. A **conditional update by version/epoch** prevents stale overwrites.

### 37.4. Atomic and Visible at Each Layer

- Atomic counter: lossless increments **inside a suitable memory region**.
- Lock: operations in the same critical section are ordered and mutually exclusive.
- DB transaction: records change together across transaction boundaries.
- Outbox: recorded events can be processed reliably per policy.

No single mechanism handles every boundary alone.

## 38. Designing Critical Sections Properly

A good critical section should:

1. Identify the **invariant** to preserve.
2. Identify exactly **which data** belongs to that invariant.
3. Identify **all access paths** that can conflict.
4. Protect the full **read–check–update** sequence.
5. Keep the lock span as short as possible **while preserving correctness**.
6. Handle exceptions so locks are released.
7. Establish lock-ordering policies when multiple locks are needed.

### 38.1. Wrong: Checking Outside the Lock

~~~python
# Broken pattern if multiple threads can run concurrently:
if enrolled < capacity:
    with lock:
        enrolled += 1
~~~

Another thread can alter `enrolled` between the check and the increment.

### 38.2. Correct for Process-Local State

~~~python
with lock:
    if enrolled < capacity:
        enrolled += 1
        accepted = True
    else:
        accepted = False
~~~

This snippet assumes **lock, enrolled, and capacity** are declared and all related operations obey the same lock.

### 38.3. Distinguish Unlocked Reads

If a caller reads **`enrolled`** elsewhere to display seats left, decide whether that value requires **strong point-in-time consistency** or can be an approximate statistic.

Never permit an unlocked write path just because "a read doesn't hurt."

## 39. Testing Concurrency Bugs

Concurrency bugs can depend on rare schedules, so one passing test run is never enough.

### 39.1. Constructing Schedules with a Barrier

The Section 6 example forces two threads to read before writing, producing a **controlled lost update**. Synchronization helpers can bring multiple tasks together at contention points.

### 39.2. Stress Testing

- Increase thread counts and iterations.
- Vary core counts, background load, and runtime configurations.
- Repeat many times.
- Test boundary inputs.
- Capture all errors/exceptions instead of swallowing them.

**Stress tests do not prove race freedom**, because they cannot observe every possible execution schedule.

### 39.3. ThreadSanitizer and Analysis Tools

For C/C++ with supported builds/OSes, **ThreadSanitizer** detects many memory data races in observed runs. It does not automatically detect all business race conditions and has scope limits across synchronization/system types.

### 39.4. Checking Invariants

Better than merely checking "did not crash":

~~~text
actual enrollments <= capacity
no two active enrollments share learner/course
final counter == total valid updates
job state never transitions from COMPLETED back to PROCESSING
~~~

### 39.5. Happens-Before Proofs

For low-level atomics, explicitly answer:

- Who writes the data?
- Which atomic publishes it?
- Which load receives the published value?
- Which happens-before edge protects every non-atomic access?
- Does the data lifetime outlast all readers?
- Can any other writer conflict?

If you cannot answer these, use a **simpler synchronization pattern**.

## 40. Performance Tradeoffs of Synchronization

A program using locks/atomics may be correct yet fall short of throughput goals.

### 40.1. Costs Can Come From

- Waiting on locks.
- Context switches or sleep/wakeup.
- Cache-line bouncing and coherence traffic.
- CAS retries under high contention.
- Memory-order constraints limiting certain optimizations.
- Creating threads/tasks.
- Allocating and reclaiming shared data.

### 40.2. Adding Threads Does Not Always Help

Suppose a job has serial fraction \(s\); with \(p\) ideal processors, Amdahl's model gives the bound:

\[
S(p)=\frac{1}{s+(1-s)/p}.
\]

With \(s=0.25,p=4\), ideal speedup is only:

\[
S(4)=\frac{1}{0.25+0.75/4}\approx2.286.
\]

Contended locks can push real performance even lower.

### 40.3. Batching and Sharding

If statistical updates can be batched, reducing lock acquisitions or shared atomic updates can help. Clarify **instantaneous accuracy**, snapshot timing, and potential data loss if a worker fails.

### 40.4. Measure Before Choosing Relaxed

`seq_cst` or mutexes are often fast enough; weakening memory orders to "optimize" without measuring and proving correctness easily creates severe, hard-to-reproduce bugs.

## 41. Choosing Mechanisms by Problem Type

| Need | Suitable mechanism | Limits to remember |
| --- | --- | --- |
| Protect multiple variables in one process | Mutex/lock | Only binds callers using that lock |
| Independent, frequently updated counter | Atomic `fetch_add` | Does not publish other objects under weak ordering |
| Publish data once | Release/acquire or mutex | Needs matching sync pair and lifetime |
| Wait for work availability | Condition/Queue/Semaphore | Use predicates and avoid missed wakeups |
| Producer–consumer | Queue/channel/message passing | Shared payloads still need contracts |
| One-time initialization | Once flag/`call_once` | Account for init errors and lifetimes |
| Capacity updates in database | Transactions/conditional updates/constraints | In-process locks are insufficient |
| Updates across multiple services | Versioning/idempotency/transactions | Memory sync does not cross networks |
| Read-only data across threads | Immutable snapshot + safe publication | Safe publication still matters |
| Lock-free structures | CAS + proper reclamation | ABA, starvation, complex verification |

**No single mechanism is universally optimal.** Choose the minimum guarantee sufficient for correctness, then check real performance.

## 42. Common Confusions

| Confusion | Why wrong? | Right understanding |
| --- | --- | --- |
| "One line of code is atomic" | Can consist of multiple steps | Check operation contract and runtime |
| "Atomic means all related state is consistent" | Atomic applies only to the protected target/op | Multi-variable invariants need separate mechanisms |
| "Cache coherence ensures source-code ordering" | Coherence and ordering are distinct layers | Follow the memory model |
| "Sleeping long enough ensures visibility" | Sleep creates no synchronization relation | Use acquire/release or locks |
| "Relaxed means non-atomic" | Relaxed is still atomic on the object | Only relaxes ordering guarantees |
| "One-sided release is enough" | Needs a matching synchronization path | Acquire must read matching release |
| "`seq_cst` turns multiple ops into a transaction" | Operations remain separate events | Use locks/transactions for multi-field invariants |
| "`std::atomic` is always lock-free" | Depends on type and platform | Check `is_lock_free` if needed |
| "C++ `volatile` fixes race conditions" | Provides no full thread synchronization | Use atomic/mutex |
| "The GIL makes all Python updates safe" | Does not protect all workflows/runtimes | Use locks/queues per contract |
| "Single-threaded async cannot race" | Interleaving happens across `await` | Protect shared state |
| "Python lock on server A protects shared DB" | Server B does not share that lock | Protect at the database |
| "`Condition.notify` means condition is true" | Multiple consumers / spurious wakeups | Check predicate in `while` |
| "CAS can never have bugs" | ABA, lifetimes, and ordering remain | Design lifetimes/protocols |
| "Lock-free is always fast" | Retries/coherence contention exist | Benchmark per workload |
| "Two atomics equal a two-field transaction" | No composite atomicity | Mutex or single shared structure |
| "Passing tests mean no races" | Buggy schedule may not have appeared | Stress, sanitizers, proofs |
| "More threads always raise throughput" | Serial portions and contention limit scaling | Analyze Amdahl and measure |

## 43. Practice Exercises

### Exercise 1 — Distinguishing Concurrency and Parallelism

A single-core system alternates threads A and B. Is this concurrent or parallel? With two cores executing A and B simultaneously, how does the conclusion change?

### Exercise 2 — Lost Update

Two threads read `counter=10`, then each adds 1 and writes. Which final values can appear under an unsynchronized read–compute–write schedule? What is the right value for two increments?

### Exercise 3 — Three Properties

Explain atomicity, visibility, and ordering when a producer writes **payload=42** then publishes **ready=true**, and a consumer waits on `ready` before reading `payload`.

### Exercise 4 — Atomic Store vs. RMW

Why is a **load + store** pair on an atomic counter not an atomic increment? Name the suitable atomic operation in C++.

### Exercise 5 — Relaxed

When is **`fetch_add(relaxed)`** appropriate? Why does seeing a statistics counter increase not grant a consumer permission to read non-atomic data of the completed job?

### Exercise 6 — Release/Acquire

Producer writes plain `payload` then `ready.store(true, release)`. Consumer uses `ready.load(acquire)` and reads true before reading `payload`. State what synchronization guarantees hold and what conditions cannot be violated.

### Exercise 7 — Store Buffering

Two threads use atomics `x/y` starting at 0; each stores 1 to its own variable then loads the other. Under the C++ relaxed model, can both loads return 0? What if all operations are `seq_cst`?

### Exercise 8 — Data Race in C++

Two threads increment a plain `int` via `++counter` without locking. Is this just "might lose an increment" or a more severe language-model failure?

### Exercise 9 — Python Barrier

Why does the example where two threads read `snapshot` before a Barrier and both write `snapshot+1` from initial `counter=0` yield final value 1?

### Exercise 10 — The GIL

Should the GIL be used to justify omitting all locks in multithreaded Python programs? Give at least two reasons.

### Exercise 11 — Async Race

Two coroutines read `total=0`, `await sleep(0)`, and write `total=snapshot+1`. Can a lost update occur despite running on one event loop?

### Exercise 12 — Mutex and Invariants

Capacity is 100, `enrolled=99`. Two threads attempt to enroll. Why can checking outside the lock and locking only the increment exceed the limit? Fix the lock boundaries.

### Exercise 13 — Condition Variable

Why must a consumer use **`while not queue: condition.wait()`** instead of `if`, and why must the check sit under the same lock?

### Exercise 14 — CAS

Two threads both see `enrolled=99`, `capacity=100`. Using CAS from 99 to 100, what happens to the two updates? What does in-process CAS fail to solve in a database?

### Exercise 15 — ABA

Briefly explain what an A→B→A transition can mislead CAS into assuming. Give one mitigation.

### Exercise 16 — Deadlock

Thread A holds `lock_1` and waits for `lock_2`; thread B holds `lock_2` and waits for `lock_1`. What bug is this? Propose a simple prevention rule.

### Exercise 17 — False Sharing

Two threads update two separate variables sharing the same cache line. Why can performance suffer? Name one way to reduce the effect.

### Exercise 18 — Conditional DB Updates

Three API servers update course seats concurrently. Why are per-server mutexes insufficient? Show a suitable SQL pattern or transaction approach.

### Exercise 19 — Distributed Systems

A worker commits a grading result successfully yet fails to send an email. Can memory fences or atomic counters fix this consistency gap? Propose a retry design.

### Exercise 20 — Testing and Guarantees

A multithreaded program passes 100,000 runs without error. Can we conclude it is race-free? Name three ways to increase confidence.

## 44. Suggested Solutions

**Exercise 1.** One core alternating tasks is **concurrency**, not two CPU instructions running in parallel on two cores. Two cores simultaneously executing A and B is **parallelism**, while the system still exhibits concurrency.

**Exercise 2.** When both read 10 before either writes, each writes 11 so final value is **11**, whereas two increments require **12**. A valid serial schedule yields 12; the bug is lacking protection ensuring every schedule is valid.

**Exercise 3.** Atomicity concerns each atomic update being observed untorn; visibility concerns the consumer seeing the published state; ordering guarantees payload writes precede reads after observing publication. An atomic flag alone without proper ordering is insufficient for plain payload.

**Exercise 4.** Load and store are **two separate atomic operations**, allowing another thread to interleave between them. Use **`fetch_add(1)`** or a proper CAS loop.

**Exercise 5.** Appropriate when the counter is merely an independent statistic and not a signal to read other data. Relaxed creates no release/acquire edge for non-atomic payloads.

**Exercise 6.** When an acquire load observes the value published by a matching release, **synchronizes-with** and happens-before are established from payload writes before release to reads after acquire. Payload must have no other unsynchronized conflicting updates and must remain alive.

**Exercise 7.** With `relaxed`, **`r1=0, r2=0` is allowed** under the C++ model in this example. With all operations `seq_cst`, that pair is **forbidden** in this litmus test.

**Exercise 8.** In C++, unsynchronized conflicting accesses to a non-atomic `int` across threads cause a **data race and undefined behavior**, not merely a small set of miscounted results.

**Exercise 9.** The Barrier forces both threads to read `snapshot=0` before either can write. Past the barrier, both compute 1 and write 1, losing one increment.

**Exercise 10.** No. The GIL does not make multi-step workflows atomic; native extensions/I/O alter interleavings; Python runtimes/builds differ. Use locks, queues, or ownership when data needs protection.

**Exercise 11.** Yes. Both coroutines can read `snapshot=0` before `await`, then both write 1. A single event loop does not prevent logic bugs from interleaving across `await`.

**Exercise 12.** Two threads can both observe 99 and increment to 100 and 101. Place **both `enrolled < capacity` check and the increment** inside the same critical section protected by a lock used by all participants.

**Exercise 13.** Spurious wakeups can occur or another consumer can take the work first. Recheck the predicate after waking and re-acquiring the lock; checking outside the lock lets a notify slip between check and wait.

**Exercise 14.** Only one CAS with `expected=99` succeeds from 99→100; the other fails and observes the new value. Still, in-process atomic CAS does not insert DB enrollments, prevent duplicate users, or protect across independent servers.

**Exercise 15.** CAS sees A again despite A→B→A changes, missing structural or lifetime changes. Use version/tag counters, hazard pointers/epoch reclamation, or mutexes.

**Exercise 16.** **Circular-wait deadlock**. Enforce a consistent lock acquisition order (e.g., always `lock_1` then `lock_2`), shrink lock scope, or use safe multi-lock acquisition utilities.

**Exercise 17.** Two distinct variables sharing a cache line force cores to contend over coherence states. Separate/cache-line-align data after profiling, or aggregate thread-local counters.

**Exercise 18.** Mutexes on three processes/servers do not synchronize with one another. Use **DB transactions**, **conditional UPDATEs** checking capacity, unique enrollment constraints, and conflict/retry handling.

**Exercise 19.** No. In-memory atomics/fences do not guarantee email delivery across networks after DB commits. Write events to a **transactional outbox** and have a worker deliver with retries and idempotency.

**Exercise 20.** No. Buggy schedules may simply go unobserved. Increase confidence using **barrier/interleaving tests**, **multi-configuration stress runs**, **ThreadSanitizer in C/C++ where applicable**, and **happens-before/invariant proofs**; three or more can be combined.

## 45. Design and Review Checklist

### Requirements and Model

- [ ] Have you identified which work is concurrent and which is truly parallel?
- [ ] Is any mutable data shared?
- [ ] What business invariants must hold?
- [ ] Which threads/processes/servers can update the same data?
- [ ] Is **strict instantaneous accuracy** needed or approximate statistics?

### Atomicity

- [ ] Are read–check–write sequences fully protected?
- [ ] Have you avoided confusing atomic load + store with atomic RMW?
- [ ] Do multiple variables need updating as a single unit?
- [ ] Is the mutex applied to every access path?
- [ ] If using CAS, are retries, ABA, and lifetimes handled?

### Visibility and Ordering

- [ ] Do you know which threads write and which read?
- [ ] Is there an appropriate synchronization relation between writes and reads?
- [ ] If using release/acquire, does the load receive the matching publication?
- [ ] Is non-atomic data protected from all other conflicting accesses?
- [ ] Have you avoided confusing cache coherence with happens-before?
- [ ] Have you avoided relying on sleep, C++ `volatile`, or the GIL for synchronization?

### Synchronization Tools

- [ ] Are locks scoped tightly enough and released on exceptions?
- [ ] Do multiple locks follow a consistent order to avoid deadlocks?
- [ ] Do conditions check predicates in a `while` loop?
- [ ] Have you considered queues/message passing or immutable snapshots?
- [ ] Did you measure contention and false sharing before weakening memory orders?

### System Layers

- [ ] Do you distinguish in-process locks from database transactions?
- [ ] Are unique constraints and conditional updates used where shared DB data requires invariants?
- [ ] Are request retries, duplicate jobs, versions, and outboxes handled?
- [ ] Do you recognize memory fences do not synchronize across networks?
- [ ] Are job/thread limits and backpressure configured for overload?

### Testing

- [ ] Do you test lost updates and controlled interleaving schedules?
- [ ] Do you verify final invariants, not just "no crash"?
- [ ] Are suitable stress/diagnostic tools used?
- [ ] Do you distinguish behaviors **permitted** by the model from **mandatory** outcomes?
- [ ] Have you documented the specific guarantees of your language, runtime, and DBMS?

## 46. Summary

**Atomicity** answers whether an operation can be observed mid-way; **visibility** answers which updates are guaranteed visible to other threads; **memory ordering** answers which before–after relationships hold across operations. These three properties are related yet cannot substitute for one another.

In multithreaded programs, **lost updates** can arise simply because a read–compute–write sequence gets interleaved. **Mutexes** suit multi-step invariants; **atomic read-modify-writes** suit certain individual states; **release/acquire** safely publishes data under the C++ memory model; and **`seq_cst`** gives stronger ordering without merging multiple variables into a single transaction.

Real systems introduce additional boundaries: **the GIL does not replace synchronization contracts**, coroutines can race across `await`, a mutex on one server does not protect a DB shared by multiple servers, and a DB transaction does not automatically ensure an email sends once after commit. Pick the right tool for **threads, processes, databases, and networks**.

The key question when reading concurrent code is: **"Who is allowed to write this data, what guarantees do readers receive, which operations are atomic, what ordering is mandatory, and which invariants hold across all allowed execution schedules?"** Answering those questions forms the foundation for writing concurrent programs that are accurate and scalable.