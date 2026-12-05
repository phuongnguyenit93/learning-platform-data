# Coroutine Context, Cancellation, and Reactive Store Integration

A `suspend` repository call may look like sequential code, yet underneath there are still subscriptions, contexts, connection resources, and cancellation signals. Ignoring those layers can cause an application to lose its auditor, run work outside a transaction, or mistakenly assume a timeout means a write never happened.

Within the **Kotlin and Coroutines** section of **Spring Data Commons**, this lesson connects three concerns: coroutine execution context, lifecycle-bound cancellation, and how coroutine repositories integrate with reactive storage modules. Commons supplies shared contracts; non-blocking access, connection management, and transactions still depend on the specific module and driver.

## 1. Coroutine Repositories Are an Integration Contract

Example using Spring Data R2DBC as the illustrative persistence module:

```kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.annotation.Id
import org.springframework.data.annotation.Version
import org.springframework.data.relational.core.mapping.Table
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

@Table("notes")
data class Note(
    @field:Id val id: Long? = null,
    @field:Version val version: Long? = null,
    val title: String,
    val archived: Boolean = false
)

interface NoteRepository : CoroutineCrudRepository<Note, Long> {
    fun findAllByArchived(archived: Boolean): Flow<Note>
}
```

The example assumes the module's schema, mapping, and repository implementation are configured appropriately. `CoroutineCrudRepository` allows single-value operations to use suspend functions and multi-element operations to use `Flow` per the corresponding contract.

A service might write:

```kotlin
suspend fun requireNote(repository: NoteRepository, id: Long): Note =
    repository.findById(id)
        ?: throw IllegalArgumentException("Note not found: $id")
```

This does not mean `CoroutineCrudRepository` supplies its own driver or that every Spring Data module supports the same coroutine feature set. Derived queries, projections, sorting, auditing, and transactions must be checked against the module in use.

Runtime components typically include Kotlin reflection as required by Spring Data, coroutine libraries, and coroutine integration with Reactive Streams/Reactor. Use a compatible dependency set for the application rather than merely adding the `suspend` keyword and expecting an imperative repository to turn reactive.

## 2. Suspend Does Not Mean Thread Switching or Non-Blocking I/O

A suspend function can suspend a coroutine without holding a thread just to await an asynchronous result. Yet the `suspend` keyword itself does not turn everything inside it into non-blocking code.

For example:

```kotlin
suspend fun loadLegacy(id: Long): LegacyDto =
    legacyJdbcService.loadDto(id)
```

If `loadDto` calls synchronous JDBC, the executing thread can still be held while waiting. This code gains no non-blocking I/O boundary merely because the outer function is suspend.

With a genuinely reactive module, a coroutine repository can await results from the storage infrastructure's publisher. Threads are used when work is ready rather than dedicating a thread to block on each network query.

Separate three questions:

| Question | Involved Component |
|---|---|
| Can the API be called from coroutines? | Suspend/Flow contracts and adapters |
| In which context does the work run? | `CoroutineContext`, dispatchers, and Reactor bridge |
| Is the I/O non-blocking? | Persistence module, client/driver, and actual call path |

An affirmative answer in the first column does not automatically guarantee the other two.

## 3. What Does CoroutineContext Contain?

`CoroutineContext` is a set of elements describing a coroutine's context. Common elements include:

| Element | Role |
|---|---|
| `Job` | Parent–child relationships, active state, and cancellation |
| Dispatcher | Policy for executing or resuming work on threads |
| `CoroutineName` | Naming for observability and diagnostics |
| Custom context elements | Additional design-specific data/semantics |
| `ReactorContext` when integrated | Carries Reactor Context across the coroutine–Reactor boundary |

A Dispatcher is not user identity, and a Job is not a transaction. They can coexist in the same context while serving distinct responsibilities.

A coroutine can suspend on thread A and resume on thread B. Consequently, do not assume an arbitrary `ThreadLocal` automatically holds the expected value across every suspend/resume point.

Context-propagation mechanisms can support explicitly registered ThreadLocals. That does not license copying arbitrary imperative transaction state across threads and treating it as a valid coroutine transaction.

## 4. Bridging to Reactor and Reactive Stores

A data access path can be depicted as follows:

```mermaid
flowchart TD
    A[Request or task coroutine] --> B[Coroutine repository]
    B --> C[Coroutine and publisher bridge]
    C --> D[Reactive repository or template of module]
    D --> E[Reactive driver and connection pool]
    E --> F[Data store]
    C --> G[Context and cancellation signal propagation]
```

When integrating directly with a Reactor API instead of a coroutine repository, use appropriate extensions:

```kotlin
import kotlinx.coroutines.reactor.awaitSingle
import kotlinx.coroutines.reactor.awaitSingleOrNull

suspend fun loadRequired(id: Long): Note =
    reactiveRepository.findById(id).awaitSingle()

suspend fun loadOptional(id: Long): Note? =
    reactiveRepository.findById(id).awaitSingleOrNull()
```

Assuming `reactiveRepository.findById(id)` returns `Mono<Note>`:

- `awaitSingle()` requires one element; an empty source leads to an error rather than creating a fake entity.
- `awaitSingleOrNull()` represents an empty completing source as null.
- When the awaiting coroutine is cancelled, a cancellation-aware bridge cancels the corresponding subscription.

There is no need to call `block()` to extract a value from `Mono` inside a suspend function. `block()` holds the thread and creates a waiting boundary incompatible with standard coroutine/reactive composition.

Nor should you call `subscribe()` manually and stash the result in an external variable. That decouples the publisher lifecycle from the awaiting coroutine, making errors, context, and cancellation hard to propagate properly.

## 5. Reactor Context Is Not a Global Map

Reactive transactions, security contexts, or auditing may rely on Reactor Context. When supported by the module and bridge, this context is carried through coroutines via `ReactorContext`.

You can inspect the current context:

```kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.reactor.ReactorContext

suspend fun currentActorOrNull(): String? {
    val reactorContext = currentCoroutineContext()[ReactorContext]?.context
    return reactorContext?.getOrEmpty<String>("application.audit.actor")
        ?.orElse(null)
}
```

This function only reads an illustrative application key. It does not authenticate users or create context if the request lacks it.

### 5.1. Adding an Actor While Preserving Existing Context

In an application needing an explicit bridge, a helper like the following can be used:

```kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.withContext
import kotlinx.coroutines.reactor.ReactorContext
import kotlinx.coroutines.reactor.asCoroutineContext
import reactor.util.context.Context

private const val ACTOR_KEY = "application.audit.actor"

suspend fun <T> withVerifiedActor(
    actor: String,
    block: suspend () -> T
): T {
    require(actor.isNotBlank()) { "Actor must not be blank" }

    val existing = currentCoroutineContext()[ReactorContext]?.context
        ?: Context.empty()

    return withContext(existing.put(ACTOR_KEY, actor).asCoroutineContext()) {
        block()
    }
}
```

`actor` must come from an authenticated source or a system identity defined by the application. Do not take an arbitrary value from a request and treat it as proof of identity.

The helper adds the key to the existing Reactor Context instead of replacing the entire context with a map holding only the actor. When calling `withContext` with this Reactor Context element, the current `Job` and dispatcher remain inherited per standard context combination.

Do not recreate an empty Reactor Context and overwrite one already carrying transaction/security metadata. Nor is a custom helper needed if the framework already supplies the identity and context propagation per application configuration.

### 5.2. A Reactive Auditor Source Can Read the Same Key

An illustrative provider:

```kotlin
import org.springframework.data.domain.ReactiveAuditorAware
import reactor.core.publisher.Mono

fun auditorAware(): ReactiveAuditorAware<String> =
    ReactiveAuditorAware {
        Mono.deferContextual { context ->
            Mono.justOrEmpty(context.getOrEmpty<String>(ACTOR_KEY))
        }
    }
```

For the provider to participate in persistence, it must also be registered as a bean and configured with reactive auditing in the chosen module. The example returns an empty publisher when the actor is missing; if an actor is mandatory, the application needs an explicit error policy or system identity.

`deferContextual` reads context at subscription time. A value captured too early or cached globally could attach the wrong auditor across different requests.

## 6. Context Scope Must Cover When Work Actually Runs

For a single-value suspend function, you can wrap the execution call:

```kotlin
suspend fun createNote(
    repository: NoteRepository,
    title: String,
    verifiedActor: String
): Note = withVerifiedActor(verifiedActor) {
    repository.save(Note(title = title))
}
```

When returning a `Flow`, pay attention to collection timing. The following pattern is insufficient to guarantee the query will be collected within the newly set context:

```kotlin
suspend fun prepareNotes(
    repository: NoteRepository,
    verifiedActor: String
): kotlinx.coroutines.flow.Flow<Note> =
    withVerifiedActor(verifiedActor) {
        repository.findAllByArchived(false)
    }
```

For typical cold query flows, the snippet above mainly creates or returns the flow. When the caller collects it later, the `withVerifiedActor` scope has already exited. Whether a specific API captures context on creation should not be guessed from the function name.

If the goal is to process the flow within that context, wrap collection as well:

```kotlin
import kotlinx.coroutines.flow.collect

suspend fun processNotes(
    repository: NoteRepository,
    verifiedActor: String
) {
    withVerifiedActor(verifiedActor) {
        repository.findAllByArchived(false).collect { note ->
            processOne(note)
        }
    }
}
```

`processOne` is an application business function that must follow the same rules for cancellation and I/O boundaries. If you want to return a flow to another layer, explicitly design how context is supplied or inherited at collection time rather than relying on an already-ended scope.

## 7. Structured Concurrency Keeps Work Lifecycles Consistent

Coroutine repositories should be called from a request scope or an application-managed task scope. Structured concurrency links child tasks to the parent task's `Job`.

Example of two independent reads outside a shared transaction:

```kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope

suspend fun loadPair(
    repository: NoteRepository,
    firstId: Long,
    secondId: Long
): Pair<Note?, Note?> = coroutineScope {
    val first = async { repository.findById(firstId) }
    val second = async { repository.findById(secondId) }

    first.await() to second.await()
}
```

In this standard scope, failure of one child task can fail the scope and cancel the sibling child task. When the parent request is cancelled, child tasks in the scope are also requested to cancel.

Concurrency carries costs: two queries may require separate resources from the pool and do not automatically share a single data snapshot. Do not use this pattern to assume parallel execution is always faster or always preserves desired consistency.

Avoid launching with `GlobalScope.launch` just so a save operation "continues in the background." The work is detached from the request lifecycle and may lose desired context/transactions. If business logic genuinely requires background jobs, delegate to a managed scope with proper error handling, shutdown policies, and durability.

An in-memory scope is also not a durable queue. Work that must survive restarts requires dedicated persistence and recovery mechanisms.

## 8. Cancellation Is Cooperative, Not Time Travel

When a `Job` is cancelled, the coroutine typically receives `CancellationException` at cancellable suspension points. A long CPU-bound loop must check active status or yield appropriately to respond promptly.

Along a reactive access path, the cancellation signal can propagate as follows:

```text
Request or parent Job cancelled
    → awaiting coroutine cancelled
    → adapter cancels subscription
    → module/driver handles cancellation and releases resources per capabilities
    → data store may receive corresponding cancellation request
```

The final steps do not carry identical guarantees across all drivers and protocols. Never deduce that because a subscription was cancelled, the statement was definitely not sent or produced no side effects.

| Statement | Explanation |
|---|---|
| Coroutine stopped waiting | Caller does not continue awaiting on the old flow |
| Subscription received cancel | Source is requested to stop delivering data |
| Connection released | Infrastructure managed resource lifecycle per its state |
| Server statement stopped | Requires corresponding driver/store support and confirmation |
| Transaction did not commit | Cannot be concluded solely from caller-side cancellation |

Cancellation helps control lifecycles and resources. It is not a mechanism that undoes side effects that have already occurred.

## 9. Do Not Swallow CancellationException

An overly broad catch block can turn cancellation into a false success:

```kotlin
// Pattern to avoid.
try {
    repository.save(note)
} catch (error: Exception) {
    return note
}
```

In coroutines, `CancellationException` can also be caught by that block. Returning a fallback can lead outer layers to think business work completed while the `Job` was actually cancelled.

When mapping errors, let cancellation pass through:

```kotlin
import kotlinx.coroutines.CancellationException

suspend fun saveNote(repository: NoteRepository, note: Note): Note =
    try {
        repository.save(note)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (failure: Exception) {
        throw IllegalStateException("Unable to save note", failure)
    }
```

This is a minimal error-mapping example. Production applications should distinguish meaningful failures such as version conflicts or constraint violations rather than wrapping everything under one policy.

Error-catching helpers like `runCatching` must also be used carefully around suspend calls: do not treat every failure as a reason to retry or return a default value. Requested cancellation must be preserved.

## 10. Timeout Does Not Prove a Write Failed

You can bound wait time at the coroutine level:

```kotlin
import kotlinx.coroutines.withTimeout

suspend fun saveWithTimeout(
    repository: NoteRepository,
    note: Note
): Note = withTimeout(800L) {
    repository.save(note)
}
```

`800L` is merely an illustrative number in milliseconds, not a recommended setting for every system. Expiring triggers cancellation for the work block, while data store state can fall into several cases:

```text
A. Statement not yet sent.
B. Sent and executing.
C. Executed, but transaction not yet committed.
D. Committed, but response has not yet reached caller.
```

For writes, case D creates the risk that blind retries execute the business action a second time. Consider request keys, idempotency, unique constraints, or appropriate reconciliation mechanisms.

Coroutine timeouts, connection acquisition timeouts, and driver query timeouts operate at different layers. They can complement one another, but do not replace one another and do not jointly prove a single transactional outcome.

## 11. Reactive Transactions Require the Right Manager and Context

With Spring supporting coroutines alongside reactive transactions, `TransactionalOperator.executeAndAwait` can wrap a suspending unit of work:

```kotlin
import org.springframework.transaction.reactive.TransactionalOperator
import org.springframework.transaction.reactive.executeAndAwait

suspend fun renameInTransaction(
    repository: NoteRepository,
    transaction: TransactionalOperator,
    id: Long,
    newTitle: String
): Note = transaction.executeAndAwait {
    val existing = repository.findById(id)
        ?: throw IllegalArgumentException("Note not found: $id")

    repository.save(existing.copy(title = newTitle))
}
```

The example assumes the operator uses a reactive transaction manager matching the repository's resource. Operations participating in the transaction must run inside that block and context path.

Points to distinguish:

- Reactive transactions rely on the execution chain's context infrastructure, not merely thread names.
- An imperative transaction binding resources per thread does not become a reactive transaction just because the outer function is `suspend`.
- A single operator does not create a distributed transaction across multiple data stores or HTTP calls.
- Calling `launch` in a detached scope or manual `subscribe()` can remove work from the awaited unit of work.

With an active reactive transaction, cancellation is handled by infrastructure per transaction semantics and cleans up corresponding resources; design must account for rollback if the flow cancels before completion. However, cancellation arriving after commit cannot reverse already-committed data.

If using declarative transaction annotations on suspend functions, proper version coroutine support, the right transaction manager, and a valid proxy path are still required. Do not treat an annotation as sole proof that all operations inside share one transaction.

### Do Not Assume Parallel Execution on One Transaction Connection

A reactive transaction can bind multiple operations to the same connection. Do not wrap statements of a single write unit in multiple `async` blocks assuming the driver supports concurrent execution on that connection.

Sequential execution typically clarifies dependencies and rollback scope. Increase concurrency only when the driver, transaction semantics, and business rules truly allow it. Optimistic locking via `version` must still be handled explicitly when multiple units of work compete.

## 12. Flow: Collection, Backpressure, and Resource Lifecycles

A query `Flow<Note>` is typically executed upon collection. With a cold flow, collecting again can re-run the query; do not treat a flow as a pre-populated `List`.

```kotlin
val notes = repository.findAllByArchived(false)

notes.collect { firstPass(it) }
notes.collect { secondPass(it) }
```

Two collections may read two different data states and consume resources twice. If you need a reusable snapshot, deliberately store the results with appropriate size bounds and consistency requirements.

### 12.1. toList Accumulates Results

```kotlin
import kotlinx.coroutines.flow.toList

val allNotes = repository.findAllByArchived(false).toList()
```

Even though the I/O path is non-blocking, `toList()` still accumulates data in memory. For large datasets, bound queries, paginate per module capabilities, or stream element by element.

### 12.2. buffer and flowOn Do Not Make Resources Infinite

`buffer` allows producer and consumer to progress with a buffer window. `flowOn` changes the context of the upstream portion per Flow semantics. They can change execution and pending data volume, but do not increase pool capacity or turn a blocking driver into a non-blocking one.

A slow collector may keep a cursor or connection open longer, depending on how the module and driver read data. Application-side backpressure also does not guarantee each element demand maps one-to-one to a single unit of server work.

### 12.3. Early Termination Must Account for Transaction Scope

Operators such as `take` or `first` can stop consuming upstream early. When wrapped in a transaction, operator placement and adaptation mechanisms affect how the stream completes or cancels.

Do not use "taking only part of a flow" as a way to control completion of a write transaction. A write unit should have an explicit completion outcome awaited by the caller.

If a Flow is returned out of a transaction scope that already ended before collection, subsequent elements cannot be assumed to still be read within that transaction. Where Spring provides appropriate extensions, `TransactionalOperator` can be attached to a Flow via the `transactional` API so the execution boundary follows collection; still evaluate how long the transaction remains open and how consumers terminate the stream.

## 13. Resource Cleanup When a Coroutine Is Cancelled

`try/finally` remains essential for resources owned by the application. However, suspending cleanup operations may encounter an already-cancelled context.

A short, mandatory cleanup block may occasionally need a tightly scoped `NonCancellable` context. Do not wrap entire queries or whole business flows in `NonCancellable` to force work to continue after a request is cancelled.

For connections, cursors, or resources managed by templates/repositories, let infrastructure manage lifecycles via its APIs. Do not manually close a connection belonging to a transaction simply because a child coroutine finishes.

Identify who owns each resource:

| Resource | Managing Owner |
|---|---|
| Request Job | Framework or request-owning scope |
| Structured child tasks | Parent scope and child coroutines |
| Transaction-bound connection | Transaction manager and persistence infrastructure |
| Stream/resource opened manually outside framework | Application code that opened that resource |
| Background work that must survive restarts | Persistent job storage, not merely a coroutine scope |

Successful resource cleanup does not mean business side effects were undone. Both must be observed and handled separately.

## 14. Integrating with Blocking Libraries When Necessary

If a dependency only offers a blocking API, isolate it behind a clear boundary:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun loadLegacyDto(id: Long): LegacyDto =
    withContext(Dispatchers.IO) {
        legacyTransactionalService.loadDto(id)
    }
```

The example assumes the imperative service performs the entire data access unit and maps to a DTO inside its own transaction when needed. Do not pass out entities with lazy loading that accidentally trigger JDBC in another step.

Limitations:

- The thread executing the blocking call still waits on I/O.
- Switching dispatchers does not carry thread-bound transaction resources from elsewhere.
- Cancellation does not guarantee every running blocking API stops immediately.
- Appropriate concurrency budgets, pools, and timeouts are still needed.

If calling an imperative service through a transactional proxy inside the blocking block, that service's transaction is a separate, explicitly designed boundary. Do not treat it as part of a reactive transaction merely because both calls appear inside the same suspend function.

`runBlocking` can be appropriate at a deliberately designed imperative boundary, but should not be placed inside a coroutine/reactive request path to await a repository. It holds a thread and defeats the benefits of suspending waits.

## 15. Signals to Diagnose

| Symptom | Cause to Investigate | Resolution |
|---|---|---|
| Auditor lost after a suspend point | Relied on ThreadLocal or unbridged context | Use supported context sources and keep execution scope intact |
| Actor attached but Flow cannot read it | Context wrapped Flow creation, not collection | Provide context at collection time |
| Request cancelled yet background task still writes | Detached scope or separate subscription | Preserve structured concurrency or design explicit background jobs |
| Timeout occurred yet data appeared | Write committed before cancellation took effect | Reconcile state and use idempotency policies for retries |
| Transaction does not cover operations | Wrong manager, lost context, or executed outside block | Verify actual transaction boundary |
| Pool exhausted during slow collection | Resources held too long or concurrency too high | Bound queries, concurrency, and processing duration |
| Cancellation error turned into normal result | Overly broad catch or improper fallback | Rethrow `CancellationException` |
| More queries than expected | Cold Flow re-collected or publisher re-subscribed | Clarify result lifecycle and execution points |
| Event loop stalled despite suspend | Blocking API or heavy CPU work in the call path | Isolate blocking points or use appropriate APIs |

When observing runtime behavior, correlate Job/scope, required context, pool status, query duration, and transaction outcomes. A single thread name or "cancelled" log entry is insufficient to conclude the entire persistence lifecycle.

## 16. Self-Check Exercises

### Scenario 1: Request Cancelled While Awaiting Mono

A coroutine is awaiting `awaitSingleOrNull()`, then the parent `Job` is cancelled.

**Analysis:** a cancellation-aware bridge cancels the subscription and the coroutine does not proceed as a successful read. Whether the server-side statement halts immediately depends on the driver/protocol and execution timing.

### Scenario 2: Timeout Fires Right After Data Commits

The caller receives a timeout error, yet the write already committed before the response reached it.

**Analysis:** timeout describes caller-side waiting, not proof that data was not written. Retries must consider duplicate execution and use appropriate business keys/idempotency.

### Scenario 3: Flow Created Inside an Actor Context and Returned

A function exits the `withVerifiedActor` scope and the caller collects the flow later.

**Analysis:** you cannot rely on an exited scope to guarantee context at collection time. Wrap collection or design explicit context propagation at execution time.

### Scenario 4: Two async Calls Write Together in One Reactive Transaction

Two child coroutines share a transaction, yet the application has not verified whether the driver supports parallel execution on one connection.

**Analysis:** structured concurrency preserves lifecycle relationships, not connection concurrency support. Serialize the writes or design an appropriate transaction/resource model.

### Scenario 5: Catching Exception and Returning the Old Entity

A save function catches all `Exception`s, including cancellation, and returns the input entity.

**Analysis:** callers may receive a false success while work was cancelled or data remained unsaved. Let cancellation propagate and map persistence errors according to an explicit policy.

### Scenario 6: Wrapping JDBC in Dispatchers.IO

An application uses `withContext(Dispatchers.IO)` for a JDBC query and calls it a reactive store.

**Analysis:** blocking work is isolated from the previous execution context, yet the driver still blocks and uses its own transaction/pool. This is an adapter to an imperative dependency, not a change in underlying I/O nature.

Coroutines let you express data operations in readable code, while flow correctness depends on properly connected context, scope, cancellation, and transactions. When integrating a reactive store, keep work within structured lifecycles, propagate context through supported bridges, and distinguish stopping waiting from durable data state.