# Concurrency and Preemptibility in Kernel Execution

## Why Must the Kernel Care About Concurrency?

The operating system kernel coordinates the CPU, memory, devices, and processes. Many events can occur while a piece of kernel code is running: another CPU may access the same data; a device may raise an interrupt; the scheduler may switch the CPU to another thread; or a kernel thread may be woken by an asynchronous event. The kernel must therefore be designed to handle multiple execution flows that can interleave or run concurrently across multiple CPUs.

**Concurrency** is the ability of multiple activities to make progress over an overlapping time period. They may take turns on a single CPU or run truly in parallel on multiple CPUs. **Parallelism** is multiple activities executing simultaneously on separate processing units. A uniprocessor system still exhibits concurrency due to interrupts and context switches; a multiprocessor system exhibits both concurrency and parallelism.

Concurrency lets the kernel respond to devices, serve multiple processes, and utilize multiple cores. It also introduces hard problems: data can be updated concurrently, code can be re-entered before a prior invocation finishes, and an operation that looks atomic in source code can be split by an interrupt or preemption.

This lesson focuses on how the kernel organizes execution contexts, when code can be interrupted or preempted, how shared data is protected, and how to diagnose race conditions, deadlocks, and interrupt latency. Concrete examples use Linux terminology and APIs; implementation details may vary across CPU architectures, kernel versions, and preemption configurations.

## 1. Concurrency, Parallelism, and Execution Contexts

### Interleaving on One CPU vs. Running in Parallel on Multiple CPUs

On a single CPU, the scheduler can pause thread A to run thread B. An interrupt can also pause a running thread to service a device event. Even though activities do not run at the exact same physical instant, they interleave, so shared state must be protected just as in multi-CPU systems.

On a multi-CPU system, CPU 0 and CPU 1 can run kernel code simultaneously. Both can access a shared data structure in RAM. Having separate per-CPU registers and stacks does not automatically protect shared data.

~~~mermaid
sequenceDiagram
    participant C0 as CPU 0
    participant C1 as CPU 1
    participant M as Shared kernel data
    C0->>M: Read counter = 10
    C1->>M: Read counter = 10
    C0->>C0: Compute 10 + 1
    C1->>C1: Compute 10 + 1
    C0->>M: Write counter = 11
    C1->>M: Write counter = 11
    Note over C0,M: Two increments yet final value is only 11
~~~

This example shows two increments losing an update when reading, computing, and writing are unsynchronized. This is a lost update, a form of race condition.

### Common Kernel Execution Contexts

A piece of kernel code can execute in several different contexts. Context determines whether the code may sleep, wait on resources, or call particular APIs.

| Context | How it begins | Can the scheduler switch to another thread? | Can it sleep? |
|---|---|---|---|
| Process context | System call, kernel thread, workqueue | Yes, if execution point and config allow | Possibly, if not holding a spinlock or inside a non-sleepable region |
| Hard IRQ context | CPU receives hardware interrupt | Cannot block like process context | No |
| Softirq context | Kernel runs softirq deferred work | Cannot block like process context | No |
| Threaded IRQ | Handler runs in a kernel thread | Yes | Yes, subject to thread and held-lock rules |
| NMI context | Non-maskable interrupt on supporting architectures | Strictly restricted | No |

The table above outlines general principles. Exact details depend on kernel configuration, architecture, and handler type. The key takeaway is never to assume every kernel function runs in process context.

**Process context** has an associated process or kernel thread as its current context. Code can reference `current` for the running task and may wait on I/O, mutexes, or events when in a sleepable state.

**Hard interrupt context** is triggered when the CPU receives an interrupt. The handler must execute quickly, acknowledge or record the device event, retrieve minimal data, and schedule deferrable work. It must not wait on a mutex, wait for synchronous I/O, or invoke sleepable functions.

An NMI can interrupt regions where maskable IRQs are disabled; hence local IRQ disabling does not protect data against NMIs. Code running in NMI context must use primitives and data structures designed specifically for NMI safety, avoiding locks that might be held by the interrupted thread.

**Softirq context** is a deferred kernel processing context, commonly used for high-throughput work such as networking. It remains a non-sleepable context. When blocking operations are required, the kernel moves that work to a workqueue or threaded handler.

**Threaded IRQs** allow heavier processing to run in a kernel thread managed by the scheduler. This reduces time spent in hard IRQ context, though it does not eliminate the need for synchronization or allow sleeping arbitrarily in every callback.

### Interrupts, Exceptions, System Calls, and Preemption

These events can all divert control flow, yet their origins and semantics differ:

- **Interrupt:** typically an asynchronous event from a device or interrupt controller; it can arrive between CPU instructions.
- **Exception:** a synchronous event generated by the executing instruction, such as a page fault, divide error, or breakpoint.
- **System call:** a process intentionally requests a kernel service through a CPU-provided privilege-transition mechanism.
- **Preemption:** the kernel pauses a runnable task so the scheduler can select another task, typically to respect priority or share CPU time.

A system call is not synonymous with a device interrupt. A page fault is likewise distinct from a network card IRQ. Distinguishing event sources guides both synchronization rules and diagnostics.

## 2. How Interrupts Enter the Kernel and Deferred Work

### General Path of a Hardware Interrupt

When a device needs CPU attention, it asserts an interrupt signal or sends a message via an interrupt controller. The CPU completes or stops at an appropriate instruction boundary, saves necessary state, and jumps to the corresponding interrupt vector/entry. The kernel identifies the handler, services the event, and resumes the prior flow or switches to other work per architectural rules.

General sequence:

1. Device raises an interrupt or updates status in registers/buffers.
2. Interrupt controller routes the interrupt to a target CPU per configuration.
3. CPU jumps to kernel entry code and saves necessary state.
4. Kernel runs the hard IRQ handler to acknowledge the source and perform urgent work.
5. Remaining work is scheduled onto softirq, threaded IRQ, or workqueue.
6. Kernel finishes the interrupt and resumes the interrupted flow or schedules another task.

Details of acknowledgment, masking/unmasking, and register access order depend on the device, bus, and interrupt controller. Drivers must follow hardware manuals and kernel APIs rather than assuming one universal order across all hardware.

~~~mermaid
flowchart TD
    A[Device raises IRQ] --> B[Interrupt controller routes]
    B --> C[CPU enters interrupt entry]
    C --> D[Hard IRQ handler]
    D --> E{Heavy or sleepable work remaining?}
    E -->|No| F[Complete IRQ]
    E -->|Yes| G[Mark and schedule deferred work]
    G --> H[Softirq, threaded IRQ, or workqueue]
    H --> I[Finish processing]
    I --> F
    F --> J[Restore or schedule task]
~~~

### Top Half and Bottom Half

In traditional terminology, the **top half** is the work executing immediately in the hard interrupt handler. It must be brief, acknowledge the event, and do what cannot be deferred. The **bottom half** is the deferred work postponed to keep CPU time in interrupt context short.

Linux offers several deferred work mechanisms, each with its own context and constraints:

| Mechanism | Context | Can sleep? | When to use |
|---|---|---|---|
| Hard IRQ handler | Hard interrupt | No | Acknowledge device, read status, record event, schedule remaining work |
| Softirq | Deferred interrupt context | No | High-throughput work, e.g., parts of network processing |
| Tasklet | Historical deferred mechanism built on softirq | No | Legacy mechanism; avoid by default in new drivers if workqueues/threaded IRQs fit better |
| Workqueue | Kernel worker thread | Yes | Work that can block, need mutexes, or perform slow operations |
| Threaded IRQ | Kernel thread bound to IRQ | Yes inside thread handler | Devices that can run most handling inside a thread |

In modern drivers, choosing a mechanism requires considering latency requirements, sleepability, concurrency, and APIs supported by the target kernel version. Tasklets remain in many existing systems but are considered legacy in new designs; workqueues or threaded IRQs are usually preferable when a sleepable context is needed.

### What Should a Hard IRQ Handler Do?

The handler typically performs the minimum work needed:

- Check whether the interrupt belongs to this driver's device, especially for shared IRQs.
- Read interrupt status or cause following the device's protocol.
- Acknowledge or mask the interrupt source if required by the hardware protocol.
- Extract minimal data/descriptors or safely update state.
- Mark deferred work and schedule the appropriate deferred mechanism.
- Return a status telling the kernel whether the interrupt was handled.

A handler running in hard IRQ context must not call sleepable functions, wait on mutexes, wait for synchronous I/O, or run unnecessary lengthy loops. If waiting on devices, performing blocking allocations, or heavy work is required, design a deferred path.

### Edge-Triggered and Level-Triggered Interrupts

With **edge-triggered interrupts**, a device signals an event via a signal edge. If the handler or hardware misses an edge, the event may not repeat automatically; the driver must handle pending status and acknowledgment properly.

With **level-triggered interrupts**, the signal stays active until the cause is serviced or masked/acknowledged. If the handler exits while the source remains active, the interrupt can fire continuously, causing an interrupt storm.

This is a hardware-interface distinction. Drivers must read hardware specifications, configure the correct trigger type, and clear the cause before re-enabling interrupts. Do not copy operation ordering blindly from another driver without checking hardware characteristics.

## 3. Kernel Preemption and Interruptibility

### What Is Preemption?

Preemption lets the kernel pause a running task so the scheduler can run another task. In a preemptible kernel, kernel code running in process context can be paused at permitted points and resumed later. This improves responsiveness while increasing the scenarios where shared data needs protection.

Kernel configurations offer varying preemption levels: kernels may be minimally preemptible, preemptible across more regions, or use a real-time model with deeper changes to locking and interrupt handling. Therefore, never rely on the assumption that "kernel code always runs to function completion without interruption."

**Preemption differs from interrupts.** Preemption is a task-scheduling decision; a hardware interrupt is an asynchronous hardware event. An interrupt can arrive while a task runs and may lead the scheduler to pick another task afterward, yet not every interrupt triggers a context switch.

### Disable/Enable Operations Have Different Scopes

The kernel provides mechanisms to prevent certain interruptions over short regions. They are not interchangeable:

| Mechanism | What does it prevent? | What does it NOT protect against? |
|---|---|---|
| Disable preemption | Prevents the scheduler from preempting the current task in that region | Does not block other CPUs from accessing data; does not automatically block hard IRQs |
| Disable local IRQ | Blocks/defers maskable interrupts on the current CPU | Does not stop other CPUs; does not serialize shared data across SMP |
| Disable bottom half | Blocks or defers softirqs on the current CPU per API | Does not lock other CPUs and does not replace locks |
| Spinlock | Serializes contenders using the lock, including across CPUs | Does not automatically block interrupts unless using an IRQ-safe variant |

Exact API names and nesting rules vary by architecture and kernel. In principle, disabling IRQs only affects the local CPU running that instruction. If CPU 0 disables IRQs and updates a global variable, CPU 1 can still access that variable concurrently.

### Preempt Count and Non-Sleepable Regions

The kernel tracks states such as preemption disable, interrupt disable, and softirq context internally (typically reflected via a preempt count or equivalent state). Calling a blocking function inside a non-sleepable region can trigger "sleeping while atomic" errors, deadlocks, or kernel warnings.

Do not use preemption/IRQ disabling as a blanket way to "make code safe." Keep such regions short, purposeful, and properly paired. To protect data shared across multiple CPUs, use appropriate synchronization primitives; to wait on a condition, use wait queues or completions in process context.

### PREEMPT_RT and Threaded Interrupts

Kernels configured with PREEMPT_RT move many interrupt handlers into threads and alter the semantics of certain locking primitives to reduce latency. Normal spinlocks can become sleepable locks under the RT model, while `raw_spinlock` retains non-sleepable semantics for the lowest-level critical sections.

Consequently, drivers must follow API contracts rather than guessing from function names alone. If code must support both standard kernels and PREEMPT_RT, consult the locking documentation for the target kernel version and test under matching configurations.

## 4. Race Conditions, Critical Sections, and Atomicity

### Race Conditions Arise When Outcomes Depend on Interleaving

A race condition occurs when two or more execution flows access shared state, at least one writes, and the outcome depends on execution order or timing. Not all concurrent accesses are bugs: reading immutable data is safe. Risk arises when operations are not coordinated under a clear synchronization contract.

Counter example:

~~~c
/* Pseudocode: unsafe if multiple CPUs call concurrently */
counter = counter + 1;
~~~

A language-level increment typically involves reading, computing, and writing. If two CPUs both read 10 and both write 11, one increment is lost. Similarly, check-then-act patterns can fail:

~~~c
if (queue_is_empty(q)) {
    /* Another CPU may enqueue an item right after this check. */
    wait_for_item(q);
}
~~~

Without a lock or proper wait-queue protocol, a thread can miss the event between checking and sleeping. This is a lost wakeup.

### Critical Section

A **critical section** is a region of code accessing shared data that must be protected so key operations cannot interleave in ways that break invariants.

A good critical section should:

- Protect the actual data invariant, not just an isolated statement.
- Keep scope narrow and hold times brief.
- Never perform slow I/O, blocking allocations, or arbitrary external callbacks while holding a spinlock.
- Follow a consistent lock ordering.
- Release locks cleanly along all exit paths, including errors and early returns.

Locks are not always required. Immutable post-publish data, per-CPU data, or properly designed atomic/RCU algorithms can reduce contention. However, those approaches require proving lifetime, memory ordering, and invariants.

### Atomic Operations

An atomic operation guarantees that an operation on an object is observed as an indivisible unit without tearing under concurrent updates per API semantics. For instance, atomic increment solves lost updates on a standalone counter.

~~~c
/* Conceptual example; actual API depends on kernel/language */
atomic_inc(&event_count);
value = atomic_read(&event_count);
~~~

Atomic operations do not automatically make a multi-step sequence atomic. If two fields must stay mutually consistent, updating each atomically can still expose an invalid intermediate state. In that case, use a lock, a properly designed compare-and-exchange loop, or another synchronization protocol.

Atomicity also does not imply full memory ordering. An operation may be indivisible yet still require ordering rules specifying when other reads/writes become visible across CPUs.

### Why `volatile` Does Not Replace Atomics or Locks

In C, `volatile` primarily restricts certain compiler optimizations on volatile accesses per language rules. It does not provide mutual exclusion, make increments atomic, establish happens-before relationships across CPUs, or protect multi-field invariants.

For data shared between threads in C, use language atomics or appropriate synchronization primitives. In the kernel, use kernel locking/atomic APIs and memory-access conventions; never sprinkle `volatile` hoping to fix a race condition.

## 5. Synchronization Primitives in the Kernel

No single primitive fits every context. Selection depends on which contexts access the data—process context, hard IRQ, softirq, or multiple CPUs—whether code may sleep, the reader/writer ratio, and whether data values or object lifetimes need protection.

| Primitive | Characteristics | Typical context | Notes |
|---|---|---|---|
| Spinlock | Contender spins waiting for the lock | Multi-CPU, short non-sleepable regions | Never hold long; never sleep while holding |
| Mutex | Contender waits by sleeping | Process context | Do not use in hard IRQ/softirq |
| Read-write semaphore | Multiple readers or one writer | Process context | Writers may wait on readers; consider starvation |
| Atomic operation | Atomic update on supported objects | Simple counters/flags/states | Does not protect multi-variable invariants |
| Completion | One side signals an event, another waits | Process context waiting for results | Handlers can complete; waiters sleep |
| Wait queue | Wait until a condition becomes true | Process context and event-driven kernel code | Condition must be checked in a loop per API |
| Seqcount/seqlock | Readers take a snapshot and retry if writer updated | Read-mostly, short writes | Readers may retry; writers must be serialized |
| RCU | Readers read inside read-side critical section; writers publish and defer reclaim | Read-mostly data | Must manage lifetimes and grace periods |
| Per-CPU data | Each CPU holds its own copy | Per-CPU counters/stats or state | Handle aggregation and cross-CPU reads properly |

### Spinlock

Spinlocks guard short code regions where sleeping is disallowed. If another CPU holds the lock, the current CPU spins until it is released. Therefore, never hold a spinlock while waiting for devices, calling sleepable APIs, copying large buffers, or executing unbounded work.

~~~c
struct shared_state {
    spinlock_t lock;
    unsigned long total;
};

static struct shared_state state;

static void init_shared_state(void)
{
    /* Call before multiple CPUs/contexts access it. */
    spin_lock_init(&state.lock);
}

static void increment_total(void)
{
    unsigned long flags;

    /* Process context */
    spin_lock_irqsave(&state.lock, flags);
    state.total++;
    spin_unlock_irqrestore(&state.lock, flags);
}
~~~

This snippet shows process context protecting shared state against an interrupt handler using the irqsave variant. In real drivers, locks and data must follow proper device lifetimes; do not treat a brief snippet as replacing full error handling or memory lifetime management.

### Why Does `spin_lock_irqsave` Exist?

Suppose process context on CPU 0 holds a spinlock. If a hard IRQ arrives on the same CPU 0 and its handler tries to acquire that exact lock, the handler spins waiting. Yet process context cannot resume until the interrupt handler finishes. Both wait forever: deadlock.

`spin_lock_irqsave` saves prior interrupt state and disables local IRQs while acquiring and holding the lock. This prevents a handler on the same CPU from entering the critical section. Upon unlocking, `spin_unlock_irqrestore` restores the saved IRQ state.

If the handler can also acquire the lock on another CPU, the spinlock itself is still required to serialize across CPUs. Disabling local IRQs alone is insufficient on multi-CPU systems.

### Choosing Lock Variants by Execution Context

| Concurrent accessors | Common Linux protection pattern | Why |
|---|---|---|
| Process context vs. process context | `spin_lock` or `mutex` depending on sleepability | Spinlock for short non-sleepable regions; mutex when blocking is allowed |
| Process context vs. softirq on same CPU | `spin_lock_bh` in process context, matching lock in softirq | Prevents local softirq preemption while holding lock; spinlock protects across CPUs |
| Process context vs. hard IRQ | `spin_lock_irqsave` in process context; `spin_lock` in handler | Prevents local IRQ deadlock and serializes across CPUs |
| Hard IRQ vs. hard IRQ across CPUs | Spinlock with matching IRQ rules on all sides | Protects shared data across CPUs |
| Process context only, sleepable | `mutex` or `rwsem` | Waiters can sleep instead of busy-waiting |

These patterns are common guidelines, not mechanical formulas. When multiple contexts access data, inspect all call paths, nested interrupts, lock ordering, PREEMPT_RT, and driver API contracts. Never blindly call `spin_lock_irqsave` inside a handler assuming it solves everything; know the IRQ state and where locks are already held.

`spin_lock_bh` only disables bottom-half processing on the local CPU for that region; it does not block hard IRQs. If the same data is also accessed from hard IRQs, use a locking design that covers hard IRQs, typically irqsave in process context.

### Mutex and Read-Write Semaphore

A mutex suits critical sections that may take longer or need to wait on resources. When held, other tasks can sleep instead of spinning. Mutexes usually enforce ownership: the task locking a mutex must unlock it; never use mutexes in hard IRQ or softirq context.

A read-write semaphore fits data in process context with many readers and rare writers. Multiple readers can hold read locks concurrently, whereas writers require exclusive access. Management overhead and potential writer starvation mean it is not always faster than a plain mutex.

### Completion and Wait Queue

A completion represents a single event waiting to be signaled. A task in process context waits on completion; an interrupt handler or worker signals completion per the API. When waiting repeatedly for data or changing conditions, a wait queue lets tasks sleep until a condition holds.

A vital principle is that **the condition is the source of truth**. Tasks must test the condition in the loop pattern required by the wait queue API, rather than merely waiting for a raw wakeup signal and assuming data is still present. This avoids lost wakeups and handles events that happen before the task begins waiting.

### Seqcount and Seqlock

Seqcount lets readers read a snapshot that a writer may update concurrently. Readers sample a sequence counter before and after reading; if a writer started or completed an update in between, the reader retries. Writers must be serialized using an appropriate mechanism.

Seqlock combines a sequence counter with a writer lock per kernel implementation. Readers never block writers, though they may retry repeatedly under frequent writes. This suits small data structures with heavy reads and brief writes where snapshot retries are acceptable; it does not itself protect the lifetime of pointers dereferenced by readers.

### RCU

Read-Copy-Update (RCU) is a synchronization mechanism tailored for read-mostly workloads. Writers build a new version, publish a pointer to it using RCU APIs, and wait for a grace period before freeing the old version. Readers inside an RCU read-side critical section can read without acquiring a traditional spinlock.

RCU does not mean "synchronization-free." Writers must still serialize concurrent updates if multiple writers exist; readers must obey RCU rules; old objects can only be reclaimed after a grace period. If a reader needs to retain a reference beyond the read-side section, additional lifetime mechanisms are required.

### Per-CPU Data

Per-CPU data minimizes contention by giving each CPU its own copy to update. For example, packet counters can be incremented on the CPU processing the packet and summed periodically. This eliminates cache-line bouncing, though reading totals must handle concurrent updates, task migration, and interrupt contexts properly.

Per-CPU data is not automatically safe if the same CPU can be re-entered by an interrupt or softirq updating the same slot. Account for preemption/IRQs and use per-CPU APIs appropriate to the accessing contexts.

## 6. Memory Ordering and Cross-CPU Data Visibility

CPUs and compilers can reorder certain reads and writes as long as single-threaded semantics remain intact. Across multiple CPUs, however, observed order may differ from a programmer's intuition. One CPU may write data and set a ready flag, while another CPU sees the flag before observing the newly written data if proper synchronization is missing.

### Example: Publishing Data and a Ready Flag

~~~c
/* Pseudocode illustrating an ordering issue */
payload = 42;
ready = 1;

/* Another CPU */
if (ready == 1)
    use(payload);
~~~

Without memory ordering rules, the compiler or CPU can cause another CPU to observe ordering different from source order. The reading CPU might observe `ready` before observing the updated `payload`. This is not simply a lost update; it is a visibility and ordering issue.

### Acquire and Release

A common publish/consume pattern uses release/acquire semantics:

- The writer writes the payload, then publishes state using a release operation.
- The reader observes state using an acquire operation; if the acquire reads the value published by the matching release, operations prior to the release become visible per the synchronization relation.

In the kernel, lock/unlock, atomic APIs, and synchronization primitives carry their own memory ordering rules. Using proper primitives is generally easier to verify than placing standalone barriers manually.

~~~c
/* Pseudocode illustrating acquire/release */
WRITE_ONCE(payload, 42);
smp_store_release(&ready, 1);

/* Another CPU */
if (smp_load_acquire(&ready))
    value = READ_ONCE(payload);
~~~

This snippet illustrates publication order only. Use APIs and types matching the target kernel; `READ_ONCE`/`WRITE_ONCE` constrain certain compiler optimizations and accesses, yet do not replace acquire/release, locks, or lifetime rules.

### Memory Barriers

Memory barriers restrict memory-operation reordering along specific constraints. The kernel provides compiler/CPU barriers and specialized device barriers. Never sprinkle barriers arbitrarily: a barrier must belong to a specific producer-consumer protocol, or it creates a false sense of security.

| Mechanism | Primary purpose | Limitations |
|---|---|---|
| Lock/unlock | Mutual exclusion and ordering per lock contract | Only protects parties following the same lock |
| Atomic acquire/release | Publish state and order associated data | Must pair producer and consumer correctly |
| READ_ONCE/WRITE_ONCE | Control compiler memory accesses for a variable | Does not provide mutual exclusion or full ordering |
| CPU memory barrier | Constrain hardware memory access ordering | Must choose the right barrier type and protocol |
| DMA barrier/API | Synchronize ordering between CPU and DMA devices per platform | Does not replace DMA mapping/cache maintenance APIs |

### CPUs and DMA Devices

Devices can read/write RAM via DMA independently of the CPU. Drivers must use DMA APIs to map/unmap buffers, manage cache coherency, and respect descriptor/data ordering per hardware manuals. On some architectures, CPUs and devices do not automatically observe cache updates identically; a spinlock between two CPUs alone does not enforce device coherency.

A descriptor ring typically follows a protocol: the driver populates data, publishes the descriptor/ownership bit with the right barrier, and notifies the device; upon completion, the driver reads status in the required order before consuming data. Kernel DMA and barrier APIs express this contract. Never substitute `volatile` or assume x86 behavior applies across all architectures.

## 7. Deadlocks, Lock Ordering, and Priority Inversion

### What Is a Deadlock?

A deadlock occurs when a group of tasks cannot proceed because each waits for a resource held by another task in the group. A classic model lists four conditions that can hold together:

1. **Mutual exclusion:** a resource can only be held by one party at a time.
2. **Hold and wait:** a task holds one resource while waiting for another.
3. **No preemption:** resources cannot be safely taken away forcibly.
4. **Circular wait:** a cycle exists where A holds lock 1 and waits for lock 2, while B holds lock 2 and waits for lock 1.

In the kernel, deadlocks can involve mutexes, spinlocks, completions, wait queues, IRQ handlers, and callbacks. It does not always require two threads: a single task can hold a lock, get interrupted on the same CPU, and have the handler try to acquire that exact lock.

### Example: Inverted Lock Ordering

~~~c
/* CPU 0 */
mutex_lock(&lock_a);
mutex_lock(&lock_b);

/* CPU 1 */
mutex_lock(&lock_b);
mutex_lock(&lock_a);
~~~

If CPU 0 acquires `lock_a` and CPU 1 acquires `lock_b`, both can wait forever. A simple rule to avoid circular wait is defining a global lock order: every code path must acquire `lock_a` before `lock_b`.

This rule must hold across all paths, including error paths, callbacks, and handlers. When multiple locks are needed, document the order in the design and never invert it ad hoc in a helper function.

### Guidelines to Reduce Deadlocks

- Never sleep while holding a spinlock or inside hard IRQ/softirq context.
- Avoid invoking external module functions or untrusted callbacks while holding a lock.
- Keep critical sections brief and limited to protected work.
- Define lock ordering and follow it consistently.
- Never wait on a completion or wait queue while holding a lock that the waker must acquire.
- Account for interrupt/reentrancy paths when process context shares locks with handlers.
- Handle every error path so locks are always released properly.

### Priority Inversion

Priority inversion occurs when a high-priority task must wait for a lock held by a low-priority task. If medium-priority tasks keep occupying the CPU, the low-priority task may fail to run soon enough to release the lock; the high-priority task is thus indirectly delayed by medium-priority tasks.

Some mutex mechanisms support priority inheritance: when a high-priority task waits on a lock, the owner's priority can be temporarily boosted so it runs and releases the lock. Linux provides RT-mutexes for cases needing priority inheritance. This mitigates one form of inversion, though it does not fix overly long critical sections, deadlocks, or poor lock design.

### Lockdep and Lock-Bug Detection

Linux lockdep tracks dependency graphs across lock classes and can warn about potential order inversions, recursive locking, or deadlock patterns. Lockdep does not prove a program is completely deadlock-free: it only checks paths and lock relationships observed at runtime.

When investigating a lockdep warning, read the full stack trace and lock acquisition chain; identify lock classes, acquisition orders, IRQ contexts, and nested paths. Never silence warnings just to clean up logs.

## 8. Practical Example: Sharing State Between Process Context and an Interrupt Handler

Suppose a driver maintains a counter of events received from a device. The hard IRQ handler increments the counter; an ioctl or sysfs operation in process context reads it for display. Both sides access the variable, requiring a clear synchronization contract.

### Shared Lock Pattern

~~~c
struct device_state {
    spinlock_t lock;
    struct mutex io_lock;
    unsigned long event_count;
};

static void device_state_init(struct device_state *state)
{
    /* Call after state is allocated and before registering the handler. */
    spin_lock_init(&state->lock);
    mutex_init(&state->io_lock);
}

static irqreturn_t device_irq(int irq, void *data)
{
    struct device_state *state = data;

    spin_lock(&state->lock);
    state->event_count++;
    spin_unlock(&state->lock);

    return IRQ_HANDLED;
}

static unsigned long read_event_count(struct device_state *state)
{
    unsigned long flags;
    unsigned long value;

    spin_lock_irqsave(&state->lock, flags);
    value = state->event_count;
    spin_unlock_irqrestore(&state->lock, flags);

    return value;
}
~~~

In this example:

- The IRQ handler uses `spin_lock` because it runs in hard IRQ context and keeps the critical section short.
- Process context uses `spin_lock_irqsave` to prevent a hard IRQ on the same CPU from preempting while process context holds the lock.
- The spinlock serializes updates and reads across multiple CPUs.
- `flags` preserves prior IRQ state so `spin_unlock_irqrestore` restores it accurately.

This illustrates the synchronization pattern. Real drivers must initialize locks within device lifecycles, confirm handlers actually use the same lock, handle shared IRQs properly, and protect `device_state` lifetime until the IRQ is synchronously freed. Never dereference `state` after freeing the resource.

### Moving Sleepable Work to a Threaded IRQ

If after receiving an IRQ, a driver needs to access a slow bus or call sleepable APIs, that work must not run in the hard IRQ handler. Register a threaded IRQ so a primary handler checks the event and wakes a thread handler.

~~~c
static irqreturn_t device_irq_top(int irq, void *data)
{
    struct device_state *state = data;

    if (!device_has_pending_event(state))
        return IRQ_NONE;

    acknowledge_or_mask_device_irq(state);
    return IRQ_WAKE_THREAD;
}

static irqreturn_t device_irq_thread(int irq, void *data)
{
    struct device_state *state = data;

    mutex_lock(&state->io_lock);
    read_device_data_and_process(state);
    mutex_unlock(&state->io_lock);

    return IRQ_HANDLED;
}

/* Illustrative registration:
 * request_threaded_irq(irq, device_irq_top, device_irq_thread,
 *                      IRQF_ONESHOT, "example", state);
 */
~~~

The primary handler must satisfy hardware requirements and acknowledge interrupts properly. `IRQF_ONESHOT` keeps the IRQ source masked while the thread handler executes per IRQ subsystem semantics; flag selection and acknowledgment depend on hardware. The thread handler runs in process context and may use a mutex when other constraints permit.

### Producer-Consumer and Wait Queues

A driver might have an IRQ producer pushing data into a ring buffer while a process-context consumer reads data. The producer updates state and wakes waiters; the consumer sleeps when the buffer is empty. Use a lock to guard buffer indices and a wait queue to wait on the condition.

~~~c
/* Abbreviated pseudocode, not a complete driver */
spin_lock_irqsave(&state->lock, flags);
ring_push(&state->ring, event);
spin_unlock_irqrestore(&state->lock, flags);

wake_up_interruptible(&state->readers);

/* Process context */
ret = wait_event_interruptible(state->readers,
                               ring_has_data_or_stopping(state));
if (ret)
    return ret;

spin_lock_irqsave(&state->lock, flags);
if (!ring_empty(&state->ring))
    event = ring_pop(&state->ring);
spin_unlock_irqrestore(&state->lock, flags);
~~~

In this example, `ring_has_data_or_stopping` is a helper checking the condition in a race-safe manner, such as acquiring the same lock to read indices or using a properly proven lockless snapshot. It must not read mutating fields arbitrarily. The example emphasizes protecting both the condition and shared data with the lock. Real drivers must handle full buffers, multiple producers/consumers, stop signals, `copy_to_user` faulting/sleeping, wakeup ordering, and re-checking conditions upon waking. Never hold a spinlock during `copy_to_user` or any sleepable operation.

## 9. Interrupt Latency, Throughput, and Scalability

### Why Must Handlers Stay Short?

CPU time spent in hard IRQ context delays other work on that CPU. Long handlers raise latency for tasks, other interrupts, and real-time paths. If a device generates interrupts faster than they can be serviced, interrupts can pile up or trigger an interrupt storm.

Common sources of increased latency:

- Handlers doing too much work or polling in long loops.
- Interrupts masked/disabled for too long.
- Critical sections or spinlocks held too long.
- Multiple CPUs contending on the same cache line or lock.
- IRQ affinity pinning interrupts onto an already overloaded CPU.
- Growing softirq backlogs or worker queues.
- Devices raising too many small interrupts instead of batching.
- Scheduler and priority settings mismatched to the workload.

### Affinity, Batching, and NAPI

IRQ affinity routes an interrupt to a chosen CPU or CPU set. Distributing IRQs can improve locality and relieve a single overloaded CPU, though poor placement can leave some CPUs idle while saturating the IRQ-handling CPU.

Batching groups multiple events or packets into one processing pass to cut per-event overhead. This usually boosts throughput while potentially adding latency waiting to accumulate a batch.

In Linux networking, NAPI combines interrupts with polling: the device signals pending work, the driver schedules a poll, and then processes a batch of packets within a budget. Once the backlog drains, interrupts can be re-enabled. This curbs interrupt-per-packet overhead under high load while still requiring careful tuning of budgets, queues, and latency.

### Lock Contention and Cache-Line Bouncing

On SMP systems, a shared lock or global variable updated by multiple CPUs causes cache lines to bounce between cores. This cost degrades throughput even when critical sections are brief. Approaches to reduce contention include:

- Using per-CPU counters aggregated in batches.
- Sharding locks by shard or queue where invariants allow.
- Shrinking work done inside critical sections.
- Using RCU or seqcount for suitable read-mostly workloads.
- Avoiding false sharing between independent variables sharing a cache line when profiling points to it.

Do not pick lock-free designs merely because the name sounds fast. Lock-free algorithms require handling ABA, memory reclamation, memory ordering, and starvation; a straightforward mutex or spinlock is often easier to prove correct and plenty fast.

### Balancing Latency and Throughput

Kernel tuning is typically a balance:

| Choice | What it can improve | Cost / trade-off |
|---|---|---|
| Deferred work | Cuts hard IRQ time | Raises latency until processing finishes |
| Batching | Boosts throughput, cuts overhead | Can increase batch wait latency |
| Finer-grained locks | Cuts unrelated contention | Increases complexity and deadlock risk |
| Per-CPU state | Eliminates cache-line sharing | Needs aggregation and synchronized reads |
| IRQ affinity | Improves locality, spreads load | Misconfiguration can create CPU hotspots |
| Shorter critical sections | Reduces lock wait times | May require splitting updates with clear invariants |

Never optimize based on a single metric. Measure percentile latencies (p50/p95/p99), throughput, CPU utilization, lock contention, IRQ rates, and backlogs under representative load.

## 10. Observing and Diagnosing on Linux

These tools help pinpoint signs of interrupt load, softirqs, preemption delays, lock contention, and races. Exact options or tracers can vary by kernel version, permissions, and build configuration.

### Checking Interrupts and Softirqs

~~~bash
cat /proc/interrupts
cat /proc/softirqs
watch -n 1 cat /proc/interrupts
~~~

`/proc/interrupts` shows interrupt counts per CPU and handler name; `/proc/softirqs` shows invocation counts per softirq type per CPU. Rapidly climbing counts can hint at an IRQ storm, uneven affinity, or load concentrated on one CPU. Cross-reference with actual traffic and device type before concluding.

### Inspecting Threads and CPUs

~~~bash
ps -eLo pid,tid,cls,rtprio,pri,psr,stat,comm
top -H
mpstat -P ALL 1
~~~

These commands display threads, scheduling classes, active CPUs, and per-CPU load. A high-priority thread blocked on a lock may show zero CPU usage yet still introduce latency for dependent work.

### Tracers and Specialized Tools

- **ftrace/tracefs:** records scheduler events, IRQ entry/exit, softirqs, and function tracing when enabled in the kernel.
- **irqsoff/preemptoff tracers:** detect prolonged interrupt-disabled or non-preemptible regions; availability depends on kernel config.
- **lockstat:** analyzes lock contention and wait times if compiled into the kernel.
- **lockdep:** detects dangerous lock ordering relationships and potential deadlocks.
- **KCSAN:** detects certain data races using sampling instrumentation; does not guarantee catching every race.
- **perf:** measures CPU cycles, cache misses, scheduling events, and hardware counters.
- **ftrace function_graph:** inspects call durations and call trees within a configured scope.

Instrumentation tools carry overhead. Enabling broad tracing on heavily loaded systems can alter timing and generate massive trace volumes. Start narrow, capture timestamps, and reproduce in test environments whenever possible.

### Process for Investigating a Race or Latency Issue

1. Identify the shared data and every context that can read/write it: process, hard IRQ, softirq, threaded IRQ, workqueue, and other CPUs.
2. Document the invariants to uphold, not just variable names—for example, ring buffer head/tail consistency.
3. Map call paths and lock acquisition orders, including callbacks and error paths.
4. Check which regions can sleep, which disable IRQs/preemption, and which locks are held.
5. Use lockdep/KCSAN/tracing appropriately to gather evidence.
6. Reproduce under load across multiple CPUs; vary one factor at a time.
7. After fixing, verify both correctness and latency/throughput to ensure no new bottleneck was introduced.

### Symptom and Investigation Guide

| Symptom | Possible cause | Evidence to look for |
|---|---|---|
| Counter occasionally misses increments | Lost update or race | KCSAN, access paths lacking matching lock/atomic |
| System hangs under load | Deadlock or lock ordering | Lockdep, stack traces, tasks blocked on locks |
| High CPU usage during IRQ handling | IRQ storm or overly long handler | `/proc/interrupts`, ftrace IRQ entry/exit |
| One CPU saturated while others sit idle | Skewed IRQ affinity or queue locality | Per-CPU IRQ counts, mpstat, queue mappings |
| Sudden latency spikes | Lock contention, long IRQ-off section, or backlog | lockstat, irqsoff/preemptoff, softirq counters |
| Bug only reproduces on multi-core | Race condition or memory ordering | KCSAN, SMP stress testing, acquire/release audit |
| "sleeping while atomic" | Sleepable API called with spinlock held, preemption disabled, or in IRQ | Stack trace, lock context, sleepable call path |
| Crash on device removal / driver unload | Lifetime race between IRQ/workqueue and device data | Proper IRQ disable/free sync, cancel/flush work, refcounts |

## 11. Self-Check Exercises

1. Explain why a single-CPU system can still suffer race conditions even without two instructions running physically in parallel.
2. Distinguish process context, hard IRQ, softirq, and threaded IRQ by whether they can sleep.
3. Describe a scenario where process context holds a spinlock and an interrupt handler on the same CPU tries to acquire it. Why is `irqsave` needed?
4. When is a mutex more appropriate than a spinlock? Give an example of sleepable work.
5. Explain why atomic increment protects a simple counter yet is insufficient for updating two fields sharing an invariant.
6. Compare seqcount and RCU in how readers observe data and how writers reclaim old versions.
7. Why does disabling local IRQs on CPU 0 not stop CPU 1 from accessing a global variable?
8. Propose how to move a sleepable device-read operation out of a hard IRQ handler.
9. A system shows rising p99 latency under high network load. Pick three Linux data sources to distinguish an IRQ storm, a softirq backlog, and lock contention.
10. Explain why lock-free code is not automatically faster or simpler than a spinlock.

## Conclusion

The kernel must continually handle multiple execution sources: tasks, interrupts, softirqs, workers, and other CPUs. Concurrency can occur even on a single CPU due to interleaved execution; on SMP systems, multiple CPUs can access the exact same data simultaneously. Every shared data structure therefore requires explicit invariants and synchronization rules.

Interrupt handlers must be fast and never sleep; heavier work is offloaded to softirqs, threaded IRQs, or workqueues as appropriate. Disabling preemption, disabling local IRQs, and spinlocks solve different problems. Mutexes, atomics, wait queues, completions, seqcounts, RCU, and per-CPU data each have distinct contracts regarding context, memory ordering, and lifetimes.

When investigating a bug, start by asking: **which contexts can access this data concurrently, and what guarantees the invariant stays intact?** From there, trace locks, interrupts, preemption, and memory ordering. This approach distinguishes race conditions, lost wakeups, deadlocks, and latency bottlenecks, leading to solutions verifiable on real kernel configurations.
