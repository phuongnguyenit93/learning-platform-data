# Controlling Locks When Multiple Requests Share an Execution

> **Chapter:** Performance and Operations  
> **Module:** SPRING_WEB_FLOW  
> **Goal:** Understand why a `FlowExecution` must be protected when multiple HTTP requests access it simultaneously; master the roles of `FlowExecutionLock` and the repository; handle double-clicks, AJAX, multiple tabs, duplicate requests, and stale snapshots; distinguish execution locks from transactions, database locks, and idempotency; measure contention and test concurrency.

## 1. Scenario: Two Requests Resuming the Same Flow Simultaneously

A user is at the appointment confirmation step:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

The browser sends requests resuming the flow with the same execution context. This can happen when:

- The user clicks the **Confirm** button twice very quickly.
- JavaScript fires an AJAX request while the form also submits.
- The user opens the same flow URL in two tabs.
- A request is slow, so the user clicks again thinking the first click had no effect.
- A proxy/client retries the request after a timeout.
- A polling or autosave operation accidentally targets the same execution.

If two threads read and mutate a `FlowExecution` concurrently without synchronization, the following can happen:

- Both see the current state as `review`.
- Both execute the `reserve` action.
- One request transitions state while the other is still reading stale data.
- Snapshots get overwritten or the execution is saved in an inconsistent state.
- A business write action is invoked multiple times.
- An event arrives at the wrong state, or the second request uses outdated data.

A `FlowExecution` holds mutable state during request processing. Therefore, **concurrent access to the same execution must be controlled**.

## 2. `FlowExecution` Is Not a Thread-Safe Shared Object

A single `FlowDefinition` is typically shared to create many executions. Each `FlowExecution` is a run with its own state, scopes, and data.

~~~text
FlowDefinition: booking
  ├─ Execution A: review
  ├─ Execution B: chooseSlot
  └─ Execution C: contact
~~~

Executions A, B, and C are lifecycle-independent. However, if two requests both resume execution A, they can operate on the same state machine and flow data simultaneously.

### 2.1. Two Distinct Requests Are Not Necessarily Two Distinct Executions

Example:

~~~http
POST /booking?execution=e1s4
_eventId=confirm
~~~

~~~http
POST /booking?execution=e1s4
_eventId=confirm
~~~

Two requests may originate from two clicks or two tabs. They share the illustrative execution key `e1s4`, so they can target the same execution/snapshot context according to the repository.

Conversely, two requests targeting the same Flow ID `booking` with different execution keys may belong to two separate runs. Never use Flow ID alone to assume they share a lock.

### 2.2. Synchronization Scope Must Be Narrow Enough

The goal is to protect the same execution when needed, while allowing independent executions to run concurrently.

~~~mermaid
flowchart TD
    A["HTTP requests"] --> B{"Execution identity"}
    B -->|"Execution A"| C["Lock A"]
    B -->|"Execution B"| D["Lock B"]
    C --> E["Request A1"]
    C --> F["Request A2 waits"]
    D --> G["Request B1 runs in parallel"]
    E --> H["Save execution A"]
    H --> F
    F --> I["Process after acquiring lock"]
~~~

This is a conceptual model: requests for the same execution must be serialized according to the repository/lock mechanism; requests for other executions should not be blocked by an unnecessary global lock.

## 3. What Is `FlowExecutionLock`?

Spring Web Flow provides the **FlowExecutionLock** abstraction to coordinate concurrent access to a flow execution. The lock is tied to execution access via the repository; it prevents multiple threads from mutating the state of the same execution simultaneously.

In the Web Flow API, this abstraction belongs to the package:

~~~java
org.springframework.webflow.execution.repository.FlowExecutionLock
~~~

Core lock operations are:

~~~java
public interface FlowExecutionLock {
    void acquire();
    void release();
}
~~~

The snippet above illustrates the conceptual contract; when writing code that directly depends on the API, verify exact signatures in your project's Spring Web Flow version.

### 3.1. The Lock Protects the Execution, Not All Application Data

`FlowExecutionLock` coordinates execution access. It does not automatically lock:

- A booking edited concurrently by different flows.
- An inventory row in the database.
- A shared singleton bean.
- A file or external resource.
- A service running on another node if the lock is JVM-scoped only.

Those resources require synchronization mechanisms at the layer that owns them—typically transactions, constraints, database locks, or distributed coordination.

### 3.2. What Role Does `FlowExecutionRepository` Play?

`FlowExecutionRepository` is responsible for locating/saving/restoring executions by key and snapshot strategy. Locking is attached to the repository to control execution access during resumption.

~~~text
HTTP request + execution key
        |
        v
FlowExecutor
        |
        v
FlowExecutionRepository
        |
        +--> acquire appropriate lock
        |
        +--> restore execution
        |
        +--> process event/action/transition
        |
        +--> save snapshot or update execution
        |
        +--> release lock
~~~

Implementation details and internal ordering depend on the repository/version. The key point is that the execution must be protected while the framework performs a resume operation that may read or write state.

## 4. Lock Lifecycle Within a Request

A request resuming a flow typically requires a synchronized critical section:

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request 2
    participant L as Execution Lock
    participant Repo as FlowExecutionRepository
    participant E as FlowExecution
    R1->>L: acquire
    L-->>R1: granted
    R2->>L: acquire same execution
    Note over R2,L: Request 2 waits or follows lock policy
    R1->>Repo: restore/read execution
    Repo->>E: load state
    R1->>E: process event + transition
    R1->>Repo: save updated execution/snapshot
    R1->>L: release
    L-->>R2: granted
    R2->>Repo: continue from current repository state
    R2->>L: release when complete
~~~

In this model, the second request cannot arbitrarily modify the execution while the first request is inside the critical section.

### 4.1. Never Hold the Lock During User Think Time

A user might spend several minutes filling out a form. The flow execution is saved/paused between requests; the execution lock must not be held for the entire time the user reads the page or thinks.

The lock only needs to be held while the server processes a request involving that execution. Never create a long-lived lock spanning from view rendering until the next form submission.

### 4.2. Locks Must Be Released on Exceptions

If implementing a lock wrapper yourself, always ensure release in `finally`:

~~~java
FlowExecutionLock lock = repository.getLock(executionKey);
lock.acquire();
try {
    processRequest();
} finally {
    lock.release();
}
~~~

This is **illustrative pseudocode**, not advice to manually call repository locks outside `FlowExecutor`. In normal applications, the framework/repository handles acquiring and releasing locks. Only when building a custom repository or special integration do you implement this contract directly.

If a lock is not released when an exception occurs, subsequent requests may hang indefinitely or be rejected due to contention.

### 4.3. Never Double-Lock

Do not call `acquire` inside an action while `FlowExecutor` already holds the lock for that execution, unless a custom lock API/design explicitly requires it. Non-reentrant locks can cause the same thread to deadlock against itself.

Never call `release` multiple times or release a lock from a different thread if the implementation forbids it.

## 5. What Happens on a Double-Click?

Suppose the user is in the `review` state:

~~~text
review --confirm--> reserve --booked--> completed
~~~

Two `confirm` requests arrive nearly simultaneously:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as FlowExecutor
    participant L as Lock
    participant S as BookingService
    U->>B: Click Confirm twice
    B->>F: POST confirm #1
    B->>F: POST confirm #2
    F->>L: Request #1 acquire
    L-->>F: granted
    F->>S: reserveOnce(requestId)
    S-->>F: booked
    F->>L: release
    F->>L: Request #2 acquire
    L-->>F: granted
    Note over F: Request #2 may see changed state/snapshot
    F->>F: process event against current repository state
~~~

The lock prevents two requests from mutating the execution at the same instant. However, **a lock does not automatically discard the second request**.

Depending on snapshot strategy and repository, the second request may:

- See that the execution has already ended.
- No longer find the corresponding snapshot/key.
- Restore an older continuation snapshot.
- Encounter an invalid event for the current state.
- Be handled according to the application's continuation policy.

Do not rely on one specific outcome without verifying your repository/version. What you must guarantee is that the service does not create a second booking when the same business intent is submitted again.

## 6. Execution Locks Do Not Replace Idempotency

This is the most critical distinction:

| Mechanism | What Does It Protect? | Scope |
| --- | --- | --- |
| `FlowExecutionLock` | Concurrent access to one `FlowExecution` | One execution per repository |
| Database transaction | Atomicity and consistency of data operations | Changes inside the transaction |
| Database row/unique lock | Contention on protected data | Records/constraints/resources |
| Idempotency key | Ensures one business intent produces no duplicate side effects | Business operation across requests/retries |
| Distributed lock | Synchronizes shared resources across processes/nodes | Cluster scope per implementation |

For example: the first request commits the booking, but the response is lost. The second request arrives after the lock has been released. Even though the two requests do not run concurrently, the booking operation can still execute twice if the service does not recognize the request ID.

### 6.1. Idempotency at the Service Layer

A service can accept a stable request ID:

~~~java
@Transactional
public ReservationResult reserveOnce(
        String requestId,
        AppointmentDraft draft,
        String principalId) {

    return reservationRepository.findByRequestId(requestId)
            .map(ReservationResult::alreadyCreated)
            .orElseGet(() -> createReservation(requestId, draft, principalId));
}
~~~

This is pseudocode. A read-then-write pattern alone does not protect against two concurrent transactions. You need a unique constraint on `requestId` or an atomic claim/idempotency record mechanism. On a duplicate key violation, the service must re-read the created record and return the same reservation.

### 6.2. Execution Keys Are Not Idempotency Keys

An execution key locates a flow execution/snapshot. An idempotency key identifies a business intent. A new flow with a different execution key may still resume the same business operation if the draft/request ID is preserved properly.

Never use the execution key as the unique key of a booking; likewise, never use a booking ID to restore a flow execution.

## 7. Snapshots and Stale Requests

Spring Web Flow can manage continuations/snapshots of an execution to support returning to prior states per repository strategy. Consequently, two requests can carry different keys yet relate to the same flow execution, or two requests with the same key can contend on a specific continuation.

### 7.1. Distinguishing Execution Identity from Snapshot Identity

Conceptually:

- **Execution identity:** identifies the flow run.
- **Snapshot/continuation identity:** identifies a resumable state point of that execution.
- **Current state:** the current state of the execution being processed.

Key formats and continuation management depend on the implementation. Never parse execution key strings yourself to infer state or request ordering.

### 7.2. Back Is Not a Time-Reversal Key

Browser Back can submit a request using an old continuation snapshot. The repository might allow resuming that snapshot or reject it depending on strategy, yet returning to an old state does not roll back already committed side effects.

Example:

~~~text
Snapshot S1: review
    |
    | confirm
    v
Snapshot S2: completed
~~~

If the user reopens S1, the database may still contain the booking created by the earlier confirmation. The flow must reconcile business state before allowing a new write operation.

## 8. When Does Lock Contention Occur?

Lock contention occurs when a request wants to access an execution whose lock is currently held by another request.

Common causes:

- An action calls a slow remote service.
- A database query takes too long.
- Transition code performs heavy processing.
- A request holds a transaction open for too long.
- The client sends multiple parallel requests from the same execution.
- A thread pauses or blocks on I/O.
- The lock implementation has overly coarse granularity.

### 8.1. Do Not Hold the Lock During Unnecessary Work

If an action does:

~~~text
acquire execution lock
  -> call external API taking 30 seconds
  -> process huge JSON
  -> query multiple tables
  -> save execution
release lock
~~~

then every other request needing the same execution may wait for a long time.

Instead:

- Keep actions short.
- Optimize queries.
- Set timeouts on remote calls.
- Avoid heavy CPU work inside requests if it can run in the background.
- Split long-running work into a pending state plus a background job.

### 8.2. Never Hold a Database Transaction Across User Form Input Time

A flow execution spans multiple requests, whereas business transactions must be short and scoped to a single server operation. Never open a transaction when rendering a form and keep it open until the user clicks Next minutes later.

Long-lived transactions increase database lock contention, pin connections, and risk timeouts.

## 9. Designing Long-Running Tasks with a Pending State

If confirmation must invoke a slow partner system, do not hold the HTTP request and execution lock indefinitely.

~~~mermaid
flowchart TD
    A["review"] -->|"confirm"| B["submit action"]
    B --> C["Create requestId + persist PENDING status"]
    C --> D["Dispatch background job"]
    D --> E["pending view-state"]
    E -->|"refresh/check"| F["Check status"]
    F -->|"confirmed"| G["completed"]
    F -->|"rejected"| H["review/problem"]
    F -->|"pending"| E
~~~

The confirmation request only records the intent and transitions the flow to `pending`. A worker processes in the background; subsequent requests poll status. Persisting to the database and dispatching the job need an appropriate consistency mechanism such as an outbox if events must never be lost.

### 9.1. Background Workers Must Not Mutate an Active Browser `FlowExecution`

Background workers should update business state in the database. The browser's next request reads the result and fires an event so the flow transitions state.

If a background system truly needs to resume a flow, use a properly designed resume/notification mechanism that coordinates locking/repository access and validates context. Never hold a mutable `FlowExecution` reference in a background thread and mutate it directly.

## 10. Locking in a Multi-Node Environment

An application may run across multiple instances:

~~~text
             Load balancer
              /        \
          Node A      Node B
             \          /
              Shared repository
                    |
                Database
~~~

If locks exist only in Node A's memory, Node B does not automatically know Node A holds a lock. When two requests for the same execution are routed to two nodes, two separate local locks can both grant access simultaneously.

### 10.1. In-Memory Locks Do Not Automatically Become Distributed Locks

A `synchronized` block or `ReentrantLock` inside a JVM coordinates threads only within that process. It does not lock threads on other nodes.

For multi-node deployments, ensure repository and lock coordination match the scope of how executions are stored/restored. Depending on architecture, you may need:

- A repository supporting shared execution storage.
- A distributed/cluster-aware locking mechanism.
- Storage-layer locking or optimistic concurrency checks.
- Session affinity combined with an appropriate repository and consistency safeguards.

**Sticky sessions alone do not guarantee correctness.** Request retries, failover, deployments, or routing changes can still send the same execution to a different node.

### 10.2. Verify Repository Semantics

When selecting a repository, verify:

1. Where are executions stored: memory, HTTP session, database, or another store?
2. Are execution keys portable across nodes?
3. What is the scope of lock sharing?
4. If a node dies while holding a lock, is the lock released/does its lease expire?
5. How are snapshots versioned/expired?
6. Are concurrent updates handled via locks, version checks, or another mechanism?
7. Are lock timeouts and repository failures observable?

Never assume a distributed execution repository automatically provides distributed locking unless its implementation documentation explicitly confirms it.

## 11. Lock Granularity and Performance Impact

Coarse locks reduce throughput; overly narrow locks may fail to protect state adequately.

| Granularity | Behavior | Risks |
| --- | --- | --- |
| Application-wide | Every execution waits on the same lock | Low throughput; one slow request stalls the whole system |
| Per flow ID | Users in the same flow block one another | Unnecessary when executions are independent |
| Per execution | Only requests for the same execution contend | Usually the right scope for mutable state |
| Per snapshot | May allow certain different continuations | Requires clear understanding of semantics and side effects |
| Per business resource | Protects specific bookings/inventory | Belongs in service/database, independent of flow locks |

`FlowExecutionLock` is designed to protect executions. Business locks belong in the data service/repository.

### 11.1. Avoid a Global `synchronized` Across All Requests

Inappropriate example:

~~~java
public synchronized Event handle(RequestContext context) {
    return bookingService.reserve(context);
}
~~~

A `synchronized` method on a singleton bean serializes every request passing through that bean, even for completely independent executions. It kills parallelism and provides zero protection across other nodes.

Never add `synchronized` as a substitute for `FlowExecutionLock` or transactions. If a bean holds shared mutable state, redesign the bean's state scope and concurrency model.

## 12. Deadlocks and Lock Acquisition Order

One request might acquire the execution lock and then call a service that acquires a database row lock. Another thread might hold a database lock and call back into the same flow execution. If lock ordering is inconsistent, deadlock becomes possible.

~~~mermaid
flowchart TD
    A["Thread 1"] --> B["Holds execution lock"]
    B --> C["Waits for database lock"]
    D["Thread 2"] --> E["Holds database lock"]
    E --> F["Waits for execution lock"]
    C -.-> G["Deadlock cycle"]
    F -.-> G
~~~

This illustrates lock ordering across two layers. Avoid:

- Calling back into a flow from callbacks while holding a transaction/DB lock.
- Keeping a database transaction open while waiting on a remote service.
- Acquiring locks in different orders across different code paths.
- Using `synchronized` in a service and then calling back into the flow executor.

### 12.1. Rules to Reduce Deadlocks

1. Define a consistent lock ordering across execution, application, and database layers.
2. Keep transactions short.
3. Never perform long network I/O while holding a DB lock.
4. Never call back into the flow executor from inside a critical section unnecessarily.
5. Configure timeouts and logging for lock/database waits.
6. When deadlocks occur, retry transactions with bounded retries if the operation is idempotent.

A database may detect deadlocks automatically and roll back one transaction. That does not mean `FlowExecutionLock` automatically restores business state; actions must handle errors and services must ensure safe retries.

## 13. Lock Timeouts and Responses Under High Contention

If multiple requests target one execution, waiting requests experience higher latency. If locks have timeouts, requests may fail to acquire the lock in time.

Do not:

- Expose stack traces to users.
- Automatically create a new execution for the same operation.
- Retry infinitely or immediately without delay.
- Bypass the lock and mutate the execution directly.

Do:

- Record contention/wait durations.
- Return a retryable response appropriate to the web integration.
- Use backoff with jitter on the client when retries are allowed.
- Ensure retries preserve the original idempotency key.
- Cap the maximum number of retries.
- Check whether the first request already completed the business operation before allowing resubmission.

### 13.1. Do Not Confuse Lock Timeouts with Business Outcomes

A lock timeout means the request failed to acquire execution access within the configured time. It does not mean the booking sold out, payment failed, or the user lacks permissions.

Keep error categories distinct:

- Execution lock contention/timeout.
- Repository unavailable.
- Domain rejection.
- Database transaction timeout.
- Remote service timeout.

Each category requires different retry and user-response handling.

## 14. Rules for Implementing Custom Repositories or Custom Locks

Most applications should use Web Flow's built-in repository/lock implementations. When customization is required, adhere strictly to the contract.

A custom lock must ensure:

- Two requests for the same execution receive the exact same coordination primitive.
- Independent executions never accidentally share a lock.
- `acquire` has clear semantics under contention.
- `release` is always called after processing.
- Exceptions never leave the lock permanently stuck.
- Thread interruption/timeouts are handled if supported by the API.
- Multiple nodes share a coordination mechanism when the repository is shared.
- Never use a newly instantiated object lock per request, as two requests will not share the same monitor.

### 14.1. Anti-Pattern: Creating a New Lock per Call

~~~java
public void handle(String executionId) {
    Object lock = new Object();
    synchronized (lock) {
        process(executionId);
    }
}
~~~

Each request creates a distinct object, so threads never synchronize with one another. This is a meaningless local lock with respect to other requests.

### 14.2. Anti-Pattern: Lock Map Without Cleanup

A self-managed `ConcurrentHashMap<ExecutionId, Lock>` can grow unboundedly without a lifecycle/cleanup strategy. Deleting a lock entry while another thread is still waiting can also produce two distinct locks for the same execution.

Do not build your own lock registry when the repository framework already provides one. If you must build one, design atomic lifecycles, reference counting/leases, and test thoroughly under contention.

## 15. Observability: Measuring Contention and Impact

Looking only at requests per second cannot tell whether execution locks are causing bottlenecks. Monitor these signals:

| Metric | Meaning |
| --- | --- |
| Lock wait duration | Time spent waiting to acquire the lock |
| Lock hold duration | Time the lock was held |
| Lock acquisition timeout count | Number of failed lock acquisitions |
| Concurrent request count per execution | Concurrent requests targeting the same execution |
| Flow request latency | Overall Web Flow request latency |
| Repository read/write latency | Time to restore/save snapshots |
| Action duration | Action processing time inside the critical section |
| Duplicate business request count | Times an idempotency key was replayed |

### 15.1. Log by Execution Without Exposing Keys

Logs can record:

~~~text
flowId=booking
stateId=reserve
lockResult=acquired
lockWaitMs=18
lockHoldMs=74
correlationId=...
requestOutcome=booked
~~~

This is an illustrative format. Never put raw execution keys or personal data into metric labels. Use a controlled observable hash/ID when log correlation is needed.

### 15.2. Measure p95/p99

Lock contention typically appears in tail latency before visibly impacting average latency. Track p95/p99 for:

- Lock wait.
- Lock hold.
- Flow requests.
- Actions/services.
- Repository snapshots.

If lock wait rises alongside action duration, find the action holding the execution lock too long. If lock wait is high while actions are short, clients may be firing duplicate requests or lock granularity may be too broad.

## 16. Testing Concurrency

A concurrency test should verify both execution consistency and business uniqueness.

### 16.1. Testing Two Requests on the Same Execution

Pseudocode:

~~~text
execution = startFlow("booking")
execution = moveTo(execution, "review")
key = currentExecutionKey(execution)

barrier = new CyclicBarrier(2)

thread1:
    barrier.await()
    submit(key, event="confirm")

thread2:
    barrier.await()
    submit(key, event="confirm")

await both requests

assert execution is consistent
assert no unhandled concurrent mutation
assert reservation count for requestId == 1
~~~

This is pseudocode, not runnable Java test code verbatim. Real tests should use servlet/Web Flow integration with a real repository or corresponding test implementation.

### 16.2. Testing Independent Executions

Initialize two executions A and B:

~~~text
request A1 -> execution A
request B1 -> execution B
~~~

Verify that request B does not wait on a global lock held by request A, unless the architecture has a shared resource that explicitly requires serialization.

### 16.3. Testing Exceptions Inside the Lock Region

Force an action to throw an exception while processing a request:

- The request ends according to the exception policy.
- The lock is released.
- Subsequent requests can resume or receive an error per repository policy.
- The execution is not left permanently locked.
- The cause chain is still recorded.

### 16.4. Multi-Node Testing

In a multi-instance deployment:

1. Route the first request of an execution to Node A.
2. Send a concurrent/subsequent request to Node B.
3. Verify the repository and lock coordination prevent two nodes from illegally mutating the execution.
4. Simulate Node A restarting mid-request.
5. Verify lock lease/recovery and business outcome.

This test requires a production-like environment; single-JVM tests do not prove distributed locking.

## 17. Diagnosing Errors When Multiple Requests Share an Execution

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Second request waits a long time | First request holds lock too long | Measure lock wait/hold and action duration |
| Invalid event after double-click | First request already transitioned state | Check snapshot/current state and event |
| Booking created twice | Service lacks idempotency | Check request ID and unique constraints |
| Inconsistent state/snapshot | Broken custom repository/lock | Check lock identity and save semantics |
| Fails only across multiple nodes | Lock is JVM-scoped only | Check repository and distributed coordination |
| Lock not released after exception | Custom code missing `finally`/cleanup | Inspect lifecycle and exception paths |
| All flows slow down when one action slows | Global lock or synchronized singleton | Check lock granularity |
| Database deadlock | Inconsistent lock/transaction ordering | Inspect DB deadlock graph and transaction traces |
| Retry creates new side effect | Execution lock confused with idempotency | Guard service using business request ID |

### 17.1. Investigation Order

1. Identify flow ID and execution identity from safe logs.
2. Identify repository implementation and snapshot strategy.
3. Determine whether both requests targeted the same execution or merely the same Flow ID.
4. Measure lock wait/hold durations and action duration.
5. Inspect events and states before/after each request.
6. Check transactions, request IDs, and side effects.
7. If multi-node, verify whether locks are shared across nodes.
8. Verify exception paths release locks.
9. Write a reproducer test firing two concurrent requests.

Never log the entire execution object or `flowScope` for debugging; it may contain personal information and tokens.

## 18. Hands-On Exercise: Two Tabs Confirming the Same Booking

A booking flow has states:

~~~text
chooseSlot → contact → review → reserve → completed
~~~

The user opens `review` in two tabs. Both tabs send the `confirm` event almost simultaneously. The application occasionally creates two bookings.

**Requirements:**

1. Diagram the flow of two requests resuming one execution simultaneously.
2. Explain the role of `FlowExecutionLock` and the repository in protecting mutable state.
3. Identify the lock scope: execution, snapshot, or another scope per the actual repository.
4. Analyze what happens when the second request runs after the first request.
5. Design a stable request ID/idempotency key for a booking intent.
6. Add a unique constraint or idempotency record to prevent duplicate writes.
7. Test two concurrent requests using a barrier/latch.
8. Test an exception thrown while holding the lock and verify lock release.
9. Measure lock wait, hold duration, and action duration.
10. If running across multiple nodes, describe the required repository/lock coordination.
11. Verify browser Back using an old snapshot does not recreate the booking.
12. Write an appropriate response for lock contention or indeterminate write results.

**Expected Results Table:**

| Scenario | Outcome |
| --- | --- |
| Two requests for the same execution arrive concurrently | State is protected from concurrent mutation |
| Two requests share the same business request ID | Only one booking is created |
| Two independent executions | Can execute in parallel |
| Action throws an exception | Lock is released per contract |
| Request hits another node | Repository/locks coordinate properly across the cluster |
| Timeout after commit | Reconciles and returns the already created booking |

**Acceptance criteria:** an execution is never mutated by two threads simultaneously; independent executions are not needlessly serialized; no duplicate bookings occur; locks release even on exceptions; multi-node deployments have genuine coordination.

## 19. Summary and Self-Check Questions

Spring Web Flow must control concurrent access to the same `FlowExecution` because an execution holds mutable state and scopes. **FlowExecutionLock** and the repository collaborate to guard execution resumption. The lock only solves execution-access synchronization within the implementation's scope; it does not replace transactions, database constraints, idempotency, or distributed locks for shared resources.

When double-clicks, AJAX, or multiple tabs send requests to the same execution, the framework must serialize operations on that execution. The second request may still be processed afterward depending on the repository/snapshot strategy; therefore services must prevent duplicate side effects using request IDs/idempotency. Keep critical sections short, avoid slow calls inside them, ensure release on exceptions, and verify coordination in multi-node environments.

**Self-check questions:**

1. Why do two requests with the same Flow ID not necessarily target the same `FlowExecution`?
2. What objects/state does `FlowExecutionLock` protect?
3. Why must the lock be acquired during request processing rather than held throughout user form input time?
4. Why can a double-click still create duplicate side effects even when the execution lock serializes requests?
5. How does an execution key differ from an idempotency key?
6. Why can `synchronized` on a singleton service bottleneck independent executions?
7. Does an in-memory lock protect an execution when requests hit two different nodes?
8. What must be done to prevent locks from staying held after an exception?
9. How does lock contention differ from database deadlocks and domain rejections?
10. Which tests prove that execution locking, idempotency, and distributed coordination work properly?
