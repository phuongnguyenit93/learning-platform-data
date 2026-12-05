# Distinguishing Thread Safety from Atomicity of Read, Modify, and Write

In an AI assistant application, two requests can update **the same conversation ID** concurrently. For example, a user might send two messages nearly simultaneously from two tabs, or a streaming flow might be re-subscribed on retry. Even when **ChatMemoryRepository** uses a thread-safe data structure such as `ConcurrentHashMap`, the final history **can still suffer lost updates** if the workflow consists of multiple separate steps: **read history → modify list → write back**.

This lesson belongs to the **Data Consistency** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module covers context management with **ChatMemory**, **ChatMemoryRepository**, **Advisors** attached to **ChatClient**, message windows, semantic memory retrieval with **Vector Store**, as well as privacy, cost, and consistency issues. This lesson focuses on the boundary between **thread safety of individual operations** and **atomicity of an entire logical update**, from in-memory stores to multi-instance databases.

> **Key rule:** "Every repository call is safe under multiple threads" **does not imply** "the entire read, modify, write cycle across multiple calls is atomic." To prevent lost updates, you must have a synchronization or concurrency-control mechanism **covering the right unit of data and the entire transformation**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **thread safety**, **atomicity**, **visibility**, **isolation**, **ordering**, **idempotency**, and **durability**.
2. Draw an execution schedule that exposes a **lost update** bug when two requests read the same snapshot.
3. Explain why `ConcurrentHashMap.get()` and `put()` are both thread-safe yet the combination `get → modify → put` does not automatically form a transaction.
4. Use `ConcurrentHashMap.compute(...)` with immutable data to perform atomic updates **per key within a single JVM**.
5. Distinguish **in-process locking** from multi-instance solutions such as **database transactions, row locks, optimistic locking/CAS, and serialization by conversation ID**.
6. Explain the limitations of `ChatMemoryRepository` and `MessageWindowChatMemory` in a ChatClient pipeline with multiple concurrent turns.
7. Build a **versioned update** example that protects data and detects contention errors.
8. Distinguish **request arrival order**, **AI response order**, **commit order**, and **displayed message order**.
9. Write unit tests that deterministically reproduce a lost update, then test the atomic solution.
10. Design strategies to prevent duplicate writes during **streaming, retries, tool calling, data deletion**, or multi-backend persistence.

Prerequisites: Java, Spring Boot, Concurrent Collections, ChatClient, ChatMemory, and SQL transaction fundamentals.

## 2. Context: One Conversation Used by Multiple Requests

A ChatClient can attach `MessageChatMemoryAdvisor`, using `MessageWindowChatMemory` to keep only a certain number of recent messages:

~~~mermaid
flowchart TD
    A["Request A: USER asks question 1"] --> C["ChatClient + Memory Advisor"]
    B["Request B: USER asks question 2"] --> C
    C --> M["MessageWindowChatMemory"]
    M --> R[("ChatMemoryRepository<br/>conversation ID → Message list")]
    C --> L["ChatModel"]
~~~

Suppose both A and B are authorized to use the same conversation ID. Two or more requests may read the exact same history, call ChatModel with their own prompts, and then append messages. If the AI results finish out of request arrival order, the stored history may **not match the order the user expects to see**.

**What needs to be evaluated is not just whether the collection throws an error.** You must verify whether each turn persisted all its messages, whether any turn was lost, whether messages remain in the right order, and whether a turn was executed or saved twice.

## 3. Concepts That Must Not Be Conflated

| Concept | Question It Answers | Example |
|---|---|---|
| **Thread safety** | Can multiple threads calling an API concurrently corrupt internal state/structure and violate the API contract? | A `ConcurrentHashMap` safely allows concurrent get/put calls |
| **Atomicity** | Is a logical transformation treated as a single indivisible step where intermediate states cannot be observed? | "Append exactly one message to history" as an atomic operation |
| **Visibility** | When one thread updates a value, do other threads see a consistent value under the Java Memory Model? | `volatile`, locks, and concurrent collections establish happens-before relationships |
| **Isolation** | To what extent do concurrent transactions observe each other's uncommitted or concurrent changes? | `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` |
| **Ordering** | Are events assigned a deterministic order and preserved when persisted? | `turn_sequence` per conversation |
| **Idempotency** | Does retrying the same logical turn produce unwanted additional side effects? | Two HTTP retries with the same `turnId` do not duplicate messages |
| **Durability** | Does committed data survive process restarts and server crashes? | Persistent JDBC/DB storage vs. in-memory store |
| **Application consistency** | Do business invariants still hold after handling concurrency? | Each turn has only one accepted final outcome |

A system can be **thread-safe yet not atomic at the business level**. Conversely, a SQL `UPDATE` may be atomic on a single row, yet if the API accepts someone else's conversation ID by mistake, it **still fails authorization**.

### 3.1. Thread-Safe Does Not Automatically Make the Whole Workflow Linearizable

A **linearizable** operation can be viewed as taking effect at a single point in time between its invocation and completion. Many concurrent collections provide atomic contracts for **specific individual methods**, such as `ConcurrentHashMap.compute` on a single key. However, a workflow made of **multiple consecutive method calls** does not automatically share a single linearization point.

Even when `get()`, `put()`, and `remove()` each behave properly on their own, the caller can still introduce bugs if it does:

~~~text
1. get(key)
2. modify the value in a local variable
3. put(key, newValue)
~~~

This is exactly where developers get tripped up when customizing ChatMemoryRepository.

## 4. Lost Update: Two Requests Reading the Same Snapshot

Initially:

~~~text
Conversation c-01:
  [U1, A1]
~~~

Two requests A and B both want to append a UserMessage:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant R as Repository
    participant B as Thread B
    A->>R: get(c-01) → [U1,A1]
    B->>R: get(c-01) → [U1,A1]
    A->>A: nextA = [U1,A1,UA]
    B->>B: nextB = [U1,A1,UB]
    A->>R: save(c-01,nextA)
    B->>R: save(c-01,nextB)
    Note over R: If save replaces the snapshot,<br/>the result may only contain UB
~~~

If the repository uses **full-snapshot replacement**, the final result can be:

~~~text
Expected:
  [U1, A1, UA, UB]    (or UB, UA depending on ordering rules)

Actual possible result:
  [U1, A1, UB]        (UA is lost)
~~~

This is an **execution schedule illustrating a lost update**, not a claim that every `ChatMemoryRepository.saveAll(...)` backend always replaces snapshots or always loses messages. An append-only backend, a guarded transaction, or an event-log design may behave differently. The lesson lies in the **application-level read–modify–write sequence** without synchronization.

### 4.1. Why Is This Bug Hard to Spot?

The application may:

- throw no exceptions, because both writes are valid at the API level;
- return two valid answers to two separate HTTP requests;
- only miss one message in history on the subsequent turn;
- surface only when a user says "You just forgot my previous question";
- occur only under load or overlapping requests, making it hard to reproduce in sequential debugging.

**Re-reading the repository after a turn** is necessary to spot missing messages in history, and you should still write proactive tests that force two requests to read the same initial state.

## 5. Java Example: ConcurrentHashMap Can Still Lose Updates

Here is a pure Java example, without Spring AI dependencies, to show the mechanism clearly:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

public final class UnsafeHistoryStore {

    private final ConcurrentHashMap<String, List<String>> history =
            new ConcurrentHashMap<>();

    public void append(String conversationId, String message) {
        // get() is thread-safe ...
        List<String> snapshot = new ArrayList<>(
                history.getOrDefault(conversationId, List.of()));

        snapshot.add(message); // mutates a local copy

        // ... put() is also thread-safe, but the whole sequence is NOT atomic.
        history.put(conversationId, List.copyOf(snapshot));
    }

    public List<String> get(String conversationId) {
        return history.getOrDefault(conversationId, List.of());
    }
}
~~~

If two threads run `append("c-01", ...)` concurrently, both can retrieve the list before either writes back. As a result, **each thread writes a valid list**, yet the second write inadvertently drops the message added by the first.

**The good part:** the example copies the list and stores `List.copyOf`, so no mutable `ArrayList` is shared across threads. The Map structure is not corrupted, yet **the update logic is still wrong**. This is the clearest illustration of the difference between **data-structure safety** and **business-level atomicity**.

### 5.1. Are synchronizedList or volatile Enough?

Not automatically:

~~~java
// Only provides visibility for the reference/variable, not atomic increment:
volatile int count = 0;
// count++ still consists of read, compute, write.
~~~

Similarly, `Collections.synchronizedList(...)` synchronizes individual `list.add` or `list.get` calls, but **iterating and modifying across multiple calls** still requires a unified lock block according to the collection's contract.

Counter example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();
int value = counter.incrementAndGet(); // a single atomic increment
~~~

`AtomicInteger.incrementAndGet()` solves a simple counter increment, but it **does not turn ChatMemoryRepository.read → ChatModel.call → save into an atomic transaction**.

## 6. How to Fix It in a Single JVM: ConcurrentHashMap.compute

For a custom in-memory store, `ConcurrentHashMap.compute(key, fn)` lets you **compute and replace the value for a single key atomically** per Java's contract:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

public final class AtomicInMemoryHistoryStore {

    private final ConcurrentHashMap<String, List<String>> history =
            new ConcurrentHashMap<>();

    public void append(String conversationId, String message) {
        history.compute(conversationId, (id, current) -> {
            List<String> next = new ArrayList<>(
                    current == null ? List.of() : current);
            next.add(message);
            return List.copyOf(next);
        });
    }

    public List<String> get(String conversationId) {
        return history.getOrDefault(conversationId, List.of());
    }
}
~~~

Advantages of this approach:

1. Every update on the **same key** via `compute` executes atomically according to `ConcurrentHashMap`'s contract.
2. The remapping function does minimal work—creating a new list and returning the next state—without calling ChatModel or performing I/O.
3. The returned list is **immutable at the interface**, preventing another thread from secretly mutating a shared `ArrayList` after it has been stored.
4. Different conversation keys can be processed concurrently, naturally partitioning by ID.

**Do not do the following inside `compute`:** make network calls, run slow database queries, invoke an AI model, mutate the same Map from inside the remapping function, or hold a long blocking resource. Other updates on the Map may be blocked for the duration of remapping.

### 6.1. Limitations of compute

`compute` only protects **a single Map instance inside one JVM**. If the application runs two pods:

~~~text
Pod A: ConcurrentHashMap A
Pod B: ConcurrentHashMap B
~~~

then **the two Maps hold two independent states**. They do not share history; `compute` provides no inter-process synchronization. If both pods talk to the same underlying JDBC/Redis repository, locking on a local Map also **does not automatically protect operations on the shared backend**.

Moreover, an AI turn involves multiple I/O steps and commit points; `compute` is unsuitable for holding a lock across model inference time.

## 7. Spring AI Example: One Chat Turn Is Multiple Operations

With Spring AI's ChatMemory API (legacy line), an application might do:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import java.util.List;

void processTurn(
        ChatMemory memory, String conversationId,
        String userText) {

    memory.add(
            conversationId,
            new UserMessage(userText));

    List<Message> promptHistory =
            memory.get(conversationId);

    // Call ChatModel using promptHistory ...
    // Then save AssistantMessage.
}
~~~

Or the application uses `MessageChatMemoryAdvisor` with `ChatClient`, where retrieving history and updating messages are managed by the Advisor.

**Both approaches must account for concurrent turns.** Critical steps can span a large time window:

~~~text
Request A:
  read history -- send prompt to ChatModel -- receive response -- write history

Request B:
       read history -- send prompt to ChatModel -- receive response -- write history
~~~

While the two model calls overlap, both can be built from the same snapshot. Even if the backend **does not lose data**, A's and B's responses may **be completely unaware of each other's turn**. This is an issue of **consistency of the context the model actually uses**, not merely message persistence.

### 7.1. MessageWindowChatMemory and Read–Modify–Write

`MessageWindowChatMemory` caps the number of Messages according to a window policy while preserving `SystemMessage`s per the implementation's rules and avoiding splitting across a turn when evicting messages. The `maxMessages` limit is a **history retention rule**, **not a concurrency protocol**.

For example, if two threads concurrently:

1. read the same list before truncation;
2. add different messages;
3. each thread computes its retained window;
4. save their computed results;

then depending on the backend and implementation, you can see **lost updates**, **dropping an entire turn**, or a window that does not reflect the intended operation order. **Never assume** that windowing itself deduplicates or serializes AI turns.

### 7.2. Repository Thread Safety Does Not Guarantee End-to-End Pipeline Atomicity

Spring AI documentation notes that `InMemoryChatMemoryRepository` stores messages using a **ConcurrentHashMap**. That describes the **storage structure**. It is **not** a contract guaranteeing that any combination of `findByConversationId`, `saveAll`, `deleteByConversationId`, and model calls runs as a single transaction.

For **JDBC, Redis, MongoDB**, and other backends, check the contract of the specific implementation: persistence may have its own transaction, locking, or append behavior. **Do not assert with certainty that a given repository loses updates without evidence from its implementation or concurrency tests.**

### 7.3. Choosing the Right Conversation ID Scope

For every operation:

- the server must authenticate the user/tenant and verify authorization for the conversation ID;
- two different users must never accidentally share a default ID;
- the same ID may only be used by actors authorized under policy;
- an unguessable key does not replace a permission check.

Incorrect conversation authorization is a **data isolation** vulnerability, independent of lost updates.

## 8. Using synchronized or Lock: How Far Does It Reach?

If an entire conversation is handled inside **a single JVM**, you can guard a block of code with a lock per conversation ID:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;

public final class LocalConversationLocks {

    private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    public void runExclusive(String conversationId, Runnable task) {
        ReentrantLock lock = locks.computeIfAbsent(
                conversationId, ignored -> new ReentrantLock());

        lock.lock();
        try {
            task.run();
        }
        finally {
            lock.unlock();
        }
    }
}
~~~

If **all writers and readers that require protection** share the same `LocalConversationLocks` instance, `task` runs sequentially for the same conversation ID within that JVM. However:

1. **Two different pods have two separate lock maps**; shared Redis/JDBC can still receive concurrent requests.
2. A lock only protects code paths that **actually acquire the lock**. A Memory Advisor writing straight to the repository without going through the wrapper can still interleave.
3. The lock map can grow unboundedly with the number of conversations. **Do not remove a lock immediately after `unlock`** if another thread may still be waiting on that same lock object; eviction needs a safe lifecycle mechanism.
4. If `task` includes a ChatModel call taking tens of seconds, locking can cause severe latency, resource exhaustion, and difficult cancellation.
5. `ReentrantLock` does not create a JDBC/Redis transaction and does not guarantee that I/O across multiple stores succeeds or rolls back together.

**When is it usable?** Single-instance demos; very short in-memory updates; or systems that already route all turns for a conversation to the same process. For multi-instance production services, synchronization is needed at the **data store / distributed coordination layer**, not just by placing `synchronized` around a service bean.

### 8.1. Do Not Hold a Lock Across a Network Call Without Explicitly Choosing the Trade-Off

Consider:

~~~text
lock(conversation)
  read history
  await ChatModel.call()   ← can be very slow
  save result
unlock(conversation)
~~~

This can serialize a conversation, at the cost of **head-of-line blocking**, timeouts, and lock cleanup responsibility when a worker fails. If you want **at most one active turn per conversation**, use an explicit **turn queue/lease** with clear state transitions rather than holding a SQL transaction or JVM monitor across a network call.

## 9. Using a Database to Protect Read–Modify–Write

When multiple JVMs share the same database, transactions and constraints can form the foundation for atomicity. However, **`@Transactional` is not magic**: you must ensure all guarded statements share the same transaction/resource, pick the right isolation/locking mode, and handle conflicts.

### 9.1. Atomic SQL Statement

Example of a counter in PostgreSQL:

~~~sql
UPDATE app_conversation
   SET accepted_turn_count = accepted_turn_count + 1
 WHERE conversation_id = :id;
~~~

The increment happens **directly inside a single UPDATE statement**, avoiding this pattern:

~~~sql
SELECT accepted_turn_count FROM app_conversation WHERE conversation_id = :id;
-- Java: count = oldCount + 1
UPDATE app_conversation SET accepted_turn_count = :count WHERE conversation_id = :id;
~~~

The counter example only illustrates **moving the modification into the write statement itself**; it does not mean a Message list's ordering or completeness is already protected. Persisting a transcript requires its own schema and invariants.

### 9.2. Optimistic Locking: Write Only If the Version Has Not Changed

An application can store a versioned snapshot. The following schema is an **application-defined custom schema**, **not the default Spring AI JDBC ChatMemoryRepository schema**:

~~~sql
CREATE TABLE app_conversation_snapshot (
    conversation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    messages_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Two requests both read `version = 7` and build their own new JSON. Only the first request to write advances the version:

~~~sql
UPDATE app_conversation_snapshot
   SET messages_json = CAST(:next_json AS jsonb),
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE conversation_id = :conversation_id
   AND tenant_id = :tenant_id
   AND owner_user_id = :owner_user_id
   AND version = :expected_version;
~~~

Check the **updated row count**:

- `1`: the data was replaced and the version incremented in **a single SQL UPDATE**.
- `0`: the record changed, does not exist, is unauthorized, or is in a disallowed state; **never silently treat this as a successful write**.

Diagram:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant D as DB row version=7
    participant B as Request B
    A->>D: SELECT snapshot, version=7
    B->>D: SELECT snapshot, version=7
    A->>D: UPDATE ... WHERE version=7
    D-->>A: updated=1, version=8
    B->>D: UPDATE ... WHERE version=7
    D-->>B: updated=0 (conflict)
    Note over B: Re-read and recompute or return conflict
~~~

**Strength:** no silent overwrites as in the lost-update example. **Limitation:** after a conflict, the caller must decide whether to **re-read and recompute** or return an error / enqueue the turn. If the new data is an AI answer generated from the old snapshot, **do not simply retry writing the exact same answer** and assume the context is still valid.

### 9.3. Java Example: CAS with JdbcTemplate

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.jdbc.core.JdbcTemplate;

public final class VersionedSnapshotWriter {

    private final JdbcTemplate jdbc;

    public VersionedSnapshotWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void saveIfUnchanged(
            String conversationId,
            String authenticatedTenantId,
            String authenticatedUserId,
            long expectedVersion,
            String nextMessagesJson) {

        int rows = jdbc.update("""
                UPDATE app_conversation_snapshot
                   SET messages_json = CAST(? AS jsonb),
                       version = version + 1,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE conversation_id = CAST(? AS uuid)
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND version = ?
                """,
                nextMessagesJson,
                conversationId,
                authenticatedTenantId,
                authenticatedUserId,
                expectedVersion);

        if (rows != 1) {
            throw new OptimisticLockingFailureException(
                    "Conversation changed or not available");
        }
    }
}
~~~

**Explanation:** `nextMessagesJson` must be produced by a controlled serializer with validated data. This lesson does not build a serializer for Message classes because different message types carry media or tool data with distinct contracts. This API only illustrates an **application-owned snapshot store**, not a drop-in replacement for an arbitrary ChatMemoryRepository implementation.

In production, add state conditions (ACTIVE/not expired) and return an appropriate error message without leaking whether a conversation belongs to another user. In multi-tenant setups, never let the client supply `authenticatedTenantId` or `authenticatedUserId` directly; derive them from the verified security principal.

### 9.4. Are Writing Memory and Incrementing Version Across Two Stores Truly Atomic?

**Not by default.** For example:

~~~text
1. UPDATE app_conversation SET version=version+1  (DB A)
2. ChatMemoryRepository.saveAll(...)               (Redis or DB B)
~~~

If step 1 succeeds but step 2 fails, version and history can drift out of sync. Conversely, if writing history succeeds and incrementing the version fails, the caller may retry and create duplicates.

You can only call it "one transaction" when all data being modified **participates in the same true transaction** with unified commit/rollback. Across Redis + JDBC or Vector Store + JDBC, you typically need **outbox/saga, per-step state, idempotent retries, or reconciliation**. Never treat `@Transactional` on a service method as proof of atomicity across multiple backends.

## 10. Pessimistic Locking: SELECT FOR UPDATE

Another option is to **lock the conversation row** inside a short transaction and then perform the related writes:

~~~sql
BEGIN;

SELECT version
  FROM app_conversation_snapshot
 WHERE conversation_id = :id
 FOR UPDATE;

-- Read/validate state and run UPDATE in the same transaction.

COMMIT;
~~~

In PostgreSQL, `FOR UPDATE` locks the selected row to block other transactions from updating or deleting it until the transaction ends. Keep these caveats in mind:

1. **The row must already exist** in order to be locked. For a new conversation, create a registry/record first or use an appropriate synchronization approach.
2. **Every writer must follow the same locking protocol** or sufficiently strong database constraints; another component bypassing the transaction can still cause history drift.
3. Locks are held until commit/rollback, so **do not hold them during long network calls to ChatModel**.
4. Higher isolation levels can trigger **serialization failures** and require retrying the **entire transaction**, not just the final UPDATE statement.
5. Locking a registry row **does not automatically lock** a Redis key or entries in a VectorStore.

### 10.1. @Transactional and Isolation

Service skeleton example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConversationCommitService {

    private final ConversationCommitDao dao;

    public ConversationCommitService(ConversationCommitDao dao) {
        this.dao = dao;
    }

    @Transactional
    public void commitPreparedTurn(
            String conversationId,
            String authenticatedOwner,
            PreparedTurn turn) {
        dao.lockConversationRow(conversationId, authenticatedOwner);
        dao.ensureTurnNotCommitted(turn.turnId());
        dao.appendTurnEvents(turn);
        dao.markTurnCommitted(turn.turnId());
    }
}
~~~

`ConversationCommitDao` and `PreparedTurn` are **hypothetical application types**, not Spring AI APIs. The DAO methods must share the **same DataSource and transaction** for this skeleton to hold. Only perform short, verifiable I/O inside the database supporting that transaction. **Never call ChatModel inside this commit method.**

### 10.2. Choosing Optimistic or Pessimistic?

| Strategy | Best When | What Must Be Controlled |
|---|---|---|
| **Optimistic version/CAS** | Contention is infrequent; you want to avoid holding locks | Conflict detection, re-reading, recomputing, bounded retries |
| **Pessimistic row lock** | Short operations must commit in order under high contention | Lock contention, timeouts, deadlocks, transaction scope |
| **Atomic SQL append** | Schema stores each message/event independently | Unique keys, ordering, and idempotency |
| **Queue by conversation ID** | AI turns in the same conversation should run sequentially | Queue durability, throughput, crash recovery |
| **In-JVM lock** | Single instance and very short critical sections | Does not protect other pods; avoid leaking lock objects |
| **Distributed lease + fencing token** | Long work must be coordinated across multiple instances | Monotonic tokens, validation at write time, lease expiry |

There is no single best mechanism for every workload. Start by **defining your invariants**, then choose a technique that satisfies them at acceptable cost and complexity.

## 11. Append-Only Event Log and Message Ordering

One way to avoid "overwriting the whole history" is to store **immutable events** and reconstruct prompts from the committed event set. Example:

~~~sql
CREATE TABLE app_conversation_event (
    conversation_id UUID NOT NULL,
    event_seq BIGINT NOT NULL,
    turn_id UUID NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    payload_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (conversation_id, event_seq)
);

CREATE UNIQUE INDEX uq_conversation_turn_event
    ON app_conversation_event (
        conversation_id, turn_id, event_type
    );
~~~

This is an **illustrative schema**. A unique key on `turn_id, event_type` only fits when each turn has **at most one event of each type**. With tool calling that emits multiple **TOOL_CALL/TOOL_RESULT** steps, add `step_index` or `event_id` to distinguish valid events rather than letting that constraint drop tool events.

### 11.1. event_seq Must Be Allocated Safely by the Server

If two workers both compute `MAX(event_seq) + 1` and then insert, they can pick **the same number**. The primary key will reject at least one write; that does not mean the system automatically handles retries or preserves order.

One way to allocate sequence numbers is a per-conversation counter/registry row with atomic SQL:

~~~sql
UPDATE app_conversation
   SET last_event_seq = last_event_seq + 1
 WHERE conversation_id = :id
 RETURNING last_event_seq;
~~~

Then insert the event in the **same database transaction** if sequence allocation and event persistence must succeed together. Handle transaction rollbacks as well as ID and authorization rules. If using a global database sequence, numbers may have gaps or may not reflect the desired commit order; choose your ordering contract explicitly.

### 11.2. An Event Log Does Not Automatically Solve Stale Context

Append-only prevents overwriting previously stored events and aids auditing. Even so:

~~~text
A and B both read up to event_seq=10.
A generates an answer based on history 1..10.
B also generates an answer based on history 1..10.
Both A and B validly append events afterward.
~~~

Even though **no message is lost**, B's answer **was not informed by A's answer at all**. If business logic requires a linear conversation thread, you must **serialize turns**, check `parent_version`, or explicitly branch when two turns race.

### 11.3. Storing a Turn with Explicit Relationships

For an assistant with tools, a turn can consist of:

~~~text
turn-42:
  USER               seq=101
  ASSISTANT_TOOL_CALL seq=102, toolCallId=tool-1
  TOOL_RESULT         seq=103, toolCallId=tool-1
  ASSISTANT_FINAL     seq=104
~~~

Do not rely solely on `created_at` or the return order of a VectorStore similarity search to reconstruct a tool-calling loop. You need an event sequence, turn ID, toolCallId, payload type, and supporting schema. In Spring AI 2.1, **Session Memory** is designed around a session/event-log model and is the recommended choice for new applications; legacy `ChatMemory` is deprecated.

## 12. Three Kinds of Ordering in a Conversation

A conversation can become wrong even when not a single message is lost. Distinguish:

1. **Arrival order:** the server receives request A before B.
2. **Snapshot order:** which history version A and B used to build their prompts.
3. **Completion/commit order:** whether the model finishes or the database commits A or B first.

Example:

~~~text
10:00:00.000  Server receives A: "I want to learn JDBC."
10:00:00.050  Server receives B: "Give me an example of it."
10:00:00.100  B reads history before A completes.
10:00:00.300  B finishes; does not know "it" is JDBC.
10:00:01.500  A finishes.
~~~

If you merely save both responses in completion order, the history can be **complete yet contextually nonsensical**. Even if sorted by request arrival order, B's answer was still generated without seeing A.

### 12.1. Per-Conversation Linear Contract

A simple educational assistant can enforce: **each conversation processes only one logical turn at a time**. When B arrives while A is running:

~~~text
Accept A → RUNNING A → COMMIT A
          Accept B (queued)
                       → load history including A
                       → RUNNING B → COMMIT B
~~~

This can use a **queue partitioned by conversation ID** or a single worker/actor per conversation. B's latency increases, but B receives the proper context. Design the queue for durability and worker crash recovery.

### 12.2. Conditionally Accepting Parallel Processing

Another system may permit parallel conversation branches. In that case, store:

- `turn_id` and actor/tenant;
- `parent_version` or `based_on_event_seq` of the snapshot used to construct the prompt;
- `attempt_id` on retries;
- model result and commit timestamp;
- branch relationships or display order defined by business rules.

If B was generated from version 12 while A already committed version 13, the system can **accept an independent branch**, mark B as **stale**, or ask the user to resend. **Never silently overwrite version 13 with a version 12 snapshot.**

### 12.3. Display Time Differs from Commit Time

In HTTP streaming, the user may **already see part of the answer** before the transaction committing the final result succeeds. If commit fails due to a version conflict, you cannot "unsend" streamed tokens the way SQL rolls back.

Therefore, define:

1. Is a streaming response that emitted chunks but has not committed considered final?
2. How does the UI represent **Processing**, **Completed**, and **Retry needed** states?
3. If a conflict occurs, does the system keep the response on a branch or reject the commit?
4. Does retry policy allow calling the model again and incurring further cost?

**Database transactions and user experience do not share the same atomicity boundary.** This is why rigorous applications must define a **turn protocol**, not just a single `UPDATE` statement.

## 13. Idempotency: Two Executions Do Not Mean Two Logical Turns

A request may be sent again because:

- the browser timed out while the server kept running;
- a proxy or client retried the request;
- a Reactor `Flux` was subscribed to multiple times;
- ChatClient or the provider performed a retry;
- a worker crashed after committing but before sending the HTTP response.

Using only a conversation ID, the system **cannot distinguish** "two genuinely different questions" from "two attempts to process the same question."

### 13.1. turnId, Idempotency Key, and attemptId

| Identifier | Scope | Purpose |
|---|---|---|
| `conversationId` | Entire conversation | Selects memory / event stream |
| `turnId` | One accepted logical turn | Identifies the exact turn to commit |
| `idempotencyKey` | Caller request within user/tenant scope | Detects resubmission of the same turn |
| `attemptId` | One model/workflow execution | Distinguishes retries, failures, and cost |
| `parentVersion` | Snapshot the model relied on | Detects whether context changed |

Business table pattern:

~~~sql
CREATE TABLE app_chat_turn (
    turn_id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    parent_version BIGINT NOT NULL,
    state VARCHAR(16) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    committed_at TIMESTAMPTZ,
    UNIQUE (tenant_id, owner_user_id,
            conversation_id, idempotency_key),
    CONSTRAINT ck_turn_state
        CHECK (state IN (
            'ACCEPTED', 'RUNNING', 'COMPLETED',
            'FAILED', 'CANCELLED', 'CONFLICT'))
);
~~~

When receiving the same key again, the server queries the **existing turn** and applies its policy to return the stored status/result rather than **starting a new model turn by default**. The idempotency key must be scoped to the **authenticated actor**, preventing user A from discovering user B's result by guessing a key.

**Note:** a unique constraint only prevents **creating two rows with the same key**. It **does not automatically prevent two workers from both calling the model** for the same row unless worker claim/lease logic is tightly designed. External side effects like sending emails or payments need their own idempotency at the target service.

### 13.2. Distinguishing CAS Retry from ChatModel Retry

When `UPDATE ... WHERE version = expected` hits a conflict, there are two kinds of retries:

1. **Update-transaction retry:** read the latest snapshot and recompute a pure state update. Suitable for incrementing a counter or appending an already finalized event.
2. **Full AI-turn retry:** read the latest history, resend the prompt to ChatModel, and generate a new answer. Consumes tokens, may produce different text, and requires a UI policy if streaming already sent partial output.

**Do not confuse the two retry types.** For an answer generated from stale data, automatically retrying only the SQL write can "successfully save" an answer whose **context is already outdated**.

## 14. Streaming and Memory Advisors Complicate Consistency

`chatClient.prompt().stream().content()` typically returns a **Flux**. With a cold source, **each subscription can trigger another execution**. For example:

~~~java
Flux<String> answer = chatClient.prompt()
        .user("Explain RAG and memory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .stream()
        .content();

// ANTI-PATTERN: can trigger two executions on a cold Flux.
answer.subscribe(chunk -> collectForLogging(chunk));
return answer; // WebFlux may subscribe again.
~~~

This snippet assumes a method returning `Flux<String>`; `collectForLogging` is an illustrative function. Do not use the anti-pattern above in production.

**The right way to observe** is to attach operators to the same Publisher used by the primary subscriber:

~~~java
return answer
        .doOnSubscribe(subscription ->
                metrics.onSubscription())
        .doOnNext(chunk ->
                metrics.onChunkReceived(chunk.length()))
        .doOnError(error ->
                metrics.onStreamError())
        .doFinally(signal ->
                metrics.onStreamFinished(signal));
~~~

`metrics` is an application-defined service. These operators do not create a second subscriber, though if the Publisher is subscribed to multiple times, they will also run multiple times. **Do not infer how many times ChatModel was called solely from chunk counts.**

### 14.1. Cases That Must Be Specified

| Scenario | What Can Happen | Invariant to Verify |
|---|---|---|
| Stream completes | Final response exists | Turn is committed at most once |
| Stream errors after several chunks | UI received partial output | Do not mark final unless completion criteria are met |
| Client cancels | Upstream may stop while prior side effects remain | Record CANCELLED state and handle active writer |
| `retry(1)` | May re-subscribe and call the model again | Attempt ID, retry budget, no duplicate writes |
| Two tabs same ID | Two history snapshots out of order | Serialize turns or enforce parentVersion |
| Tool called | Tool may have external side effects | Tool-call ID, idempotency, and tool authorization |
| VectorStore memory | May index duplicate Documents | Stable source event/turn ID and cleanup policy |

### 14.2. Tool Calls and Event Ordering

A turn can contain:

~~~text
USER → ASSISTANT_TOOL_CALL → TOOL_RESULT → ASSISTANT_FINAL
~~~

Do not save only the final answer and assume raw tool logs can be inferred later. If you need auditing or exact replay, use a **Session Memory/event log** that supports structure, toolCallId, and sequences. For tools with real-world side effects (placing orders, sending emails), ChatMemory transactions **do not protect** the tool's side effects.

## 15. Consistency During Deletion and Data Retention

Suppose a TTL job or user requests deletion of a conversation:

~~~mermaid
sequenceDiagram
    participant A as Chat request A
    participant R as Conversation registry
    participant J as Cleanup job
    participant M as ChatMemoryRepository
    A->>R: Check ACTIVE and authorization
    A->>M: Read history
    J->>R: Transition state=DELETING
    J->>M: deleteByConversationId(id)
    A->>M: Late write of AssistantMessage
    Note over M: Data may reappear
~~~

This bug is **write-after-delete**, not merely a lost update. A thread-safe repository can still accept a write occurring **after** a delete entirely legally under its per-method contract.

To prevent this:

1. **Conversation registry** stores `state`, owner/tenant, version, and expiration.
2. When deletion starts, transition to **CLOSING/DELETING** so no new turns are accepted.
3. Track in-flight turns; wait for or cancel them and guard the **final write path** with state checks or fencing.
4. Perform physical deletion only once no writer can write back.
5. Retry/reconcile deletion if a backend or process fails.

**Checking state only before sending the prompt is insufficient** for a long-running model call. If the commit-time state check and the repository write are two separate operations, a race remains between them; synchronize at the persistence point or via writer coordination.

### 15.1. Memory Repository and VectorStore Are Two Separate Storage Locations

A system may update:

~~~text
ChatMemoryRepository: append USER/ASSISTANT
VectorStore: index conversation facts or summary
Conversation registry: update state/version
~~~

These three steps are not in a single transaction by default. If VectorStore succeeds while ChatMemory fails, a **semantic memory fact** can exist even though the turn was never accepted as complete. Conversely, history may contain the prompt while the vector index lags behind.

When the two stores must converge consistently over time, you can use:

- **Outbox:** commit the message/turn and the indexing event in the same source transaction; a worker indexes vectors asynchronously and retries by event ID.
- **Saga/workflow:** persist per-step state, retries, and compensation if needed.
- **Reconciliation job:** detect missing or orphaned Documents via `source_event_id`.
- **Version/provenance:** attach source, actor, timestamp, and approved status before injecting facts into prompts.

Never let vector similarity search decide which event is "committed" or "latest"; it searches by semantic similarity and generally does not preserve business ordering.

### 15.2. Is a Distributed Lock or Lease Enough?

Redis or a coordinator can grant a **temporary lease** for a worker to process a conversation. However, you must account for:

- **Lease expiration** while worker A is still running ChatModel.
- Worker B acquires a new lease and starts a new turn.
- Worker A returns, thinks it still holds ownership, and writes stale results.
- Network partitions making it impossible to know for sure whether A is alive or dead.

When strong safety is needed, combine a **monotonically increasing fencing token** with token/version validation **at the commit point**: the backend must reject writers presenting stale tokens. A random UUID used to identify a worker **is not** an ordered fencing token; tokens need a proper allocation and comparison mechanism.

**Do not hold a Redis lock across an AI call and assume the lock TTL is enough.** Locks only help when every writer obeys the protocol and the storage backend itself enforces write validity.

## 16. A Controlled Conversation Turn Workflow

For products requiring consistent history, you can define a **protocol** like this:

~~~mermaid
flowchart TD
    A["HTTP request + authenticated actor"] --> B["Verify tenant, owner, conversation ACTIVE"]
    B --> C{"Idempotency key already exists?"}
    C -->|"Yes"| D["Return existing turn status/result"]
    C -->|"No"| E["Create turnId, state ACCEPTED"]
    E --> F["Queue / claim turn by conversation"]
    F --> G["Read history with version and scope"]
    G --> H["ChatModel: call or stream"]
    H --> I{"Commit still valid?"}
    I -->|"No"| J["CONFLICT/FAILED, no silent overwrite"]
    I -->|"Yes"| K["Commit event/message + version, once"]
    K --> L["Emit outbox event to update VectorStore"]
    L --> M["Mark COMPLETED and return result"]
~~~

With **streaming**, "return result" in the diagram may begin before commit; in that case, clearly mark data as **partial** and define how errors are reported if the final commit fails. Any protocol must specify when the user is allowed to view or start the next turn.

### 16.1. Invariants That Should Be Written as Test Criteria

| Invariant | Explanation |
|---|---|
| **No lost updates** | A committed turn is never silently overwritten or lost to another turn |
| **No duplicate finals** | A `turnId` has at most one accepted final answer |
| **No tenant mixing** | Actor A never reads/writes B's conversation or Documents |
| **No stale overwrites** | A writer based on an older version never replaces a newer snapshot without reporting a conflict |
| **No resurrection** | A DELETING/DELETED conversation receives no new messages from an old worker |
| **Meaningful ordering** | Events have explicit sequences or branch/parent relationships |
| **Explicit error states** | Timeouts/cancellations/retries never silently become COMPLETED |
| **Cross-store reconciliation** | Vector facts point to sources that remain authorized and in a valid state |

**Consistency guarantees must be stated concretely.** For instance, an experimental chat might tolerate eventual consistency for semantic memory, but it must never tolerate showing data from the wrong tenant.

### 16.2. Avoid Calling the Model Inside a Long Transaction

Avoid:

~~~text
BEGIN TRANSACTION
SELECT ... FOR UPDATE
  -> call LLM for 20–60 seconds
  -> call external tools
  -> write data
COMMIT
~~~

Instead, **claim the turn** in a short transaction → call the model outside any transaction → **commit with version/lease/state checks** in a short transaction. If the product requires one active turn per conversation, a queue/turn registry prevents ambiguous piling up without holding a database row lock across network calls.

## 17. Comparing Storage and Consistency Options

| Storage Option | Can Be Thread-Safe? | Can Guarantee Atomic RMW? | What Needs Further Verification |
|---|---|---|---|
| **ConcurrentHashMap** | Yes, per API contract | `compute` per key; `get + put` no | Single JVM, no durability |
| **InMemoryChatMemoryRepository** | Uses ConcurrentHashMap per Spring AI docs | Does not imply whole-turn atomicity | add/get/save contract and version's window behavior |
| **JDBC repository** | DB handles concurrent requests | Depends on transactions, locks, and repository writes | Isolation, row locks, conflicts, message ordering |
| **Redis repository** | Single Redis commands have atomic semantics | Multi-command flows need Lua/transactions/CAS or another protocol | TTL, key layout, retries, multi-instance |
| **MongoDB repository** | Driver/server handle concurrent access | Atomicity at document/transaction scope used | Version filters, document updates, indexes |
| **VectorStore** | Multi-threaded read/write depending on backend | Does not imply atomicity with ChatMemory | ID/provenance, upsert semantics, deletion, filtering |
| **Session event store** | Depends on implementation | Can be designed for atomic append/sequence | Turn boundaries, tool events, conflicts/transactions |

**Do not equate database capabilities with Spring AI repository contracts.** PostgreSQL supporting transactions does not mean every `ChatMemoryRepository.saveAll` call locks a conversation properly, and Redis supporting Lua does not mean a Spring AI adapter uses Lua to guard the whole read–modify–write cycle.

## 18. Concurrency Testing Without Relying on Luck

Concurrency tests that merely spin up two threads and hope they overlap "at just the right time" easily **pass falsely**. A better approach is to use **`CountDownLatch`**, `CyclicBarrier`, or a fake repository with explicit gates to **force both workers to read the same old snapshot**.

### 18.1. Test Proving That get–put Has a Lost Update

JUnit 5 + AssertJ example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class HistoryAtomicityTest {

    @Test
    void getThenPutCanLoseOneAppend() throws Exception {
        String id = "conversation-test";
        var store = new ConcurrentHashMap<String, List<String>>();
        store.put(id, List.of("seed"));

        var bothHaveRead = new CountDownLatch(2);
        var releaseWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> append = () -> {
            List<String> snapshot =
                    new ArrayList<>(store.get(id));

            bothHaveRead.countDown();
            if (!releaseWrites.await(3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Test synchronization timed out");
            }

            snapshot.add(Thread.currentThread().getName());
            store.put(id, List.copyOf(snapshot));
            return null;
        };

        try {
            Future<Void> a = pool.submit(append);
            Future<Void> b = pool.submit(append);

            assertThat(bothHaveRead.await(3, TimeUnit.SECONDS))
                    .isTrue();

            releaseWrites.countDown();
            a.get(3, TimeUnit.SECONDS);
            b.get(3, TimeUnit.SECONDS);

            // Only seed + one final append:
            // Both threads read seed, so one update was lost.
            assertThat(store.get(id)).hasSize(2);
        }
        finally {
            releaseWrites.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

**Why is this test convincing?** Both threads are held right after reading, so **they are guaranteed to work off the same `["seed"]` list**. Once released together, each thread puts a list of size 2; the final history has size 2 instead of 3. The test needs no ChatModel call and does not wait for a race to occur by chance.

This test intentionally asserts **the consequence of unsafe code**, not a production requirement allowing data loss.

### 18.2. Test Confirming compute Preserves Both Updates

For `AtomicInMemoryHistoryStore` from section 6:

~~~java
@Test
void computeKeepsBothAppends() throws Exception {
    AtomicInMemoryHistoryStore store =
            new AtomicInMemoryHistoryStore();
    store.append("c-01", "seed");

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<?> a = pool.submit(
                () -> store.append("c-01", "from-A"));
        Future<?> b = pool.submit(
                () -> store.append("c-01", "from-B"));

        a.get(3, TimeUnit.SECONDS);
        b.get(3, TimeUnit.SECONDS);

        assertThat(store.get("c-01"))
                .containsExactlyInAnyOrder(
                        "seed", "from-A", "from-B");
    }
    finally {
        pool.shutdownNow();
    }
}
~~~

This test method belongs **inside the class with the imports from section 18.1**. It checks **no lost messages**, while **not assuming A/B order** since both threads run concurrently. Deterministic business order requires an event sequence or queue protocol.

### 18.3. Test Confirming CAS Detects Conflicts

With a PostgreSQL test and the `app_conversation_snapshot` table:

1. Create a `conversationId` row with `version=5`.
2. Two readers both fetch the snapshot and `expectedVersion=5`.
3. Writer A calls `saveIfUnchanged(..., 5, nextA)`, expecting the update to succeed.
4. Writer B calls `saveIfUnchanged(..., 5, nextB)`, expecting `OptimisticLockingFailureException`.
5. Read the final row: `version=6` and `messages_json=nextA`, never silently overwritten with `nextB`.
6. Re-read `version=6`, compute a **new `nextB` from the current snapshot** if policy permits, and retry committing.

**Note:** a conflict can also result from missing authorization or a non-existent ID if the SQL uses a combined predicate. The API should **not reveal the existence of another user's conversation** in error messages. At the business layer, distinguish real conflicts from authorization errors via scoped queries and consistent error responses.

### 18.4. Spring AI Integration Test Using a Fake ChatModel

In a test environment, wire a `ChatClient` with `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and the repository under evaluation. Use a **fake ChatModel** to control when requests A/B respond:

~~~text
Given conversation C with [U1,A1]
When A and B enter Memory Advisor concurrently
And fake ChatModel blocks both once each has received its prompt
Then inspect which snapshot each prompt was built from
When releasing B then A
Then re-read the repository and assert:
  - no committed message is lost
  - two final responses are not written for the same turnId
  - stale version/context is handled properly
  - history ordering is consistent with policy
~~~

Do not hard-code assumptions that **a single request always calls `repository.get` or `add` exactly once**; exact call counts depend on the Advisor, Spring AI version, and call/stream path. Instead, compare a single-request baseline against the concurrent case and verify **invariants**.

### 18.5. Multi-Instance and Multi-Backend Tests

Cases to include:

| Case | Setup | Expectation |
|---|---|---|
| Two JVMs, same conversation ID | Two application contexts/instances sharing JDBC | CAS/DB locking prevents lost updates |
| Single JVM, multiple threads | Shared Map | `compute` preserves all messages |
| Writer bypassing JVM lock | One path writing straight to repository | Test shows local lock fails to cover that writer |
| Redis multi-instance | Two services on same key, interleaved retries | Do not assume whole-turn atomicity without a protocol |
| CAS conflict | Two writers using same version | One succeeds, one receives conflict |
| Streaming cancel | Fake Flux emits several chunks then cancels | Turn is not erroneously marked COMPLETED |
| Two subscriptions | Same cold Flux subscribed twice | Count attempts and verify idempotency |
| Tool retry | Invoke same tool with same operation key | External action does not occur twice |
| Delete mid-model-call | Transition to DELETING before response A returns | No message is written back after deletion |
| Vector indexing failure | Outbox committed but indexing incomplete | Retries/reconciliation do not create infinite duplicate facts |

Integration tests may require Testcontainers or real test backends. **Do not substitute in-memory unit tests and conclude that SQL isolation, Redis Lua, or distributed behavior is safe.**

## 19. Monitoring and Troubleshooting

When bugs only appear under load, observing these signals helps pinpoint the cause:

| Safe Metric / Log | Meaning |
|---|---|
| Protected correlation `conversation_id` | Links events of the same conversation in authorized logs |
| `turn_id`, `attempt_id` | Distinguishes a logical turn from an execution attempt |
| `parent_version`, `committed_version` | Identifies stale context or conflicts |
| `cas_conflict_total` | Frequency of conflicts at commit time |
| `turn_duplicate_suppressed_total` | Retries deduplicated |
| `active_turns_per_conversation` | How many turns overlap on one ID |
| `memory_reads/writes` | Detects repeated activity from Advisor/Flux |
| `stream_cancel/error/complete` | Distinguishes streaming lifecycle outcomes |
| `queue_wait_seconds` | Latency introduced by turn serialization |
| `vector_outbox_lag_seconds` | Sync lag for semantic memory |
| `write_after_delete_rejected_total` | Detects blocked stale writers |

Never log **raw transcripts, system prompts, API keys, sensitive tool outputs, or embeddings** to debug a concurrency issue. Use IDs/aggregate metrics and synthetic data in test environments.

### 19.1. Common Troubleshooting Table

| Symptom | Misconception / Cause | Remediation |
|---|---|---|
| ConcurrentHashMap used yet messages still missing | get–modify–put is non-atomic | Use per-key `compute` or a DB protocol |
| Message count right yet answer B ignores A | Two model calls read the same old history | Serialize turns, check parentVersion, policy-driven retry |
| `synchronized` lock still loses updates when scaling pods | Lock is local to one JVM | Use DB/CAS/distributed queue |
| `@Transactional` still leaves Redis out of sync | JDBC transaction does not cover Redis | Outbox/compensation or appropriate protocol |
| An UPDATE fails yet API returns 200 | Ignored `rows=0` on CAS | Catch conflict, never report false commit |
| Retry after error generates a brand-new answer | Retried model instead of transaction only | Turn/attempt IDs, retry budget, and UI contract |
| One stream response saved twice | Two subscribers or retry | Single primary subscriber, idempotency |
| History keeps only the latest message | Lost update, window eviction, or TTL | Check each layer; never assume one cause |
| Tool executes twice even though history saved once | Tool runs outside transaction | Idempotency at tool and turn level |
| Message reappears after deletion | Late-arriving writer | State + fencing / in-flight turn coordination |
| VectorStore holds uncommitted fact | Indexed before source transaction committed | Outbox and provenance |
| User sees another user's history | Missing conversation ID ownership check | Enforce ACL before every memory/retrieval call |

**Layer-by-layer diagnosis:** if messages are missing, inspect the write protocol; if all messages exist yet answer semantics are wrong, inspect history snapshots and ordering; if actions repeat, inspect retries/subscriptions/idempotency; if data leaks, inspect owner/tenant ACLs rather than concurrency alone.

## 20. Hands-On Exercises

### Exercise 1 — Find the Non-Atomic Point

Given the code:

~~~java
List<String> messages = store.get(conversationId);
List<String> next = new ArrayList<>(messages);
next.add(newMessage);
store.put(conversationId, List.copyOf(next));
~~~

Draw an interleaving of two threads that loses an update. Explain why each ConcurrentHashMap `get` and `put` satisfies its contract yet the final result is still wrong.

**Pass criteria:** identifies the shared snapshot read and the two overwriting writes.

### Exercise 2 — Switch to compute

Write an `AtomicInMemoryHistoryStore` using only `compute` to append messages, storing immutable lists. Have 10 threads update one conversation ID and count the messages.

**Pass criteria:** all messages preserved; independent of thread ordering; no I/O inside remapping.

### Exercise 3 — Atomicity and Thread Safety vs. Durability

Suppose history is stored with `ConcurrentHashMap.compute` and the application restarts. Explain why updates can be atomic and thread-safe **before the restart** yet data is still lost.

**Pass criteria:** distinguishes atomicity/thread safety from persistence/durability.

### Exercise 4 — Optimistic Locking

Create a versioned snapshot table; write an `UPDATE ... WHERE version=?` statement. Run two writers that both read the old version.

**Pass criteria:** no silent overwrites; one writer detects a conflict and follows a handling policy.

### Exercise 5 — Evaluating Content from Stale Context

Two requests A/B both read history version 7 and generate two answers. A commits first to version 8. B hits a CAS conflict.

**Requirement:** explain why you should not simply persist B's answer generated from version 7; propose retrying the model or creating an independent branch.

**Pass criteria:** distinguishes data loss from stale contextual answers.

### Exercise 6 — Session/Turn Queue

Design a state machine for a conversation allowing only one `RUNNING` turn, multiple queued `ACCEPTED` turns, and `COMPLETED` turns. Explain how to recover after a worker crash.

**Pass criteria:** does not hold SQL transactions across network calls; uses leases or ownership with safe retries.

### Exercise 7 — Tool Calling and Idempotency

A mock order-placement tool accepts an operation ID. The client times out and retries with the same `turnId`. Design a mechanism that prevents creating two orders.

**Pass criteria:** the tool service enforces idempotency by operation ID rather than relying solely on ChatMemory.

### Exercise 8 — Data Cleanup with an In-Flight Request

An AI turn takes 20 seconds; at second 5, the user deletes the conversation. Design the steps to block new turns, cancel/wait for the old writer, and clean up history/vectors.

**Pass criteria:** no write-after-delete; checks authorization and conversation state at the required points.

### Exercise 9 — Multi-Instance Evaluation

Start two application instances sharing a JDBC memory repository. Run two concurrent turns on the same ID, recording prompt snapshots, persisted results, and conflict counts.

**Pass criteria:** does not treat JVM locks as sufficient; clearly explains the guarantees of the JDBC adapter under test.

## 21. Self-Check Questions

1. How does thread safety differ from atomicity?
2. Do thread-safe `ConcurrentHashMap.get()` and `put()` make `get → modify → put` atomic?
3. Why does `List.copyOf` prevent shared mutation yet still fail to fix lost updates?
4. What scope does `compute` protect: one key, the whole Map, or the entire distributed system?
5. Why shouldn't you invoke ChatModel or slow I/O inside `compute`?
6. Does a `synchronized` lock on a bean protect requests running on another pod?
7. Does thread safety automatically ensure data survives a restart?
8. How do a lost update and a stale contextual answer differ?
9. What advantage does `UPDATE count = count + 1` have over `SELECT` followed by `UPDATE`?
10. What condition does optimistic locking use to detect conflicts?
11. Why can't a CAS conflict on an AI answer always be fixed by retrying SQL alone?
12. What does `SELECT FOR UPDATE` lock, for how long, and when should it be avoided?
13. Why shouldn't you hold a database transaction open during a 30-second model call?
14. Does `@Transactional` cover JDBC + Redis + VectorStore by default?
15. Does an append-only event log automatically guarantee model B read model A's answer?
16. Why shouldn't `event_seq` simply be computed as `MAX(seq)+1` under concurrency?
17. How do `turnId`, `attemptId`, and `conversationId` differ?
18. Why is a unique idempotency key insufficient if two workers still execute the same turn?
19. How can subscribing twice to a cold Flux affect ChatMemory?
20. Are tool side effects protected by ChatMemory's transaction?
21. How do you prevent an AssistantMessage from being written after a conversation is deleted?
22. Why shouldn't vector memory be treated as an accurate source of event order?
23. What advantage does a test using `CountDownLatch` have over a test running two random threads?
24. What are the most important invariants of a multi-tenant conversation?

## 22. Summary

**Thread safety** concerns whether concurrent operations honor a data structure's or API's contract; **read–modify–write atomicity** concerns whether the entire business transformation is protected as one unit. A `ConcurrentHashMap` can be completely thread-safe while `get → copy → append → put` still drops messages. `compute` fixes the scope of **one key in one JVM**, but it does not replace multi-instance synchronization, transactions, or conversation turn protocols.

With **Spring AI ChatMemory and ChatMemoryRepository**, look beyond a single `get`/`add`: **MessageWindowChatMemory** manages the window, Memory Advisors participate in the request/response chain, ChatModel processes asynchronously, and multiple turns can rely on **stale snapshots** even when the repository loses no data. When strong consistency is required, define your invariants, choose **CAS/versioning, transactions/row locks, an append-only event log, or a per-conversation queue**, and handle **turnId, idempotency, streaming, tool calling, and deletion**.

**No concurrency technique creates authorization on its own.** Every request must still verify the actor/tenant and conversation ID before accessing history or Documents. For Spring AI 2.1 and newer applications, prioritize evaluating the recommended **Session Memory**; even when swapping memory APIs, the principles of atomicity, ordering, authorization, and cross-backend consistency remain unchanged.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, MessageWindowChatMemory, InMemoryChatMemoryRepository, and conversation ID scope.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): replacing legacy ChatMemory with event-log-oriented Session Memory.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Memory Advisors, ChatClient configuration, and call/stream turns.
- [Java SE 21 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): thread-safety contract, per-key atomic compute, and remapping constraints.
- [Java SE 21 — AtomicInteger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): simple atomic updates.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels and handling serialization conflicts.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `SELECT FOR UPDATE`, row locks, and transaction duration.
- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): subscriptions and source re-execution behavior.



