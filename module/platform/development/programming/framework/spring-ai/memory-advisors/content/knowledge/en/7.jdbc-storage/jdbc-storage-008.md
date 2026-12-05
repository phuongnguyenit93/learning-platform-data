# Transactions, Connections, and Contention When Updating the Same Conversation

## 1. The Problem: Persisting Conversations Does Not Automatically Mean Updating Correctly

Suppose a Spring AI application uses `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and `JdbcChatMemoryRepository` to remember conversations. Two HTTP requests arrive almost simultaneously, both targeting `conversationId = "c-101"`:

- Turn A: "I prefer Java examples."
- Turn B: "From now on, answer in Vietnamese."

Both may read the same stale memory state, call the Chat Model independently, and then write back new states. If B's write replaces the list A just saved, the next turn may lose the "Java examples" preference. The database keeps running normally and every SQL statement succeeds, yet **a valid update was lost**.

This topic sits at the intersection of three concerns:

1. **Transactions:** SQL changes must remain consistent if a failure occurs mid-way.
2. **Connections:** the application must configure `DataSource`, connection pools, and timeouts sensibly so connections do not stall or exhaust.
3. **Update contention (concurrency):** concurrent turns sharing a `conversationId` must be coordinated so they neither read stale context nor overwrite each other.

This lesson belongs to the **JDBC Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module aims to manage context using `ChatMemory`, `ChatMemoryRepository`, and Advisors wired into `ChatClient`, bound message windows, integrate a Vector Store when semantic memory is needed, and govern consistency, cost, and privacy.

### Expected outcomes

After this lesson, you will be able to:

- Configure and verify JDBC connectivity for Spring AI Chat Memory.
- Distinguish **atomicity** of a single write from **isolation** across multiple conversation turns.
- Explain *lost updates*, turn ordering, *delete–write races*, and duplicate-write retry scenarios.
- Choose appropriate per-conversation serialization, versioning, or locking strategies.
- Define `@Transactional` boundaries so database connections are never held open across LLM calls.
- Verify correctness through concurrency tests while observing SQL, pool usage, and actual memory state.

## 2. JDBC Flow in Spring AI Chat Memory

In the legacy `ChatMemory` API line, the basic flow is:

```mermaid
flowchart TD
    A["HTTP request: principal + conversationId"] --> B["Backend verifies authorization"]
    B --> C["ChatClient"]
    C --> D["MessageChatMemoryAdvisor"]
    D --> E["MessageWindowChatMemory"]
    E --> F["JdbcChatMemoryRepository"]
    F <--> G[("DataSource / connection pool")]
    G <--> H[("Database: SPRING_AI_CHAT_MEMORY")]
    D --> I["Chat Model (network call)"]
    I --> D
    D --> C
    C --> J["HTTP response"]
```

Different layers carry distinct responsibilities:

| Component | Primary job | What it **does not guarantee on its own** |
| --- | --- | --- |
| `ChatClient` | Builds prompts and invokes the model | Does not authorize `conversationId` on the app's behalf |
| `MessageChatMemoryAdvisor` | Loads and updates conversation context | Does not serialize two HTTP requests sharing a conversation |
| `MessageWindowChatMemory` | Maintains a bounded window of messages | Does not retain full transcripts once messages are evicted |
| `JdbcChatMemoryRepository` | Reads, replaces, or deletes messages in the database | Does not wrap the entire model/tool/HTTP flow in one transaction |
| `DataSource` / HikariCP | Allocates and reuses JDBC connections | Does not prevent business-level lost updates |
| Database | Enforces constraints, SQL transactions, and isolation | Does not know which conversational turn logically goes first |

### 2.1. The crucial contract of `saveAll`

`ChatMemoryRepository` exposes these primary methods:

```java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
```

**`saveAll` means "replace the conversation's entire message list with the new list,"** not "append new messages to the end of the table." `MessageWindowChatMemory` relies on this behavior to maintain its window: messages dropped from the new list also disappear from persisted repository state.

Illustrative example:

```text
Before saveAll("c-101", [M3, M4, M5]):
    DB: [M1, M2, M3, M4]

After successful saveAll:
    DB: [M3, M4, M5]
```

This replace-style write is why the repository needs transactions—and why *lost updates* happen whenever multiple threads construct new lists from the same stale read.

### 2.2. Message ordering and tool-call storage capability

In Spring AI 2.1, `JdbcChatMemoryRepository` reads messages from oldest to newest using `sequence_id`; creation time can be read from metadata via `JdbcChatMemoryRepository.CONVERSATION_TS`. Since 2.0, the schema includes `sequence_id`, so upgrading legacy tables requires a migration.

The JDBC repository in this Chat Memory line **does not fully store tool-call messages**: `AssistantMessage` instances carrying tool calls and `ToolResponseMessage` instances are filtered out on save. Therefore, never treat this JDBC table as a complete transcript or audit log for tool-using agents. If you need every event stored, use a separate history store or see Session Memory later in this lesson.

## 3. Connection Setup: Starter, `DataSource`, and Schema

To use the JDBC repository, add the matching starter. Manage Spring AI versions via the BOM:

```xml
<!-- Add inside <dependencies> of pom.xml;
     assumes the project already imports spring-ai-bom. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>

<!-- PostgreSQL driver; version can be managed by Spring Boot BOM. -->
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Equivalent Gradle Kotlin DSL declaration:

```kotlin
implementation("org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc")
runtimeOnly("org.postgresql:postgresql")
```

Example `application.yml` for PostgreSQL and HikariCP:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 10
      connection-timeout: 30000
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`DB_URL`, `DB_USERNAME`, and `DB_PASSWORD` are supplied from environment variables or a secret store. For example, `DB_URL` looks like `jdbc:postgresql://localhost:5432/chatdb` in development. Never commit real passwords to the repository.

**Value explanations:** `maximum-pool-size: 10` caps active pooled connections at 10 in this example—it is **not** a universal optimum for every system. `connection-timeout: 30000` sets roughly 30 seconds as the maximum wait to borrow a connection from the pool, **not** the LLM response timeout or total transaction timeout. Size the pool based on database capacity and concurrent SQL demand, guided by real metrics.

### 3.1. Who creates connections?

In a Spring Boot application, `DataSource` is typically managed by Spring Boot and HikariCP. `JdbcTemplate`/`JdbcChatMemoryRepository` borrows a connection via `DataSource`, runs SQL, and returns it to the pool immediately afterward; the application should never open a dedicated connection per conversation.

**Never store a `Connection` in an instance field or a `conversationId -> Connection` map.** A conversation can span months, whereas a JDBC connection is a short-lived resource that networks or databases can close and must never be tied to conversation lifecycles.

Distinguish three concepts:

- `conversationId`: identifier of **conversation context**.
- `Connection`: short-lived database resource borrowed from the pool to execute SQL.
- Transaction: group of statements sharing a commit/rollback boundary and isolation guarantees.

One conversation can read/write across many connections over time. Likewise, one connection serves many conversations sequentially, provided it is never used concurrently in violation of its contract.

### 3.2. Schema initialization and migration

`JdbcChatMemoryRepository` defaults to using the `SPRING_AI_CHAT_MEMORY` table. `spring.ai.chat.memory.repository.jdbc.initialize-schema` accepts:

| Value | Meaning | When to use |
| --- | --- | --- |
| `embedded` | Default; initializes schema only for eligible embedded DBs | Demos with H2/HSQLDB |
| `always` | Runs schema initialization on application startup | Test environments where schema changes are permitted |
| `never` | Disables automatic initialization | Production with Flyway/Liquibase or dedicated migrations |

Do not hand-craft an arbitrary table missing `sequence_id` and expect Spring AI 2.1 to run properly. When upgrading from an older schema, apply the version-matched migration before serving traffic. Check the exact documentation for your Spring AI version regarding column ordering and supported dialects; schema errors typically surface as SQL failures on read/write rather than model errors.

### 3.3. Ensuring the right bean is wired

To declare memory transparently using the Spring auto-configured repository:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }
}
```

This example assumes only **one** matching `ChatMemoryRepository` exists. If multiple repositories exist, use `@Qualifier` or explicit configuration to avoid a service deleting/writing to DB A while the Advisor reads DB B. If Spring AI already auto-configures the `ChatMemory` bean you need, avoid creating duplicate beans unnecessarily.

## 4. What Do SQL Transactions Solve?

A database transaction provides properties commonly summarized as ACID:

| Property | Meaning for JDBC memory |
| --- | --- |
| Atomicity | When replacing messages involves multiple SQL statements, prevents half-written state if one step fails |
| Consistency | Committed data satisfies all defined database constraints |
| Isolation | Controls what concurrent transactions observe and how they affect one another |
| Durability | Committed changes survive according to DB and storage guarantees |

In early releases of JDBC Chat Memory, `saveAll` performed delete + re-insert; Spring AI added transaction support around this operation in 2025. Therefore, when working with **Spring AI 2.1**, do not blindly assert that `saveAll` lacks any transaction. Even though replacing rows is protected as one unit, **contention across multiple conversation turns still needs handling**.

### 4.1. Atomicity is different from lost updates

Suppose memory initially contains `[M0]`. Two requests read the same snapshot:

| Time | Request A | Request B | Data after step |
| --- | --- | --- | --- |
| T0 | Reads `[M0]` | | `[M0]` |
| T1 | | Reads `[M0]` | `[M0]` |
| T2 | Builds `[M0, A]` and calls `saveAll` | | `[M0, A]` |
| T3 | | Builds `[M0, B]` and calls `saveAll` | **`[M0, B]`** |

Each `saveAll` commits cleanly and atomically. Yet request B computed its list from **the T1 snapshot**, omitting A. The result is a **lost update**: A disappears from context after T3. A transaction wrapping only `saveAll` cannot know that B computed from stale data.

If both requests also called the model before saving, the problem worsens: both replies A and B were generated from the exact same prior history, meaning **conversational coherence broke during prompt assembly**, before database contention even occurred.

### 4.2. Other contention patterns

| Phenomenon | Explanation | Consequence |
| --- | --- | --- |
| *Lost update* | Two threads read one state and overwrite in turn | Valid messages disappear |
| *Stale read* | Turn B fetches history before A writes its reply | B answers without latest context |
| *Delete–write race* | A deletes conversation while B finishes late and saves messages | A "deleted" conversation resurfaces |
| *Duplicate request* | HTTP retry re-executes turn A | Duplicate messages, wasted tokens, possible double tool calls |
| *Out-of-order completion* | Turn B finishes answering before A | History and conversational meaning fall out of order |
| *Deadlock / lock wait* | Transactions hold conflicting locks or wait on each other | Timeouts/rollbacks; requires bounded retries |

**Never conclude "JDBC has transactions so parallel turns are automatically safe."** Database transactions protect SQL scope; turn ordering across model calls is an application orchestration responsibility.

## 5. `@Transactional` in Spring: Drawing the Right Boundaries

Spring supports declarative transactions via `@Transactional` when a transaction manager exists and calls pass through the Spring proxy.

Example for a purely JDBC operation:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConversationMemoryWriter {
    private final JdbcTemplate jdbcTemplate;
    private final ChatMemory chatMemory;

    public ConversationMemoryWriter(
            JdbcTemplate jdbcTemplate,
            ChatMemory chatMemory) {
        this.jdbcTemplate = jdbcTemplate;
        this.chatMemory = chatMemory;
    }

    @Transactional
    public void appendUserMessageUnderDbLock(
            String verifiedConversationId,
            String content) {

        // Application-designed table; a row must already exist
        // for each conversation before this method runs.
        String state = jdbcTemplate.queryForObject(
            """
            SELECT state FROM conversation_guard
            WHERE conversation_id = ? FOR UPDATE
            """,
            String.class,
            verifiedConversationId
        );

        if (!"ACTIVE".equals(state)) {
            throw new IllegalStateException("Conversation is not active");
        }

        // Read - update - write within transaction/row lock scope.
        chatMemory.add(
            verifiedConversationId,
            List.of(new UserMessage(content))
        );
    }
}
```

This example illustrates **how a lock protects a short JDBC read–write section**. `conversation_guard` is an application-created table not built into Spring AI; the example assumes authorization was already checked, the guard row exists, and `JdbcTemplate`/`ChatMemory` share **the same DataSource and transaction manager**.

`SELECT ... FOR UPDATE` holds a lock on the conversation's guard row **until the transaction commits**. If every writer for that conversation obeys the same protocol, two read–write sequences will not interleave that way. Important caveats:

- For a conversation lacking a `conversation_guard` row, `SELECT ... FOR UPDATE` **cannot lock a nonexistent row**; create the guard row first using a unique constraint and handle creation races.
- Holding a lock is only safe if **all** code paths mutating the conversation follow the same locking protocol. A default `MessageChatMemoryAdvisor` writing directly from another endpoint would bypass this service.
- Locking syntax and behavior vary by dialect/DBMS; the snippet fits PostgreSQL style and must be adapted for other databases.
- `@Transactional` must be invoked through a Spring proxy from another bean. Self-invocation within the same object bypasses the proxy-mode transaction interceptor.
- If this method runs inside an outer transaction, its propagation and isolation depend on configuration. Do not assume it commits independently after each SQL statement.

### 5.1. Never hold a transaction open across a model call

**Anti-pattern:**

```java
@Transactional // Do not wrap a potentially slow LLM call.
public String ask(String conversationId, String question) {
    conversationRepository.markInProgress(conversationId);

    String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content(); // May take several seconds or tens of seconds.

    conversationRepository.markCompleted(conversationId);
    return answer;
}
```

This pattern keeps an open transaction, database locks, and associated resources held while the model runs over the network; once a JDBC operation runs, the connection stays pinned to the transaction. Under concurrent traffic, the pool drains and other requests stall waiting for `connection-timeout`.

Instead, structure work as **short database steps** with model invocation outside any DB transaction:

```text
1. Short transaction:
   - verify conversation belongs to principal;
   - register requestId and PROCESSING status;
   - enforce single active turn per conversation;
   COMMIT.

2. Outside transaction:
   - load authorized context;
   - call Chat Model/Advisor;
   - record intermediate outputs per application contract.

3. Short transaction:
   - verify requestId/write permission still valid;
   - mark COMPLETED and store result;
   COMMIT.
```

With `ChatClient` wired to `MessageChatMemoryAdvisor`, the Advisor handles reading/writing memory during the model turn lifecycle. Therefore, step 2 **still needs per-conversation turn serialization** (section 6) to avoid lost updates. Short transactions solve atomicity of database steps, not turn orchestration.

### 5.2. When is `TransactionTemplate` useful?

`TransactionTemplate` fits cleanly when scoping a short transactional JDBC block inside a workflow containing other I/O steps:

```java
import org.springframework.transaction.support.TransactionTemplate;

// transactionTemplate configured by Spring from the transaction manager.
transactionTemplate.executeWithoutResult(status -> {
    // Perform only short JDBC operations, such as:
    // 1) verify/claim requestId processing ownership in DB;
    // 2) write PROCESSING status;
    // Do not call chatClient.call() inside this callback.
});

// Call the model after the callback completes/commits.
```

When multiple transaction managers exist, pick the one matching the repository's `DataSource`; a transaction on database A does not cover writes to database B or a remote Vector Store.

## 6. Concurrency Strategies for the Same `conversationId`

No single strategy fits every system. Choice depends on whether the app runs one or many instances, whether parallel turns in one conversation are allowed, and whether strict Q&A ordering is required.

### 6.1. Baseline recommendation: one active turn per conversation

For sequential conversational assistants, users normally expect turn B **to see turn A's answer**. Thus, the cleanest design allows only **one active turn at a time** per conversation:

```mermaid
sequenceDiagram
    participant A as Request A
    participant Q as Per-conversation coordinator
    participant M as ChatClient + Memory Advisor
    participant B as Request B
    A->>Q: start(c-101, request-A)
    Q->>M: Read memory, call model, write result A
    B->>Q: start(c-101, request-B)
    Q-->>B: Queue / 409 per policy
    M-->>Q: Complete A
    Q->>M: Read updated memory, call model, write result B
    M-->>B: Complete B
```

Two common UX options: **queue** the new turn until the current one finishes, or **return `409 Conflict`** so the client retries later. Some products also let users cancel an in-flight turn before sending a new one, provided tool/memory side effects of the canceled turn are handled cleanly.

With a **single JVM**, an in-process per-conversation queue or lock may suffice for demos. In-memory `synchronized` or `ReentrantLock` **does not coordinate across multiple instances/pods**. Distributed apps require shared coordination—such as a queue partitioned by conversation, a database turn-state record, or a distributed lease with timeouts and fencing tokens.

**Never hold a database row lock across the entire LLM wait** to simulate a queue: that spikes lock waits, pins connections, and creates bottlenecks under scale.

### 6.2. Database turn-state pattern

An **application-owned table** can coordinate turn ownership:

```sql
-- Illustrative PostgreSQL; not a Spring AI schema.
CREATE TABLE conversation_turn_state (
    conversation_id VARCHAR(128) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    state VARCHAR(24) NOT NULL,
    active_request_id VARCHAR(128),
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT valid_turn_state
        CHECK (state IN ('IDLE', 'PROCESSING', 'DELETING'))
);

-- Only one request wins the transition from IDLE to PROCESSING.
UPDATE conversation_turn_state
SET state = 'PROCESSING',
    active_request_id = :requestId,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE conversation_id = :conversationId
  AND tenant_id = :tenantId
  AND state = 'IDLE'
  AND version = :expectedVersion;
```

If the `UPDATE` modifies **1 row**, that request won processing ownership for the checked version. If it modifies **0 rows**, someone else is processing, the state changed, or the version went stale. The application must re-read state and queue, reject, or perform bounded retries—never proceed to call the model as if it acquired ownership.

Once the turn finishes, a short transaction transitions state back to `IDLE` **only if `active_request_id` matches** the active request. Also persist results keyed by `requestId` so retries return the completed output. If a worker crashes mid-flight, implement stale-lease recovery and *fencing* against zombie writers. The `version` column and CAS update shown here are **application design**, not built-in features of `JdbcChatMemoryRepository`.

### 6.3. Optimistic concurrency control

For application-managed state, another strategy is:

1. Read the record and `version = 7`.
2. Compute the update.
3. Run `UPDATE ... WHERE version = 7`, incrementing `version` to 8.
4. If 0 rows changed, someone else modified it; re-read and recompute, or reject the turn.

Version checks prevent lost updates on data **protected by that same CAS check**. However, if the model already generated an answer from an older prompt, retrying SQL alone will not make that answer consistent with newer history. For sequential chat, queuing before calling the model is usually simpler. Never blindly re-run tools with side effects just to recover from a CAS failure.

### 6.4. Pessimistic locking

`SELECT ... FOR UPDATE` locks a row representing the conversation inside a DB transaction. This works well for **short read–modify–write blocks**. It requires:

- A pre-existing guard row protected by a unique constraint.
- Every code path mutating that data obeying the same locking convention.
- Clear timeouts and deadlock handling when the database aborts a transaction.
- Never holding the lock across LLM calls or slow network I/O.

Across multiple instances, row locks work across pods **if all instances hit the same DB** and follow the protocol; yet they still only guard the transaction window, not the conversational flow outside the transaction.

### 6.5. Isolation levels are no silver bullet

`READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` behave differently across databases. Higher isolation can increase lock contention or force serialization-failure retries; it does not magically make request B **wait for turn A to generate an LLM reply** when both call the LLM outside DB transactions.

Do not flip the entire database to `SERIALIZABLE` and assume every race is solved. First define exact invariants: "at most one active turn per conversation," "each `requestId` records its output once," or "disallow writes to deleted sessions." Pick locking/CAS/queuing accordingly and test those exact invariants.

## 7. Connection Pools, Timeouts, and Performance

An operational failure frequently mistaken for a Memory Advisor bug: requests hang loading memory not because the model is slow, but because they cannot acquire a JDBC connection.

### 7.1. Timeouts to distinguish

| Timeout | Which step does it guard? | Example |
| --- | --- | --- |
| Pool acquisition timeout | Waiting for a connection from HikariCP | `spring.datasource.hikari.connection-timeout` |
| Database statement/query timeout | Waiting for SQL execution to complete | JDBC/driver setting or `JdbcTemplate`/other config |
| Transaction timeout | Bounding one transaction's duration | `@Transactional(timeout = ...)` or transaction manager |
| LLM HTTP timeout | Waiting for model provider response | Client/model provider configuration |
| End-to-end request timeout | Entire HTTP request/gateway lifecycle | Server, gateway, caller |

These timeouts are **separate bounds**. For instance, `connection-timeout: 30000` says nothing about whether the model responds within 30 seconds.

### 7.2. Why not hold connections while waiting on the model?

Suppose a pool has 10 connections and 30 requests call the model for 15 seconds each. If every request holds a DB transaction/connection for all 15 seconds, only about 10 requests can proceed concurrently; the remaining 20 stall waiting for a connection even though the DB only needs a few milliseconds to read/write messages.

With short transactions, connections return to the pool between SQL steps; required pool size then depends on SQL concurrency rather than the count of requests waiting on LLMs.

Diagram:

```text
DO NOT:
  acquire DB connection
  BEGIN
  read memory
  wait for LLM over network ................ (holding transaction/connection)
  write result
  COMMIT

DO:
  BEGIN -> write state/verify auth -> COMMIT  (release connection)
  call LLM and run required Advisor
  BEGIN -> write state/result -> COMMIT        (release connection)
```

`JdbcChatMemoryRepository` borrows connections around its own read/save operations; the key rule is **never wrap an entire `ChatClient.call()` inside an application transaction** without clear justification and resource controls.

### 7.3. Signals to monitor

- HikariCP active, idle, pending-thread, and total connection counts.
- Connection acquisition wait times, timeout counts, and connection errors.
- Latency and failure rates of `findByConversationId`/`saveAll`.
- Retry counts from conflicts, deadlocks, or optimistic lock failures.
- Queued turn depth per conversation and age of requests stuck in `PROCESSING`.
- LLM latency, total prompt tokens, and loaded message counts.

Never log full SQL parameters or chat content in production, since messages may contain personal data. Metrics should include useful labels while avoiding unbounded `conversationId` tags that explode cardinality or leak information.

## 8. Connection Failures and Handling Partial Success

Model calls are network I/O and JDBC persistence is database I/O. **No natural ACID transaction spans both**, even if both sit inside one Java method.

Example failure points:

| Failure point | What may have happened | How to handle |
| --- | --- | --- |
| Failed to acquire JDBC connection before building prompt | Memory failed to load | Return a clear error, do bounded retry, or apply an approved degraded mode |
| Memory read succeeds, model times out | Answer incomplete; provider may still finish processing | Persist request state; never assume zero side effects occurred |
| Model replies, memory write fails | User gets reply, yet next turn lacks context | Mark out-of-sync; reconcile/retry write idempotently |
| Memory write succeeds, separate transcript write fails | Prompt memory is ahead of UI history | Retry/reconcile archive; avoid re-calling the model just to store output |
| Deadlock/serialization failure | DB rolled back a transaction | Retry with backoff if operation is safe and avoids repeating tool side effects |
| Stale request writes after deletion | Delete and write raced each other | Block stale turns via state/tombstone; reconcile in-flight requests |

Some connection glitches are transient; short, idempotent **SQL operations** can be retried. However, never retry an entire `ChatClient` call just because a post-call DB write failed: re-calling the model burns extra tokens, may produce a different answer, and risks repeating business actions. When end-to-end retries are needed, track turn state and enforce **idempotency keys** across tool side effects.

### 8.1. Choosing "fail closed" vs. "fail soft" when memory DB is unavailable

For workflows where history is mandatory to verify permissions or execute actions, the application should **refuse the action when state cannot be verified**. For general informational queries, a product may allow continuing without memory, provided policy permits it and the user is informed that memory is unavailable.

Never silently fall back to another conversation's cached history or a shared default ID as a workaround during a JDBC outage. Authorization rules and authoritative business data must live in authoritative systems, never in guessed model text.

## 9. JDBC Memory, Privacy, and Prompt Limits

A working database connection does not prove data security. `conversationId` usually partitions memory; the application must verify user/tenant permissions before passing the ID into an Advisor and before reading or deleting from the repository.

Requirements to consider alongside transactions and concurrency:

1. **Data isolation:** authenticated principal → verify ownership → matching conversation ID. Never trust a client-supplied ID as proof of read permission.
2. **Retention and deletion:** `ChatMemoryRepository.deleteByConversationId(id)` only removes data inside that repository. Transcripts, summaries, Vector Stores, caches, and backups must be handled per store and policy.
3. **Do not treat memory as an audit log:** `MessageWindowChatMemory` evicts older messages; JDBC Chat Memory does not preserve full tool messages. Use a separate business event store for traceability.
4. **Prevent writes after deletion:** coordinate `PROCESSING/DELETING` turn states so deleted memory cannot be resurrected after a user requests deletion.
5. **DB security:** least-privilege SQL grants, TLS where appropriate, secrets kept out of source code, and logs scrubbed of sensitive payloads.
6. **Cost:** keep message windows reasonable, pairing summaries/Vector Stores as needed; `maxMessages` caps **message count**, not token count.
7. **Instructions vs. data:** prior utterances or retrieved snippets must never be elevated into system instructions or tool permissions. Enforce authorization in the backend.

### 9.1. Syncing with a Vector Store

If the architecture uses `VectorStoreChatMemoryAdvisor` or a separate embedding step, JDBC writes/deletes and Vector Store writes/deletes do not share one JDBC transaction. Prepare retry/reconciliation flows, map document IDs to conversations, and filter by tenant before retrieval.

Never wrap a network embedding/Vector Store call inside a JDBC transaction expecting both to roll back together. When durable sync is required, use a transactional outbox table in the database for sync events and an idempotent worker updating the Vector Store.

## 10. Transitioning Toward Session Memory in Spring AI 2.1

**Version note:** Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, and their repositories/auto-configurations are marked **deprecated**, scheduled for removal in Spring AI 3.0. They remain useful for maintaining or learning legacy architectures. For new applications on 2.1, evaluate **Session Memory**.

Session Memory changes the persistence model:

- `SessionRepository` persists an **append-only event log**, rather than overwriting the entire message list on every save.
- `JdbcSessionRepository` uses the `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` tables.
- Event ordering is guaranteed by `seq`; compaction appends boundary events to reshape the *active view* without deleting older events.
- `AI_SESSION.event_version` supports optimistic concurrency when appending events/compactions. `appendEvents` checks the expected version to prevent duplicate boundaries or writes based on a stale view.
- **That still does not serialize two concurrent Chat Model turns on the same session.** Applications should still enforce one active turn per session if subsequent turns must see prior results.

Starter for Session Memory JDBC:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Example `ChatClient` integrated with Session Advisors:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;

@Bean
ChatClient sessionChatClient(ChatModel chatModel, SessionService sessionService) {
    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}

// After backend authenticates session ID:
String answer = chatClient.prompt()
    .user("Explain transactions with an example.")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .call()
    .content();
```

This example uses Spring AI 2.1's Session API; configure matching `DataSource`/starters and place these beans inside a suitable `@Configuration` or service class. Session Advisors require a **session ID per turn**, with no global default ID. To purge sessions and recorded events, call `SessionService.delete(sessionId)` and handle any derived data stores as well.

**Choose technology per problem:** for existing systems, retain `JdbcChatMemoryRepository` and add concurrency coordination. For new systems, Session Memory simplifies event logs, tool flows, and compaction, while still requiring authorization, model/tool idempotency, connection management, and turn-state governance.

## 11. Testing JDBC Consistency and Failure Modes

Do not stop at "send two messages, restart, and see memory still exists." Tests must induce real contention and inspect **database state** after turns finish.

| Scenario | How to reproduce | Expected outcome |
| --- | --- | --- |
| Two writers performing replace writes | Two threads read the same history version and both call `saveAll` | Reproduces lost update without coordination; resolved once locking/CAS/queuing is added |
| Two turns on the same conversation | Use `CountDownLatch` so both turns start together | App queues, rejects, or preserves single-active-turn invariant |
| Two independent conversations | A uses `c-101`, B uses `c-102` | No unintended cross-conversation locking; data stays isolated |
| Replace write fails mid-SQL | Inject failure before final insert step | Transaction rolls back; no half-deleted list remains |
| Pool sizing check | Many requests hitting slow model calls | Connections return between steps; no connection leaks |
| PostgreSQL restart | During memory writes or right after commit | Recovers per DB durability contract; RAM is never treated as source of truth |
| Connection timeout | Small pool size under controlled load | Timeouts surface cleanly with clear error responses |
| Retry with same request ID | Resend request after completion | No duplicate replies or repeated tool side effects |
| Delete–write race | Delete while a turn is waiting on the LLM | Conversation marked `DELETING/DELETED` is never resurrected |
| Schema upgrade | Run app against schema missing `sequence_id` in test | Fails clearly or migrates before taking traffic |
| Access authorization | User B submits user A's ID | Rejected before reading memory |

### 11.1. Example testing lost updates with the repository

Below is **code demonstrating the risk**, not a test meant to run against production. The steps simulate two threads that both read the same stale snapshot:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

void demonstrateLostUpdate(ChatMemoryRepository repository) {
    String id = "race-demo";
    repository.saveAll(id, List.of(new UserMessage("M0")));

    // Both requests read before either writes.
    List<Message> snapshotA = repository.findByConversationId(id);
    List<Message> snapshotB = repository.findByConversationId(id);

    List<Message> nextA = new ArrayList<>(snapshotA);
    nextA.add(new UserMessage("A"));

    List<Message> nextB = new ArrayList<>(snapshotB);
    nextB.add(new UserMessage("B"));

    repository.saveAll(id, nextA);
    repository.saveAll(id, nextB);

    // Later save uses the stale snapshot, dropping message A.
    // Each saveAll transaction can still succeed completely.
}
```

This is a deterministic execution schedule demonstrating what happens when two requests run concurrently, without relying on the OS scheduler to hit a random race. In real integration tests, use barriers/latches to coordinate read–write timing and verify behavior across both single and multiple instances.

For writes flowing through `ChatMemory.add(...)`, also test the real `MessageWindowChatMemory`/Advisor path; never assume direct repository tests cover every detail of `ChatClient` execution.

### 11.2. Inspecting messages in the database

When manually inspecting a matching JDBC schema, e.g., PostgreSQL:

```sql
-- For test environments only, using synthetic data.
SELECT conversation_id, sequence_id, type, "timestamp"
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'race-demo'
ORDER BY sequence_id;
```

Never enable SQL logging containing real user content in production. `sequence_id` defines ordering within the current state; do not assume it represents an immutable, gapless counter across **all historical turns** after repeated `saveAll` calls.

## 12. Hands-on Exercises and Self-Assessment

### Exercise A — Configure the connection pool

Build a Spring Boot app with `spring-ai-starter-model-chat-memory-repository-jdbc`, PostgreSQL, and `MessageWindowChatMemory` capped at 12 messages. Configure HikariCP and the version-matched schema migration. Send multiple turns, restart the app, and verify memory remains within the window.

Then reduce the pool size in a **test** environment and generate concurrent requests. Measure active/pending connections and distinguish pool acquisition timeouts from model timeouts. Explain why wrapping `ChatClient.call()` in a transaction can exhaust the pool.

### Exercise B — Reproduce and fix a lost update

1. Write a test simulating two threads reading the same history and calling `saveAll` sequentially.
2. Observe the first writer's message disappearing.
3. Implement per-`conversationId` coordination: either a single-turn queue or short transactions with a guard row protecting the read–modify–write steps.
4. Re-run under concurrent load and verify message counts and order.
5. Test with two different conversation IDs to confirm you are not locking the entire application.

### Exercise C — Partial failure and retry

Design `PROCESSING/COMPLETED/FAILED` turn states tied to a stable `requestId`. Simulate the model replying while memory persistence fails. Describe how to save the generated output, retry writes idempotently, and avoid re-invoking a payment/order tool with side effects.

### Exercise D — Compare Session Memory

Test the same scenario using `spring-ai-starter-model-session-jdbc` and Session Advisors. Inspect `AI_SESSION_EVENT`, `AI_SESSION.event_version`, and how compaction alters the active view. Answer: what events does optimistic concurrency in the repository protect, and what else is still needed so two Chat Model turns on the same session do not run out of order?

### Quick Questions

**1. Is `saveAll(id, list)` an append or a replace?** Replaces the entire message list for that ID.

**2. If replace writes use a transaction, are two concurrent requests guaranteed free of lost updates?** No. Both requests can still compute from the same stale snapshot.

**3. Is `@Transactional` around an LLM call good for the connection pool?** Usually harmful if it holds transactions, connections, and locks during slow network I/O.

**4. Can `SELECT ... FOR UPDATE` lock a conversation that has no representative row yet?** No; you must create and enforce the guard row with appropriate constraints first.

**5. Is an in-JVM `ReentrantLock` sufficient for two pods?** No; shared coordination across instances is required.

**6. Does `maxMessages(12)` guarantee prompts stay under 12,000 tokens?** No. It counts messages, and each message can vary wildly in length.

**7. Can Session Memory 2.1 store an append-only event log instead of overwriting lists?** Yes; however, active turns still require coordination according to application semantics.

## 13. References

- [Spring AI 2.1 — Chat Memory, JDBC Repository, and Schema](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory and Session Advisors](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI — Session JDBC Repository and Optimistic Concurrency](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html)
- [Spring AI — Session Concepts, Event Version, and Compaction](https://docs.spring.io/spring-ai/reference/api/session/concepts.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring AI — Discussion and transaction fix for JDBC `saveAll`](https://github.com/spring-projects/spring-ai/issues/3153)
- [HikariCP — Connection Pool Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)

> **Key takeaway:** JDBC makes `ChatMemoryRepository` durable, and transactions protect **a group of SQL operations**. Contention across turns sharing a `conversationId` must be resolved at the **conversation orchestration layer**—typically via one active turn per conversation, paired with idempotency and short transactions. Keep connection pools healthy, bound prompts intentionally, and enforce privacy at every layer.
