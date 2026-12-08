# The ABA Problem and Reclaiming Nodes While Readers Remain

In the **Concurrent Access** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we explore how multiple threads operate on data structures concurrently while preserving invariants. The module builds a foundation in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while training how to analyze operations and time and memory complexity to select suitable structures.

When a data structure is accessed by multiple threads, updating an atomic pointer is not enough to guarantee safety. One thread may hold the address of a node while another thread unlinks that node from the structure and frees its memory. In addition, a pointer's value can change and later return to the exact same initial value, causing an atomic comparison to miss the intermediate changes. The latter phenomenon is called **ABA**.

This lesson distinguishes two related yet distinct problems: ABA causes a change check to miss intermediate history; unsafe memory reclamation causes a thread to continue reading or writing memory that another thread has already freed or reused. Techniques such as tagged pointers, hazard pointers, epoch-based reclamation, and RCU address different parts of the problem.

## 1. Why Are Concurrent Data Structures Harder Than Sequential Ones?

In a sequential program, we typically reason in statement order: one operation finishes before the next begins. In a concurrent program, threads can interleave step by step. Even a short piece of code can admit many valid execution schedules.

For example, a singly linked stack can store a `top` pointer to the head node. `push` adds a node to the front of the list; `pop` removes the front node. With a single thread, we can update `top` using an ordinary assignment. With multiple concurrent threads, synchronization is needed to prevent overwriting each other's updates.

One implementation might use **CAS** (*Compare-And-Swap*): read an atomic value, then update it only if the current value still equals the expected value. CAS lets a thread detect that a pointer changed since the previous read. However, CAS compares the value at the current moment; it does not automatically remember the full history of that value.

At the same time, a pointer is merely an address. Reading a node's address does not mean that node will still exist when the thread actually accesses its data fields. Thus, concurrent design must answer both questions:

- **Update correctness:** does CAS detect changes that invalidate the thread's operation?
- **Memory lifecycle:** how do we ensure a node remains alive for the entire period a thread might access it?

## 2. CAS and the ABA Phenomenon

CAS is typically described with three values: an atomic location, an expected value, and a desired new value. Conceptually:

~~~text
CAS(address, expected, desired):
    if *address == expected:
        *address = desired
        return success
    else:
        return failure
~~~

The actual operation must be atomic: no thread can interleave between comparison and update. With CAS on the `top` pointer, a thread can read `top`, prepare the new pointer, and use CAS to publish the update if `top` still matches the value read.

ABA happens when the value at the atomic location follows the sequence:

~~~text
A  ->  B  ->  A
~~~

A thread reads A, pauses, and later resumes to find A. CAS compares the current pointer against A and succeeds, even though changes occurred between the two observations. That thread may rely on old assumptions that no longer hold.

Crucially, ABA does not necessarily require an address to be freed and reallocated. It can happen when the exact same node is removed and reinserted into the structure. Reusing an address after freeing memory is another path by which a pointer returns to A.

## 3. ABA Example on a Lock-Free Stack

Consider a linked stack with nodes A, B, and C. Initially:

~~~text
top
 |
 v
 A -> B -> C -> null
~~~

Thread T1 begins a `pop` operation:

1. Reads `top` and gets A.
2. Reads `A.next` and gets B.
3. Pauses right before CAS.

Meanwhile, T2 performs these operations:

1. Pops A, changing `top` to B.
2. Pops B, changing `top` to C.
3. Pushes A back, setting `A.next = C` and changing `top` to A.

The current state is:

~~~text
top
 |
 v
 A -> C -> null

B has been removed from the stack
~~~

T1 resumes and executes CAS expecting `top` to still be A, with new value B. Because `top` currently equals A again, CAS succeeds and sets `top = B`.

Yet B was already removed from the stack by T2. The stack now points to a node no longer belonging to the structure. If B has been freed or reused for another purpose, accessing through `top` can cause severe errors.

The interleaved schedule can be summarized as:

| Time | Thread T1 | Thread T2 | `top` |
|---|---|---|---|
| 0 | Read A, `next = B` | — | A |
| 1 | Paused | Pop A | B |
| 2 | Paused | Pop B | C |
| 3 | Paused | Re-push A, `A.next = C` | A |
| 4 | `CAS(A, B)` succeeds | — | B |

T1 checked only that `top` currently equaled A. It did not know A had been removed and reinserted, nor that B had already been popped from the stack. This is a logic bug caused by ABA.

## 4. Reclaiming Nodes: Why Unlinking Does Not Mean Safe to Free

Suppose T1 reads a pointer to node A. Immediately afterward, T2 unlinks A from the list and calls a memory deallocation function. T1 still holds address A and proceeds to read `A.next`.

This situation is **use-after-free**: the program accesses a memory region after it has been freed. The outcome can be garbage data, memory access faults, or data structure corruption. If the allocator has already reused that address for a different object, T1 may even read memory that is valid as an address yet wrong in meaning.

Two moments must be distinguished:

- **Unlink:** the node is no longer considered a member of the data structure.
- **Reclaim/free:** the node's memory is permitted to return to the allocator or be reused.

An unlinked node may still be held by another thread in a local variable. Therefore, a safe design must defer `free` until it is proven that no thread can still access that node.

The crucial invariant is:

> Reclaim a node only when no valid reader can hold or obtain a reference to that node.

Proving this condition is the core of concurrent memory reclamation techniques.

## 5. Tagged Pointers: Attaching a Version to a Pointer

One way to handle ABA is comparing both the address and a version counter. Instead of storing just A, the atomic location stores a pair:

~~~text
(pointer, version)
~~~

Each time the pointer is updated, the version is incremented. For example:

~~~text
(A, 7) -> (B, 8) -> (A, 9)
~~~

Even though the address returns to A, the current pair `(A, 9)` differs from the pair T1 read, `(A, 7)`. CAS therefore fails and T1 must reload the new state.

This technique is often called a **tagged pointer**, **versioned pointer**, or generation-counted pointer. It can prevent CAS from accepting an ABA cycle as long as the counter does not wrap around.

However, tagged pointers have limitations:

- The counter has a finite number of bits. If incremented enough times to wrap around to the old value while an operation is paused, ABA can still occur.
- The platform must support atomic operations across the entire pointer-plus-version pair, or provide an equivalent mechanism.
- Tagged pointers do not keep memory alive on their own. A thread can still dereference a freed node before CAS runs.
- Adding a version to a pointer does not replace node lifecycle management rules.

Thus, tagged pointers handle detecting state changes in atomic slots; they are not a complete memory reclamation solution.

## 6. Hazard Pointers: Publishing Protected Nodes

A **hazard pointer** is a mechanism allowing each thread to publish the nodes it may currently access. The reclaimer frees an unlinked node only when no hazard pointer points to that node.

A thread typically owns a number of pre-registered hazard pointer slots. When wanting to read a node from an atomic pointer, the thread follows this conceptual procedure:

1. Read the candidate pointer from the structure.
2. Write the candidate address into the thread's own hazard pointer.
3. Re-read the source pointer to confirm it still equals the candidate.
4. If the pointer changed, clear the hazard pointer and retry.
5. Only after confirmation succeeds, dereference the node.

The re-validation step is essential. If a thread publishes a hazard after the node was already unlinked and reclaimed, late publication cannot bring the node back to life. Re-reading the source detects that the candidate changed during the publication window.

### Procedure for Protecting a Pointer

~~~text
protect(source, my_hazard):
    repeat:
        p = atomic_load(source)
        atomic_store(my_hazard, p)
    until atomic_load(source) == p

    return p
~~~

This pseudocode explains the concept, not a ready-to-paste implementation for every language or CPU architecture. Real code must select proper memory orderings and memory barriers according to the platform's memory model. If the structure can change in ways that allow the same address to be reused, the algorithm must also ensure validation and protection do not leave a dangerous ABA window.

### How Does a Remover Handle Unlinked Nodes?

A thread removing a node does not free it immediately. It places the node on a pending reclamation list, commonly called a **retired list**. Periodically, it scans the hazard pointers of all threads:

- If a node's address does not appear in any hazard pointer, the node can be reclaimed according to the algorithm's rules.
- If a hazard pointer still points to the node, keep the node in the retired list and check again on a later scan.

Conceptual `pop` example:

~~~text
p = protect(top, hazard_top)
n = p.next

if CAS(top, p, n) succeeds:
    retire(p)       // do not free immediately
    clear protection on p once p is no longer used
else:
    retry
~~~

If T1 is protecting A, T2 can unlink A but must not free A while T1's hazard remains. T1 is guaranteed that A's memory will not be reclaimed during the protected window. Hazard pointers do not lock a node's fields: if another thread can still mutate `A.next` concurrently, the algorithm must use atomic accesses or an appropriate synchronization invariant to avoid data races and inconsistent reads. Once T1 clears its hazard, a later scan can reclaim A if no other thread protects it.

If an algorithm needs to hold multiple nodes simultaneously—such as protecting both the current node and the next node—each node must be protected with an appropriate hazard pointer before dereferencing. Protecting only the head node does not automatically protect every node reachable from it.

### Which Part Do Hazard Pointers Solve?

Hazard pointers primarily solve **memory lifecycle safety**: a node actively protected by a thread's published hazard will not be reclaimed. They also reduce ABA risk caused by the allocator reusing a protected node's address, because that address cannot yet be reallocated to another object.

However, hazard pointers do not automatically eliminate every logical ABA. If an algorithm allows the exact same live node to be removed and reinserted into the structure, the address can still return to its old value. When such intermediate history affects CAS validity, a version counter or an algorithmic invariant preventing that cycle is still required.

Hazard pointer costs include publishing and clearing hazards, re-validating pointers, scanning hazard records, and retaining retired nodes until safe. This mechanism is often useful when relatively prompt reclamation is desired and reading threads may pause for long periods without wanting to stall reclamation across the whole system.

## 7. Epoch-Based Reclamation: Reclaiming by Generation

**Epoch-based reclamation (EBR)** divides execution time into epochs or generations. A thread announces it is active in an epoch before accessing the structure. When a node is unlinked, it is tagged with the current epoch and placed on a pending list.

The system reclaims nodes only once it has proven that every thread that could have seen those nodes has exited the old epoch. The typical flow is:

1. A thread enters a read region and announces the epoch it joins.
2. The thread reads or traverses nodes in the structure.
3. Upon finishing, the thread leaves the read region or reports a quiescent state.
4. Nodes retired in an old epoch are freed only after all participating threads have passed a safe point.

Illustration:

~~~text
Epoch 12:
  T1 is reading node A
  T2 unlinks A and puts A on the retired list

Epoch 13:
  T2 wants to reclaim A
  but T1 is still active in the old epoch
  => keep A

After T1 exits the read region:
  all participating threads have passed a safe point
  => A can be reclaimed
~~~

EBR typically has low read-side overhead: threads only mark entry/exit of a read region instead of publishing every individual pointer. Yet there is an important trade-off. If a single thread stalls for a very long time inside a read region, it can prevent the system from advancing through the necessary epochs. Many retired nodes pile up waiting, increasing memory consumption.

Variants such as quiescent-state-based reclamation or stall-tolerant epoch schemes adjust how safe points are tracked. Regardless of variant, the core condition remains: never free a node until no thread can hold a valid reference to it.

## 8. RCU: Fast Reads, Reclamation After a Grace Period

**RCU** (*Read-Copy-Update*) is a family of synchronization techniques generally suited to read-heavy, write-light workloads. The idea is that writers construct a new version or replacement link, publish the new version, and defer reclaiming the old version until all read operations that began earlier have finished their read regions.

This waiting interval is called a **grace period**.

A general update workflow:

1. The writer creates or prepares a new version.
2. Publishes the pointer to the new version using an appropriate synchronization operation.
3. New reads starting afterward observe the new version.
4. The writer waits for a grace period—waiting for older reads that might hold the previous version to finish.
5. After the grace period, the old version can be reclaimed if no other retention mechanism holds a reference.

Illustration:

~~~text
Before update:
    root ---> old_version

Writer publishes:
    root ---> new_version

During grace period:
    T1 (read earlier) ---> old_version
    T2 (read after update) ---> new_version

After T1 and all old readers finish:
    old_version can be reclaimed
~~~

RCU lets readers traverse read regions with very low overhead in suitable implementations. In exchange, writers must manage versions and wait for a grace period before freeing old data. If a reader never exits its read region or the system fails to observe quiescent states, reclamation can be delayed.

RCU is not a single lock instruction. APIs, read-side region rules, pointer publication, and grace-period waiting depend on the operating system, library, or runtime. Readers must obey the specific RCU protocol; simply swapping a pointer and calling `free` immediately does not make safe RCU.

## 9. Comparing the Techniques

These techniques are often grouped under ABA and memory reclamation, yet they protect different properties.

| Technique | Idea | Main protection | Common trade-offs |
|---|---|---|---|
| Tagged pointer | Compare address alongside a version counter | Detects that a pointer changed and returned to the same address | Needs CAS on a paired value; finite counter can wrap around |
| Hazard pointer | Each thread publishes nodes it is accessing | Prevents reclamation of protected nodes | Managing hazard records, re-validating pointers, scanning retired lists |
| Epoch-based reclamation | Reclaim only after threads leave old epochs | Ensures no readers from the generation can see the node | A stalled reader can delay reclamation and grow pending memory |
| RCU | Wait for a grace period after publishing a new version | Keeps old data alive for old readers | Suits read-heavy patterns; requires strict adherence to RCU protocol |

These can be sorted into two independent questions:

1. **How do we know whether state changed in between?** Tagged pointers or a different algorithmic design help detect ABA.
2. **How do we know a node is still alive while a reader uses it?** Hazard pointers, epoch-based reclamation, or RCU defer reclamation until a safe point.

A system may need to combine multiple mechanisms. For example, tagged pointers help CAS recognize change cycles, while hazard pointers keep nodes used by readers from being freed. One should not assume picking one technique automatically solves both groups of problems.

## 10. Tracing a Node's Lifecycle

When designing a concurrent data structure, trace a node from creation until its memory is reused:

~~~text
ALLOCATED
    |
    | publish into structure
    v
REACHABLE
    |
    | unlinked from public links
    v
UNLINKED / RETIRED
    |
    | wait to prove no reader holds a reference
    v
RECLAIMABLE
    |
    | return to allocator or reuse
    v
FREED / REUSED
~~~

Each state carries a distinct meaning:

- **ALLOCATED:** memory has been allocated, though no reader necessarily knows about the node yet.
- **REACHABLE:** new readers can find the node through the structure.
- **UNLINKED / RETIRED:** the structure has dropped links to the node, though older readers may still hold its address.
- **RECLAIMABLE:** the reclamation protocol has proven no reader can access the node anymore.
- **FREED / REUSED:** the allocator is allowed to reuse the memory region.

Never transition directly from UNLINKED to FREED merely because a CAS unlinking the node succeeded. CAS confirms only the link update; it does not prove all other readers have stopped using that address.

## 11. A Reasoning Workflow for Implementation

Before writing code, identify invariants and every point where a thread can be paused.

### Step 1: List Possible Live References

For each operation, record the pointers a thread holds: head pointer, next node, parent node, or bucket pointer. Ask where each pointer is read from and which threads could unlink it from the structure.

### Step 2: Identify Publication and Protection Points

If using hazard pointers, determine when readers publish an address and when they re-validate the source pointer. Never dereference before the memory is protected. If using epochs or RCU, determine the exact entry/exit boundaries of the read region.

### Step 3: Separate Unlink from Reclaim

When a delete succeeds, hand the node to the deferred reclamation mechanism. Only the reclaimer decides when to free. Failure or retry branches must also properly release hazards or exit read regions.

### Step 4: Examine ABA Separately

Check whether the same node can be unlinked and reinserted; whether addresses can be reused by the allocator; and whether pointer-based CAS could accept a state that changed and reverted. If intermediate history affects outcomes, use versions/tags or another design to detect it.

### Step 5: Specify Memory Ordering

Threads must not only avoid data races; they must also see node data initialized before the pointer was published. Typically, publication uses release semantics and corresponding reads use acquire; CAS may require acquire, release, or both depending on its role. Hazard pointers, epochs, and RCU also carry their own memory ordering rules.

The examples in this lesson describe logical ordering. In production implementations, use well-tested libraries or follow the language and platform documentation. Blindly turning every operation into an atomic or adding arbitrary barriers does not guarantee a valid protocol.

## 12. Common Mistakes

- **Freeing immediately after unlinking:** ignores readers that may still hold old pointers, causing use-after-free.
- **Assuming CAS already solves ABA:** CAS compares only current values; it does not automatically detect `A → B → A` history.
- **Protecting only the head node:** the algorithm may still dereference the next node or another unprotected node.
- **Publishing a hazard after dereferencing:** the reader may have already accessed expired memory before the hazard was recorded.
- **Skipping source re-validation:** the node may have been unlinked before the hazard was published.
- **Confusing tagged pointers with reclamation:** version counters do not keep memory alive.
- **Keeping readers inside epochs or RCU read-side sections too long:** old nodes can wait a long time to be reclaimed.
- **Forgetting cleanup on retries or early exits:** leftover hazard pointers or unclosed read sections can leak memory.
- **Assuming counters never wrap around:** tagged pointers have finite bit widths; evaluate update rates and how long an operation can stall.

## 13. Which Mechanism Should You Choose?

The choice depends on the data structure, read/write ratio, latency requirements, and how the runtime manages memory.

- If node reclamation must remain relatively independent of how long another thread stalls, hazard pointers are worth considering. A stalled reader generally pins only the nodes it actively protects rather than blocking reclamation of all retired nodes.
- If readers enter and exit read regions frequently and briefly, epoch-based reclamation can lower per-pointer overhead. Account for the risk of a stalled reader delaying epoch advancement.
- If the workload is read-mostly and the environment provides solid RCU support, RCU can yield a very lightweight read path. Design updates and grace periods strictly per the API.
- If a CAS algorithm must detect state changes even when a pointer returns to the same address, tagged pointers or version counters can supply the extra information.
- In garbage-collected languages, the collector can reduce manual-free use-after-free risks, yet it does not automatically eliminate logical ABA bugs or algorithmic consistency issues.

There is no universally best option. Measure operation latency, memory retained awaiting reclamation, scanning overhead, and the impact of slow threads. For lock-free structures, also check progress: can an operation finish after bounded retries, or can another thread delay it indefinitely?

## 14. Self-Check

1. Why can CAS succeed even when a pointer changed between two reads?
2. In the stack example, T1 holds A and B. T2 pops A, pops B, and pushes A. Why can T1's CAS make `top` point to the removed B?
3. What is the difference between unlink and reclaim?
4. How does a tagged pointer change the comparison, and why does it not by itself prevent use-after-free?
5. Why do hazard pointers require readers to re-validate the source pointer after publishing?
6. Why can a stalled reader cause epoch-based reclamation to retain a lot of memory?
7. What does an RCU grace period guarantee before an old version is reclaimed?
8. When does an algorithm need both tagged pointers and hazard pointers?
9. If a reader can access both the current node and the next node, which addresses must be protected before dereferencing?
10. Which measurements help compare hazard pointers, epoch-based reclamation, and RCU on a real workload?

When answering, separate **detecting changed state** from **guaranteeing memory stays alive**. Those are two distinct parts of concurrent access; keeping that boundary clear prevents both ABA bugs and use-after-free.
