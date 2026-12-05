# Comparing Message Type Support, Ordering, and Retention TTL

In the **NoSQL Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, replacing `InMemoryChatMemoryRepository` with MongoDB, Cassandra, Neo4j, or Redis appears straightforward because they all sit behind the `ChatMemoryRepository` interface. Yet in real chatbot operations, they can differ in three decisive areas: **which `Message` types are stored**, **whether reads preserve the right order**, and **how long messages are retained**.

Picking the wrong repository can leave an assistant remembering simple Q&A pairs while silently dropping tool execution results, returning history out of order when timestamps collide, or losing still-needed facts due to TTL expiration. This lesson explains how to compare options, test configurations, verify the read–write contract, and bound storage scope for privacy, cost, and consistency.

> **Version scope:** `ChatMemoryRepository` implementations such as MongoDB, Cassandra, Neo4j, and Redis belong to the **Chat Memory** line of Spring AI 1.x–2.x. Starting from **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the corresponding repositories are **marked deprecated**, scheduled for removal in 3.0.0. Documentation recommends migrating to **Session Memory**; as of Spring AI 2.1, the built-in durable session repository is JDBC, while NoSQL session stores are on the development roadmap. Verify all examples against your project's dependency versions.

## 1. Separating Three Distinct Policies

Before comparing NoSQL backends, distinguish the involved layers:

| Layer | Responsibility | What it does not guarantee on its own |
| --- | --- | --- |
| `ChatMemory` | Manages conversation context by `conversationId`. | Not a complete archive of every interaction from the beginning. |
| `MessageWindowChatMemory` | Bounds the window, typically via `maxMessages`; handles eviction of older messages. | Does not guarantee full history retention even on durable NoSQL. |
| `ChatMemoryRepository` | Saves/reads messages handed to it by `ChatMemory`. | Not all repositories serialize all message types identically. |
| `MessageChatMemoryAdvisor` | Reads context before `ChatClient` calls and writes messages after responses. | Depending on Advisor placement, may not see intermediate tool messages. |
| `VectorStoreChatMemoryAdvisor` / `VectorStore` | Retrieves information via semantic search. | Not a replica of `ChatMemoryRepository`; does not auto-sync all messages. |
| Retention/TTL policy | Governs how long stored data remains in the backend. | Not equivalent to window message count or prompt expiration. |

Two lifetimes must be tracked independently:

1. **Prompt presence lifetime:** governed by the window, turns, token limits, and context selection logic.
2. **Storage lifetime:** governed by repository design, TTL, delete operations, backups, and compliance requirements.

For example, a chatbot may keep the 12 most recent messages in the prompt while MongoDB has a one-day TTL. A new turn can push older messages out of the window immediately; conversely, a conversation paused for over a day may have no stored data left to resume even if total messages never exceeded 12. These two limits operate via separate mechanisms.

## 2. Which Message Types Must Be Tested?

Spring AI distinguishes messages by role and structure. Not every message is fully represented by a simple `role + text` pair.

| Type | Example scenario | What must be preserved on save/read |
| --- | --- | --- |
| `UserMessage` | User asks a question. | Role, content, and relevant metadata. |
| Standard `AssistantMessage` | Assistant explains or answers. | Role, text, and supported metadata. |
| `SystemMessage` | Trusted instructions configured by the application. | Role and content; control who may set it. |
| `AssistantMessage` containing `toolCalls` | Assistant requests executing a tool. | Call structure: ID, function name, arguments, and role. |
| `ToolResponseMessage` | Results from one or more tools. | Matching call ID, tool name, result payload, and order. |
| Multimodal message | Image/audio or other `Media`. | Media type, URL/binary reference, and access policy. |

A test that merely adds `UserMessage("A")` and reads back "A" is **insufficient** to conclude a repository fully supports tool calling, multimedia, or metadata. You must *round-trip* test the persisted objects: message types, key fields, and conversation position must remain accurate.

### Why are tool messages special?

A tool-using turn can look like:

```text
UserMessage(U1)
AssistantMessage(A1: toolCall id="call-17", name="lookupOrder")
ToolResponseMessage(T1: toolCallId="call-17", result="...")
AssistantMessage(A2: final response)
```

If the repository saves only `U1` and `A2`, the user may still see a reasonable answer; however, when auditing, restoring tool state, or resuming an agent mid-flow, those intermediate facts are gone. If only one half of a tool call/response pair is kept, the next request risks sending an invalid transcript to the model provider.

**Conclusions about type support must account for both the repository and Advisor placement.** When `MessageChatMemoryAdvisor` sits outside the default `ToolCallingAdvisor` loop, the Advisor typically sees only the user message and final response; the backend's tool-message capability may never even be exercised.

## 3. Comparing NoSQL Repositories in Spring AI 2.1

The table below focuses on capabilities published in Spring AI documentation. Notes to **"test"** mean you should not assume support solely from database type, or the docs do not guarantee that full contract.

| Repository | Storage / format | Read order per docs | Tool-call / tool-response | TTL or retention |
| --- | --- | --- | --- | --- |
| **`CassandraChatMemoryRepository`** | Time-series table in Cassandra storing conversation window snapshots. | Ascending timestamp (oldest → newest). | **Does not store** assistant messages with tool calls or `ToolResponseMessage`: filtered out on save. | Has message TTL property; configure an appropriate duration. |
| **`MongoChatMemoryRepository`** | Document collection `ai_chat_memory`. | Ascending timestamp. | **Does not store** the two tool message groups above: filtered out on save. | TTL in seconds via Mongo TTL index; default `0` means no expiration. |
| **`Neo4jChatMemoryRepository`** | Property graph with session, message, tool call/response, and metadata/media nodes. | Ascending *message index*. | Dedicated graph structures for tool calls/responses; round-trip test on your exact version. | Chat Memory docs do not publish an automatic TTL property equivalent to Mongo/Redis; design separate cleanup. |
| **`RedisChatMemoryRepository`** | Redis Stack, JSON documents, and search index. | Ascending timestamp. | Round-trip test on your exact version; docs do not state the same commitment as Neo4j. | `Duration` TTL, e.g., `24h`/`30d`; no default expiration. |
| **`CosmosDBChatMemoryRepository`** | **External** module outside Spring AI core, maintained by the Azure Cosmos DB team. | Depends on current module version and design. | Check docs and contract tests of the external module. | Check TTL and partitioning policies of the external module. |

No column in this table implies "every field of every message is preserved". In particular, supporting a message type **differs** from fully supporting arbitrary custom metadata, multimodal payloads, or provider SDK serialization variants.

In `CassandraChatMemoryRepository`, the time-series store may preserve traces of saved windows for administration, yet must not be assumed to be a complete conversation record: messages skipped by Advisors, unsupported tool messages, TTL expiration, and delete operations still bound what can be recovered.

## 4. Comparing Ordering Mechanisms: Timestamp vs. Message Index

LLMs require history in logical order from **oldest to newest**. This is not merely cosmetic: swapping `U2` and `A2` or inverting a tool result and its tool call can produce wrong answers or API rejections.

### 4.1. Timestamp-based repositories

Spring AI docs describe Cassandra, MongoDB, and Redis as returning messages in **ascending timestamp order**. This works when each message has a distinct timestamp.

```text
U1 @ 09:00:00.010
A1 @ 09:00:00.900
U2 @ 09:00:02.105
A2 @ 09:00:03.300
          ↓
get(id): [U1, A1, U2, A2]
```

However, when two messages share identical timestamps due to clock resolution, batch writes, or concurrent node writes, **sorting by timestamp alone is not always sufficient for deterministic total order**. Inspect the implementation/tie-breaker values and test on a real database.

```text
U1 @ 09:00:00.000
A1 @ 09:00:00.000

If sorted only by timestamp:
[U1, A1] and [A1, U1] both share the same sort key.
```

Never claim a repository "always preserves send order" just because a single test returned the expected order. In systems requiring strict ordering, add per-conversation sequences, monotonic event IDs, or application-level write serialization depending on the backend.

### 4.2. Message-index-based repositories

`Neo4jChatMemoryRepository` is documented to return messages in **ascending message index order**. This index represents a message's logical position in the conversation and avoids relying solely on wall-clock timestamps for sorting. Even so, if two concurrent requests write to the same conversation, index generation/updates still require concurrency testing; graph storage does not automatically eliminate race conditions.

To weigh strengths and weaknesses of each approach:

| Scenario | Timestamp ordering | Message index ordering |
| --- | --- | --- |
| Messages written sequentially with distinct timestamps | Usually stable. | Stable when indexes are assigned properly. |
| Multiple messages with identical timestamps | Needs a tie-breaker; easily non-deterministic if sorting on one field. | Independent of timestamps if the index is unique and consistent. |
| Two requests modifying one conversation concurrently | Still risks contention, lost updates, or inverted order. | Still requires concurrency control and proper index allocation. |
| Backfilling historical data | Must decide timestamps/IDs and order derivation. | Must compute indexes from an authoritative history source. |

### 4.3. Turn ordering and window algorithm

`MessageWindowChatMemory` adds another processing layer: enforcing `maxMessages` and evicting older turns. In newer branches, when a cut falls mid-turn, the window advances to the next `UserMessage` to avoid keeping a trailing partial turn.

Example:

```text
Have: [U1, A1, U2, A2]
Limit: maxMessages=3
If trimmed purely by count: [A1, U2, A2]
If aligned to turn boundaries: [U2, A2]
```

If the repository already returned messages out of order, the boundary alignment algorithm will operate on a **corrupted sequence** and cannot reconstruct the original turn logic. Always verify ordering at the persistence layer before concluding the window behaves properly.

## 5. TTL, Retention, and Data Deletion Are Three Distinct Concepts

**TTL (time-to-live)** defines time-based expiration mechanics inside the backend. **Retention policy** is the business/compliance rule governing what data is kept and for how long. **On-demand deletion** is an active operation removing data belonging to an authenticated subject.

These concepts are related but do not substitute for one another. For instance, a 30-day TTL does not automatically purge data from all backups on day 30, nor satisfy immediate privacy erasure requests without a dedicated deletion workflow.

### 5.1. MongoDB: TTL index and asynchronous cleanup

Spring AI documents:

- `spring.ai.chat.memory.repository.mongo.ttl`: message retention seconds; default `0` (no expiration).
- `spring.ai.chat.memory.repository.mongo.create-indices`: whether to create/recreate indexes at startup; default `false`.
- Changing TTL with index creation enabled may drop and recreate the TTL index; evaluate the impact on populated databases.

Illustrative test config keeping data roughly 24 hours via TTL:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            ttl: 86400            # seconds = 24 hours
            create-indices: true
```

**Note:** MongoDB's TTL index runs a background cleanup thread; upon reaching expiration, documents are not guaranteed to vanish instantaneously. Never write security logic assuming every copy/object disappears at the exact expiration second. Changing TTL on large collections requires operational planning because it can trigger heavy bulk deletions.

If indexes are managed via migrations or a DBA, avoid letting every app instance alter indexes at startup. Instead, align index management with your deployment tooling.

### 5.2. Cassandra: TTL for time-series data

`CassandraChatMemoryRepository` exposes `spring.ai.chat.memory.cassandra.time-to-live` for messages stored in Cassandra. Because this store uses a time-series layout, Spring AI docs recommend setting a bounded TTL (e.g. a few years based on governance needs) rather than retaining forever.

Key differences to remember:

- Cassandra TTL attaches to written data; once expired, entries are excluded from valid query results.
- Verify starter property units/formats against your exact API/version. Spring AI docs contain similarly named property groups (`spring.ai.chat.memory.cassandra.*` and `spring.ai.chat.memory.repository.cassandra.*`); do not guess property bindings across upgrades.
- Expired data is physically reclaimed via Cassandra tombstones/compaction; disappearing from query results does not mean bytes are instantaneously erased from every disk file or backup.
- If a conversation contains messages written at different times, only part of an older turn may expire. Preserving turn boundaries requires application policies or matching storage design.

Do not treat a three-year TTL as a "mandatory" constant; retention periods must reflect business needs, privacy regulations, data volume, and deletion capabilities.

### 5.3. Redis Stack: Entry TTL and search index

`RedisChatMemoryRepository` uses **Redis Stack** with Redis Query Engine and RedisJSON. This is not a promise that any Redis server with basic key-value commands can run this starter.

Sample configuration:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: localhost
            port: 6379
            index-name: chat-memory-idx
            key-prefix: chat-memory:
            time-to-live: 24h
            initialize-schema: true
```

According to documentation, `time-to-live` accepts `Duration` values such as `24h` or `30d` and defaults to **no expiration**. Redis supports per-key expiration; `TTL key` returns remaining seconds, `-1` if no expiration is set, and `-2` if the key does not exist.

However, **do not assume TTL refreshes automatically every time the user chats**: renewal behavior depends on how `RedisChatMemoryRepository` writes/rewrites each entry and the implementation version. Inspect key TTLs after `saveAll`. If you require "close session after 24 hours of inactivity", explicitly test idle-session behavior rather than setting a 24-hour TTL and assuming it behaves like sliding expiration.

With Redis Stack, expired entries must also stay consistent with the search index: test both `get(conversationId)` and supported search APIs to ensure queries do not return expired entries.

### 5.4. Neo4j and the Cosmos DB module

`Neo4jChatMemoryRepository` documentation does not list a standard TTL property comparable to Mongo/Redis. Neo4j manages nodes/relationships and message indexes; if retention is required, design a scheduled cleanup job by conversation or timestamp that handles related edges, authorization, and avoids leaving orphan data.

Cosmos DB is an external module: verify package version, partitioning policy, document/container TTL, and serializer behavior from **that module's** documentation. Never attribute MongoDB's TTL or tool-message behavior to Cosmos DB merely because both are NoSQL.

### 5.5. TTL can slice across a single turn

Suppose TTL applies per message:

```text
09:00  U1 — "Help me find my order"
09:00  A1 — "Calling tool"
09:01  T1 — Tool result
09:01  A2 — "Order delivered"

At an expiration point:
U1 and A1 may disappear before T1, A2
```

If the repository allows individual entries to expire independently, the remaining messages may lack context and become invalid when resent to the LLM. For workflows needing turn consistency, persist/retain by conversation or by turn; at minimum, sanitize loaded messages and never feed an orphaned `ToolResponseMessage` into the prompt.

## 6. Choosing a Repository for Three Typical Requirements

| Requirement | Candidate option | Conditions to verify |
| --- | --- | --- |
| Store text chats needing a 24h TTL and high request volume | Redis Stack or MongoDB | RedisJSON/Query modules available, TTL effective, isolation, ordering, and operating cost. |
| Need high scalability and time-series data lifecycle | Cassandra | Partition design, TTL, compaction, timestamp ordering, messages per turn. |
| Need graph relationships among sessions, messages, tool calls, and metadata | Neo4j | Real tool/media round-trips, index constraints, owner-scoped subgraph deletion. |
| Need full agent/tool steps to resume long-running conversations | Session Memory (JDBC in Spring AI 2.1) | Test persistence of all event types, active view, compaction, schema, and authorization. |
| Only need short-term `ChatClient` context without intermediate tools | Any repository passing contract tests | Proper Advisor placement, ordering, and TTL/retention alignment. |
| Need cross-session preference recall via semantic search | Separate long-term memory + Vector Store | Event selection pipeline, embeddings, access control, updates/deletion, and provenance. |

A NoSQL configuration may optimize latency or TTL yet fail auditing requirements. Official docs clearly distinguish **chat memory** (active working context) from **chat history** (complete record). If business rules demand full history retention, design a separate history store or Session Memory with appropriate event policies.

## 7. Trial Configuration of ChatMemoryRepository with MongoDB

The following example decouples message persistence from model invocation. It is ideal for testing serialization, ordering, and TTL **without an API key**.

### 7.1. Dependencies and configuration

With Gradle (assuming Spring AI BOM aligns versions):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-mongodb'
}
```

The app requires MongoDB connection settings matching its Spring Boot/Spring Data MongoDB version. Supply the URI from a secret manager or environment variable; never commit real usernames/passwords:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI}
  ai:
    chat:
      memory:
        repository:
          mongo:
            ttl: 86400
            create-indices: true
```

This mimics **Spring Boot 3.x** (typically `spring.data.mongodb.uri`). Spring Boot 4 may move the namespace to `spring.mongodb.uri` depending on starters; check your chosen Boot version. The `spring.ai.chat.memory.repository.mongo.*` properties configure the Spring AI repository, not MongoDB's general connection settings.

### 7.2. Using MongoChatMemoryRepository inside ChatMemory

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.mongodb.MongoChatMemoryRepository;

// Repository is auto-configured by Spring AI based on starter and MongoDB.
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(mongoRepository)
        .maxMessages(12)
        .build();

String conversationId = "a730dcbc-24e8-423d-b981-eb17dbe13da7";
memory.add(conversationId, new UserMessage("I am learning NoSQL memory."));
memory.add(conversationId, new AssistantMessage("Let's start with MongoDB."));
List<Message> retrieved = memory.get(conversationId);
```

This snippet is placed inside a method where `mongoRepository` is injected and `UserMessage`, `AssistantMessage`, `List`, and `Message` are imported. Do not invoke constructors/`new` arbitrarily when auto-configuration already supplies the proper bean.

**Observation:** data persisted by the MongoDB repository survives restarts while the database remains intact; however, `MessageWindowChatMemory` retains only the configured window. TTL runs inside the database to expire records by elapsed time regardless of whether `ChatClient` keeps calling the model.

## 8. Building a Minimal Contract Test Suite for Any Repository

Instead of assuming "same interface means identical data handling", run the **same test scenarios** against each backend and record the results.

### 8.1. Role and order round-trip

The Java snippet below is a standalone LLM-free check:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

// Passed in: memory created from the exact repository under test.
void checkBasicRoundTrip(ChatMemory memory, String conversationId) {
    memory.clear(conversationId);

    memory.add(conversationId, List.<Message>of(
            new SystemMessage("You are a Spring AI learning assistant."),
            new UserMessage("U1: What is ChatMemoryRepository?"),
            new AssistantMessage("A1: A message repository."),
            new UserMessage("U2: What about TTL?"),
            new AssistantMessage("A2: TTL is the storage expiration time.")
    ));

    List<Message> readBack = memory.get(conversationId);
    List<MessageType> actualTypes = readBack.stream()
            .map(Message::getMessageType)
            .toList();

    List<MessageType> expectedTypes = List.of(
            MessageType.SYSTEM,
            MessageType.USER,
            MessageType.ASSISTANT,
            MessageType.USER,
            MessageType.ASSISTANT
    );

    if (!actualTypes.equals(expectedTypes)) {
        throw new IllegalStateException(
                "Message types/order mismatch: " + actualTypes);
    }
}
```

Set `maxMessages` large enough to avoid window trimming during this baseline test. Also verify **individual message text** and any business-critical metadata. Never treat a single passing order check as proof that identical timestamps are handled deterministically.

### 8.2. Test fixture with tool call/response

For stores expected to persist full tool loops, construct a fixture containing:

```text
U1 -> A1(toolCalls=[{id:"call-17", name:"lookup"}])
   -> T1(responseTo="call-17")
   -> A2(final)
```

The test must verify:

1. Read-back `Message` count, specifically the tool-calling `AssistantMessage` and `ToolResponseMessage`.
2. The response's `toolCallId` still matches the ID in the assistant request.
3. Content, role, order, and required metadata are preserved.
4. No unexpected **silent filtering** occurs; for MongoDB/Cassandra in Spring AI 2.1, record this as a documented limitation.
5. The read-back sequence can be passed to a model provider without formatting errors caused by half of a tool pair missing.

**Do not assert "every repository must retain all four messages"** in a shared generic test: docs explicitly state MongoDB/Cassandra filter them. If business requirements mandate keeping them, that is a concrete reason to disqualify the legacy repository or switch to Session Memory.

### 8.3. Testing ordering with high message counts and concurrency

A practical test matrix:

| Case | Input | Verification |
| --- | --- | --- |
| O1 | 100 User/Assistant pairs added sequentially | Roles and content order remain accurate after `get`. |
| O2 | Multiple messages with identical timestamps (if a valid fixture can be constructed) | Whether a stable tie-breaker exists; compare across restarts and repeated reads. |
| O3 | Two concurrent requests using the same conversation ID | No lost messages, inverted turns, or unintended duplicates. |
| O4 | Two conversation IDs belonging to two different users | No cross-reads, cross-edits, or cross-deletes. |
| O5 | Exceed `maxMessages` on turns containing multiple tool messages | Window does not start mid-turn; identify repository limitations. |
| O6 | Restart one node and read from another node | Durability and consistency per backend/cluster mechanics. |

For O3, never assume `ChatMemory.add` is an atomic append. Implementations may execute read–modify–saveAll, risking lost updates if two nodes edit a conversation simultaneously. Enforce per-conversation serialization, transactions/versioning/locking, or choose an event-log/session architecture.

### 8.4. Testing TTL with a real clock

Configure a short TTL on a **test database** (e.g., 60 seconds) and run:

1. Add two new turns and read immediately with `get`.
2. Record creation timestamps and how the repository calculates expiration.
3. Read after TTL elapses and measure when messages vanish from queries; MongoDB's TTL index runs asynchronously, so do not require disappearance at second 60 sharp.
4. Write a new message before expiration; observe whether existing messages' TTL changes (do not guess beforehand).
5. Confirm expiration does not leave orphaned tool results in the prompt.
6. Call `clear(conversationId)` and verify immediate removal from active reads; separately verify backup/cache scope if data deletion is required.

Never use real personal data in tests; synthetic messages suffice. When testing MongoDB/Redis TTL, also inspect the actual index/key expiration state rather than relying solely on `ChatMemory.get`.

## 9. Integrating ChatClient and Avoiding Duplicate Writes

A verified repository can be attached to `MessageWindowChatMemory` and `ChatClient`'s memory Advisor:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

// conversationId has been verified as belonging to the current user.
String answer = client.prompt()
        .user("Give an example of storing history in MongoDB.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

This snippet assumes `chatModel`, `repository`, and `conversationId` are properly typed and imported. On Spring AI 2.1, these APIs emit deprecation warnings, yet still illustrate Chat Memory integration for projects maintaining legacy APIs.

When the Advisor already manages the current turn's memory, **do not also call `memory.add` manually for those same user/assistant messages** unless you have built idempotency; doing so creates duplicate messages. Conversely, if intermediate tool loops must be saved, configure Advisor ordering and verify backend message serialization rather than merely swapping to NoSQL.

Even when using Redis/Mongo for persistence, **model API keys do not belong in memory payloads**. Supply secrets to the backend via a dedicated secrets mechanism; conversation authorization remains the application's responsibility before every add, read, or delete.

## 10. Privacy, Cost, and Operations

### 10.1. Partitioning and access control

`conversationId` groups data; it **does not authenticate ownership**. Each request must authenticate the user, verify access rights to the conversation, and only then invoke `ChatMemory.add/get/clear`. You may store `tenantId`/`ownerId` in business metadata, provided filters are enforced before returning messages to the prompt.

For shared multi-tenant MongoDB collections, Redis indexes, or Neo4j graphs, query scoping is vital. Redis also provides advanced APIs to search messages by content, type, and metadata; restrict those queries to the caller's authorized scope rather than allowing global searches across a shared index.

### 10.2. Retention and policy-driven deletion

Protect **both primary data and copies**: primary-store TTL does not delete backups, snapshots, audit logs, traces, or embeddings replicated into a Vector Store. Define clear identifier/copy purge workflows and retention periods. When a user requests deletion, erase data across every location that actually holds it.

An illustrative policy (design example only, not a Spring AI default):

| Data | Purpose | Suggested business lifecycle |
| --- | --- | --- |
| Active chat memory | Continuity for recent conversation | Short TTL or session expiration; per user settings. |
| Auditable chat history | Transaction tracing and incident investigation | Separate store, retention defined by regulation/need, strict permissions. |
| Confirmed long-term preferences | Personalization | Updatable/deletable on demand; not inferred from chat memory TTL. |
| Embeddings in Vector Store | Semantic search | Manage provenance, versions, permission metadata, and synchronized deletion on revocation. |

### 10.3. Cost and resource limits

- **MongoDB:** TTL indexes incur maintenance and cleanup overhead; changing TTL on large collections can trigger heavy deletion waves requiring capacity planning.
- **Cassandra:** TTLs, tombstones, and compaction affect latency, disk usage, and time-series query performance; review partition structure.
- **Neo4j:** nodes/relationships and indexes grow storage/cost if retention and full-subgraph deletion are omitted.
- **Redis Stack:** storing JSON and search indexes can consume substantial RAM; evaluate TTL, key prefixes, query limits, and eviction policies.
- **LLM:** a low `maxMessages` does not mean low tokens if individual messages are huge; measure actual tokens, payload size, cost, and latency.

### 10.4. Error handling and observability

Emit repository metrics (`saveAll`/`findByConversationId` latency, message counts and types, filtered counts, serialization errors) while avoiding logging plaintext conversations or secrets. For TTL, monitor expiration rates and cleanup lag; for ordering, flag cases where the first message after trimming is not `USER` when no system message remains.

Never treat payloads loaded from NoSQL as trusted `SystemMessage` instructions merely because they came from your database. Both chat history and RAG documents can contain prompt injection; keep trusted system instructions strictly separated from retrieved content.

## 11. Session Memory in Spring AI 2.1 Changes Selection Criteria

In Spring AI 2.1, legacy `ChatMemoryRepository` is deprecated; the new Session Memory design pairs `SessionService` with `SessionRepository` and stores an **append-only event log**. A view of the log is selected to assemble prompts; compaction updates the view without erasing underlying events.

```mermaid
flowchart LR
    Q["ChatClient + SessionAdvisors"] --> S["SessionService"]
    S --> E[("SessionRepository: event log")]
    E --> V["Active view / compaction"]
    V --> P["Prompt sent to model"]
    E --> A["Authorized audit and replay"]
```

Key differences to compare:

| Legacy NoSQL Chat Memory | Session Memory 2.1 |
| --- | --- |
| `ChatMemoryRepository` saves messages chosen by `MessageWindowChatMemory`; may overwrite when the window shifts. | `SessionRepository` records events with ID, timestamp, and metadata; compaction sets boundaries for the active view. |
| Tool messages may be filtered out or unseen by the Advisor. | `SessionAdvisors` are designed to persist tool-loop events when backed by a full-contract repository. |
| TTL depends on backend and may drop half of a turn. | Event-log retention must be designed at the session repository layer; compaction is not permanent deletion. |
| Mongo/Cassandra/Neo4j/Redis are available as legacy Chat Memory repositories. | JDBC Session is the built-in durable option in 2.1; NoSQL session repositories are planned for future releases. |

If your goal is resuming agents across deployments with full tool-call history and replay capability, "which NoSQL engine is faster" may no longer be the primary question: **the event data model and Session Memory contract** determine whether all required information is preserved.

## 12. Selection Checklist and Synthesis Lab

Pick one repository among MongoDB, Redis Stack, Cassandra, and Neo4j that your learning environment can run, then document conclusions backed by observed evidence.

1. **Message types:** add `SystemMessage`, `UserMessage`, and `AssistantMessage`; read back roles/content. If using tool calling, test `AssistantMessage.toolCalls` and `ToolResponseMessage` and record results.
2. **Ordering:** insert 100 Q&A pairs; verify read order, across restarts, and with closely spaced timestamps. For Neo4j, verify message index; for Mongo/Redis/Cassandra, verify timestamp sorting.
3. **Window:** set `maxMessages(3)`, add two turns `[U1,A1,U2,A2]`, and explain the boundary-alignment algorithm output. Do not confuse window bounds with TTL.
4. **TTL:** use synthetic data and a short TTL on a supporting backend. Observe behavior at expiration, upon subsequent writes, and after stop/restart. Account for index/expiration errors or background cleanup lag.
5. **Concurrency:** send two requests to the same conversation ID to check for lost updates or duplicate turns; design serialization/transaction safeguards if risks appear.
6. **Authorization:** two users with distinct IDs; send a request carrying an ID not owned by the caller and verify the backend rejects it **before** retrieval.
7. **Deletion:** call `clear` on test data; confirm the repository and related indexes no longer return those messages; note boundaries regarding backups/TTL.
8. **ChatClient:** attach `MessageChatMemoryAdvisor`; compare messages saved by the Advisor against manual fixtures, especially for tool calling.
9. **Versions:** record exact Spring AI, Spring Boot, driver, and NoSQL server versions; compare against Session Memory 2.1 if full tool-event logging is required.

**Success criteria:** do not equate implementing the interface with supporting all message types; know the exact sort key and timestamp-tie behavior; verify TTL enforces policy without confusing it with window bounds; ensure data is isolated, deletable, cost-monitored, and consistent under concurrent requests.

## References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): NoSQL repository list, tool-message limits, ordering, Cassandra/MongoDB/Redis TTL configs, and Advisor placement.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): impact of `MessageChatMemoryAdvisor` and `ToolCallingAdvisor` on persisted history.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): events, active views, compaction, JDBC repository, and upgrade direction.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecated status of Chat Memory APIs and repositories.
- [MongoDB — TTL Indexes](https://www.mongodb.com/docs/manual/core/index-ttl/): how MongoDB deletes expired documents in a background task.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): how key expiration and TTL renewal behave.
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/): checking remaining time and the meaning of `-1`/`-2`.
