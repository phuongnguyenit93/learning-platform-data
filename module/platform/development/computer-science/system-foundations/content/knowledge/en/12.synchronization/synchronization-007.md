# Deadlock: Four Necessary Conditions and Resource-Wait Graphs

In operating systems and concurrent programs, multiple processes or threads concurrently require resources such as mutexes, files, I/O devices, connections, or protected data regions. A **deadlock** occurs when a group of processes is blocked permanently because each process is waiting for a resource or event that can only be produced by another process within that same group. No process can proceed to release what another process needs.

Deadlock commonly arises when lock acquisition orders are inconsistent. For example, Thread A holds lock X and waits for lock Y, while Thread B holds Y and waits for X. Both threads are waiting, and neither reaches its unlock statement. To identify and prevent this situation, we use **the four Coffman conditions**, **resource-allocation graphs (RAG)**, and **wait-for graphs (WFG)**.

## Learning Objectives

After this lesson, learners can:

- Define deadlock and distinguish it from starvation, livelock, and a single hung thread.
- State and explain the four necessary Coffman conditions.
- Construct a resource-allocation graph from resource allocation and request states.
- Reduce a RAG into a wait-for graph when resources have a single instance.
- Recognize cycles in graphs and understand the limits of conclusions when resources have multiple instances.
- Analyze deadlocks caused by inconsistent lock ordering in multithreaded programs.
- Compare prevention, avoidance, detection, and recovery.
- Apply global lock ordering and resource management rules to reduce deadlock risk.
- Read a Banker's algorithm example and determine safe states.
- Formulate a plan to diagnose deadlocks using thread dumps, lock graphs, and OS tools.

## 1. What Is Deadlock?

Suppose two threads use two mutexes:

- Thread T1 locks mutex A, then needs mutex B.
- Thread T2 locks mutex B, then needs mutex A.

If T1 acquires A first and T2 acquires B first, T1 must wait for B while T2 must wait for A. Both mutexes are currently held; neither thread can reach its corresponding unlock statement.

```mermaid
sequenceDiagram
    participant T1 as Thread T1
    participant A as Mutex A
    participant B as Mutex B
    participant T2 as Thread T2
    T1->>A: lock(A) succeeds
    T2->>B: lock(B) succeeds
    T1->>B: lock(B), must wait for T2
    T2->>A: lock(A), must wait for T1
    Note over T1,T2: Neither thread can advance to unlock
```

Deadlock is not merely "the program running slowly." The core issue is a dependency cycle where each side holds a resource needed by another side. Without external intervention such as terminating threads, reclaiming resources, or restarting the process, the group cannot escape on its own.

### Which Resources Can Deadlock Involve?

- Mutexes, read-write locks, semaphores, or monitors.
- Two file locks or two system resources held in reverse order.
- Connections, thread-pool slots, or bounded resources held by a process while waiting for another resource.
- I/O devices or exclusive resources.
- Distributed resources, such as two services holding different leases/locks and waiting on each other.

Not every lock wait is a deadlock. A thread may wait normally because another thread holds the lock but will release it soon. Deadlock requires a wait cycle that cannot make progress on its own.

## 2. Four Necessary Coffman Conditions

A classic deadlock can form when all four of the following conditions hold simultaneously. They are commonly called the **Coffman conditions**.

### 2.1. Mutual Exclusion

At least one resource cannot be used simultaneously by multiple processes. At any given time, only one process has ownership of that resource.

Example: a mutex protecting a data structure permits only one thread inside the critical section at a time. Another thread wanting to use the mutex must wait.

If a resource can be safely shared, the mutual exclusion condition may not exist for that resource. For instance, multiple processes can concurrently read a file without an exclusive lock.

### 2.2. Hold and Wait

A process is currently holding at least one resource while simultaneously waiting to acquire additional resources held by other processes.

Example: T1 holds mutex A and calls `lock(B)` while B belongs to T2. T1 does not release A while waiting for B.

If a process must request all needed resources upfront before starting, or must release currently held resources before requesting new ones, this condition can be broken.

### 2.3. No Preemption

Resources cannot be arbitrarily taken away from a holding process; the process typically must release them voluntarily upon completion.

Example: the operating system cannot safely take a mutex away from a thread modifying a data structure in an intermediate state. Forcible preemption could corrupt the data.

Some resources are preemptible, such as CPU time slices or certain reclaimable memory regions. However, mutexes and many I/O operations cannot be arbitrarily preempted while preserving correctness.

### 2.4. Circular Wait

There exists a chain of processes \(P_1,P_2,\ldots,P_n\) where each process waits for a resource held by the next process, and the last process waits for a resource held by the first process:

\[
P_1\rightarrow P_2\rightarrow\cdots\rightarrow P_n\rightarrow P_1
\]

Example: T1 holds A waiting for B; T2 holds B waiting for C; T3 holds C waiting for A. Each process waits for the next process in the ring.

### Summary of the Four Conditions

| Condition | Question to ask | Example |
|---|---|---|
| Mutual exclusion | Is the resource exclusive? | A mutex has only one owner |
| Hold and wait | Does a process hold resources while requesting more? | Holding A then waiting for B |
| No preemption | Can the system safely reclaim the resource? | Cannot arbitrarily take a mutex from its owner |
| Circular wait | Is there a closed waiting chain? | T1 waits for T2, T2 waits for T1 |

**All four conditions must coexist** in the classic deadlock model. By breaking at least one condition, that type of deadlock can be prevented from forming. Any single condition appearing alone is insufficient to conclude a program is deadlocked.

## 3. Resource-Allocation Graph (RAG)

A **resource-allocation graph** depicts the relationship between processes and resources at a given moment.

Notation conventions:

- Processes are drawn as circles, e.g., `P1`, `P2`.
- Resource types are drawn as rectangles, e.g., `R1`, `R2`.
- Each instance of a resource type can be represented by a dot inside the rectangle.
- Request edge `P → R`: process P is waiting for an instance of R.
- Assignment edge `R → P`: an instance of R is currently assigned to P.

Example with two processes and two mutexes:

```mermaid
flowchart LR
    P1((P1)) -->|request| R2[Mutex B]
    R2 -->|assigned| P2((P2))
    P2 -->|request| R1[Mutex A]
    R1 -->|assigned| P1
```

Reading the graph:

- `R1 → P1`: P1 holds mutex A.
- `P1 → R2`: P1 waits for mutex B.
- `R2 → P2`: P2 holds mutex B.
- `P2 → R1`: P2 waits for mutex A.

The cycle `P1 → R2 → P2 → R1 → P1` illustrates circular wait. Because each mutex has only one instance, this cycle corresponds to deadlock in the example scenario.

### RAG with Multiple Instances

If a resource type has multiple instances, each instance can be assigned to a different process. For example, a pool with three database connections. A process waiting on that resource type can be served when any suitable instance is released.

In a RAG, the resource rectangle represents the resource type, and dots represent instances. Assignment edges go from the resource type to a process holding an instance; request edges go from a process to the resource type.

With multiple instances, a cycle in the RAG is **a necessary but not sufficient condition** to conclude deadlock. Another instance might be released and allow the waiting chain to progress. One must analyze instance counts, current allocations, maximum requests, and process states.

## 4. Wait-For Graph (WFG)

For single-instance resources, a RAG can be reduced to a **wait-for graph**. The graph contains only processes:

- There is an edge `Pi → Pj` if Pi is waiting for a resource currently held by Pj.
- Separate resource nodes do not need to be drawn.
- A cycle in the WFG shows a group of processes waiting on each other.

Example from the previous RAG:

```mermaid
flowchart LR
    P1((P1)) -->|waits for mutex B held by P2| P2((P2))
    P2 -->|waits for mutex A held by P1| P1
```

The cycle `P1 → P2 → P1` is proof of deadlock when each edge represents an ungrantable request and the corresponding resources each have only one instance.

### Three-Process Example

Suppose:

- P1 holds R1 and waits for R2.
- P2 holds R2 and waits for R3.
- P3 holds R3 and waits for R1.

WFG:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

A three-node cycle is still circular wait. Deadlock is not limited to two threads.

## 5. Does a Cycle Always Mean Deadlock?

The conclusion depends on resource instance counts and the allocation model.

| Case | Meaning of a cycle |
|---|---|
| Each resource type has only one instance | A cycle in the RAG is both necessary and sufficient for deadlock in the basic model |
| One or more resource types have multiple instances | A cycle is necessary but not sufficient; another instance may still be released so a process continues |
| WFG built from single-instance resources | A cycle indicates processes waiting in a circle and deadlocked |
| Naive WFG reduced from a multi-instance pool | Can yield false conclusions if instance counts and grantability are omitted |

### Multi-Instance Example Without Deadlock

Suppose resource type R has two instances. P1 holds one instance and waits for an additional instance of R; P2 holds the other instance and can finish and release it without needing any other resource. P1 waits on P2, yet P2 does not wait on P1. There is no wait-relation cycle, and the system can still progress.

In multi-instance systems, deadlock detection algorithms typically examine an `Available` vector, an `Allocation` matrix, and a `Request` matrix rather than performing simple cycle detection.

## 6. Deadlock Example with `pthread` Mutexes

The following example intentionally creates a deadlock for observation. The first thread locks A and waits on a barrier; the second thread locks B and waits on the same barrier. Once both hold their own locks, the barrier lets them proceed. Each thread then requests the remaining mutex and blocks.

```c
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

static pthread_mutex_t lock_a = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t lock_b = PTHREAD_MUTEX_INITIALIZER;
static pthread_barrier_t both_hold_one_lock;

static void *thread_one(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    puts("T1: locked A");
    pthread_barrier_wait(&both_hold_one_lock);
    puts("T1: waiting for B");
    pthread_mutex_lock(&lock_b);
    puts("T1: locked B");
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}

static void *thread_two(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_b);
    puts("T2: locked B");
    pthread_barrier_wait(&both_hold_one_lock);
    puts("T2: waiting for A");
    pthread_mutex_lock(&lock_a);
    puts("T2: locked A");
    pthread_mutex_unlock(&lock_a);
    pthread_mutex_unlock(&lock_b);
    return NULL;
}

int main(void) {
    pthread_t t1, t2;
    setvbuf(stdout, NULL, _IONBF, 0);

    int rc = pthread_barrier_init(&both_hold_one_lock, NULL, 2);
    if (rc != 0) {
        fprintf(stderr, "pthread_barrier_init failed: %d\n", rc);
        return EXIT_FAILURE;
    }

    rc = pthread_create(&t1, NULL, thread_one, NULL);
    if (rc != 0) {
        fprintf(stderr, "pthread_create T1 failed: %d\n", rc);
        pthread_barrier_destroy(&both_hold_one_lock);
        return EXIT_FAILURE;
    }

    rc = pthread_create(&t2, NULL, thread_two, NULL);
    if (rc != 0) {
        fprintf(stderr, "pthread_create T2 failed: %d\n", rc);
        return EXIT_FAILURE;
    }

    pthread_join(t1, NULL);
    pthread_join(t2, NULL);
    pthread_barrier_destroy(&both_hold_one_lock);
    return EXIT_SUCCESS;
}
```

Compile on Linux:

```bash
gcc -Wall -Wextra -O0 deadlock_demo.c -pthread -o deadlock_demo
timeout 3s ./deadlock_demo
```

The program does not terminate normally; `timeout` stops it after three seconds. This is the expected behavior of the demonstration example, not a test to run on a production system. Output from the two threads may interleave, yet after the barrier each thread already holds one mutex before requesting the other.

### Four Conditions in the Example

| Condition | Evidence in code |
|---|---|
| Mutual exclusion | Each `pthread_mutex_t` has only one owner at a time |
| Hold and wait | T1 holds A when requesting B; T2 holds B when requesting A |
| No preemption | Neither thread arbitrarily takes a mutex from its holder |
| Circular wait | T1 waits for B held by T2; T2 waits for A held by T1 |

The barrier merely makes the scenario easily reproducible by ensuring both mutexes are held before both threads request the second lock. In real applications, deadlock can happen without a barrier whenever the execution schedule hits the corresponding lock acquisition order.

## 7. Breaking Circular Wait with Global Lock Ordering

A common way to prevent deadlock is enforcing a global ordering over locks. For example, a convention:

\[
Lock\ A < Lock\ B < Lock\ C
\]

Every thread must acquire locks in order A, then B, then C. No thread may hold B and go back to request A. When all wait edges go from a lower-ranked lock to a higher-ranked lock, no closed ascending cycle can form.

A safer version of the example:

```c
static void *thread_one_safe(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section needing both A and B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}

static void *thread_two_safe(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock_a);
    pthread_mutex_lock(&lock_b);
    /* Critical section needing both A and B. */
    pthread_mutex_unlock(&lock_b);
    pthread_mutex_unlock(&lock_a);
    return NULL;
}
```

Both threads acquire A before B, so an inverted A/B wait cycle cannot occur. In real code, encapsulate this rule in helpers or a documented lock hierarchy.

If a function receives multiple locks dynamically, assign ordering IDs to locks and sort them before acquisition. Handle duplicate locks properly and ensure all code paths, including callbacks and error paths, adhere to the same ordering.

## 8. Four Strategies for Handling Deadlock

Systems can use one or more strategies:

1. **Prevention:** design so that at least one Coffman condition cannot occur.
2. **Avoidance:** grant resources only if the post-allocation state remains safe.
3. **Detection:** allow deadlocks to potentially form, detecting them periodically or on events.
4. **Recovery:** when detected, break the wait cycle by terminating processes, reclaiming resources in a controlled way, or rolling back.

No strategy is free. Prevention can reduce concurrency; avoidance requires knowing maximum claims; detection adds tracking overhead; recovery can discard work already performed.

## 9. Deadlock Prevention: Breaking a Coffman Condition

### Reducing Mutual Exclusion When Possible

Design resources for safe sharing if business rules allow. For example, multiple readers can concurrently read immutable data; a message spooler queue can replace prolonged exclusive ownership.

Mutual exclusion cannot be eliminated for every resource. A mutable data structure requiring synchronization, an exclusive device, or an atomic update operation may still require exclusive rights.

### Breaking Hold and Wait

- Request all required resources simultaneously before starting work.
- Or require a process to release held resources before requesting new ones.
- Keep critical sections short to reduce resource hold duration.

Drawbacks: needs must be known upfront, unused resources may sit idle, and concurrency drops. If locks are released and reacquired, data may have changed; the program must recheck business conditions.

### Allowing Preemption When Safe

For reclaimable resources, the system can take them back or roll back to free resources. For instance, CPU time slices are preempted. However, taking a mutex while a thread is modifying data is unsafe without rollback or state recovery mechanisms.

### Breaking Circular Wait

Impose a total order across lock/resource types and require all threads to acquire in that order. This is a practical technique, easy to verify during code review, and widely used in kernel lock hierarchies.

## 10. Deadlock Avoidance and Safe States

**Avoidance** inspects the allocation state before granting additional resources. A state is called a **safe state** if there exists at least one process completion sequence such that each process can receive its remaining needed resources, finish, and return resources for the next process to use.

Safe does not mean all processes run right now; it means at least one ordering exists allowing every process to finish. An unsafe state is not necessarily deadlocked yet, yet it no longer guarantees a safe completion order given declared maximum requests.

### Banker's Algorithm

Banker's algorithm is a classic avoidance algorithm for multiple resource types with finite instance counts. It requires knowing each process's maximum demand in advance.

Data structures:

- `Available`: count of currently free instances per resource type.
- `Allocation`: count of instances currently assigned to each process.
- `Max`: maximum demand declared by each process.
- `Need = Max - Allocation`: remaining resources needed for the process to finish.

The algorithm checks a state by simulating a completion sequence. Initialize `Work = Available`. Find an unfinished process with `Need <= Work`; assume that process finishes and returns its allocated resources, then update `Work = Work + Allocation`. Repeat. If all processes can be marked finished, the state is safe.

### Safe State Example

Suppose there are three resource types A, B, C and five processes P0–P4:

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

| Step | Work before running | Process with matching Need | Work after process finishes and returns resources |
|---|---|---|---|
| 1 | (3,3,2) | P1 needs (1,2,2) | (5,3,2) |
| 2 | (5,3,2) | P3 needs (0,1,1) | (7,4,3) |
| 3 | (7,4,3) | P4 needs (4,3,1) | (7,4,5) |
| 4 | (7,4,5) | P0 needs (7,4,3) | (7,5,5) |
| 5 | (7,5,5) | P2 needs (6,0,0) | (10,5,7) |

Because a completion order for all processes can be found, the initial state is safe. When a new request arrives, Banker's algorithm tentatively allocates it and runs the safety check; it only grants the request if the resulting state remains safe.

### Limitations of Avoidance

In general-purpose operating systems, it is very difficult to require every process to declare accurate maximum needs upfront and maintain a fixed resource model. Thus, Banker's algorithm is primarily useful for understanding principles or in environments with well-controlled resource sets and workloads.

## 11. Deadlock Detection

If a system does not completely prevent or avoid deadlocks, it can run a detection algorithm.

### Single Instance per Resource Type

Construct a wait-for graph: each node is a process; edge `Pi → Pj` exists if Pi waits for a resource held by Pj. If the graph contains a cycle, the system has a deadlock in the single-instance model.

Example:

```text
P1 -> P2
P2 -> P3
P3 -> P1
```

Three processes form a wait cycle.

### Multiple Instances

With multiple instances, the detection algorithm needs:

- `Available`: free instance counts.
- `Allocation`: instances currently held by each process.
- `Request`: instances each process is currently waiting for.

The algorithm simulates completion capability similarly to the safety check. A process with `Request <= Work` can be assumed to finish, returning its `Allocation` to `Work`. Processes that cannot be marked finished when the algorithm halts are the processes deadlocked or stuck in the waiting set under the analyzed resource model.

In real systems, taking snapshots of `Allocation`/`Request` must also be consistent; if state changes during collection, the graph may not reflect a valid instant.

## 12. Recovery: Escaping Deadlock

After detection, the system must break at least one edge in the cycle or terminate a process so resources are released.

### Terminating Processes

- Abort all processes in the cycle: simple, yet loses substantial work.
- Abort one process at a time until the cycle disappears: requires victim selection and re-running detection.

Victim selection criteria can weigh priority, elapsed runtime, completed work, held resources, restartability, and user impact.

### Resource Preemption and Rollback

If resources can be reclaimed safely, the system can take them from one process, save checkpoints, or roll the process back to an earlier state. Considerations include:

- Can modified data be restored?
- Can the process tolerate being rerun?
- Will always picking the same victim cause starvation?
- Can ownership be transferred without corrupting state?

For mutexes protecting mutable data, forcibly unlocking is usually unsafe. In applications, recovery more commonly uses timeouts, canceling an operation at a safe boundary, rolling back transactions, or restarting a worker/service.

## 13. Deadlock, Starvation, and Livelock

These three conditions can all prevent work from finishing, yet have different causes:

| Condition | Characteristics | Example |
|---|---|---|
| Deadlock | Group of processes wait in a cycle; none can self-progress | T1 holds A waiting for B, T2 holds B waiting for A |
| Starvation | A process repeatedly fails to receive resources due to policy or contention | Low-priority thread continually bypassed by high-priority threads |
| Livelock | Processes remain active/changing state without making useful progress | Two sides repeatedly yield to each other and retry simultaneously |

Timeouts and random backoff can mitigate some livelocks or infinite waits, but do not prove absence of deadlock. Fair locks or queuing policies reduce starvation without eliminating wait cycles caused by lock order.

## 14. Deadlocks with Locks, Condition Variables, and Thread Pools

### Acquiring Multiple Locks

Deadlocks often stem from two functions acquiring the same set of locks in opposite orders. Establish a lock hierarchy and document which functions may be called while holding which locks.

### Condition Variables

Condition variables are commonly paired with mutexes. Waiting threads must check predicates in a loop and call wait per API rules to release the mutex while sleeping, then reacquire it upon waking. If a thread holds another mutex that the producer needs to update the predicate, an application-level deadlock can form.

Pattern example:

```c
pthread_mutex_lock(&mutex);
while (!condition_is_true) {
    pthread_cond_wait(&condition, &mutex);
}
/* Use data while predicate is true and mutex is held. */
pthread_mutex_unlock(&mutex);
```

Do not wait on a condition while holding another lock if the signaling thread needs that lock to make the predicate true.

### Thread Pool Starvation and Deadlock

A fixed-size thread pool can stall if all workers wait on subtasks queued into the same pool while no free worker remains to execute those dependent tasks. This can be a **thread-starvation deadlock** even without a classic mutex cycle.

Avoid this by not blocking workers waiting on tasks in the same pool, using async composition, separating pools for dependent work, or ensuring sufficient worker capacity for needed tasks. Increasing worker counts may mask symptoms without fixing the dependency structure if task counts are unbounded.

## 15. Diagnosing Deadlocks in Real Programs

When an application hangs, do not jump immediately to concluding deadlock. Collect synchronized state snapshots:

1. Capture thread dumps or stack traces of all threads.
2. Identify which mutex, condition, semaphore, I/O, or task future each thread is waiting on.
3. Identify the owner of each awaited resource if runtime/tools provide it.
4. Draw edges `Thread A → Thread B` whenever A waits for a resource held by B.
5. Search for cycles in the wait-for graph.
6. Check whether lock-holding threads are waiting on I/O, callbacks, or other resources.
7. Cross-check lock ordering across normal and error paths.
8. Check for pool exhaustion, nested future waits, and locks inside callbacks.

### Common Tools

- **GDB:** `thread apply all bt` to capture backtraces of all threads on Linux.
- **`pstack`/`eu-stack`:** capture process stack traces when available.
- **Java:** `jstack` or runtime thread dumps to inspect monitors/ownable synchronizers.
- **Go:** goroutine dumps and block profiles to find goroutines waiting on channels/mutexes.
- **Linux `perf`/ftrace/eBPF:** inspect lock wait times or scheduler behavior when deeper investigation is needed.
- **Lockdep:** in the Linux kernel, detects certain lock-order cycles across instrumented code paths.

A single stack trace only shows where a thread stopped; proving deadlock requires combining owner and waiter details into a dependency graph.

## 16. Wait-Graph Analysis Exercise

Consider three processes and three mutexes A, B, C:

| Process | Currently holds | Waiting for |
|---|---|---|
| P1 | A | B |
| P2 | B | C |
| P3 | C | A |

### Tasks

1. Draw a RAG with process nodes, resource nodes, and request/assignment edges.
2. Convert to a WFG.
3. Identify the cycle.
4. State the four Coffman conditions in this scenario.
5. Propose a lock ordering rule to break the cycle.

### Suggested Solution

The RAG has edges:

- `A → P1`, `P1 → B`.
- `B → P2`, `P2 → C`.
- `C → P3`, `P3 → A`.

WFG:

```mermaid
flowchart LR
    P1((P1)) --> P2((P2))
    P2 --> P3((P3))
    P3 --> P1
```

The cycle is `P1 → P2 → P3 → P1`. If each mutex has one instance, the group of three processes is deadlocked. Impose ordering `A < B < C` and require all processes to acquire locks in ascending order.

## 17. Design Checklist to Reduce Deadlocks

- List all mutexes, semaphores, and owned resources.
- Identify where each resource is acquired and released.
- Establish a global order for locks that can be acquired together.
- Avoid invoking callbacks, plugins, or uncontrolled code while holding locks.
- Avoid waiting on I/O or futures inside critical sections if those operations need the same resources.
- Keep critical sections short and perform no slow work inside.
- Use RAII, `defer`, or cleanup paths to ensure locks release on errors/exceptions.
- Design timeouts/cancellations at safe boundaries without forcibly unlocking mutexes.
- Test diverse execution schedules and enable lock-order inversion detectors when available.
- Monitor lock wait durations, blocked thread counts, and thread-pool queue depths.

## Self-Check Questions

1. How does deadlock differ from a thread normally waiting on a mutex?
2. Name and explain the four Coffman conditions.
3. In a RAG, what do edges `P → R` and `R → P` represent?
4. Why is a cycle in a single-instance RAG proof of deadlock?
5. Why is a cycle insufficient to conclude deadlock when a resource type has multiple instances?
6. How is a wait-for graph constructed from a RAG?
7. Why does global lock ordering break circular wait?
8. How does a safe state differ from a deadlocked state?
9. What data does Banker's algorithm require?
10. Distinguish between deadlock, starvation, and livelock.

### Answer Hints

- Deadlock is a dependency cycle preventing a group from progressing; normal waits end when the owner releases the resource.
- The four conditions are mutual exclusion, hold and wait, no preemption, and circular wait.
- `P → R` is a request; `R → P` is an instance assignment to a process.
- With single instances, each wait edge has a single owner; a closed cycle forces each process to wait on the next.
- With multiple instances, another instance can be returned and allow a process to continue.
- A WFG omits resource nodes; it connects `Pi` to `Pj` if `Pi` waits for a resource held by `Pj`.
- Ascending lock ordering prevents a wait chain from returning to a lower lock to close a cycle.
- A safe state has at least one completion sequence for all processes; unsafe does not guarantee immediate deadlock yet.
- Banker's algorithm uses `Available`, `Allocation`, `Max`, and `Need`.
- Deadlock is circular waiting; starvation is prolonged denial of resources; livelock is continuous activity without useful progress.

## Key Takeaways

Deadlock happens when a group of processes waits on resources in a cycle and cannot release the wait ring themselves. The four Coffman conditions that must coexist are mutual exclusion, hold and wait, no preemption, and circular wait. A resource-allocation graph represents processes, resources, requests, and assignments; for single-instance resources, a cycle indicates deadlock. A wait-for graph reduces those relationships to edges between processes. With multiple instances, a bare cycle is inconclusive. Deadlocks can be prevented by breaking at least one condition, most commonly via global lock ordering; avoidance checks for safe states, detection finds cycles or stuck process sets, and recovery breaks cycles via controlled termination/rollback/reclamation. When diagnosing, identify both waiters and owners to build a dependency graph before concluding.
