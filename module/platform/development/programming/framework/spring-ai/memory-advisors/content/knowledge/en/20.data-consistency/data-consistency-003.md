# Request Serialization or Per-Conversation Locking

## 1. Problem: Two Responses Writing to One History

Suppose a Java learning assistant has a conversation with `conversationId = "study-001"`. The user sends two messages nearly simultaneously:

- **Request A:** "Please explain `@Transactional`."
- **Request B:** "Create a Java example for `@Transactional`."

Both requests may read the same old history from `ChatMemory`, call the model, and save their results. Without coordination, B's result can overwrite the messages A just saved, even though both HTTP requests returned success.

This lesson belongs to the **Data Consistency** chapter of the **SPRING_AI_MEMORY_ADVISORS** module: managing context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`, while considering semantic memory, privacy, cost, and consistency.

The focus of this lesson is **request serialization or per-conversation locking**, instead of locking the entire application or hoping the repository resolves all contention on its own.

After this lesson, you will be able to:

1. Identify `lost update`, `out-of-order reply`, `duplicate request`, and races between chat and delete operations.
2. Explain why `ChatMemoryRepository.saveAll(id, messages)` is not an atomic message-append operation.
3. Use a per-`conversationId` `ReentrantLock` to guard the entire history-read → model-call → memory-write cycle **within a single JVM**.
4. Compare local locks, per-ID queues, distributed locks, leases/fencing, and optimistic concurrency.
5. Design streaming flows so processing ownership lasts through `complete/error/cancel`.
6. Avoid duplicate writes on client retries, reconnects, or multiple subscriptions to the same request.
7. Place user/tenant authorization and conversation state checks at the right boundaries.
8. Understand the synchronization limits of Session Memory and Vector Store, along with how to test and observe performance.

> **Version note:** The main examples use `ChatMemory`/`ChatMemoryRepository` and `MessageChatMemoryAdvisor` from Spring AI 1.x/2.x. Starting in Spring AI **2.1.0**, these legacy Chat Memory APIs are marked **deprecated** (slated for removal in 3.0.0), with **Session Memory** as the replacement. Even with Session Memory, multiple turns reading the same context and acting on it still require an ordering/concurrency policy.

## 2. Why Can a Lost Update Happen on the Same conversationId?

The legacy `ChatMemoryRepository` interface provides these operations:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

By Spring AI's API contract, **`saveAll` replaces the entire existing message list for a conversation ID with the passed list**. It has no `expectedVersion` parameter, is not an `appendOneMessageAtomically(...)` command, and does not automatically protect a read–modify–write cycle against lost updates.

Suppose the initial history is `H0`:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as ChatMemoryRepository
    participant B as Request B
    A->>R: Read H0
    R-->>A: H0
    B->>R: Read H0
    R-->>B: H0
    A->>A: Generate QA from H0
    B->>B: Generate QB from H0
    A->>R: saveAll(H0 + QA)
    Note over R: Memory holds H0 + QA
    B->>R: saveAll(H0 + QB)
    Note over R: Memory holds H0 + QB
    Note over A,B: QA is lost from history
~~~

Even though each `saveAll` succeeds as an individual call, **the overall result** is wrong: the final history omits A. Neither a transactional backend nor a thread-safe `ConcurrentHashMap` automatically turns two operations from **two requests** into a single logical transaction.

Additional failures can occur:

| Phenomenon | Description | Consequence |
|---|---|---|
| **Lost update** | Two writers rely on the same snapshot; later writer overwrites earlier one | Previously acknowledged messages disappear |
| **Out-of-order turn** | B finishes before A even though A started first | Users/model see ordering contrary to expectations |
| **Stale context** | B generates a response from H0 after A already committed H1 | Ignores the user's latest decision |
| **Duplicate generation** | Retries/subscriptions trigger two executions for the same request | Doubles messages, tool side effects, and cost |
| **Delete–write race** | A is generating, B deletes conversation, A writes after delete | Deleted data reappears |
| **Split-brain lease** | Two instances both believe they own the conversation | Overlapping writes even with a weak distributed lock |

**Distinguish two goals:** never losing committed data (**storage consistency**) and generating answers against the exact history the user expects (**conversation semantics**). Adding only optimistic retries at the write step can protect raw bytes while still failing to fix B answering from stale context.

## 3. Defining the Unit of Serialization

A balanced approach treats **each conversation as a sequential workflow**:

~~~text
Tenant X:
  conversation A: A1 -> A2 -> A3   (never overlap)
  conversation B: B1 -> B2         (can run in parallel with A)

Tenant Y:
  conversation C: C1 -> C2         (independent of A and B)
~~~

This differs from placing a global `synchronized` lock across all requests: a global lock lets one slow model call block unrelated conversations.

### 3.1. What Must the Lock Cover?

In a simple design using `MessageChatMemoryAdvisor`, the guarded span should cover:

1. Verifying conversation state and operation permissions.
2. Advisor reading history for `conversationId`.
3. Calling the model/tools, including steps that rely on current state.
4. Advisor updating memory or Session events.
5. Confirming completion/commit before yielding control to the next request.

If you **only lock around `repository.saveAll`**, two requests can still read `H0` and generate two answers from the old snapshot. Thus the lock must sit **outside the ChatClient invocation containing the Memory Advisor**, not just around each save call.

### 3.2. Which Key Should You Lock On?

Lock on a **canonical conversation identifier** verified by the server. In multi-tenant systems, a logical key might be `(tenantId, conversationId)`; if every ID is globally unique, `conversationId` alone may suffice. Do not use `userId` as a blanket lock across all chats for that user unnecessarily, as that unduly limits concurrency.

Use the exact same key normalization across all endpoints: send message, regenerate, cancel/delete, update summary, and background jobs that write memory. Two variants `"abc"` and `"ABC"` must never produce two separate locks for the same resource if the backend treats them as equal.

**Locking is not authorization.** The actor must still be authenticated, and the conversation ID must still be checked for ownership/tenant and `ACTIVE` status.

## 4. Option 1: Per-Conversation ReentrantLock in a Single JVM

For a Spring Boot application running **a single instance**, a per-key `ReentrantLock` or `Semaphore` is a practical first step. Never instantiate `new ReentrantLock()` per request: two requests would hold **two distinct locks** and protect nothing.

### 4.1. Fixed Striped Locks to Prevent Unbounded Memory Growth

Instead of keeping a `ConcurrentHashMap<String, Lock>` that grows with every conversation ID, you can use a **fixed lock array**. Distinct conversation IDs will occasionally map to the same stripe and wait for each other, but the lock map never leaks memory.

~~~java
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.stereotype.Component;

@Component
public final class ConversationLocks {

    private final ReentrantLock[] stripes = new ReentrantLock[256];

    public ConversationLocks() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock(true);
        }
    }

    public ReentrantLock forKey(String canonicalKey) {
        if (canonicalKey == null || canonicalKey.isBlank()) {
            throw new IllegalArgumentException("Lock key is required");
        }
        int index = Math.floorMod(canonicalKey.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Here, 256 is an illustrative choice. `ReentrantLock(true)` uses fair acquisition ordering under contention, though it **does not guarantee strict system-wide FIFO** and carries extra overhead. You can use a non-fair lock if throughput is prioritized and minor scheduling differences are acceptable.

**Drawback:** two unrelated conversations hashing to the same stripe are serialized needlessly. Tune the stripe count to match concurrency levels and measure actual lock wait times.

### 4.2. Service Synchronizing the Entire ChatClient Turn

This example uses `ChatClient.call()` on a regular thread, not a Netty event loop. `ConversationAccess` and `Actor` are **application-defined types**, not Spring AI classes.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class SerializedChatService {

    private final ConversationLocks locks;
    private final ConversationAccess access;
    private final ChatClient chatClient;

    public SerializedChatService(
            ConversationLocks locks,
            ConversationAccess access,
            ChatClient chatClient) {
        this.locks = locks;
        this.access = access;
        this.chatClient = chatClient;
    }

    public String reply(Actor actor, String id, String text) {
        // Check early so unauthorized IDs do not occupy the lock needlessly.
        access.requireWriteAndActive(actor, id);

        String key = actor.tenantId() + ":" + id;
        ReentrantLock lock = locks.forKey(key);

        try {
            if (!lock.tryLock(3, TimeUnit.SECONDS)) {
                throw new ResponseStatusException(
                    HttpStatus.CONFLICT, "Conversation is busy");
            }
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while waiting for conversation lock", ex);
        }

        try {
            // Re-check after waiting: permissions/status
            // may have changed while waiting for the lock.
            access.requireWriteAndActive(actor, id);

            return chatClient.prompt()
                .user(text)
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
        }
        finally {
            lock.unlock();
        }
    }
}
~~~

Minimal business interfaces (place in separate Java files if declared `public`):

~~~java
public record Actor(String tenantId, String userId) {}

public interface ConversationAccess {
    void requireWriteAndActive(Actor actor, String conversationId);
}
~~~

`access.requireWriteAndActive` must verify permissions **against current server-side data**, never trusting a `tenantId` or `userId` claimed inside the user prompt. The injected `chatClient` bean itself must already have `MessageChatMemoryAdvisor` configured; otherwise the lock protects the call path without actually keeping memory.

### Why Must You Unlock in `finally`?

If the model errors, times out, a tool throws an exception, or the second authorization check rejects the request, `finally` still calls `unlock()`. Forgetting this can leave other requests hitting that stripe waiting indefinitely.

`tryLock` enforces a bounded wait time; on timeout, this example returns HTTP 409. Production systems might choose 429, 409, 202 + queue status, or a consistent internal code. Never retry unboundedly on the client.

### Limitations of This Example

- Effective only **within the same JVM** and the same `ConversationLocks` bean.
- A synchronous ChatModel call may hold the lock for tens of seconds; subsequent requests for the same ID must wait.
- Calling this service from a reactive event loop can **block Netty** on lock acquisition and synchronous model calls. Use an appropriate thread pool or reactive APIs with an async coordination gate.
- If a request throws an exception after the Advisor partially wrote data, the lock **does not automatically roll back** changes.
- If tools have side effects, the lock **does not replace tool idempotency**.
- `DELETE` APIs, jobs, and other write paths must share the same coordination mechanism instead of bypassing it.

## 5. Per-Conversation Locking and Advisor Registration

You can configure memory in the standard way:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
~~~

Actual execution flow when calling `SerializedChatService.reply(...)`:

~~~mermaid
flowchart TD
    REQ["Request: user + conversationId"] --> AUTH{"Early permission check"}
    AUTH -->|Invalid| DENY["Reject"]
    AUTH -->|Valid| WAIT["Wait for lock by conversationId"]
    WAIT --> LOCK["Acquire lock"]
    LOCK --> CHECK{"Re-check ACTIVE + WRITE"}
    CHECK -->|No| RELEASE["finally: unlock"]
    CHECK -->|Yes| CC["ChatClient + MessageChatMemoryAdvisor"]
    CC --> READ["Read ChatMemory history"]
    READ --> MODEL["LLM / tool calls"]
    MODEL --> SAVE["Save memory after processing"]
    SAVE --> RELEASE
    RELEASE --> RESP["Return result or error"]
~~~

Processing one turn per ID at a time ensures the subsequent request sees the state **finished** by the previous request, within the behavior of the repository and Advisor. However, you still need to define **queue entry order**. A fair `ReentrantLock` does not completely preserve user send order across separate network connections.

### Execution Order May Differ from When the User Clicked Send

If the browser sends A then B, yet network jitter delivers B to the server first, the lock lets B run first. To preserve exact UI order, use a server-managed `clientSequence` or `expectedTurnNumber`, validate each incoming turn, and enqueue or reject out-of-order requests by explicit rules. Never rely solely on client timestamps, as clocks and networks skew.

## 6. Option 2: Per-Conversation Queue or Actor

Another approach gives **each conversation ID a logical work queue**: all requests enter the queue for that ID and a single worker processes them in order. Different conversation IDs still execute in parallel.

~~~mermaid
flowchart LR
    A1["A: turn 1"] --> QA["Queue A"]
    A2["A: turn 2"] --> QA
    A3["A: turn 3"] --> QA
    B1["B: turn 1"] --> QB["Queue B"]
    B2["B: turn 2"] --> QB
    QA --> WA["1 active worker for A"]
    QB --> WB["1 active worker for B"]
    WA --> MA["ChatMemory A"]
    WB --> MB["ChatMemory B"]
~~~

Advantages:

- Can enforce strict FIFO order by server-verified sequence numbers.
- Avoids holding a Java thread blocked on a lock while the LLM generates a response, if the coordination engine is asynchronous.
- Easy to track `PENDING/RUNNING/COMPLETED/FAILED/CANCELLED` states and queued request counts.
- Allows bounding queue depth and returning clear responses under overload.

Disadvantages:

- Requires managing worker lifecycles, queues, retries, and dead-letter handling.
- Idle queues must be evicted to prevent unbounded memory growth.
- In-memory queues lose data on process crash; recovery requires a broker or database.
- Across multiple instances, you must ensure **only one consumer owns a conversation** at a time; calling `groupBy(conversationId)` independently on each instance does not coordinate cluster-wide.

### 6.1. Per-ID Queue Pseudocode

This is **pseudocode**, not a Spring AI API:

~~~text
onIncomingTurn(actor, conversationId, requestId, message):
    authorize(actor, conversationId, WRITE)
    assertConversationActive(conversationId)
    existing = findAttemptByRequestId(conversationId, requestId)
    if existing:
        return existing.statusOrResult

    enqueue(conversationId, {
        actor, requestId, message, serverSequence
    })
    return ACCEPTED_WITH_ATTEMPT_ID

workerFor(conversationId):
    while hasNext():
        job = dequeueOldest()
        acquireConversationOwnership(conversationId)
        try:
            recheckAuthorizationAndStatus(job)
            markRunning(job)
            result = callChatClientWithConversationId(job)
            markCompletedAtomically(job, result)
        catch error:
            markFailedOrRetryable(job, error)
        finally:
            releaseOwnership(conversationId)
~~~

A `RUNNING` job must not be blindly replayed after a restart if it already called a tool with side effects whose outcome is unknown. Persist `attemptId`, idempotency keys, and per-step state.

## 7. Streaming: Locks Must Live Until the Terminal Signal

With `ChatClient.stream().content()`, **creating the `Flux` does not mean execution has finished**. The following code is broken:

~~~java
// WRONG: unlock runs before the framework subscribes and generates the answer.
lock.lock();
try {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
finally {
    lock.unlock();
}
~~~

Returning the `Flux` lets the method return immediately; `finally` unlocks while request A is still generating tokens. Request B can start on the same history and cause a lost update.

### 7.1. Use Subscription-Scoped Asynchronous Ownership

For streaming, build an **async coordination gate** with this contract:

- `acquireForWrite(actor, conversationId)` returns a `Mono<Permit>` once ownership is granted and the user has write permission.
- If a request cancels while waiting, the gate must **not leak the permit/lease**.
- `permit.release()` returns `Mono<Void>`, releasing idempotently on complete, error, **or cancel**.
- Permit acquisition/management must work cleanly with multiple subscriptions, multiple instances, and `DELETE`.
- Never acquire a `ReentrantLock` and unlock from a different Reactor thread: `ReentrantLock` **binds ownership to a thread**, whereas subscriptions and callbacks may run on different threads.

Reactor pattern:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ConversationPermitService {

    Mono<Permit> acquireForWrite(Actor actor, String conversationId);

    interface Permit {
        Mono<Void> release();
    }
}

// Usage example in service:
// permitService is an application implementation controlling
// authorization, cancellation, timeout, and concurrency.
Flux<String> streamReply(Actor actor, String id, String question) {

    return Flux.usingWhen(
        permitService.acquireForWrite(actor, id),

        permit -> chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content(),

        permit -> permit.release(),                 // complete
        (permit, error) -> permit.release(),        // error
        permit -> permit.release()                  // cancel
    );
}
~~~

`ConversationPermitService` is an **application-defined contract**, not a built-in Spring AI bean. `streamReply` lives in a service injected with `chatClient` and `permitService`.

`Flux.usingWhen(...)` binds the permit's lifetime to the **subscription lifecycle** rather than the Java method scope. Test every cleanup branch thoroughly; a failing or hanging release can interfere with downstream signals. Never perform blocking database writes directly on the Reactor event loop.

### 7.2. Defining When a Request Ends

| Event | Rule |
|---|---|
| Stream completes normally | Release permit after commit steps required by policy |
| Stream emits error | Record `FAILED` attempt, decide what partial data is kept, release permit |
| Subscriber cancels | Record `CANCELLED` per policy, release resources; provider may still be running |
| Client disconnects | May surface as cancel or I/O error; do not assume only one signal type |
| `onErrorResume` provides fallback | Downstream completion does not prove the model completed; keep original error status separately |
| `retry` or re-subscribe | May re-invoke model/tools/memory; requires idempotency and retry limits |

**Important:** `usingWhen` guarantees cleanup runs when the Reactor stream terminates per operator contract, yet **does not automatically ensure all tool side effects stopped** or all memory records committed properly. Design commit, cancellation, and fencing to fit your backend.

## 8. Option 3: Multiple Instances and Distributed Locks

When two Spring Boot pods serve the same conversation ID, a local `ReentrantLock` in pod 1 **is invisible** to pod 2. If a load balancer spreads two requests across two pods, lost updates can still happen.

Options:

| Option | Scope | Strengths | Limitations |
|---|---|---|---|
| `ReentrantLock` / striped locks | Single JVM | Simple, low latency | Does not protect other pods |
| Consistently routed queue/actor | Per worker/partition | Easy deterministic business order | Requires handling failover and partition rebalancing |
| JDBC/Redis/ZooKeeper `LockRegistry` | Multiple JVMs sharing backend | Built-in distributed locking | Lease expiry, network partitions, unlock and thread ownership |
| DB optimistic version/CAS | Data store | Detects stale writers at commit | Writer may still invoke model on old context; needs retry/serialization |
| Lease + fencing token | Multi-JVM, versioned commit | Blocks stale owners from writing after lease expires | Must be enforced on **every write path** |

### 8.1. Spring Integration LockRegistry

Spring Integration provides the `LockRegistry` abstraction and implementations like `DefaultLockRegistry` (in-memory), `JdbcLockRegistry`, and `RedisLockRegistry` for distributed coordination. In supported versions, `obtain(key)` retrieves a `Lock`.

**Conceptual** example for synchronous execution, with a configured registry in the application:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

import org.springframework.integration.support.locks.LockRegistry;

Lock lock = lockRegistry.obtain(tenantId + ":" + conversationId);

if (!lock.tryLock(3, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Conversation is already in progress");
}

try {
    // Within this guarded block:
    // - check permissions and ACTIVE state,
    // - run ChatClient + Memory Advisor,
    // - commit results per policy.
}
finally {
    lock.unlock();
}
~~~

`lockRegistry` is a Spring-injected bean, not a library automatically installed with Spring AI. Across implementations, lease durations, renewals, transaction interactions, and disconnect behaviors differ. Read the documentation for the exact **Spring Integration version** you use.

**Streaming note:** with a thread-owned `Lock` API, never return a `Flux` and unlock from another thread. Use a properly designed async adapter or per-ID queue; never copy synchronous patterns straight into WebFlux.

### 8.2. Distributed Locks Are Insufficient If Leases Expire

A dangerous sequence of events:

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant L as Lock/Lease Store
    participant B as Pod B
    participant DB as Chat Memory DB
    A->>L: Acquire lease token=41
    L-->>A: OK
    A->>A: Model takes very long
    Note over L: A's lease expires
    B->>L: Acquire lease token=42
    L-->>B: OK
    B->>DB: Commit B (token=42)
    Note over DB: B's history is valid
    A->>DB: Late commit A (token=41)
    Note over DB: Without fencing, A can overwrite B
~~~

The fix is a **monotonically increasing fencing token** validated at the storage layer: once token 42 is accepted, a writer with token 41 is no longer allowed to commit.

**Critical point for Spring AI:** the legacy `ChatMemoryRepository.saveAll(id, messages)` signature **has no fencing token parameter**. Therefore, placing a distributed lock outside the service **does not automatically protect Memory Advisor writes against stale writers**. With leases/fencing, you need a storage adapter, commit gate, or conditional write architecture obeyed by **every write path**, or a queue/Session Memory with appropriate versioning.

Never treat "having a Redis lock" as proof that messages cannot be lost when models run slowly, pods pause, or networks jitter.

## 9. Option 4: Optimistic Locking and Version Checks

If the application maintains its own state/conversation record, it can store a `version` and write only when the version still matches what was read.

Conditional update in SQL:

~~~sql
UPDATE conversation_state
SET
    state_payload = :newState,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
  AND version = :expectedVersion
  AND status = 'ACTIVE';
~~~

If **0 rows** are updated, the snapshot is likely stale or the conversation is no longer `ACTIVE`. The service must re-read state and decide whether to **rerun logic**, reject with a conflict, or re-enqueue the request. **Never blindly append data** to "patch over" an answer the model already generated from an old snapshot.

This SQL illustrates an **application-owned state store**, not a built-in `JdbcChatMemoryRepository` query. Adding a `version` column to a metadata table that `saveAll` ignores **does not stop lost updates**.

### 9.1. Does Optimistic Locking Replace Model Serialization?

Not completely. For example:

- A and B both read history version 10.
- A generates an answer and commits version 11.
- B generates an answer on history version 10; commit is rejected.
- To answer B after A, B may need to **read the new history and re-invoke the model**.

Re-running the model costs tokens, can produce different text, and risks duplicating tool side effects. Therefore, a per-conversation queue/lock is often more direct when the product demands **strict dialogue ordering**; optimistic versioning works well as a **storage-layer guard**, especially across multiple instances.

## 10. Session Memory in Spring AI 2.1+: Append-Only Yet Still Needs Coordination

Spring AI 2.1.0 moves toward **Session Memory**: history is stored as an **append-only event log**, and model context is a view derived from that log. `SessionRepository` provides version-management APIs including:

~~~java
// Illustrating relevant signatures in SessionRepository:
long getEventVersion(String sessionId);

boolean appendEvents(
    String sessionId,
    List<SessionEvent> events,
    long expectedVersion
);
~~~

By `SessionRepository`'s contract:

- `appendEvents` appends the entire batch **atomically** if the current version equals `expectedVersion`.
- If the version does not match, it returns **`false`** and appends nothing.
- `appendEvent(event)` handles idempotency by **event ID** when retrying the same event, though it does not resolve all logical contention.
- `SessionRepository` still does not verify owner/tenant from session ID alone.

**Conceptual optimistic flow:**

~~~text
expected = repository.getEventVersion(sessionId)
view = readActiveSessionView(sessionId)
decision = computeNextOperation(view)

events = buildEventsWithStableIds(decision)

if repository.appendEvents(sessionId, events, expected):
    success
else:
    // Must re-read version and re-decide.
    // Never unconditionally commit events generated from an old view.
    return CONFLICT_OR_RETRY_WITH_FRESH_VIEW
~~~

This is **business pseudocode**; `readActiveSessionView` and `buildEventsWithStableIds` are not built-in `SessionRepository` methods.

Append-only reduces snapshot-replacement risks like `saveAll`, yet **does not guarantee that two LLM replies generated concurrently from the same history make chronological sense**. If your requirement is "B must see A first," you still need to serialize **the full turn** or apply explicit conflict resolution. Moreover, tool side effects, memory compaction, and `DELETE` must all be folded into the concurrency policy.

## 11. Idempotency and Retries: One Request Must Not Become Two Turns

Even with per-conversation locking, a network drop can leave the client unsure whether the server finished. The client resends the same prompt, and the server may execute **two separate turns** without an idempotency key.

Minimal design:

~~~text
conversation_attempt
  tenant_id          String
  conversation_id    String
  request_id         UUID (client-generated or server-issued)
  status             PENDING | RUNNING | COMPLETED
                     | FAILED | CANCELLED
  result_ref         String nullable
  started_at         Timestamp
  updated_at         Timestamp
  unique(tenant_id, conversation_id, request_id)
~~~

Workflow example:

1. The client sends a stable `requestId` for the same user action.
2. The server authenticates the actor and verifies conversation permissions.
3. Inside a transaction backed by a unique constraint, the server **creates or looks up the attempt**.
4. If `COMPLETED`, return the existing status/result; **do not call the model again**.
5. If `RUNNING`, return attempt status/HTTP 202; avoid spawning a parallel execution.
6. If `FAILED`, allow retries only under an explicit policy: a new attempt or resuming the same attempt if proven free of side effects.
7. Execute locking/queuing, memory writes, and attempt updates in a protected order.

### Tool Side Effects Require Separate Idempotency

If the model invokes a scheduling or email-sending tool, cancelling the stream does not undo an action already executed. On retry, pass an idempotency key at the **tool/application boundary** and check business state rather than merely avoiding duplicate messages. Across multiple stores, an outbox, transaction log, or saga/compensation may fit.

**Do not slap `retry(1)` onto an entire `ChatClient.stream()` and call it safe retry:** re-subscribing can re-invoke the model and tools, write extra messages, and double cost.

## 12. Stream Cancellation, Mid-Stream Errors, and Completion Are Different

A conversation may be streaming via `ChatClient.stream().content()`. When the client clicks Stop or loses connectivity, downstream may cancel the subscription. When the provider fails, the stream emits `onError`. Normal completion emits `onComplete`.

| Reactor Signal | Meaning | Coordination Impact |
|---|---|---|
| `ON_COMPLETE` | Observed publisher completed normally | Verify commit policy, then release processing ownership |
| `ON_ERROR` | Publisher failed | Record FAILED status; inspect what memory was written before the error |
| `CANCEL` | Subscriber no longer wants to continue | Record CANCELLED per policy; release permit/lease per rules |
| Downstream timeout | May be an error downstream yet cancel upstream | Track at the right pipeline stage |
| `onErrorResume` | Can turn an error into completion | Never mark COMPLETED purely from post-fallback completion |

**Do not assume every Advisor writes memory only when the stream finishes.** Depending on version, the user message may already be saved before generation starts while the final assistant message is absent on cancellation. Inspect the actual repository behavior and maintain a dedicated `generation_attempt` record to know what committed.

A partially streamed reply must not be treated as a complete answer merely because the UI received a few chunks. If partial output must be saved, store it separately with status/TTL and do not inject it into the memory view as a final `AssistantMessage`.

## 13. DELETE Conversation Must Share the Same Concurrency Boundary

Dangerous scenario:

~~~text
T1: A reads memory and starts calling the LLM.
T2: User deletes the conversation.
T3: ChatMemory.clear(id) / repository.deleteByConversationId(id) succeeds.
T4: A receives the LLM response and the Advisor writes memory back.
T5: The deleted conversation reappears.
~~~

Safe procedure:

1. Verify `DELETE` permission for actor and tenant.
2. Transition conversation status from `ACTIVE` to `DELETING` using a conditional DB update.
3. Prevent new requests from starting or acquiring ownership.
4. Cancel or wait for in-flight attempts per policy while blocking stale commits.
5. Delete related memory, transcripts, summaries, and Vector Store entries per retention rules.
6. Mark `DELETED` only after required cleanup finishes; retry if multi-store cleanup partially fails.

If you choose to **wait on the lock** to delete, the `DELETE` endpoint must acquire the **same lock**. However, waiting on a local `ReentrantLock` alone is insufficient across pods. With leases/fencing, the data store must reject any stale writer once the state has changed.

Never delete memory inside a stream's `doFinally` callback, because that callback runs even on normal completion. **Cancel generation** and **Delete conversation** are two distinct business actions with separate permissions.

## 14. Privacy and Multi-Tenant Data

A client-supplied `conversationId` is a **lookup key**, not proof of authorization. Before a request enters a queue or acquires a lock, authenticate the user and verify server-side permissions; after waiting, re-verify status and permissions before processing begins.

In multi-tenant systems:

- Never use a shared `"default"` `conversationId` for everyone.
- Locks/queues should use canonical key names matching how the backend identifies conversations.
- Never let an unauthorized user hog the lock of someone else's conversation by passing an arbitrary ID.
- Run permission checks before the Memory Advisor reads history.
- Never log raw prompts/messages just to diagnose a race.
- When using a Vector Store for semantic memory, tenant/source/conversation filters and deletions must enforce the same permissions.

**Synchronization is not authorization**: a solid lock guarantees an attacker's request runs in isolation, yet without permission checks it can still read someone else's history.

## 15. Consistency of Vector Store and RAG Data

Applications may run `VectorStoreChatMemoryAdvisor` or RAG Advisors alongside Message Memory. When a turn finishes:

- The windowed memory/repository may already be updated.
- Transcripts may be written afterward.
- Vector Store embeddings/Documents may be indexed asynchronously.
- Summaries may be updated in batches.

Thus "request A finished" does not necessarily mean **every secondary store is immediately in sync**. Distinguish:

| Consistency Type | Example | Common Solution |
|---|---|---|
| **Read-your-writes** | Turn B must see a fact A just stated | Serialize primary ChatMemory/Session view and confirm commit |
| **Eventual consistency** | A's embedding appears in vector search after a few seconds | Indexing status, bounded retries, primary store as fallback |
| **Source revision** | A updates a fact from "35 minutes" to "60 minutes" | Store version/effectiveAt; do not retrieve stale facts as current |
| **Delete consistency** | After deleting A, old embeddings remain | Tombstone/DELETING, cleanup by source ID, immediate retrieval filtering |
| **Cross-store consistency** | Memory committed, summary still stale | Idempotent outbox/event processing, monitor lag |

When **immediate recall of a fact from the previous turn** is required, rely on the committed memory/session view as the primary source rather than trusting newly created embeddings that might not be indexed yet.

Also avoid stuffing entire tool responses or huge RAG contexts into memory on every turn write: they inflate cost and can cause `maxMessages` to evict vital facts prematurely.

## 16. Cost and Performance of Serialization

Locking an entire turn prevents many races at the cost of **latency**:

- If the model takes 15 seconds to answer A, B in the same conversation waits at least 15 seconds.
- A hung tool call can hold ownership for a long time, requiring explicit timeouts and cancellation.
- If multiple conversations hash to the same stripe, unrelated conversations block one another.
- Bound pending queue depth and handle overload gracefully.
- Do not exhaust thread pools with blocked lock waits in reactive environments.

### Metrics Worth Tracking

| Metric | Purpose |
|---|---|
| `conversation_lock_wait_ms` | How long users wait for processing ownership |
| `conversation_turn_duration_ms` | How long a turn holds ownership |
| `conversation_queue_depth` | Pending items per conversation |
| `lock_timeout_total` | Frequency of busy rejections |
| `duplicate_request_total` | Frequency of client retries with the same request ID |
| `version_conflict_total` | Contention level on optimistic writes |
| `stale_writer_rejected_total` | Fencing blocking late commits |
| `stream_cancel_total` | Requests cancelled mid-processing |
| `memory_write_failed_total` | Attempts that called the model yet failed memory commit |
| `vector_index_lag_ms` | Sync latency of semantic memory |
| `input_tokens/output_tokens` | True cost of retries and waiting on models |

Never put predictable raw `conversationId` values or sensitive metadata into metric labels: label cardinality can explode and leak information. Use status buckets, anonymized tenant identifiers, or controlled correlation IDs.

## 17. Deliberate Concurrency Testing

Testing layer by layer pinpoints whether a bug lives in locking, memory, or the model.

### 17.1. Unit Test for Striped Locks

JUnit 5 example with two threads locking the same key. This test **only tests the local locking policy**, not `ChatClient`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ConversationLocksTest {

    @Test
    void sameConversationNeverEntersCriticalSectionConcurrently()
            throws Exception {

        ConversationLocks locks = new ConversationLocks();
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        Callable<Void> task = () -> {
            var lock = locks.forKey("tenant-A:conversation-1");

            lock.lock();
            try {
                int now = active.incrementAndGet();
                maxActive.accumulateAndGet(now, Math::max);
                Thread.sleep(30);
                active.decrementAndGet();
            }
            finally {
                lock.unlock();
            }
            return null;
        };

        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            Future<Void> a = executor.submit(task);
            Future<Void> b = executor.submit(task);
            a.get();
            b.get();
        }

        assertEquals(1, maxActive.get());
    }
}
~~~

**Java note:** `try (ExecutorService ...)` works on JDKs where `ExecutorService` implements `AutoCloseable` (Java 19+). On older JDKs, declare `ExecutorService executor = ...` and call `shutdown()/awaitTermination()` inside `finally`. Never run tests on a different JDK version than your project and assume all environments behave identically.

### 17.2. Controlled Lost-Update Test

With a fake repository whose `saveAll` replaces the list:

1. Seed `H0`.
2. Let A and B both read `H0` across a barrier.
3. Let A write `H0+A`, then B write `H0+B`.
4. Assert A was lost—proving **the failure mode without coordination**.
5. Wrap the full read/generate/write cycle in `ConversationLocks`.
6. Re-run and assert the final history contains both A and B in the order processed by the gate.

You do not need a real LLM to detect lost updates. If using a fake ChatModel, coordinate delays with latches/barriers instead of long `Thread.sleep` calls so tests stay reliable.

### 17.3. Multi-Instance Tests

Start two service instances sharing the same repository but using **separate** local `ConversationLocks`. Verify lost updates are reproducible without distributed coordination. Then enable queuing/distributed ownership and verify:

- Only one instance processes a given conversation at a time.
- If a lease expires while A is still running and B gets a new token, A's late commit is rejected.
- A pod crash mid-model-call does not wedge the queue permanently.
- Retrying the same request ID does not produce two turns or two tool side effects.
- Two distinct conversations still execute in parallel.

### 17.4. Streaming and DELETE Tests

Use a fake streaming model that emits one chunk and waits:

- Request A acquires processing rights and is actively streaming.
- Request B with the same ID must wait or receive a busy status.
- Client cancels A: the permit is released exactly once and the attempt status matches.
- Start `DELETE` while A is running: no memory write succeeds after the conversation becomes `DELETED`.
- Simulate an error after a few chunks: do not store the partial assistant text as a final answer unless policy allows it.

**Inspect the repository after every scenario**, not just HTTP status codes or chunk counts. A stream can be cancelled before the Memory Advisor writes the final assistant message; exact behavior depends on version and Advisor order.

## 18. Solution Selection Matrix

| Scenario | Starting Solution | When to Upgrade |
|---|---|---|
| Single-JVM Spring Boot demo, synchronous `call()` | Striped `ReentrantLock` per conversation | When scaling pods or throughput rises |
| Single JVM, WebFlux streaming | Per-conversation queue / async permit | When failover, leases, and persistence are needed |
| Multiple pods, strict turn order required | Durable queue partitioned by conversation ID | For multi-region / active-active setups |
| Multiple pods, short synchronous lock needed | Properly configured `JdbcLockRegistry` or `RedisLockRegistry` | When leases are long, pods pause, or stale writers appear: add fencing |
| Application store with version column | Optimistic `UPDATE ... WHERE version=...` | When long LLM calls cause frequent conflicts |
| Using Session Memory 2.1+ | Append-only event log, `appendEvents(expectedVersion)` | When semantic turn ordering is needed, still add a queue/gate |
| Tools sending email / booking | Tool-level idempotency keys | When outbox/saga is needed |
| Using RAG / Vector Store | Write primary source first, async versioned indexing | When immediate read-your-writes or instant deletion is required |

**There is no "one lock solves everything" option.** Choose based on required correctness guarantees, deployment topology, streaming model, cost, and operational complexity.

## 19. Common Pitfalls and Diagnostics

| Symptom | Root Cause | Remedy |
|---|---|---|
| Two replies succeeded yet part of history is missing | `saveAll` from old snapshot overwrote newer write | Serialize full cycle or use version-checked storage |
| Used `synchronized` yet still lost messages across two pods | Lock only guards one JVM | Distributed queue/gate with fencing |
| Locked around `save` yet output is still wrong | Two turns read `H0` before locking | Acquire ownership **before Advisor reads** |
| UI sent A then B yet history has B before A | Server arrival order differed from click order | Server sequence / turn queue |
| Unrelated request slowed down without sharing an ID | Striped hash collision or global lock | Increase stripes or use per-key gate; measure wait time |
| Stream returned Flux and unlocked immediately | `finally` wrapped Flux creation | Use subscription-scoped resource management |
| Unlock failed due to wrong thread | Used `ReentrantLock` across reactive callbacks | Thread-agnostic async permits |
| Distributed lock expired TTL and stale writer still wrote | Missing fencing at storage layer | Reject stale tokens at commit |
| Retry triggered two LLM calls | Missing attempt ID / idempotency | Deduplicate at boundary; avoid unconditional retries |
| Messages reappeared after DELETE | Old stream still allowed to write | `DELETING` state + block commits; coordinate with lock/lease |
| One turn caused tool to send email twice | Non-idempotent side effect | Dedicated idempotency at tool level |
| Vector Store misses newly added facts | Async indexing lag | Monitor lag; fall back to primary store |
| Session appended atomically yet B still replied from H0 | Model calls ran in parallel despite safe log appends | Serialize full turn if read-your-writes is required |
| Someone else grabbed owner's conversation lock | Missing auth/ownership check before gate | Authorize before queuing and re-check on execution |
| Costs rose without new users | Retries/conflicts re-invoked model | Track attempts and tokens per request ID |

## 20. Hands-On Exercises

### Exercise A — Demonstrate Lost Update

Build a test repository implementing `saveAll` with initial history `H0`. Simulate A and B both reading `H0`, then writing `H0+A` and `H0+B` sequentially. Explain why the final list lacks A. Re-read from the repository directly rather than inferring from model output.

**Pass criteria:** correctly identifies `saveAll` as a replacement write rather than an atomic append.

### Exercise B — Per-Conversation Locking

Build a 256-stripe `ConversationLocks` and `SerializedChatService`. Using a fake ChatClient/model with a short delay, run two requests on the same ID and two on different IDs. Observe wait times and final history.

**Pass criteria:** two requests with the same ID never overlap in the critical section; different IDs run in parallel absent stripe collisions.

### Exercise C — Streaming and Cancellation

Create a mock `ConversationPermitService` with async permits and wire it into `Flux.usingWhen`. Simulate normal completion, errors, and cancellation. Track release counts and active `RUNNING` attempts.

**Pass criteria:** permit never releases before stream ends, never releases twice, and never leaks if cancelled while queued.

### Exercise D — Two Instances and Lease Expiry

Have Pod A acquire lease token 41 and run a very slow model call; lease expires and Pod B acquires token 42. B commits first, A commits later.

**Pass criteria:** explains why TTL locks alone are unsafe, proposes storage-level fencing, and points out the limitation of `ChatMemoryRepository.saveAll`.

### Exercise E — Idempotency and Deletion

Send the same `requestId` twice for one turn while starting `DELETE`. Require the service not to call the model twice for the same attempt and not to write back once the conversation enters `DELETING`.

**Pass criteria:** attempt and `DELETE` states do not conflict; tools with side effects are independently protected.

### Exercise F — Session Memory and Optimistic Concurrency

Use `SessionRepository` or an equivalent fake API. Have two workers read version 10 and call `appendEvents(..., 10)`. One succeeds; the other gets `false`.

**Pass criteria:** explains the difference between "detecting a version conflict" and "ensuring model B saw A's answer before generating."

### Self-Check Questions

1. Why can `saveAll` cause a lost update between two requests sharing a conversation ID?
2. Is locking only around `saveAll` sufficient? Why or why not?
3. How does per-conversation locking differ from locking the entire application?
4. Why does a local `ReentrantLock` fail to protect two instances?
5. Can striped locks cause two distinct conversations to wait on each other?
6. Why must you not wrap a method **returning a `Flux`** in `finally { lock.unlock(); }`?
7. Which signals does `Flux.usingWhen` hook into for permit management?
8. Can a distributed lease expire while the model is still processing?
9. Does `ChatMemoryRepository.saveAll` accept a fencing token or `expectedVersion` in its signature?
10. Why does an optimistic version check at commit not always prevent stale LLM responses?
11. What guarantee does `SessionRepository.appendEvents(..., expectedVersion)` provide?
12. Why can retrying after a network error invoke a tool twice?
13. How should `DELETE` coordinate with an in-flight stream?
14. Why must ownership checks happen before queuing or Memory Advisor execution?
15. What consistency model does semantic memory from a Vector Store typically have relative to the primary store?
16. Which metrics reveal overly broad locking or excessive queue depth?

## 21. Summary

To protect conversation history under concurrent requests, treat **each conversation ID as a unit of coordination**. In the legacy ChatMemory API, `ChatMemoryRepository.saveAll(...)` **replaces the entire list**, so two requests reading stale history can overwrite each other. You must guard the **entire Memory Advisor read → model/tool execution → memory update cycle**, not just the final save call.

In a **single JVM**, use a per-key `ReentrantLock` or striped locks. For **streaming**, ownership must span the subscription until complete/error/cancel rather than unlocking as soon as the `Flux` is returned. Across **multiple instances**, use distributed queues/ownership, lock registries, or optimistic versioning paired with fencing where needed, while protecting `DELETE` and retries with attempt IDs and idempotency.

On **Spring AI 2.1+**, Session Memory brings an append-only event log and `appendEvents(..., expectedVersion)` to detect version conflicts, though it does not automatically turn parallel model turns into an ordered conversation. In every architecture, enforce authorization before reading history, protect personal data, track latency and cost, and clearly define consistency across ChatMemory, transcripts, summaries, and Vector Stores.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, repositories, conversation IDs, and deprecation status.
- [Spring AI Java API — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.1.0-SNAPSHOT/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll` contract replacing the list per conversation ID.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, session views, and conversation boundaries.
- [Spring AI Java API — SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): `getEventVersion`, `appendEvents(expectedVersion)`, and event ID idempotency.
- [Spring AI Reference — Session Memory Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): optimistic concurrency when writing state events.
- [Spring Integration — Distributed Locks](https://docs.spring.io/spring-integration/reference/distributed-locks.html): `LockRegistry`, JDBC/Redis/ZooKeeper, and leases.
- [Spring Integration — Redis Lock Registry](https://docs.spring.io/spring-integration/reference/redis.html): Redis distributed locks, expiration, and renewal.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): memory advisors, streaming, and conversation IDs.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `Flux.usingWhen`, lifecycle, and cancellation.
