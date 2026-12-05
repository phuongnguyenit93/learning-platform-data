# Choosing JDBC, Cassandra, Neo4j, MongoDB, or Redis by Requirement

> **Chapter:** NoSQL Storage  
> **Scope:** Spring AI Memory Advisors — selecting a `ChatMemoryRepository` backend in a multi-turn application using `ChatClient`, `ChatMemory`, and Advisors. The goal is choosing based on **data, workload, durability, access control, cost, and operability** rather than technology buzzwords.

## Lesson Objectives

Once a chatbot leaves the demo environment, you must decide where conversation history is stored. JDBC, Cassandra, Neo4j, MongoDB, and Redis can all fit into a Spring AI architecture, but they do not share the same characteristics. A system serving a few thousand conversations differs from one handling millions of chats across regions; a conversation requiring multi-year retention differs from session memory expiring after a few hours.

After this lesson, you will be able to:

1. Explain the role of `ChatMemoryRepository` and its boundary with `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`.
2. Compare JDBC, Cassandra, Neo4j, MongoDB, and Redis by access pattern, durability, scalability, consistency, TTL, and operating cost.
3. Choose a backend using a structured questioning process, articulating both the rationale for the choice and its trade-offs.
4. Understand how swapping repositories affects data, configuration, and testing without automatically solving LLM context-window limits.
5. Design tests for save/read/delete, restarts, concurrency, authorization, retention, and data migration before production rollout.

**Version note:** examples below use Spring AI's abstractions and API style featuring `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. Do not assume every Spring AI version provides starters, repository implementations, or identical auto-configuration for all five backends. When applying these patterns, verify dependencies, APIs, schemas, and docs for your exact version; if an adapter is missing, build or integrate a tested adapter.

## 1. Choosing the Right Backend Is Choosing for Which Layer?

Before selecting a database, answer **what** the application actually wants to **store**.

```mermaid
flowchart LR
    U["User + question"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory: policy"]
    M <--> R["ChatMemoryRepository"]
    R --> DB[("JDBC / Cassandra / Neo4j / MongoDB / Redis")]
    C --> L["ChatModel / LLM"]
    X["Documents / semantic memory"] --> V[("Vector Store")]
    V -. "Retrieve when needed" .-> C
    T["Business transcript / audit"] --> TDB[("Separate store if needed")]
```

| Layer | Question to answer | Scope |
| --- | --- | --- |
| `ChatMemoryRepository` | **Where are messages saved and read?** | Retrieval by conversation ID; persistence mechanics depend on backend/adapter |
| `ChatMemory` | **Which messages remain in conversation memory?** | `add/get/clear` and policies, e.g., a message-count window |
| Memory Advisor | **When is history loaded into the prompt and memory updated?** | Orchestration inside the `ChatClient` pipeline |
| `VectorStore` | **Which past snippets relate to the current question?** | Embeddings and semantic retrieval; distinct from fetching history by ID |
| Separate transcript / audit store | **Which events must be kept long-term for lookup and auditing?** | Complete business data permitted for retention, under its own retention and ACLs |

A repository using Cassandra or JDBC can still be wrapped by the same `MessageWindowChatMemory.maxMessages(10)` policy. Switching databases does not automatically make the model remember 100 turns, because memory may only retain 10 **messages**. Nor is there any guarantee that messages evicted by the window remain in that repository.

**Three concepts that must stay separate:**

- **Persistence:** data survives restarts and can be recovered.
- **Memory window:** the set of messages eligible to be kept and injected into subsequent turns' context.
- **Full transcript:** complete history per business policy; if required, design and operate a dedicated data source for that purpose.

## 2. Quick Comparison of the Five Options

| Backend | Best suited when | Strengths to leverage | Details to scrutinize |
| --- | --- | --- | --- |
| **JDBC / RDBMS** | App already uses PostgreSQL, MySQL, or another RDBMS; moderate-to-high load needing transactions and familiar ops tooling | SQL, indexes, backups, transactions, and clear migration workflows | Very high write load, update contention, connection pooling, Spring AI schema/serializer |
| **Cassandra** | High write volume, large datasets distributed across nodes/regions, access patterns keyed by conversation ID | Horizontal scaling, distributed writes, TTL, and tunable consistency | Partition and clustering key design, hot partitions, tombstones, ordered reads, cluster operations |
| **Neo4j** | Product genuinely needs to query relationships among users, conversations, topics, and entities | Relationship queries and graph path traversals | Graph overhead for linear history, cardinality, indexes, ordered queries, adapter compatibility |
| **MongoDB** | System already uses a document DB, messages carry evolving metadata, and access fits documents | Flexible schema, indexes, document queries, multiple scaling options | Document-per-message vs. document-per-conversation design, large documents, topology-dependent transactions/consistency |
| **Redis** | Short-lived session memory needing fast access and clear TTL, where durability trade-offs are accepted/managed | Low latency, data structures, and built-in expiration | Eviction policies, persistence/replication config, RAM cost, data loss during failover/reset, ordering guarantees |

This is a **design orientation**, not an absolute performance ranking. Performance depends on schema, `ChatMemoryRepository` adapter, real payloads, infrastructure configuration, and concurrency. For instance, a well-indexed PostgreSQL instance can serve many chat sessions, whereas Cassandra with a poorly designed partition can be slow and hard to operate.

### 2.1. Quick situational rules of thumb

- **Already have an RDBMS and no proven message-storage bottleneck:** start with JDBC to reuse familiar infrastructure.
- **Extreme distributed write volume and existing Cassandra operational expertise:** evaluate Cassandra, design keys carefully, and test consistency first.
- **Core requirement is querying entity relationship networks:** evaluate Neo4j; do not adopt a graph database merely because the feature is called "memory".
- **App already runs MongoDB and messages carry flexible metadata:** MongoDB is a reasonable candidate if the adapter and storage layout pass readback verification.
- **History is short-lived, needing high speed and simple TTL:** Redis fits well if durability/eviction settings match product commitments.

## 3. Eight Selection Criteria Before Picking Technology

Do not start by asking "which NoSQL database is fastest?". Frame requirements using the table below and attach measurable targets to each criterion.

| Criterion | Clarifying question | Example requirement |
| --- | --- | --- |
| **Durability** | How many chat turns can acceptably be lost after a failure? | Zero confirmed turns lost; or sessions can be recreated |
| **Retention** | How long must data live and how is it deleted? | Sessions auto-expire after 24 hours; transcripts follow a separate policy |
| **Access pattern** | Mostly fetching full history by ID, latest window, or complex searches? | `get(conversationId)` fetches messages in order |
| **Scale** | How many active conversations, turns/sec, and bytes per message? | Estimate peak p95 read/write throughput |
| **Consistency** | Must two concurrent requests for the same ID execute in strict order? | No dropped turns or duplicate writes after retries |
| **Partitioning & security** | Are there tenants, multiple users, data residency, or erasure rights? | One user cannot read another user's history |
| **Data characteristics** | Text only, or metadata, tool calls, images, audio? | Must preserve all required fields across serialize/readback |
| **Operations and cost** | Which engines does the team know how to run, and what is the backup/monitoring budget? | Use existing RDBMS, or a managed service with clear SLOs |

### 3.1. Estimating throughput before choosing

A rough estimation model:

```text
New messages created/day
  ≈ active conversations/day
    × Q&A turns/conversation
    × messages stored/turn

Message volume/day
  ≈ new messages created/day
    × average serialized size

Actual storage
  = payload + index + replication + backup + metadata + overhead
```

For example, assuming 50,000 conversations/day, 8 turns each, with 2 messages usually stored per turn: roughly **800,000 messages/day** before counting tool messages or other sources. If each serialized message averages 2 KiB, new payload data is around 1.6 GiB/day, **excluding** indexes, replication, backups, and history trimming policies. This is a planning estimate, not a real performance or capacity benchmark of any backend.

Applications using `MessageWindowChatMemory` may replace or trim stored message sets, so **created message count does not equal retained message count**. Measure the write path of your actual implementation before forecasting long-term storage.

## 4. JDBC: A Sensible Default for Many Spring Boot Apps

JDBC works with relational databases. In Spring Boot, it is often the easiest option to manage when the team already has datasource wiring, connection pools, migrations, backups, and query monitoring.

**Best suited when:** chatbot scale does not yet require distributing a massive history store, the app already uses an RDBMS, and durability plus clear data governance are needed.

**Strengths:**

1. Easy integration into existing SQL-based Spring Boot infrastructure.
2. Mature tooling for transactions, backup/restore, and schema migrations.
3. Easy to join or pair with application-level conversation ownership tables.
4. Indexes can be tuned for common query keys where the schema/implementation allows.

**Limits to test:** read–modify–write contention when many turns hit one conversation, connection pool contention, table partitioning, long histories, hard-to-serialize text/tools/media, and repository format changes across Spring AI upgrades.

A relational database does not understand "LLM context" on its own; it only returns what the `ChatMemoryRepository` implementation saved. RDBMS transactions also do not automatically cover external `ChatModel` calls outside the database.

### When JDBC is a strong fit

An internal Q&A system with 2,000 users whose Spring Boot backend already uses PostgreSQL and needs recent messages to survive restarts. Until load measurements show a bottleneck, using the same SQL infrastructure for the repository reduces operational overhead and risk.

Never conclude a NoSQL backend is automatically better simply because the application uses AI.

## 5. Cassandra: Prioritizing Heavy Write Workloads and Distribution

Cassandra is a distributed wide-column database typically considered when write volume is massive, horizontal scaling is required, and access patterns follow predefined keys.

**Best suited when:** the product generates huge message volume, sustained heavy writes, distributed infrastructure, and the team can design partitions, monitor nodes/replicas, and operate Cassandra.

Conversation history design requires thinking through:

- **Partition key:** typically grouped by conversation identifier and, in multi-tenant systems, namespaced to avoid collisions. Never trust unverified conversation IDs to bypass authorization.
- **Clustering/order:** defines how messages sort by time or sequence number; timestamps at identical resolution may not form a unique sort key.
- **Partition size:** a very long conversation or a "shared conversation" can create oversized/hot partitions. Time bucketing may be necessary if required by the app.
- **Tombstones and TTL:** deleting or expiring many messages can impact read/compaction performance; must be benchmarked.
- **Consistency level:** select read/write levels matching consistency requirements, replica count, and latency; do not assume every Cassandra setup is strongly consistent.
- **Mutation semantics:** verify how the adapter updates message sets when the window shifts; do not assume `saveAll` is append-only.

**Conceptual design example** (not a Spring AI starter's schema):

```text
partition key: (tenant_id, conversation_id, bucket)
clustering key: (sequence_number)
columns: message_type, payload, created_at, version

Primary query:
  Fetch messages for a conversation in exact order.
Primary mutation:
  Write new turn and handle messages leaving the window.
```

The exact structure must match the adapter's contract and your read/write patterns. Systems requiring fast whole-conversation deletion or strong multi-partition transactions must carefully assess Cassandra's costs and limits.

**Do not choose Cassandra out of fear that SQL "won't scale"** without load metrics, growth forecasts, and real operational readiness.

## 6. Neo4j: When Relationships Are Core to the Product

Neo4j is a graph database. It fits problems requiring queries across **relationships** among users, conversations, events, entities, topics, or knowledge sources.

Example relationships for a learning assistant:

```mermaid
flowchart LR
    U["Learner A"] -->|HAS_CONVERSATION| C["Conversation 42"]
    C -->|HAS_MESSAGE| M1["Message 1"]
    C -->|HAS_MESSAGE| M2["Message 2"]
    M2 -->|MENTIONS| T["Spring AI"]
    T -->|RELATED_TO| B["ChatMemory"]
    U -->|PREFERS| J["Java examples"]
```

This diagram is an illustrative business model, **not the guaranteed internal storage layout of the Spring AI Neo4j repository**.

**Best suited when:** queries ask things like "which topics studied by the user led to the current lesson?", "which entities link across multiple conversations?", or "which relationships among users, projects, topics, and events must be traversed?".

If the requirement is merely `get(conversationId)` to retrieve the last 10 messages, a graph rarely offers a clear advantage over simpler repositories. A system using Neo4j for a knowledge graph can still store chat history in JDBC/Redis if separating responsibilities is beneficial.

**Evaluate carefully:** traversal cost, ordered history queries, indexes/constraints, node/edge growth cardinality, relationship-level authorization, and how the `ChatMemoryRepository` adapter reconstructs messages with exact roles.

Do not conflate Neo4j with `VectorStore`. Graph relationships and embedding similarity search are separate mechanisms; vector capabilities in one product release do not replace the memory repository contract.

## 7. MongoDB: Flexible When Metadata/Messages Fit Documents

MongoDB is often considered when an application already uses a document database, needs flexible document structures, or stores messages with evolving metadata fields.

**Best suited when:** the team operates MongoDB, wants to store messages alongside metadata in documents, and queries primarily by conversation ID, timestamp, or indexed attributes.

Two **application-level modeling** styles:

| Style | Idea | Trade-offs |
| --- | --- | --- |
| **One document per message** | Each record holds conversation ID, sequence, role, and payload | Easy to append turns and index by ID/sequence; queries read multiple documents |
| **One document per conversation** | History sits in a message array inside one document | Convenient single read, but document grows, hits size caps, and suffers write contention |

MongoDB imposes a size limit on a single BSON document; therefore, stuffing an unbounded conversation into one document is risky. **Inspect the actual storage layout of your Spring AI adapter** rather than inferring it from these two conceptual designs.

Questions to answer:

1. Does the adapter preserve role, text, metadata, and tool/media references across serialization?
2. Are appropriate indexes defined for conversation ID and message ordering?
3. Can concurrent updates to one conversation cause lost updates?
4. Which records do TTL/retention policies apply to, and does deleting by conversation clean up completely?
5. Where are multi-document transactions needed, and does your topology support them?

**A flexible schema does not grant permission to store unbounded or ungoverned data.** You still need payload versioning, migrations, size limits, and backward-compatibility tests on older data.

## 8. Redis: Fast Session Memory Requiring Explicit Durability Commitments

Redis suits data requiring low read latency and explicit lifetimes, especially when managing **short-lived conversation memory** or when the stack already uses Redis for transient data.

**Best suited when:** conversations can expire, access traffic is high, TTL or fast caching is needed, and the business explicitly accepts/manages data loss or eviction risks.

Decisions required upfront:

- **Persistence:** Redis offers disk persistence modes depending on configuration, but never assume every setup guarantees zero data loss after failures.
- **Eviction:** when memory fills up, eviction policies may drop keys even if the app never called `clear`; deployment policies must match retention commitments.
- **TTL:** keys can expire after inactivity; TTL is not equivalent to a 10-message window. Sliding expiration (resetting TTL on each turn) may be needed depending on requirements.
- **Replicas/failover:** check how much data survives node failures or failovers; replication does not automatically replace backups and durability policies.
- **Ordering/concurrency:** multiple requests to the same conversation need rules to prevent overwrites or interleaved turns.
- **RAM cost:** data size and Redis structure overhead directly drive infrastructure cost.

Policy example:

```text
Customer support app while browsing products
- Each conversation lives at most 24 hours since last activity.
- No guarantee to use this history as an audit record.
- Users are notified that the session will expire.
- Information needing longer retention lives in a dedicated business system.
```

This is a strong case for Redis. If a system must never lose any confirmed turn, do not make Redis the sole store simply because it is fast; rigorously evaluate persistence config, recovery strategy, and data guarantees.

## 9. Practical Decision Tree

```mermaid
flowchart TD
    A["Have workload data and ops targets?"] -->|No| A1["Measure workload, retention, RPO/RTO, cost"]
    A -->|Yes| B{"Only need history by ID?"}
    B -->|Yes| C{"Existing RDBMS meets SLO?"}
    C -->|Yes| J["Evaluate JDBC first"]
    C -->|No| D{"Very high writes, distributed, Cassandra ops skills?"}
    D -->|Yes| CA["Evaluate Cassandra"]
    D -->|No| E{"Already using MongoDB & data fits documents?"}
    E -->|Yes| MO["Evaluate MongoDB"]
    E -->|No| F{"Short sessions, clear TTL, data loss acceptable?"}
    F -->|Yes| RE["Evaluate Redis"]
    F -->|No| J
    B -->|No| G{"Need entity/complex relationship queries?"}
    G -->|Yes| NE["Evaluate Neo4j or supplementary graph store"]
    G -->|No| H["Re-examine problem: search, vector, audit, or media?"]
```

This tree produces a **shortlist of candidates**, not an automated database selector. Before finalizing, verify the Spring AI adapter, real payloads, consistency, backup/restore capability, security, and total cost of ownership.

### 9.1. When to use multiple data stores?

A system might combine:

- JDBC for conversation history and ownership records.
- Redis for short-lived cache/sessions with TTL.
- Neo4j for a knowledge graph or entity relationships.
- Vector Store for semantic memory.
- Object storage for images/audio; an audit store for compliance records.

Use a multi-store architecture only when each store has a **clear purpose and lifecycle**. Adding databases adds synchronization, authorization, backup, deletion, and error-handling complexity. Do not adopt all five just because five options exist.

## 10. Spring AI Example: Keep the API, Swap the Repository Implementation

The Spring AI example below uses interfaces only to avoid coupling business logic to a backend. **The project must configure exactly one compatible `ChatMemoryRepository` bean**, supplied by a starter or backend configuration.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

If Spring Boot auto-configuration already registers a repository or `ChatClient`, inspect active beans to avoid duplicates or ambiguity about which implementation runs. Choose adapters through dependencies and configuration matching your **Spring AI version**, rather than hardcoding guessed repository class names.

The service calling the model does not need to know whether the repository is JDBC or MongoDB:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class StudyAssistant {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    StudyAssistant(ChatClient chatClient, ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    String ask(String currentUserId, String conversationId, String question) {
        access.requireOwner(currentUserId, conversationId);

        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Example application-layer contract, NOT a Spring AI interface.
interface ConversationAccess {
    void requireOwner(String userId, String conversationId);
}
```

In a real system, `currentUserId` must come from a server-verified authenticated identity. Never let the client pick `userId` or `tenantId` to bypass authorization checks. Conversation IDs should be unique within an appropriate scope and bound to their owner in an authorization store.

**Swapping repositories ≠ swapping memory policies:** keeping `MessageWindowChatMemory.maxMessages(12)` enforces that same policy. To retain all messages long-term, design a separate transcript store or appropriate memory policy; switching databases will not solve this on its own.

### 10.1. Why keep backend parameters out of the service?

`StudyAssistant` only needs `conversationId` and access verification. It should not know about Redis keys, Cassandra partitions, MongoDB collections, or Neo4j relationships. Those belong to the adapter/repository and infrastructure layers. This separation lets you experiment with and swap backends without rewriting conversation logic everywhere.

Still, **changing backends remains a major data change**. Verify save/read/delete semantics, message ordering, transactions, serializers, message types, monitoring, permissions, and configuration before switching in production.

## 11. Three Cross-Cutting Problems No Backend Solves Automatically

### 11.1. Ordering and consistency under concurrent requests

Example of two requests hitting the same conversation:

```text
T1: read history [U1, A1]
T2: read history [U1, A1]
T1: generate answer A2 for U2
T2: generate answer A3 for U3 without seeing U2/A2
T1: write memory
T2: write memory
```

JDBC, Cassandra, Neo4j, MongoDB, and Redis each offer their own concurrency primitives, yet **no backend automatically guarantees single-threaded LLM reasoning order**. If the business requires strict ordering, serialize requests per conversation or implement versioning/optimistic locking and safe retries.

This is even more critical when `ChatMemory` performs read–modify–write over a bounded message set. Test adapter behavior under real concurrency rather than extrapolating from marketing claims about "high availability" or "atomic".

### 11.2. Failures between model call and repository write

The LLM responds, then the repository write fails: the user receives an answer, yet the next turn lacks history. A local database transaction cannot roll back an answer already generated by an external model.

Mitigation may require:

1. A `turnId`/idempotency key per turn.
2. Explicit states: processing, response generated, persisted successfully, or needs reconciliation.
3. Safe retries for persistence without duplicating messages.
4. Error observability and testing under backend timeouts/failovers.
5. Clear policies when streaming aborts mid-response.

In tool-calling flows, never blindly replay side-effecting tools just to reconstruct history. Separate business events from message memory.

### 11.3. Conversation ID is not an access permit

A user who knows or guesses another user's `conversationId` must not be allowed to read that data. The backend must verify authorization **before** calling `ChatMemory.get/add/clear` or passing the ID to an Advisor. In multi-tenant systems, filters on vector stores and media stores must likewise rely on backend-verified identity.

A repository may key records solely by ID without storing complete ownership metadata. In that case, maintain separate ownership tables/rules. Never rely on prompting the LLM "do not reveal other users' data" after unauthorized data has already been retrieved.

## 12. TTL, Conversation Window, Retention, and Erasure Rights

These four mechanisms are easily confused:

| Mechanism | Purpose | Example |
| --- | --- | --- |
| **TTL** | Expire records/keys after a time interval | Redis key lives 24 hours; Cassandra row has configured TTL |
| **Memory window** | Keep only the most recent messages per policy | `MessageWindowChatMemory.maxMessages(12)` |
| **Retention** | Policy governing how long data may/must be kept | Purge transcripts and events after approved period |
| **Right to erasure** | Authorized user requests deletion of data within their scope | `ChatMemory.clear(id)` plus purging related copies |

TTL has no awareness of whether a message is valuable to the model; the memory window has no awareness of legal expiration. A system with repository TTL but no process to purge vector indexes, media, and backups has an incomplete data lifecycle.

To remember long-term preferences outside the window, use a governed preference store or semantic retrieval via `VectorStore`. Even so, that data still requires clear provenance, ownership, updates, and deletion.

### 12.1. Complex message types

Some conversations involve assistant tool calls, tool responses, images, audio, or custom metadata. Repository adapters may not preserve every field or store raw media across all versions.

When evaluating any backend, test **serialize → save → readback → restart → readback** for every message type you actually use. For large media, object storage paired with references and separate access controls is typically needed. Do not assume that because MongoDB stores JSON, Neo4j stores properties, or Redis stores strings, every Spring AI payload will round-trip intact.

## 13. Testing Before Committing to a Technology

Build a test suite executing the **exact same sample data and workload** across candidate backends. Comparisons are unfair if each backend is tested with different connection counts, replication settings, retention periods, or queries.

| Test group | Scenario | PASS criteria |
| --- | --- | --- |
| Basic read/write | Create conversation, add user/assistant messages, read back | Matching ID, role, text, order |
| After restart | Write, restart service, and reconnect to backend | Data intact per durability commitment |
| Window | Send turns exceeding `maxMessages` | Accurate retain/trim behavior, not confused with TTL |
| Concurrency | Two requests on same ID, multiple distinct IDs | System detects/controls order skew and lost updates |
| Access isolation | A attempts to read/delete B's ID | Rejected before retrieval |
| Special payloads | Tool messages, metadata, media references | Mark supported only if readback is complete |
| Retention/deletion | Delete a conversation and related copies | No unauthorized post-delete reads; proper audit/confirmation |
| Failover | Node/connection fails mid-call | App handles failure without claiming unpersisted data was saved |
| Performance | Realistic read/write load, many conversations, bursts | p95/p99 latency, throughput, and cost meet SLO |
| Migration | Read data written by older version/adapter | No loss of roles, ordering, or required fields |

When measuring, log non-sensitive metrics: turn count, sizes, latency, errors, message counts. Avoid logging verbatim prompts, histories, access keys, or personal data.

### 13.1. Hands-on Lab A — JDBC and Redis

Build a demo chatbot with 2 conversations A/B of 6 turns each. Run the same operations on JDBC and Redis matching your project version:

1. Read back each ID after every turn and verify histories never mix.
2. Restart and verify data against persistence settings.
3. Test Redis TTL in an isolated environment; distinguish key expiration from window limits.
4. Record latency, retained message count, and failure behaviors.

**Success criteria:** base your decision on storage requirements and observed evidence; do not generalize that Redis "always loses data" or JDBC "is always slower".

### 13.2. Hands-on Lab B — MongoDB and metadata-rich payloads

Create `UserMessage` instances carrying sample provenance metadata, run chat turns, and read back through the repository adapter. Inspect which fields survive restarts. Inspect the document/schema and indexes created by the adapter using appropriate admin tools.

**Success criteria:** understand serializer coverage and avoid confusing custom-designed documents with the repository's actual schema.

### 13.3. Hands-on Lab C — Cassandra under write load

Use multiple distinct conversation IDs alongside one conversation ID receiving very high turn volume. Measure latency when one conversation becomes a hotspot; observe partitions, ordering, and records after policy trimming. Test environment-appropriate consistency levels, then simulate an unavailable node.

**Success criteria:** explain the impact of partition design and consistency rather than comparing aggregate throughput alone.

### 13.4. Hands-on Lab D — Neo4j and genuine relationship needs

Build a small dataset of users, conversations, topics, and related lessons. Run two queries: fetching recent messages by ID and finding connection paths across topics. Compare how necessary a graph is for each problem.

**Success criteria:** identify which query benefits from a graph and which remains linear history retrieval; if using the memory adapter, test exact message readback.

### 13.5. Hands-on Lab E — Backend failure handling

Simulate a backend disconnect right after the model produces a response. Observe what the API returns, which messages committed, and the impact on the next turn. Add application-layer idempotency/retries if the product requires zero lost or duplicated turns.

**Success criteria:** clearly delineate what the backend handles versus what the application must resolve.

## 14. Safe Backend Migration Plan

Once a system holds live user data, switching from JDBC to MongoDB or Redis to Cassandra takes more than swapping a dependency:

1. **Freeze the data contract:** IDs, roles, content, metadata, ordering, message types, window policy, TTL, and ownership.
2. **Prepare new adapter/schema:** check the exact version's `ChatMemoryRepository` API, indexes, partitions, migrations, and schema initialization.
3. **Verify data transfer:** export/import in order, deduplicate via ID/sequence, reconcile counts and checksums or required fields.
4. **Verify permissions:** ensure every ID stays bound to the right owner and tenant; prevent new keys from colliding.
5. **Diff validation:** the same conversation must return matching history from both sources, accounting for TTL and ordering differences.
6. **Phased traffic cutover:** prepare rollback plans, monitoring metrics, backups, and an appropriate migration window.
7. **Decommission old backend cleanly:** handle data retention/erasure, protect backups, and release associated resources.

Dual writes can be considered during migration, yet introduce the risk that one store succeeds while the other fails. Establish reconciliation, idempotency, and a clear source of truth—never assume two stores stay in sync simply because both receive requests.

## 15. Common Misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| "NoSQL is always faster than JDBC." | Depends on queries, schema, load, indexes, resources, and deployment. Benchmark fairly |
| "Cassandra scales horizontally, so hot conversations don't matter." | Very large/hot partitions still create bottlenecks and hurt compaction/reads |
| "Neo4j is the default choice for AI memory." | Graphs shine when queries require relationships; lookup by ID rarely needs a graph |
| "MongoDB's flexible schema means zero limits." | Document size caps, index needs, concurrency, migrations, and serializers still apply |
| "Redis stores in RAM, so it is never durable." | Persistence modes exist; actual guarantees depend on config, failover, and backups |
| "Redis has TTL, so no memory policy is needed." | Time-based TTL differs from message-count `maxMessages` |
| "JDBC saves everything, so we have a full transcript." | Memory policies and write paths may drop/trim messages; a repository is not automatically a full audit store |
| "Changing repositories makes the model remember more." | How Advisors select/inject context, token budgets, and memory policies still govern recall |
| "Having the conversation ID means access is authorized." | Backend authentication and authorization checks are still mandatory |
| "Database backups suffice to restore multimodal chat." | Raw media, vector indexes, and business events may reside in separate stores |
| "Database transactions make the whole chat turn atomic." | Model calls, tools, and repositories do not naturally participate in one distributed transaction |

## 16. Self-Check Questions

1. How do the responsibilities of `ChatMemoryRepository` differ from `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`?
2. For an app already using PostgreSQL without performance bottlenecks, why is JDBC usually a sensible starting point?
3. Which access patterns and partition keys make Cassandra suitable—or vulnerable to an oversized conversation?
4. What strengths does Neo4j offer for relationship queries, and why might they not help when only fetching the last 10 messages?
5. What are the trade-offs between the two MongoDB message layouts (one document per message vs. one per conversation)?
6. Which Redis settings affect TTL, data loss risk, and recovery capability?
7. Why does `maxMessages(12)` not equate to storing 12 turns or 12,000 tokens?
8. Why does switching databases not guarantee all tool responses, images, and audio are persisted intact?
9. When two concurrent requests hit the same conversation ID, how must the repository coordinate with application policies?
10. Why should LLM-facing history be separated from long-term business transcripts or audit logs?
11. What test suite would you design to compare two candidate backends under the same workload?
12. When migrating a live backend, how do you minimize lost messages, ordering drift, and tenant leaks?

**Key takeaway:** choose **JDBC** when relational infrastructure meets requirements and keeps operations simple; consider **Cassandra** for heavy distributed writes with proper key design; **Neo4j** when relationship queries are central; **MongoDB** when data and infrastructure fit documents; and **Redis** for fast sessions with TTL and explicit durability commitments. Whichever backend you pick, maintain the `ChatMemoryRepository` – `ChatMemory` – Advisor boundaries, protect conversation IDs via ownership checks, measure retrieval quality, cap tokens/costs, and test readback, failures, and concurrency before going to production.
