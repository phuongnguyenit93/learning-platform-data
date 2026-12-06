# Execution Locking on Resume and Handling Concurrent Requests

*Chapter: Execution Storage · Module: SPRING_WEB_FLOW*

A flow execution is typically resumed across multiple HTTP requests. The browser sends a flow execution key so Spring Web Flow can look up the running state, handle an event, and transition to the next state. In practice, the same execution can receive multiple nearly simultaneous requests: a user double-clicks a button, opens the same workflow in two tabs, the browser resends a request after a timeout, or a proxy retries a request whose response was lost.

If two requests read and mutate an execution simultaneously without coordination, they can lose updates, run actions twice, or leave inconsistent state. Execution locking serializes the processing that accesses a given execution's state. However, this lock only resolves contention on flow state within the repository's scope and implementation; it does not automatically guarantee a business operation runs only once, does not replace database transactions, and does not synchronize arbitrary external resources.

The SPRING_WEB_FLOW module focuses on modeling web journeys through states, events, transitions, and subflows, while practicing scope and session management, Spring MVC integration, testing, and error recovery. This lesson explains why locking is needed when resuming an execution, how concurrent requests are handled, lock limitations in multi-node environments, and how to combine locking with idempotency and transactions.

After this lesson, you will be able to:

- Describe the lifecycle of a request resuming a flow execution.
- Identify race conditions when multiple requests share an execution key.
- Explain the purpose of execution-scoped locking and critical sections.
- Distinguish execution locks from transactions, business-data locks, and idempotency.
- Handle double submissions, multiple tabs, retries, and stale execution keys.
- Evaluate how locking behaves when the application runs across multiple nodes.
- Design tests for concurrent requests and contention scenarios.

## 1. Execution Keys and Resuming Flows

A flow definition describes states and transitions. A flow execution is one concrete run of that definition, carrying the current state and scoped data. When a flow view is rendered, Spring Web Flow supplies the info needed for the next request to resume that exact execution.

A flow-resumption request typically follows these general steps:

1. The browser sends the URL, execution key, and event to handle.
2. Spring MVC maps the request to `FlowHandlerAdapter`.
3. `FlowExecutor` uses the repository to locate the matching execution.
4. The execution is restored or retrieved according to the storage strategy.
5. The flow handles the event, runs actions, and updates state/scopes.
6. The execution is saved again or given a suitable continuation/key for the next turn.
7. The result returns a view or redirect.

Simplified diagram:

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant MVC as Spring MVC
    participant Executor as FlowExecutor
    participant Repo as Execution Repository
    participant Flow as Flow execution
    Browser->>MVC: Request + execution key + event
    MVC->>Executor: Resume execution
    Executor->>Repo: Find and lock execution
    Repo-->>Executor: Resumable execution
    Executor->>Flow: Process event and actions
    Flow-->>Executor: New state and data
    Executor->>Repo: Save execution/continuation
    Executor->>Repo: Release lock
    Executor-->>MVC: View or redirect
    MVC-->>Browser: HTTP response
~~~

An execution key is an identifier used to find an execution or continuation in the repository. It is neither a database lock nor proof that the user has permission to act. Every request must still pass appropriate authentication and authorization checks.

## 2. Race Condition When Two Requests Resume One Execution Simultaneously

Suppose a user is at the `review` state and sends the `confirm` event. Because of a double click, the browser sends two requests A and B almost simultaneously. If both requests read the same stale state, both may see `review` and both may invoke the order-confirmation service.

An uncoordinated scenario:

~~~text
Initial execution: state = review, order = draft

Request A                         Request B
----------                        ----------
Read execution at review
                                  Read execution at review
Run confirmOrder()
                                  Run confirmOrder()
Save state = completed
                                  Save state = completed

Possible outcomes:
- Service creates two orders or sends two payment requests.
- One update overwrites the other.
- Logs and business data do not reflect the actual user intent.
~~~

This is a race condition: the outcome depends on how operations interleave. Even if each request runs fine in isolation, concurrent execution can still break correctness.

Common causes:

- The user double-clicks the submit button or hits Enter multiple times.
- JavaScript resends the request when a response takes too long.
- Two tabs hold the same URL or execution key.
- The browser replays a request after an unstable network drop.
- A reverse proxy or client retries a request with an ambiguous outcome.
- Two app nodes receive concurrent requests for a shared execution.

Never assume a single user produces only one request at a time. UI code can disable the submit button after the first click for better UX, yet that is strictly client-side; the server must still handle contention.

## 3. What Does an Execution Lock Protect?

An execution lock provides mutual exclusion when accessing or resuming the same execution during a processing window. While request A holds the lock, request B must wait, fail fast, or follow the repository's contention policy. The goal is to prevent two concurrent requests from mutating the same mutable flow state at once.

With an exclusive lock, the high-level flow looks like this:

~~~mermaid
flowchart TD
    A[Requests A and B arrive together] --> B[Look up execution lock]
    B --> C{Which request acquires the lock?}
    C -->|A| D[A reads execution]
    D --> E[A processes event and saves state]
    E --> F[A releases lock]
    F --> G[B proceeds or follows contention policy]
    G --> H[Read appropriate state/continuation]
    H --> I{Event still valid?}
    I -->|Yes| J[Continue processing]
    I -->|No| K[Return error or prompt reload]
~~~

The lock must match the exact execution scope protected by the repository. A global lock across all flows would force unrelated users to queue behind one another and cripple concurrency. Per-execution locking allows two independent executions to run in parallel while coordinating requests contending for the same execution.

The lock is normally held only while the repository/executor fetches, restores, processes, and saves the execution. It must never remain held while the user reads the screen and thinks. If a user takes 10 minutes to fill out a form, the application does not hold a mutex for 10 minutes; the lock only guards request processing when an event arrives.

In Spring Web Flow, the repository and flow executor coordinate the execution lifecycle. Exact lock mechanics depend on the repository implementation and configuration. Implementations may use in-memory locks, synchronized stores, or other strategies. When replacing the default repository with a custom implementation, verify the locking contract and ensure locks are released on exceptions.

## 4. Critical Section and Lock Lifecycle

The critical section is the sequence of operations that must be protected so two requests cannot concurrently update execution state. A general lifecycle:

1. Receive the execution key from the request.
2. Acquire the corresponding lock according to repository policy.
3. Read or restore the execution once safe access is obtained.
4. Apply the event, execute actions, and update scopes.
5. Save the updated execution or new continuation.
6. Release the lock on every exit path, including exceptions.

Conceptual pseudocode:

~~~java
// Pseudocode illustrating coordination order, not an API replacing
// Spring Web Flow's FlowExecutor or ExecutionRepository.
lockRegistry.withLock(executionKey, () -> {
    FlowExecution execution = repository.load(executionKey);
    execution.handle(event);
    repository.save(execution);
});
~~~

In application code, do not wrap an extra lock around `FlowExecutor` if the framework already manages locking. Two nested lock layers can introduce deadlocks, long stalls, or ordering bugs. Check your repository implementation and exact version documentation before adding custom synchronization.

Locks must be released in `finally` or an equivalent construct so exceptions never leave an execution permanently locked. If using distributed lease-based locks, account for the lock holder crashing and the lease expiring while an old operation is still running. High-correctness systems may need fencing tokens or version checks to stop a stale lock holder from writing after ownership moved to another node.

## 5. What Happens When the Second Request Has to Wait?

When a second request arrives while the execution is being processed, the repository may wait for the lock, reject immediately, or apply a timeout policy. The exact response depends on the implementation and configuration; never assume every repository waits indefinitely or returns the same HTTP status code.

| Policy | Behavior | Trade-off |
|---|---|---|
| Wait for lock | Second request waits until first releases lock | Simple UX, but increases response latency |
| Wait with timeout | Waits up to a bound then reports contention | Prevents hung requests; needs clear retry guidance |
| Reject immediately | Reports execution is busy or conflicted | Fast response, though user may need to resubmit |
| Optimistic version check | Allows reads, writes only if version unchanged | Higher concurrency, requires handling save conflicts |

If the application defines its own HTTP responses for contention, pick codes and messages per your API contract. For web UIs, show a helpful notice such as "This workflow is currently being processed by another request; please reload before continuing." For APIs, `409 Conflict` can fit state conflicts, while `503 Service Unavailable` can fit temporary resource unavailability. Exact codes must align with clients and adapter handling.

Never automatically replay a data-mutating event simply because a request hit a lock wait timeout. Before retrying, the client or service must know whether the previous attempt already succeeded. When uncertain, reload state or look up the business outcome using a unique request ID.

## 6. Double Submissions and Multiple Tabs

### Double Submissions

When a user clicks a button twice, two requests may carry the same execution key and the same event. The lock stops both requests from mutating the same state concurrently. Once the first request completes, the second request is evaluated against whatever state/continuation the repository allows. If the state already moved past `review`, the `confirm` event may no longer be valid.

Locking alone does not guarantee `confirmOrder` executes only once. If the second request is permitted to resume via another continuation or the client retries a business command at another endpoint, side effects can still repeat. Confirmation operations therefore require business-layer idempotency.

### Multiple Tabs

Two tabs may hold the same execution key or different continuation keys from the same conversation. Behavior depends on how the repository stores executions and continuations. Some snapshot strategies allow each tab to resume from an older continuation; others detect an expired or invalidated key.

Therefore, do not assume execution locks always force the second tab to see the latest state. Locks serialize the critical section guarded by the repository; continuation semantics determine whether an old key is restored, rejected, or treated as a valid branch.

UI and business design should consider:

- Showing a warning when a user opens a draft already being edited elsewhere.
- Using a `version` or `updatedAt` field to detect stale draft edits.
- On conflict, prompting to reload or compare changes rather than silently overwriting.
- Not treating flow scope as the authoritative source for long-lived business state.
- Checking authorization and record state in the service immediately before writing.

If two tabs are allowed to work independently, launch two separate executions and use versioned updates in persistence. If two tabs must edit a single shared draft, define clear rules for edit takeover, conflicts, and cancellation.

## 7. Execution Locks Do Not Replace Transactions and Idempotency

These mechanisms solve distinct problems:

| Mechanism | What Does It Protect? | Scope |
|---|---|---|
| Execution lock | Prevents concurrent state processing on the same flow execution per repository policy | Flow execution / repository |
| Database transaction | Ensures a group of data operations obeys configured atomicity and isolation | One or more operations in a database |
| Idempotency key | Recognizes a repeated business request and returns the recorded outcome | One business operation or API call |
| Optimistic locking / version | Detects data modified since it was read | Business record or aggregate |

For example, a flow holds its lock while handling `confirm`, yet the service calls an external payment gateway. A database transaction cannot automatically roll back a charge already accepted by the gateway. If a request times out and the user retries, execution locking cannot prevent double payment if the call arrives via another path or restores a separate continuation.

Services should pass a stable idempotency key for payment requests, store the processed outcome, and return that same outcome on duplicate keys. Database transactions should record the order status and request ID atomically. If events must be published after commit, consider a transactional outbox so messages are not lost if the app crashes between commit and publish.

Nor does an execution lock prevent two different executions from updating the same order record simultaneously. That requires business/database-level locking or versioning. For instance, two independent flows editing the same order must check the order's version before saving.

## 8. Multiple Nodes and Distributed Locking

In a single-node deployment, an in-process lock can coordinate requests hitting that node. Across multiple nodes, each JVM has its own memory and local locks. If two requests for the same execution land on two nodes, node A's local lock does not stop node B from processing.

Sticky sessions reduce the chance of same-session requests hitting different nodes, but are not a synchronization guarantee. Nodes can crash, load balancers can reroute, and clients can open multiple connections.

Multi-node deployments must coordinate both execution storage and concurrency:

- The execution repository must expose state visible across nodes under the chosen consistency model.
- Locking must span across nodes if using exclusive locks.
- Alternatively, the repository needs optimistic concurrency/versioning to catch competing writes.
- Lock acquisition, execution loading, and writing the new version must be coordinated atomically by design.
- If a node crashes abruptly, locks must not stay held forever; leases/timeouts and recovery must be tested.
- Once a lock expires, stale work must not overwrite newer data.

Simply moving execution storage to a database or Redis does not automatically give you correct distributed locking. Storing state in one place and coordinating write ownership are two separate requirements. Read your repository implementation's docs and test two nodes receiving the same execution concurrently.

## 9. Lock Hold Time and Performance

Overly broad or long-held locks hurt throughput. An action calling a slow external service keeps competing requests waiting even though most of that wait isn't touching execution state. Keep critical sections short and bound execution times.

Helpful practices:

- Avoid long background jobs inside flow-continuation requests when they can be offloaded asynchronously.
- Set timeouts on network calls and database queries.
- Never wait for user input or external callbacks while holding a lock.
- Avoid expensive service calls before checking whether the event/state is valid.
- Monitor lock wait time, lock hold duration, and timeout counts.
- Use queues or dedicated status-tracked jobs for slow work; keep only the job ID and display status in the flow.

Never "optimize" by releasing the lock before the execution has been safely saved. Releasing early lets another request read partial state or overwrite uncommitted results.

## 10. Handling Stale Execution Keys and Repeated Requests

After a request finishes, the key rendered in the view may represent a new continuation. A request submitting an older key may find it invalid, evicted, or still pointing to a retained snapshot. Exact behavior depends on the repository strategy and continuation limits.

The application must distinguish:

- **Execution missing or expired:** guide the user to restart or recover a draft per policy.
- **Conflicting request because execution is busy:** instruct to wait/reload or return conflict.
- **Invalid event for current state:** do not run actions; display an appropriate response.
- **Business request already completed:** return the stored result if the same idempotency key is presented.
- **Unauthorized user:** deny according to security policy without leaking execution details.

Avoid turning every case into an HTTP 500 error. Responses should help clients know whether to reload, start fresh, or contact support. For POST requests, pair with suitable redirect/PRG behavior so browser refreshes do not re-trigger unintended writes.

## 11. Observing and Diagnosing Contention

When users report flows jumping backward, submitting orders twice, or intermittently throwing execution errors, logs must be clear enough to reconstruct request order.

Log details such as:

- HTTP request correlation ID.
- Flow ID and state ID at event receipt.
- A masked or hashed execution identifier per security policy.
- Event name, start/end timestamps, and processing outcome.
- Lock wait time, hold time, and conflict/timeout type.
- Handling node and data version if applicable.
- Partially masked business/idempotency key when correlation is needed.

Never log raw execution keys, session tokens, credentials, or entire flow scopes. Never log personal or payment data just to debug race conditions.

Useful metrics include concurrent requests per execution, lock timeout rate, high-percentile lock wait times, stale-key counts, and side effects deduplicated by idempotency. These metrics separate lock contention from logic bugs or network failures.

## 12. Testing Concurrent Request Handling

Concurrency tests must induce controlled interleaving rather than firing two requests sequentially. Use latches/barriers in tests so two threads attempt to resume the same execution simultaneously, then inspect repository and service outcomes.

Suggested test matrix:

| Scenario | Expectation to Verify |
|---|---|
| Two requests, same execution key, same event | No unauthorized concurrent state mutations |
| Two requests, same key, different events | No lost updates; second event is evaluated against valid state/continuation |
| Two different execution keys | Can proceed in parallel if no shared resource contention |
| Second request exceeds lock timeout | Returns intelligible, recoverable contention response |
| Exception while holding lock | Lock is released; subsequent requests do not hang forever |
| Two tabs using old continuation | Matches repository strategy; never silently overwrites data |
| Two nodes receiving same execution | Distributed synchronization prevents competing updates |
| Retry after write-operation timeout | Idempotency prevents duplicate side effects |
| Two executions modifying same record | Versioning/optimistic locking catches data-layer conflicts |

Beyond final state, assert how many times services ran, how many records were created, how many messages were emitted, transaction status, and whether locks released on both success and exception paths.

A test checking only that two requests returned HTTP 200 is insufficient. Prove final data correctness and verify side effects follow your designed policy.

## 13. Common Design Mistakes

| Practice | Consequence | Correction |
|---|---|---|
| Assuming one user sends one request at a time | Double submits and retries trigger races | Guard execution on server and add business idempotency |
| Adding a global lock around all flows | Unrelated executions block one another | Scope locks per execution |
| Holding locks while users fill out forms | Exhausts resources and blocks requests | Lock only during request processing |
| Adding custom locks over framework-managed locking | Deadlocks or overlapping locks | Inspect repository/executor before adding synchronization |
| Thinking execution locks replace transactions | Database writes can still partially commit | Wrap persistence in transactions |
| Thinking execution locks guard all endpoints | Other endpoints or executions can still write the same record | Enforce versioning/business locks in data layer |
| Relying on sticky sessions as distributed locks | Failover/rerouting allows competing writes | Use cluster-scoped repository and synchronization |
| Blindly retrying after timeout | Causes duplicate side effects | Query outcome and pass idempotency keys |
| Skipping exception tests under locks | Locks may leak unreleased | Test `finally`/cleanup and lock timeouts |

## 14. Design and Operations Process

When deploying execution storage with concurrent request handling, follow this sequence:

1. Identify the repository in use and how it stores executions, conversations, and continuations.
2. Identify whether locks apply per execution key or another scope, and when locks are acquired/released.
3. Define behavior when a second request arrives: wait, timeout, conflict, or optimistic version check.
4. Check both single-node and multi-node deployments; never assume shared storage automatically provides distributed locking.
5. Separate business side effects from execution-lock assumptions; add transactions and idempotency.
6. Define policies for multiple tabs, stale continuations, expired executions, and retries.
7. Set timeouts, logging, and monitoring for lock wait/hold durations.
8. Test with multiple threads and multiple nodes across both success and exception paths.

During review, ensure you can answer: where are two requests sharing an execution key coordinated, what response does the second request get, what state is saved, and how do you prove side effects do not repeat? If running multi-node, also explain which mechanism shares locks and versions.

## Conclusion

Locking on execution resumption protects flow state from competing requests inside the same processing window. It is especially vital when users double-click, open multiple tabs, or clients retry. The repository and executor coordinate loading, processing, and saving executions according to the chosen implementation strategy.

An execution lock only protects the execution scope it manages. Transactions protect data operations; idempotency protects repeated business requests; optimistic locking catches concurrent record updates. In multi-node environments, synchronization must span the cluster or enforce proper version checks. Combining these protection layers and testing concurrency thoroughly ensures flows resume reliably without lost updates or duplicate side effects.
