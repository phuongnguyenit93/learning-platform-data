# Testing Concurrent Updates, Retries, and Deletion During In-Flight Requests

A chatbot managing conversational history can pass every sequential test and still break when **two requests update the same conversation concurrently**, when a client retries a request after a timeout, or when a user deletes history while the model is still generating a response. These failures are especially elusive: sometimes they throw no exception at all, instead dropping a Message, producing two identical replies, scrambling turn order, or **making deleted data reappear**.

This lesson belongs to the **Testing** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will design a testing strategy that deliberately constructs interleavings across **ChatClient, Memory Advisors, ChatMemory, ChatMemoryRepository**, Session Memory architectures, and Vector Stores. The material progresses from state machines, deterministic execution schedules, and JUnit/Mockito/Reactor StepVerifier tests to multi-instance JDBC integration tests and privacy checks.

**Goal:** prove not only that “the chatbot still replies,” but also safety invariants under updates, retries, and deletion: **no tenant cross-talk, no duplicate turns, no stale-generation writes after deletion, no silent data loss**, and knowing exactly which component is responsible for enforcing each invariant.

> **API scope:** ChatMemory examples use the common Spring AI 1.x interface with `add`/`get`/`clear` and `MessageChatMemoryAdvisor`. Current Spring AI documentation marks `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` deprecated as of **2.1.0** and recommends **Session Memory**; `VectorStoreChatMemoryAdvisor` remains supported. Guarantees around concurrency, transactions, and retries **cannot be inferred from API names alone**: you must test against your actual backend, version, and application design.

## 1. Invariants to turn into tests before writing code

An **invariant** is a property the system must always satisfy, even when requests run concurrently or a component fails.

| Code | Invariant | Example violation |
| --- | --- | --- |
| **I1 — Tenant isolation** | Users read/write/delete only authorized history | Tenant A writes into tenant B's conversation |
| **I2 — Turn identity** | A committed `requestId`/`turnId` never creates a second turn on retry | Client reconnect duplicates UserMessage + AssistantMessage |
| **I3 — No lost committed turn** | Under full-transcript policies, two committed turns never overwrite each other | Last writer overwrites the previous writer's entire history |
| **I4 — Ordering policy** | Message ordering matches product policy | UI shows B after A, yet DB saves B before A arbitrarily |
| **I5 — Delete fencing** | A request from an epoch before clear/delete cannot write back | A completes after clear and saves its AssistantMessage |
| **I6 — Stream outcome** | Partial output on error/cancel is never saved as a completed reply | An incomplete fragment becomes a normal AssistantMessage |
| **I7 — Tool idempotency** | Tools with side effects never execute repeatedly by accident | Retry submits an order-creation request twice |
| **I8 — Durable readback** | Committed data reads back accurately per backend | JDBC loses turns across restarts |
| **I9 — Evidence isolation** | Vector Store never returns cross-tenant/cross-thread documents | Similarity search pulls memories from another org |

**Not every application requires a single strict order.** If a product permits two concurrent questions in the same thread, saving by completion timestamp may be acceptable. Still, you must **state the policy explicitly** and test against it. If each turn must see every prior turn, serialize turns or enforce per-conversation versioning/queues.

**ChatMemory may keep only a window.** When using `MessageWindowChatMemory`, I3 does not mean “every Message from day one stays inside the window.” I3 applies to the **full transcript store** or to turns below the eviction threshold; for windows, tests must separate **intentional eviction** from **accidental lost updates**.

## 2. Three classic race conditions

### Race A: two turns updating one conversation concurrently

~~~text
T0  Memory: [U0, A0]
T1  Request R1 reads [U0, A0]
T2  Request R2 also reads [U0, A0]
T3  R1 generates answer A1, prepares [U0, A0, U1, A1]
T4  R2 generates answer A2, prepares [U0, A0, U2, A2]
T5  R1 writes the full list
T6  R2 overwrites the full list
Possible outcome: [U0, A0, U2, A2] — R1's turn is lost
~~~

**This is an illustrative schedule of unprotected read–modify–write**, not a claim that every current `ChatMemoryRepository` overwrites identically. Actual behavior depends on how the implementation structures `add`, `saveAll`, transactions, locks, and `MessageWindowChatMemory` windowing.

### Race B: timeout then retry after server already committed

~~~text
T0  Client sends requestId=R-42
T1  ChatModel produces complete answer
T2  Backend persists Messages successfully
T3  Network drops before client receives ACK
T4  Client retries R-42
T5  Backend calls model and writes turn R-42 a second time
~~~

Without an **idempotency key** and durable turn state, checking HTTP 200/500 alone cannot tell whether the call already committed.

### Race C: clear while a stream is still running

~~~text
T0  Request A starts: reads memoryKey=X, epoch=8
T1  Model A starts streaming deltas
T2  Owner clears conversation X and bumps epoch to 9
T3  Repository deletes history X
T4  Model A finishes streaming
T5  Memory Advisor/service A writes UserMessage + AssistantMessage back to X
T6  Subsequent turn sees data from epoch 8
~~~

**I5 requires rejecting at T5.** Checking permissions only at T0 is insufficient if permissions, state, or epoch changed while the model was running.

### Concurrent execution diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant M as Memory
    participant L as ChatModel
    participant C as Clear/Delete

    par A running
        A->>M: get(id), epoch 8
        M-->>A: History
        A->>L: Prompt A
    and B running
        B->>M: get(id), epoch 8
        M-->>B: History
        B->>L: Prompt B
    end
    L-->>B: Answer B
    B->>M: commit with epoch 8
    C->>M: clear(id), epoch = 9
    L-->>A: Answer A
    A->>M: commit with epoch 8
    Note over M: Must reject A once clear took effect
~~~

Remember: **Advisor `getOrder` only orders Advisors within one call**; it never locks independent `ChatClient` calls on the same conversation.

## 3. Identifying data boundaries for accurate testing

A complete application may maintain several copies:

~~~mermaid
flowchart TD
    CLIENT["Client / requestId / threadId"] --> AUTH["AuthN + tenant/thread ACL"]
    AUTH --> TURN["Turn coordinator / state / epoch"]
    TURN --> CC["ChatClient + Memory Advisor"]
    CC --> CM["ChatMemory"]
    CM --> REP[("ChatMemoryRepository")]
    CC --> MODEL["ChatModel"]
    CC --> VEC[("Vector Store")]
    TURN --> LOG[("Application turn log / transcript")]
    TURN --> AUDIT[("Audit and request status")]
~~~

Three distinct test tiers:

1. **Invariant unit tests:** use a controllable fake coordinator/store with zero real ChatModel calls.
2. **Spring AI component tests:** use ChatMemory, Memory Advisors, and a stub model; verify Messages are loaded and saved accurately.
3. **Backend integration tests:** use real JDBC/`SessionRepository`/Vector Stores, multiple connections, and multiple instances; verify races, durability, transactions, and migrations.

Do not write a test using only **`ConcurrentHashMap`** and claim it proves PostgreSQL or Redis cannot lose updates. Conversely, tests with live LLMs fluctuate due to non-deterministic wording, making them unsuitable as the primary layer for catching races.

## 4. Distinguishing a turn, an HTTP request, and a model call

A logical turn needs identifiers to be safely retryable:

| Identifier | Issued/managed by | Lifecycle |
| --- | --- | --- |
| **tenantId** | Server authentication & authorization | Organization scope |
| **threadId** | Business service post-ACL | Conversation scope |
| **memoryKey/conversationId** | Server mapping from authorized thread | ChatMemory/Session Memory key |
| **requestId/turnId** | Client or server issued, server verified | One logical turn across retries |
| **attemptId** | Server issued | One execution attempt; may have several |
| **epoch/version** | Transactional state store | Conversation generation & concurrency control |

**One HTTP request does not always equal one turn.** The same `requestId` may arrive twice due to retries. Conversely, one turn may trigger multiple ChatModel calls due to tool calling or retrieval. Tests must separate **call count** from **committed turn count**.

Example fixed dataset:

~~~text
tenant = alpha
thread = 44b...
memoryKey = mem-opaque-X
requestId = turn-202
attemptId = attempt-202-1
epoch = 12
~~~

Never treat `requestId` as a password. On retries, the server still must verify the caller owns the thread and that `requestId` belongs to that tenant/thread—never returning another user's answer simply because someone guessed a `requestId`.

## 5. Designing a testable turn state machine

A clean, controllable model:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> RUNNING: accept + reserve
    RUNNING --> COMPLETED: response + commit succeeded
    RUNNING --> FAILED: model/tool error
    RUNNING --> CANCELLED: user stopped
    RUNNING --> INVALIDATED: clear/revoke/epoch changed
    FAILED --> RUNNING: valid retry, same turnId
    CANCELLED --> RUNNING: if policy allows retry
    COMPLETED --> COMPLETED: same turnId, replay result
    INVALIDATED --> [*]: never commit into new epoch
~~~

This is an **application state machine**, not a built-in Spring AI enum. If the product does not store drafts, `RECEIVED`/`RUNNING` states can still live in a separate **turn metadata table** without inserting partial `AssistantMessage` records into ChatMemory.

Strict consistency requires:

- **Uniqueness** on `(tenant, thread, requestId)` so client retries never create two turns.
- **Durable state** tracking whether a request completed even if the HTTP ACK was lost.
- **Epoch** to reject stale requests after clear or permission revocation.
- **Atomic commit** tying state checks and constrained data writes together, or an equally strict idempotent/fencing protocol.
- **No replaying side effects** such as creating orders, sending emails, or charging payments when simply replaying an existing answer.

**Do not assume `ChatMemory.add` handles all of this automatically.** ChatMemory manages Message history, whereas `requestId`, ACLs, epochs, and business transactions are typically managed by the application.

## 6. Deterministic test schedules instead of Thread.sleep “guessing”

A flaky test often does:

~~~java
// Never rely on sleep to reproduce race conditions.
Thread.sleep(50);
service.clear(threadId);
Thread.sleep(100);
assertTrue(...);
~~~

When CI slows down, thread scheduling shifts and tests pass even with the bug intact. Use instead:

- **`CountDownLatch`** to pause threads at exact points.
- **`CyclicBarrier`** so two tasks hit the contention point together.
- **`CompletableFuture`/`ExecutorService`** to collect outcomes with timeouts.
- **`StepVerifier`/`VirtualTimeScheduler`** for reactive streams and virtual time where appropriate.
- **Controllable fake repository/hooks** to pause right before commit.
- **Awaitility or bounded polling** only when awaiting genuinely async conditions, never arbitrary sleeps.

Standard procedure:

~~~text
1. Arrange: thread is at version 8.
2. Pause A after reading version 8.
3. Run B or clear.
4. Confirm B/clear committed.
5. Release A.
6. Assert: A is rejected or retried per policy.
7. Verify state and history via a fresh repository if needed.
~~~

Attach **timeouts** to every await/future in tests so a real deadlock fails diagnostically instead of hanging CI indefinitely.

## 7. A small reference model for atomic verification

To isolate business policy bugs from Spring AI internals, start with an **application-written in-memory store**. It does not replace a production `ChatMemoryRepository`, yet cleanly verifies three core rules:

- Two requests with the same `requestId` create only one turn.
- Clearing increments the epoch and invalidates in-flight requests holding older epochs.
- Reusing the same ID with different content is never silently treated as a valid replay.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

public final class VersionedTurnStore {

    public record Turn(
            String requestId,
            String userText,
            String assistantText) {}

    public enum Result {
        INSERTED,
        ALREADY_COMMITTED,
        INVALIDATED,
        CONFLICT
    }

    private record State(long epoch, List<Turn> turns) {}

    private final ConcurrentHashMap<String, State> threads =
            new ConcurrentHashMap<>();

    public long currentEpoch(String threadKey) {
        return threads.computeIfAbsent(
                threadKey,
                k -> new State(0, List.of())
        ).epoch();
    }

    public List<Turn> readTurns(String threadKey) {
        return List.copyOf(threads.computeIfAbsent(
                threadKey,
                k -> new State(0, List.of())
        ).turns());
    }

    public void clear(String threadKey) {
        threads.compute(threadKey, (key, old) -> {
            long nextEpoch = old == null ? 1 : old.epoch() + 1;
            return new State(nextEpoch, List.of());
        });
    }

    public Result commit(
            String threadKey,
            long expectedEpoch,
            Turn turn) {

        AtomicReference<Result> outcome =
                new AtomicReference<>();

        threads.compute(threadKey, (key, old) -> {
            State before = old == null
                    ? new State(0, List.of())
                    : old;

            if (before.epoch() != expectedEpoch) {
                outcome.set(Result.INVALIDATED);
                return before;
            }

            for (Turn existing : before.turns()) {
                if (existing.requestId().equals(turn.requestId())) {
                    outcome.set(existing.equals(turn)
                            ? Result.ALREADY_COMMITTED
                            : Result.CONFLICT);
                    return before;
                }
            }

            List<Turn> next = new ArrayList<>(before.turns());
            next.add(turn);
            outcome.set(Result.INSERTED);
            return new State(
                    before.epoch(),
                    List.copyOf(next)
            );
        });

        return outcome.get();
    }
}
~~~

**How to read this example properly:**

- **`ConcurrentHashMap.compute`** updates a key's state atomically as supported by the map implementation. Sufficient for testing **inside a single JVM**.
- **`State`** is an immutable snapshot; **`List.copyOf`** prevents callers from mutating history.
- **`currentEpoch`** is captured when the turn starts; **`clear`** increments the epoch and clears the list.
- **`commit`** checks both epoch and `requestId` inside the same atomic state transition.
- **`CONFLICT`** catches reusing a `requestId` with differing content; the product must never silently take the newer payload.
- When replaying on retry, the service reads the committed record rather than blindly calling the LLM again.

**Critical limitation:** `VersionedTurnStore` is a **non-durable in-memory fake, lacks multi-instance support, checks no ACLs, and does not write ChatMemory**. Never cite it as proof that calling `chatMemory.add` after a separate epoch check is atomic. In real implementations, check-and-write must run in the **same transaction or fenced commit protocol**, not as two separate unguarded calls.

## 8. Retry unit tests: same requestId never creates two turns

This is the first test to write. It makes no real model calls:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VersionedTurnStoreTest {

    @Test
    void duplicateCommitIsReplayedNotAppended() {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:thread-1";

        long epoch = store.currentEpoch(thread);
        var turn = new VersionedTurnStore.Turn(
                "req-100", "Hello", "Hi there");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, epoch, turn)
        );

        assertEquals(
                VersionedTurnStore.Result.ALREADY_COMMITTED,
                store.commit(thread, epoch, turn)
        );

        assertEquals(1, store.readTurns(thread).size());
        assertEquals(turn, store.readTurns(thread).get(0));
    }

    @Test
    void sameRequestIdWithDifferentAnswerIsConflict() {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:thread-2";
        long epoch = store.currentEpoch(thread);

        var first = new VersionedTurnStore.Turn(
                "req-200", "Question", "Answer A");
        var different = new VersionedTurnStore.Turn(
                "req-200", "Question", "Answer B");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, epoch, first)
        );
        assertEquals(
                VersionedTurnStore.Result.CONFLICT,
                store.commit(thread, epoch, different)
        );

        assertEquals(List.of(first), store.readTurns(thread));
    }
}
~~~

The second test imports `java.util.List`. A production service should return the **already-committed record** without writing the transcript twice when the same `requestId` is retried.

### Why must requestId be scoped to tenant/thread?

If a service looks up solely by `requestId = req-100` without tenant/thread, a client guessing someone else's ID could receive their answer. Unique keys should bind the **verified scope**, e.g. `(tenant_id, thread_id, request_id)`, or use a globally unique key paired with resource authorization.

Nor does `requestId` grant authorization: even before replaying, the server must verify the actor may read that thread.

## 9. Testing clear during an in-flight request with CountDownLatch

You do not need an LLM to reproduce a “late-arriving old request.” Have worker A **capture the epoch and pause**, while the test thread runs clear; only then release A to commit.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ClearInFlightTest {

    @Test
    void lateAnswerCannotResurrectClearedHistory() throws Exception {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:shared-thread";

        long initialEpoch = store.currentEpoch(thread);
        var initial = new VersionedTurnStore.Turn(
                "req-0", "Old fact", "Remembered");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, initialEpoch, initial)
        );

        CountDownLatch snapshotTaken = new CountDownLatch(1);
        CountDownLatch mayCommit = new CountDownLatch(1);

        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<VersionedTurnStore.Result> late =
                    pool.submit(() -> {
                        long captured = store.currentEpoch(thread);
                        snapshotTaken.countDown();

                        if (!mayCommit.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Did not receive release signal");
                        }

                        return store.commit(
                                thread,
                                captured,
                                new VersionedTurnStore.Turn(
                                        "req-late",
                                        "Answer to old request",
                                        "Expired response")
                        );
                    });

            assertTrue(snapshotTaken.await(5, TimeUnit.SECONDS));

            store.clear(thread);
            assertTrue(store.readTurns(thread).isEmpty());

            mayCommit.countDown();

            assertEquals(
                    VersionedTurnStore.Result.INVALIDATED,
                    late.get(5, TimeUnit.SECONDS)
            );
            assertTrue(store.readTurns(thread).isEmpty());
        }
        finally {
            mayCommit.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

- **`snapshotTaken`** ensures the test clears only after the worker captured its epoch.
- **`mayCommit`** ensures A tries to commit after clear finished.
- Timeouts prevent CI from hanging indefinitely on a real deadlock.
- Asserts both the **commit result** and the **read-back turn list**.

If you remove the epoch check from `commit`, this test immediately catches data “resurrection.” It is a direct regression test for invariant **I5**.

**Limitation:** this runs on a fake store inside one JVM. In real systems, enforce fencing on the repository/Session Memory commit path or your storage service; never treat this test as proof that default `ChatMemory` includes epoch fencing.

## 10. Testing two concurrent updates with CyclicBarrier

Have two requests read the **same epoch** and reach commit nearly simultaneously. Expected: **both distinct `requestId` turns survive**, with neither lost to an overwrite.

~~~java
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ConcurrentTurnCommitTest {

    @Test
    void concurrentDifferentTurnsDoNotOverwriteEachOther()
            throws Exception {

        VersionedTurnStore store = new VersionedTurnStore();
        String key = "tenant-a:thread-44";

        long epoch = store.currentEpoch(key);
        CyclicBarrier ready = new CyclicBarrier(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<VersionedTurnStore.Result> first = () -> {
            ready.await(5, TimeUnit.SECONDS);
            return store.commit(
                    key, epoch,
                    new VersionedTurnStore.Turn(
                            "req-A", "Ask A", "Reply A")
            );
        };

        Callable<VersionedTurnStore.Result> second = () -> {
            ready.await(5, TimeUnit.SECONDS);
            return store.commit(
                    key, epoch,
                    new VersionedTurnStore.Turn(
                            "req-B", "Ask B", "Reply B")
            );
        };

        try {
            Future<VersionedTurnStore.Result> a = pool.submit(first);
            Future<VersionedTurnStore.Result> b = pool.submit(second);

            assertEquals(
                    VersionedTurnStore.Result.INSERTED,
                    a.get(5, TimeUnit.SECONDS)
            );
            assertEquals(
                    VersionedTurnStore.Result.INSERTED,
                    b.get(5, TimeUnit.SECONDS)
            );

            var ids = store.readTurns(key).stream()
                    .map(VersionedTurnStore.Turn::requestId)
                    .collect(java.util.stream.Collectors.toSet());

            assertEquals(Set.of("req-A", "req-B"), ids);
            assertEquals(2, store.readTurns(key).size());
        }
        finally {
            pool.shutdownNow();
        }
    }
}
~~~

**The test does not assert A precedes B.** The barrier brings both tasks to the contention point at the same logical instant. Thread scheduling order is non-deterministic and irrelevant to the **no-lost-turn** invariant.

If the product requires **linear order by request arrival time**, assign sequence numbers transactionally or queue per thread, then assert ordering by sequence.

### Testing concurrent arrival of the same requestId

Have two workers commit the **exact same Turn** using `CyclicBarrier` as above. Valid outcome: **one `INSERTED` and one `ALREADY_COMMITTED`**, leaving exactly **one** turn.

~~~java
// Pseudocode assertions after both Futures finish:
assertEquals(1, numberOfInserted);
assertEquals(1, numberOfAlreadyCommitted);
assertEquals(1, store.readTurns(thread).size());
~~~

Do not assert that worker A always inserts first; the final state is what matters. In a real database, enforce the unique key **`(tenant_id, thread_id, request_id)`** at the DB level. Simply running a `SELECT` “not found” before `INSERT` without uniqueness/transactions can still produce two rows.

## 11. Lost updates: testing both overwrite and append strategies

Not every repository shares the same update contract. A custom repository implemented as:

~~~text
read(conversationId) -> current Messages
append(newMessage) -> add to old List
saveAll(conversationId, newFullList) -> overwrite list
~~~

can suffer lost updates when two requests read the same snapshot and write back the full list:

~~~text
R1 read(version=7) ------- pause -------- saveFull(history + A)
R2 read(version=7) ---- saveFull(history + B)
                                   |
R1 resume -------------------------+
~~~

Unprotected overwrites can lose A or B. This is a **failure mode to test**, not a claim that every `JdbcChatMemoryRepository` exhibits it.

| Strategy | Invariant | What to test |
| --- | --- | --- |
| **Serialize by conversation** | One turn runs after the previous | Multi-instance queue/lock, timeouts, fairness |
| **Optimistic concurrency** | Stale writer is rejected/retried | `UPDATE` guarded by `expectedVersion` |
| **Atomic append log** | Two distinct event IDs never overwrite | Unique IDs, sequences, transactions |
| **Last-write-wins** | Newer write intentionally overwrites | Must be an explicit product choice |
| **Windowed replacement** | Retains only recent turns | Distinguish valid eviction from lost updates |
| **Session event log** | Appends events and projects active view | Append/read/replay/compaction and transactions |

Do not call `ChatMemory.get` followed by `ChatMemory.add` on two separate lines and assume they are atomic. Stronger guarantees belong in the **repository/log or coordinator** and require real-backend integration tests.

### Expected state in lost-update tests

Assuming a window large enough for zero eviction:

~~~text
Acceptable:
  U0, A0, U1, A1, U2, A2
or
  U0, A0, U2, A2, U1, A1

Unacceptable:
  U0, A0, U1, A1   (lost R2)
  U0, A0, U2, A2   (lost R1)
~~~

With `MessageWindowChatMemory`, pick a window **large enough for the contention test**. Write eviction tests separately so policy-based turn dropping isn't confused with lost updates.

## 12. Testing the ChatMemory API before running ChatClient

Before testing Advisors, write a simple contract test for `add`/`get`/`clear`:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class ChatMemoryContractTest {

    @Test
    void addGetClearAreScopedByConversationId() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(50)
                .build();

        memory.add(
                "tenant-a:thread-1",
                List.of(
                        new UserMessage("I choose Java."),
                        new AssistantMessage("Understood.")
                )
        );

        memory.add(
                "tenant-b:thread-1",
                List.of(
                        new UserMessage("I choose Kotlin."),
                        new AssistantMessage("Understood.")
                )
        );

        assertEquals(2, memory.get("tenant-a:thread-1").size());
        assertEquals(2, memory.get("tenant-b:thread-1").size());

        memory.clear("tenant-a:thread-1");

        assertTrue(memory.get("tenant-a:thread-1").isEmpty());
        assertEquals(2, memory.get("tenant-b:thread-1").size());
    }
}
~~~

This proves the API **partitions data by key** on an in-memory repository sequentially. It does not prove a tenant A user cannot request B's `memoryKey`. ACL checks must run before constructing/passing the conversation ID.

### Testing eviction separately

1. Populate a conversation with multiple **complete turns**.
2. Set `maxMessages` small yet big enough for a representative turn.
3. Add new turns pushing total Message count past the limit.
4. Verify old Messages are evicted on **turn boundaries** and `SystemMessage` obeys your version's policy.
5. Verify no orphaned `ToolResponseMessage` or `AssistantMessage` separated from its `UserMessage` remains.

The remaining Message count may be **less than `maxMessages`** because turn boundaries need not align with the theoretical cut point. Never claim `maxMessages` defines a token limit or global retention policy.

## 13. Retries from lost HTTP ACKs: committed vs. uncommitted

A turn has distinct failure points:

| Failure point | What may already have happened | Retry strategy |
| --- | --- | --- |
| **Before model call** | Zero tokens spent, no Assistant saved | Safe to re-run after checking state |
| **Mid-generation** | Tokens spent, tools may have run | Check state, cancel, and tool idempotency |
| **After model, before commit** | Answer generated, not yet persisted | Can retry committing a staged result |
| **After commit, before ACK** | Server committed, client unaware | **Replay committed data**, never generate a second turn |
| **After clear/revoke** | Epoch or permissions changed | Never replay or write unauthorized updates |

An HTTP 504 does not prove the server did nothing. It can happen **after ChatMemory or a tool already committed**.

### Pseudocode for idempotent handling

~~~text
handle(actor, threadId, requestId, question):
    thread = authorize(actor, threadId)
    existing = turnLedger.find(thread, requestId)

    if existing is COMPLETED:
        return replay(existing.finalAnswer)

    if existing is RUNNING:
        return attachToRunningOrReportProcessing()

    if existing is FAILED and retryAllowed:
        reserveSameTurnIdAtomically()

    response = generateWithChatClient()
    commitTurnIfCurrentEpochAndAuthorized(
        thread, requestId, response)
    return acknowledgePersistedResult()
~~~

This is **application pseudocode**, not a built-in ChatMemory API. Even reserving `FAILED` → `RUNNING` must be atomic, or two workers both observing `FAILED` will invoke the model concurrently.

### Testing lost ACK

1. Create a stub `ChatModel` returning **“Updated”** and incrementing a call counter.
2. Process `requestId` R-42 and commit successfully.
3. Simulate **connection drop before the client receives the ACK**.
4. Client retries with the same actor/thread/requestId.
5. Service reads the committed turn record and replays its content.
6. Assert model invocation count **is still 1** and turn count **is still 1**.
7. Try changing the question while keeping the same `requestId` → reject `CONFLICT`.
8. Try the old `requestId` from another user/tenant → never replay unauthorized data.

If a turn stays `RUNNING` long due to a process crash, use leases/timeouts with fencing so the `requestId` is not locked forever.

## 14. Idempotent turn commit does not make tool side effects idempotent

Suppose:

~~~text
Attempt 1:
  ChatModel -> createOrder()
  OrderService creates order #123
  Connection fails before AssistantMessage is saved

Attempt 2:
  ChatModel -> createOrder()
  OrderService creates order #124
  ChatMemory saves only one final AssistantMessage
~~~

Even though memory records **one turn**, the system created **two orders**. Distinguish:

- **Turn idempotency:** only one conversation turn record.
- **Tool action idempotency:** side-effecting action never executes twice unintentionally.
- **Vector ingestion idempotency:** never inserts duplicate Document embeddings.
- **Response replay idempotency:** retries receive the exact completed answer.

Side-effecting tools need their **own idempotency keys**, verified by the backend and enforced with transactions/unique constraints. Keys can derive from `turnId` + `logicalActionId`, remaining stable across retries rather than using random IDs generated anew by the model.

Never treat the ChatModel saying “Order created” as proof the action succeeded. Only the **source-of-truth system** confirms whether an actual order exists.

### Testing retries on side-effecting tools

Use a fake `OrderService` with a `requestKey` → `Order` map:

~~~text
createOrder(key="tenant-a:thread-1:req-200:create-order")
  first call: returns Order #123, stores unique key
  subsequent call with same key: returns Order #123
  different payload with same key: CONFLICT
~~~

When tests invoke the tool across two attempts, assert **created order count is 1** even if tool invocation count exceeds 1. Also ensure another tenant's data cannot be read merely by knowing a similar key.

## 15. Retries can change ordering and content

Example of two requests on the same thread:

~~~text
A starts, reading history version 10.
B starts, reading history version 10.
B commits version 11.
A detects stale state and re-runs against history version 11.
~~~

When A retries with a fresh Prompt containing B's turn, A's answer **may change**. That is not necessarily a bug, yet you must pick a policy:

| Policy | Behavior | Mandatory test |
| --- | --- | --- |
| **Reject stale** | Report conflict to client | Never writes over old history |
| **Regenerate** | Re-run model after re-reading | Final write uses the new version |
| **Serialize** | Queue A and B per thread | Later turn sees earlier turn |
| **Completion order** | Persist in finish order | No lost turns, no arrival-order promise |
| **Event merge** | Append events with distinct IDs | No orphan events and valid active view |

If the app allows parallel execution, tests should not assert arrival order in final storage when no such guarantee exists. Conversely, if the UI promises sequential turns, tests must actively reject out-of-order interleavings.

**Retries must be bounded** to avoid contention loops driving up ChatModel costs. Backoff/jitter lowers contention without replacing safety invariants.

## 16. Streaming: distinguish onComplete, onError, and cancel

With `ChatClient`:

~~~java
import reactor.core.publisher.Flux;

Flux<String> deltas = chatClient.prompt()
        .user("Explain ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .stream()
        .content();
~~~

Each chunk **is not** an `AssistantMessage`. When a service manages persistence directly, it must **assemble chunks in order and commit only after the stream completes successfully**. If a Memory Advisor is already attached, do not write the same turn again in the service; test the Advisor's behavior on stream complete/error/cancel for your exact version.

### Helper for testing signal ordering

~~~java
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class StreamCommitSupport {

    private StreamCommitSupport() {}

    public static Flux<String> streamAndCommit(
            Flux<String> source,
            Consumer<String> persist) {

        return Flux.defer(() -> {
            StringBuilder buffer = new StringBuilder();

            return source
                    .doOnNext(buffer::append)
                    .concatWith(
                            Mono.fromRunnable(
                                    () -> persist.accept(
                                            buffer.toString()))
                                .thenMany(Flux.<String>empty())
                    );
        });
    }
}
~~~

This helper **has no Memory Advisor**; it simply illustrates how a service can forward deltas immediately and subscribe to a persist step once upstream completes. It omits buffer limits, ACLs, quotas, tool messages, transactions, idempotency, and scheduler offloading for blocking JDBC.

**`concatWith` does not guarantee exactly-once across reconnects**, because a new subscriber may re-trigger the source. Never share one `StringBuilder` across requests or append concurrently without preserving order.

### Success test

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitSuccessTest {

    @Test
    void joinsChunksBeforeCommit() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("Hello ", "dear ", "friend."),
                stored::set);

        StepVerifier.create(out)
                .expectNext("Hello ", "dear ", "friend.")
                .verifyComplete();

        assertEquals("Hello dear friend.", stored.get());
    }
}
~~~

### Error-after-partial-output test

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitErrorTest {

    @Test
    void errorDoesNotCommitPartialAnswer() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> source = Flux.concat(
                Flux.just("Partial."),
                Flux.error(new IllegalStateException("model-error"))
        );

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                source, stored::set);

        StepVerifier.create(out)
                .expectNext("Partial.")
                .expectError(IllegalStateException.class)
                .verify();

        assertNull(stored.get());
    }
}
~~~

### Mid-stream cancellation test

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitCancelTest {

    @Test
    void cancelDoesNotCommitPartialAnswer() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("Part 1", "Part 2"),
                stored::set);

        StepVerifier.create(out.take(1))
                .expectNext("Part 1")
                .verifyComplete();

        assertNull(stored.get());
    }
}
~~~

**Common pitfall:** `take(1)` causes the **subscriber's bounded stream** to complete after one delta while **cancelling upstream**; the post-completion commit on the original source never runs.

These tests **do not prove `MessageChatMemoryAdvisor`'s actual commit behavior**; write separate component/integration tests with `ChatClient` and your target `ChatMemoryRepository`.

## 17. Cold Flux and reconnects can call the model twice

Anti-pattern:

~~~java
Flux<String> source = chatClient.prompt()
        .user(question)
        .stream()
        .content();

source.subscribe(delta -> audit(delta)); // First subscriber.
return source;                             // Second HTTP subscriber.
~~~

A cold `Flux` can trigger **two model calls** when subscribed to twice. Use a stub to observe it:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

AtomicInteger subscriptions = new AtomicInteger();

Flux<String> source = Flux.defer(() -> {
    subscriptions.incrementAndGet();
    return Flux.just("A", "B");
});
~~~

With two subscribers, **`subscriptions == 2`** in this example. Never equate “constructing one `Flux` object” with “only one model call.”

### Reconnect test checklist

1. Did the client reuse the same **`requestId`** or generate a new one?
2. Did the server replay/attach to the existing turn or start another model call?
3. If the prior turn committed, did retry return the exact stored `AssistantMessage`?
4. If the stream cancelled, was any draft wrongly saved as a final reply?
5. If a side-effecting tool already ran, did reconnect execute it again?
6. If clear happened between subscriptions, was the old `requestId` invalidated?
7. If the user's token expired or permissions were revoked, did reconnect re-authenticate?

A system can combine a **turn ledger, SSE event sequence numbers, idempotency keys, and authorized replay**. Simply adding `.retry()` to a Flux solves none of these.

## 18. Commit failure after the client already received all text

A pipeline can emit every chunk yet still fail its JDBC commit:

~~~text
Model sends: "A", "B", "C"
UI displays: "ABC"
Persist to JDBC: fails
Final Flux: onError
~~~

The UI **must never show `saved=true`** merely because `"ABC"` appeared. Write a test where `persist` throws an exception and assert:

- All chunks arrive in order.
- The stream ends with **`onError`**, not `onComplete`.
- No “saved” confirmation is emitted.
- Turn status reflects commit failure, such as `FAILED` or `COMPLETED_NOT_SAVED`.
- Retries use `requestId` and the ledger, avoiding arbitrarily generating a second answer.

If the database actually committed yet the connection dropped before the driver received acknowledgment, the state is an **unknown outcome**. Never assume rollback: inspect durable state and `requestId` before retrying the commit.

### Test for commit error propagation

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamPersistFailureTest {

    @Test
    void emitsErrorWhenPersistFailsAfterText() {
        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("A", "B", "C"),
                text -> {
                    throw new IllegalStateException("jdbc unavailable");
                });

        StepVerifier.create(out)
                .expectNext("A", "B", "C")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

This proves the persist hook propagates errors into the signal stream. It does not prove an HTTP/SSE endpoint actually **delivers that error event** to clients, because gateways/transports can close sockets before the trailing event flushes. Endpoints need dedicated integration tests.

## 19. ChatMemory and Session Memory require different test suites

The **`ChatMemory` API** manages a list of Messages per conversation ID:

~~~java
chatMemory.add(conversationId, messages);
chatMemory.get(conversationId);
chatMemory.clear(conversationId);
~~~

**Session Memory** in Spring AI 2.1 manages an **append-only event log** and projects an active view for Prompts. Compaction can change the view without deleting the event log:

| Invariant | ChatMemory | Session Memory |
| --- | --- | --- |
| Read history | Messages in window | Event log and current active view |
| No lost turn | Depends on repository/window | No committed event lost outside policy |
| Retry | `requestId` added by app | Event/turn identity tested per design |
| Clear | `clear(conversationId)` | Corresponding session delete/status API |
| Tool calls | Some repositories omit tool Messages | Structured events; test tool linking |
| Compaction | `MessageWindow` eviction | Active view updates; event log may stay |
| Restart | In-memory or JDBC repository | In-memory or JDBC `SessionRepository` |

When upgrading from ChatMemory to Session Memory, **re-run all race/retry/clear tests**. Never swap a bean name and assume concurrency, transaction, and retention semantics stayed identical.

### Structured tool calls

When a turn contains a `ToolResponseMessage`, tests must preserve the link **`AssistantMessage` (with `toolCallId`) ↔ `ToolResponseMessage` (with matching ID)**. Never split these Messages across a cut just to shrink a window.

`JdbcChatMemoryRepository` in the ChatMemory API has limitations persisting tool Messages in current releases. When full tool-transcript replay is needed, use `SessionRepository` or a supporting backend and verify via **readback after restart**, not just pre-save objects.

## 20. Why in-memory fakes aren't enough: JDBC transaction boundaries

A fake using `ConcurrentHashMap.compute` guarantees atomicity **inside a single JVM**. Production typically runs:

~~~text
Instance 1: Request A, ChatClient/Advisor A
Instance 2: Request B, ChatClient/Advisor B

Both connected to PostgreSQL or SessionRepository
Both targeting the same conversation/thread
~~~

To prevent races, **guarantees must live in the shared data store**:

- **Unique constraints** for `requestId` scoped by tenant/thread.
- **Version or epoch** checked and updated atomically.
- **Transactions** verifying permissions/state and committing the turn in the same boundary when co-located in one DB.
- **Sequence/event IDs** when reliable readback ordering is required.
- **Never trigger external side effects** assuming a DB rollback will undo them automatically.
- **Never assume `ChatMemory.add`** joins your transaction simply because it is called from a `@Transactional` method.

### Minimal business schema for JDBC tests

The PostgreSQL example below is an **application-owned schema**, independent of `JdbcChatMemoryRepository`'s internal table:

~~~sql
CREATE TABLE conversation_guard (
    tenant_id   UUID NOT NULL,
    thread_id   UUID NOT NULL,
    epoch       BIGINT NOT NULL DEFAULT 0,
    state       VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE TABLE conversation_turn (
    tenant_id       UUID NOT NULL,
    thread_id       UUID NOT NULL,
    request_id      VARCHAR(120) NOT NULL,
    committed_epoch BIGINT NOT NULL,
    user_text       TEXT NOT NULL,
    assistant_text  TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, thread_id, request_id),
    FOREIGN KEY (tenant_id, thread_id)
        REFERENCES conversation_guard (tenant_id, thread_id)
);
~~~

Purpose of this schema:

1. `conversation_guard` holds **epoch/state** per tenant/thread.
2. `conversation_turn` stores **committed turns** by `requestId`.
3. The primary key stops the same `requestId` from committing twice in one thread.
4. Each `requestId` binds to its input payload; reusing an ID for a different question triggers `CONFLICT` instead of replaying an old answer as valid.
5. Turns record only after verifying the conversation has not been cleared/revoked.

**Do not treat this as Spring AI's default schema.** Framework ChatMemory/SessionRepository layers may use different tables and do not automatically participate in this table's transactions.

### Commit workflow with transactions and row locks

Inside a transaction on the **same database**, the service can execute:

~~~sql
BEGIN;

SELECT epoch, state
FROM conversation_guard
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId
FOR UPDATE;

-- Server code checks state = ACTIVE
-- and epoch = :expectedEpoch. If mismatch: ROLLBACK and reject.

INSERT INTO conversation_turn (
    tenant_id, thread_id, request_id,
    committed_epoch, user_text, assistant_text
)
VALUES (
    :verifiedTenantId, :authorizedThreadId, :requestId,
    :expectedEpoch, :userText, :assistantText
)
ON CONFLICT (tenant_id, thread_id, request_id)
DO NOTHING;

-- Must check inserted row count: 1 = new row,
-- 0 = already exists; read and compare payload to return
-- ALREADY_COMMITTED or CONFLICT.
-- Only increment version when INSERT actually created a new turn.

UPDATE conversation_guard
SET version = version + 1
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

COMMIT;
~~~

**Important note:** commented steps describe service execution logic—**not something where pasting all SQL into one batch automatically rolls back on mismatch**. If state/epoch mismatches, roll back **before `INSERT`**. If `INSERT` hits a conflict with a differing payload, raise an error rather than treating it as success.

**Row locks** serialize commits to the same conversation, yet do not magically put **A's answer into B's Prompt** if both requests called ChatModel concurrently prior to commit. To ensure the model sees prior history, serialize earlier or regenerate the Prompt upon detecting a version bump.

### Clear using the same locking discipline

~~~sql
BEGIN;

SELECT epoch, state
FROM conversation_guard
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId
FOR UPDATE;

-- App checks CLEAR permission and state before proceeding.

UPDATE conversation_guard
SET epoch = epoch + 1,
    version = version + 1
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

DELETE FROM conversation_turn
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

COMMIT;
~~~

If an older request attempts to commit with a prior epoch, the transaction rejects it. However, when a separate **`ChatMemoryRepository` or Vector Store** exists, clearing them may fall outside that DB transaction. Use `DELETING`/epoch fencing, multi-store cleanup workflows, idempotent retries, and write-path checks in every component.

**Unsafe pattern:** checking epoch in the service, then calling `ChatMemory.add` outside any guarding transaction. A clear can slip **between the two steps**. When strong anti-resurrection guarantees are needed, the repository/commit coordinator itself must enforce the invariant or prevent stale writers from committing.

## 21. Using Testcontainers to test against real PostgreSQL

In-memory concurrency unit tests usually fail to reproduce:

- Database isolation levels and row locks.
- Unique constraint violations when two instances `INSERT` simultaneously.
- Deadlocks, lock waits, transaction timeouts, or connection pools.
- Message ordering across restarts and migrations.
- Issues where two separate JVMs do not share `synchronized`/`AtomicLong`.

An integration test skeleton with Testcontainers PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class PostgresTurnLedgerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void containerIsAvailableForTransactionTests() {
        assertTrue(postgres.isRunning());
        assertNotNull(postgres.getJdbcUrl());
    }
}
~~~

This is an **infrastructure smoke test**, not yet testing `conversation_guard`. To build the real integration test:

1. Apply the app schema via migrations.
2. Open **two independent connections/transactions**, both reading the same thread.
3. Use `CountDownLatch`/Barrier to pause after reading the snapshot and right before commit.
4. Commit R1 in one transaction; attempt R2 in the other using version/epoch.
5. Assert **no lost updates / stale rejection** per policy.
6. Test two `INSERT`s with the same `requestId`: unique constraint allows only one row.
7. Test transactional clear against a late stale writer: writer is invalidated.
8. Use a **fresh connection** to read back data instead of relying on a service cache.
9. Restart the context or build a fresh repository instance to verify durability.
10. Repeat with connection pooling and at least two app instances if running distributed.

**Never rely on `Thread.sleep`** hoping two transactions “happen” to collide. Hold latches deliberately at chosen boundaries; use timeouts and always release workers in `finally` so CI never hangs.

### Watch out for @Transactional in tests

A test wrapped in a test-framework transaction alters locking behavior and hides bugs—especially when fixtures aren't committed yet while worker threads open separate connections. When testing races:

- Commit fixtures before launching workers.
- Give each worker a genuinely independent transaction/connection.
- Never wrap the entire race scenario in one outer test transaction.
- Verify the actual isolation level rather than assuming defaults.
- Verify commits/rollbacks with queries executed after transactions end.

If testing deadlocks explicitly, set short timeouts and isolate the test; never turn the entire suite scheduler-sensitive.

## 22. Integration testing Memory Advisors with ChatClient

Component tests must verify the **real Memory Advisor** executes, not just a mocked `ChatMemory`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(40)
        .build();

ChatClient chatClient = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user("Continue the history.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
~~~

**`fakeChatModel`** is a test-defined stub not expanded here. Never use a live model with non-deterministic prose in race tests.

### What to measure with the stub model

- Prompt receives exact **Messages from the authorized conversation**.
- Omitting `ChatMemory.CONVERSATION_ID` behaves per contract without falling back to a shared key.
- Successful turns write exact Messages/roles/order for the version.
- On retries with the same `requestId`, the **application** skips calling `ChatClient` again if already committed.
- On stream error/cancel, memory state matches the tested policy.
- On concurrent clear + call, stale commits never resurrect data **when the product implements fencing**.
- With additional Advisors present, verify `getOrder` and placement of memory/retrieval/validation.

**Do not claim built-in `MessageChatMemoryAdvisor` understands `requestId` or epochs.** If your product requires those invariants, implement a proper coordinator/repository and test through the product's public API.

### One reply may be stored in multiple places

If a service uses a Memory Advisor and also calls `ChatMemory.add` manually after `.call()`, tests must catch duplicate Messages. With a full transcript store and a Vector Store, **one turn may intentionally write to multiple stores**; what you must prevent is **duplicates inside the same store/role** or failing to delete every replica cleanly.

## 23. Multi-tenant: retries and clears must never become BOLA

Concurrency tests often focus on consistency while ignoring privacy. Yet during retries/reconnects:

~~~text
Client Alpha:
  threadId = thread-Beta
  requestId = R-42
  question = "Repeat the earlier fact"

If the server looks up solely by requestId to replay,
it may return Beta's data without even calling the model.
~~~

**Replay paths must pass through ACL checks too**. Likewise, clear endpoints must never accept a guessable `conversationId` and invoke `ChatMemory.clear` directly.

### Permission test matrix

| Scenario | Mandatory outcome |
| --- | --- |
| Alpha retries Beta's `requestId` | Never returns Beta's committed turn |
| User with READ-only tries CLEAR | Denied before touching repository |
| Two tenants share identical `threadId` | Isolated memory keys and turn ledgers |
| Tool asked to read another thread | Authorization enforced in tool backend |
| Vector Store search for Alpha | Filter tenant/thread/ACL before injecting into Prompt |
| Clear shared/group thread | Permitted only for actors with CLEAR rights |
| Permission revoked mid-stream | Commit blocked per epoch/permission policy |
| Retry same `requestId` after clear | Never replays stale deleted history |
| Response cache keyed by `requestId` | Keying and ACLs block cross-user reads |
| Errors/timeouts | Never log Prompts, tokens, or sensitive history |

### Testing permission revocation while a stream is running

1. Valid user A at epoch 4 starts a stream with thread access.
2. Test pauses the request before commit using a latch.
3. Admin revokes A's permission and bumps the authorization version/epoch.
4. Release request A to proceed.
5. Assert **nothing commits to memory/thread**, and no `saved=true` event fires.
6. Start a new request as A and assert rejection **before loading history**.
7. User B, still authorized, continues accessing normally if the thread wasn't deleted.

**Important:** authorization at start vs. authorization at commit are two distinct checks. If the product requires halting remaining stream output immediately upon revocation, check permissions on the **stream emission path** as well as the memory write path.

## 24. Vector Store and cleanup: stop stale indexers from resurrecting memory

A system might clear ChatMemory while still running an asynchronous embedding pipeline:

~~~text
T0: Assistant generates an answer; embedding job E is queued.
T1: User requests deleting the thread and memory.
T2: Cleanup deletes known Documents from the Vector Store.
T3: Job E finishes and writes a new Document for the deleted thread.
T4: Subsequent retrieval finds the deleted fact again.
~~~

This is the exact same **late-write resurrection** bug as in ChatMemory.

Tests must:

1. Use a fake embedding service pausing right before `vectorStore.add`.
2. Build Documents tagged with **tenant, threadId, sourceTurnId, and epoch**.
3. Clear the thread, bump the epoch, and delete old Documents by ID.
4. Release the old embedding job.
5. Assert the write is rejected or skipped by the write fence.
6. Search with a valid filter and assert deleted facts return zero hits.
7. Test retries of the old job so it never re-inserts the Document into the new epoch.

**Filtering search results after bad data was indexed** does not replace write-time fencing. This requires shared lifecycle/epoch tracking or integrated deletion across transcripts, ChatMemory, and Vector Stores.

### Never confuse log consistency with view consistency

If the system uses Session Memory or an immutable transcript:

- The event log may retain records within permitted retention windows.
- The active view may hide or compact older Messages.
- Data-deletion requests must invoke real delete/retention workflows, not merely shrink `EventFilter`.
- Tests must verify the **exact promised deletion scope**, including secondary stores.

## 25. Minimum pre-production test matrix

Do not run one “two concurrent threads” test and declare the system safe. Bugs emerge when **concurrency combines with timeouts, permissions, and real backends**.

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| Update | Two requests same thread, different `requestId` | Neither non-evicted turn is lost |
| Update | Two requests finish out of order | Matches ordering policy |
| Update | Two requests different threads | Zero cross-thread history mixing |
| Retry | Retry after commit | Replays without duplicate writes |
| Retry | Same `requestId`, different payload | `CONFLICT` |
| Retry | Two attempts both `RUNNING` | Never generates duplicate turns if disallowed |
| Retry | Side-effecting tool re-invoked | Creates zero duplicate business entities |
| Retry | DB error after model | Never falsely reports saved |
| Clear | Clear with no active requests | Deletes exact scope |
| Clear | Stale writer commits after clear | Rejected by epoch |
| Clear | Clear while DB transaction open | Atomic serialization |
| Clear | Stale indexer writes vector after clear | Never resurrects memory |
| Revoke | Permission revoked mid-stream | Halts emission/commit per policy |
| Stream | `onComplete` | Aggregates and saves exactly one turn |
| Stream | Mid-stream `onError`/cancel | Never saves draft as final answer |
| Stream | Client reconnect | Zero duplicate turns or tool side effects |
| Storage | Backend restart | Reads back committed data |
| Storage | Two instances sharing JDBC | No reliance on JVM-local locks |
| Storage | Window eviction | Never splits turns or tool pairs |
| Privacy | Alpha submits Beta's `requestId` | Never replays Beta's data |
| Privacy | User lacking CLEAR permission | Denied before repository |
| RAG | Search after deletion request | Returns zero old Documents in deleted scope |
| Migration | ChatMemory to Session Memory | Preserves invariants on the new backend |

**Contract tests** enforce fixed interleavings to verify invariants and should run regularly in CI. **Stress/soak tests** generate high concurrent traffic to uncover load, lock contention, and rare deadlocks, yet never replace contract tests: thousands of lucky runs do not prove race freedom.

## 26. Observability evidence when a race fails

Concurrency bugs are hard to diagnose if logs merely say “500.” Useful technical fields include:

~~~text
requestId
attemptId
tenantScopeAlias
threadScopeAlias
expectedEpoch
observedEpoch
turnStateBefore
turnStateAfter
operation = read | reserve | model | commit | clear
outcome = success | stale | conflict | denied | error
timestamp
durationMs
~~~

**Never log raw Messages, Prompts, JWTs, or retrieved Documents** just to debug races. Pseudonymize IDs and restrict access. Nor are `requestId`/`threadId` suitable as high-cardinality Prometheus metric labels.

| Metric | Purpose |
| --- | --- |
| `turn_commit_conflict_total` | Stale/conflict turn counts |
| `turn_retry_total` | Spikes in retry traffic |
| `idempotency_replay_total` | Retries served from committed records |
| `stale_epoch_reject_total` | Stale writers properly fenced |
| `in_flight_turns` | Active turns currently executing |
| `memory_commit_duration` | Lock contention / slow writes |
| `stream_cancel_total` | Mid-stream cancellation rate |
| `delete_incomplete_total` | Stores with unfinished deletions |
| `vector_late_write_rejected_total` | Stale-epoch ingestion blocked |

Rising **epoch-rejection counts** aren't automatically a bug: after a user deletes or revokes access, rejecting stale writers is desired behavior. The real bug to watch for is **any Message slipping past the write fence**.

When diagnosing data reappearing after clear, gather the request start timestamp, clear commit timestamp, initial epoch, memory commit timestamp, backend/instance ID, and any unfinished Vector Store jobs. Never rely solely on old text appearing in the UI: read the repository back directly to confirm whether the data is still queryable.

## 27. Troubleshooting

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Only one of two same-thread turns survived | Read–modify–write overwrite | Latches and atomic append/CAS |
| Race test fails intermittently | Relied on `Thread.sleep` | Barriers/latches at contention point |
| CI hangs | Latch never released on assertion failure | `finally`, timeouts, pool shutdown |
| Retry created two Messages | Missing `requestId`/uniqueness | Ledger and DB unique constraint |
| Retry gave a different answer | Re-ran model after commit | Replay stored response |
| Retry tool created two orders | Idempotency enforced only in memory | Unique idempotency in tool backend |
| Messages reappear after clear | Missing epoch fencing | Atomic check-and-commit |
| Deltas still stream after revoke | Missing stream-revocation policy | Re-authorize/cancel per business rules |
| In-memory passes, JDBC fails | Unmodeled transactions/locks | Testcontainers and separate connections |
| B misses A's turn though DB has both | Prompts assembled concurrently | Serialize earlier or regenerate |
| Memory misses older turns | Eviction vs. lost update | Test separately with large window |
| `ToolResponseMessage` lost after restart | Repository lacks tool-message support | Use Session/supporting backend |
| SSE reconnect calls model again | Cold Flux re-subscribed | `requestId` and replay |
| UI shows saved despite JDBC error | ACK sent before commit | Assert persisted state |
| Vector Store retains deleted facts | Incomplete cleanup / late indexer | Write fence + search verification |
| Replayed another tenant's data | `requestId` lookup lacks ACL | Scope key and re-authorize |
| JDBC fixture invisible to workers | Outer test transaction uncommitted | Commit fixture before workers start |
| Test model answers differently | Non-deterministic output | Stub ChatModel and tools |

## 28. Capstone hands-on exercise

Build a Spring AI chatbot using **`ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemoryRepository`**, an application-owned **turn ledger**, and an optional Vector Store—with zero live LLM calls.

**Phase A — Invariants and deterministic tests**

1. Document I1–I9 per product requirements.
2. Test `VersionedTurnStore` with three turns and one thread.
3. Retrying the same `requestId` must return `ALREADY_COMMITTED`.
4. Reusing `requestId` with a different payload must return `CONFLICT`.
5. Clear increments the epoch and removes turns.
6. Use `CountDownLatch` to pause a writer before commit, clear, then release; assert `INVALIDATED`.
7. Use `CyclicBarrier` for two distinct `requestId`s; assert both turns survive.

**Phase B — Spring AI and streaming**

1. Test `ChatMemory.add/get/clear` across two conversation IDs.
2. Configure `ChatClient` with `MessageChatMemoryAdvisor` and a stub `ChatModel`.
3. Assert the model receives the authorized thread's exact Messages/roles.
4. Stream fixed deltas using `StepVerifier`.
5. Test complete, error, and cancel before commit.
6. Test `persist` throwing after UI received all deltas; never emit `saved=true` ACK.
7. Avoid calling `memory.add` manually when the Advisor already persists.

**Phase C — Retries and tools**

1. Create `requestId` R-42, commit, then simulate a lost HTTP ACK.
2. Retry R-42 and assert `ChatModel` is not called again.
3. Build a fake side-effecting tool with an idempotency key.
4. Have two attempts call the tool; assert only one new business entity is created.
5. Test submitting the same `requestId` from another tenant: never replay unauthorized data.

**Phase D — JDBC, multi-instance, and deletion**

1. Start Testcontainers PostgreSQL with app-owned migrations.
2. Give two workers separate transactions/connections.
3. Test unique `requestId` and locking/versioning on the same thread.
4. Test clear while a stale writer is about to commit.
5. Read back with a fresh connection after transactions end.
6. Run two app instances sharing the DB; never rely on JVM-local `synchronized`.
7. If using `JdbcChatMemoryRepository`, verify durability and Message ordering for your exact Spring AI version.

**Phase E — Vector Store and privacy**

1. Index Documents tagged with `sourceTurnId`, tenant, thread, and epoch.
2. Pause an old indexer right before `vectorStore.add`.
3. Clear, bump epoch, delete Documents, then release the indexer.
4. Assert late writes are rejected and `similaritySearch` finds no deleted memories.
5. Test `CLEAR` permissions separately from `WRITE` on shared threads.
6. Verify logs/metrics never leak raw Prompts or Messages.

### Acceptance criteria

| Criterion | Evidence |
| --- | --- |
| No lost updates | Barrier + DB readback |
| Turn retries create no duplicates | Unique `requestId` + replay |
| Safe tool side effects | Idempotency test |
| Clear never resurrects data | Latch + epoch fence |
| Partial streams never become final Messages | `StepVerifier` error/cancel |
| Save failures never report success | HTTP/SSE integration test |
| JDBC works across connections | Testcontainers, transactions |
| No cross-tenant leaks | Negative ACL tests |
| Vector Store blocks late indexing | Post-clear ingestion test |
| Migration preserves invariants | Re-run contract suite |
| Non-flaky tests | Barriers, timeouts, no sleeps |

## 29. Self-assessment questions

1. How does a lost update differ from valid `MessageWindowChatMemory` eviction?
2. Why does Advisor `getOrder` not serialize two concurrent requests?
3. How must an idempotency key be bound to tenant and thread?
4. Why does HTTP 504 not prove the server never committed?
5. Why should a retry after commit replay rather than re-invoke `ChatModel`?
6. How does `CONFLICT` differ from `ALREADY_COMMITTED`?
7. Why do side-effecting tools need their own idempotency?
8. What advantages do latches and barriers have over `Thread.sleep`?
9. Why should latches always be released in `finally`?
10. How can two turns both be saved yet lack each other's content in their Prompts?
11. What does an epoch protect against when clear occurs?
12. Why is checking epoch before `ChatMemory.add` often insufficient?
13. Why must transactions and unique constraints be tested against a real database?
14. With two instances running, what does JVM `synchronized` protect?
15. How does `take(1)` trigger cancellation of the upstream source?
16. Why does displaying all deltas in the UI not mean history was persisted?
17. How does Session Memory's event log differ from its active view?
18. What can a Vector Store still “remember” after `ChatMemory.clear`?
19. Which tests catch cross-tenant replay attacks?
20. What test layers belong in a complete concurrency suite?

## Official reference documentation

- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — ChatClient: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Advisors: https://docs.spring.io/spring-ai/reference/api/advisors.html
- Reactor — Testing: https://projectreactor.io/docs/core/release/reference/testing.html
- JUnit User Guide: https://docs.junit.org/current/user-guide/
- Testcontainers PostgreSQL: https://java.testcontainers.org/modules/databases/postgres/
- PostgreSQL — Explicit Locking: https://www.postgresql.org/docs/current/explicit-locking.html
- PostgreSQL — Transaction Isolation: https://www.postgresql.org/docs/current/transaction-iso.html

The schemas, fake `VersionedTurnStore`, state machine, and pseudocode in this lesson are **application-defined patterns**, not `requestId`, CAS, epoch, or cross-`ChatMemoryRepository`/Vector-Store transactional features automatically built into Spring AI. Pin your version and verify against your actual backends before production.

## Summary

**Testing concurrent updates, retries, and deletion during in-flight requests must prove data invariants, not just HTTP 200.** Use controlled execution schedules to reproduce lost updates and late commits; apply `requestId`/idempotency to both turns and side-effecting tools; use epochs and transactions to block writes after clear. Test both `call` and `stream` across complete/error/cancel, separating text shown in the UI from committed state. Finally, run JDBC/Session Memory and Vector Store integration tests to verify durability, multi-instance behavior, and tenant/thread permissions. Once invariants are verified by repeatable tests and real-store readbacks, a Spring AI chatbot can handle concurrent conversations consistently while honoring deletion requests.