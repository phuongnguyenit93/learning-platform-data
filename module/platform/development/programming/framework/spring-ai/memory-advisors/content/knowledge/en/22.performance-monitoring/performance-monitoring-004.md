# Optimizing Indexes, Connections, and Queries by Conversation ID

## 1. Learning Objectives

A multi-user chatbot can respond slowly even when the language model itself is operating normally. Before each turn, the application must load history for the right `conversationId`; after receiving a reply, it must persist the messages. As conversations grow, **looking up by conversation ID**, **preserving message order**, and **managing backend connections** can become bottlenecks for latency, cost, and consistency.

In the **SPRING_AI_MEMORY_ADVISORS** module, **Performance and Monitoring** chapter, this lesson focuses on optimizing three layers: **indexes**, **connections**, and **queries by conversation ID**. You will learn to:

1. Separate `ChatMemoryRepository` latency from LLM, RAG, tool, and HTTP latencies.
2. Understand the JDBC composite index `(conversation_id, sequence_id)`, read `EXPLAIN` output, and avoid duplicate indexes.
3. Size HikariCP for multi-pod workloads; distinguish pool wait from query execution time.
4. Choose query strategies and window sizes that never corrupt roles, ordering, or turn boundaries.
5. Compare indexing/TTL in Redis, MongoDB, Neo4j, Cassandra, and Vector Store metadata filters.
6. Use Micrometer to observe read/write latency without logging sensitive content or creating high-cardinality metrics.
7. Design benchmarks, define SLOs, detect lost updates, and evaluate an upgrade path to Session Memory.

**Version note:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` apply to the Spring AI 1.1.x/2.0.x line; starting in **Spring AI 2.1.0** they are marked *deprecated* and slated for removal in 3.0.0. New projects should prefer **Session Memory 2.1.0+**. This lesson still covers JDBC Chat Memory because many systems currently run it, while clearly distinguishing the Session JDBC schema near the end.

## 2. Where Do Memory Queries Sit in a ChatClient Turn?

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant M as ChatModel
    U->>C: Question + valid conversationId
    C->>A: Request
    A->>R: findByConversationId(id)
    R-->>A: Ordered messages
    A->>M: Prompt + history
    M-->>A: Assistant response
    A->>R: saveAll(id, new snapshot)
    R-->>A: Commit or error
    A-->>C: Response
    C-->>U: Answer
```

This is a **conceptual model** and does not dictate identical write timing across every version, tool loop, or streaming path. Legacy `MessageWindowChatMemory` can perform an extra read during `add`, because it must load the existing snapshot before trimming the window and saving it back.

| Stage | Slowness Symptom | Appropriate Measurement |
| --- | --- | --- |
| Conversation authorization check | User–conversation mapping query does table scan | Mapping table DB query plan, authorization timer |
| Reading history | Missing index, many rows, deserializing large text | Repository read P50/P95/P99, rows/bytes |
| Waiting for connection | Pool exhausted, pending requests queued | Hikari pending/acquire/timeout |
| Prompt assembly | Many messages, excessive tokens | Message count, token estimator, CPU |
| ChatModel | Slow provider/model, many model rounds | Model latency, token usage, tool-call count |
| Writing history | Large snapshot, multi-row delete/insert, or lock contention | Repository write P95, transaction/lock wait |
| Vector/RAG | Unsuitable embeddings, ANN, or metadata filters | Vector search latency and retrieval recall |

**Do not optimize off total HTTP latency and guess that the database is slow.** If the model takes 2 seconds and repository reads take 5 ms, changing the storage backend will not noticeably improve UX. Conversely, if Hikari waits 800 ms for a connection before reading history, upgrading the model will not help.

## 3. Query Contract by `conversationId`

The legacy `ChatMemoryRepository` API has four operations:

```java
List<Message> history =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, messages);
repository.deleteByConversationId(conversationId);

List<String> ids = repository.findConversationIds();
```

`saveAll` **replaces the entire message snapshot of the conversation**, rather than appending a single message. `findByConversationId` must return messages belonging to the **exact ID**, in proper conversational order. Never call `findConversationIds()` and manually filter IDs just to load one conversation's history: listing all IDs becomes expensive as data grows.

Sample SQL representing a JDBC Chat Memory read (exact SQL depends on database dialect):

```sql
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :conversation_id
ORDER BY sequence_id ASC;
```

Use **bind parameters** via `JdbcTemplate`/prepared statements instead of string concatenation from HTTP requests. Never scan the whole table to find one ID, and never use similarity search when the requirement is **exact history restoration**.

### Why Must the Index Key Include Both ID and Order?

A composite B-tree index `(conversation_id, sequence_id)` matches:

```text
WHERE conversation_id = 'C42'
ORDER BY sequence_id ASC

Locate C42 records
   -> scan in ascending sequence_id order
   -> return messages oldest to newest
```

Indexing only `sequence_id` usually cannot isolate a specific conversation among millions of messages. Indexing only `conversation_id` may still force a sort step. Actual effectiveness depends on ID selectivity, row count, database statistics, and data page sizes.

**Spring AI JDBC Chat Memory from 2.0 onward already includes a composite index** named `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX`. Do not add a duplicate index on the same column pair just because you see that query. Extra indexes increase disk usage, write amplification, and maintenance overhead.

## 4. JDBC: Verify Schema and Indexes Instead of Guessing

`JdbcChatMemoryRepository` supports multiple databases via dedicated dialects. Starting in Spring AI **2.0**, the `sequence_id` column was added to `SPRING_AI_CHAT_MEMORY` for deterministic message ordering; the `timestamp` column remains to record creation time. Previously, some databases lacked sub-second timestamp resolution sufficient to order multiple messages within the same second.

On **PostgreSQL in a test environment**, inspect existing indexes:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND lower(tablename) = 'spring_ai_chat_memory'
ORDER BY indexname;
```

If the table resides in another schema, replace `current_schema()` with the actual schema name. Expected output includes an index on `conversation_id` and `sequence_id`. For legacy schemas created under Spring AI 1.x, column/index migrations must run before starting the new version; never assume the application starter will automatically upgrade production tables.

### Example PostgreSQL Migration from Spring AI 2.0 Upgrade Notes

```sql
-- Only for LEGACY schemas that have been inventoried, backed up, and approved.
ALTER TABLE SPRING_AI_CHAT_MEMORY ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS m
SET sequence_id = o.seq
FROM ordered AS o
WHERE m.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
```

**This is not an idempotent script to run blindly across every database.** Verify whether the column/index already exists, check for duplicate timestamps, assess DDL/backfill volume, and prepare rollback steps. On very large tables, plan online/concurrent index creation based on your DB and live load.

If your organization uses Flyway/Liquibase, example configuration:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`initialize-schema: never` tells Spring AI **not to auto-create the schema**; migrations must run beforehand. The default `embedded` mode initializes only on supported embedded database types.

## 5. Reading `EXPLAIN` and Checking Real Queries

Using representative test data on PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-042'
ORDER BY sequence_id ASC;
```

Watch these key signals:

- `Index Scan`/`Bitmap Scan`/`Seq Scan`: which access path did the planner actually choose?
- `actual rows` vs. estimated rows: do table statistics reflect actual data distribution?
- `Buffers: shared hit/read`: how much data came from cache versus storage reads?
- `Sort` and sort duration: is the index avoiding an extra sort?
- `actual time`: is there a major gap between small conversations and very large "hot" conversations?

**Do not treat every `Seq Scan` as a bug**: on tiny tables, sequential scans can be optimal. Measure on datasets with realistic conversation/row counts and compare plans before and after changes rather than forcing `Index Scan` at all costs.

`EXPLAIN ANALYZE` **actually executes the query**; run it only in authorized measurement environments. Never use real user data for demos, and never test `DELETE/UPDATE` in production via `EXPLAIN ANALYZE` without strict change controls.

### The `LIMIT` Mistake That Silently Loses Context

**Semantically wrong example when wanting a recent window**:

```sql
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :id
ORDER BY sequence_id ASC
LIMIT 10;
```

This query returns the **10 oldest messages**, not the 10 newest. If building a custom read-only repository optimized for recent history, you might use `ORDER BY sequence_id DESC LIMIT n` and re-sort ascending **before assembling the prompt**. However, you must still preserve `SystemMessage`, turn boundaries, and tool-call/tool-result pairs; never alter built-in repository SQL while ignoring its contract.

## 6. Indexes Do Not Eliminate Snapshot Write Costs

`MessageWindowChatMemory` does not simply read and append a single row. It manages the window via this logic:

```text
old = repository.findByConversationId(id)
next = addAndTrimByWindow(old, newMessages)
repository.saveAll(id, next)
```

`addAndTrimByWindow` is **pseudocode**. Because `saveAll` replaces the snapshot, writes can re-serialize and re-save many older messages. Under some JDBC dialects, snapshot replacement triggers extra deletes/inserts, transaction logs, and index updates.

| Design | Performance Risk | Mitigation |
| --- | --- | --- |
| `maxMessages` too large | Repeated reading/writing of many rows/bytes, growing prompt tokens | Pick an appropriate window; separate full transcripts |
| Messages with huge tool JSON | High I/O, serialize/deserialize cost, and tokens | Cap payloads; store full artifacts in a business store |
| Heavy concurrent writes to same ID | Lock contention, last-writer-wins | Serialize per conversation or use versioning/CAS |
| Controller reads history, advisor reads again | Double I/O, potentially inconsistent snapshots | Measure at SPI; eliminate redundant reads |
| Hacking `saveAll` into an append | Duplicate messages accumulate in snapshot every turn | Honor the contract or migrate to Session event log |
| Small window needed alongside full audit | Window evicts older messages | Store audit/transcript separately or use Session Memory |

**`maxMessages(10)` is not a 10-turn or 10,000-token limit.** Even one giant message can blow the model budget. Database optimization must go hand in hand with controlling tokens and prompt payload sizes.

## 7. JDBC Connection Pools: Do Not Raise Sizes Blindly

In Spring Boot, HikariCP is typically selected when the corresponding starter is present. `JdbcChatMemoryRepository` uses `DataSource`; the pool supplies connections for database I/O.

**Illustrative configuration, not pre-tuned defaults for every environment**:

```yaml
spring:
  datasource:
    hikari:
      pool-name: chat-memory-pool
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 3000
      max-lifetime: 1800000
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

Hikari's `connection-timeout` and `max-lifetime` are in **milliseconds**. Usernames, passwords, and JDBC URLs must come from external secure configuration; never hardcode credentials in docs, source code, or logs.

### Calculating Total Cluster Connections

```text
potentialAppConnections
    = podCount × maximumPoolSizePerPod

databaseConnectionBudget
    >= potentialAppConnections
       + batchJobs
       + otherServices
       + admin/backup reserves
```

For example, with 4 pods and `maximum-pool-size=12` per pod, the app can open up to **48 connections**. If the DB only has 60 spare connections after reserves, raising the pool to 50/pod pushes demand to 200 and worsens slowness/timeouts.

**Never hold a DB transaction or row lock across a multi-second LLM call** just to manage memory. Return connections to the pool right after short database operations; avoid race-prevention designs that pin connections while waiting on model providers.

### Measuring the Right Symptom

Spring Boot Actuator/Micrometer provides `jdbc.connections.*` and `hikaricp.*` metrics when the `DataSource`/pool is supported:

| Metric | Question Answered |
| --- | --- |
| `jdbc.connections.active` | How many connections are currently leased? |
| `jdbc.connections.idle` | How many connections are free? |
| `jdbc.connections.max` | What is the pool maximum? |
| `hikaricp.connections.pending` | How many threads/requests are waiting for a connection? |
| `hikaricp.connections.acquire` | How long does acquiring a connection take? |
| `hikaricp.connections.timeout` | How many pool wait timeouts occurred? |

Names, tags, and units may vary by Spring Boot/Hikari/Micrometer version; inspect `/actuator/metrics` directly before building dashboards. If pending requests rise alongside high DB CPU and slow scans, **optimize SQL/indexes first** before resizing the pool. If many connections sit idle while overall `ChatClient` latency is high, the bottleneck is likely the ChatModel or tools.

## 8. Adding Micrometer to ChatMemoryRepository

To obtain metrics independent of the LLM, wrap `ChatMemoryRepository` with a decorator timing each operation, **without recording message content or conversation IDs as metric tags**.

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

### Java Example: Timing read/save/delete/list

```java
package com.example.memorymonitoring;

import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class TimedChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String storeType;

    public TimedChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String storeType) {
        this.delegate = delegate;
        this.registry = registry;
        this.storeType = storeType;
    }

    private <T> T measured(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.get();
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.chat.memory.repository")
                    .description("Chat memory repository I/O duration")
                    .tag("operation", operation)
                    .tag("store", storeType)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }

    @Override
    public List<Message> findByConversationId(String id) {
        return measured("read",
                () -> delegate.findByConversationId(id));
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        measured("save", () -> {
            delegate.saveAll(id, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String id) {
        measured("delete", () -> {
            delegate.deleteByConversationId(id);
            return null;
        });
    }

    @Override
    public List<String> findConversationIds() {
        return measured("list_ids", delegate::findConversationIds);
    }
}
```

`storeType` holds only bounded values like `jdbc`, `redis`, `neo4j`, or `inmemory`. **Never attach `conversationId`, user IDs, raw SQL, prompts, or message text as metric tags**: doing so leaks data and causes cardinality explosion.

This is an **application decorator**; when configuring Spring Boot, expose a single `ChatMemoryRepository` bean consumed by `MessageWindowChatMemory` rather than declaring both an auto-configured repository and an unqualified wrapper that cause ambiguous beans or circular dependencies. If your runtime already provides adequate instrumentation, use it instead of double-wrapping.

To record message counts per read (without logging text):

```java
List<Message> loaded = repository.findByConversationId(memoryKey);

io.micrometer.core.instrument.DistributionSummary
        .builder("app.chat.memory.messages.read")
        .description("Messages returned per repository read")
        .register(registry)
        .record(loaded.size());
```

A `Timer` around the repository captures pool wait, query execution, and deserialization together. Pair it with SQL metrics/query plans to pinpoint which factor caused slowness; one aggregate timer alone does not isolate root cause.

## 9. Secure Querying by Conversation ID: Data Scoping and Authorization

`conversationId` is a **partition key**, not an access token. Query optimization must never bypass verifying that the caller is authorized to read that conversation.

```mermaid
flowchart TD
    R["Request + publicConversationId"] --> A["Authenticate tenant and subject"]
    A --> O["Verify owner in business table"]
    O --> K["Internal memoryKey"]
    K --> M["ChatMemory.get(memoryKey)"]
    M --> C["ChatClient + Memory Advisor"]
```

The mapping table below is an **application design**, not a built-in Spring AI table:

```sql
CREATE TABLE app_conversation_registry (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_id VARCHAR(80) NOT NULL,
    memory_key VARCHAR(160) NOT NULL UNIQUE,
    PRIMARY KEY (tenant_id, owner_subject, public_id)
);
```

Server-side lookups can use the primary key:

```sql
SELECT memory_key
FROM app_conversation_registry
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND public_id = :requested_id;
```

`trusted_tenant`/`trusted_subject` come from server-side authentication; `requested_id` sent by the client **never proves ownership by itself**. Given a unique `memoryKey`, the stock repository only needs to query `conversation_id = memoryKey`. Do not add a `tenant_id` predicate directly onto `SPRING_AI_CHAT_MEMORY` if the stock schema **lacks that column**.

For list/export/delete/reset actions, still enforce authorization independently. Never fetch all `findConversationIds()` and filter permissions on the client.

## 10. Caching: Bad Optimizations Cause Stale Context or Cross-User Leaks

A cache can cut query latency yet break correctness if not synchronized with `saveAll` and `deleteByConversationId`.

| Error-Prone "Optimization" | Consequence | Right Approach |
| --- | --- | --- |
| Caching under shared `"default"` key | Cross-user history leakage | Key by verified tenant/owner/conversation |
| Long-TTL history caching | Next turn misses just-committed turn | Invalidate/update on every save/clear, or skip cache |
| Unsynchronized per-pod local cache | Two pods see different snapshots | Distributed invalidation or no local cache |
| Controller reads history, advisor reads again | Double I/O, potentially two versions | Eliminate redundant reads; measure at repository |
| `LIMIT 10` after `ORDER BY ASC` | Retrieves oldest messages instead of newest | If custom-reading, fetch newest and re-sort by role/turn |
| Adding duplicate of existing index | Higher write cost and disk usage | Inspect index catalog and query plans first |

For a chatbot where each question tightly depends on the immediately preceding message, **reading accurately from a well-indexed repository** is often simpler and safer than caching entire conversations. If caching is mandatory, enforce versioning and cross-pod invalidation.

## 11. Redis: Indexes, TTL, and Query Limits

Spring AI 2.x's `RedisChatMemoryRepository` uses **Redis Stack** (RedisJSON and Redis Query Engine), storing JSON messages and maintaining a search index—not merely a simple `GET/SET` map.

Example properties:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            index-name: chat-memory-idx
            key-prefix: chat-memory:
            time-to-live: 24h
            initialize-schema: true
            max-messages-per-conversation: 1000
```

Items to verify:

- Was the index created successfully with the right prefix and searchable metadata fields?
- Does querying by `conversationId` still use the index efficiently as message volume grows?
- `max-messages-per-conversation` is a **repository read limit**, not equivalent to `MessageWindowChatMemory.maxMessages`.
- `time-to-live` expires data **by elapsed time**, unlike message-count window trimming; do not set a short TTL just to lower latency if the product requires retaining history.
- Benchmark Redis eviction, persistence, HA, and client connections in practice; low latency does not guarantee durability.

`RedisChatMemoryRepository` and its auto-configuration are deprecated as of Spring AI 2.1.0. Before investing heavily in tuning legacy Redis indexes, evaluate the Session Memory migration path.

## 12. MongoDB, Neo4j, and Cassandra: Backend-Specific Optimization

| Backend | Related Mechanism / Index | What to Watch |
| --- | --- | --- |
| **MongoDB** | Collection `ai_chat_memory`; `create-indices=true` creates indexes on `conversationId`/`timestamp` and TTL when configured | Defaults to `create-indices=false`; setting `ttl` alone is insufficient without an existing TTL index |
| **Neo4j** | Repository ensures indexes on conversation ID and message index; valid custom labels also get indexed | Inspect query plans with Neo4j tools; avoid arbitrary duplicate graph indexes |
| **Cassandra** | Time-series schema; reads messages by conversation in chronological order; TTL | Design partitions carefully, avoid cluster-wide scans, watch hot partitions/tombstones |
| **JDBC** | `(conversation_id, sequence_id)` and datasource pool | Missing schema migrations, pool contention, or huge snapshots |

MongoDB example:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 30d
```

`create-indices=true` can alter indexes/TTL at startup; review migration procedures and production impact. In legacy MongoDB/Cassandra Chat Memory implementations, **tool-call messages and `ToolResponseMessage` may be filtered out on save**, so a benchmark showing "fast queries" alone is insufficient.

Do not use PostgreSQL's `EXPLAIN (ANALYZE, BUFFERS)` SQL syntax for Neo4j, MongoDB, or Cassandra; use each backend's native profiler and validate against the same synthetic dataset.

## 13. Vector Store by conversationId: Metadata Filters Are Not Chat Memory B-Trees

`VectorStoreChatMemoryAdvisor` retrieves semantically similar `Document`s by `conversationId` rather than loading an ordered `Message` list. It generally requires the vector backend to support filtering on `conversationId` metadata; some engines only filter declared or indexed fields.

| Need | Appropriate Mechanism | Performance & Security Notes |
| --- | --- | --- |
| "Re-read the previous sentence in conversation X" | Chat Memory / Session Memory | Exact key and role/order |
| "Recall preferences mentioned long ago" | Semantic Vector Store | Embeddings + tenant/owner/conversation metadata filter |
| "Find technical guide documentation" | RAG + Vector Store | Source/version/ACL + nearest-neighbor |
| "Fetch current learning progress" | Business API/DB | Query by authenticated user |

Example **application-indexed** semantic memory retrieval with tenant/owner metadata:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> retrieveMyMemories(
        VectorStore store,
        String trustedTenant,
        String trustedOwner,
        String authorizedConversationId,
        String query) {

    var b = new FilterExpressionBuilder();
    var scope = b.and(
            b.and(
                    b.eq("tenantId", trustedTenant),
                    b.eq("ownerSubject", trustedOwner)),
            b.eq("conversationId", authorizedConversationId))
            .build();

    return store.similaritySearch(SearchRequest.builder()
            .query(query)
            .topK(4)
            .similarityThreshold(0.70d)
            .filterExpression(scope)
            .build());
}
```

`tenantId` and `ownerSubject` in this example are **application-attached Document metadata**, not automatically present in Documents generated by the built-in `VectorStoreChatMemoryAdvisor`. Never drop the filter and hope the model avoids leaking another tenant's content. Retrieval evaluation must cover **recall, authorization, and provenance**, not merely P95 latency.

`topK(4)` limits returned Documents, **not** tokens or embedding cost. Individual Documents can still be very long. With large models, cost and latency are frequently driven by prompt tokens, index size, and metadata filter efficiency.

## 14. Proper Benchmarking: Metrics, Load, and Acceptance Criteria

A benchmark requires a synthetic dataset and clear measurement rules. Consider generating 10,000 conversations across these profiles:

- Most have 4–20 messages; a few "hot" conversations hold 100–500 messages.
- Short payloads 100–300 bytes, medium 2–4 KiB, large 32–64 KiB.
- Two synthetic tenants with multiple conversations per user to test isolation.
- Read-heavy, write-heavy, concurrent same-ID, and concurrent different-ID workloads.
- Warm-up phase; keep identical CPU/DB/pool/index settings when comparing.

| Test Workload | Illustrative Share | Metrics to Capture |
| --- | ---: | --- |
| Read by existing ID | 60% | P50/P95/P99, rows/bytes, query plan |
| `saveAll` snapshot | 25% | Write P95, lock wait, I/O |
| Cold/new ID | 10% | First read, insert, cache |
| Delete/reset | 5% | Delete latency and index impact |

**Percentages above are examples**, not universal chatbot distributions. Ramp concurrency under control (1, 10, 50, 100…), tracking successful throughput, error rate, pool wait, and DB CPU/IOPS. If overall throughput differs significantly, comparing P95 directly can be misleading.

### Hypothetical Report for Reading Practice, Not a Real Benchmark

| Metric | Hypothetical Baseline | Hypothetical Post-Optimization |
| --- | ---: | ---: |
| Repository read P95 | 85 ms | 19 ms |
| Repository write P95 | 115 ms | 79 ms |
| Hikari acquire P95 | 35 ms | 5 ms |
| DB CPU | 76% | 51% |
| Wrong conversation/lost messages | Zero allowed | Zero allowed |

Never claim a "4× speedup" without proving queries/row counts/connection plans under identical load, data, and environment. Optimization **must never compromise authorization or consistency**.

A sample SLO such as "repository read P95 under 30 ms" only makes sense as an organizational target for a specific workload/infrastructure. Monitor P99, write failures, and lost/reordered messages alongside P95.

## 15. Concurrency: Fast Indexes Do Not Prevent Lost Updates

Legacy `MessageWindowChatMemory` typically executes `findByConversationId → process → saveAll`. Two concurrent requests for the same ID can read the same stale snapshot and overwrite each other:

```text
S0 = [U0,A0]
Request R1 reads S0      Request R2 reads S0
R1 writes S0+[U1,A1]     R2 writes S0+[U2,A2]
=> Final repository may only retain U2/A2.
```

This is a **lost update**, not a missing index problem. A transaction wrapping one `saveAll` does not span the full read–LLM call–write cycle. Larger connection pools do not serialize turns within the same conversation either.

Mitigation approaches:

1. **Single-flight per memory key**: only one active turn per conversation while other conversations run in parallel.
2. **Key-partitioned queues** across multiple pods; requires idempotency and retry handling.
3. **Custom data-layer CAS/versioning**: detect stale snapshots, reject, or regenerate against updated history.
4. **Session Memory** using an append-only event log avoids overwriting whole snapshots, though turn coordination is still needed if R2 depends on R1.

Avoid holding row locks/connections across multi-second LLM calls. When streaming, locking only around `Flux` creation is insufficient because the publisher executes when a subscriber attaches.

## 16. Spring AI 2.1.0+: Optimizing Session Memory Queries

**Session Memory** stores events in an **append-only** event log, builds an `active view` on demand, and uses `SessionRepository`. The JDBC Session Repository schema differs from legacy Chat Memory:

| Table | Purpose |
| --- | --- |
| `AI_SESSION` | Session ID, creation/expiration timestamps, JSON metadata, and `event_version` |
| `AI_SESSION_EVENT` | Events with DB-assigned `seq`, event/message type, content, and payload |
| `AI_SESSION_INDEX` | Indexed metadata attributes, including principal name by default |

Key indexes:

- `(session_id, seq)` supports ordered event reads and recent `lastN` slices.
- `(session_id, event_type, seq)` speeds up locating compaction boundaries.
- `AI_SESSION_INDEX` backs `findByMetadata` for declared indexed attributes without full JSON scans.
- `event_version` supports `appendEvents(..., expectedVersion)`, preventing two compaction/boundary updates against the same version.

Example Session JDBC configuration (with schema managed by migrations):

```yaml
spring:
  ai:
    session:
      time-to-live: 60d
      repository:
        jdbc:
          initialize-schema: never
          indexed-attributes:
            - app.courseId
```

`app.courseId` is **application-defined metadata**; index it only if you genuinely query by that field and the data is safe to index. Spring AI indexes `SessionAttributes.PRINCIPAL_NAME` automatically. Do not blindly index every metadata key when unneeded.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`chatModel`, `sessionService`, and `authorizedSessionId` must be configured and authorized by the application. JDBC Session Repository can retrieve windows using `ORDER BY seq DESC LIMIT` and restore full turn boundaries via indexes instead of rewriting snapshots like legacy Chat Memory.

**Do not migrate data simply by renaming `SPRING_AI_CHAT_MEMORY` to `AI_SESSION_EVENT`.** Schemas and semantics differ; migration requires exporting data, converting it into proper `SessionEvent`s, validating, and preparing rollback. Session Memory does not automatically enforce authentication nor eliminate the need to monitor DB/pool latency.

## 17. Common Pitfalls, Tests, and Exercises

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Slow reads as conversations grow | Missing/wrong index, stale planner stats | `pg_indexes`, `EXPLAIN`, row estimates |
| Messages out of order | Missing `sequence_id` or wrong `ORDER BY` | Test ordering across restarts/migrations |
| High Hikari pending count | Small pool, slow queries, transactions holding connections | JDBC/DB metrics, lock duration |
| Raising pool spikes DB CPU | Too many concurrent queries | Calculate `pods × pool`; optimize SQL first |
| Mongo TTL not expiring records | Missing TTL index | `create-indices` and index catalog |
| Redis returns fewer messages | TTL or `max-messages-per-conversation` | Check policy and actual stored rows |
| Slow Neo4j scans | Index/label mismatch with query | Graph profiler and schema |
| Slow or mis-scoped vector search | Incorrect metadata filter/index | Verify backend filters before LLM call |
| Two requests succeed but one turn disappears | `saveAll` lost update | Test concurrent same-ID calls, queues/CAS |
| One user sees another's history | Shared ID, broken cache, missing ACL | Run cross-tenant tests before memory retrieval |

### Exercise 1 — Inspecting Indexes and Query Plans

Create tables/test data using the exact Spring AI BOM and verify the `(conversation_id, sequence_id)` index. Run `EXPLAIN (ANALYZE, BUFFERS)` for a low-message ID and a "hot" ID, recording actual rows, buffers, and execution time. Explain why `Seq Scan` is sometimes a reasonable choice on small tables.

### Exercise 2 — Sizing Multi-Pod Connection Pools

Given 5 pods each with `maximum-pool-size=16`, compute peak app connection demand (80), plus batch jobs and admin reserves. Propose how to reduce pool wait by optimizing queries/indexes before enlarging the pool.

### Exercise 3 — Adding Metrics Without Sensitive Data

Wrap a test repository with `TimedChatMemoryRepository`, invoke read/save/delete, and simulate an error. Verify `operation`, `store`, and `outcome` tags appear with zero `conversationId`/user IDs in metrics.

### Exercise 4 — Testing Security While Optimizing Caches

Create two tenants sharing the same synthetic public ID but distinct internal memory keys. Cache/authorization filters must never mix messages; inspect retrieved records directly before calling the LLM.

### Exercise 5 — Comparing Chat Memory and Session Memory

In a test environment, compare `MessageWindowChatMemory.maxMessages(12)` against Session JDBC window/active views. Measure query P95, messages/events read, post-restart durability, tool transcripts, and concurrent same-ID behavior. Never pick an option purely on speed at the expense of correctness.

### Go/No-Go Checklist

- [ ] Schema and indexes match the running **version/dialect**, with no duplicate indexes.
- [ ] Queries by ID preserve roles/ordering and never scan across unrelated conversations.
- [ ] Query plans inspected on representative datasets, with P50/P95/P99 baselines recorded.
- [ ] Pool sized across **total pod count**, leaving DB connection headroom.
- [ ] Metrics separate repository, pool, model, RAG, and tools.
- [ ] Zero metric labels contain conversation IDs, user IDs, or sensitive content.
- [ ] Conversation ownership verified before reading/writing/deleting memory.
- [ ] TTL and metadata indexes verified for Redis/Mongo/Neo4j/Vector Store.
- [ ] Tested for concurrency, restarts, multi-pod setups, and required message types.
- [ ] Message/token windows preserve conversational continuity without unbounded cost growth.
- [ ] Evaluated Session Memory and dedicated migration if running Spring AI 2.1.0+.

## 18. Conclusion and References

**Optimizing conversation memory is not just adding indexes or cranking up connections.** Real efficiency comes from querying by an **authorized conversation ID**, leveraging **indexes aligned with filter and sort columns**, sizing pools for **aggregate cluster load**, measuring read/write latency explicitly, and avoiding shortcuts that drop history or leak user data. With Spring AI 2.1.0+, Session Memory introduces an append-only event log and dedicated indexes; measurement, access control, and consistency remain mandatory.

Official references:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repositories, conversation IDs, and deprecation.
- [Spring AI — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): JDBC, Redis, MongoDB, Neo4j, and Cassandra; schemas/indexes/TTL.
- [Spring AI — Upgrading to 2.0](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): `sequence_id`, `conversation_id` indexing, and migration.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION_EVENT`, `AI_SESSION_INDEX`, indexes on `session_id` and `seq`.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, Session Advisors.
- [Spring Boot — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): `DataSource`, connection pools, and HikariCP.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `jdbc.connections` and `hikaricp`.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filters, embeddings, and `similaritySearch`.
