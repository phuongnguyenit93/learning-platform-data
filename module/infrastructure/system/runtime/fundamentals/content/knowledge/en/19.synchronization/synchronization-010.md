# Lock-Free Algorithms and Distinguishing Lock-Free vs. Wait-Free Guarantees

## 1. Why Are Lock-Free Algorithms Needed?

When multiple threads access data concurrently, the standard way to protect shared state is using a mutex or lock. One thread acquires the lock, runs operations inside a critical section, and releases the lock while other threads wait. This approach is straightforward and fits many systems, yet can become a bottleneck: if the thread holding the lock pauses, gets preempted, or fails, all threads needing the same resource stall behind it.

**Non-blocking algorithms** coordinate across threads without requiring one thread to hold an exclusive lock for other threads to progress. These algorithms typically rely on atomic operations such as compare-and-swap (CAS), fetch-and-add, or load-linked/store-conditional. They can avoid certain classes of deadlocks and priority inversion, though they are generally harder to design, harder to verify, and can still consume heavy CPU under high contention.

This lesson belongs to the **Synchronization** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. The focus covers **obstruction-free, lock-free, and wait-free** progress guarantees, how atomic primitives support these algorithms, and issues surrounding linearizability, ABA, memory reclamation, and memory ordering.

| Term | Meaning |
|---|---|
| **Blocking algorithm** | Algorithm that can force a thread to wait on a lock or resource held by another thread |
| **Non-blocking algorithm** | Algorithm with a progress guarantee that does not depend on one thread releasing a lock for others to continue |
| **Lock-free** | System-wide progress guarantee: as threads keep executing, some operation completes in finitely many system steps, even if an individual thread is delayed |
| **Wait-free** | Every operation completes within a bounded finite number of steps, regardless of how other threads contend |
| **Obstruction-free** | An operation completes if allowed to run alone long enough without interference from other concurrent operations |
| **Atomic operation** | Operation observed as an indivisible unit without interleaving per platform contract |
| **Linearizability** | Correctness condition in which every concurrent operation appears to take effect at an atomic point between its invocation and return |
| **ABA problem** | A value changes from A to B and back to A, causing CAS to miss the intermediate state changes |

**Lock-free and wait-free are progress guarantees, not promises about speed or wall-clock time.** A wait-free operation can still be slow if the scheduler withholds CPU; a lock-free algorithm can retry CAS repeatedly and burn CPU under high contention.

## 2. How Do Blocking and Non-Blocking Differ?

### 2.1. Lock-Based Critical Sections

A mutex-protected data structure is typically simple to write:

~~~text
lock(mutex)
    shared_counter = shared_counter + 1
unlock(mutex)
~~~

If Thread A holds the mutex and gets descheduled, Thread B must wait until A runs again and unlocks. The OS can move B to a blocked state so it avoids busy waiting, yet B's progress still depends on the mutex owner.

Blocking does not mean wrong or slow. Locks often keep code concise, easier to prove correct, and fast when critical sections are short and contention is low. Issues arise when lock hold times become unpredictable, locks nest out of order, or lock holders stop progressing.

### 2.2. Non-Blocking Does Not Wait on an Owner to Unlock

A non-blocking algorithm can use CAS to attempt updating state. If a thread loses the race, it reads the new state and retries or helps finish another thread's operation. There is no single mutex owner blocking everyone else.

~~~text
repeat:
    old = atomic_load(state)
    new = calculate_new_state(old)
until compare_exchange(state, old, new) succeeds
~~~

This is a simple CAS loop pattern. When CAS fails, the thread is not locked waiting on an owner; it can retry. Under heavy concurrent writes to the same location, however, CAS can fail repeatedly and trigger a retry storm.

### 2.3. Non-Blocking Does Not Mean Never Waiting

A thread in a lock-free algorithm can still be preempted by the scheduler, wait on cache-line ownership transfers, or spin through CAS retries. The algorithm remains lock-free if it satisfies the formal system-wide progress guarantee. The name does not imply every thread finishes instantaneously or no waiting occurs in auxiliary components.

## 3. The Three Levels of Progress Guarantees

Obstruction-free, lock-free, and wait-free represent progressively stronger guarantees:

~~~text
Obstruction-free
       |
       v
Lock-free
       |
       v
Wait-free
~~~

In the standard model, wait-free is stronger than lock-free, and lock-free is stronger than obstruction-free. An algorithm satisfying a stronger guarantee generally satisfies weaker ones under the corresponding assumptions and execution model.

### 3.1. Obstruction-Free: Finishes When Running Alone

An **obstruction-free** algorithm guarantees an operation completes if that thread runs continuously for a finite interval without other concurrent operations interfering on the shared structure.

If multiple threads contend continuously, an individual thread can repeatedly fail and never finish. The guarantee promises only that when a thread gets an unobstructed execution window, it makes progress.

### 3.2. Lock-Free: Continuous System-Wide Progress

A **lock-free** algorithm guarantees that while threads continue executing, at least one operation completes within finitely many system steps. An individual thread can repeatedly lose CAS races and fail to finish; what matters is that the system overall keeps making progress.

For instance, two threads concurrently update a stack with CAS. Thread A might lose multiple times, yet if Thread B continually succeeds pushing/popping nodes, the system makes progress. Lock-free does not guarantee fairness between A and B.

### 3.3. Wait-Free: Bounded Steps for Every Operation

A **wait-free** algorithm guarantees every operation completes within an upper-bounded finite number of steps, independent of how other threads contend or fail its CAS attempts. Each individual thread is guaranteed forward progress in bounded algorithmic steps.

This is stronger than lock-free and harder to achieve. Many wait-free data structures require metadata, descriptors, helping mechanisms, or intricate designs so threads can help complete peers' operations.

### 3.4. Direct Comparison

| Guarantee | What Is Guaranteed | What Is Not Guaranteed |
|---|---|---|
| **Obstruction-free** | An operation completes if run solo long enough | Progress when multiple threads contend continuously |
| **Lock-free** | System-wide operations keep completing while threads run | Every individual thread finishing; fairness; fixed wait time |
| **Wait-free** | Each operation finishes within a bounded number of steps | Fixed wall-clock time if scheduler withholds CPU; always beating locks in speed |

### 3.5. Wait-Free Does Not Mean Hard Real-Time Guarantees

Wait-free step bounds are counted in algorithmic steps while the thread executes. The OS can still deschedule the thread, hardware interrupts can fire, and page faults or cache misses can inflate wall-clock time. Thus, wait-free is an algorithmic progress guarantee, not automatically a real-time deadline guarantee.

## 4. Atomic Primitives as the Foundation of Lock-Free Algorithms

### 4.1. Compare-and-Swap (CAS)

CAS takes a memory location, an expected value, and a desired value. It compares the current value with the expected value; if equal, it atomically updates to the desired value. If unequal, the update fails and the caller can observe the current value to retry.

~~~text
compare_exchange(location, expected, desired):
    atomically:
        if *location == expected:
            *location = desired
            return SUCCESS
        else:
            expected = *location
            return FAILURE
~~~

This pseudocode describes strong CAS. Real APIs may offer weak CAS variants permitting spurious failures, which callers typically wrap in loops. Rules for updating `expected`, memory ordering, and supported types depend on the API.

### 4.2. Fetch-and-Add (FAA)

`fetch_add` atomically increments a counter and returns the previous value. It works well for tickets, sequence numbers, or shared counters. However, a single atomic counter can become a contention hotspot if many cores update it rapidly.

### 4.3. Load-Linked / Store-Conditional (LL/SC)

Some architectures provide a paired operation:

- **Load-linked (LL):** reads a value and establishes an architectural reservation.
- **Store-conditional (SC):** writes only if the reservation remains valid; intervening invalidations cause failure.

LL/SC can avoid certain value-level ABA issues compared to plain CAS under specific architectural conditions, though it does not eliminate all lifetime, pointer-reuse, or reservation-granule limitations. LL/SC loops can still require retries.

### 4.4. Atomic Does Not Automatically Mean Lock-Free

An API's atomic type may be implemented via lock-free hardware instructions or via an internal library lock when the data type, size, or alignment lacks hardware support. Distinguish carefully:

- **Atomicity:** operations cannot be observed half-completed per contract.
- **Lock-free implementation:** operations execute with lock-free progress guarantees.
- **Wait-free implementation:** operations have per-caller bounded step counts.

Check runtime/ABI documentation or lock-free properties of atomic types on the actual target. Never infer lock-freedom from the API name alone.

## 5. CAS Loops and Contention

### 5.1. State Update Pattern

An update operation can read state, compute a new state, and run CAS:

~~~text
update():
    loop:
        old = atomic_load(state)
        desired = transform(old)
        if CAS(state, old, desired):
            return SUCCESS
~~~

If another thread modifies `state` after the load, CAS fails. The current thread reads the updated state and recomputes. CAS loops require `transform(old)` to have no non-repeatable side effects because it may run multiple times.

### 5.2. Contention and Retries

When many threads CAS the same cache line, only a few succeed per state transition. Losing threads must re-read and retry. Consequences include:

- Climbing CAS failure counts.
- Cache lines bouncing ownership across cores.
- Increased coherence traffic and memory bandwidth pressure.
- CPU wasted on retries instead of useful work.
- Elevated tail latency despite remaining lock-free.

### 5.3. Backoff

Some algorithms apply **backoff**: after repeated failures, a thread waits briefly or introduces randomized delays before retrying. Backoff reduces contention and desynchronizes retries, though it does not upgrade lock-free to wait-free; a thread can still wait long.

Backoff must match workload and scheduler behavior. Overly long delays inflate latency; overly short ones fail to ease contention. Systems may use exponential backoff, randomized backoff, or CPU pause/yield hints.

## 6. Correctness: Linearizability and Linearization Points

Lock-free algorithms need more than progress; they must return valid results when operations overlap in time.

**Linearizability** is a strong correctness property for concurrent objects. Every operation appears to have a single **linearization point**—one instant between invocation and return—at which the operation takes effect atomically as if operations happened sequentially in a valid order.

### 6.1. Atomic Push Example

In a simple lock-free stack, a thread allocates a new node, reads the current head, sets `new_node.next = old_head`, and CASes `head` from `old_head` to `new_node`. If CAS succeeds, that serves as the push's linearization point: the new node atomically became the top of the stack.

~~~text
push(value):
    node = allocate_node(value)
    loop:
        old_head = atomic_load(head)
        node.next = old_head
        if CAS(head, old_head, node):
            return
~~~

This sketches the Treiber stack without memory ordering, ABA protection, or reclamation. Do not treat this pseudocode as a complete production implementation.

### 6.2. Why Are Linearization Points Useful?

- Pinpoints the exact moment an operation takes effect.
- Supports reasoning about ordering across concurrent operations.
- Guides writing tests over overlapping execution histories.
- Separates correctness bugs from performance issues.

An algorithm can be lock-free yet non-linearizable if operations produce results violating published semantics. Progress guarantees and correctness guarantees must be verified separately.

## 7. The ABA Problem: Same Value, Changed History

### 7.1. Scenario

CAS checks whether a pointer still equals address A. While a thread pauses, that address may undergo:

~~~text
Thread 1 reads head = A

Thread 2:
    changes head A → B
    removes A from the structure
    allocator reuses address A for a new node
    changes head B → A

Thread 1 resumes:
    CAS(head, A, C) succeeds
~~~

Thread 1 sees only the current value A, unaware the object at A changed or the old node was removed. This is the **ABA problem**. CAS compares current values, not full modification histories.

### 7.2. Tagged Pointers / Version Counters

One mitigation pairs pointers with version counters:

~~~text
state = (pointer, version)

Before: (A, 10)
After:  (A, 12)
~~~

Even if the pointer returns to A, the version changed so a CAS over the pair fails. This approach depends on atomic width for the pair, pointer size, alignment, and wraparound tolerance. Finite counters can wrap; evaluate update rates and lifetime assumptions.

### 7.3. Hazard Pointers and Delayed Reclamation

Another approach prevents nodes from being freed/reused while any thread may hold references. **Hazard pointers** let threads publish pointers they are actively accessing. Reclaimers defer deallocating a node until no hazard pointer protects it.

This addresses use-after-free and address reuse partially, provided protocols are strictly followed: threads must publish hazards and revalidate the pointer hasn't changed before dereferencing; reclaimers must scan hazards prior to freeing. Hazard pointers alone do not fix all ABA cases if an algorithm transitions through distinct logical states using the same still-valid pointer; version tags may still be needed.

## 8. Memory Reclamation: When Can a Node Be Freed?

In lock-free data structures, one thread may read a node pointer while another unlinks the node. **Unlinking a node from the structure (logical removal) does not mean its memory can be freed immediately (physical reclamation).** Other threads may still be dereferencing that node.

### 8.1. Hazard Pointers

Each thread publishes one or more pointers currently in use. Removed nodes go onto a retire list. Scanning hazard records identifies nodes no longer protected by any thread, making them eligible for deallocation.

Trade-offs:

- Must publish and validate hazards in exact order.
- Scanning hazard records adds overhead.
- A stalled thread holding a hazard can delay node reclamation.
- Hazard slot counts may cap how many pointers are protected simultaneously.

### 8.2. Epoch-Based Reclamation

Threads enter an epoch/critical section. Removed nodes are retired in the current epoch; only once all participants exit older epochs or pass safe quiescent points can nodes be reclaimed.

Advantages include amortizing overhead across node batches. The downside is that a stalled participant or one failing to report quiescent states can delay reclamation, increasing retained memory.

### 8.3. Read-Copy-Update (RCU)

RCU typically fits read-heavy, write-light workloads. Writers create/publish a new version and defer freeing the old version until all readers that could hold old references pass a **grace period**.

RCU keeps readers lightweight, while requiring strict adherence to read-side critical sections, update protocols, and grace periods. Pointers cannot be freely held past read-side sections unless lifetime guarantees exist.

### 8.4. Garbage Collection and Memory Reclamation

Managed runtimes with tracing GC keep objects alive while reachable, reducing manual node reclamation after unlinking. However, collectors must understand references; raw pointers in native code or unregistered memory regions may not be traced. Runtimes may require handles, pinning, or explicit native-memory APIs.

## 9. Memory Ordering and Publication

Atomic primitives typically include memory ordering specifiers. Atomicity alone is insufficient when publishing data or linked nodes across threads.

### 9.1. Release on Publish, Acquire on Consume

A common pattern:

~~~text
Producer:
    node.value = 42
    atomic_store_release(shared_pointer, node)

Consumer:
    node = atomic_load_acquire(shared_pointer)
    if node != null:
        read(node.value)
~~~

A release store publishes prior initialization writes; an acquire load observing the published value establishes synchronization so the consumer observes initialized contents per memory model. Example assumes appropriate APIs and synchronization conditions.

### 9.2. Relaxed Ordering

Relaxed atomics guarantee atomicity of the atomic location itself per contract without creating ordering with other fields. They can fit independent statistics counters; they are generally insufficient for publishing newly initialized nodes.

### 9.3. Compare-Exchange Success vs. Failure Ordering

Some APIs accept separate memory orderings for CAS success and failure. The success branch modifies shared state; the failure branch typically only reads the current value and retries. Choosing ordering too weak breaks visibility; choosing it too strong inhibits optimizations. Base ordering on algorithmic proofs and API rules rather than copying blindly from unrelated examples.

## 10. Lock-Free Counters, Stacks, and Queues

### 10.1. Atomic Counters

A counter using `fetch_add` avoids mutexes for simple increments. Still, high-frequency updates from many cores on one cache line create contention. Per-thread counters aggregated periodically work well when approximate reads or update lag are acceptable.

### 10.2. Treiber Stack

A Treiber stack uses one atomic head pointer. Push allocates a node and CASes `head`; pop reads `head` and `next` and CASes `head` to `next`. Successful CAS serves as the usual linearization point.

The hard part of pop is that another thread can reclaim a node after the popping thread reads its pointer but before dereferencing `next`. Safe reclamation—such as hazard pointers, epochs, or equivalents—and ABA handling are required.

### 10.3. Lock-Free Queues

Queues can use atomic `head`/`tail` and CAS for multi-producer/multi-consumer enqueue/dequeue, employing dummy nodes, sequence numbers, or per-slot states. Algorithmic details dictate linearization points, lock-freedom, capacity bounds, and node reclamation.

Never conclude any queue labeled "concurrent" or "atomic" is lock-free. Check actual progress guarantees of the implementation and its helper operations.

### 10.4. Bounded vs. Unbounded Queues

Fixed-capacity bounded queues can use arrays and sequence counters, avoiding per-enqueue allocations. Unbounded linked queues require node allocation and reclamation management. Bounded queues may return "full" even when wait-free; that is a valid semantic outcome, not a stalled operation.

## 11. Does Lock-Free Guarantee Fairness?

No. **Lock-free guarantees system-wide progress, not that every thread gets served.** One thread can continually lose CAS races while others continually succeed. That is thread-level starvation despite the algorithm being lock-free.

Wait-free is stronger because every operation has its own step bound. Still, wait-free does not guarantee fair CPU time across threads; the scheduler decides who runs. A thread receiving no CPU cannot complete operations regardless of step bounds.

| Property | Lock-Free | Wait-Free |
|---|---|---|
| System-wide progress | Yes | Yes |
| Per-thread bounded completion steps | No | Yes |
| Can a thread starve from contention? | Yes | Not from algorithmic retries, if the thread keeps getting scheduled |
| Guarantees scheduler fairness | No | No |
| Guarantees wall-clock bounds | No | No |

## 12. Non-Blocking Does Not Mean Zero CPU While Waiting

A CAS loop can retry continuously upon failure. Although the thread is not blocked on a mutex, it burns CPU. Under high contention, substantial cycles go to failed attempts.

Cost-reduction strategies include:

- Backoff or randomized delays.
- Reducing threads updating the same location.
- Partitioning state or using per-thread/per-core counters.
- Batching multiple updates into one operation.
- Picking data structures suited to the reader/writer ratio.
- Using locks when contention is low and critical sections are short, if simpler and faster.

Lock-free is a design choice for achieving specific progress guarantees—not a mandate for every data structure.

## 13. Cancellation, Thread Failure, and Helping

One advantage of lock-free algorithms is that a thread preempted mid-operation generally holds no mutex blocking everyone else. However, that does not make terminating a thread at arbitrary points harmless.

Some algorithms use **descriptors** describing in-progress operations. Other threads can spot unfinished descriptors and **help** complete them. Helping keeps a stalled thread from trapping the structure in an intermediate state.

Nonetheless, edge cases must be handled:

- A thread cancelled while holding a hazard pointer or inside an epoch.
- A published descriptor never finished or reclaimed.
- Cleanup callbacks failing to run on abnormal thread termination.
- A thread dying while modifying auxiliary metadata.
- External resources like buffers, files, or handles left leaked.

Avoid arbitrary asynchronous cancellation inside lock-free code. Cooperative cancellation, explicit cleanup, and participant deregistration rules are typically required.

## 14. When Should Lock-Free or Wait-Free Be Used?

Lock-free/wait-free can be valuable when:

- You must prevent one lock-holding thread from stalling the entire group.
- Strict latency or progress guarantees apply.
- A data structure sees extreme access rates and measured lock contention.
- The team has expertise to verify memory ordering and reclamation.
- Target runtimes/CPUs offer suitable atomic primitives.

Locks or mutexes are usually better when:

- Critical sections are short and contention is low.
- Complex multi-field invariants must update together.
- Correctness is easier to prove with locks.
- CAS retries and reclamation cost more than locking.
- Maintainability or broad platform portability matters.

Wait-free shines in specialized systems requiring per-operation step bounds, though designs tend to be complex and can raise metadata, memory footprint, or average-case costs.

## 15. Measuring and Testing Lock-Free Algorithms

Do not measure aggregate throughput alone. A lock-free algorithm can achieve high throughput while starving specific threads or inflating tail latency.

| Metric | Meaning |
|---|---|
| **Throughput** | Operations completed per unit time |
| **Per-thread completion count** | Operations finished per thread, exposing unfairness |
| **CAS failure/retry count** | Contention level on atomic state |
| **p95/p99 latency** | Distribution tail latency |
| **CPU cycles per operation** | Compute and retry cost per successful operation |
| **Memory retained by reclamation** | Memory held back awaiting hazard/epoch/RCU reclamation |
| **Cache/coherence events** | Cache-line transfers and hardware contention if tools expose them |
| **Progress under preemption** | Whether the system continues advancing when one participant pauses |

### 15.1. Correctness Testing

- Test across many threads and varied interleavings.
- Verify linearizability via invocation/response histories using suitable tools.
- Test ABA and pointer reuse scenarios.
- Test reclamation when threads experience long pauses.
- Test memory ordering across architectures if supported.
- Test capacity/full/empty boundaries and error paths.
- Run appropriate sanitizers and stress tests, recognizing no tool proves absolute correctness.

### 15.2. Fair Benchmarking

When comparing against mutexes, keep workloads, worker counts, inputs, and environments identical. Measure both low and high contention; test preempted threads; report throughput, latency, and CPU consumption. A single-threaded microbenchmark cannot prove concurrent benefits.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Lock-free means no locks appear in source code." | It is an algorithmic/implementation progress guarantee; atomic primitives may use internal fallbacks on some platforms. |
| "Lock-free guarantees every thread finishes." | It guarantees system-wide progress only; individual threads can starve. |
| "Wait-free means operations always finish in microseconds." | It bounds algorithmic step counts, not wall-clock time or OS scheduling. |
| "Atomic operations are always lock-free." | Atomicity and lock-free implementation are separate properties. |
| "A CAS loop is automatically lock-free." | The entire algorithm—including primitives, allocation, and reclamation—must be evaluated. |
| "A successful CAS proves an object never changed." | ABA can return the value to A even after intermediate changes. |
| "Once unlinked, a node can be freed immediately." | Other threads may still be dereferencing it; safe reclamation is required. |
| "Lock-free means no deadlocks anywhere in the system." | The core structure may be lock-free while auxiliary allocators, loggers, or callbacks still block. |
| "Wait-free is always faster than lock-free." | Stronger progress guarantees often bring higher design/execution costs. |
| "Not blocking means zero CPU used while waiting." | Retry loops busy-spin and consume CPU. |
| "Lock-free guarantees fairness." | One thread can repeatedly lose CAS races while the system advances. |
| "GC solves all pointer issues automatically." | Native pointers, pinning, handles, and off-heap regions still need lifetime contracts. |

## 17. Summary: Choosing the Right Guarantee Level

~~~mermaid
flowchart TD
    A["Need shared-state synchronization"] --> B{"Do locks meet latency & throughput?"}
    B -->|"Yes"| C["Use simple, easily verified locks"]
    B -->|"No / need progress guarantee"| D{"Which progress requirement?"}
    D -->|"System-wide progress"| E["Consider lock-free"]
    D -->|"Bounded steps per operation"| F["Consider wait-free"]
    E --> G["Verify correctness, ABA, and reclamation"]
    F --> G
    G --> H["Measure throughput, fairness, latency, and CPU cost"]
    H --> I["Validate on real target"]
~~~

Obstruction-free guarantees an operation completes when running solo; lock-free guarantees some operation in the system continuously completes; wait-free guarantees each individual operation has a bounded step count. None of these guarantees automatically implies high speed, fairness, or wall-clock deadlines.

When designing non-blocking algorithms, define **the required progress guarantee, actually supported atomic primitives, linearization points, memory ordering, ABA exposure, object reclamation timing, and behavior when threads are preempted or abnormally terminated**. Then measure on real workloads and compare against lock-based alternatives. This approach ensures picking the right guarantee level for software runtimes in general, independent of any specific programming language.
