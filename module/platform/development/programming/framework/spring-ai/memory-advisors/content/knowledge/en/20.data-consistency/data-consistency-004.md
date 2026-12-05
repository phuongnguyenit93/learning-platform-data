# Synchronizing Multiple Application Replicas Sharing a Common Repository

## 1. Problem: Sharing the Same Database Can Still Lose Conversations

Consider a Java teaching assistant running **three Spring Boot replicas** behind a load balancer. A learner is using a conversation with ID `C-42`. The first request lands on **App A**: "The project currently uses Java 21." Immediately afterward, the learner sends a second request that lands on **App B**: "My database is PostgreSQL." Both instances have `ChatClient`, `MessageChatMemoryAdvisor`, and `MessageWindowChatMemory`, all wired to **the same JDBC `ChatMemoryRepository`**.

Sharing a repository gives App B a chance to read the context App A saved; however, it **does not guarantee the two turns execute sequentially**, nor does it guarantee no messages are lost. When two instances read the same snapshot and write back modified snapshots, the final result may retain **only one of the two updates**. Even when the database writes succeed completely, the prompts for the two model calls may still be built from **two stale snapshots**.

This lesson, **"Synchronizing Multiple Application Replicas Sharing a Common Repository,"** belongs to the **Data Consistency** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its goal is a deep understanding of managing context via `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`—operating safely when storing and retrieving messages across JDBC, NoSQL, message windows, or semantic memory with Vector Stores while safeguarding privacy, cost, and consistency.

**Learning outcomes:**

1. Distinguish **shared persistence**, **read-your-writes**, **lost updates**, **stale reads**, **linearizable writes**, **turn ordering**, and **idempotency**.
2. Explain why `MessageWindowChatMemory.add` combining `get → process → saveAll` risks lost updates across multiple app instances.
3. Explain why `MessageChatMemoryAdvisor` typically persists the user message **before** calling the model and the assistant message **after** the response arrives, introducing intermediate states.
4. Build a two-competing-writers simulation and verify it using schedule-controlled tests.
5. Design approaches using **per-conversation serialization**, **CAS/optimistic locking**, and **queues/leases with fencing**, distinguishing their pros and cons.
6. Avoid insufficient fixes such as sticky sessions, single-JVM `synchronized`, Redis Pub/Sub, or wrapping only a single `saveAll` in a transaction.
7. Use Spring AI 2.1+'s `SessionRepository.getEventVersion`, `appendEvents(expectedVersion)`, and event log within their intended scope.
8. Design error/retry/idempotency handling, cache invalidation, authorization, and production observability.

> **Version scope:** Spring AI **2.1.0** marks `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and legacy Chat Memory repositories as *deprecated*, slated for removal in 3.0.0. **Session Memory** is the replacement; `VectorStoreChatMemoryAdvisor` is not deprecated. Accordingly, this lesson covers both **risk mitigation for legacy systems** and the **new session/event-log mechanisms**. When using Spring AI 1.x, 2.0, or a specific 2.1.x release, always verify against the Javadoc/source of that exact dependency.

## 2. Multi-Instance Architecture Sharing One Repository

```mermaid
flowchart TD
    USER["User sends chat turns"] --> LB["Load balancer"]
    LB --> A["App A: ChatClient + Memory Advisor"]
    LB --> B["App B: ChatClient + Memory Advisor"]
    LB --> C["App C: ChatClient + Memory Advisor"]
    A --> MEMA["MessageWindowChatMemory A"]
    B --> MEMB["MessageWindowChatMemory B"]
    C --> MEMC["MessageWindowChatMemory C"]
    MEMA --> DB[("Shared ChatMemoryRepository: JDBC/NoSQL")]
    MEMB --> DB
    MEMC --> DB
    A -. "Call model" .-> LLM["ChatModel provider"]
    B -. "Call model" .-> LLM
    C -. "Call model" .-> LLM
```

**What this achieves:** all three apps share one message store, so if a turn commits successfully and the next turn reads the latest source, switching nodes does not inherently lose context.

**What is not guaranteed:** the three processes have independent execution schedules, heaps, caches, and model calls. There is no automatic mutex or transaction spanning **from loading history to writing the final response** simply because they share a database.

| Concern | What Does a Shared Repository Help With? | What Is Still Missing? |
| --- | --- | --- |
| Persistence | Messages do not depend on a single app's heap. | Needs backups, retention, and appropriate tool-type support. |
| Restart recovery | New nodes read back committed state. | Does not automatically resume in-flight requests or model calls. |
| Request routing across apps | Another app can read the same `conversationId`. | Must verify IDs, tenants, permissions, and stale caches. |
| Lost updates | The database provides successful write operations. | Needs serial processing or cross-update versioning/CAS. |
| Turn order | Repository may return messages in stored order. | **Stored order** does not necessarily match **user send order**. |
| Prompt consistency | Each request can load existing messages. | Concurrent requests may build prompts from snapshots missing the other turn. |
| Data deletion | Provides a central place to delete. | Must coordinate in-flight requests and caches/vectors/backups. |

### 2.1. Do Not Use InMemoryChatMemoryRepository for Shared Data

`InMemoryChatMemoryRepository` stores data in the memory of **a single JVM**. Even if App A and App B both declare a `@Bean ChatMemoryRepository` of the same type, they remain **two separate instances** in two processes. Having identical bean names does not mean "shared memory."

If persistent shared storage is needed, pick a supported JDBC/NoSQL repository and configure the same data source and schema/collection. If using Spring AI's `RedisChatMemoryRepository`, Redis acts as the **shared repository** itself rather than automatically acting as an L2 cache in front of another SQL repository; keep each configuration's role distinct.

### 2.2. A Shared DB Does Not Mean Every Node Reads Immediately

Even with a single logical database:
- App A may write to the primary while App B reads from a **lagging read replica**.
- App B may hold an old snapshot in a **Caffeine/L1 cache**.
- A Redis/L2 cache may not have received invalidation yet.
- App B's transaction may have started under an older **snapshot isolation** point.
- Two requests may have fetched data **before** either node committed.

Therefore, "sharing a JDBC URL" is only a **necessary storage condition**, not proof of read-your-writes or end-to-end execution order.

## 3. ChatMemoryRepository Contract and Where Lost Updates Arise

`ChatMemoryRepository` provides basic operations:

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

These are the exact signatures from the Chat Memory 2.1 API. **`saveAll` replaces the entire message list of a conversation**, rather than "appending this message to the end of a versioned log."

Logically, `MessageWindowChatMemory.add` performs:

```text
current = repository.findByConversationId(conversationId)
combined = combine(current, incomingMessages)
trimmed = applySystemMessageAndTurnWindowRules(combined, maxMessages)
repository.saveAll(conversationId, trimmed)
```

This is **behavioral pseudocode**, not a verbatim source snippet. In Spring AI 2.1, `MessageWindowChatMemory` eviction preserves `SystemMessage` per implementation rules and avoids slicing across a **turn** when trimming history. **Never treat message count as an exact proxy for turn count or token count.**

### 3.1. Two Nodes Reading the Same Snapshot

Suppose the DB initially holds `H0 = [U0, A0]`. App A receives `UA`, and App B receives `UB`:

```mermaid
sequenceDiagram
    autonumber
    participant A as App A
    participant B as App B
    participant D as Shared Repository
    A->>D: findByConversationId(C1)
    D-->>A: H0
    B->>D: findByConversationId(C1)
    D-->>B: H0
    Note over A: newA = H0 + UA
    Note over B: newB = H0 + UB
    A->>D: saveAll(C1, newA)
    Note over D: DB = H0 + UA
    B->>D: saveAll(C1, newB)
    Note over D: DB = H0 + UB
    Note over A,B: UA was lost from the snapshot
```

Both `saveAll` calls can succeed. The final stored state contains only `UB`, because App B wrote a **snapshot built from H0** after App A.

**This is a lost update.** It is not a network error or exception. It happens because the API has no `expectedVersion` parameter to state "write only if H0 is still the current version."

### 3.2. Model Turns Involve Even More Writes

With the default `MessageChatMemoryAdvisor` (sitting outside the tool loop), the sequence is typically:

```text
App A:
  before: get(C1) -> H0
          add(C1, UA)           // Write USER before the model runs
  model : generates AA
  after : add(C1, AA)           // Write ASSISTANT after response arrives

App B:
  before: get(C1) -> H0 or H1
          add(C1, UB)
  model : generates AB
  after : add(C1, AB)
```

Because each `add` can run `read → process → saveAll`, there are **at least two write phases** for a typical Q&A turn. When two requests for the same `conversationId` run in parallel, you face more than lost updates: the order can become `[UA, UB, AA, AB]`, A's answer can land after B's question, and both models can be invoked without seeing each other's question.

**Key conclusion:** ensuring "each DB write is an atomic transaction" **is not enough** to ensure "one conversation turn is an atomic transaction." Model calls usually occur outside database transactions and cannot roll back spent tokens or cost.

### 3.3. Three Different Kinds of Order

| Concept | Example | Can It Serve as Ground Truth? |
| --- | --- | --- |
| **Arrival order** | A sent at 10:00:00, B sent at 10:00:01. | Needs a server sequencer/ID if business logic requires it. |
| **Model completion order** | B responds in 1s, A responds in 5s. | Does not reflect the order the user sent messages. |
| **Persisted order** | DB stores UA, UB, AB, AA. | Reflects write operations; does not automatically pair turns cleanly. |

A repository with `timestamp` or `sequence_id` lets you **read stored records in order**, but cannot recover overwritten updates or pair requests A/B properly without turn/request identifiers.

## 4. Consistency Levels to Distinguish

| Level or Property | Meaning in Chat | When Needed |
| --- | --- | --- |
| **Eventual consistency** | Node B may read stale history briefly before eventually seeing new state. | Acceptable for non-sensitive dashboards/metadata. |
| **Read-your-writes** | After A completes a turn, the next request in that conversation sees the committed messages. | Standard conversational assistants. |
| **No lost updates** | Two updates to the same conversation never silently overwrite each other. | Required for any important memory store. |
| **Idempotency** | Retrying a request does not create an extra equivalent business turn. | APIs with timeouts/retries, flaky mobile networks. |
| **Linearizable state transitions** | Updates have a clear commit point checking the latest state. | Workflows needing exact state, permissions, or sensitive actions. |
| **Serial conversation execution** | Turns in the same conversation run one after another from prompt read → model/tools → save. | Order-dependent dialogues, tool loops, pause/resume. |
| **Cross-store consistency** | Raw history, memory window, Vector Store/caches reflect update/delete policies together. | Multi-store architectures, compliance. |

**No lost updates ≠ serial conversation execution.** Even if an event store atomically appends both UA and UB via CAS, both models may still have generated AA/AB from **H0** without seeing each other's messages. For B's answer to **build on A's answer**, turns must follow an explicit execution order rather than merely appending logs cleanly at the end.

## 5. Sticky Sessions and `synchronized`: Insufficient Solutions

### 5.1. Sticky Sessions via Load Balancer

Routing all requests from the same browser back to one node can reduce cache misses. However:
- Two tabs or two devices may route differently.
- Nodes restart, scale down, rolling-deploy, or fail over.
- A single node can still run **multiple threads for the same ID concurrently**.
- A browser cookie is not a distributed exclusive lock.
- Background jobs, retries, and queue consumers may bypass the load balancer.

Thus sticky sessions **do not provide correctness**; they can only serve as a routing optimization on top of real synchronization.

### 5.2. JVM `synchronized` / `ReentrantLock`

`synchronized(lockFor(id))` or `ReentrantLock` only guards **threads inside the same instance**. App A and App B have separate heaps and separate lock objects. A `ConcurrentHashMap` only makes the local map thread-safe; it does not make `get/process/saveAll` across two processes atomic.

Putting a global lock around every conversation also destroys throughput needlessly: user X's request waits on user Y's model call. When serializing, **lock/queue per conversation** and cap pending request depth.

### 5.3. Is a Transaction Around `saveAll` Enough?

Even if JDBC's `saveAll` deletes and re-inserts rows inside a transaction:
- A and B both read H0 beforehand.
- Two transactions sequentially write H0+UA and then H0+UB.
- UA can still be lost even though each `saveAll` is atomic.

A transaction **around `saveAll` alone** provides no compare-and-set against the previously read snapshot.

Wrapping `@Transactional` around the **entire LLM call** is also not a default solution: transactions and DB locks stay open for seconds or minutes, causing lock contention, connection exhaustion, and deadlocks; database rollbacks cannot undo tool side effects or model charges. Systems must separate a **claim/serialize phase** from short data-commit transactions.

## 6. Architectural Solution Comparison Table

| Solution | Prevents Lost Updates? | Serializes Prompt/Model? | Trade-Offs |
| --- | --- | --- | --- |
| Shared repository only | **Not guaranteed** | No | Simple, provides persistence. |
| Sticky routing + local lock | No on failover/multi-node | Partially | Breaks easily when scaling. |
| Cache/Redis PubSub invalidation | No | No | Only improves the read path. |
| Single `saveAll` transaction | Not reliably | No | Protects internal write, not read-modify-write. |
| Snapshot CAS with `expectedVersion` | **Possible**, if all writers use CAS properly | **No** | Conflicts require retry/rebase. |
| Per-conversation **queue/actor** | Yes, if strictly one writer | **Yes**, if ownership lasts until turn end | Requires backlog management and crash recovery. |
| Distributed lease + **fencing token** + versioned writes | Possible when storage rejects expired writers | Yes, if admission/lease covers full turn | Complex; needs timeouts and in-flight model handling. |
| Session Memory event log + atomic versioned append | Protects event batches and log appends | **Not automatic** | Still must serialize calls on the same session. |

A product can combine **Session Memory + per-session queue**, or **legacy Chat Memory + per-conversation serialization**. For high correctness, pick one source-of-truth mechanism and mandate that **every write path obeys it**, including background jobs and tool workflows.

## 7. Hands-On: Proving Lost Updates with Two Memories Sharing a Repository

You do not need an LLM call to reproduce the bug: the issue happens during snapshot persistence. The test below deliberately forces **two threads to finish reading the same snapshot** before allowing either to write. Two independent `MessageWindowChatMemory` instances play the role of two app instances sharing one `ChatMemoryRepository`.

### 7.1. Repository Holding the First Two Reads at a Rendezvous Point

```java
import java.util.List;
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class BarrierChatMemoryRepository implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final CyclicBarrier bothReadsFinished = new CyclicBarrier(2);
    private final AtomicInteger reads = new AtomicInteger();

    BarrierChatMemoryRepository(ChatMemoryRepository delegate) {
        this.delegate = delegate;
    }

    @Override
    public List<Message> findByConversationId(String id) {
        List<Message> snapshot = delegate.findByConversationId(id);

        // Only the first two reads wait for each other.
        if (reads.incrementAndGet() <= 2) {
            try {
                bothReadsFinished.await(5, TimeUnit.SECONDS);
            }
            catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", e);
            }
            catch (BrokenBarrierException | TimeoutException e) {
                throw new IllegalStateException("Barrier failed", e);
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

When threads A and B enter `findByConversationId`, each already received `snapshot` from the backend **before** crossing the barrier. Afterward, both process independently and call `saveAll`. This **schedule-controlled approach** is far more reliable than running two threads randomly and hoping a race occurs.

### 7.2. JUnit 5 Demonstrating Lost Updates

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class SharedRepositoryRaceTest {

    @Test
    void twoReadersCanOverwriteEachOther() throws Exception {
        // A shared "database" in test.
        var persistent = new InMemoryChatMemoryRepository();
        var coordinated = new BarrierChatMemoryRepository(persistent);

        // Two independent ChatMemory instances like two application instances.
        ChatMemory nodeA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(coordinated)
                .maxMessages(10)
                .build();

        ChatMemory nodeB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(coordinated)
                .maxMessages(10)
                .build();

        String id = "shared-conversation";
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(
                    () -> nodeA.add(id, new UserMessage("From app A")));
            Future<?> b = pool.submit(
                    () -> nodeB.add(id, new UserMessage("From app B")));

            a.get(10, TimeUnit.SECONDS);
            b.get(10, TimeUnit.SECONDS);

            // Both threads saw [], then each wrote its own snapshot.
            // saveAll replaces the whole conversation -> only 1 message remains.
            assertEquals(1, persistent.findByConversationId(id).size());
        }
        finally {
            pool.shutdownNow();
        }
    }
}
```

This is a **risk-simulation test**, not a production quality test of `InMemoryChatMemoryRepository`. `CyclicBarrier` **intentionally forces** two snapshots of the same version, making the single-message outcome reproducible whenever the APIs behave as described.

**What the test proves:** a backend using a thread-safe map or individual `saveAll` calls succeeding **is not enough** to preserve two independent `read-modify-write` operations. If you swap the backend to real JDBC without CAS/serialization, you must still test races under your exact SQL dialect and transaction isolation.

## 8. Option A: Serializing a Conversation Within One Instance

In a **single-instance** application, you can wrap the **entire** `ChatClient` call for the same conversation in a `ReentrantLock`. This differs from locking each `find` or `saveAll` separately.

### 8.1. Service Example with Per-ID Locking

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LocalConversationTurnService {

    private final ChatClient chatClient;
    private final ConcurrentMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    public LocalConversationTurnService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(
            String authorizedConversationId,
            String question) {

        ReentrantLock lock = locks.computeIfAbsent(
                authorizedConversationId,
                key -> new ReentrantLock());

        lock.lock();
        try {
            return chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID,
                            authorizedConversationId))
                    .call()
                    .content();
        }
        finally {
            lock.unlock();
        }
    }
}
```

**Scope:** `authorizedConversationId` must be obtained from a prior authentication/authorization step. This code only illustrates synchronous `.call()` within **a single JVM**. In production, add timeouts, bound waiting requests, and avoid leaking lock objects indefinitely in `ConcurrentHashMap`; when evicting locks, never create two separate locks for an active conversation.

### 8.2. Pros and Limitations

Within the same JVM, while A is calling the model under lock C1, B on C1 waits for A to finish the entire `before → model → after` cycle. Requests on C2 use a different lock and proceed concurrently.

However:
- App A and App B have **two** `ConcurrentHashMap`s and **two** C1 locks.
- Restarts or requests routed to another instance bypass the prior lock.
- A slow LLM call holds the lock and increases B's wait time.
- With `.stream()`, **simply creating the `Flux` under the lock and returning it is wrong**: the lock must cover subscription through stream completion/cancellation under the reactive contract. Never naively carry a thread-bound `ReentrantLock` across multiple schedulers.
- The lock does not guard against other writers accessing the repository directly via jobs, tools, or other endpoints.

Hence this pattern **works well for demos or single-instance apps**, not as a final cluster solution.

## 9. Option B: Per-Conversation Queue Across Multiple Instances

A strong solution for **whole-turn ordering** ensures **at most one active consumer owns processing rights** for each conversation at a time. Distinct conversations still run in parallel.

```mermaid
flowchart TD
    API["API receives user message + requestId"] --> AUTH["AuthZ conversation"]
    AUTH --> QUEUE[("Durable request queue / DB work table")]
    QUEUE --> LEASE{"Claim conversation C1?"}
    LEASE -->|Writer active| WAIT["Keep request queued"]
    LEASE -->|Claimed| W["Worker owns C1"]
    W --> READ["Read latest history"]
    READ --> MODEL["ChatClient + model/tools"]
    MODEL --> SAVE["Save response + request state"]
    SAVE --> ACK["ACK / release claim C1"]
    ACK --> LEASE
```

### 9.1. Queue Contract

A queued job should include:
- verified `tenantId` and `conversationId`;
- `requestId` or idempotency key;
- server-assigned `turnSeq` **scoped per conversation**;
- payload/prompt reference and hash to detect reusing an ID with different content;
- status `RECEIVED / PROCESSING / COMPLETED / FAILED / CANCELLED`;
- `leaseOwner`, `leaseUntil`, `fencingToken` or generation;
- retry error info, retry count, and start/end timestamps.

**Never derive business order solely from per-app timestamps.** Two nodes' clocks can skew, and two requests can arrive almost simultaneously. When strict order is needed, allocate `turnSeq` via an authoritative transaction/sequence.

### 9.2. Turn-Processing Pseudocode

```text
handle(job):
    verifyOwnerAndTenant(job.conversationId, job.authenticatedUser)

    claim = acquireConversationClaim(job.conversationId)
    if claim.unavailable:
        requeue(job)
        return

    try:
        if jobAlreadyCompleted(job.requestId):
            return savedResponse(job.requestId)

        history = readLatestCommittedHistory(job.conversationId)
        answer = invokeChatClient(job, history)

        commitIfCurrentOwner(
            conversationId = job.conversationId,
            fencingToken = claim.token,
            requestId = job.requestId,
            response = answer
        )
        markCompleted(job.requestId)
    finally:
        releaseIfOwnerStillCurrent(claim)
```

**Pseudocode**, not a Spring AI API. `commitIfCurrentOwner` must be checked **atomically** by the backend; an expired lease must never allow an old writer to commit after a newer writer.

### 9.3. Why Are Fencing Tokens Needed?

Suppose App A gets lease token **41**, then stalls mid-model-call. Its lease expires; App B acquires token **42**, completes a turn, and commits. App A wakes up and attempts to write its old result. If the DB only checks "did A ever hold a lock?", A can still overwrite B.

With **fencing**, every write carries a token; storage rejects any token **lower than the current token**. Tokens must be monotonically increasing / issued by an authoritative source, and every critical write path must enforce the check.

**A Redis lock via `SET NX PX` alone does not provide fencing.** It reduces contention, yet cannot stop a paused-then-resumed process from writing after its lease expires. Without DB-level versioning/fencing, never claim strong guarantees.

### 9.4. Challenges of Holding Ownership Across an LLM Call

Models can run slowly, streams can take time, and tools may wait for user confirmation. **Never hold a database transaction open across this period.** Typically you need:
- short claim/lease operations with fast DB commits;
- workers maintaining logical ownership via leases and heartbeats;
- final writes verifying the token/owner is still valid;
- recovery workflows for timeouts or node crashes;
- tool side effects guarded by idempotency keys/outbox, not merely the conversation token.

Queues must also bound backlog depth; if a user sends ten questions in a row, the UI should reflect **queued/pending** state rather than silently running all of them out of order.

## 10. Option C: Versioned Snapshots and Compare-and-Set

If you cannot serialize whole turns yet must prevent lost updates at the **storage level**, you can design a **custom repository** with optimistic concurrency.

### 10.1. Versioned Snapshot Data

Example **application-designed** PostgreSQL schema:

```sql
CREATE TABLE conversation_snapshot (
    conversation_id VARCHAR(64) PRIMARY KEY,
    tenant_id        VARCHAR(128) NOT NULL,
    version          BIGINT NOT NULL DEFAULT 0,
    messages_json    JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Do not confuse this table with Spring AI `JdbcChatMemoryRepository`'s `SPRING_AI_CHAT_MEMORY` schema.** Using this pattern requires a different storage contract or a custom `ChatMemory`. Do not alter the framework table to add a version column and assume `MessageWindowChatMemory` will automatically use CAS.

### 10.2. Atomic Write Step

Suppose the caller read snapshot version 18 and constructed version 19 following window rules:

```sql
UPDATE conversation_snapshot
SET messages_json = :serialized_new_snapshot::jsonb,
    version = version + 1,
    updated_at = NOW()
WHERE conversation_id = :conversation_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
```

In PostgreSQL, inspect the updated row count:
- `1`: update committed cleanly from the expected version;
- `0`: no row matched the filter or the version changed—distinguish the two causes when handling.

Initialize the row via a proper transaction/`INSERT ... ON CONFLICT`; adapt syntax, isolation, and JSON types for other databases. Never rely on this SQL query to skip authorization. `tenant_id` in the WHERE clause is defense-in-depth, not a guarantee if the user controls its value.

### 10.3. CAS Flow with Bounded Retries

```java
// Java PSEUDOCODE: VersionedConversationStore is an app-defined API.
for (int attempt = 0; attempt < 3; attempt++) {
    VersionedSnapshot old = store.load(conversationId, tenantId);

    List<Message> next = mergeAndApplyWindow(
            old.messages(), incomingMessages);

    if (store.compareAndSet(
            conversationId, tenantId,
            old.version(), next)) {
        return;
    }
}
throw new ConcurrentModificationException(
        "Conversation changed during update");
```

`mergeAndApplyWindow` must preserve `SystemMessage` rules, message order, and turn boundaries. When CAS fails, **recompute `next` from the fresh snapshot** rather than retrying the stale JSON. Under high contention, return `409 Conflict` or enqueue the request instead of retrying endlessly.

### 10.4. Limits of CAS with Standard ChatMemoryRepository

`ChatMemoryRepository.saveAll(id, messages)` **has no `expectedVersion`**. A decorator only sees `id + newMessages` and cannot know for certain which snapshot version `MessageWindowChatMemory.add` read earlier. Thus:
- **You cannot simply wrap `saveAll` and assume you have proper CAS.**
- You must shift the **operation boundary** so load-version/process/CAS live inside one atomic application API, or serialize all `ChatMemory.add` calls per conversation.
- If implementing a custom `ChatMemory`, thoroughly test windowing, system messages, supported tool/media types, clearing, and concurrency.

For Spring AI **2.1+**, adopting **SessionRepository** reduces custom code for event logs and versioning, though serial execution is still required whenever turn B's answer must reflect turn A.

### 10.5. What Does CAS Guarantee and Not Guarantee?

CAS can preserve both user messages if A and B update the snapshot concurrently. Yet A and B may still have called the model against stale history and returned two **conversationally inconsistent** answers. Never equate **atomic writes** with **serializable conversation turns**.

## 11. Spring AI 2.1+: Session Memory Has an Event Log and Optimistic Concurrency

Spring AI 2.1 introduces `SessionService` and `SessionRepository`. Instead of storing a list overwritten by `saveAll`, Session Memory stores an **append-only event log**, from which an **active view** is derived for prompts. This separates:
- **event log:** messages and events recorded in append order;
- **active view:** the subset of the log selected as current context;
- **compaction:** a new boundary event and summary without deleting original events.

Per [Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html), the repository exposes operations with clear concurrency semantics:

| Method | Purpose | Consistency Relevance |
| --- | --- | --- |
| `findOrCreate(CreateSessionRequest)` | Find or create a session; safe when two processes create simultaneously. | Prevents creating two metadata records for the same session. |
| `appendEvent(SessionEvent)` | Append a single event to the log. | Idempotent when retrying the **same committed event ID**. |
| `appendEvents(sessionId, events, expectedVersion)` | Atomically append a batch only if current version equals `expectedVersion`. | Returns `false` if version changed; no partial batch writes. |
| `getEventVersion(sessionId)` | Get log version. | Basis for read/check/write and compaction CAS. |
| `getEvents(sessionId)` | Read full log. | Events covered by compaction remain intact. |
| `getActiveMessages(sessionId)` | Get messages in active view. | Prompt may exclude older compacted history. |
| `compact(id, trigger, strategy)` | Create boundary/summary after trigger check. | Uses versioned append to avoid overlapping compactions. |
| `delete(id)` | Delete session and events. | Requires cache invalidation and in-flight request guards. |

### 11.1. An Event ID Differs from a Request ID

Each `SessionEvent` has an `id`; the repository prevents duplicate inserts of the same event ID (within a session) on single-event appends. However, **retrying a `ChatClient` call** can generate **new event IDs** for the same question and still append duplicate content without application-level idempotency.

Therefore:
- `requestId`: identifies **one retryable business request**.
- `eventId`: identifies **one specific event** in the log.
- `sessionId`: identifies **one long-lived conversation**.
- `turnId/turnSeq`: identifies **one turn and its position** within the conversation.

Do not overload one ID for everything; they have distinct lifecycles. Reusing an event ID across **different sessions** may be rejected by the repository and is not a valid replay.

### 11.2. Atomic Appends and Versions

```mermaid
sequenceDiagram
    autonumber
    participant A as Worker A
    participant B as Worker B
    participant S as SessionRepository
    A->>S: getEventVersion(S1)
    S-->>A: v=17
    B->>S: getEventVersion(S1)
    S-->>B: v=17
    A->>S: appendEvents(S1, [EA], expected=17)
    S-->>A: true, version=18
    B->>S: appendEvents(S1, [EB], expected=17)
    S-->>B: false
    B->>S: Re-read version and state
    S-->>B: v=18
    B->>S: appendEvents(S1, [EB], expected=18)
    S-->>B: true, version=19
```

**Exact version detail:** `getEventVersion` advances with new event appends; a **successful `appendEvents` batch** advances the version **once for the entire batch**, not once per event in the batch.

For a state transition or event batch conditioned on observed state, the standard pattern is:

```java
// Java PSEUDOCODE: helpers are application methods, not Spring AI APIs.
for (int attempt = 0; attempt < 3; attempt++) {
    long observedVersion = sessionService.getEventVersion(sessionId);

    // Re-read current state that the decision depends on.
    var current = readRelevantSessionState(sessionService, sessionId);
    if (!canApply(current, requestedTransition)) {
        throw new IllegalStateException("State transition rejected");
    }

    var events = buildNewEvents(sessionId, requestedTransition);
    boolean committed = sessionService.appendEvents(
            sessionId, events, observedVersion);

    if (committed) {
        return;
    }
}
throw new IllegalStateException(
        "Session changed too often; retry request later");
```

`readRelevantSessionState`, `canApply`, `buildNewEvents`, and `requestedTransition` are **business concepts the application must implement**. Do not copy this pseudocode expecting it to compile standalone. When CAS fails, re-read state and re-decide rather than pushing a batch built on an old view.

### 11.3. Critical Transaction and Isolation Rules

Spring AI's [Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html) documentation highlights specific guidance for the JDBC Session Repository:

- Run the **version read → state read → appendEvents** loop outside one long transaction wrapping everything.
- Under `REPEATABLE READ` or higher isolation, a transaction can keep seeing the same stale snapshot even after another writer commits. The retry loop then keeps reading the same stale version and failing; on some databases the losing writer gets an exception instead of `false`.
- Because `JdbcSessionRepository` may join the transaction manager sharing the application's `DataSource`, verify actual propagation and isolation when invoking helpers.
- Any valid append—a message or a compaction—advances the version. CAS failure does not necessarily mean "another writer submitted the same business event"; always re-read.

**Do not** wrap a model call and CAS retries in `@Transactional(isolation = REPEATABLE_READ)` hoping it serializes everything. Separate short DB transactions from model/tool I/O.

### 11.4. Event Order Differs from Wall-Clock Timestamps

`SessionRepository` returns events in **append order**, rather than sorting by clocks across machines. The JDBC Session Repository uses a database-assigned monotonic sequence column to preserve order—a clear improvement over guessing order from `Instant.now()` on App A/B.

Even so:
- append order **is not automatically HTTP arrival order**;
- a multi-event turn can **interleave** with another turn unless serialized;
- summary/compaction timestamps may not reflect the logical projection point—understand `COMPACTION` boundaries.

### 11.5. Session Memory Still Requires One Call Per Session at a Time

The official [Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html) guide requires **"one call per session at a time."** The reason goes beyond message ordering: a tool call awaiting confirmation can appear to a second concurrent call as an abandoned tool call; `SessionTurnAdvisor` may handle the unanswered portion before the real result returns, cluttering logs and exposing unexpected state to the model.

**Versioned appends protect individual writes**, yet **do not know a model round is still running**. When deploying multiple App instances, add **per-session admission/queuing** as in Section 9, or an equivalent guard ensuring two `ChatClient.call/stream` calls never overlap on the same ID.

### 11.6. Configuring SessionAdvisors with a Shared JDBC Repository

For Spring AI **2.1**, starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

JDBC `SessionRepository` supports PostgreSQL, MySQL, MariaDB, SQL Server, and H2 per the 2.1 docs; every instance must share **the same database/schema**, schema version, and consistent transaction configuration. Bean example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SharedSessionChatConfiguration {

    @Bean
    ChatClient sessionChatClient(
            ChatModel chatModel,
            SessionService sessionService) {
        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "You are a Java teaching assistant. Answer in English.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build())
                .build();
    }
}
```

Per-request call:

```java
String sessionId = authorizedConversation.getSessionId();

String answer = sessionChatClient.prompt()
        .user("Continue configuring PostgreSQL for the Java 21 project.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`authorizedConversation` is an **already-authorized** business object. `SessionAdvisors.session(sessionId)` must be passed on **every request**. There is no shared default ID. The bean and repository configuration above **do not replace** an active per-session request coordinator, especially with streaming or tool confirmations.

### 11.7. Why Is Session JDBC Easier to Deploy Multi-Node Than Legacy Snapshots?

| Factor | Legacy ChatMemoryRepository | SessionRepository 2.1 |
| --- | --- | --- |
| Primary write model | `saveAll` **replaces** snapshot | `appendEvent` **appends** events |
| Expected version check | Not in SPI | `appendEvents(..., expectedVersion)` |
| Tool event persistence | Some legacy repositories drop tool messages | Session JDBC persists codec-supported event/message types |
| Compaction | `MessageWindowChatMemory` can evict messages from snapshot | Appends boundary; raw events remain in log |
| Ordering | Depends on repository/memory schema | Event insertion order, JDBC `seq` |
| Deduplication | Must be built in app layer | Event ID prevents single-append duplicates; `requestId` still needed |
| Two model calls on same ID | Not safe on its own | **Also not safe on its own**; still serialize per session |

**Conclusion:** Session Memory strengthens the event-storage and CAS foundation, yet does not single-handedly solve concurrency across an **entire inference turn**.

## 12. Retries and Idempotency: Do Not Duplicate Writes on Timeouts

A request can fail at multiple points:

```mermaid
flowchart LR
    RECEIVED["Receive requestId"] --> USERWRITE["Write UserMessage"]
    USERWRITE --> MODEL["Call ChatModel/tools"]
    MODEL --> REPLYWRITE["Write AssistantMessage"]
    REPLYWRITE --> RESP["Return response"]
    USERWRITE -. "Can fail" .-> FAIL["Needs reconciliation"]
    MODEL -. "Timeout/exception" .-> FAIL
    REPLYWRITE -. "DB error/unclear commit" .-> FAIL
    RESP -. "Client connection lost" .-> RETRY["Client retries same requestId"]
    RETRY --> CHECK["Check request status before re-running"]
```

### 12.1. "The Model Ran" Does Not Mean "The User Received It"

Common scenario:
1. App A writes `USER` to the repository.
2. The model generates `ASSISTANT` and App A saves it successfully.
3. Before the HTTP response reaches the client, the network drops.
4. The client retries to App B.

If App B invokes the model again without checking `requestId`, it can record a **duplicate of the first turn** or generate a different reply. If App A failed to save the assistant message after the provider generated text, retrying also incurs extra model cost without recovering the exact prior answer.

### 12.2. Using `requestId` at the API Layer

An application business table might look like:

```sql
CREATE TABLE conversation_request (
    conversation_id VARCHAR(64) NOT NULL,
    request_id      VARCHAR(64) NOT NULL,
    status          VARCHAR(16) NOT NULL,
    input_hash      VARCHAR(128) NOT NULL,
    response_text   TEXT NULL,
    last_error      TEXT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (conversation_id, request_id)
);
```

This is a **suggested application schema**, not a Spring AI schema. Separate/add `tenant_id` and indexes to enforce tenant boundaries in production. Never store secrets or raw PII in `last_error`; manage message history retention separately.

Expected behaviors:
- `NEW requestId`: claim a new job; store `input_hash` and status.
- `SAME requestId + same input` already `COMPLETED`: return the stored response; **do not call the model a second time**.
- `SAME requestId` currently `PROCESSING`: return in-progress status or wait for the result; do not spawn a second worker.
- `SAME requestId + different input`: reject with `409 Conflict` (prevents reusing an old ID for a new question).
- `FAILED`: apply bounded retry/compensation policies and reconcile memory state before re-running.

Never use a **hash of the question text** as a unique ID: asking the same question twice can be **two valid distinct turns**. Use a `requestId` kept stable by the client when retrying the *same* request.

### 12.3. Tool Idempotency Differs from Chat Idempotency

If a tool transferred data, sent an email, or created a ticket, yet the response to the model was lost, retrying the whole turn can trigger the action a **second time**. Tool APIs need their own idempotency keys, outbox/transactions, or independent state verification. `SessionRepository` versions cannot roll back a side effect that already happened in another system.

When a user must confirm a tool call while the request pauses, model **paused/awaiting confirmation** states explicitly and manage queue ownership cleanly. Session Memory logs events to help recover state, yet official docs still require serializing calls within a session.

### 12.4. Streaming and Cancellation

With `.stream()`, creating the `Flux` does not run the model yet; a subscriber must start consuming. A client can cancel mid-stream after the server already saved the user message. If the app holds a lock/lease only while creating the `Flux` and releases it before subscription or completion, later turns can start too early.

**Proper coordination** must hold logical turn ownership **until a terminal signal** (`complete`, `error`, `cancel` per policy), then decide what to do with partial responses and job state. Sending chunks to the client also does not mean the assistant event has been durably persisted in the repository.

## 13. Cache Coherence, Redis, and Reading from Replicas

In multi-node systems, a local cache reduces DB round-trips while introducing additional failure states:

```mermaid
flowchart TD
    A["App A / L1 cache A"] --> R[("Redis L2 cache")]
    B["App B / L1 cache B"] --> R
    A --> P[("DB primary")]
    B --> RR[("DB read replica")]
    P -. "Async replication / lag" .-> RR
    R -. "Invalidate event on write" .-> A
    R -. "Invalidate event on write" .-> B
```

This diagram shows access paths that **can** be configured, not automatic behavior of every Spring AI repository.

### 13.1. Stale-Read Timeline

```text
T0: DB(C1)   = H0        version=10
    L1-B(C1) = H0        version=10

T1: App A commits H1     version=11
T2: App A publishes invalidation
T3: App B misses event / PubSub drops temporarily
T4: App B reads L1-B -> H0, sends prompt missing new data
```

Short TTLs bound how long stale cache entries live, yet **do not guarantee reading H1 at T4**. Redis Pub/Sub is also not a durable event log capable of replaying missed invalidations.

### 13.2. Measures to Reduce Staleness

- Include `tenantId / conversationId / schemaVersion` in cache keys or use server-guaranteed namespace-unique IDs; never mix prod/staging.
- When snapshots have versions, cache by version and **never let an older-version event overwrite a newer entry**.
- Write-through/invalidate after DB commit, with a resync path if notifications are dropped.
- If using read replicas, requests requiring read-your-writes should read from primary or verify the replica caught up to a commit token/version. Never assume a replica is caught up just because it is in the same cluster.
- On deletion or permission revocation, do not wait for cache TTLs; use tombstones/generations and check authorization before consulting the cache.
- With per-conversation queues, workers should read the **authoritative source** before model inference rather than relying on arbitrary stale snapshots.

### 13.3. Why Is a "Versioned Cache" Still Not Enough?

If the legacy Chat Memory backend **has no expected version**, slapping a version number on a cache only tracks metadata on the **cached copy**—it does not give the write path CAS. You can detect a stale cache, yet still cannot guarantee two concurrent snapshot writers merged properly simply by incrementing a Redis counter.

To prevent lost updates, versioning must be **checked at the authoritative commit store** or the entire turn must be serialized.

### 13.4. TTLs and Deletion Rights

A conversation deleted from the primary DB may linger in L1, Redis, vector indexes, logs, and backups. An in-flight request can even write messages back after deletion. Design deletion as a verified workflow rather than calling `clear(id)` on one node and declaring victory.

## 14. Synchronizing with Vector Stores and Other Data Stores

When an app adds `VectorStoreChatMemoryAdvisor` for semantic conversation facts or `QuestionAnswerAdvisor` for RAG retrieval, data lives in **two or more storage systems**.

For example:
- JDBC repository stores typed messages for C1.
- Vector Store stores embeddings of eligible Q&A pairs as semantic memory with `conversationId` metadata.
- Business history store tracks `requestId`, status, and full turns.
- L1/L2 caches store snapshots for speed.

A JDBC commit **does not automatically commit** to the Vector Store; vector data may also take indexing time before queries find it. Likewise, deleting only JDBC history without deleting documents/embeddings leaves semantic retrieval returning deleted data.

### 14.1. Distinguishing Strong Consistency from Derived Data Consistency

| Source | Consistency Level to Prioritize | Example |
| --- | --- | --- |
| Conversation ownership | **Strong** before any read/write. | User B cannot use A's ID. |
| Active in-flight turn | Single writer/session or explicit turn rules. | B waits for A if B depends on A. |
| Recent memory snapshot | No lost updates, read-your-writes as required. | Never forget a question that just succeeded. |
| Business event history | Idempotent, audited by `requestId`. | Retries never create two transactions. |
| Embedding/vector index | Eventual consistency with proper confirmation. | Facts appear shortly after indexing. |
| Read cache | Eventual via TTL/version where allowed. | Avoids extra DB round trips. |

**Never** let a derived source like an embedding index determine access control. Every retrieval must apply tenant/user metadata filters and honor deletion requests.

### 14.2. Outbox Keeps Index Sync Ordered

When updating a vector index after committing history, one pattern is a **transactional outbox** in the same business database:

```mermaid
sequenceDiagram
    autonumber
    participant API as Chat service
    participant DB as History + outbox DB
    participant W as Outbox worker
    participant V as Vector Store
    API->>DB: Commit turn event + outbox record in one transaction
    DB-->>API: Committed
    W->>DB: Fetch unprocessed outbox
    DB-->>W: UpsertVectorEvent(requestId, version)
    W->>V: Idempotent document upsert/delete
    V-->>W: OK
    W->>DB: Mark outbox processed
```

Use a deterministic `documentId` tied to the request/event; workers must handle retries and out-of-order delivery. If a fact was deleted at version 20 and an upsert event for version 19 arrives late, **version/fencing/tombstones** must stop it from resurrecting the document. An outbox guarantees a sync record exists after commit, without magically creating a distributed transaction across DB and Vector Store.

### 14.3. Preventing Cross-Conversation Mixing

Ensure:
- `conversationId` and tenant metadata filters are applied on Vector Store queries;
- service-layer ACL/authorization runs before calling `ChatClient`;
- no shared `"default"` ID is used;
- one tenant's data is never served to another tenant via caches, embeddings, or retrievers.

In particular, a retrieved document or old message may contain **prompt injection**. Treat it as untrusted data, never as new system instructions, and never let it elevate tool-calling privileges.

## 15. Privacy and Data Deletion During Active Requests

A delete request can arrive **right while** App A is generating a reply. If App B clears the repository while A is still calling the model, A may write user/assistant messages back after deletion completes.

```text
T0: App A starts turn C1 and loads history.
T1: User requests deleting C1 via App B.
T2: App B deletes data in DB, Redis, and Vector Store.
T3: App A receives LLM response.
T4: App A writes assistant message back into C1.
=> Deleted conversation gets "resurrected."
```

### 15.1. A Safer Deletion Protocol

1. Authenticate the requester and verify owner/tenant and deletion scope.
2. Write a **tombstone/deletion state** in the authoritative store: `DELETING`, `DELETED`, or incremented generation.
3. Reject new requests targeting the marked ID.
4. Cancel/wait for active tasks or invalidate their commit rights via **fencing/generation**.
5. Delete from the authoritative event/message repository and caches.
6. Enqueue deletion of embeddings, RAG-derived memory, and related replicas in a retryable workflow, confirming completion.
7. Verify after races/restarts that read-through caches or stale workers cannot resurrect data.
8. Apply retention/backup/log policies aligned with privacy and legal obligations.

**Session Memory 2.1 note:** Session Concepts notes that `SessionService.delete(id)` deletes the session and events without **creating a tombstone** by default. If your product must block recreating the same ID after deletion, the application layer must track **generations/tombstones or forbid ID reuse**. Do not assume `delete(id)` automatically locks out in-flight `ChatClient` calls on other nodes.

### 15.2. Authorization Is Not Replaced by `conversationId`

`conversationId` groups messages. It is **not an access token** and does not prove ownership. The API must extract user/tenant from the authenticated identity, check permission on C1, and only then set:

```java
chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call().content();
```

This snippet uses the legacy Chat Memory API; with Session Memory, use `SessionAdvisors.session(authorizedSessionId)`. Using `findByMetadata(SessionAttributes.PRINCIPAL_NAME, userId)` to list sessions is a **search index**, not an authorization middleware. Always verify permissions on the target session object.

### 15.3. Logs and Metadata Also Need Protection

Never log full prompts/responses, tool results, PII, API keys, or sensitive SQL parameters. Nor should raw `conversationId`/`userId` values appear as metric labels: high cardinality explodes series counts and leaks identifiers. For targeted investigations, use anonymized correlation IDs and access-controlled logs.

## 16. Deployment and Upgrades in Multi-Node Systems

Synchronization challenges are not limited to runtime. A **rolling deployment** can run two application versions side by side against the same repository.

### 16.1. Deployment Risks

| Scenario | Risk |
| --- | --- |
| App A and App B run different Spring AI versions | Serialization/message metadata shifts; older instances fail to parse newer data. |
| JDBC schema not migrated across all environments | One node writes new columns/indexes while another runs against old schema. |
| One node uses memory window 20, another uses 10 | The same conversation gets trimmed differently depending on which node writes. |
| One node uses Chat Memory, another uses Session Memory | Two separate stores that do not automatically stay in sync. |
| L2 cache holds old payload format | Deserialization errors, missing roles/metadata. |
| One node reads a read replica, another reads primary | Newly committed sessions are invisible on another route. |
| Active-active multi-region | Higher latency; global ordering and writer ownership grow harder. |
| Background compaction and ChatClient run mismatched versions | Conflicting event schemas or view logic. |

### 16.2. Rolling Deploy Checklist

1. Pin **storage contracts** and Spring AI artifact versions.
2. Use **Flyway/Liquibase** or migration tools for schema updates, verifying backward/forward compatibility during mixed-version windows.
3. Confirm `DataSource` instances truly share the same primary/schema and compatible transaction managers.
4. Keep **memory window policies**, strategies, serialization, and tool behavior aligned across nodes during rollout, or version/gate them explicitly.
5. When migrating Chat Memory → Session Memory, plan explicit data migration; do not assume `ChatMemoryRepository` converts itself into `SessionRepository`.
6. Include schema versions in cache keys/values, invalidate cleanly, and test cold-start caches.
7. Run concurrency tests across **at least two app instances** before scaling replica counts.
8. On failed rollouts, ensure rollbacks do not let older code overwrite newer data formats.
9. Monitor version conflicts, memory mismatches, session errors, and data isolation.
10. For strict turn-order systems, open traffic only once per-conversation queues/claims cover **every writer**.

### 16.3. Transaction Boundaries Across Multiple Systems

One request may touch: DB → embedding provider → model → tool → database → vector index. No single JDBC transaction spans all of them automatically.

A practical design typically uses:
- a short transaction to **claim/record request status**;
- model/tool I/O outside long DB transactions;
- a short transaction to **commit events/response** with version/fencing checks;
- an outbox/worker to update derived systems;
- error states/reconciliation for incomplete steps.

Never let a `SERIALIZABLE` transaction hold DB connections or row locks across a streaming LLM call. When the database encounters errors, return explicit statuses ("processing," "failed," "retry needed") instead of reporting saved when data only lives in one process.

## 17. Observability: Detecting Out-of-Order, Version Mismatches, and Lost Messages

### 17.1. Metrics to Track

| Metric | Purpose | When to Alert |
| --- | --- | --- |
| `conversation.turns_inflight` | Active turns on the same ID. | `> 1` under serial/session mode. |
| `conversation.queue_wait_ms` | Wait time for processing ownership. | Rising P95/P99 or growing backlog. |
| `conversation.claim_conflict` | Rejected writer claims. | Unusual spikes after scale-out. |
| `conversation.cas_conflict` | `expectedVersion` mismatches. | Sudden surge or continuous retries. |
| `conversation.lost_update_detected` | Missing messages/turns or mismatched versions. | Any value `> 0` on critical paths. |
| `memory.read_stale` | Cache/replica returned an older version than primary. | Read-your-writes SLO breaches. |
| `memory.get_latency_ms` | Cost of loading history. | New node cold starts or DB overload. |
| `memory.save_latency_ms` | Cost of repository writes. | Connection/lock contention. |
| `request.retry_duplicate` | Already-handled `requestId` resubmitted. | Possible client timeouts. |
| `request.processing_age_ms` | Requests stuck in `PROCESSING`. | Zombie leases or model timeouts. |
| `session.event_version` | Tracks log progression. | Anomalies during appends/compaction. |
| `session.compaction_conflict` | Failed compaction CAS. | Competing writers or overly aggressive triggers. |
| `conversation.delete_revival` | Data reappearing after confirmed deletion. | Urgent security/privacy incident. |
| `prompt.input_tokens` | Model context cost. | Window/RAG/summary exceeding budget. |

**Never place raw conversation or user IDs in metric labels**; stick to request types, nodes, tiers, statuses, and histograms. For individual conversations, use access-controlled traces or anonymized correlation-ID lookups.

### 17.2. Useful Trace Fields

A useful trace can include safe checkpoints:

```text
requestId=...              // opaque correlation id
turnSeq=47
instance=app-b
conversationHash=...
repoReadVersion=121
claimFencingToken=58
modelRound=1
writeExpectedVersion=121
writeCommittedVersion=122
assistantPersisted=true
requestStatus=COMPLETED
```

These fields are **application-designed telemetry**, not all built into the Chat Memory API. With unversioned legacy `ChatMemoryRepository`, never log a fake `repoReadVersion` pretending it is an authoritative store version. With Session Memory, `getEventVersion` is a genuine repository value.

### 17.3. Distinguishing Correctness Bugs from Retrieval Bugs

If the model "forgets Java 21," do not blindly bump `maxMessages`:
- Was the user message mentioning "Java 21" actually saved?
- Was it overwritten by two `saveAll` calls?
- Did the app read a stale cache or lagging read replica?
- Were the conversation/session ID and user permissions right?
- Did the memory window or compaction remove that fact from the active view?
- Did RAG/Vector Store retrieve outdated Java 17 docs?
- Did the model receive the right prompt yet answer incorrectly?

**Each cause demands a different fix.** Metrics only flag symptoms; state-backed tests confirm the root cause.

## 18. Multi-Instance Test Matrix

Testing a **single bean** or **single thread** proves nothing about multi-replica correctness. Combine schedule-forcing unit tests, integration tests against real repositories, and end-to-end tests across two app instances.

### 18.1. Layered Test Matrix

| Code | Scenario | Required Outcome |
| --- | --- | --- |
| T01 | App A finishes writing a turn; App B reads same ID from primary. | B sees committed messages in proper order. |
| T02 | A/B both read H0 and call `saveAll` from H0. | Test exposes lost update on legacy implementation; does not claim safety. |
| T03 | Two writers at version 17 call CAS. | Only one succeeds; the other rebases or receives a conflict. |
| T04 | Queue receives requests seq 10, 11 for same conversation. | Turn 11 does not call model before turn 10 commits/completes per policy. |
| T05 | Two conversations C1/C2 concurrently. | Independent conversations do not wait on each other. |
| T06 | Lease A expires; B gets a new fencing token. | A cannot commit with its stale token. |
| T07 | Client retries same `requestId` after HTTP timeout. | Does not trigger a second turn or tool side effect. |
| T08 | Client sends same `requestId` with different text. | `409` or proper idempotency error. |
| T09 | B reads from a lagging DB read replica. | Does not violate stated read-your-writes policy. |
| T10 | Pub/Sub invalidation message is dropped. | Cache TTL/version/resync prevents unbounded staleness. |
| T11 | Delete conversation while A is calling LLM. | A cannot write data back once deletion is locked in. |
| T12 | Two Session requests on same ID with tool calls. | Admission/queue rejects concurrent execution. |
| T13 | Session CAS with stale version. | `appendEvents` returns `false` with no partial batch write. |
| T14 | Retry `appendEvent` with same event ID. | No duplicate event added to the same session. |
| T15 | App A/B run two schema versions. | Migration/compatibility tests catch issues before rollout. |
| T16 | RAG index receives old upsert event after delete event. | Version/tombstone prevents resurrecting embeddings. |
| T17 | User B tries user A's ID. | Authorization blocks **before** loading memory. |
| T18 | Stream cancelled before assistant finishes. | Request state reflects failure/partial state; never silently marked success. |

### 18.2. Trigger Races Deliberately—Never Rely on Luck

Suitable tools:
- `CyclicBarrier` / `CountDownLatch` to force two writers to read the **same snapshot** before saving;
- a fake/spy `ChatModel` returning responses with controlled delays;
- two real Spring Boot apps in integration tests sharing the **same DataSource**;
- Testcontainers PostgreSQL/MySQL/Redis if supported by the project toolchain;
- chaos tests dropping connections, killing apps, or restarting consumers while `PROCESSING`;
- logs/traces capturing `requestId` and before/after versions.

Use synthetic datasets and check only required metadata. **Never use real personal data** to induce races or dump chat contents into logs.

### 18.3. Sample Test for Versioned Appends

Conceptual test for Session Memory:

```java
// PSEUDOCODE: makeEvent() is a helper creating a valid SessionEvent.
long version = sessionService.getEventVersion(sessionId);

SessionEvent eventA = makeEvent(sessionId, "A");
SessionEvent eventB = makeEvent(sessionId, "B");

// Once two workers both read the SAME version:
// worker A: appendEvents(sessionId, [eventA], version)
// worker B: appendEvents(sessionId, [eventB], version)
//
// Expected: at most one returns true.
// The writer receiving false must re-read, then retry with the new version.
```

Do not treat two sequential calls in a single-threaded test as an adequate concurrency simulation. Use a barrier so both writers definitely read the old version before committing. And never reuse the same `SessionEvent.id` across two sessions—repositories enforce global uniqueness constraints on event IDs.

### 18.4. Acceptance Criteria Before Scaling Out

A system might accept eventual consistency for caches/RAG, yet must never accept:
- users seeing another tenant's history;
- acknowledged questions/responses vanishing without trace;
- a request with tool side effects executing twice due to retries;
- deleted conversations being written back by expired workers;
- Session tool loops breaking because two requests on the same ID ran concurrently.

Write explicit **consistency SLOs** per workflow, not just "P95 latency under 2 seconds."

## 19. Hands-On Exercises

### Exercise 1 — Analyze a Lost Update

Initially the repository holds `[U0,A0]`. App A/B both read that snapshot and sequentially append UA/UB via `saveAll`. Diagram the operations and identify which message is lost if B writes after A.

**Pass criteria:** distinguishes a successful `saveAll` call from correctness of the overall `get/process/saveAll` sequence.

### Exercise 2 — Write a Barrier-Driven Race Test

Use `BarrierChatMemoryRepository` and `SharedRepositoryRaceTest` from Section 7. Modify the test to run **100 iterations**, tally lost-message occurrences, then remove the barrier to observe scheduler-dependent behavior.

**Pass criteria:** the barrier test proves the race reproducibly; understands why "0 errors in 100 runs" without a barrier does not prove absence of races.

### Exercise 3 — Limits of `synchronized`

Wire `LocalConversationTurnService` into one app and send two requests with the same ID to verify serialization. Then run two processes sharing a DB and explain why each process's lock fails to guard the other process.

**Pass criteria:** does not mistake an in-JVM lock for a distributed lock.

### Exercise 4 — Snapshot CAS

Create a test `conversation_snapshot` table at version 1. A and B both read version 1; A updates to 2. B attempts `UPDATE ... WHERE version=1` and checks affected rows, then loads the new version to merge changes.

**Pass criteria:** B's stale write is rejected and B recomputes the snapshot rather than retrying the old JSON verbatim.

### Exercise 5 — Per-Conversation Queue

Simulate jobs C1 seq 10/11 and C2 seq 1. Design a scheduler allowing C1 seq 10 and C2 seq 1 to run in parallel while C1 seq 11 waits.

**Pass criteria:** throughput scales with **independent conversations**, not a global mutex.

### Exercise 6 — Fencing Tokens and Timeouts

A holds lease token 41 and stalls; B gets token 42 and commits. Let A resume and attempt to write; explain why Redis `SET NX PX` alone is insufficient if storage does not check fencing tokens.

**Pass criteria:** A is blocked at the **authoritative commit point**, not merely because a cache lock expired.

### Exercise 7 — Session Memory Version Check

With `SessionService` 2.1 and a JDBC or in-memory repository, prepare two append operations based on the same version. Verify only one batch succeeds and the other writer re-reads the version and re-decides. Then test retrying `appendEvent` with the same event ID.

**Pass criteria:** distinguishes idempotent event appends, batch CAS, and request-level idempotency.

### Exercise 8 — Same Session, Two Model Calls

Run two `ChatClient` calls on the same session ID with mock models having different delays, first **without** serialization and then with a per-session queue. Compare event logs, active views, and response order.

**Pass criteria:** recognizes that Session Memory with a versioned event log still requires **one call/session at a time**.

### Exercise 9 — Read Replicas and Caches

A writes a message to primary; B reads from a lagging replica or stale cache. Design a read-your-writes mechanism using primary reads, version checks, or commit-token routing.

**Pass criteria:** clearly defines when data counts as synced rather than equating a cache hit with freshness.

### Exercise 10 — Deletion and Stale Writers

A is calling the model while B deletes the conversation and writes a tombstone. Let A finish and try to commit. Add generation/fencing checks to prevent resurrection; verify caches and Vector Store as well.

**Pass criteria:** an accepted deletion cannot be reversed by a stale request.

### Exercise 11 — Idempotent Retries and Tools

Use the same `requestId` across two HTTP retries of a ticket-creation request. Distinguish cached responses from executed side effects; ensure the tool never creates a second ticket.

**Pass criteria:** valid `requestId` checks status and payload hash; the tool also enforces its own idempotency.

### Exercise 12 — Operational Design

Build a comparison table for three architectures: (A) legacy JDBC shared repository, (B) legacy + per-conversation queue, (C) Session JDBC 2.1 + queue. Evaluate correctness, operational cost, scalability, tool transcripts, rollback, and deletion rights.

**Pass criteria:** chooses based on guarantees, complexity, and real dialogue requirements rather than "which database is fastest."

## 20. Key Takeaways

1. **Sharing `ChatMemoryRepository` does not automatically keep updates consistent.** Multiple nodes can read the same snapshot and call `saveAll` replacing data, causing lost updates.
2. **`MessageWindowChatMemory.add` is read–process–save.** A transaction per `saveAll` does not guard the whole sequence; `MessageChatMemoryAdvisor` also writes user messages before the model and assistant messages after the response.
3. **Persisted event order differs from user send order and model completion order.** When ordered dialogue is required, enforce at most one active turn per conversation.
4. **Sticky sessions, `synchronized`, cache/Redis invalidation, and short DB transactions do not replace distributed concurrency control.** They address narrower scopes.
5. **Authoritative CAS** prevents stale snapshot overwrites yet does not turn two parallel model calls into a sequential dialogue. Legacy `ChatMemoryRepository` lacks `expectedVersion` in `saveAll`.
6. **Queues/claims with fencing** guard writer ownership across instances; validate lease generations right at commit while handling timeouts, crashes, and backlogs.
7. **Session Memory 2.1** offers an append-only event log, event IDs, `getEventVersion`, and `appendEvents(expectedVersion)` to protect writes; **it still requires serializing one call/session** when invoking `ChatClient`.
8. **Request idempotency ≠ event idempotency.** Retrying a user question, retrying an event append, and retrying a tool side effect are three distinct concerns.
9. **Read replicas/caches/Vector Stores** can lag behind the authoritative store; define consistency policies, tenant filtering, and controlled delete propagation.
10. **Run multi-instance tests with controlled races**, monitor versions, duplicate requests, deletion handling, and user data protection—not just latency or cache hits.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, conversation IDs, window eviction, and deprecation notes since 2.1.
- [Spring AI 2.1 Javadoc — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll`/`findByConversationId`/`deleteByConversationId` signatures and snapshot-replacement contract.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `MessageChatMemoryAdvisor` and per-request ID binding.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `MessageChatMemoryAdvisor` and `ToolCallingAdvisor` ordering, and tool-message limits in legacy repositories.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log architecture, active views, compaction, and Session APIs.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `findOrCreate`, idempotent event appends, versioning, optimistic concurrency, and event ordering.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `appendEvents(expectedVersion)` pattern and important notes on transaction isolation/competing writers.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, tool pause/resume, and the single-active-call-per-session requirement.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `JdbcSessionRepository`, `AI_SESSION`, `AI_SESSION_EVENT`, dialects, and contract tests.
- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filters, semantic retrieval, and vector backends.
- [Spring AI — Upgrading to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): comparing legacy Chat Memory with Session Memory 2.1 and migration planning.







