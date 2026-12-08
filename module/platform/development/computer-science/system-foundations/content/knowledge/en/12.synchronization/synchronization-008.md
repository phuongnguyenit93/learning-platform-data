# Deadlock Prevention, Avoidance, Detection, and Recovery

Deadlock occurs when a group of processes or threads wait for resources in a cycle and cannot make progress on their own. In the previous lesson, we used the four Coffman conditions along with resource-allocation graphs and wait-for graphs to identify this situation. This lesson focuses on designing and operating systems to **prevent deadlocks from forming, avoid allocations leading to unsafe states, detect deadlocks that occur, and recover in a controlled manner**.

Four strategies are commonly distinguished:

- **Prevention:** design so that at least one Coffman condition cannot occur.
- **Avoidance:** grant resources only if the post-allocation state remains safe.
- **Detection:** allow deadlocks to potentially happen, then search for cycles or stuck process sets.
- **Recovery:** break the cycle by terminating processes, reclaiming preemptible resources, or rolling back work.

Each approach carries different costs and assumptions. Prevention is often straightforward to apply to locks in code; avoidance requires knowing resource needs upfront; detection requires state tracking; recovery may lose work already done. Operating systems, databases, and distributed systems often combine multiple techniques.

## Learning Objectives

After this lesson, learners can:

- Distinguish prevention, avoidance, detection, and recovery.
- Choose ways to break one of the four Coffman conditions to prevent deadlock.
- Apply lock hierarchies and consistent lock acquisition orders.
- Explain safe states, unsafe states, and Banker's algorithm.
- Describe the claim-edge algorithm for single-instance resources.
- Detect deadlocks using wait-for graphs for single instances and resource matrices for multiple instances.
- Choose when to run deadlock detection and evaluate its overhead.
- Analyze recovery approaches: abort, preemption, rollback, and checkpoints.
- Select victims based on cost, priority, and completed progress.
- Explain deadlock detection in databases and distributed systems.
- Distinguish timeouts from proof of deadlock and understand the role of leases/fencing tokens.
- Build a workflow for diagnosing, testing, and reducing deadlock risk.

## 1. Four Deadlock Handling Strategies

```mermaid
flowchart TD
    D[Resource and lock management] --> P[Prevention<br/>Break a Coffman condition]
    D --> A[Avoidance<br/>Grant only if state stays safe]
    D --> DET[Detection<br/>Find cycles or stuck processes]
    DET --> R[Recovery<br/>Abort, preempt, or rollback]
    P --> SAFE[Deadlock prevented by design]
    A --> SAFE
    R --> RUN[System resumes after breaking wait cycle]
```

| Strategy | Intervention point | Core question | Trade-off |
|---|---|---|---|
| Prevention | Before runtime or when designing lock order | How to break at least one Coffman condition? | Can reduce concurrency or resource utilization |
| Avoidance | Before each resource grant | If granted, does a safe completion sequence still exist? | Needs maximum demands upfront and state checks |
| Detection | While system is running | Which processes are in a wait cycle or unable to finish? | Incurs tracking and analysis overhead |
| Recovery | After detection | How to free resources while keeping data valid? | Can abort work, roll back, or require retries |

## 2. Prevention: Breaking at Least One Coffman Condition

Classic deadlock requires mutual exclusion, hold and wait, no preemption, and circular wait to coexist. Prevention proactively designs systems so at least one condition cannot arise.

### 2.1. Reducing Mutual Exclusion When Resources Permit Sharing

If a resource can be shared safely, the need for exclusivity can be eliminated.

Examples:

- Multiple processes can read the same immutable copy of data.
- A print service can enqueue requests in a spooler; submitting processes do not need exclusive ownership of the printer while preparing documents.
- Data can be updated via immutable objects and atomic pointer swaps instead of locking a large structure for long durations.

Mutual exclusion cannot be removed for every resource. A mutex protecting mutable data structures, a device serving one operation at a time, or a state region requiring atomic updates may still need exclusive ownership.

### 2.2. Breaking Hold and Wait

Two common approaches:

1. **Request all required resources at once:** a process starts only after receiving the entire set of needed resources.
2. **Hold no resources while requesting more:** before requesting a new resource, the process releases held resources, then reacquires everything under a verified procedure.

For example, an operation needing both source and destination account locks can acquire both before updating. If it cannot acquire all of them, it releases the acquired lock and retries later.

Trade-offs:

- Processes may hold unused resources, lowering utilization.
- Resource needs must be known in advance.
- If locks are released and reacquired, data may have changed; conditions must be rechecked without relying on stale assumptions.
- Processes needing large resource sets may wait longer.

### 2.3. Breaking No Preemption When Safe Reclamation Exists

A system can reclaim a resource if process state can be saved and restored safely. CPUs are an example: the scheduler can preempt a process to run another. Certain transactional operations can roll back to release locks.

However, not every resource can be forcibly taken:

- Taking a mutex from a thread updating a data structure can leave data half-updated.
- Interrupting a device operation lacking cancellation support can desynchronize the device or protocol.
- Reclaiming a socket or file descriptor while other code uses it requires explicit coordination.

Preemption is safe only when the resource and operation support cancellation, rollback, or state recovery.

### 2.4. Breaking Circular Wait via Global Ordering

This is the most common technique for multiple mutexes. Assign a fixed rank to each lock, then mandate every thread acquire locks in ascending order.

Example:

\[
Lock_A < Lock_B < Lock_C < Lock_D
\]

If a thread already holds `Lock_C`, it must not request `Lock_A` or `Lock_B`. Every wait edge goes from a lower-ranked lock to a higher-ranked lock; no cycle can loop back to a lower lock.

```mermaid
flowchart LR
    A[Lock A<br/>rank 10] --> B[Lock B<br/>rank 20]
    B --> C[Lock C<br/>rank 30]
    C --> D[Lock D<br/>rank 40]
```

Safe example when two threads both need locks A and B:

```c
void update_left(void) {
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section using both A and B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
}

void update_right(void) {
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Also acquires A before B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
}
```

If `update_left` and `update_right` run concurrently, one thread may wait on lock A, yet no scenario occurs where one thread holds A waiting for B while the other holds B waiting for A.

### Maintaining a Lock Hierarchy in Large Codebases

- Document ranks or lock groups in design documents.
- Use helpers to acquire multiple locks in canonical order.
- Do not call uncontrolled callbacks or plugins while holding locks if callbacks might acquire other locks.
- Document which functions may be called while holding each lock type.
- Respect ordering in error paths, exception paths, and cleanup as well.
- For dynamically created locks, use stable ordering IDs; do not rely on pointer comparisons undefined by the language.

## 3. Try-Lock and Release When All Resources Cannot Be Acquired

Another technique attempts non-blocking lock acquisition. If the second lock cannot be acquired, the thread releases the lock already held and retries after a delay or random backoff.

Pseudocode:

```text
repeat:
    lock(A)
    if try_lock(B) succeeds:
        critical_section(A, B)
        unlock(B)
        unlock(A)
        break

    unlock(A)
    backoff_with_jitter()
```

This avoids holding A while waiting for B. However, if threads continually collide and release together, they can enter **livelock** or starvation. Randomized backoff, fair queues, and retry limits help mitigate this, though they must be tested under realistic workloads.

`try_lock` does not automatically guarantee the program is deadlock-free: code may still hold other resources, call blocking functions, or form system-wide cycles. Analyze the full set of resources held by the operation.

## 4. Avoidance: Granting Allocations Only While States Stay Safe

Avoidance does not prohibit all hold-and-wait scenarios. Instead, before granting more resources, the system verifies whether at least one ordering remains that allows all processes to complete.

### Safe State and Unsafe State

- **Safe state:** a completion sequence exists where at each step, the next process can obtain all remaining needed resources, finish, and return resources.
- **Unsafe state:** no completion sequence exists under declared maximum needs. Unsafe does not mean deadlock has occurred; it means the system can no longer guarantee deadlock avoidance for all possible maximum requests.
- **Deadlock state:** a set of processes is genuinely stuck, with none able to receive enough resources to proceed under the analyzed model.

```mermaid
flowchart TD
    S[Current state] --> REQ[Request more resources]
    REQ --> TEMP[Tentative allocation]
    TEMP --> CHECK[Run safety check]
    CHECK -->|Safe sequence exists| GRANT[Accept allocation]
    CHECK -->|No safe sequence| ROLLBACK[Roll back tentative allocation]
    ROLLBACK --> WAIT[Process waits]
```

### Banker's Algorithm

Banker's algorithm is the classic avoidance algorithm for multiple resource types with finite instances. Every process must declare its maximum demand upfront.

Data structures:

- `Available[j]`: count of free instances of resource type `j`.
- `Allocation[i][j]`: count of instances of type `j` currently allocated to process `i`.
- `Max[i][j]`: maximum demand declared by process `i`.
- `Need[i][j] = Max[i][j] - Allocation[i][j]`: remaining instances needed by process `i`.

### Safety Algorithm

1. Set `Work = Available`.
2. Set `Finish[i] = false` for every unfinished process; processes holding no resources may be marked true per standard implementation.
3. Find a process `i` with `Finish[i] = false` and `Need[i] <= Work` for all resource types.
4. Assume `i` finishes and returns held resources: `Work = Work + Allocation[i]`; set `Finish[i] = true`.
5. Repeat steps 3–4. If all processes are `Finish`, the state is safe; if remaining processes cannot be selected, no safe sequence exists.

### Handling a New Request

For request `Request[i]`:

1. If `Request[i] > Need[i]`, the process requested beyond its declared maximum; invalid request.
2. If `Request[i] > Available`, insufficient resources are available right now; the process must wait.
3. If sufficient, perform tentative allocation: subtract from `Available`, add to `Allocation`, subtract from `Need`.
4. Run the safety algorithm.
5. If the new state is safe, keep the allocation; if unsafe, roll back tentative changes and make the process wait.

## 5. Banker's Algorithm Example

Three resource types A, B, C and five processes P0–P4. Current state:

| Process | Allocation (A,B,C) | Max (A,B,C) | Need (A,B,C) |
|---|---|---|---|
| P0 | (0,1,0) | (7,5,3) | (7,4,3) |
| P1 | (2,0,0) | (3,2,2) | (1,2,2) |
| P2 | (3,0,2) | (9,0,2) | (6,0,0) |
| P3 | (2,1,1) | (2,2,2) | (0,1,1) |
| P4 | (0,0,2) | (4,3,3) | (4,3,1) |

Suppose:

\[
Available=(3,3,2)
\]

One safe sequence is `P1 → P3 → P4 → P0 → P2`:

| Step | Work before | Process with Need ≤ Work | Work after finishing and returning Allocation |
|---|---|---|---|
| 1 | (3,3,2) | P1: Need (1,2,2) | (5,3,2) |
| 2 | (5,3,2) | P3: Need (0,1,1) | (7,4,3) |
| 3 | (7,4,3) | P4: Need (4,3,1) | (7,4,5) |
| 4 | (7,4,5) | P0: Need (7,4,3) | (7,5,5) |
| 5 | (7,5,5) | P2: Need (6,0,0) | (10,5,7) |

Because an order finishing all five processes exists, the initial state is safe. If a new request destroys every safe sequence, Banker's algorithm denies that request even if enough resources are currently available numerically.

### Limitations of Banker's Algorithm

- Difficult to know actual maximum demands of every process in advance.
- Processes may misreport or demands may change over time.
- Checking state scales poorly in overhead with process and resource-type counts.
- Dynamic, non-reclaimable, or side-effecting resources are hard to capture in matrices.
- Can lower utilization by denying an immediately feasible allocation that eliminates safe sequences.

Therefore, Banker's algorithm is mostly used to learn principles or in well-controlled process/resource environments.

## 6. Avoidance with Single-Instance Resources: Claim-Edge Algorithm

When each resource type has a single instance and processes declare upfront which resources they may need, a resource-allocation graph with **claim edges** can be used.

- A claim edge `Pi → Rj` (typically drawn dashed) indicates `Pi` may request `Rj` in the future.
- When `Pi` actually requests `Rj`, the claim edge converts to a request edge.
- When `Rj` is granted to `Pi`, the request edge converts to an assignment edge.
- When `Pi` returns `Rj`, the assignment edge converts back to a claim edge.

Before granting a request, the system checks whether converting the request edge to an assignment edge creates a cycle in the graph. If it creates a cycle, the grant is deferred because it makes the state unsafe under the single-instance model.

This algorithm requires knowing claims upfront and assumes resources are accurately modeled. Do not apply this simple cycle check to multi-instance resources without switching to an appropriate algorithm.

## 7. Detection: Finding Deadlock After It Forms

Detection fits when prevention/avoidance is too costly or the system accepts deadlock risk to maximize concurrency. The system must track who holds what, who waits for what, and remaining instances.

### Single Instance per Resource Type

Build a wait-for graph (WFG):

- Nodes are processes/threads.
- Edge `Pi → Pj` if `Pi` waits for a resource held by `Pj`.
- If the WFG has a cycle, deadlock exists in the single-instance model.

Example:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

Cycle `P1 → P2 → P3 → P1` shows each process waiting on a resource held by the next.

### Multiple Instances

With multiple instances, matrices are needed:

- `Available`: free instances per resource type.
- `Allocation`: instances currently allocated to each process.
- `Request`: instances each process is currently waiting for at inspection time.

Detection algorithm:

1. Set `Work = Available`.
2. Set `Finish[i] = false` for processes with non-zero `Allocation`; processes holding no resources may be marked true per standard model.
3. Find an unfinished process `i` with `Request[i] <= Work`.
4. Assume `i` completes and returns resources: `Work = Work + Allocation[i]`; set `Finish[i] = true`.
5. Repeat until no eligible process remains.
6. Processes still having `Finish = false` are deadlocked according to the snapshot and resource model analyzed.

Unlike Banker's algorithm, detection uses current `Request` rather than `Need = Max - Allocation`. It asks whether currently pending requests can be satisfied via some release sequence, not whether all future maximum demands can be met.

## 8. When Should Detection Run?

Three common scheduling approaches:

- **Periodic:** run at fixed intervals. Easy to operate, though may waste CPU when no deadlock exists or detect late.
- **Symptom-triggered:** run when blocked thread counts, lock wait times, or request timeouts cross thresholds.
- **High-contention triggered:** run when resource utilization or wait queues reach certain thresholds.

Detection frequency involves trade-offs:

- Too frequent: adds overhead, worsening load on a busy system.
- Too infrequent: deadlocks linger, holding resources and stalling more requests.
- Only on timeout: risks misdiagnosing slow operations as deadlocks unless owner/waiter graphs are checked.

Snapshots used to construct WFGs or resource matrices must be consistent. If lock states shift during collection, the resulting graph can contain edges that never coexisted simultaneously. Real tools require internal locks, sequence numbers, or proper snapshot mechanisms.

## 9. Recovery: Breaking Deadlock After Detection

Once a deadlocked set of processes is detected, the system must break at least one wait edge or terminate a process so resources are freed.

### 9.1. Abort All Processes in the Cycle

Advantages:

- Simple and fast way to free all involved resources.
- No need to rerun detection after each termination.

Disadvantages:

- Loses all uncommitted work of aborted processes.
- Can impact many users and services.
- Requires restoring data to a consistent state.

### 9.2. Abort One Process at a Time

Pick a victim process, terminate it, release its resources, then rerun detection. Repeat until the cycle vanishes.

The advantage is potentially terminating fewer processes. The disadvantage is running detection repeatedly and needing good victim selection.

### 9.3. Resource Preemption

If a resource can be reclaimed safely, the system can take it from one process and grant it to another. Must determine:

- Which process to pick as victim.
- Which resources can be preempted.
- Which checkpoint to roll the process back to.
- How to avoid repeatedly picking the same process.

Never forcibly unlock a mutex protecting mutable data. Preempting a mutex without restoring critical-section state can cause race conditions or data corruption.

### 9.4. Rollback and Checkpoints

If a process has checkpoints, the system can revert it to a state before acquiring the deadlock-causing resource. After rollback, resources are freed and the process can retry.

Rollback must account for external side effects: sending emails, debiting money, writing files, or calling APIs do not automatically vanish when process memory reverts. Those actions require transactions, idempotency keys, outbox/inbox patterns, or compensation mechanisms.

```mermaid
flowchart TD
    D[Deadlock detected] --> V[Select victim]
    V --> T{Safe preemption possible?}
    T -->|Yes| PRE[Preempt resource / rollback]
    T -->|No| ABORT[Abort process or transaction]
    PRE --> FREE[Free resources]
    ABORT --> FREE
    FREE --> DET[Rerun detection]
    DET -->|Cycle remains| V
    DET -->|No deadlock| RESUME[Resume system]
```

## 10. How to Choose a Victim?

Do not pick a victim randomly if costs can be evaluated. Criteria include:

- Priority and business criticality.
- Work already completed and rerun cost.
- Count and types of resources held.
- Number of other processes unblocked if the victim is aborted.
- Checkpoint/rollback capability.
- Impact on users and external data.
- How many times the process was previously chosen as a victim.

For example, in a database, a transaction that has only read a few rows may be cheaper to abort than one that updated thousands of records. Databases typically pick the transaction with lower rollback cost, though exact policies depend on the engine.

### Avoiding Starvation During Recovery

If the same process is always picked as victim, it may never complete. Systems can increase a process's "age" or priority weight after each rollback, limit consecutive victim selections, or use fair scheduling mechanisms.

## 11. Deadlocks in Databases

Database lock managers grant locks to transactions. Deadlocks can happen when two transactions lock rows in reverse order.

Example:

```text
Transaction T1: lock row A -> wait for row B
Transaction T2: lock row B -> wait for row A
```

Databases usually maintain a wait-for graph or equivalent structure. When a cycle is detected, they pick a victim transaction, roll it back, and return an error to the client.

### Application-Level Ways to Reduce Deadlocks

- Update multiple rows in a consistent lock order, e.g., ascending primary key order.
- Keep transactions short; do not call network services or wait on user input inside transactions.
- Create appropriate indexes to avoid scanning and locking unnecessary rows.
- Pick an isolation level matching invariants, understanding how the engine locks rows, ranges, or predicates.
- On receiving a deadlock-victim error, retry the entire transaction with bounded attempts and backoff.
- Use idempotency keys or design transactions so retries do not duplicate side effects.

Retries do not prevent deadlocks; they are part of application-level recovery after the database rolls back a transaction.

## 12. Distributed Deadlocks

In distributed systems, processes may wait on resources across different nodes. Each node sees only part of the wait-for graph; cycles can span multiple machines.

Example:

- Service A holds lock L1 on Node A and waits for L2 on Node B.
- Service B holds L2 on Node B and waits for L3 on Node C.
- Service C holds L3 on Node C and waits for L1 on Node A.

No single node sees the entire cycle. The system must coordinate wait information across nodes.

### Global Wait-For Graph

A coordinator can collect wait edges from nodes and build a global WFG. If a cycle is detected, the coordinator picks a victim or instructs involved nodes to abort a transaction.

Drawbacks:

- The coordinator can become a single point of failure or bottleneck.
- Reported info arrives with latency; snapshots may be inconsistent.
- An edge that already vanished on its source node yet persists in the snapshot can produce false (phantom) cycles.
- Requires handling coordinator failover and idempotent recovery decisions.

### Edge-Chasing / Probes

Some distributed algorithms send probe messages along wait chains instead of assembling the full graph. For example, the Chandy–Misra–Haas algorithm family for AND-dependency models uses probe messages carrying initiator/sender/receiver details. If a probe returns to its initiator according to algorithm rules, it indicates a wait cycle.

This is a specific family of algorithms with concrete assumptions and variants; not all systems use the same probe format or wait model. Detection must distinguish real cycles from stale information caused by delayed messages.

## 13. Timeouts, Leases, and Fencing Tokens

Timeouts are a practical way to bound wait durations, yet **a timeout is not mathematical proof that a deadlock occurred**. A node may simply be slow, paused by garbage collection, experiencing temporary packet loss, or processing heavy work.

### Timeouts

If a lock acquisition exceeds a deadline, the application can cancel the operation, release held resources, and return an error. This limits resource hold time, provided cleanup is safe.

### Leases

A lease grants resource usage rights for a finite duration. If the owner fails to renew in time, the lease expires and the system can grant rights to another owner.

Leases depend on assumptions about clocks, latency, and expiration detection. If an old owner pauses for a long time and resumes after its lease expired, it may still believe it is the owner.

### Fencing Tokens

A fencing token is a monotonically increasing generation number issued alongside ownership. The target resource rejects operations carrying a token older than the highest token it has accepted. Thus, an old owner waking up after lease expiration cannot overwrite operations of the new owner.

Timeouts, leases, and fencing tokens are useful for handling distributed locks or long waits. They do not replace dependency analysis; choose the right mechanism according to resource properties.

## 14. How Deadlock Differs from Starvation and Livelock During Recovery

| Condition | Symptoms | Common remedies |
|---|---|---|
| Deadlock | Wait cycle; group cannot self-progress | Break Coffman conditions, detection and recovery |
| Starvation | One process repeatedly denied resources | Fair queues, aging, priority limits, fair allocation |
| Livelock | Processes keep changing state without finishing work | Backoff, jitter, deterministic tie-breaking, fewer concurrent retries |

A recovery mechanism can inadvertently cause starvation if it always picks the same victim. A try-lock strategy can avoid local deadlock while causing livelock if threads release and retry in lockstep.

## 15. Diagnostic and Testing Tools

### Inspecting Threads and Lock Owners

- Linux/GDB: `thread apply all bt` to capture backtraces of all threads.
- Java: `jstack` or thread dumps to view BLOCKED/WAITING threads and monitor owners.
- Go: goroutine dumps, block profiles, and mutex profiles.
- Linux kernel: lockdep can detect certain lock-ordering violations when code is instrumented.
- Databases: inspect waiting transactions, lock owners, wait-for graphs, and engine deadlock reports.

ThreadSanitizer primarily detects data races; do not treat it as a tool proving the program is deadlock-free. Lock-order or runtime-specific detectors are better suited for certain lock classes.

### Diagnostic Workflow

1. Collect stack traces/thread dumps of all threads within the same time window.
2. Identify which locks/resources each thread holds.
3. Identify which resource each thread waits on and its current owner.
4. Build a wait-for graph from owner/waiter relationships.
5. Find cycles and verify how many instances each resource has.
6. Check lock order across both normal paths and error/exception paths.
7. Check whether thread pools, futures, callbacks, condition variables, and I/O create cyclic dependencies.
8. Perform recovery at safe boundaries; record the victim and released resources.
9. Create tests reproducing the same wait schedule to fix the root cause.

### Proactive Testing

- Use barriers/latches to create reproducible execution schedules.
- Inject faults or controlled delays between lock acquisitions.
- Run stress tests with varied lock orders and thread counts.
- Enable lock-order validators or runtime diagnostics if available.
- Test success paths, timeouts, cancellations, exceptions, and shutdowns.
- Measure lock wait times, blocked thread counts, and retry/rollback counts.

## 16. Strategy Selection by Context

| Context | Suitable technique | Reason |
|---|---|---|
| Two mutexes always acquired together | Lock hierarchy | Breaks circular wait with low overhead |
| Processes request bounded resources and declare Max | Banker's algorithm | Can check safe states before allocation |
| Database transactions contend on row locks | WFG detection + abort victim | Transactions can roll back and retry |
| Resources support checkpoint/restore | Preemption + rollback | Frees resources while preserving recoverability |
| Distributed lock whose owner can pause | Lease + fencing token | Prevents stale owner from writing after expiry |
| Pool worker waits on same-pool task | Async composition or separate pools | Eliminates same-pool worker wait dependencies |

Never force one technique onto every scenario. For instance, timeouts help bound waits without replacing lock ordering; Banker's algorithm fails when maximum needs cannot be declared; preemption is unsafe for arbitrary mutexes.

## 17. Analysis Exercise

An application has three mutexes A, B, C and three threads:

| Thread | Current lock acquisition order |
|---|---|
| T1 | A then B |
| T2 | B then C |
| T3 | C then A |

### Tasks

1. Identify the wait cycle that can occur.
2. Propose a lock hierarchy to prevent the cycle.
3. If the application cannot change lock order, describe how to use `try_lock` and release all locks if not all are acquired.
4. State a new risk introduced by `try_lock`/retry.
5. If deadlock already occurred in production, what data should be collected before picking a victim?

### Hints

- The cycle can be T1 holds A waiting for B, T2 holds B waiting for C, T3 holds C waiting for A.
- Choose order `A < B < C` and update all threads to acquire locks in that order.
- If `try_lock` fails, release held locks, back off, and retry.
- Multiple threads may retry in sync and livelock; use jitter/fairness and retry limits.
- Collect thread dumps, lock owners, waiters, held resources, job progress, and rollback feasibility.

## 18. Design and Operations Checklist

- List exclusive resources, lock owners, and all wait points.
- Establish a lock hierarchy and verify lock order on every code path.
- Keep critical sections short; avoid I/O or uncontrolled callbacks while holding locks.
- Use RAII/cleanup/`defer` to release resources on errors.
- Choose prevention or avoidance based on upfront knowledge of demand and concurrency cost.
- If using detection, define consistent snapshot collection and execution frequency.
- If using recovery, define victim policy, rollback boundaries, and external side effects.
- Use timeouts to bound waits, never treating a lone timeout as proof of deadlock.
- For distributed leases, use fencing tokens if target resources must reject stale owners.
- Monitor blocked threads, lock wait durations, deadlock counts, rollbacks/retries, and pool saturation.
- Test partitions, cancellations, shutdowns, retries, and adverse execution schedules.

## Self-Check Questions

1. How do prevention and avoidance differ in timing and decision-making?
2. Why does a lock hierarchy break circular wait?
3. What are the drawbacks of breaking hold and wait by requesting all resources at once?
4. How do safe states, unsafe states, and deadlocked states differ?
5. How does Banker's algorithm use `Need` to make decisions?
6. When handling a new request, why perform tentative allocation and roll back if unsafe?
7. What data structure does single-instance detection use?
8. Which matrix differs between multi-instance detection and Banker's algorithm?
9. Why is aborting all processes usually more expensive than stepwise victim selection?
10. List victim selection criteria and one way to reduce starvation.
11. Why do timeouts not definitively prove deadlock?
12. What scenario do fencing tokens protect distributed resources against?

### Answer Hints

- Prevention breaks a Coffman condition by design; avoidance checks each request to preserve a safe state.
- All wait edges follow ascending lock order, so no closed cycle can form.
- May hold unused resources, reduce utilization, and require knowing demands upfront.
- Safe has a completion sequence; unsafe lacks a safe-sequence guarantee; deadlocked means processes are genuinely stuck.
- `Need = Max - Allocation` indicates remaining resources needed to complete.
- Tentative allocation shows post-request state; rollback occurs if no safe sequence remains.
- Wait-for graph and cycle detection.
- Detection uses current `Request`; Banker's uses `Need` derived from declared `Max`.
- Aborting all discards more work and raises recovery costs.
- Consider priority, progress, held resources, rollback cost; use aging or raise victim cost after each rollback.
- Slow nodes or pauses can also exceed timeouts without deadlock.
- Fencing tokens stop an old owner from continuing to write after lease expiry and new-owner grant.

## Key Takeaways

Prevention stops deadlocks by breaking at least one Coffman condition, commonly enforcing global lock ordering to eliminate circular wait. Avoidance checks state after each request and grants only while a safe sequence remains; Banker's algorithm requires `Available`, `Allocation`, `Max`, and `Need`. Detection uses wait-for graphs for single-instance resources or `Available`/`Allocation`/`Request` matrices for multiple instances. Recovery breaks cycles via abort, preemptible resource reclamation, or rollback/checkpoints; victims should be chosen by cost and not repeatedly picked to prevent starvation. Databases typically detect lock cycles and roll back one transaction. Distributed systems require global wait-for graphs or probe algorithms while accounting for delayed messages. Timeouts bound wait times without proving deadlock; leases paired with fencing tokens prevent stale owners from continuing operations after losing ownership. Choose strategies based on resource preemptibility, business needs, concurrency, and recovery costs.
