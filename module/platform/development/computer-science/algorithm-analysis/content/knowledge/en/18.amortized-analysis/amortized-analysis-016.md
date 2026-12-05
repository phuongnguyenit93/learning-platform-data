# De-amortization by spreading work incrementally across operations

## Learning objectives

After this lesson, you will be able to:

- Distinguish an amortized bound of a sequence of operations from a worst-case bound of an individual operation.
- Explain the idea of deamortization: splitting a large job into small parts and executing them gradually across subsequent operations.
- Determine the amount of work to complete, the number of operations available before the deadline, and the processing budget per operation.
- Establish invariants so that the data structure still answers queries correctly while a transition is incomplete.
- Design dynamic array capacity expansion using incremental copying.
- Analyze time, auxiliary memory, and conditions to guarantee worst-case bounds.
- Identify cases where splitting work is insufficient due to large atomic steps, newly arriving work being too fast, or lack of transition space.
- Evaluate deamortization techniques in data structures, I/O, and latency-bounded systems.

## 1. From an amortized bound to a per-operation limit

Amortized analysis studies the total cost of a sequence of operations. An individual operation may cost \(O(n)\), but if expensive operations occur rarely, the average amortized cost per operation can be \(O(1)\).

For example, when a dynamic array is full, an append operation may have to allocate a new array and copy \(n\) elements. If the capacity doubles, that operation costs \(O(n)\). However, after the expansion, about \(n\) more elements are needed before the next expansion. The total cost of a long sequence of appends remains \(O(n)\), so the amortized cost per append is \(O(1)\).

An amortized bound does not mean every append runs in \(O(1)\) worst-case time. An expansion can still produce a linear latency spike.

**Deamortization** is an additional design step: changing how the expensive operation is carried out so that the large piece of work is processed gradually across many operations. The goal is to turn a sequence-level average guarantee into a time bound for each individual operation, typically worst-case \(O(1)\) or \(O(\log n)\), depending on the problem.

One can picture it as:

- Amortized analysis answers: how is the total work of many operations bounded?
- Deamortization answers: how should work be scheduled so that no single operation has to bear the entire large workload?

Deamortization usually requires extra state, temporary memory, access-routing rules, and a proof that background work finishes before the new result is needed.

## 2. Background work model

Suppose a public operation can trigger a background job consisting of \(W\) small units. Each subsequent operation allocates a budget of \(r\) units to process the background work.

If there are at least \(D\) operations before the new result must be used, the basic condition for completion is:

\[
rD\geq W.
\]

Because the number of work units is usually an integer, one can choose:

\[
r=\left\lceil\frac{W}{D}\right\rceil.
\]

When \(W=\Theta(n)\) and \(D=\Theta(n)\), the budget \(r\) can be a constant. In that case, each operation processes only a fixed amount of background work.

For example, expanding an array of capacity \(C\) requires copying \(C\) elements. After expanding from \(C\) to \(2C\), the array has \(C\) empty slots. If each append operation processes one old element, then the next \(C\) appends suffice to finish copying.

The condition \(rD\geq W\) is a scheduling condition for a single job with a clear completion deadline. If multiple jobs can overlap, one must control the total pending work and their deadlines; knowing only the average processing rate is not enough to guarantee every deadline.

## 3. Work units must have bounded cost

Splitting a large operation into small parts is useful only when each part has a bounded cost.

For example:

- Copying a fixed-size element is usually an \(O(1)\) unit of work.
- Reading a fixed block of \(B\) bytes can be treated as one I/O unit if the system guarantees the cost of one block read.
- Moving a record of unbounded variable size is not an \(O(1)\) unit if there is no size bound.
- Moving an entire hash bucket can still cost \(O(n)\) if the bucket holds \(n\) elements.

Therefore, one must split down to a granularity where each unit has no hidden worst case. If a background step can process an unbounded amount of data, a fixed per-operation budget no longer guarantees worst-case time.

A design typically needs to specify:

1. Which units make up the background work.
2. The maximum time each unit costs.
3. Where execution can pause between two units.
4. How many units are needed to finish.
5. How intermediate results are stored and accessed.

## 4. Scheduling and controlling remaining work

Let \(Q_t\) be the number of pending work units after the \(t\)-th operation. Let \(a_t\) be the amount of new work created at that operation and \(r\) be the processing budget.

A simple queue model is:

\[
Q_{t+1}=\max(0,Q_t+a_t-r).
\]

If incoming work never exceeds the processing budget, the queue does not grow. In problems where large jobs are created in bursts, \(a_t\) can be very large at the trigger point; in that case, one must prove there are enough operations served before the completion deadline.

For a single rebuild with \(W\) units and deadline \(D\) operations, we can start with \(Q_0=W\) and process at most \(r\) units after each operation. After \(j\) operations:

\[
Q_j=\max(0,W-jr).
\]

If \(rD\geq W\), the job finishes no later than the \(D\)-th operation.

With multiple jobs having different deadlines, one must examine the arrival and deadline schedule of each job. An intuitive sufficient condition is that in every relevant time interval, the total work that must finish within that interval does not exceed the total service budget available. If new work arrives in large bursts, a long-term average rate can hide a deadline-missing backlog in a short interval.

## 5. Maintaining correctness while work is incomplete

The main difficulty of deamortization is not only splitting time. The data structure must continue answering queries correctly throughout the transition phase.

A design often uses two versions:

- The old version still holds the unmoved data.
- The new version receives the moved data and new elements.
- A cursor or progress state determines which part is in which version.
- Each public operation routes accesses to the right place holding the current data.
- Once all old data has moved, the new version becomes the primary version and the old version is released.

One must prove a data ownership invariant: at every moment, each logical element has a single authoritative copy, or if two copies temporarily exist, the read/write rules determine which one is the latest.

If a query mistakenly reads the old copy after the element has been updated in the new copy, the result will be wrong. If a write operation is not routed to the right region, the background copy step can overwrite the new data with the old copy.

## 6. Example: expanding a dynamic array with incremental copying

### 6.1. The problem with ordinary expansion

Suppose an array has capacity \(C\) and currently holds all \(C\) elements. When appending another element:

1. Allocate a new memory region of capacity \(2C\).
2. Copy \(C\) elements from the old array to the new array.
3. Write the new element.
4. Release the old array.

The copy cost is \(O(C)\). Because \(C\) is proportional to the current size \(n\), a single append operation can cost \(O(n)\) worst-case.

Amortized analysis shows that expansions happen rarely and the total cost of appends is linear in the number of added elements. But if an interactive request must finish in a short time, the latency of the expanding append may still be unacceptable.

### 6.2. Idea of incremental expansion

When the old array of capacity \(C\) is full, create a new array of capacity \(2C\), without copying all elements immediately.

Maintain the states:

- **old**: the old array, capacity \(C\).
- **new**: the new array, capacity \(2C\).
- **cursor**: index of the next old element to copy.
- **size**: current number of logical elements.
- **migrating**: indicates whether data migration is in progress.

In each public operation, copy at most one old element from cursor to the corresponding position in the new array, then increment cursor. Afterward, execute the user's read, write, or append operation according to the routing rules.

With a doubling factor, there are \(C\) old elements to move and \(C\) new slots for appends before the next expansion. Copying one element per operation is enough.

### 6.3. Access routing invariant

During data migration, let \(p\) be the cursor value. The invariant is:

- Indices \(0\leq i<p\) have been copied; the authoritative copy resides in the new array.
- Indices \(p\leq i<C\) have not been copied; the authoritative copy resides in the old array.
- Elements appended after expansion started have indices \(i\geq C\); they reside in the new array.

Therefore, a read at index \(i\) routes as follows:

\[
read(i)=
\begin{cases}
new[i], & i<p,\\
old[i], & p\leq i<C,\\
new[i], & i\geq C.
\end{cases}
\]

The last condition applies only to valid indices of elements already appended to the new array. Before accessing, one must still check \(0\leq i<size\).

Write operations use the same routing rule. If the index has moved, write to the new array; if not moved yet, write to the old array; if it is a new element with index \(C\) or above, write to the new array.

The crucial point is that a write to an unmoved portion must update the old array. When the background mover reaches that element, it will copy the latest value to the new array. If the element has already moved, write directly to the new array so it is not overwritten by an old copy.

### 6.4. Pseudocode

~~~text
startMigration():
    old = data
    oldCapacity = capacity
    new = allocate(2 * capacity)
    cursor = 0
    migrating = true

advanceMigration():
    if not migrating:
        return

    if cursor < oldCapacity:
        new[cursor] = old[cursor]
        cursor += 1

    if cursor == oldCapacity:
        data = new
        capacity = 2 * oldCapacity
        release old
        migrating = false

append(x):
    if not migrating and size == capacity:
        startMigration()

    advanceMigration()

    if migrating:
        new[size] = x
    else:
        data[size] = x

    size += 1

read(i):
    require 0 <= i < size
    advanceMigration()

    if migrating and i < oldCapacity and i >= cursor:
        return old[i]

    if migrating:
        return new[i]

    return data[i]

write(i, x):
    require 0 <= i < size
    advanceMigration()

    if migrating and i < oldCapacity and i >= cursor:
        old[i] = x
    else if migrating:
        new[i] = x
    else:
        data[i] = x
~~~

The pseudocode describes a dynamic array supporting indexed append, read, and write during migration. Operations that insert or delete in the middle of the array require shifting elements and may have separate costs; they are not automatically deamortized by this copying mechanism.

### 6.5. Why does it finish on time?

When migration begins:

- The old array has \(C\) elements.
- Cursor is 0.
- Each public operation copies one old element.
- A new append adds exactly one element to the new array.
- The new array has \(C\) additional slots before reaching capacity \(2C\).

After \(j\) append operations since migration started, if each operation performs one copy step, the number of old elements moved is at least:

\[
\min(C,j).
\]

After \(C\) appends, cursor reaches \(C\) and all old elements have moved. At the same time, the number of logical elements reaches at most \(2C\). Thus, the new array is ready before the next expansion is needed.

In practice, read or write operations also advance one migration step, so the process may complete earlier. The deadline condition still relies on the minimum number of operations guaranteed to occur, here the number of appends.

## 7. Table illustrating array migration progress

Suppose the old array has capacity \(C=4\) and currently holds four elements:

\[
old=[a,b,c,d].
\]

The new array has capacity 8. Each operation copies one element before performing the append.

| Time | Cursor after copy | Newly appended element | Location of old data |
|---|---:|---|---|
| Start | 0 | — | All 4 elements in old |
| Append 1 | 1 | \(e\) | \(a\) in new; \(b,c,d\) in old |
| Append 2 | 2 | \(f\) | \(a,b\) in new; \(c,d\) in old |
| Append 3 | 3 | \(g\) | \(a,b,c\) in new; \(d\) in old |
| Append 4 | 4 | \(h\) | All 4 old elements in new |

After the fourth operation, the new array contains all eight logical elements and can become the primary array. No append operation had to copy all four elements at once.

This example simultaneously demonstrates two things:

- The copying work is distributed as one unit per operation.
- Data is still accessed correctly because the cursor determines which part is in the old array and which part is in the new array.

## 8. Worst-case cost analysis of the incrementally growing array

Suppose the following conditions are met:

1. Copying one element has cost \(O(1)\).
2. Each public operation processes at most one background element.
3. Read, write, and append have routing cost \(O(1)\).
4. The new array is allocated without synchronously initializing \(O(C)\) slots in the same operation.
5. Releasing the old region does not create a synchronous step costing \(O(C)\).

Then each public operation performs:

- At most one background copy.
- One user operation with a fixed number of accesses.
- A fixed number of state checks and cursor updates.

Therefore, the worst-case time of each operation is:

\[
T_{\text{operation}}=O(1).
\]

During the migration phase, concurrent memory consists of:

- Old array of capacity \(C\).
- New array of capacity \(2C\).

Total capacity is \(3C\), so memory remains:

\[
O(C)=O(n)
\]

in terms of data size during the migration phase.

Compared with synchronous expansion, this technique uses extra state and maintains two storage regions simultaneously. In return, copying is broken down and per-operation latency is bounded.

## 9. Allocation and deallocation costs must not be ignored

Pseudocode often writes allocating a new array as a single statement. But in a concrete runtime environment, allocation can:

- Only reserve a virtual address range at near-constant cost.
- Initialize or zero out the entire new memory region, costing \(O(C)\).
- Fail due to out-of-memory errors.
- Trigger garbage collection or allocator synchronization.
- Take time when freeing a large region.

If a new allocation must zero \(2C\) slots immediately, the operation that starts migration still has linear cost. In that case, splitting only the copying is not enough.

One approach is to allocate in small pages or chunks, creating only a fixed number of chunks per operation. Another approach is to use pre-reserved memory or lazy allocation, if the environment guarantees the corresponding cost.

Similarly, if freeing the old array has linear cost, deallocation can be deferred and placed into a background reclamation queue. But the reclamation queue must also have a budget and a backlog bound.

A worst-case claim holds only when all cost components of an operation are counted, including allocation, initialization, copying, synchronization, and deallocation.

## 10. Generalizing the growth factor

Capacity does not have to double. Suppose the new capacity is:

\[
C_{\text{new}}=\alpha C,\qquad \alpha>1.
\]

There are \(C\) old elements to copy. After migration starts, the number of new append positions before the next expansion is:

\[
D=(\alpha-1)C.
\]

To complete \(C\) copy units in \(D\) append operations, the number of elements that must be moved per operation is at least:

\[
r\geq
\left\lceil\frac{C}{(\alpha-1)C}\right\rceil
=
\left\lceil\frac{1}{\alpha-1}\right\rceil.
\]

Examples:

| Growth factor \(\alpha\) | New slots | Minimum copy budget per append |
|---:|---:|---:|
| 2 | \(C\) | 1 |
| 1.5 | \(0.5C\) | 2 |
| 1.25 | \(0.25C\) | 4 |
| 3 | \(2C\) | 1 |

A larger growth factor gives more time to move data, but uses more memory. A growth factor close to 1 reduces excess capacity but requires copying more elements per operation.

This table assumes each operation adds exactly one element and the copy budget is executed in each append operation. If the API supports batch appends, batch size must be factored into the workload and deadline.

## 11. Deamortizing a hash table during rehashing

A hash table often must be rebuilt when the load factor exceeds a threshold. A rehash may need to recompute buckets for every element, costing \(O(n)\).

One can split moving elements incrementally to the new table:

- Keep both the old table and the new table during the transition.
- Each public operation moves at most \(r\) elements from the old table.
- Lookups check the new table first, then check the unmoved region of the old table.
- New elements can be inserted into the new table.
- Updates and deletions must apply to whichever place holds the authoritative copy.
- When all old elements have moved, discard the old table.

If an entire bucket is moved in one step, an overly large bucket can still make one operation cost \(O(n)\). One must split by individual elements or by a bounded amount of work.

The time guarantee also depends on hashing and collision-handling costs. If one insertion into the new table has worst-case \(O(n)\), bounding the number of elements moved per operation does not automatically produce \(O(1)\) worst-case. Suitable hash distribution assumptions, bounded collision-handling structures, or a guaranteed fallback may be required.

Therefore, when calling a hash table deamortized, one must state clearly whether expected time or worst-case time is guaranteed.

## 12. Deamortization via incremental rebuilding

A data structure may need a full rebuild to maintain height, order, or indices. For example, a search tree may be rebalanced after a series of updates.

A general strategy is:

1. Continue serving queries from the current structure.
2. Initialize a new structure and a background build process.
3. Split the input data for building into small parts.
4. Each update operation allocates a fixed budget to the background process.
5. Record changes occurring during the build.
6. Before switching to the new structure, apply any remaining changes.
7. Switch the main pointer to the new structure once invariants are guaranteed.

Recording and applying changes is where bugs easily occur. If the new structure is built from an old snapshot, updates occurring during the build may be lost. One can use a change log, update both structures concurrently, or use another synchronization mechanism. The log must also be processed fast enough so that it does not grow without bound.

If an operation can generate more changes than the background budget processes, the log will grow. Therefore, one must prove that the log-processing rate is greater than or equal to the generation rate under the committed input model.

## 13. When can a job be split up?

A job can be deamortized favorably when:

- It can be separated into small independent units or units with clear dependency ordering.
- Each unit has a bounded cost.
- Old results remain usable during the transition period.
- Accesses can be routed between old and new data.
- There are enough operations or time before the deadline.
- Temporary memory suffices to hold two versions or transition state.
- There is a way to handle new updates arriving during the transfer.

A job is hard to split when the result is meaningful only after a large atomic transformation, when each part depends on all remaining parts, or when the system cannot maintain two valid states during the transition phase.

Not every algorithm with a good amortized bound can be deamortized with the same worst-case bound and the same memory. Changing the interface, data representation, or synchronization model may be required.

## 14. Distinguishing deamortization from parallel execution

Deamortization and parallelization can both reduce the time an operation must wait, but they solve two different problems.

**Deamortization** distributes work across multiple operations over time. Background work can run on the same execution thread, with each operation doing a small slice.

**Parallelization** executes multiple pieces of work simultaneously using multiple threads, processor cores, or machines. It requires analyzing synchronization, resource contention, and communication overhead.

A background process running on a separate thread can combine both techniques, yet must still guarantee:

- Work finishes before the deadline.
- Queries do not read inconsistent states.
- Concurrent updates are not lost.
- CPU and I/O resources are adequately provisioned.
- Synchronization cost does not exceed the latency budget.

Running background work on another thread does not automatically eliminate cost. If the main thread must wait for completion, public operations can still suffer large latency.

## 15. Choosing the processing budget per operation

Suppose a job has \(W(n)\) units and there are at least \(D(n)\) operations before the deadline. A basic choice is:

\[
r(n)=\left\lceil\frac{W(n)}{D(n)}\right\rceil.
\]

To achieve a per-operation worst-case bound, additional conditions are needed:

- \(r(n)\) must be bounded by a constant or desired bound.
- Cost per unit must be bounded.
- Control, routing, and state-update parts must have corresponding bounds.
- Concurrent background jobs must not exceed the total budget.
- No large allocation or deallocation step is left outside the schedule.

For example, if \(W(n)=3n\) units and there are \(D(n)=n\) operations, choose \(r=3\) units per operation. If each unit costs \(O(1)\), the background part costs \(O(1)\) per operation.

If \(W(n)=n\) but there are only \(D(n)=\sqrt n\) operations, the required budget is \(\Theta(\sqrt n)\) units per operation. In that case, the technique still reduces peak cost, but does not achieve \(O(1)\) worst-case.

## 16. Using potential to track progress

In amortized analysis, a potential function \(\Phi\) represents accumulated work or credit. In deamortization design, a similar variable can be used to represent the amount of remaining background work.

For example, set:

\[
\Phi_t=Q_t
\]

where \(Q_t\) is the number of incomplete units. Each operation adds \(a_t\) units and processes at most \(r\) units:

\[
\Phi_{t+1}
=
\max(0,\Phi_t+a_t-r).
\]

A useful invariant can be:

\[
\Phi_t\leq B_t
\]

where \(B_t\) is the maximum amount of work that can still remain while finishing before known deadlines.

Unlike merely proving that the total amortized cost is small, deamortized design must prove that work does not pile up onto one final operation. If \(\Phi_t\) grows over many operations or exceeds the deadline budget, the system may still have a good amortized bound without a per-operation worst-case limit.

Tokens can be used as an interpretation: each operation dedicates a fixed number of tokens to background work; each background unit consumes a fixed number of tokens. However, tokens are just bookkeeping. The implementation must actually execute the work on that schedule.

## 17. Numerical example of budget and deadline

A structure needs to rebuild \(W=1200\) records. The system guarantees at least \(D=300\) update operations before the new structure must be ready.

The minimum budget under a uniform model is:

\[
r=\left\lceil\frac{1200}{300}\right\rceil=4
\]

records per operation.

If moving one record takes at most \(c\) time units, the background cost per operation does not exceed \(4c\), plus handling the public operation and control logic.

If only 3 records are moved per operation, after 300 operations only 900 records have been moved; 300 records remain unfinished. The system will have to execute a large batch at the deadline or fail to have the new structure ready on time.

If some operations may skip the background part, the budget must be made up in other operations. The total service budget before the deadline must still be at least 1200 units, and all intermediate deadlines must be respected.

## 18. Memory cost and transition space

Deamortization often requires holding both old data and new data simultaneously. For a structure of size \(n\), memory during the transition phase can grow from \(O(n)\) to a larger constant multiple of \(n\).

For example, the doubling array keeps:

- Old array of size \(C\).
- New array of size \(2C\).

Total capacity is \(3C\). Once migration completes, the old array is freed and only the new array remains.

For large data, this memory constant can matter more than CPU cost. If RAM is insufficient for two versions, one may need to:

- Migrate in smaller partitions.
- Use temporary files or external memory.
- Maintain a discontinuous index between old and new data.
- Temporarily rate-limit updates.
- Choose another data structure that can update in place.

Using external I/O can reduce RAM pressure, but introduces block read/write, synchronization, and random-access costs. Those costs must be included in the background budget.

## 19. Deamortization in latency-bounded systems

In interactive or real-time processing systems, the goal is usually to limit the response time of individual requests. An operation with low average time that occasionally takes several seconds may fail to meet an SLA.

Deamortization helps turn a large job into small steps to bound peak latency. However, one must distinguish:

- **CPU time:** amount of processing to perform.
- **Wall-clock latency:** time from request arrival to result availability.
- **Resource wait time:** waiting for locks, I/O, allocators, or background processes.
- **Deadline:** the point in time by which the result must be ready.

A budget of 4 records per operation bounds only CPU if each record has bounded cost. It does not guarantee wall-clock latency if each operation must wait for unbounded locks or I/O.

With hard deadlines, one must account for scheduling time, priorities, resource contention, and behavior when background work slows down.

## 20. Situations that break the guarantee

A deamortized design can fail if:

- Background work cannot pause at safe boundaries.
- A single unit of work still has a large cost.
- New work arrives faster than the processing rate.
- The deadline is shorter than the required number of operations.
- An allocation or deallocation still synchronizes the entire dataset.
- Queries cannot determine whether data resides in the old or new version.
- Concurrent writes to the two versions are not synchronized.
- The update log during rebuilding grows faster than the replay rate.
- Temporary memory is insufficient.
- A final step must merge all results at once.

When these cases arise, one can increase the per-operation budget, provide more memory, extend the transition period, rate-limit input, or pick another structure. Each change alters time bounds, memory, or API contracts and must be re-analyzed.

## 21. Worst-case, amortized, and expected analysis

Three types of bounds answer three different questions:

| Analysis type | Question | Meaning |
|---|---|---|
| Worst-case | How much can a single operation cost at most? | Guarantee for all valid input states |
| Amortized | How is the total cost of any sequence of length \(m\) bounded? | One expensive operation is offset by many cheap ones |
| Expected | What is the average cost under a probabilistic model? | Depends on the stated random distribution |

Deamortization aims to improve per-operation worst-case bounds by scheduling work. It does not automatically turn an expected \(O(1)\) algorithm into worst-case \(O(1)\), nor does it eliminate memory or I/O costs.

A structure can simultaneously have amortized analysis, expected time due to hashing, and deamortization for rehashing. When reporting, separate these assumptions instead of merging everything into one single bound.

## 22. Procedure for designing a deamortization mechanism

When encountering an operation with a cost spike, follow these steps:

1. **Identify the expensive operation:** allocation, copying, rehashing, rebalancing, collection, or writing data.
2. **Measure total work:** express it as the number of small units \(W(n)\).
3. **Find the deadline:** determine how many operations or how much time is available before the new result must be used.
4. **Choose the budget:** compute \(r\geq\lceil W(n)/D(n)\rceil\).
5. **Subdivide units:** ensure each unit's cost is bounded.
6. **Design transition state:** cursor, queue, log, or two versions.
7. **Write invariants:** specify where the authoritative copy resides and how to access it in every phase.
8. **Route reads/writes:** ensure new operations are not overwritten by background copies.
9. **Prove the deadline:** enough work completes before the new structure must operate.
10. **Count all component costs:** allocation, initialization, copying, synchronization, deallocation, and I/O.
11. **Compute peak memory:** including old data, new data, logs, and queues.
12. **Analyze worst cases:** bursty arrivals, skewed data, cancellation operations, and allocation failures.
13. **Measure empirically:** record maximum latency, backlog, background units, and memory during transition.
14. **State the contract clearly:** specify which operations have guaranteed worst-case bounds and the environmental assumptions.

## 23. Empirical measurement of background processes

Measuring average time is not enough. One should collect:

- Number of background work units processed per operation.
- Number of pending units after each operation.
- Number of operations from transition start to completion.
- Maximum time of public operations.
- Separate CPU time for the background part.
- Peak memory while holding two versions.
- Number of reads/writes to old and new data.
- Number of waits for locks or I/O.
- Number of times the background process misses a deadline.
- Allocation and deallocation costs.

Test:

- Append-only operation sequences.
- Interleaved read, write, and append sequences.
- Many read operations during migration.
- Updates to already-migrated and unmigrated portions.
- Growing input sizes.
- Low-memory environments or slow allocators.
- Batch inputs if the API allows them.

Reporting p95 or p99 can be useful for SLAs, but does not replace a worst-case bound if the system requires hard guarantees.

## 24. Example analyzing an under-budgeted design

A table needs to move 10,000 records. The design plans to move 10 records per operation, but there are only 500 operations before the new table must become active.

The total processing capacity is:

\[
10\cdot500=5000
\]

records, only half of the required work. The design cannot finish on time.

There are three ways to adjust:

- Increase the budget to at least 20 records per operation.
- Increase the number of operations or transition time before the new structure is needed.
- Split the work into multiple stages with an intermediate structure capable of serving queries.

If the budget is increased to 20 records, the background cost per operation doubles. One must check whether 20 records remains a constant independent of \(n\). If the number of records to move per operation grows with input size, the design does not achieve \(O(1)\) worst-case.

## 25. Self-check

### Question 1

Does an operation with an \(O(1)\) amortized bound necessarily have \(O(1)\) worst-case?

**Answer:** No. An individual operation can still perform \(O(n)\) work, as long as the total cost of the entire sequence amortizes to a small bound. To get \(O(1)\) worst-case, the execution schedule or data structure must be changed to split the expensive work.

### Question 2

A background job has 900 units and there are 300 operations before the deadline. At least how many units must be processed per operation?

**Answer:** \(r=\lceil900/300\rceil=3\) units per operation, assuming each unit has bounded cost and every operation allocates the full budget.

### Question 3

In a dynamic array migrating from capacity \(C\) to \(2C\), why is cursor needed?

**Answer:** Cursor marks the boundary between the portion already copied to the new array and the portion still residing in the old array. Thanks to it, reads and writes route to the right authoritative copy throughout the migration.

### Question 4

With growth factor \(\alpha=1.5\), at least how many old elements must be moved per append?

**Answer:** There are \(C\) old elements to move and \(0.5C\) appends before the next expansion. The minimum budget is \(\lceil C/(0.5C)\rceil=2\) elements per append.

### Question 5

Why does moving each hash bucket in one step not yet guarantee \(O(1)\) worst-case?

**Answer:** A bucket can contain a large number of elements. The cost of moving an entire bucket can be \(O(n)\). One must split by individual elements or a bounded amount of work, while also counting collision-handling costs.

### Question 6

If the new array is allocated by synchronously initializing all \(2C\) slots, does incremental copying achieve \(O(1)\) worst-case for the triggering operation?

**Answer:** No. Initialization still costs \(O(C)\). One must also account for and split initialization or use an allocation mechanism with an appropriately guaranteed cost.

## Conclusion

Deamortization splits a large job into small units, schedules their execution across many operations, and maintains a valid representation throughout the transition. To guarantee per-operation worst-case bounds, there must be sufficient budget before the deadline, each unit of work must have bounded cost, and reads/writes must route properly between the old and new states. The doubling dynamic array example shows that one old element can be moved per append, finishing copying before the next expansion and bounding background work at \(O(1)\) per operation. This guarantee also depends on allocation, initialization, deallocation, temporary memory, and the supported API operations.
