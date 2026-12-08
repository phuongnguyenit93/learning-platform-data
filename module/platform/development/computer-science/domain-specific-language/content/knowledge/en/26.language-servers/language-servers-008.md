# Task Cancellation

## 1. What is task cancellation in a Language Server?

A Language Server routinely handles numerous requests from an editor: code completion, go to definition, find references, hover, rename, formatting, diagnostic analysis, and more. Some requests can take significant time because they analyze many files, index a workspace, or call external services.

**Task cancellation** is the mechanism that allows a client or server to signal that a running operation is no longer needed and ask it to stop. This keeps the Language Server responsive, avoids wasting CPU and memory, and prevents stale results from overwriting newer ones.

For example, the user is typing:

~~~text
customer.addre
~~~

The editor sends a completion request. Before the server finishes, the user keeps typing:

~~~text
customer.address
~~~

The earlier completion request is no longer useful. The editor can cancel the old request and issue a new one with the updated content. If the server continues running every stale request to completion, it wastes resources and returns outdated results.

Task cancellation is especially critical in IDEs because requests are triggered continuously as users type, move the cursor, open files, or modify projects.

A solid cancellation design needs to:

- Track each in-flight request.
- Receive cancellation notifications from the client.
- Propagate cancellation signals to internal processing stages.
- Check signals at appropriate points.
- Stop work as early as possible.
- Release resources and temporary state.
- Avoid publishing stale results as if they were still valid.
- Distinguish cancelled requests from syntax errors or internal failures.

## 2. Why does a Language Server need cancellation?

Without cancellation, obsolete operations continue running.

### 2.1 Users continuously generate new requests

Completion, signature help, and hover can be invoked many times within a few seconds. Prior requests quickly become irrelevant as the cursor position or document content changes.

### 2.2 Large workspaces

Find references, workspace symbols, and indexing may scan numerous files. A user might close a window, switch projects, or trigger another action before processing finishes.

### 2.3 Avoiding stale results

A result computed from an older document version may no longer apply to current content. Cancellation stops unneeded computation; version checks are still needed to ensure stale outputs are never published.

### 2.4 Saving resources

Early cancellation reduces:

- CPU spent on unnecessary parsing and type checking.
- Memory held by ASTs, temporary indexes, and result lists.
- Queries sent to databases or external services.
- Background worker load.
- Queueing latency for newer requests waiting on resources.

### 2.5 Keeping the editor experience smooth

A server that ignores cancellation causes delayed completion popups, flickering diagnostics, or sluggish navigation. Cancellation is integral to responsiveness, not just a performance optimization.

## 3. Cancellation in JSON-RPC and LSP

The Language Server Protocol (LSP) uses JSON-RPC to exchange requests, responses, and notifications.

- **Request:** carries an ID and expects a corresponding response.
- **Response:** returns a result or error for a request.
- **Notification:** message with no response.

The client cancels an in-flight request with the **$/cancelRequest** notification, passing an `id` matching the request to cancel.

General message example:

~~~json
{
  "jsonrpc": "2.0",
  "method": "$/cancelRequest",
  "params": {
    "id": 17
  }
}
~~~

The original request might have been:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "method": "textDocument/references",
  "params": {
    "textDocument": {
      "uri": "file:///workspace/policy.dsl"
    },
    "position": {
      "line": 12,
      "character": 8
    },
    "context": {
      "includeDeclaration": true
    }
  }
}
~~~

The server uses ID `17` to locate the running work and request it to stop.

### 3.1 A cancellation notification is not a new request

`$/cancelRequest` is a notification. The client does not expect a separate response for this notification itself. The server acts on the cancellation signal for the specified request ID.

### 3.2 Cancelled requests still must finish per protocol

For any request already received, the server must complete its JSON-RPC lifecycle according to protocol rules. In LSP, the `RequestCancelled` error code is `-32800` and indicates the request was cancelled.

Error response example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "error": {
    "code": -32800,
    "message": "Request cancelled"
  }
}
~~~

The cancellation notification has no response of its own; the error response above terminates the original request.

### 3.3 The server cannot assume the client will always wait

A client may cancel a request because the user changed context, yet the server must also handle cases where the request finishes right as cancellation arrives. This is a normal race condition in asynchronous systems.

### 3.4 IDs must be managed accurately

In JSON-RPC, a request ID can be a number or a string. The server must preserve exact ID types when looking them up. Avoid converting all IDs to numbers or coercing types in ways that cause two distinct IDs to collide.

## 4. Lifecycle of a request

A request in a Language Server typically moves through these stages:

~~~text
Client sends request
        |
        v
Server receives request
        |
        v
Register request ID
and cancellation state
        |
        v
Run handler
        |
        +---- cancellation received
        |             |
        |             v
        |       signal cancellation
        |             |
        |             v
        |       handler stops safely
        |
        v
Complete or cancel request
        |
        v
Send one response
        |
        v
Remove request state
~~~

Internal states can include:

| State | Meaning |
|---|---|
| `RECEIVED` | Server has received the request |
| `RUNNING` | Handler is executing |
| `CANCELLATION_REQUESTED` | Cancellation signal received |
| `COMPLETING` | Finalizing and preparing response |
| `COMPLETED` | Success response sent |
| `CANCELLED` | Work stopped due to cancellation |
| `FAILED` | Work ended due to another error |

This is an illustrative implementation model, not a mandatory LSP state set.

### 4.1 Register the request before running

The server must register the ID and cancellation handle before starting asynchronous execution. If work starts prior to registration, an early cancellation notification may fail to find the request.

### 4.2 Finish exactly once

A single request must never send multiple responses. When cancellation and completion occur almost simultaneously, the server needs coordination so only one branch is allowed to conclude the request.

### 4.3 Clean up state after completion

Once the request completes, remove its entry from the active-requests table. Retaining entries leaks memory indefinitely or allows an old ID to interfere with a future request.

### 4.4 Cancellation arriving too late

If a request has already finished and its entry has been removed, a subsequent cancellation notification cannot stop finished work. The server should handle this gracefully without disrupting other requests.

## 5. Cancellation tokens

A common pattern for passing cancellation signals through code is a **cancellation token**.

A token is an object or handle that lets processing stages check whether work has been asked to stop.

Conceptual API:

~~~java
interface CancellationToken {
    boolean isCancellationRequested();

    void throwIfCancellationRequested();
}
~~~

A handler accepts the token:

~~~java
List<Location> findReferences(
    SymbolId symbol,
    CancellationToken token
) {
    List<Location> result = new ArrayList<>();

    for (Document document : workspace.documents()) {
        token.throwIfCancellationRequested();
        result.addAll(findInDocument(document, symbol, token));
    }

    return result;
}
~~~

Tokens allow cancellation to flow through multiple layers without every function directly accessing the JSON-RPC request table.

### 5.1 Cancellation sources

Usually, a controlling object owns the right to trigger cancellation, called a cancellation source. The source produces tokens for other components to observe.

~~~java
CancellationSource source = new CancellationSource();
CancellationToken token = source.token();

// Another component can call:
source.cancel();
~~~

These API names are illustrative. The Java standard library does not include exact `CancellationSource`/`CancellationToken` classes out of the box; projects can use a library, build an internal abstraction, or combine `Future`, interruption, and cancellation flags.

### 5.2 Tokens should flow one way

Executing components receive tokens purely to observe cancellation. They should not reset tokens or clear cancellation flags. Once a source is cancelled, it normally remains cancelled for every token created from it.

### 5.3 Shared tokens

Substeps of the same request can share a token:

~~~text
Request token
   |
   +--> Parser
   |
   +--> Name resolver
   |
   +--> Type checker
   |
   +--> Reference search
~~~

When the request is cancelled, every active step observes the same signal.

## 6. Cooperative cancellation

Most compilers and Language Servers rely on **cooperative cancellation**: tasks periodically inspect the signal at safe points and exit voluntarily.

Example:

~~~java
for (Node node : ast.nodes()) {
    token.throwIfCancellationRequested();
    analyze(node);
}
~~~

Do not wait until the end of traversing an entire AST to check the token if traversal could take minutes.

### 6.1 Choosing cancellation points

Good check points typically sit:

- At the start of each file during workspace analysis.
- Inside loops iterating over large node collections.
- Between compiler phases.
- Before expensive queries or I/O operations.
- After receiving responses from external services.
- Before building or publishing large results.

You do not need to check on every tiny instruction if check overhead is non-trivial. Place checks frequently enough to keep cancellation latency acceptable.

### 6.2 Cancellation latency

Cancellation latency is the elapsed time between issuing the cancellation signal and the task actually stopping.

If a loop processes millions of nodes and checks the token only at the end, cancellation latency will be very high. If checked excessively inside tiny operations, overhead grows.

Measure latency on realistic workloads and tune check frequency accordingly.

### 6.3 Stopping at safe boundaries

If updating a shared structure, do not abort mid-operation in a way that corrupts state. Complete a small atomic unit of work, then check cancellation before starting the next unit.

### 6.4 Do not swallow cancellation signals

If code catches all exceptions and continues, cancellation can be accidentally treated like a routine error:

~~~java
try {
    analyzeDocument(document, token);
} catch (Exception ex) {
    log(ex);
    continue;
}
~~~

If `CancellationException` is caught like this, the request continues executing despite being cancelled. Distinguish cancellation from normal analysis errors and let the cancellation signal propagate to the coordinator layer.

## 7. Cancellation across compiler phases

A Language Server typically runs a pipeline:

~~~text
Text document
    |
    v
Lexing
    |
    v
Parsing
    |
    v
Name resolution
    |
    v
Type checking
    |
    v
Semantic analysis
    |
    v
Request result
~~~

Cancellation must propagate throughout the pipeline.

### 7.1 Lexing

The lexer can check the token periodically when scanning large files. If a scanner reads very long spans or special string constructs, ensure it can exit without holding onto temporary buffers.

### 7.2 Parsing

The parser can check the token in parsing loops or while descending into nested structures. In deeply recursive parsers, avoid checking cancellation only at overly coarse boundaries.

### 7.3 Name resolution

The name resolver traverses scopes, imports, and symbol graphs. Cancellation is particularly useful here in large workspaces with deep dependency chains.

### 7.4 Type checking

Type inference or constraint solving can be costly. Constraint-solving loops should include cancellation checks and resource bounds.

### 7.5 Semantic rules

A rule engine must pass the token to each rule. A slow plugin rule that ignores cancellation can prevent the entire request from terminating.

### 7.6 Indexing

Indexing usually runs in the background. If a file changes while the indexer is still processing an older snapshot, the server can cancel the old task and schedule a new one. Index results must be committed only if the snapshot is still valid.

### 7.7 Producing results

Right before sending the response, the handler should verify the request is still valid and uncancelled. However, a final check does not replace intermediate checks during computation.

## 8. Propagating cancellation across layers

A common design mistake is passing the cancellation token only to the outermost handler. Deeper helper methods keep running unaware the request was cancelled.

Example structure:

~~~java
CompletionList complete(
    DocumentSnapshot document,
    Position position,
    CancellationToken token
) {
    token.throwIfCancellationRequested();

    Scope scope = resolver.scopeAt(
        document,
        position,
        token
    );

    token.throwIfCancellationRequested();

    return completionEngine.complete(
        scope,
        position,
        token
    );
}
~~~

Sub-methods must also accept the token:

~~~java
Scope scopeAt(
    DocumentSnapshot document,
    Position position,
    CancellationToken token
) {
    for (ImportDeclaration declaration : document.imports()) {
        token.throwIfCancellationRequested();
        resolveImport(declaration, token);
    }
    return buildScope(document, position, token);
}
~~~

### 8.1 Do not create disconnected tokens

If each layer invents a fresh token unlinked from the request token, external cancellation signals will never reach sub-tasks.

### 8.2 Linked cancellation

A child task may need to stop when:

- The parent request is cancelled.
- The server shuts down.
- An internal timeout expires.
- The user closes the workspace.

Linked tokens can combine multiple cancellation sources. When any source fires, the child task stops per defined policy.

### 8.3 Distinguishing cancellation reasons

Although multiple causes lead to stopping, the system can record the reason:

- `CLIENT_REQUESTED`.
- `SERVER_SHUTDOWN`.
- `DOCUMENT_SUPERSEDED`.
- `TIMEOUT`.
- `RESOURCE_LIMIT`.

Recording reasons helps logging and response handling. Not every reason should yield the exact same error code back to the client.

## 9. Cancelling asynchronous tasks and threads

Language Servers commonly execute requests on executors or thread pools. Cancellation must interact cleanly with concurrency primitives.

### 9.1 Future and CompletableFuture

Java's `Future` provides a `cancel` method. With:

~~~java
future.cancel(true);
~~~

passing `true` requests interrupting the executing thread if the implementation supports it. This is an interrupt request, not a guarantee the thread stops instantly.

APIs or tasks that never inspect interruption can continue running.

### 9.2 Interrupts

Thread interruption is a cooperative signal. Code can:

- Check `Thread.currentThread().isInterrupted()`.
- Call blocking APIs that honor interruption.
- Throw `InterruptedException`.

When catching `InterruptedException`, usually clean up resources and restore the interrupt flag if not rethrowing:

~~~java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Task interrupted");
}
~~~

This illustrates preserving the interrupt status. A real design should standardize how `InterruptedException` maps to cancellation across the application.

### 9.3 Do not indiscriminately interrupt shared threads

Thread pools reuse threads across requests. Misplaced interrupts or mishandled interrupt flags can bleed into subsequent tasks.

Cancel only the `Future` belonging to the specific request and ensure workers never carry stale interrupted status into the next task.

### 9.4 CPU-bound vs. I/O-bound

CPU-bound tasks must check tokens inside loops. I/O-bound tasks must use APIs supporting timeouts, cancellation, or closing underlying resources. A network call without a timeout can stall cancellation indefinitely.

## 10. Managing in-flight requests

The server typically maintains a table tracking active requests:

~~~text
Request ID -> RequestContext

17 -> {
  cancellation source,
  future,
  document version,
  start time
}

"workspace-42" -> {
  cancellation source,
  future,
  workspace snapshot
}
~~~

Simple Java example:

~~~java
final class RequestRegistry {
    private final ConcurrentMap<Object, RequestContext> requests =
        new ConcurrentHashMap<>();

    void register(Object id, RequestContext context) {
        RequestContext previous = requests.putIfAbsent(id, context);
        if (previous != null) {
            throw new IllegalStateException(
                "Request ID is already active: " + id
            );
        }
    }

    void cancel(Object id) {
        RequestContext context = requests.get(id);
        if (context != null) {
            context.cancel();
        }
    }

    void complete(Object id, RequestContext context) {
        requests.remove(id, context);
    }
}
~~~

This is an illustrative model. `RequestContext` must provide thread-safe cancellation and completion tracking. Using `remove(id, context)` prevents accidentally deleting a newer entry if an ID is reused after an earlier request finished.

### 10.1 Races between registration and cancellation

A cancellation notification may arrive right around when a request is registered. Enforce a strict order:

1. Receive request.
2. Create context.
3. Register context.
4. Start worker.

If the protocol or runtime allows cancellation to arrive before registration finishes, the server must define how unknown IDs are handled.

### 10.2 Cleanup in finally

~~~java
try {
    return handler.execute(context.token());
} finally {
    registry.complete(requestId, context);
    context.close();
}
~~~

Cleanup must never depend on the handler returning normally.

### 10.3 Do not retain finished requests

Failing to remove entries holds references to documents, ASTs, futures, and tokens longer than needed—a classic memory leak.

## 11. Race conditions between cancellation and completion

Cancellation and completion can happen almost simultaneously.

Example:

1. Worker finishes computing the completion list.
2. Client sends cancellation notification.
3. Worker prepares to send the response.
4. Handler receives the cancellation signal.

The server needs an explicit rule deciding whether the request completed or cancellation won.

### 11.1 Terminal states

Use an atomic state or lock so only one path transitions the request into a terminal state:

~~~text
RUNNING
   | \
   |  \
   v   v
COMPLETED  CANCELLED
~~~

Never transition from `COMPLETED` to `CANCELLED` and send a second response.

### 11.2 Cancellation after the response was sent

If the response has already been transmitted, a late cancellation cannot recall it. The client must inspect context and document version to decide whether to use or discard the result.

### 11.3 Do not return fake success after cancellation

If a handler observes cancellation and exits early, it must not return an empty result pretending the request succeeded. That prevents the client from distinguishing "no results exist" from "computation did not finish."

### 11.4 Exactly-once response

For every received request, the protocol layer must guarantee a single terminal outcome: success or error. Cancellation does not generate an extra response separate from the original request's response.

## 12. Cancellation and modified documents

A common editor scenario is requests computed against older document versions.

Example:

~~~text
Version 10: customer.addre
Version 11: customer.address
Version 12: customer.address.city
~~~

The server might be analyzing version 10 when version 11 arrives. The server should:

1. Cancel or mark the version 10 task obsolete.
2. Create a snapshot for version 11.
3. Start fresh analysis.
4. Publish results only if the version still matches.

### 12.1 Cancellation does not replace version checks

An older task can finish right as cancellation is issued. Therefore, the server must still check the version before publishing diagnostics or returning document-dependent results.

### 12.2 ContentModified

LSP defines the `ContentModified` error code `-32801` for cases where relevant content changed such that the request can no longer be fulfilled against the old state. This is distinct from the client explicitly requesting cancellation.

### 12.3 Immutable snapshots

Each task should operate on a document snapshot tied to a specific version. Never allow a worker to read content being concurrently mutated without synchronization.

### 12.4 Publishing diagnostics

Diagnostics are usually triggered by document-change notifications rather than requests with their own IDs. When a newer change arrives, the server can cancel the old computation and schedule a new one. When publishing, attach the version if applicable and discard results not belonging to the latest snapshot.

## 13. Cancelling requests vs. cancelling background work

Not every Language Server task corresponds to a JSON-RPC request.

Examples:

- Workspace indexing.
- File watching.
- Diagnostic updates.
- Semantic cache refreshes.
- Background analysis.
- Loading metadata or schemas.

These tasks need internal cancellation handles or a supersession mechanism.

### 13.1 Tasks tied to a request

The client sends a request with an ID; the server tracks the task by ID. `$/cancelRequest` locates the task and asks it to stop.

### 13.2 Tasks tied to a document version

An analysis task for document version 10 can be superseded by a task for version 11. Even without `$/cancelRequest` from the client for internal tasks, the server can cancel the version 10 computation.

### 13.3 Tasks tied to a workspace

When a workspace closes or project configuration changes, tasks relying on old snapshots must stop or be marked stale.

### 13.4 Server shutdown

Upon receiving a `shutdown` request, the server must stop accepting new work per protocol lifecycle, signal cancellation to background tasks, and release resources. Distinguish `shutdown` from `exit` and other LSP lifecycle messages.

## 14. Debouncing, coalescing, and cancellation

Cancellation often pairs with debouncing or coalescing to avoid redundant work while the user types continuously.

### 14.1 Debouncing

Debouncing delays starting work until input stops changing for a short interval.

~~~text
User types: c
User types: cu
User types: cus
User types: cust
        |
        v
Wait for short quiet period
        |
        v
Run analysis for latest text
~~~

Debouncing reduces how often tasks start. Cancellation stops tasks that already started but are no longer needed. The two techniques complement each other.

### 14.2 Coalescing

If multiple events all require updating an index, the server can coalesce them into a single latest job instead of running each independently.

### 14.3 Do not debounce every request

Some operations need immediate response, such as go to definition or rename. Scheduling policies must match the request type and desired UX.

### 14.4 Cancellation is not queue management

Cancelling old tasks does not automatically guarantee new tasks run promptly. The server still needs thread pool sizing, queue priorities, and concurrency limits.

## 15. Partial results and progress

Some LSP requests support partial results or work-done progress. The server can stream progress or result chunks during processing.

### 15.1 Partial results

For example, workspace symbols can return results in batches instead of waiting for the entire workspace to be scanned.

If the request is cancelled:

- The server must stop generating additional chunks.
- Never pretend already-sent chunks constitute the complete result.
- The client must treat the cancelled request as incomplete.
- Already-received partial results may need to be discarded depending on method and client semantics.

### 15.2 Work-done progress

Progress lets the client show indicators such as indexing or searching. Progress tokens and request IDs are separate concepts; the server must manage each token's lifecycle according to the protocol.

### 15.3 Cancellation does not mean 100% complete

On cancellation, the server must not send 100% progress if the work did not finish. End progress per method/client support and record the cancelled state.

### 15.4 Do not emit stale partial results

If the document changes, partial results computed from an older snapshot may no longer be helpful. The server must check version or request context before emitting further chunks.

## 16. Cancellation in external queries and services

A Language Server may call:

- A symbol index database.
- A remote schema registry.
- A documentation service.
- A build server.
- Package metadata services.
- Security analysis services.

Cancellation should be propagated to these services if their APIs support it.

### 16.1 Timeouts

If an external service lacks cancellation support, enforce timeouts so requests cannot hang indefinitely. Timeout and cancellation are distinct causes, though both can stop work.

### 16.2 Cancelling HTTP requests

HTTP clients may offer call cancellation or stream closing. Cancelling only the caller's `Future` may not abort the underlying socket or active query; use the client's native cancellation API.

### 16.3 Database queries

If the driver supports query cancellation, invoke it when the token cancels. Check connection state after cancellation because some drivers require rolling back or resetting the session.

### 16.4 Limiting side effects

Editor requests like completion or hover should be primarily read-only. If a task has already written files, updated a database, or dispatched device commands, cancellation does not automatically undo those effects.

Avoid side effects before confirmation, or use appropriate transactions/compensation.

## 17. Cancellation and resource cleanup

When a task stops, release its resources:

- File handles.
- Streams.
- Database cursors.
- Temporary buffers.
- Locks.
- Subscriptions.
- Child tasks.
- References to snapshots and ASTs.

Example:

~~~java
try (InputStream input = openDocumentStream()) {
    while (true) {
        token.throwIfCancellationRequested();
        int count = readChunk(input);
        if (count < 0) {
            break;
        }
        processChunk(count);
    }
}
~~~

Try-with-resources ensures streams close on normal exit as well as when exceptions or cancellation propagate out.

### 17.1 finally

Use `finally` for result-independent cleanup:

~~~java
try {
    return runAnalysis(token);
} finally {
    releaseTemporaryState();
}
~~~

### 17.2 Do not clean up another task's resources

Tasks may share caches or connection pools. Cancellation must only release resources owned by the task or explicitly safe to release.

### 17.3 Child tasks

If a request spawns multiple child tasks, parent cancellation must cascade to children. The parent must also await or manage child shutdown so orphaned tasks do not keep running.

### 17.4 Cleanup must be idempotent

In some designs, cleanup can be triggered from multiple termination paths. Make cleanup idempotent or state-guarded so resources that do not support double-closing are not closed twice.

## 18. Cancellation is not rollback

This point is critical: **cancellation stops work; it does not automatically undo effects that already happened**.

Example:

~~~text
1. Write generated file A
2. Write generated file B
3. Cancellation arrives
4. File C is not written
~~~

After cancellation, A and B may still exist. If an operation must be atomic, the system needs a dedicated transaction or commit strategy.

### 18.1 Prepare then commit

A safer approach:

1. Compute all outputs in a staging area.
2. Check cancellation.
3. Confirm snapshots are still valid.
4. Commit the result as one consistent operation.

### 18.2 Compensation

For actions that cannot roll back directly, compensating actions may be needed. For instance, if a service provisioned a resource, the system can send a delete request. Compensation itself can fail and must be managed as its own workflow.

### 18.3 Read-only requests

Editor requests such as hover, completion, and references should avoid side effects. When cancelled, stopping computation is straightforward because no external state needs restoring.

## 19. Error handling and error codes

The server must distinguish:

- Request cancelled by the client.
- Request cancelled by the server due to shutdown or policy.
- Relevant document content modified.
- Timeout.
- Internal error.
- External service error.

Relevant LSP codes:

| Code | Name | General meaning |
|---:|---|---|
| `-32800` | `RequestCancelled` | Request was cancelled |
| `-32801` | `ContentModified` | Relevant content changed |
| `-32802` | `ServerCancelled` | Server cancelled the request |
| `-32803` | `RequestFailed` | Request failed under described conditions |

Use of specific codes must adhere to the LSP version and method semantics. Do not return `RequestCancelled` for timeouts or internal errors caused by something else.

### 19.1 Internal cancellation exceptions

In code, `CancellationException` or a custom exception type can be used. The JSON-RPC layer translates that status into the appropriate error response.

### 19.2 Do not report cancellation as a syntax error

If the parser stops because a token was cancelled, the server must not emit an `"Unexpected end of input"` diagnostic as if the source were broken. Cancellation is not a DSL program error.

### 19.3 Logging

Cancellation is routine when users type rapidly. Do not log every cancelled request at `ERROR` level. Log at debug/trace or record aggregate metrics.

### 19.4 Avoid excessive logging

An editor can cancel hundreds of requests in a single session. Logging every cancellation at high severity creates noise and bloats log files.

## 20. Cancellation across LSP request types

Each request has distinct traits and policies.

| Request or task | When it can be cancelled | Notes |
|---|---|---|
| Completion | User keeps typing or moves cursor | Prior results quickly lose value |
| Hover | Cursor moves elsewhere | Never display stale hover |
| Signature help | User edits arguments or leaves call | Track document version |
| References | User switches symbol or closes view | Searches can be expensive |
| Workspace symbols | Newer query supersedes older query | Can stream partial results |
| Rename | User cancels dialog or document changes | Never apply partial workspace edits |
| Formatting | Document changes before applying | Check version and range |
| Diagnostics | Newer document change arrives | Usually an internal versioned task |
| Indexing | Workspace changes or closes | Commit indexes per snapshot |

Not all methods support partial results or share identical cancellation semantics. Handlers must follow method specifications and client capabilities.

## 21. Scheduling and request prioritization

Cancellation stops old work, while the server still needs scheduling policies.

### 21.1 Thread pools

A thread pool caps concurrent execution. If all workers are tied up by long background tasks, fresh completions may stall.

### 21.2 Priority

Interactive operations like completion or hover can be prioritized over workspace-wide indexing. Still, priorities must be balanced so background tasks do not starve indefinitely.

### 21.3 Bounded queues

Unbounded queues accumulate stale requests faster than workers drain them. Cap queue sizes and drop or cancel obsolete tasks per policy.

### 21.4 Latest-wins

For certain per-document tasks, only the newest version's output matters. The server can enforce latest-wins: cancel older tasks and retain only the newest one.

Do not apply latest-wins to every request. Two independent operations on separate documents may both need to finish.

## 22. Designing cancellation in Java

A straightforward design can combine tokens, `Future`, and a registry.

~~~java
final class RequestContext {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final AtomicBoolean completed = new AtomicBoolean();
    private volatile Future<?> future;

    CancellationToken token() {
        return new CancellationToken() {
            @Override
            public boolean isCancellationRequested() {
                return cancelled.get()
                    || Thread.currentThread().isInterrupted();
            }

            @Override
            public void throwIfCancellationRequested() {
                if (isCancellationRequested()) {
                    throw new CancellationException();
                }
            }
        };
    }

    void attach(Future<?> future) {
        this.future = future;
        if (cancelled.get()) {
            future.cancel(true);
        }
    }

    void cancel() {
        if (cancelled.compareAndSet(false, true)) {
            Future<?> current = future;
            if (current != null) {
                current.cancel(true);
            }
        }
    }

    boolean tryComplete() {
        return completed.compareAndSet(false, true);
    }
}
~~~

This illustrates the concept. A production implementation must resolve races between `attach`/`cancel`, `completed`/`cancelled` states, sending responses, and cleanup via a complete state machine or full synchronization. This snippet is not a complete LSP implementation.

### 22.1 Handler

~~~java
void handleReferences(
    RequestId id,
    ReferencesParams params
) {
    RequestContext context = new RequestContext();
    registry.register(id, context);

    Future<?> future = executor.submit(() -> {
        try {
            List<Location> locations =
                referenceService.find(params, context.token());

            context.token().throwIfCancellationRequested();

            if (context.tryComplete()) {
                protocol.sendResult(id, locations);
            }
        } catch (CancellationException ex) {
            if (context.tryComplete()) {
                protocol.sendError(
                    id,
                    LspError.REQUEST_CANCELLED,
                    "Request cancelled"
                );
            }
        } catch (Exception ex) {
            if (context.tryComplete()) {
                protocol.sendInternalError(id, ex);
            }
        } finally {
            registry.remove(id, context);
        }
    });

    context.attach(future);
}
~~~

The example illustrates how components coordinate. In real implementations, do not let `Future.cancel(true)` prematurely finalize the request before the worker has a chance to send a response, and do not let the worker send a response after the protocol layer has already finalized it. Define clear response ownership and handle tasks cancelled before starting.

### 22.2 Checking tokens inside services

~~~java
List<Location> find(
    ReferencesParams params,
    CancellationToken token
) {
    List<Location> result = new ArrayList<>();

    for (DocumentSnapshot document : workspace.snapshot()) {
        token.throwIfCancellationRequested();
        result.addAll(index.find(document, params, token));
    }

    return result;
}
~~~

Every layer must cooperate with cancellation. Cancelling only the `Future` in the outer handler is insufficient if inner services never inspect the signal.

## 23. Testing cancellation

Cancellation must be tested as part of request lifecycle and concurrency.

### 23.1 Basic tests

- Normal request returns success.
- Running request receives `$/cancelRequest`.
- Handler observes the token and stops.
- Request terminates with the appropriate cancellation error.
- Request registry is cleaned up.
- Request never sends two responses.

### 23.2 Race condition tests

- Cancellation arrives before worker starts.
- Cancellation arrives while handler is executing.
- Cancellation arrives right before completion.
- Cancellation arrives after response.
- Two cancellation notifications for the same ID.
- Nonexistent or already-completed ID.

### 23.3 Propagation tests

Build a multi-layer pipeline and verify cancellation reaches the lexer, resolver, type checker, or rule engine. Testing the token only at the handler does not prove sub-tasks stop.

### 23.4 Cleanup tests

After cancellation, verify:

- Streams are closed.
- Temporary buffers are freed.
- Child tasks stopped or are properly managed.
- Registry holds no lingering entries.
- Locks are released.
- No stale results are published.

### 23.5 Document version tests

1. Start analyzing version 10.
2. Send version 11 content.
3. Cancel or supersede the old task.
4. Allow the old task to finish late if possible.
5. Verify version 10 diagnostics do not overwrite version 11 results.

### 23.6 Latency tests

Measure elapsed time from issuing cancellation until the task stops. Test with small files, large files, deep dependency graphs, and I/O tasks.

### 23.7 Isolation tests (no collateral cancellation)

Cancelling request ID A must not stop request ID B. Cancelling a document task must not affect independent requests on other documents.

## 24. Observability and measurement

A cancellation system needs metrics to verify it performs well.

Useful metrics:

- Number of cancelled requests.
- Cancellation rate relative to total requests.
- Cancellation latency.
- Estimated CPU time saved.
- Tasks cancelled yet still running past a threshold.
- Requests ending due to timeout.
- Stale results discarded.
- Child tasks still alive after parent exit.
- Cleanup errors.

### 24.1 Is a high cancellation rate a bug?

Not necessarily. Completions are frequently cancelled when users type quickly. What matters is that tasks stop promptly and the server stays responsive.

### 24.2 Logs with correlation IDs

When investigating, logs should correlate request ID, document URI, version, and cancellation reason. Do not log full document text; avoid writing sensitive source code to logs.

### 24.3 Traces

Distributed traces show whether cancellation propagated to external services or stopped at a layer. For internal tasks, trace spans highlight which steps exhibit high cancellation latency.

## 25. Common pitfalls

### Marking a request cancelled without stopping it

Changing status in the registry while the worker keeps running.

**Fix:** pass the token through every layer and check at cancellation points.

### Assuming interrupts always stop threads

Code that ignores interrupts can keep executing.

**Fix:** use cooperative cancellation and cancellable I/O APIs.

### Failing to distinguish cancellation from syntax errors

Parser stops due to cancellation yet emits source error diagnostics.

**Fix:** use dedicated result types or exceptions for cancellation.

### Sending multiple responses

A completion-vs.-cancellation race causes both branches to emit responses.

**Fix:** use atomic state transitions so only one branch concludes the request.

### Failing to remove request contexts

Entries retain tokens, futures, and documents after completion.

**Fix:** clean up in `finally` and verify the registry across all exit paths.

### Cancelling a request yet publishing stale results

A worker finishes late and publishes diagnostics for an outdated version.

**Fix:** check cancellation and document version immediately before publishing.

### Treating cancellation as rollback

Files or databases were already modified prior to receiving cancellation.

**Fix:** use prepare/commit, transactions, or compensation whenever side effects exist.

### Not cascading cancellation to child tasks

Parent stops while children keep running.

**Fix:** use linked cancellation and manage child task lifecycles.

### Unbounded queues

Server accepts stale requests faster than it processes them.

**Fix:** bounded queues, priorities, and supersession policies.

## 26. Workflow for designing cancellation in a Language Server

When building cancellation, you can follow these steps:

1. **Classify tasks:** JSON-RPC requests, document analysis, or background tasks.
2. **Define ownership:** which component creates, cancels, and completes tasks.
3. **Manage IDs:** map request IDs to active contexts.
4. **Create cancellation sources:** each request or task gets a suitable token.
5. **Propagate tokens:** pass through handlers, parsers, resolvers, type checkers, and services.
6. **Pick cancellation points:** place inside loops and expensive work boundaries.
7. **Wire external APIs:** use native I/O or database timeouts/cancellation.
8. **Handle races:** permit exactly one terminal response.
9. **Check versions:** never publish results from stale snapshots.
10. **Clean up:** close resources, stop child tasks, and clear the registry.
11. **Separate cancellation from rollback:** use transactions if side effects exist.
12. **Measure and test:** races, propagation, cleanup, latency, and stale results.

A strong cancellation design stops tasks quickly, preserves consistent system state, and gives the client clear protocol outcomes.

## 27. End-to-end example: completion superseded by a new request

Suppose the editor has `policy.dsl` open.

### 27.1 First request

Document version 20:

~~~text
customer.addre
~~~

The editor sends completion request ID 51. The server registers `RequestContext` 51 and begins:

1. Finding the AST node at the cursor position.
2. Resolving `customer`'s type.
3. Finding matching properties.
4. Ranking completion items.

### 27.2 User keeps typing

Document version 21:

~~~text
customer.address
~~~

The editor sends a cancellation notification for ID 51 along with a new completion request ID 52.

### 27.3 Server processing

- Context 51 receives cancellation.
- Completion service inspects the token and aborts the lookup.
- Request 51 finishes with a cancellation error response if not already completed.
- Context 51 is removed from the registry.
- Request 52 runs against snapshot version 21.

### 27.4 Preventing stale results

Even if worker 51 finishes computing before observing cancellation, the server checks the request/document version before publishing. Results from version 20 cannot replace completions for version 21.

### 27.5 Result

The editor uses only completions matching the latest content. The server avoids finishing outdated requests after the user has already changed the input.

## 28. Self-assessment questions

1. What problems does task cancellation solve in a Language Server?
2. Distinguish between a JSON-RPC request, response, and notification.
3. How does `$/cancelRequest` use the request ID?
4. Why does a cancellation notification have no response of its own, yet the original request still must terminate?
5. What roles do cancellation tokens and cancellation sources play?
6. How does cooperative cancellation differ from forcibly killing a thread?
7. Where in a compiler pipeline should cancellation points be placed?
8. Why must tokens be propagated down to child tasks?
9. Does `Future.cancel(true)` guarantee that a thread stops immediately?
10. How should races between cancellation and completion be handled?
11. Why does cancellation not replace document version checks?
12. Distinguish between `RequestCancelled` and `ContentModified`.
13. How does cancelling background indexing differ from cancelling a request?
14. How do debouncing and cancellation complement one another?
15. Why is cancellation not synonymous with rollback?
16. Which resources must be cleaned up after a task is cancelled?
17. How do you avoid sending multiple responses for a single request?
18. What tests verify cancellation propagation and cancellation latency?

Task cancellation is essential to a responsive Language Server. When requests are tracked by ID, cancellation is cooperatively propagated across processing layers, results are validated against document versions, and resources are properly cleaned up, the server can halt obsolete work while maintaining consistent state for the editor.
