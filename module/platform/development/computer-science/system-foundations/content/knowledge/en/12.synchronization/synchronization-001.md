# Critical Sections, Race Conditions, and Shared Data Invariants

In the **Computer Science System Foundations** module, the **Synchronization** section helps learners understand how processes and threads coordinate when sharing resources. This knowledge connects operating system mechanisms to broader issues of performance, reliability, and distributed systems. A multithreaded program can run faster, but when threads concurrently read or modify a state, execution order can distort the result.

To design safe concurrent programs, three questions must be answered: which data is being shared, which operations can contend for that data, and what properties of the data must always be preserved. A **critical section** identifies the operations that need protection; a **race condition** explains why results can depend on execution schedules; and an **invariant** specifies what a valid data state must satisfy.

## Learning Objectives

After this lesson, learners can:

- Identify shared data across threads or processes.
- Explain how interleaved operations produce race conditions and nondeterministic results.
- Distinguish between a race condition and a data race in the context of a programming language.
- Determine critical sections based on operations that must execute as a consistent unit.
- State data invariants and choose a synchronization scope sufficient to protect them.
- Evaluate synchronization solutions based on safety, liveness, and execution overhead.

## 1. Shared Data and Operation Interleaving

Data is considered **shared** when multiple threads or processes can access the same object or the same state. Common examples include request counters, account balances, work queues, connection state tables, or data structures stored in shared memory. Shared resources can also be files, devices, or services to which multiple components send update requests.

If operations only read immutable data, or each thread works on an independent data region, they usually do not need to contend for update rights. Problems arise when one thread reads or modifies a state that another thread can also access. The operating system and processor decide which thread runs at any given moment. Operations from multiple threads can therefore interleave; on multiple cores, they can even execute simultaneously.

One must not assume that a single source-code statement is always an uninterruptible operation. For example, the expression `counter++` is typically implemented in multiple machine-level steps: reading the value, computing the new value, and writing it back. If two threads execute this sequence concurrently, they may read the same old value and overwrite each other's results.

Consider a counter initialized to `0`. Both Thread A and Thread B want to increment the counter by one:

```text
Thread A                Thread B                counter
--------------------------------------------------------
read counter = 0                                0
                        read counter = 0        0
compute new value = 1                           0
                        compute new value = 1   0
write counter = 1                               1
                        write counter = 1       1
```

The program expects a final value of `2`, but the actual result is `1`. One update was lost because both threads relied on the same old value. This is an example of a **lost update**.

This interleaving can still occur with only one CPU core: the operating system pauses one thread and lets another run. With multiple cores, two threads can genuinely run at the same time. Therefore, concurrency bugs do not require two threads to execute at the exact same instant; an uncontrolled ordering of steps is enough to cause a bug.

## 2. Race Conditions and Data Races

A **race condition** occurs when the correctness of a result depends on the timing or relative order of concurrent operations. If one execution schedule produces a different result from another schedule when the program requires a stable outcome, the design has a race condition.

Race conditions can appear in many situations:

- Two threads concurrently increment or decrement a counter.
- One thread checks a condition and then updates data, while another thread modifies the data between the two steps.
- One thread reads multiple related fields while another thread is updating those fields.
- One thread checks the state of a resource before using it, but the state changes before the use operation begins.

In some languages, a **data race** has a narrower technical definition. For example, in C++, a data race occurs when two conflicting actions on the same memory location can happen concurrently in different threads, at least one action is non-atomic, and neither action is ordered before the other by a `happens-before` relation. A data race in C++ leads to *undefined behavior*. A race condition is a broader concept referring to schedule-dependent bugs; a program can have a logic-level race condition even when individual memory accesses are synchronized.

The two concepts are related but not synonymous. When analyzing a bug, both questions must be asked: whether memory accesses are properly synchronized according to the language, and whether the sequence of operations preserves the business meaning of the data.

## 3. What Is a Critical Section?

A **critical section** is a segment of code that accesses or modifies shared data where only one thread at a time is allowed to execute for the same protected resource. The goal is to prevent conflicting operations from interleaving in a way that corrupts shared state.

A critical section typically has three logical parts:

1. **Entering the critical section:** acquiring access rights to the resource, such as locking a mutex.
2. **Executing the operation:** reading, checking, and updating data according to the rules.
3. **Leaving the critical section:** releasing access rights so another thread can proceed.

The following example uses a mutex in C++ to protect a money transfer operation between two accounts:

```cpp
#include <mutex>

struct Account {
    long long balance;
};

std::mutex ledger_mutex;

bool transfer(Account& from, Account& to, long long amount) {
    if (amount <= 0) {
        return false;
    }

    // All checks and updates to the shared ledger are inside the critical section.
    std::lock_guard<std::mutex> lock(ledger_mutex);

    if (from.balance < amount) {
        return false;
    }

    from.balance -= amount;
    to.balance += amount;
    return true;
}
```

`std::lock_guard` acquires the lock when constructed and automatically releases it when the variable goes out of scope, even if the function returns early. This reduces the risk of forgetting to unlock on an error path. The example assumes all read or write operations on ledger balances follow the same `ledger_mutex` locking rule; if another piece of code accesses them directly without acquiring the lock, the protection mechanism is no longer complete.

The crucial part of the example is not just the two subtraction and addition statements. Checking the balance, debiting the source account, and crediting the destination account must be protected as a unified operation. Locking only each individual update statement would allow another thread to observe an intermediate transaction state or make decisions based on data that just changed.

## 4. Shared Data Invariants

An **invariant** is a logical property that must hold true for every valid state of an object or system. Invariants help translate business requirements into concrete conditions for designing and verifying synchronization.

Examples for an account system:

- The balance of each account must not be negative.
- The total amount of money in the ledger must be conserved when transferring money between accounts.
- A valid transfer transaction must subtract from the source account the exact amount added to the destination account.

For a circular queue, an invariant can describe the relationship between the head position, tail position, and current element count. For a linked list structure, an invariant may require every node other than the last to point to a valid next node. For a counter, an invariant may require its value to equal the total completed jobs minus the canceled jobs.

Consider the transfer operation. If the initial total balance is:

\[
T = B_{source} + B_{destination} + B_{other\ accounts}
\]

then after a transfer of amount `x`, the total must still equal `T`:

\[
(B_{source} - x) + (B_{destination} + x) + B_{other\ accounts} = T
\]

During function execution, after the debit statement but before the credit statement, the total balance is temporarily not conserved. This is acceptable if the intermediate state is shielded inside a critical section and all threads observing the ledger follow the same locking mechanism. The invariant must be restored before the operation completes and the state is published to other threads.

From this follows an important principle: **determine the critical section by the invariant that needs protection, not merely by individual write statements**. If an operation requires multiple steps to transition from one valid state to another, those steps generally must reside within the same critical section.

## 5. Requirements for Mutual Exclusion Mechanisms

A critical-section solution is typically evaluated against three fundamental requirements:

### Mutual Exclusion

No two threads may be in the critical section protecting the same resource at the same time. If Thread A is updating the ledger under a mutex, Thread B wanting to perform a conflicting operation must wait until the lock is released.

### Progress

If no thread is in the critical section and there are threads wishing to enter, the selection of the next thread must not be postponed indefinitely by threads not participating in that decision. This requirement prevents the system from stalling even when the resource is free.

### Bounded Waiting

After a thread requests entry into the critical section, there must be a limit on the number of times other threads are allowed to enter before it. This requirement prevents a thread from being starved indefinitely. Not every common mutex guarantees strict fairness ordering; when fairness is a system requirement, the specific guarantees of the chosen synchronization mechanism must be checked.

Mutual exclusion primarily protects **safety**: the system does not enter an invalid state. Progress and bounded waiting relate to **liveness**: threads can continue completing their work. A program might not corrupt data and still be poorly usable if threads wait too long or suffer starvation.

## 6. Choosing Critical Section Scope

The scope of a critical section must be wide enough to protect the entire operation maintaining the invariant, yet locks should not be held longer than necessary. A scope that is too narrow can expose intermediate states or allow two conflicting operations to interleave. A scope that is too broad reduces parallelism because many threads must wait even when processing independent data.

When determining lock scope, trace the data relationships:

1. Identify the fields or objects that together form a logical state.
2. List the read, check, and write operations that can affect that state.
3. Determine when an invariant may be temporarily broken and when it must be restored.
4. Protect the entire required sequence of operations with the same synchronization rule.
5. Ensure reader threads also follow the rule if they need to observe a consistent state.

For example, if a thread concurrently reads two balances to display total assets, the reader thread also needs to acquire `ledger_mutex`. Otherwise, it might read the source balance after debiting and the destination balance before crediting, thereby displaying an inconsistent temporary total.

For independent data, separate locks can be used to increase parallelism. However, if an operation involves multiple objects, the design must protect the invariant across all those objects. Using multiple locks also requires a consistent lock acquisition order to avoid deadlock; this issue must be considered alongside critical section scope.

## 7. Error-Prone Approaches

**Locking only the write statement.** An operation consisting of a check followed by an update can have its data modified by another thread in between. Protect the entire sequence needed so the decision and update rely on the same state.

**Locking only writers and ignoring readers.** An unlocked reader can still read an intermediate state or create a data race. Every access path to protected data must follow the same convention.

**Using atomic variables for a multi-field invariant.** Atomics can guarantee an operation on a single variable is atomic under the language's memory model. They do not automatically turn multiple operations across multiple fields into a unified transaction. When an invariant involves multiple values, a mechanism protecting the entire relationship is needed.

**Relying on timeouts or delays to avoid contention.** Adding `sleep`, delays, or assuming one thread will finish before another creates no synchronization guarantee. Execution schedules vary with system load, core count, and many other factors.

**Holding locks during unrelated work.** Calling external services, waiting on I/O, or performing long computations inside a critical section can block other threads for a long time. Move work that does not need shared-state access outside the locked region whenever doing so preserves the invariant.

## 8. Process for Analyzing a Concurrency Scenario

When encountering a data structure or operation used concurrently by multiple threads, analyze it in the following order:

1. **Find shared state:** identify variables, structures, files, or resources that multiple threads can access.
2. **State the invariant:** describe in words or expressions what must hold true after each complete operation.
3. **Find the related operation sequence:** identify the reads, checks, and writes that jointly participate in maintaining the invariant.
4. **Test operation interleaving:** assume a thread is paused after each step and another thread runs; check whether the state or decision can go wrong.
5. **Set critical section boundaries:** protect the sequence of operations that must execute consistently using a mutex, semaphore, or other suitable mechanism.
6. **Check all access paths:** ensure both related read and write operations follow the synchronization rules.
7. **Evaluate liveness:** review lock hold times, starvation potential, deadlock, and resource contention levels.

Testing with multiple threads and high load can help uncover bugs, but testing does not prove every execution schedule is safe. Reasoning based on invariants and synchronization rules remains the foundation for evaluating correctness.

## Key Takeaways

Race conditions arise when outcomes depend on the execution order of concurrent operations. Critical sections control access to shared state that must be updated consistently. Invariants define which states are considered valid and help determine precisely which operations must be protected together. When these three concepts are clearly established, choosing a synchronization mechanism becomes better grounded, allowing a balance between correctness and performance.
