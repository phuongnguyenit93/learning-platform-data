# Choosing a Storage Backend by Durability, Scale, and Message Type in Spring AI

## 1. Choosing a Storage Backend Is a Decision About Assistant Behavior

Imagine a study-advising application built with Spring AI. When a learner asks:

> "Which conversation storage option did I pick yesterday? Please continue guiding me."

To answer accurately, the system must locate the history of **the exact conversation**, select the right messages, and add them to the prompt before calling the model. If the store does not survive restarts, is not shared across instances, or fails to preserve required message types intact, the "memory-enabled assistant" experience becomes unreliable.

This lesson belongs to the **Persistence** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module's scope covers managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing storing/retrieving messages, bounding context windows, combining semantic retrieval from a Vector Store, while controlling privacy, cost, and consistency.

The problem here is not simply "pick the fastest database", but **choosing a storage model aligned with the guarantees the application makes about conversational memory**. The three decision axes are:

1. **Durability:** must memory survive restarts, machine failures, failovers, and for how long?
2. **Scale and operations:** how many users, concurrent conversations, instances, and read/write operations?
3. **Message fidelity:** store only user/assistant text, or also reproduce system messages, tools, metadata, media, and business events?

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish the responsibilities of `ChatMemory`, `ChatMemoryRepository`, `ChatClient`, and Memory Advisors.
- Explain why choosing a persistent repository **does not mean** storing the entire conversation forever.
- Compare in-memory, relational (such as JDBC), document/key–value stores, and dedicated transcript archives by use case.
- Evaluate message fidelity across write–readback round-trips, especially with tools and multimodal data.
- Configure `ChatClient` with a `ChatMemoryRepository` and per-request conversation identifiers.
- Design tests for restarts, multi-instance runs, write failures, concurrency, authorization, and data deletion.

## 2. Identifying Exactly What "Storage" Means in Spring AI

In a memory-enabled chat system, components play distinct roles:

| Component | Role | Do Not Confuse With |
| --- | --- | --- |
| `ChatClient` | Builds requests and executes the Advisor/model chain | The history storage database itself |
| Memory Advisor (e.g., `MessageChatMemoryAdvisor`) | Fetches history via `ChatMemory`, injects context, and updates messages for subsequent turns | Physical storage |
| `ChatMemory` | Interface managing messages by `conversationId`, applying policies like a message window | An infinite audit transcript |
| `ChatMemoryRepository` | Interface reading/writing message state to the storage layer | A Vector Store for semantic search |
| `MessageWindowChatMemory` | Implementation maintaining only a window of messages | A token-truncation mechanism run right before calling the model |
| Vector Store | Stores vectors/metadata and retrieves semantically relevant snippets | Complete, ordered conversation history |
| Transcript archive (application-designed) | Stores interaction records when lookup/compliance is required | Something automatically included just by using `ChatMemoryRepository` |

A baseline architecture:

```mermaid
flowchart TD
    U[User] --> API[API authenticating and verifying conversationId]
    API --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[ChatMemory: window policy]
    M <--> R[(ChatMemoryRepository)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> API
    API --> U
```

`ChatMemoryRepository` determines **whether data remains available after the application or instance changes**, while `ChatMemory` also determines **which data remains retained**. Both decisions must be evaluated together.

## 3. First Axis: How Much Data Durability Is Needed?

### 3.1. Three Questions About Durability

Before picking a technology, answer:

- **Java process loss:** is it acceptable to lose history when the application restarts or redeploys?
- **Single instance/node loss:** does a request routed to another instance by the load balancer need to see previous history?
- **Infrastructure failure or admin error:** are backups, point-in-time recovery, regional replication, and disaster-recovery procedures required?

These are distinct requirement tiers. A disk-backed database can survive an application restart yet **does not automatically guarantee** recovery from disk failure, region loss, or accidental deletion.

### 3.2. Distinguishing Three Durability Tiers

| Requirement Level | Mental Model | Design Suggestion |
| --- | --- | --- |
| Needed only within a single run | Demo chatbot, lab exercise, local prototype | In-memory repository |
| Across restarts and deployments | User returns the next day to continue | Persistent repository (e.g., relational database) |
| Available across multiple instances and failures | Multi-replica service with explicit RTO/RPO targets | Shared repository, DB with HA/backup/restore, failover testing |
| Auditable historical lookup required | Customer support, dispute resolution | Separate transcript/audit store; append policy, authorization, time-bound retention/deletion |

**Repository durability does not extend the `ChatMemory` window indefinitely.** For example, if you pair `MessageWindowChatMemory.maxMessages(12)` with JDBC: the JDBC store survives restarts, yet messages outside the window may be dropped from stored state by the memory policy. If full transcripts are required, design full storage separately.

### 3.3. Pay Attention to End-to-End Durability

A chat turn has multiple steps: read history → call model → write new turn → return response. Even with a persistent repository, failures can happen **after the model replies yet before messages are written**, or the response may reach the client while the commit fails.

Thus practical application durability also depends on **the commit point**, error handling, retries, and idempotency mechanisms. `ChatMemoryRepository` does not turn a remote model call and a database transaction into one atomic transaction.

## 4. Second Axis: Read/Write Scale and Operations

Estimate these parameters before choosing:

| Parameter | Measurement Question | Design Impact |
| --- | --- | --- |
| Concurrent conversations | How many conversations are active simultaneously? | Partition access by ID, connection pooling, caching |
| Requests/second | How many chat turns pass through the Advisor per second? | Read/write throughput, I/O cost, and database limits |
| Messages per conversation | How long does one conversation grow? | Record size, window bounds, pagination |
| Message size | Short text, large JSON, or heavy media? | Serialization, blob/object storage, row/record size limits |
| Instance count | Single JVM or multiple replicas? | Needs a shared repository; avoid per-instance isolated memory |
| Acceptable latency | How long can loading history take? | Indexing on `conversationId`, paging, read optimizations |
| TTL/retention | How long must data be kept/deleted? | Expiration, cleanup jobs, backups, and copy deletion |
| Geographic regions | Where do users need low latency? | Placement, replication, data residency, and consistency |

Example: an application runs 4 replicas, each with its own `InMemoryChatMemoryRepository`. The first request hits replica A, the next hits B. Even with the same `conversationId`, B lacks the data A held. Sticky sessions only reduce occurrences in limited cases; on restarts, rescheduling, or scaling, state is still not truly shared.

With multiple replicas, you typically need **a shared repository with appropriate durability**, or an explicitly managed stateful architecture with synchronization/routing. Measure history-read latency, model latency, and history-write latency separately to identify actual bottlenecks.

## 5. Third Axis: What Must "Storing Messages" Actually Mean?

Not every `Message` is a plain string of text. A basic exchange pattern has:

```text
SystemMessage:    Application instructions
UserMessage:      User question
AssistantMessage: Model response
```

Advanced applications may also include:

- `ToolResponseMessage` and tool-call structures attached to `AssistantMessage`.
- Message metadata, timestamps, or system-enriched fields.
- User inputs containing images, files, or other media parts when supported by the model/API.
- Structured, multi-part responses or intermediate tool executions.
- Default system instructions configured on `ChatClient`, which might **not reside inside the memory repository**.

### 5.1. Round-Trip Fidelity

**Message fidelity** is the ability of a message, across **write → readback**, to retain all fields critical to business logic:

| Attribute | Why Does It Matter? | What to Verify |
| --- | --- | --- |
| Role/type | Must not turn an `AssistantMessage` into a `UserMessage` | Exact class/role after deserialization |
| Content | Text and formatting remain accurate | No lost characters, line breaks, or Unicode corruption |
| Ordering | Answers must follow their corresponding questions | Stable sequence/ordering |
| Metadata | Source, timestamps, correlation IDs if needed | Field mapping with no silent drops |
| Tool calls/results | May be needed to reconstruct complex action chains | Whether the Repository/Advisor persists them completely |
| Media references | Need to reload images or files | Valid URLs/object keys and proper access permissions |
| Policy-sensitive data | Secrets/PII must not be stored unintentionally | Redaction prior to write and proper retention |

Do not extrapolate "the repository stores `Message`" into "it stores every content form losslessly." **Test with the real message types in use** on your exact Spring AI and provider versions.

### 5.2. Tool Messages Are Not Stored Completely by Default

During tool calling, the model may emit a tool call, the application runs the tool, and feeds the result back before producing the final answer. Some Memory Advisors only handle conversational messages at the request/response boundary and do not automatically save every intermediate tool message.

If your application must reproduce every tool call, result, execution time, or decision trace, design **a separate tool execution/audit log** and link it by `conversationId` and `requestId`. Never rely on a single text `content` column as the sole archive for rich structured output.

### 5.3. Multimodal Content Needs a Dedicated Strategy

Suppose a user submits an invoice image with a question. There are at least three layers of data:

1. `UserMessage` holding the request text and potentially media references/objects.
2. The image blob in object storage, a file store, or an authorized source.
3. Extracted details, classifications, or image summaries stored as derived data.

A row-based message repository is rarely suited for tens-of-MB files. A common design is **storing files in access-controlled object storage with expiration**, keeping safe references in the message, and testing full-lifecycle readback. Expiring URLs must be handled carefully; saving an expired URL does not guarantee the image can be viewed later.

### 5.4. Confusing Message Types with Operational History

Do not try to stuff every internal application event into `UserMessage` or `AssistantMessage` for the model to re-read. Event logs (tool calls, order states, retries, errors) are operational data, whereas conversation memory consists of context-serving messages. You can link the two sources by ID, while keeping schemas and access controls separate.

## 6. Storage Group Selection Matrix

The groups below represent **architectural options**. Class names, starters, and official support levels change across Spring AI releases; only the concrete APIs present in your installed dependencies should be treated as available. For backends outside built-in version support, an application-built `ChatMemoryRepository` adapter may be needed.

| Option | Durability | Suitable Scale | Pros | Limitations / What to Verify |
| --- | --- | --- | --- | --- |
| In-JVM memory | Lost when process stops | Demos, unit tests, single process | Simple, fast, minimal config | Not shared across replicas; no persistence |
| Shared JDBC/RDBMS | Durable per DB configuration | Small to large enterprise apps depending on ops | Transactions, backups, SQL, familiar access control | Connection pools, schema/indexes, migrations, contention |
| Document database | Durable per cluster configuration | Diverse message metadata, evolving schemas | Flexible documents, scales by design | Atomicity/order, document size, indexing, adapters |
| Key–value / distributed cache | Depends on AOF/snapshot/replication config | Short-lived context, fast reads, TTL | Low latency, convenient expiry | Not durable by default; eviction/TTL can drop data |
| Wide-column / partitioned store | Depends on replication/consistency | Many conversations and high throughput | Scale-out capability, partitioned per conversation | Operational complexity, consistency, ordering |
| Object storage + index | Durable per storage configuration | Long-term transcripts/attachments | Often strong cost per byte, lifecycle management | Poor fit directly for frequent small message read/writes |
| Vector Store | Durable per provider/configuration | Long-term semantic knowledge recall | Similarity search, metadata filtering | Not an ordered transcript; does not replace `ChatMemoryRepository` |

**Key point:** in-memory does not mean "zero cost" in production. JVM memory consumes RAM, impacts GC, and loses data on restarts. Likewise, Redis or caches can have persistence and backups, yet **never assume** durability just because data sits on another machine.

### 6.1. When to Choose JDBC?

JDBC is a sensible starting point when:

- The application already operates a shared relational database.
- History must survive deployments and restarts.
- Transactions, backups, and familiar monitoring tools are needed.
- Access is primarily by `conversationId` and ordered message lists.
- Data volume sits within measured bounds and can be tuned via indexes and pools.

Do not pick JDBC merely because it sounds "safer": if messages carry large images or require semantic search, you will still usually need object storage or a Vector Store alongside it. Also, `MessageWindowChatMemory` can still drop older messages from a JDBC repository due to its window policy.

### 6.2. When to Consider Distributed Caches?

When an application needs short-term session history, explicit TTL, and very low latency, a key–value / distributed cache may fit well. However, if requirements state "never lose history if a cache node fails," evaluate persistence modes, replica acknowledgements, eviction, backups, recovery, and actual guarantees.

Never assume **cache == archive**. TTL or eviction can purge content earlier than business expectations if settings do not match user commitments.

### 6.3. When Do You Need a Transcript Archive Separate from ChatMemory?

If the product needs full transcript exports, incident investigations, auditing, or recovering older details after the memory window trimmed them, store long-term records in a separate layer. This layer can use an RDBMS, object storage, an event log, or a hybrid approach. Full-history queries typically need dedicated pagination and authorization rather than stuffing everything into prompts.

## 7. The Difference Between Durability and Window Policy

A common mistake is configuring a persistent repository and expecting "the model remembers everything from the beginning."

Suppose there are 10 exchanges (20 `Message` objects). `MessageWindowChatMemory.maxMessages(6)` maintains a small window:

```mermaid
flowchart LR
    A[20 messages occurred] --> B[MessageWindowChatMemory]
    B --> C[Repository stores policy-filtered memory state]
    C --> D[Only messages still in the window are readable from ChatMemory]
    D --> E[Memory Advisor]
    E --> F[Prompt sent to model]
    A --> G[Optional transcript archive]
    G --> H[Full history under separate retention]
```

**Durability** answers "does data *currently held by the store* survive a restart?". **Windowing** answers "how many messages does memory *decide to keep*?". These are two independent questions.

| Scenario | Across Restarts | Recovering Very Old Messages |
| --- | --- | --- |
| In-memory + window | No | No, if evicted from the window |
| JDBC + window | Yes, for the still-retained portion | Not by default, if already evicted by memory |
| JDBC + full transcript + context selector | Yes, if the system is configured durably | Yes, if records have not expired and access is authorized |
| Full archive + vector index | Depends on each store's config | Verbatim lookup from archive; semantic retrieval returns relevant snippets, not completeness |

If you need to shorten prompts **without deleting transcripts**, do not treat `ChatMemory`'s window as proof that the system retains full history. Separate the **full-recording** policy from the **prompt-message-selection** policy.

## 8. Spring AI Example: Decoupling Memory and Repository Configuration

The example below uses the familiar `ChatClient` + `MessageChatMemoryAdvisor` setup from Spring AI 1.x. The repository is supplied via Spring DI so implementations can be swapped without changing service-layer calls.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    // Configure a ChatMemoryRepository bean suited to the environment.
    // Example: in-memory for labs, JDBC for environments needing persistence.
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
                .defaultSystem("""
                        You are a Spring AI study assistant.
                        Rely only on the provided data when answering about
                        the user's private state.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

The configuration above expects **a suitable `ChatMemoryRepository` bean to already exist**. For a single-process lab, an in-memory bean can be provided:

```java
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalMemoryRepositoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }
}
```

When swapping to JDBC or another provider, use the exact dependencies/auto-configuration/builder APIs of **your installed Spring AI version** to provide the `ChatMemoryRepository` bean. Do not activate both an in-memory bean and a JDBC bean in the same role without resolving DI ambiguity; nor assume changing a dependency alone makes the database auto-create schemas, indexes, or proper policies.

### 8.1. Reading and Writing with the Exact conversationId

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class CourseAssistant {

    private final ChatClient client;

    CourseAssistant(ChatClient client) {
        this.client = client;
    }

    // The API layer must authenticate and check conversation access rights.
    String reply(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` is **the parameter key name** used by the Memory Advisor to identify the conversation; its value is the actual ID for each request. It is not a user ID or request ID, nor proof that the caller is authorized to view that history.

### 8.2. Swapping Repositories Without Changing the Service

The architectural pattern can be visualized as:

```text
CourseAssistant.reply(id, question)
             |
         ChatClient
             |
    MessageChatMemoryAdvisor
             |
     MessageWindowChatMemory
             |
      ChatMemoryRepository
             |
       +-----+----------+
       |                |
     InMemory      JDBC / other adapter
      (lab)          (production)
```

The same service can work with multiple repositories, yet **business guarantees change by store type**. Therefore maintain a shared test suite across implementations: write/read same ID, ID isolation, message-type round-trips, restarts, failovers, and data deletion.

## 9. Anti-Pattern: Treating a Successful Call as a Durably Saved Transcript

```java
String answer = client.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();

return answer;
```

From this snippet **you cannot assert**:

- Whether the active repository is in-memory or persistent.
- Whether all old messages were preserved or evicted by the window policy.
- Whether intermediate tool calls, images, or custom metadata were saved completely.
- Whether the record committed cleanly before the result reached the client under failure modes.
- That request retries will not create duplicate messages.
- That other instances see history in the expected order.
- That data is authorized, encrypted, and deleted according to retention policy.

To verify, inspect repository configuration, `ChatMemory` policy, Memory Advisor behavior, actual save operations, and the database itself.

## 10. Storing Message Types: Round-Trip Testing and What Must Be Proven

Message persistence testing should include at least:

1. Writing a `UserMessage` containing accented Vietnamese text, line breaks, and JSON.
2. Writing an `AssistantMessage` with multi-line text.
3. If business logic persists `SystemMessage`, verify serialization and window behavior with system instructions present.
4. If tools are used, verify tool calls/results are saved and restored as expected; never infer this from user/assistant tests.
5. If media is present, verify both metadata and the referenced object/blob, URL expiration, and read permissions.
6. Compare **message count, order, types, and content** immediately after write, after restart, and across instances.

Basic probe example through `ChatMemory` in a practice environment:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class MemoryRoundTripProbe {

    private final ChatMemory memory;

    MemoryRoundTripProbe(ChatMemory memory) {
        this.memory = memory;
    }

    void run(String id) {
        memory.clear(id); // Only do this on a test conversation allowed to be wiped.

        memory.add(id, List.of(
                new UserMessage("Hello! I am learning Spring AI.\nCan you help me?"),
                new AssistantMessage("Sure, let's start from ChatMemory.")
        ));

        List<Message> loaded = memory.get(id);

        if (loaded.size() != 2) {
            throw new IllegalStateException("Unexpected message count");
        }
        if (!(loaded.get(0) instanceof UserMessage)
                || !(loaded.get(1) instanceof AssistantMessage)) {
            throw new IllegalStateException("Message roles changed");
        }
        if (!loaded.get(0).getText().contains("Spring AI")) {
            throw new IllegalStateException("Message content changed");
        }
    }
}
```

This is a **technical probe pattern**, not a comprehensive test suite. A turn involving system/tool/multimodal elements may not produce exactly two messages. With a very small `MessageWindowChatMemory` cap or special repository rules, results can differ. Never call `clear(...)` on real user conversations just for testing.

To verify **durability**, the test must write using one instance, **restart or launch an independent instance connected to the same store**, and then read back. Reading back inside the same JVM only proves read/write worked at that moment, not persistence across process loss.

## 11. Reading/Writing in Order: Transactional Storage Alone Is Not Enough

Two requests with the same `conversationId` can run concurrently:

```text
Request A: read(history = H)
Request B: read(history = H)
Request B: call model -> answer B
Request A: call model -> answer A
Request A: save(...)
Request B: save(...)
```

Depending on the repository and memory implementation, the outcome can be unexpected ordering, overwritten data, or two replies both based on the same snapshot `H`.

**A transaction per write does not make the entire "read → call model → write" workflow atomic.** For strict ordering, the application needs conversation-level coordination:

- Per-`conversationId` queues or locks to serialize turns.
- Versioning/checkpoints and optimistic concurrency where appropriate.
- `requestId`/idempotency keys to detect retries of the same operation.
- Policies for handling failed turns, partial responses, and cancelled streams.
- Monitoring write failures and controlled retry capabilities.

Never claim a repository provides "exactly-once" guarantees merely because the DBMS supports transactions. The model call is a remote operation, so guarantees must be designed at the application level.

## 12. How Many Resources Does Storing Conversations Require?

A rough estimation method for a transcript store:

```text
Messages/day
    ≈ chat turns/day × average messages/turn

Payload size/day
    ≈ messages/day × average stored message size

Actual storage footprint
    ≈ payload + metadata + indexes + replicas + backups + DBMS overhead
```

Hypothetical example:

- 100,000 chat turns/day.
- Each turn produces two messages to store (user and assistant).
- Average 2 KiB per stored message after serialization, excluding indexes.

This yields roughly 200,000 messages/day and ~400,000 KiB of payload/day, or nearly 391 MiB/day (in MiB units); this figure **excludes** indexes, replication, backups, and retention. This is an illustrative calculation, not a Spring AI benchmark. For windowed history with eviction, actually retained messages can be lower; for full archives, cumulative storage grows with the retention period.

If payloads include images, attachments, large tool outputs, or extensive metadata, calculate separately. Avoid stuffing large binaries into message rows when object storage is a better fit.

### Model Cost Differs from Storage Cost

`ChatModel` token cost depends on **the context actually sent**, not directly on the number of messages stored in the repository. A repository holding 10,000 messages where the Advisor sends only the 10 most recent incurs very different prompt costs from sending the full history. Conversely, 10 very long messages can still exceed the model's token limit.

To optimize, track separately:

- Actual input/output tokens and context budget.
- Number of messages read vs. number of messages injected into prompts.
- Repository read/write latency and p95/p99 under heavy load.
- Number of messages evicted by windowing/summarization.
- Average stored payload size and effectiveness of expired-data cleanup.

## 13. Separating ChatMemoryRepository, Transcript Archive, and Vector Store

A long-lived assistant may need all three storage purposes simultaneously:

```mermaid
flowchart TB
    U[Authenticated user request] --> C[ChatClient]
    C --> A[Memory Advisor]
    A <--> M[(ChatMemoryRepository: recent conversation)]
    C --> B[Retrieval / context builder]
    B <--> V[(Vector Store: relevant info)]
    B --> L[ChatModel]
    A --> L
    L --> O[Assistant response]
    O --> C
    O --> T[(Transcript archive: long-term record if business requires)]
```

The diagram illustrates **architectural roles** and does not imply Spring AI automatically writes the same response to all three stores. When synchronization is needed, the application must decide timing, write permissions, retry logic, deletion, and reconciliation rules.

| Store | Question It Answers Well | Query Pattern | Limitations |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | "What are the recent messages of `conversationId`?" | By ID and order | May be trimmed by policy |
| Transcript archive | "What is the complete exchange permitted for retention?" | By conversation, time, version | Not necessarily suitable to stuff into prompts |
| Vector Store | "Where is a snippet relevant to this question?" | Semantic similarity + metadata filter | Not a complete ordered history |

**A Vector Store does not replace `ChatMemoryRepository`.** Vector search can miss an important statement due to insufficient semantic similarity, and chronological order is not guaranteed by default in "top K closest results." If you need audit guarantees or verbatim recovery, use a corresponding transcript archive.

## 14. Security, Privacy, and Erasure Capability

Choosing a storage backend means defining where user data can reside. Before deploying to production:

1. **Authentication and authorization:** the backend checks that the caller can access `conversationId`; in multi-tenant systems, filter by tenant on every read/write/delete.
2. **Data protection at rest:** encrypt as appropriate, restrict database accounts, grant least privilege, and protect connection secrets.
3. **Data minimization:** never store passwords, access tokens, or unnecessary PII; consider filtering/masking before writing or sending to the model.
4. **Retention:** define lifetimes for `ChatMemory`, archives, caches, summaries, vectors, logs, and backups.
5. **Right to erasure:** `chatMemory.clear(conversationId)` only affects memory within the implementation's scope; it does not auto-delete archives, embeddings, or backups.
6. **Access auditing:** record necessary audit trails of who accessed sensitive data, avoiding full prompt/response logging by default.
7. **Residency and backups:** choose storage/recovery regions per organizational requirements, avoiding accidental replication into disallowed regions.

### Special Warning for In-Memory

"In-memory" does not mean "completely private." Data can still travel to model providers, logs/traces, heap dumps, crash reports, or observability tools. Managing copies depends on application and environment configuration.

### Special Warning for Caches with TTL

TTL only removes entries from the cache per its storage mechanics; it does not auto-delete copies already logged, sent to models, or embedded. Moreover, if eviction happens before TTL due to resource pressure, memory may vanish sooner than expected.

## 15. When Should You Migrate from In-Memory to JDBC?

Learning and prototyping phases typically start in-memory. Once users genuinely need conversations to continue across restarts or the system must run multiple replicas, plan a migration to a persistent store.

A deployment checklist:

| Step | Task | Verification Question |
| --- | --- | --- |
| 1 | Identify Spring AI version and supported repository APIs | Are the right starter and implementation selected? |
| 2 | Set up schema and migrations | Are tables, indexes, and column types right? |
| 3 | Configure connection pool and DB permissions | Does the app have required privileges without excessive grants? |
| 4 | Swap the repository bean while keeping `ChatMemory`/Advisor where appropriate | Any DI ambiguity or beans still pointing in-memory? |
| 5 | Run message-type round-trip tests | Are roles, ordering, content, and metadata intact? |
| 6 | Test restarts/failovers and multi-instance runs | Can all instances read the same history? |
| 7 | Check throughput, latency, and concurrency | Any lost turns when two requests hit the same conversation? |
| 8 | Set up retention, backups, restores, and deletion | Are retention windows and privacy policies met? |
| 9 | Monitor errors and costs | Are read/write failure, token, and history-size metrics tracked? |

**Swapping the backend does not automatically move existing RAM data to the database.** If active conversations must be preserved, define a migration/cutover strategy and handle turns arriving mid-cutover.

Also distinguish **data schema migration** from **serializer migration**. Across Spring AI upgrades, message classes and metadata representations may change; verify backward compatibility with existing data and prepare rollback/backup plans before altering storage formats.

## 16. Three Repository Selection Scenarios

### Scenario A — Single-User Spring AI Practice Lab

Requirements: run locally, experiment with how the Advisor injects history, no requirement to retain data after closing the app.

**Reasonable choice:** `InMemoryChatMemoryRepository` and `MessageWindowChatMemory` with a small cap. Easy to observe with no database to operate. Losing history on restart is acceptable for a lab.

### Scenario B — Internal Support Chatbot with Multiple Replicas

Requirements: employees use it throughout the day, must retain history across app redeployments, load-balanced across multiple instances, only recent turns needed.

**Reasonable choice:** a shared, persistent `ChatMemoryRepository` such as JDBC on infrastructure with appropriate backups/HA; `MessageWindowChatMemory` bounding the window; authorization checks and per-ID concurrency control. Full archiving is unnecessary if the business truly does not require it and data policy permits dropping old messages.

### Scenario C — Support Center Requiring Audits and File Attachments

Requirements: time-bound transcripts, some turns include images, needs recall of older knowledge, and must trace tool actions.

**Reasonable choice:** combine a repository for recent `ChatMemory`, a transcript archive with dedicated schema/ACL, object storage for media, an audit log for tool events, and a Vector Store for semantic retrieval when needed. Never rely on one default repository to guarantee complete capture of every content type.

### Quick Selection Table by Requirement

| Most Critical Requirement | Priority |
| --- | --- |
| Demo needing no data across restarts | In-memory |
| Continue conversations after deployments | Shared persistent repository |
| Multiple replicas | Shared store + consistency and latency verification |
| Audit full history | Separate transcript archive |
| Recall distant preferences/knowledge | Authorized Vector Store or summaries, paired with `ChatMemory` |
| Auditable tool calls | Separate event/tool log linked by request/conversation |
| Large media payloads | Object storage + access-controlled references |
| Properly scoped deletion | Data map across memory/archive/vector/log/backup and deletion workflow |

## 17. Practice Exercise: Testing the Three Decision Axes

You can use the `ChatClient` example from Section 8 to practice across three groups.

### Group 1 — Testing Durability

1. Send two questions with `conversationId = "lab-001"`.
2. Observe `chatMemory.get("lab-001")` in the same process.
3. Restart the application and read that ID again.
4. Compare results between an in-memory repository and a properly configured persistent repository.
5. If running two instances connected to a shared database, send turn A to instance 1 and turn B to instance 2, verifying continuity.

**Expected:** in-memory does not survive restarts; a properly configured persistent store retains data according to `ChatMemory` policy. Never reuse another user's ID to read their history; test only on authorized conversations.

### Group 2 — Testing Message Types

1. Save and read back a Vietnamese `UserMessage` with line breaks.
2. Save an `AssistantMessage` and verify role and order.
3. If using tool calling, measure which intermediate messages are actually persisted by your Advisor version.
4. If images/files are used, verify where blobs reside and whether references remain readable after URL changes.
5. Record which metadata gets dropped and decide whether an auxiliary archive/tool log is needed.

**Expected:** never claim "full persistence" without testing every message type used by the business.

### Group 3 — Testing Scale and Consistency

1. Create multiple conversation IDs and invoke them concurrently across different IDs.
2. Send two requests to the same ID nearly simultaneously to inspect history ordering.
3. Simulate a timeout after the model generates an answer, then retry with the same `requestId`; check for duplicate data.
4. Cap the window, then increase `maxMessages` and observe whether old messages still exist in the repository.
5. Track read/write latency and prompt message counts; measure tokens rather than just counting messages.

**Expected:** a persistent repository does not automatically solve all concurrency bugs, retries, or token costs.

### Self-Assessment Questions

1. Why can `InMemoryChatMemoryRepository` work on a single instance yet lose context when a load balancer routes to another instance?
2. If JDBC stores durably, why can `MessageWindowChatMemory.maxMessages(8)` still make older messages unretrievable?
3. What is the difference between "the repository can store `AssistantMessage`" and "completely persisting every tool execution"?
4. In a turn containing a large image, which part of the data belongs in the message repository and which part belongs in object storage?
5. Why can `conversationId` never replace tenant- and user-based access control checks?
6. When disaster recovery across a regional outage is required, is a single disk-backed DB sufficient? What additional metrics must be evaluated?
7. Does database durability guarantee zero duplicate messages after an HTTP client retries?
8. Can a Vector Store replace a transcript archive when you need to export every question and answer in exact order?
9. If a message was evicted from `ChatMemory` yet remains in summaries and backups, can you claim data was "completely erased"?
10. Which tests prove that swapping a repository truly preserves roles, ordering, and content?

## 18. Key Principles for Storage Design

**Choose `ChatMemoryRepository` based on the guarantees your application must deliver, not solely on technology names.** Durability determines whether data survives restarts and failures; scale determines how reads/writes behave with many users and replicas; message fidelity determines whether the store and serializer preserve critical information.

In Spring AI, `ChatMemory` and Memory Advisors govern how history is used as context, `ChatMemoryRepository` provides the storage, and `ChatClient` orchestrates model calls. Window limits, retention, Vector Store retrieval, transcript archiving, and privacy are distinct policies that must be designed coherently. A sound choice is only validated after testing **message round-trips**, **restarts**, **multi-instance runs**, **concurrency**, **retries**, **data deletion**, and **operational costs** against real system requirements.
