# Lost Updates When Multiple Requests Write to the Same conversationId

## 1. Problem: Every Request Succeeds Yet History Is Still Missing

A Spring AI application serving users across multiple tabs or multiple HTTP requests can receive two questions **at the same time** for the same conversation. Both model calls return reasonable answers with no exceptions, yet when reading `ChatMemory` afterward, the system retains only one of the two turns.

This is the **lost update** phenomenon: two operations both base their work on an old state, and then the later write **replaces** the update made by the earlier write. With the legacy `ChatMemoryRepository` API, the risk is especially clear because `saveAll(conversationId, messages)` **replaces the entire message list** for the conversation rather than performing a version-checked append.

In the **Data Consistency** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, this lesson shows how to identify, reproduce, and resolve lost updates when using `ChatClient`, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and Memory Advisors.

After this lesson, you will be able to:

1. Explain the exact two-request schedule that causes a lost update, distinguishing it from **stale reads**, **out-of-order turns**, **duplicate writes**, and **cross-user history mixing**.
2. Identify the limits of `ConcurrentHashMap`, per-`saveAll` transactions, and a shared repository across multiple pods.
3. Build a deterministic JUnit test using `CyclicBarrier`, instead of "firing two fast requests" and hoping the bug appears.
4. Apply a per-conversation serialization mechanism within a **single JVM** and understand why it does not solve the **multi-instance** problem.
5. Compare per-conversation queues, distributed leases/locks, and **optimistic concurrency** with versioning/CAS.
6. Design retries, idempotency, and commit semantics compatible with streaming, tool calling, and provider failures.
7. Understand the capabilities of **Session Memory 2.1.0+** and what still requires coordination even after switching to an event log.

**Version note:** The main code examples use `ChatMemory`/`MessageWindowChatMemory` on Spring AI **1.1.x/2.0.x**. Starting in **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated* and slated for removal in **3.0.0**; new projects should consider **Session Memory**. The request coordination examples are application-layer solutions, **not** built-in conversation locking APIs in Spring AI.

## 2. Why Is `ChatMemoryRepository` Prone to Lost Updates?

`ChatMemoryRepository` provides read, snapshot-save, and delete operations:

```java
List<Message> before =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, newSnapshot);

repository.deleteByConversationId(conversationId);
```

By the legacy API contract, `saveAll` **replaces all existing messages** for that ID with the new list. The `MessageWindowChatMemory` policy follows this logic flow:

```java
// PSEUDOCODE to illustrate the flow, not a verbatim source copy.
void add(String conversationId, List<Message> newMessages) {
    List<Message> before =
            repository.findByConversationId(conversationId);

    List<Message> next =
            processAndTrimWindow(before, newMessages);

    repository.saveAll(conversationId, next);
}
```

`processAndTrimWindow(...)` is an **illustrative** function representing message appending and window trimming; it is not a public method to call directly. In Spring AI 2.1.0, the `MessageWindowChatMemory.add` source explicitly performs the three steps **`findByConversationId → process → saveAll`**. This is a **read–modify–write** sequence, not an atomic version-checked update.

A repository may guarantee each individual `findByConversationId` or `saveAll` call works cleanly, yet **fail to isolate the whole three-step sequence from another concurrent request**.

### How Many "Units" Exist in a Conversation?

| Term | Scope | Purpose |
| --- | --- | --- |
| `conversationId` | Logical key of a conversation | Identifies the message list to read/write |
| `Message` | A user, assistant, system, or tool message | The unit counted and managed by the memory window |
| **Turn** | One user question–answer cycle, potentially spanning tool rounds | The business unit whose order and boundaries should be preserved |
| **Model round** | A single model call within a turn | Can happen multiple times when tools are used |
| **Snapshot** | The message list currently stored in the repository for an ID | The state replaced by `saveAll` |
| **Version** | An application/backend-managed version number, if present | Used to detect whether the snapshot changed after reading |

`maxMessages(12)` caps the **number of messages**, not twelve turns or twelve tokens. When the window fills up, the policy may evict older turns; losing messages due to **intentional window eviction** is completely different from losing a turn **due to a race condition**.

## 3. Faulty Schedule: Two Requests Reading the Same Snapshot

Suppose `conversation-42` has the following history:

```text
S0 = [U0: "I am learning Spring AI",
      A0: "I will explain it step by step"]
```

Two tabs simultaneously send:

- **R1:** `U1` = "Example of MessageWindowChatMemory?"
- **R2:** `U2` = "Explain VectorStoreChatMemoryAdvisor?"

Each request calls the model, receives `A1` and `A2` respectively, and wants to keep the updated history. If both see `S0`, the execution sequence can unfold as follows:

| Time | Request R1 | Request R2 | Actual Repository State |
| --- | --- | --- | --- |
| T0 | — | — | `S0 = [U0, A0]` |
| T1 | Reads `S0` | — | `S0` |
| T2 | — | Reads `S0` | `S0` |
| T3 | Builds `S1 = S0 + [U1,A1]` | — | `S0` |
| T4 | — | Builds `S2 = S0 + [U2,A2]` | `S0` |
| T5 | `saveAll(S1)` succeeds | — | `[U0,A0,U1,A1]` |
| T6 | — | `saveAll(S2)` succeeds | **`[U0,A0,U2,A2]`** |

**Result:** R1 returned successfully, yet `U1/A1` **is no longer in the repository**. If the order of the two writes flips, `U2/A2` is lost instead. This bug is called **last writer wins** at the snapshot level.

```mermaid
sequenceDiagram
    participant R1 as HTTP Request R1
    participant R2 as HTTP Request R2
    participant M as MessageWindowChatMemory
    participant DB as ChatMemoryRepository
    R1->>M: add(ID, [U1, A1])
    M->>DB: findByConversationId(ID)
    DB-->>M: S0
    Note over R1,DB: R1 holds copy S0
    R2->>M: add(ID, [U2, A2])
    M->>DB: findByConversationId(ID)
    DB-->>M: S0
    R1->>DB: saveAll(ID, S0+[U1,A1])
    Note right of DB: Store briefly has R1
    R2->>DB: saveAll(ID, S0+[U2,A2])
    Note right of DB: R1 is overwritten
```

The diagram illustrates **two standalone `add` operations**. With `MessageChatMemoryAdvisor`, the exact timing of adding user/assistant messages also depends on the adapter, `.call()` vs. `.stream()`, version, and tool loops. Nevertheless, lost updates can still happen whenever **any two snapshot-modifying operations for the same ID** read the same version and write back a new one.

### Why Is This Bug Worse Than "The Model Forgot"?

- The application may still return HTTP 200 and complete text to both R1 and R2.
- One turn exists only in logs or client UI, missing from the memory seen by the next turn.
- The model in R2 may **never have seen R1**, so even if both are somehow saved, causal ordering in the conversation is still not guaranteed.
- If a tool already executed a side effect, "losing memory" does not undo the external action.
- For auditing, a windowed `MessageWindowChatMemory` is not a complete source transcript; an overwritten snapshot may be unrecoverable.

## 4. Distinguishing Lost Updates from Related Bugs

| Phenomenon | Symptom | Cause / How to Verify |
| --- | --- | --- |
| **Lost update** | Both R1/R2 succeed yet final repository holds only one turn | Both branches read the same old snapshot and `saveAll` overwrites the other |
| **Stale read** | R2 replies unaware of R1 even though R1 is about to finish | R2 built its prompt before R1 committed; no message has to be lost |
| **Out-of-order turns** | Answer for U2 appears before U1 despite UI order | Different scheduler/LLM latencies; requires business-level ordering |
| **Duplicate turn** | Same request appears twice | HTTP retries, at-least-once queues, missing idempotency |
| **Truncated window** | Very old turns disappear due to `maxMessages` | **Policy-driven** eviction; not necessarily a bug |
| **Conversation mixing** | User A's messages appear in user B's chat | Shared ID, missing authorization/tenant checks, mutable singleton state |
| **Write failure / partial turn** | Missing assistant reply or error status | Provider/DB/stream cancel, incomplete write, or rollback failure |

Do not jump to "lost update" simply because an old message disappeared under `maxMessages`. Reproduce within a **sufficiently large** window, record request IDs, and verify that a snapshot was overwritten **even before hitting the window limit**.

## 5. Why Is a Thread-Safe Repository Still Not Enough?

### 5.1. `ConcurrentHashMap` Does Not Make `add` a Transaction

Spring AI's `InMemoryChatMemoryRepository` uses a `ConcurrentHashMap`. That map supports concurrent access on its own structure, but `MessageWindowChatMemory.add` does **not** automatically wrap the entire read–process–write sequence in an atomic key-level operation like `compute`.

```text
Thread-safe map:
  get(key)       => safe at individual operation level
  put(key, list) => safe at individual operation level

DOES NOT MEAN:
  get(key) + process(list) + put(key, result)
  is a transaction preventing lost updates.
```

Likewise, making a variable holding `conversationId` `volatile` or `AtomicReference` **does not solve** lost updates. What needs synchronization is the **entire turn lifecycle touching the same conversation**, not reading/writing a single variable.

### 5.2. JDBC Transactions Around `saveAll` Can Still Lose Turns

Suppose `JdbcChatMemoryRepository.saveAll` deletes and inserts the list inside a transaction. That protects the integrity of **one snapshot write**, yet two calls can still both read `S0` beforehand and sequentially write `S1` and `S2`.

A transaction **wrapping only `saveAll`** does not preserve the invariant that `S2` must include the turn committed in `S1`. Guaranteeing that requires a **conversation-level transaction/lock covering the read–modify–write decision**, or **versioned CAS** to reject writes against a stale snapshot.

For an LLM call lasting several seconds, **holding a DB transaction or row lock across network wait time is discouraged** purely for ordering. It ties up connections, increases lock duration, and creates bottlenecks; see the queue/lease/version approaches below.

### 5.3. Sharing a Database Across Multiple Pods Does Not Solve Ordering

```mermaid
flowchart LR
    U["User opens two tabs"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + MemoryAdvisor"]
    LB --> P2["Pod B: ChatClient + MemoryAdvisor"]
    P1 --> DB[("Shared JDBC/Redis Repository")]
    P2 --> DB
```

Two pods pointing to a shared repository ensure **data survives restarts and pod hops**, but do not automatically enforce "one turn per conversation at a time." A `synchronized` block or `ReentrantLock` in Pod A also **does not lock Pod B**.

## 6. Configuring Spring AI to Observe the Real Scenario

Keep a single shared `ChatMemory` and `ChatClient` configuration, passing the ID **per request**:

```java
package com.example.consistency;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem(
                        "You are a Spring AI learning assistant. Answer clearly.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

With the right memory starter, Spring AI auto-configures an in-memory repository or uses a custom declared repository. **Never declare two beans with the same role** and lose track of which one `ChatClient` uses. `ChatClient.Builder` is auto-configured by Spring AI from the active ChatModel starter; sharing a single client is not the source of lost updates—**concurrent turns on the same `conversationId` are what must be controlled**.

Illustrative service:

```java
package com.example.consistency;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class UnsafeConcurrentChatService {

    private final ChatClient client;

    public UnsafeConcurrentChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String memoryKey, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryKey))
                .call()
                .content();
    }
}
```

Here `memoryKey` **must** be resolved by the server after verifying that the user/tenant owns the conversation. This example only shows the memory flow and **does not implement HTTP authentication**. If R1 and R2 call `ask(key, ...)` concurrently, this service **has no serialization** to prevent snapshot contention.

## 7. Reproducing Lost Updates with a Deterministic Test

Tests that simply "launch two threads at once" are often flaky: many runs schedule sequentially and hide the bug. To **prove** the exact nature of a lost update without calling an LLM, wrap an in-memory repository with a test wrapper that forces **the first two reads** to fetch the same snapshot before proceeding together.

### 7.1. Test Repository Blocking After Reading Snapshot

```java
package com.example.consistency;

import java.util.List;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class TwoReadersBarrierRepository implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate =
            new InMemoryChatMemoryRepository();

    private final CyclicBarrier bothHaveRead = new CyclicBarrier(2);
    private final AtomicInteger reads = new AtomicInteger();

    void seed(String id, List<Message> messages) {
        // Bypass the barrier when preparing test fixtures.
        delegate.saveAll(id, messages);
    }

    @Override
    public List<Message> findByConversationId(String id) {
        List<Message> snapshot = delegate.findByConversationId(id);

        // Force the first two callers to both read the snapshot
        // before either is allowed to write.
        if (reads.incrementAndGet() <= 2) {
            try {
                bothHaveRead.await(5, TimeUnit.SECONDS);
            }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError("Test interrupted", e);
            }
            catch (BrokenBarrierException | TimeoutException e) {
                throw new AssertionError("Did not reach two readers", e);
            }
        }
        return snapshot;
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        delegate.saveAll(id, messages);
    }

    @Override
    public void deleteByConversationId(String id) {
        delegate.deleteByConversationId(id);
    }

    @Override
    public List<String> findConversationIds() {
        return delegate.findConversationIds();
    }
}
```

`TwoReadersBarrierRepository` is a **test double**, **never to be used in production**. It intentionally blocks until both threads have read the snapshot, making the "two callers reading `S0`" schedule repeatable.

### 7.2. JUnit Proving One of the Two Turns Is Overwritten

```java
package com.example.consistency;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class LostUpdateReproductionTest {

    @Test
    void concurrentAddCanLoseOneTurn() throws Exception {
        var repository = new TwoReadersBarrierRepository();
        String id = "race-" + UUID.randomUUID();

        repository.seed(id, List.of(
                new UserMessage("U0"),
                new AssistantMessage("A0")));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> r1 = pool.submit(() -> memory.add(id, List.of(
                    new UserMessage("U1"),
                    new AssistantMessage("A1"))));

            Future<?> r2 = pool.submit(() -> memory.add(id, List.of(
                    new UserMessage("U2"),
                    new AssistantMessage("A2"))));

            r1.get(10, TimeUnit.SECONDS);
            r2.get(10, TimeUnit.SECONDS);

            var stored = repository.findByConversationId(id);

            // If both turns survived: 2 + 2 + 2 = 6 messages.
            // With snapshots overwriting each other: only 2 + 2 = 4.
            assertEquals(4, stored.size());

            String lastUser = stored.get(2).getText();
            assertTrue(List.of("U1", "U2").contains(lastUser));
        }
        finally {
            pool.shutdownNow();
            repository.deleteByConversationId(id);
        }
    }
}
```

This is a **negative test designed to expose the race**, not a desired product contract. `maxMessages(20)` is large enough not to trim any turn in this example. Both `Future`s complete cleanly; the final snapshot has only **four** messages instead of six. Which one wins depends on write timing, so the test **does not** hard-code R1 or R2 as the lost turn.

The value of `CyclicBarrier` is simulating the **exact repository contention point** without depending on model or network latency. To verify your fix, add a **positive test**: two turns coordinated sequentially produce a final snapshot of **six** messages in an order matching processing order.

### What This Test Does Not Prove

- It does not cover every way `MessageChatMemoryAdvisor` handles user/assistant messages across versions.
- It does not test deadlocks, lease expiration, or locking across two pods.
- It does not verify durability across restarts or DB commit failures.
- It does not show whether R2's model call saw R1's answer.
- It does not guarantee safety for tools with side effects.

Keep **race-reproduction unit tests** separate from **full integration tests** of the production API.

## 8. Single-JVM Solution: Serialize by Conversation

If the application runs only **a single instance**, the most direct fix is requiring all calls for the same conversation to **wait for one another**. However, do not use **one global lock** that makes user A wait on user B.

A class managing a fixed number of **striped** locks:

```java
package com.example.consistency;

import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class LocalConversationGate {

    private final ReentrantLock[] stripes;

    public LocalConversationGate(int stripeCount) {
        if (stripeCount < 1) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public <T> T execute(String memoryKey, Supplier<T> action) {
        if (memoryKey == null || memoryKey.isBlank()) {
            throw new IllegalArgumentException("Missing memoryKey");
        }
        int index = Math.floorMod(memoryKey.hashCode(), stripes.length);
        ReentrantLock lock = stripes[index];
        lock.lock();
        try {
            return action.get();
        }
        finally {
            lock.unlock();
        }
    }
}
```

Register a **single instance** of the gate as a bean:

```java
@Bean
LocalConversationGate conversationGate() {
    return new LocalConversationGate(256);
}
```

And in the synchronous service:

```java
public String ask(String authorizedMemoryKey, String question) {
    return conversationGate.execute(authorizedMemoryKey, () ->
            chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID,
                            authorizedMemoryKey))
                    .call()
                    .content());
}
```

`conversationGate` and `chatClient` are dependencies injected into the service. `authorizedMemoryKey` must be resolved from the conversation mapping **after authenticating the user/tenant**.

With this approach, the lock is held while:

1. The Memory Advisor reads current history.
2. The model generates a response, potentially calling tools or waiting on the provider.
3. The Memory Advisor saves the turn after the response.

When R2 arrives for the same key after R1, R2 only starts **after R1 exits the gate**. As a result, R2 sees the history R1 just persisted on normal completion.

### Why Choose Stripes Instead of `ConcurrentHashMap<String, ReentrantLock>`?

Creating a new lock per conversation lets the map grow unboundedly without an eviction lifecycle policy. Worse, deleting a lock from the map right after `unlock()` can cause two waiting threads and a new thread to **hold two different lock objects for the same ID**.

`LocalConversationGate` uses **256 fixed locks**, eliminating per-ID lock leakage. The downside is that **two distinct IDs hashing to the same stripe are serialized unnecessarily**; this is a safety/memory trade-off, not evidence that they belong to the same conversation.

**Limitations:** this solution only works in a **single JVM** and for synchronous `.call()` flows. Never use `synchronized` or `ReentrantLock` in a way that blocks the WebFlux event loop; streaming returns a `Flux` immediately, so locking around **Flux creation** does not guard the subscription lifecycle through memory write. For reactive or multi-instance setups, use a dedicated managed queue or lease.

## 9. Multiple Pods: System-Wide Coordination Is Required

When a user can send two requests with the same `conversationId` to two different pods, all pods must agree on **who gets to process the next turn**.

```mermaid
flowchart TD
    A["Request R1 / memoryKey=X"] --> Q["Queue / coordinator partitioned by X"]
    B["Request R2 / memoryKey=X"] --> Q
    C["Request R3 / memoryKey=Y"] --> Q
    Q --> W1["Worker: processes X sequentially"]
    Q --> W2["Worker: processes Y independently"]
    W1 --> DB[("Shared memory / session repository")]
    W2 --> DB
```

Common approaches:

| Approach | Scope and Benefits | Risks That Must Be Handled |
| --- | --- | --- |
| **Queue partitioned by memoryKey** | All turns for the same key flow in order; other users run in parallel | At-least-once retries, dead-letter handling, per-partition ordering, backpressure, idempotency |
| **Distributed lease/lock** | One pod holds processing rights for a key during the lease | Lease expiry while LLM is still running, clock skew, crashes, stale owners, requires **fencing tokens** |
| **Per-session single-flight at gateway/router** | Simple with sticky sessions or single owner | Sticky sessions are only routing; failover and scaling still need ownership rules |
| **Optimistic version/CAS** | Avoids holding locks during model calls; detects conflicts at commit | Must decide conflict resolution; answers built from stale prompts may need regeneration |
| **Session event log** | Never overwrites snapshots; preserves event history | **Does not automatically guarantee** sequential user turns or prevent models from reading stale context |

### Why Not Hold a Database Transaction Around the Entire LLM Call?

```text
BEGIN TRANSACTION
SELECT ... FOR UPDATE
CALL EXTERNAL LLM (can take seconds or longer)
DELETE + INSERT snapshot
COMMIT
```

This holds row locks and DB connections across network wait time, causing contention for other requests, timeout issues, and long-lived transactions. If used, it needs strong justification, strict timeouts, and load analysis. Normally, you should **decouple answer generation time from short storage transactions**, coordinating beforehand via a queue/lease or checking versions at commit.

### Fencing Tokens for Distributed Leases

A TTL lock only guarantees temporary ownership. If worker A holds a lease but pauses longer than the TTL, worker B can acquire a new lease and process the next turn. When A wakes up, it can still write a **stale snapshot** unless the backend rejects it.

Therefore, pair leases with a **monotonically increasing fencing token** or version/generation checked **at write time**; older tokens must not be allowed to write after newer tokens. Do not treat Redis `SET NX EX` or an expiring lock as a complete solution when strict consistency is required.

## 10. Optimistic Concurrency: Versioning Snapshots

The standard legacy `ChatMemoryRepository` has `findByConversationId` and `saveAll`, **with no `expectedVersion` or CAS parameter**. To use optimistic locking, you need a **custom repository/coordinator** or an additional business data layer—simply adding `@Transactional` around `ChatClient` calls does not magically give you CAS.

Example PostgreSQL schema **designed by the application**:

```sql
CREATE TABLE conversation_snapshot (
    memory_key VARCHAR(128) PRIMARY KEY,
    version BIGINT NOT NULL DEFAULT 0,
    messages_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

When two requests both read `version=8`, only one is permitted to advance it to `9`:

```sql
UPDATE conversation_snapshot
   SET messages_json = :next_snapshot,
       version = version + 1,
       updated_at = CURRENT_TIMESTAMP
 WHERE memory_key = :memory_key
   AND version = :expected_version;
```

Check **affected rows**:

- `1`: new snapshot committed successfully, version incremented.
- `0`: conversation does not exist **or** version changed; diagnose and handle the conflict. Never report success if the data was not written.

For new conversations, create the row using an appropriate `INSERT ... ON CONFLICT ...` statement before using CAS; do not assume `UPDATE` inserts missing rows. Keep the `UPDATE`, version check, and message payload in an appropriate transaction.

### Do Not Blindly "Retry Save"

Scenario:

1. R1 and R2 both read version 8.
2. R1 calls the model and commits version 9.
3. R2 called the model **on version 8 history**, then fails CAS.

If R2 simply reads version 9 and **splices its old answer into the new snapshot**, history contains both turns yet **A2 was generated without knowing about R1**. You prevented losing a message, but **failed semantic consistency**.

Choose one of these valid policies upfront:

- **Reject conflict:** Return HTTP 409 or a "conversation changed" status; client resends after fetching the latest turn.
- **Regenerate on fresh history:** Read the new version, rebuild the prompt, re-call the model, and CAS again with a bounded retry count.
- **Serialize from the start:** Enqueue R2 so it only starts after R1 commits—best when strictly ordered dialogue is needed.

If R2 already invoked a tool with side effects, **do not automatically re-invoke the tool** just to rerun the LLM. Tools need idempotency keys, state tracking, and proper compensation/no-repeat policies.

## 11. Session Memory 2.1.0+: What Does an Append-Only Log Help With and Not Help With?

Spring AI 2.1.0 introduces **Session Memory** to gradually replace `ChatMemory`. A session stores `SessionEvent`s in an **append-only log**, then constructs an **active view** for prompts. Compaction or context limiting does not need to overwrite or delete the underlying event log.

Comparison:

| Aspect | Legacy Chat Memory | Session Memory 2.1.0+ |
| --- | --- | --- |
| Write model | `saveAll` replaces message **snapshot** for an ID | **Append events** to session log |
| Windowing | `MessageWindowChatMemory` truncates messages directly in snapshot | Active view / compaction is a projection over the event log |
| Tool transcript | Depending on advisor order and repository, some legacy backends drop tool messages | Session events are designed to preserve tool rounds |
| Version/CAS | `ChatMemoryRepository` SPI has no `expectedVersion` | `SessionRepository.appendEvents(id, events, expectedVersion)` provides batch CAS |
| Snapshot-style lost update | Possible when two writers replace the snapshot | **Eliminates snapshot-overwrite mechanism** when events are appended properly |
| Guarantees user-turn order / fresh prompt | Not built in | **Still not automatic**: two turns can run concurrently and read an old view |

Session Memory integration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`chatModel`, `sessionService`, and `authorizedSessionId` must come from application configuration/handlers. `spring-ai-starter-model-session-jdbc` can auto-configure `SessionService` on an appropriate DataSource. Switching from `JdbcChatMemoryRepository` to `JdbcSessionRepository` **does not automatically migrate data**, as their schemas and storage models differ.

### CAS on Session Repository: A Tool for State Control

In the 2.1.0 `SessionRepository` API, `appendEvents(sessionId, events, expectedVersion)` writes **the entire batch** only when the version matches; otherwise it returns `false`. `getEventVersion(sessionId)` reads the version as the basis for the attempt.

Illustrative code for an **application-defined business event**:

```java
import java.util.List;

import org.springframework.ai.session.EventType;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionRepository;

public boolean recordClaim(
        SessionRepository repository,
        String sessionId,
        String requestId) {

    long expected = repository.getEventVersion(sessionId);

    SessionEvent claim = SessionEvent.builder()
            .sessionId(sessionId)
            .type(EventType.of("APP.TURN_CLAIM"))
            .payload("requestId", requestId)
            .build();

    return repository.appendEvents(
            sessionId, List.of(claim), expected);
}
```

This is **a single CAS operation**, not a full mutex implementation. To use a claim event as a logical lock, you must **read current claims**, decide whether new work is allowed, and CAS on the version you just read—adding bounded retries, leases/ownership, dead-worker recovery, completion states, and idempotency. The session must already exist per the repository contract.

Spring AI uses version-checked appends to guard updates such as **compaction boundaries** when the log changes concurrently; that capability **does not automatically make every ChatClient turn single-flight**. If your product requires "the next turn must see the full previous turn," you still need application-layer queuing, locking, or coordination.

## 12. Retries, Idempotency, and Failures After Answering

A harder problem than lost updates is **the system not knowing for sure whether a request committed** when the network drops right at write time.

### Failure Matrix Across Turn Lifecycle

| Stage | Symptom | Correct Action |
| --- | --- | --- |
| Before reading memory | No turn has started | Safe to retry once authorization is verified |
| After reading, before calling LLM | Prompt snapshot may now be stale | Wait in queue or re-check version |
| During LLM call | Timeout / stream error | Check turn state; avoid assuming an assistant final exists |
| After model returns answer, before writing memory | Answer generated but memory uncommitted | Avoid claiming "saved" before confirmation; compensate or set state |
| During `saveAll` / append event | Unclear whether commit happened | Read back by request/event ID before retrying to avoid duplicate writes |
| After commit, before HTTP response | Client assumes failure and resends | Idempotency key must return the prior result or committed status |
| Tool executed, then memory fails | Side effect exists outside chat memory | Do not blindly rerun tool; separate reconciliation/compensation |

### Application-Layer Turn State Model

You can design a dedicated table/state machine to track turns:

```text
requestId: "req-202"
conversationKey: "server-generated-memory-key"
status: PENDING -> RUNNING -> COMMITTED
                                  |
                           FAILED / CANCELLED
inputHash: SHA-256(canonical request payload)
resultRef: location of committed answer
versionRead: 8
versionCommitted: 9
```

`requestId` should be server-validated or checked against spoofing/replay; never treat a client-chosen ID as sufficient authorization for a conversation. With at-least-once queues, an idempotency table/unique key scoped to `tenant + conversation + requestId` avoids duplicate execution. Keep the decision to **reprocess, reject, or return the cached result** consistent with side effects.

**Never promise "exactly once" from a single memory read.** A turn may coordinate a model provider, tool APIs, a memory store, and an HTTP response—systems that do not share automatic transactions. Practical designs rely on **at-least-once delivery + idempotent processing + queryable commit state**.

## 13. Streaming and Tool Calling Expand the Contention Scope

### 13.1. Reactive Streaming Does Not Commit When Creating the `Flux`

```java
Flux<String> chunks = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .stream()
        .content();
```

`.stream()` returns a publisher; advisor processing and side effects typically begin upon subscription. If a service only locks while **returning the `Flux` object**, the lock may release **before** the request actually reads memory or saves the response.

For WebFlux, coordination must retain ownership **from subscription start until the turn commits or aborts**, covering `onComplete`, `onError`, and `cancel`. Never use `ReentrantLock.lock()` to hold a blocking lock on the event loop; consider a per-conversation reactive queue/actor or an asynchronous coordinator.

When a client closes the connection, some tokens may already have reached the UI while the final `AssistantMessage` **has not been saved**. Define a clear policy:

- Persist the complete answer only when the provider completes successfully.
- Record `PARTIAL/CANCELLED` status in a separate event log if auditing is needed.
- Return the previously committed result if the client retries with the same request ID.
- Never let subsequent requests treat streamed-but-uncommitted tokens as confirmed history.

### 13.2. Tool Side Effects Do Not Roll Back with Memory

In Spring AI 2.0+, `ToolCallingAdvisor` can invoke the model over multiple rounds. When the default memory advisor sits **outside the tool loop**, typically only the user and final assistant messages are persisted; intermediate tool requests/responses live inside the tool loop's history.

If a tool places an order or sends an email and the model or memory later fails, **do not** retry the whole turn like a pure write. Use an idempotency key on the tool's API, execution state tracking, bounded retries, and authorization guards. If memory needs to retain the full tool transcript, use a suitable repository or Session Memory 2.1.0+.

```mermaid
flowchart TD
    R["Receive authenticated requestId"] --> Q{"Does conversation have an active turn?"}
    Q -->|Yes| W["Enqueue or return conflict"]
    Q -->|No| S["Read memory/version"]
    S --> L["Call LLM and idempotent tools"]
    L --> C{"Commit valid?"}
    C -->|Yes| OK["Mark COMMITTED / return answer"]
    C -->|No| X["Re-read state, handle conflict"]
    X --> W
```

## 14. Privacy: ID Collisions Cause More Than Races

`conversationId` is a **data lookup key**, not an authorization token. Two distinct failure modes exist:

1. **Same user, same conversation, two parallel requests:** Risk of lost updates, stale prompts, and out-of-order turns.
2. **Two different users sharing a constant ID like `"default"`:** Risk of **cross-user data leakage** even when requests execute completely sequentially.

A production system needs to:

- Generate an unguessable **public conversation ID** and a server-managed **internal memory key**.
- Store `tenantId + ownerSubject + publicConversationId → memoryKey` in an authorization-checked database.
- Use the verified `memoryKey` as the **single shared key** for gates, queues, and repositories. If the gate keys by public ID while the repository uses another key, two requests can enter separate coordination paths.
- Enforce authorization in endpoints that read, write, reset, list, and delete memory; memory stores do not enforce ACLs themselves.
- Never log raw prompts, transcripts, tool results, or tenant-specific documents in metrics. Trace using request IDs and sanitized correlation IDs.

If users can create multiple conversations, **lock per conversation**, not across the entire user, unless business rules require it.

## 15. Observing and Testing Consistency in Production

### 15.1. What to Measure

| Metric / Trace Field | Explanation | Operational Alert |
| --- | --- | --- |
| `activeTurnsPerConversation` | Concurrent turns on the same memory key | `> 1` when policy specifies single-flight |
| `conversationQueueWaitMs` | Time R2 waits for the previous turn | Sustained P95/P99 spikes degrade UX |
| `memoryReadVersion` / `writeVersion` | Basis for detecting stale snapshots (if app tracks versions) | High version mismatch or retry rates |
| `casConflictCount` | CAS failures due to changed version | Above baseline or surging after scaling |
| `memoryWriteFailures` | Commit failures | Answers sent to users but not persisted |
| `duplicateRequestCount` | Idempotency hits on same request ID | HTTP retries / queue redeliveries |
| `abortedOrPartialTurns` | Cancelled/errored turns | History only reflects committed parts |
| `lostTurnDetectionCount` | Reconciling COMMITTED requests against source events/messages | Any discrepancy warrants investigation |
| `promptTokens` / `completionTokens` | Cost per model round | Retries spawn extra model rounds and increase spend |

Never use raw `conversationId` as a **metrics label** due to high cardinality and potential identifier exposure. When debugging requires tracing a conversation, place the ID in secured logs with appropriate retention and access control, without outputting user content.

### 15.2. Mandatory Test Matrix

| Scenario | How to Construct | Pass Criteria |
| --- | --- | --- |
| Two `add`s on same snapshot | `CyclicBarrier` as in Section 7 | **Reproduces the bug** on uncoordinated implementations; serves as regression target |
| Fixed with local gate | Two requests, same ID, single JVM | Both turns persisted; later request reads earlier turn |
| Two different IDs | Parallel requests on ID A/B | Independent execution; no message mixing and no blocking except stripe collisions |
| Two pods, same ID | Load balancer spreads A/B | Queue/lease/version works across pods |
| Crash after model, before commit | Fault injection | Pending/error state is not treated as COMMITTED |
| HTTP retry after commit | Same request ID sent twice | No duplicate turns or repeated tool side effects |
| CAS conflict | Both read version 8 | One commits cleanly; the other retries or rejects in a controlled way |
| Lease expiry mid-LLM | Worker A stalls, B takes new lease | Fencing rejects A's stale snapshot write |
| Window trims history | Exceed `maxMessages` across turns | Distinguishes policy eviction from lost updates |
| Streaming cancel | Cancel mid-`Flux` | Assistant turn is not reported complete without commit |
| Tool with side-effect API | Fault injection after tool result | Retry does not re-execute tool unintentionally |
| Two tenants with same public ID | Create two distinct owners/tenants | Mapping/ACL isolates them; neither reads the other's history |
| Restart / failover | Pod bounce or restart | Committed data survives when using a durable backend |

### Positive Test for Serialization Policy

With a properly scoped gate, do not place the barrier-test repository **inside the lock**, because the barrier forces two readers to **pass through `findByConversationId` simultaneously**—whereas a working gate **intentionally prevents that**.

Instead, use a standard in-memory repository and two requests on the same key:

```java
// Illustrative test logic:
// 1. Create LocalConversationGate and MessageWindowChatMemory with
//    a standard repository.
// 2. Two Futures concurrently call gate.execute(id, () ->
//        memory.add(id, List.of(user, assistant))).
// 3. Wait for both Futures to complete.
// 4. Assert the repository holds both user/assistant pairs,
//    not only the later write.
// 5. Run across multiple other IDs as well to measure parallelism.
```

To verify the real `ChatClient` layer, use a mock/scripted `ChatModel` to control when the model starts/finishes; place an observer **after the memory advisor** to assert that R2's prompt already contains R1's history. Do not rely solely on the model echoing a marker as your only proof.

## 16. Lost Update Incident Response Runbook

When a user reports "I just asked a question and the chatbot forgot it":

1. **Scope the incident:** Obtain the server-side memory key/correlation ID (without asking the user for secrets) and check whether two requests arrived nearly simultaneously.
2. **Check the window:** Did `maxMessages` evict the older turn by design, or should the snapshot still have had room for it?
3. **Compare commit states:** Do two HTTP 200s correspond to two memory commits? If commits aren't measured, that is an observability gap.
4. **Look for dual reads at the same version:** Inspect read/modify/save traces, timestamps, or custom version fields in a controlled environment.
5. **Check multi-pod activity:** Could the same ID have been handled concurrently on two instances?
6. **Check tools and streaming:** Were there cancellations, timeouts, `returnDirect`, or tool side effects missing from memory?
7. **Never backfill history by guessing with an LLM:** If recovery is needed, restore from verified event/audit logs; never fabricate missing messages.
8. **Prevent recurrence:** Enable queuing/CAS and idempotency, and add a regression test forcing the deterministic interleaving.
9. **Re-measure:** Track `lostTurnDetectionCount`, queue latency, token cost, and throughput so fixing the race does not introduce an excessive bottleneck.

In particular, if the repository is **InMemory** and the application restarts, disappearing history is a **durability** issue requiring no lost update at all. If two users see each other's messages, check **conversation IDs and authorization** before blaming concurrency.

## 17. Hands-On Exercises

### Exercise 1 — Prove the Race

Run `LostUpdateReproductionTest` on `MessageWindowChatMemory.maxMessages(20)`. Explain why both `Future`s finish yet only one new pair remains; vary submission order without asserting which request always wins.

### Exercise 2 — Fix in a Single JVM

Create a `LocalConversationGate(256)` bean and wrap the **entire** synchronous turn inside `execute(memoryKey, ...)`. Write a positive test for the same ID and a test for two distinct IDs. Explain why naively adding/removing locks in a map can introduce a secondary race.

### Exercise 3 — Design for Multiple Pods

Suppose an application has three pods, shares a JDBC repository, and one conversation receives two turns within 100 ms while LLM calls take several seconds. Pick either **per-key queue** or **lease with fencing tokens**; draw the recovery timeline if a pod dies mid-turn, and state exactly when a request is considered COMMITTED.

### Exercise 4 — Version/CAS and Stale Prompts

Simulate R1 and R2 both reading version 8, R1 writing version 9, and R2 failing CAS. Compare three policies: HTTP 409, re-calling the model on the updated history, and serializing before calling the model. For a tool with side effects, determine which policy prevents erroneous tool re-execution.

### Exercise 5 — Session Memory and Event Logs

Try Spring AI 2.1.0's `SessionService` and `SessionRepository`. Compare append-only logs, active views, and `appendEvents(expectedVersion)` with `ChatMemoryRepository.saveAll`. Show how append-only avoids **overwriting the whole snapshot**, yet still requires checking concurrent turn ordering.

## 18. Summary and References

**Lost updates on the same `conversationId` are a failure of the read–modify–write sequence, not "the LLM forgetting information."** In the legacy Chat Memory API, `MessageWindowChatMemory` reads a list, processes it, and calls `saveAll` to replace the snapshot, allowing two requests to overwrite each other even when individual repository operations are thread-safe. The fix must be scoped properly: **per-conversation locking/queuing** for ordered turns, **version/CAS** to reject stale snapshot writes, **idempotency** to prevent duplicate turns/tools, and **authorization** to avoid mixing users' conversations. Session Memory with an append-only event log eliminates one class of snapshot-overwrite risk, yet **does not automatically ensure** sequential turn processing or prevent stale prompts.

Official references:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `conversationId`; deprecated since 2.1.0.
- [Spring AI — MessageWindowChatMemory source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): the `findByConversationId → process → saveAll` flow.
- [Spring AI — ChatMemoryRepository API](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll` replaces the full list with no expected-version check.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, active views, compaction, and session repositories.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionEvent`, ordering, and active-view construction.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `appendEvents(expectedVersion)`, optimistic concurrency, and bounded retry strategies.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `event_version` and concurrent update controls.