# Rolling Back Resources When Initialization Partially Succeeds

## 1. Why Is Rollback Needed When Initialization Fails?

A runtime application often has to create multiple resources before it can accept requests: thread pools, connection pools, clients to external services, listening sockets, message broker consumers, caches, and buffers. These steps have dependency relationships and do not always succeed together.

For example, an application creates a thread pool and opens a database connection, but when registering the consumer the broker does not respond. If initialization stops at that error without reclaiming the already created resources, the process may retain threads, sockets, and connections even though the service is not ready. If a restart mechanism keeps creating new resources, the number of retained resources can grow after each attempt.

Rollback is the process of undoing resources and state created during an incomplete initialization attempt. The goal is to return the component to a clean state that can safely retry or stop. Rollback must handle both the case where a resource creation step fails mid-way and the case where creation succeeds but a subsequent step fails.

Good rollback management must answer four questions:

- Which resources have been successfully created and who owns them?
- Which resources depend on other resources, and therefore in what order must they be closed?
- If a cleanup operation also fails, will the remaining resources continue to be reclaimed?
- When does ownership transfer from the initialization procedure to the active runtime component?

## 2. Staged Initialization Model

Application initialization should not be treated as a single command. Split it into stages with clearly identifiable outcomes and ownership.

1. **Preparation:** read configuration, validate parameters, verify bounds, and construct immutable configuration objects.
2. **Allocation:** create required resources such as executors, clients, pools, files, or sockets.
3. **Connection and configuration:** open connections, register listeners, create subscriptions, or load initial data.
4. **Readiness verification:** verify dependencies, validate settings, and confirm components can operate.
5. **Activation:** publish the component for incoming requests or tasks and transition to the ready state.

If an error occurs before the activation stage, the resources belonging to that initialization attempt must be reclaimed. Publish the object only after all mandatory steps succeed. If a request can observe a service while the service is still initializing, the request may call into unassigned fields or unready dependencies.

A flow can be represented as follows:

```mermaid
flowchart TD
    A[NEW] --> B[INITIALIZING]
    B --> C[Prepare and allocate resources]
    C --> D{All mandatory steps succeed?}
    D -->|Yes| E[READY: publish service]
    D -->|No| F[ROLLING_BACK]
    F --> G[Reclaim in reverse order]
    G --> H{Cleanup complete?}
    H -->|Yes| I[FAILED or NEW if retry allowed]
    H -->|No| L[CLEANUP_FAILED: requires further handling]
    E --> J[STOPPING]
    J --> K[Close resources]
    K --> M[STOPPED]
```

`FAILED` and `STOPPED` have different meanings. `FAILED` indicates an incomplete initialization attempt; `STOPPED` indicates a component that was previously running or was asked to stop and completed its closing procedure. Policy on whether retries are allowed after `FAILED` must be explicitly defined.

## 3. Recording Ownership Immediately Upon Allocation

The most important principle is to register cleanup responsibility immediately after a resource is successfully created. Do not wait until the entire application finishes initializing before building the list of resources to close.

Suppose the resource creation steps are:

```text
Create worker pool
    -> Create database client
        -> Create message consumer
            -> Register subscription
                -> Activate service
```

If the consumer depends on the database client and worker pool, the appropriate closing order is usually:

```text
Close message consumer
    -> Close database client
        -> Stop worker pool
```

In general, if A is created before B and B needs A to operate, create A before B and close B before A. This is the reverse order of allocation, similar to how `try-with-resources` blocks close in reverse order when exiting scope.

For some independent resources, closing order may not matter. Still, a deterministic order makes error investigation and testing more predictable. When there is a complex dependency graph, close in reverse topological order of the graph rather than relying on arbitrary ordering.

### 3.1. Distinguishing resource creation from ownership transfer

A resource may be created during initialization before belonging to the running service. The initialization procedure temporarily holds rollback responsibility until the service is completely constructed and assumes ownership.

Safe sequence:

1. Create the resource.
2. Register the resource in the rollback scope.
3. Use the resource to complete subsequent initialization steps.
4. Successfully construct the runtime object that will own the resources.
5. Explicitly transfer ownership via a scope commit operation.

If step 4 fails, the scope still owns the resources and must close them. If step 5 succeeds, the rollback scope must no longer close the resources; the new service becomes the owner and assumes shutdown responsibility.

Never let both the rollback scope and the service close the same resource. Two owners can cause double closes, shutdown errors, or release of a resource currently in use.

## 4. Using a Cleanup Stack for Reverse-Order Rollback

When the number of resources varies by configuration or initialization branch, a cleanup stack records each resource as soon as it is allocated. The stack operates on a last-in, first-out (LIFO) basis.

The example below illustrates a scope managing resources that implement `AutoCloseable`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

final class RollbackStack implements AutoCloseable {
    private final Deque<AutoCloseable> acquired = new ArrayDeque<>();
    private boolean committed;

    <T extends AutoCloseable> T own(T resource) {
        acquired.push(Objects.requireNonNull(resource));
        return resource;
    }

    void commit() {
        committed = true;
        acquired.clear();
    }

    @Override
    public void close() throws Exception {
        if (committed) {
            return;
        }

        Throwable failure = null;
        while (!acquired.isEmpty()) {
            try {
                acquired.pop().close();
            } catch (Exception | Error cleanupError) {
                if (failure == null) {
                    failure = cleanupError;
                } else {
                    failure.addSuppressed(cleanupError);
                }
            }
        }

        if (failure instanceof Exception) {
            throw (Exception) failure;
        }
        if (failure instanceof Error) {
            throw (Error) failure;
        }
    }
}
```

Example usage of the scope in a factory:

```java
static RuntimeService start(RuntimeConfig config) throws Exception {
    try (RollbackStack rollback = new RollbackStack()) {
        WorkerPool workers = rollback.own(WorkerPool.create(config));
        DatabaseClient database = rollback.own(DatabaseClient.connect(config));
        MessageConsumer consumer = rollback.own(
                MessageConsumer.create(database, config.topic()));

        consumer.validateSubscription();
        RuntimeService service = new RuntimeService(workers, database, consumer);

        // Transfer ownership only after the service has been completely created.
        rollback.commit();
        return service;
    }
}
```

In this example, `WorkerPool`, `DatabaseClient`, and `MessageConsumer` must implement `AutoCloseable`, and their creation must follow cleanup contracts. If `DatabaseClient.connect()` fails before returning an object, the `connect()` factory itself must close sockets or handles created internally. The outer scope can only manage resources that were returned and registered successfully.

If `MessageConsumer.create()` succeeds but `validateSubscription()` fails, the scope will close the consumer, database client, and then worker pool. If constructing `RuntimeService` fails, the scope has not committed yet, so rollback still runs. If creation succeeds and commits, the service takes ownership of the three resources and must close them on shutdown.

`RollbackStack` in the example intentionally continues closing remaining resources when one `close()` throws an error; the first cleanup error is thrown and subsequent errors are attached as suppressed exceptions. In production code, clearly specify how severe cleanup errors are handled and ensure `commit()` is called exactly once after ownership transfer completes.

### 4.1. When to use `try-with-resources` directly?

If the number of resources is fixed and the initialization structure is simple, `try-with-resources` is usually easier to read than a custom cleanup stack:

```java
try (InputStream input = openConfiguration();
     TemporaryFile temporary = createTemporaryFile()) {
    validateAndPrepare(input, temporary);
}
```

Upon exiting the block, Java closes resources in the reverse order of declaration. If the block body throws an exception and closing also throws an exception, the exception from closing is recorded as a suppressed exception so the original error is not lost.

A cleanup stack is suitable when the resource count is only known at runtime, there are multiple initialization branches, or ownership must transfer to another object after completion. Avoid building an overly complex rollback framework for a small fixed set of resources.

## 5. Handling Errors Directly Inside Resource-Creating Factories

Application-level rollback does not replace the responsibility of a resource-creating factory. A factory may perform several internal steps before returning a result: opening a socket, authenticating, negotiating a protocol, and registering a session. If an intermediate step fails, the factory must reclaim whatever it created before throwing an error to the caller.

Principle example:

```java
static ConnectedClient connect(Endpoint endpoint) throws IOException {
    Socket socket = new Socket();
    try {
        socket.connect(endpoint.address(), 2_000);
        performHandshake(socket);
        return new ConnectedClient(socket);
    } catch (IOException | RuntimeException | Error failure) {
        try {
            socket.close();
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
```

The factory transfers the socket to `ConnectedClient` only when the handshake completes. Prior to that point, the factory owns the socket and must close it if an error occurs. After returning successfully, the caller can register `ConnectedClient` in the rollback scope.

Design factories so that either the returned object is in a valid state, or the factory performs complete cleanup before reporting failure. Never return a “half-alive” object and force every caller to guess which fields were initialized.

## 6. Cleanup Can Fail: Preserve the Original Error and Keep Reclaiming

Rollback is itself a sequence of operations that can encounter errors. For example, closing a consumer may time out, closing a client may hit a network error, and stopping an executor may not finish within the wait time. If the first cleanup throws an exception and the procedure stops immediately, subsequent resources remain held.

Handling rules:

- Attempt to reclaim every registered resource, even when one cleanup operation fails.
- Preserve the exception that caused the initialization failure as the primary cause.
- Attach cleanup errors to the primary exception as suppressed exceptions or record them in a clearly linked error structure.
- Log resource name, stage, cleanup duration, and outcome.
- Do not mark rollback successful if resources remain whose reclamation has not been confirmed.

Example preserving the original error:

```java
try {
    initializeRuntime();
} catch (Exception startupFailure) {
    try {
        rollbackResources();
    } catch (Exception cleanupFailure) {
        startupFailure.addSuppressed(cleanupFailure);
    }
    throw startupFailure;
}
```

The snippet illustrates preserving the startup error. `rollbackResources()` itself must still attempt to close all of its resources rather than stopping at the first cleanup failure.

### 6.1. Bounded-time shutdown

Some resources need time to stop in an orderly fashion. For instance, an executor may need to finish running tasks; a consumer may need to stop receiving messages and acknowledge in-flight messages. Set finite wait times for each shutdown phase.

For `ExecutorService`, the procedure typically consists of:

1. Call `shutdown()` to reject new work.
2. Wait for a finite duration with `awaitTermination()`.
3. If time expires, call `shutdownNow()` to request stopping remaining work.
4. Wait an additional bounded duration and record if the executor still has not terminated.

Do not block startup or shutdown threads indefinitely on a failing dependency. Cleanup timeouts allow the process to continue stopping, though a timeout does not prove remote resources were freed. Distinguish “close request sent” from “close confirmed”.

## 7. Local Resource Rollback and Undoing External Side Effects

Closing files, sockets, or thread pools within the same process can usually be done directly. However, an initialization step may create side effects in external systems: registering a consumer, creating a queue, provisioning cloud resources, registering a lease, writing a coordination record, or creating a remote subscription.

External side effects cannot always be rolled back atomically. For instance, a client sends a command to create a subscription but times out before receiving a response. The client does not know whether the server created the subscription or not. If it simply assumes the command failed and ignores it, the subscription may be left behind. If it blindly sends a delete command, it might delete a subscription in use by another instance.

For external side effects, compensation design is required:

- Use stable identifiers or idempotency keys for resources created by an initialization attempt.
- Record the identifier and owner before or immediately upon confirmation of creation.
- Design delete/deregister operations to be idempotent: repeated calls do not corrupt valid state.
- Check ownership before deleting shared resources.
- If the operation outcome is unknown due to timeout, query state from the target system before deciding on compensation.
- Have TTLs, leases, or a reconciliation process to clean up orphaned resources when a process is killed abruptly.

Do not delete committed business data simply because another startup step failed. Runtime resource rollback and business compensation are two distinct problems. For irreversible side effects, design business compensation workflows and persist state so recovery can continue after process restart.

## 8. Synchronizing Initialization, Rollback, and Shutdown

A subtle yet serious bug occurs when multiple threads manipulate lifecycle simultaneously. For example, thread A is initializing a client, thread B receives a shutdown command, while thread C requests a startup retry. Without state and synchronization, a resource can be registered after rollback has already run, or closed while another thread just received usage rights.

A simple state machine might consist of:

| State | Meaning | Valid actions |
|---|---|---|
| `NEW` | Not started | Begin initialization |
| `INITIALIZING` | Creating and checking resources | Continue initialization or transition to rollback |
| `READY` | Published, accepting new work | Serve requests/tasks or start shutdown |
| `ROLLING_BACK` | Reclaiming after startup failure | Only continue cleanup, do not accept new work |
| `FAILED` | Initialization failed and cleanup finished | Retry if policy allows |
| `CLEANUP_FAILED` | Resources remain unconfirmed reclaimed | Isolate instance, record remaining resources, and continue reconciliation/cleanup |
| `STOPPING` | Shutting down | Reject new work, reclaim resources |
| `STOPPED` | Stopped | Do not reuse closed instance |

State transitions must be protected by locks, atomic state, or framework lifecycle mechanisms. Only one thread is allowed to perform critical transitions such as `INITIALIZING -> READY` or `READY -> STOPPING`. If shutdown arrives during initialization, the procedure must clearly decide: ask initialization to stop at the next checkpoint and roll back, or finish and then immediately shut down. Never let two threads close the same resource concurrently.

Resources may only be published after initialization completes and the `READY` state is safely established. Request-receiving threads must read state through mechanisms guaranteeing visibility in Java, such as `volatile`, `AtomicReference`, or an appropriate lock. Assigning a plain field and having another thread read it without a happens-before relationship can cause data not to be seen properly.

## 9. Retrying After Rollback

Retrying can help an application overcome transient failures, but is only safe once the previous initialization attempt has ended and resource state is known.

Before retrying:

1. Confirm no initialization or cleanup threads remain running for the old instance.
2. Confirm local resources have been closed or clearly record which resources could not be reclaimed.
3. Check the state of remote side effects if the previous creation result was unknown.
4. Use backoff and jitter to avoid multiple instances retrying concurrently and causing a load spike.
5. Cap retry attempts or transition to a state requiring intervention if failures persist.

Do not reuse an object that entered `FAILED` or `STOPPED` unless the object's contract supports restarting. Usually, creating a new instance with a fresh rollback scope is easier to control. If restarting on the same instance is supported, the state machine and resetting of all fields/resources must be fully defined.

## 10. Testing Rollback via Deliberate Fault Injection

A rollback path is only verified when proven to run correctly at every failure point. Inject faults after each initialization step, rather than testing only the case where everything succeeds.

Example list of fault points:

| Fault injection point | What to verify |
|---|---|
| Reading configuration | No runtime resources created yet |
| Creating worker pool | No half-started threads left behind |
| Connecting to database | Factory's internal sockets/handles are closed if the factory fails |
| Creating consumer | Previously registered resources are closed in reverse order |
| Registering subscription | Consumer is closed and remote subscription is compensated or marked for reconciliation |
| Checking readiness | Service is not published; all startup resources are rolled back |
| Closing one resource | Cleanup continues for remaining resources; error is recorded |
| Shutdown concurrent with startup | No resource is registered after cleanup finishes or closed twice |

Useful assertions:

- Count created and closed resources; after successful rollback, open count must equal 0 for scope-owned resources.
- Verify `close()` call order against dependency relationships.
- Verify primary exception and suppressed exceptions when multiple cleanup operations fail.
- Verify no threads, sockets, file descriptors, or connections remain after repeated startup failures.
- Verify consecutive retries do not steadily increase open resource counts.
- Verify remote side effects can be verified, compensated, or cleaned up by TTL/reconciler.
- Verify the service does not accept requests before transitioning to `READY`.

Use fake resources or test doubles to record allocation and closing order. For real integrations, use isolated test environments and per-run resource identifiers to avoid accidentally deleting another user's resources.

## 11. Observing Rollback in Operations

Rollback needs metrics and logs sufficient to answer which step initialization failed at and which resources have not yet been reclaimed.

Metrics to monitor:

- Startup success and failure counts per component.
- Initialization duration per stage and total rollback duration.
- Counts of created, closed, and cleanup-failed resources.
- Remaining threads, connections, sockets, and file descriptors after rollback.
- Retry counts, backoff durations, and transitions into states requiring intervention.
- Remote resources pending reconciliation or past TTL.

Logs should include startup attempt ID, component name, resource name, stage, before/after state, and exception. Use the same attempt ID to correlate resource creation errors with subsequent cleanup errors. Do not include passwords, tokens, or credentials in logs.

If rollback fails, status must clearly indicate that cleanup is incomplete. Do not emit a single “startup failed” log and ignore resource-closing errors; those errors may be why subsequent attempts exhaust threads, sockets, or connections.

## 12. Common Design Mistakes

- **Cleaning up only after startup completes:** if a middle step fails, previously created resources are left behind. Register cleanup immediately after each successful allocation.
- **Closing in creation order:** dependent components may be closed after the dependencies they need in order to shut down. Use reverse order or a dependency graph.
- **Factories returning incomplete objects:** callers struggle to know which internal resources need closing. Factories must roll back internally before throwing or return a completely valid object.
- **Transferring ownership too early:** startup scope and service both think they own resources. Commit only after the service is successfully created.
- **Stopping cleanup on the first error:** remaining resources stay held. Collect errors and continue closing remaining resources.
- **Swallowing cleanup errors:** operations do not know which resources remain alive. Preserve the original error and attach cleanup errors.
- **Closing another instance's shared resource:** rollback accidentally deletes a shared subscription or pool. Check ownership and use distinct identifiers.
- **Retrying before rollback finishes:** two initialization attempts may hold resources simultaneously. Retry only after the previous attempt has finished or been isolated.
- **Treating timeout as successful close:** the close request may not have been executed by the target system. Verify state or use a reconciliation mechanism.
- **Not testing every failure point:** the happy path works while startup failures still leak. Inject faults after every initialization step.

## 13. Rollback Design Checklist

- Does every resource have a clear owner the moment it is created?
- Do factories clean up internally if they fail before returning a resource?
- Are resources registered into the rollback scope immediately after successful creation?
- Does closing order obey dependency relationships?
- Is the service published only after all mandatory steps succeed?
- Does ownership transfer have a single explicit commit point?
- Does cleanup continue when closing one resource fails?
- Are cleanup errors preserved alongside the original startup error?
- Do shutdown and cleanup operations have finite timeouts?
- Do remote side effects have idempotency, ownership checks, or reconciliation mechanisms?
- Does a state machine prevent startup, rollback, and shutdown from racing?
- Do retries start only after the previous attempt has terminated or been isolated?
- Are there tests injecting faults at every step and checking for remaining open resources?

## 14. Conclusion

Resource initialization is a chain of dependent allocations. When a step fails, the application must reclaim every resource it took ownership of during that initialization attempt, in reverse order, continuing cleanup even when a close operation fails. Factories are responsible for internal resources before returning; the initialization scope is responsible for registered resources; the service assumes ownership only after being completely constructed and ready for publication.

For remote resources, rollback additionally requires identifiers, idempotency, state verification, and orphaned-resource cleanup mechanisms. Combining bounded-time cleanup, state machines, operational observability, and fault-injection testing enables applications to retry startup safely and avoid accumulating threads, sockets, connections, or subscriptions across repeated startup failures.
