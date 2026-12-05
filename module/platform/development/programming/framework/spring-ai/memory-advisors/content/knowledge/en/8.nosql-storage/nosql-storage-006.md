# Configuring Connections, Schemas, or Indexes per Storage Engine

## 1. Context and Objectives

In a Spring AI application, a user might send "I am learning Java 21", and in the next turn ask "Give me examples matching my version". For the assistant to understand context, the application must save and retrieve messages for the **exact conversation**. When many users chat concurrently or the application runs across multiple instances, keeping messages only in RAM no longer satisfies persistence across restarts.

The **NoSQL Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module focuses on connecting `ChatMemoryRepository` to different storage backends and preparing **collections, tables, graph structures, or search indexes** according to each engine's characteristics. The core foundation of the module remains managing conversation context via `ChatMemory`, `ChatMemoryRepository`, Advisors, and `ChatClient`; bounding message windows, combining semantic memory with a Vector Store, and controlling privacy, cost, and consistency.

After this lesson, you will be able to:

1. Distinguish the responsibilities of `ChatMemory`, the repository, and the actual NoSQL service.
2. Select a **Chat Memory Repository starter** for MongoDB, Redis, Cassandra, or Neo4j.
3. Configure connection properties in the right **namespace**, specifically distinguishing `spring.data.mongodb.*`, `spring.cassandra.*`, `spring.neo4j.*`, and `spring.ai.chat.memory.repository.redis.*`.
4. Explain when you need a **collection**, **TTL index**, **CQL table**, **Neo4j index**, or **Redis Search index**, avoiding a one-size-fits-all initialization mindset across databases.
5. Verify whether the application reads/writes the right `conversationId` and retrieves messages after a restart.
6. Recognize practical risks: TTL, sensitive content, tenant filtering, message ordering, concurrency, and tool-message persistence capabilities.

> **Version note:** The repository examples in this lesson describe the **Chat Memory API** of Spring AI 2.0/2.1. Spring AI **2.1.0** documentation marks `ChatMemory`, `MessageChatMemoryAdvisor`, and the JDBC/Cassandra/MongoDB/Neo4j/Redis repositories as *deprecated*, scheduled for removal in **3.0.0**. **Session Memory** is the replacement path; in the 2.1.0 docs, the JDBC Session Repository is available while corresponding NoSQL session stores are planned. Do not assume a legacy NoSQL Chat Memory dependency automatically turns into a Session Repository.

## 2. Architecture: Repository vs. Context Retention Strategy

`ChatMemory` provides operations such as `add(conversationId, messages)`, `get(conversationId)`, and `clear(conversationId)`. A common implementation, `MessageWindowChatMemory`, decides how many recent messages to keep. `ChatMemoryRepository` is the component that communicates with the database.

```mermaid
flowchart TD
    USER["Learner"] --> CLIENT["ChatClient"]
    CLIENT --> ADV["MessageChatMemoryAdvisor"]
    ADV <-->|"get / add by conversationId"| MEM["MessageWindowChatMemory"]
    MEM <-->|"saveAll / findByConversationId / delete"| REPO["ChatMemoryRepository"]
    REPO --> MONGO[("MongoDB: collection + indexes")]
    REPO --> REDIS[("Redis Stack: JSON + search index")]
    REPO --> CASS[("Cassandra: keyspace + CQL table")]
    REPO --> NEO[("Neo4j: nodes + relationships + indexes")]
    ADV --> MODEL["ChatModel / LLM"]
    MODEL --> ADV
    ADV --> CLIENT
    CLIENT --> USER
```

The NoSQL branches in the diagram are **alternatives**: a typical demo application chooses **one** repository as its Chat Memory store rather than running all four simultaneously to auto-sync the same conversation.

| Layer | Primary decision | Do not confuse with |
| --- | --- | --- |
| `ChatClient` + `MessageChatMemoryAdvisor` | Which messages are passed to the model before a call and recorded afterward. | Database configuration or authorization mechanism. |
| `MessageWindowChatMemory` | Policy for keeping messages in the window, e.g. `maxMessages(10)`. | Full historical audit log. |
| `ChatMemoryRepository` | How messages are read, written, and deleted by `conversationId`. | Semantic strategy for selecting prompt information. |
| NoSQL Database | Connectivity, durable storage, data model, indexes, TTL, backups. | Guarantee that the model remembers or answers every detail accurately. |
| Vector Store | Stores embeddings and retrieves by similarity. | Ordered chat memory store by message sequence. |

**Important distinction:** MongoDB/Redis/Cassandra/Neo4j acting as a **Chat Memory Repository** store **messages**. A Vector Store running on MongoDB, Redis, or Neo4j stores **embeddings and documents for semantic search**. Sharing the same database technology does not mean sharing the same schema, indexes, or API. `VectorStoreChatMemoryAdvisor` can supplement semantic retrieval, but it does not create, modify, or replace the chat memory collections/indexes covered in this lesson.

## 3. Comparison of Four Spring AI-Supported Storage Engines

| Storage engine | Repository / starter | Physical data | Primary initialization / index | Expiration configuration |
| --- | --- | --- | --- | --- |
| **MongoDB** | `MongoChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-mongodb` | Collection `ai_chat_memory`, message documents | Creates collection if missing; creates indexes when `create-indices` is configured | `spring.ai.chat.memory.repository.mongo.ttl` in **seconds**; inspect the TTL index. |
| **Redis Stack** | `RedisChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-redis` | RedisJSON documents, key prefix, and Redis Search index | Auto-creates **search index** when `initialize-schema=true` | `spring.ai.chat.memory.repository.redis.time-to-live` such as `24h`, `30d`. |
| **Cassandra** | `CassandraChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-cassandra` | Keyspace + CQL table `ai_chat_memory` (default) in time-series form | Supports table creation at startup; requires keyspace and CQL permissions | `spring.ai.chat.memory.cassandra.time-to-live`; TTL on Cassandra records. |
| **Neo4j** | `Neo4jChatMemoryRepository` / `spring-ai-starter-model-chat-memory-repository-neo4j` | Conversation and message nodes, graph relationships | Repository ensures indexes for conversation ID and message index | No standard Chat Memory TTL property like Mongo/Redis in the official config table. |

**Cosmos DB** has an **external** Chat Memory Repository module maintained by the Azure Cosmos DB team. Do not assume its properties or schema mirror the MongoDB starter in Spring AI core. When choosing Cosmos DB, use that integration's own documentation and check compatible versions.

Default details can change between Spring AI/Spring Boot versions. Examples below assume a **consistent dependency set managed by a unified Spring AI BOM** and illustrate configurations for a development database. For production, align database naming, permissions, TLS, retention, and schema deployment tools with organizational policies.

## 4. Common Preparation for All Examples

### 4.1. Selecting one starter

For Maven, each case uses the following dependency. **Add only the starter for your chosen engine**, unless the app intentionally deploys multiple repositories and selects beans explicitly with `@Qualifier`:

```xml
<!-- Choose ONE of the four dependencies below for the exercise. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-mongodb</artifactId>
</dependency>

<!-- Redis Stack:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-redis</artifactId>
</dependency>
-->

<!-- Cassandra:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-cassandra</artifactId>
</dependency>
-->

<!-- Neo4j:
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-neo4j</artifactId>
</dependency>
-->
```

The snippet shows **artifact coordinates**, not a complete `pom.xml`. Dependency management, Spring Boot parent, Java version, and the model starter (if calling an LLM) must align with your project's Spring AI version. To run a demo without an LLM, only the repository bean and `ChatMemory` are required.

### 4.2. Declaring a ChatMemory backed by the configured repository

This common configuration works with any compatible `ChatMemoryRepository` bean created by a starter:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NoSqlMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

The condition is that Spring has **one matching repository bean**. If the classpath contains multiple starters or you manually define multiple repository beans, explicitly select the intended bean with `@Qualifier` and avoid mixing stores.

`maxMessages(10)` caps the **number of messages** in memory that the Advisor retrieves for the model—not 10 turns and not 10 tokens. Prompt cost limits must still account for message sizes, system prompts, RAG content, and expected output.

### 4.3. Direct verification without ChatModel

The Spring Boot program below demonstrates writing two turns and reading them back from the chosen repository:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class NoSqlRoundTripDemo {

    @Bean
    CommandLineRunner checkStorage(ChatMemory memory) {
        return args -> {
            String id = UUID.randomUUID().toString();
            System.out.println("Conversation ID: " + id);

            memory.add(id, List.of(
                    new UserMessage("I am learning Java 21."),
                    new AssistantMessage("I will prioritize Java 21 examples.")
            ));
            memory.add(id, List.of(
                    new UserMessage("Please explain ChatMemoryRepository."),
                    new AssistantMessage("It is the layer that stores and reads messages.")
            ));

            List<Message> messages = memory.get(id);
            System.out.println("Retained messages: " + messages.size());
            for (Message message : messages) {
                System.out.printf("%s: %s%n",
                        message.getMessageType(), message.getText());
            }
        };
    }
}
```

With a properly connected repository, two simple turns, and a sufficiently large window, you will typically observe **4 messages**, ordered USER → ASSISTANT → USER → ASSISTANT. Save the printed ID; to test persistence, restart the application **without wiping the database**, and call `memory.get(savedId)` with that exact old ID. Because the runner above generates a **new ID on every run**, reading back a prior conversation requires modifying the demo or passing the ID via configuration/valid input.

Actual results also depend on TTL expiration, message retention policies, and repository limits. If the result is empty, verify the **exact database, exact ID, index/schema, TTL, and repository type** before blaming the model.

## 5. MongoDB: Connection, Collection, and TTL Index

### 5.1. When to use MongoDB?

`MongoChatMemoryRepository` fits applications already using MongoDB that want to store chat messages as documents, benefiting from fast setup, backups, and attribute queries. Spring AI automatically creates the **`ai_chat_memory`** collection if missing. The repository reads messages in ascending timestamp order.

**Note:** `MongoChatMemoryRepository` does not fully support tool-calling messages. `AssistantMessage` items with tool calls and `ToolResponseMessage` items are filtered out during save according to Spring AI 2.1 docs. Do not rely on this repository as the sole audit source when the product must reconstruct every tool execution loop.

### 5.2. Sample connection configuration

For a Spring Boot app using the `spring.data.mongodb` namespace (e.g. Spring Boot 3.x), configure a **running, accessible** MongoDB instance:

```yaml
spring:
  data:
    mongodb:
      uri: ${MONGODB_URI:mongodb://localhost:27017/spring_ai_learning}
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 86400
```

Here:

- `MONGODB_URI` is the connection URI read from an environment variable; the localhost fallback is for local development only. When using MongoDB Atlas, pass an authenticated TLS URI via environment variables or a secret store.
- `spring.ai.chat.memory.repository.mongo.create-indices=true` allows the repository to create/update indexes on startup; **default is `false`**.
- `ttl: 86400` equals **86,400 seconds = 24 hours**. Per documentation, `ttl: 0` (or unset) disables automatic expiration.
- Spring Boot 4 may change MongoDB configuration namespaces compared to Spring Boot 3; check the **configuration properties of the exact Spring Boot version in use** if connections fail.

**Retention duration is a business decision**, not a universal "24 hours" default for every chatbot. Learning examples set short TTLs for easy observation; real systems must define retention periods, deletion requests, and user retrieval needs.

### 5.3. Inspecting collection and indexes

In `mongosh` connected to the **exact demo database**:

```javascript
use spring_ai_learning

// Verify whether the collection exists.
show collections

// List existing indexes (including TTL if created).
db.ai_chat_memory.getIndexes()

// Inspect documents, limiting output to avoid printing sensitive data.
db.ai_chat_memory.find({}, { _id: 1 }).limit(5)
```

**Do not guess document field names** from other examples: the exact persisted structure is determined by the repository and version. When querying by conversation, inspect a generated test document and use its actual field names; never write production queries based on guesses. The purpose of `getIndexes()` is to verify that indexes actually exist, rather than blindly trusting YAML properties.

MongoDB's TTL index removes documents **asynchronously**, so expired documents may not vanish at the exact configured second. If you change TTL with `create-indices` enabled, Spring AI may **drop and recreate the TTL index**. On large collections, assess the impact and execute via controlled deployment procedures; never tweak TTL directly in production assuming zero index impact.

### 5.4. Common issues

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Cannot create repository bean | Missing starter or missing `MongoTemplate`/connection. | Check dependencies and MongoDB config for the exact Spring Boot version. |
| Expected index missing | `create-indices=false` or user lacks privileges. | Check `getIndexes()` and index creation permissions. |
| Messages vanish after some time | TTL enabled, or memory window evicted older messages. | Inspect TTL index and `maxMessages`. |
| Data missing after app restart | Connected to a different database, using a new ID, or data expired. | Compare masked URI, database name, ID, and TTL. |

## 6. Redis Stack: RedisJSON and Redis Search Index

### 6.1. System requirements

Spring AI's `RedisChatMemoryRepository` uses **Redis Stack**, requiring **Redis Query Engine/Search and RedisJSON**. A barebones key-value Redis server **does not satisfy** all requirements. Spring AI documentation specifies Redis Stack **7.0+** (or a compatible Redis offering with the required capabilities).

The repository stores messages as JSON and creates a **search index** supporting queries by content, message type, time, and metadata. It also provides `AdvancedRedisChatMemoryRepository` for running these queries in addition to standard `ChatMemoryRepository` operations.

### 6.2. Connection configuration

The Redis Chat Memory starter uses its **own namespace** `spring.ai.chat.memory.repository.redis`. Do not configure only `spring.data.redis.*` and assume the Redis Chat Memory repository will inherit host/password automatically.

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            username: ${CHAT_REDIS_USERNAME:default}
            password: ${CHAT_REDIS_PASSWORD:}
            index-name: chat-memory-idx
            key-prefix: 'chat-memory:'
            time-to-live: 24h
            initialize-schema: true
            max-conversation-ids: 1000
            max-messages-per-conversation: 1000
```

Explanation:

- `host`/`port`/`username`/`password` are connection settings. Production requires ACLs, TLS, secrets, and proper network segmentation; specific TLS parameters depend on the client and version in use.
- `index-name` is the **Redis Search index name** (default `chat-memory-idx`). `key-prefix` (default `chat-memory:`) defines the message key namespace. Changing them can make the application **unable to find old data** even though the keys still exist in Redis.
- `time-to-live: 24h` sets the lifetime of keys managed by the repository; when **unset**, no automatic repository TTL expiration applies.
- `initialize-schema: true` (default) creates the Search index if absent. "Schema" here means the **index/field definition for RedisJSON**, not SQL tables.
- `max-conversation-ids` and `max-messages-per-conversation` cap repository read results; they are **different from** `MessageWindowChatMemory.maxMessages` and do not constitute a complete data safety policy.

If local demo Redis has **no authentication**, the sample uses an empty placeholder for `password`; real environments should inject secrets via deployment mechanisms. Never commit credentials or leave real passwords in `application.yml`.

### 6.3. Checking modules and indexes

Once connected to Redis in the target environment, run with `redis-cli`:

```text
MODULE LIST
FT._LIST
FT.INFO chat-memory-idx
SCAN 0 MATCH chat-memory:* COUNT 20
```

`MODULE LIST` verifies that Redis Stack has compatible Search and JSON modules/capabilities; module names may differ on newer Redis versions. `FT.INFO` displays index schema/fields, and `SCAN` inspects a small sample of keys. **Never run `KEYS *` in production** because scanning the entire keyspace can degrade performance.

If `FT.INFO` reports "Unknown Index name", check `initialize-schema`, index name, and ACL permissions. If `FT.*` or `JSON.*` commands do not exist, the Redis server lacks required features. If the Redis Search index exists yet keys have passed TTL, queries return no messages because the data expired.

### 6.4. Custom metadata indexing

Spring AI allows declaring metadata fields for efficient searches across **`tag`**, **`text`**, and **`numeric`** types:

```properties
spring.ai.chat.memory.repository.redis.metadata-fields[0].name=category
spring.ai.chat.memory.repository.redis.metadata-fields[0].type=tag
spring.ai.chat.memory.repository.redis.metadata-fields[1].name=qualityScore
spring.ai.chat.memory.repository.redis.metadata-fields[1].type=numeric
spring.ai.chat.memory.repository.redis.metadata-fields[2].name=topic
spring.ai.chat.memory.repository.redis.metadata-fields[2].type=text
```

Choose:

- **`tag`** for exact-value filtering such as `category=JAVA`.
- **`numeric`** for numeric conditions such as score ranges.
- **`text`** for full-text content matching.

Indexed metadata fields should never arbitrarily hold emails, phone numbers, tokens, or sensitive PII. Changing metadata definitions may require recreating/managing indexes; monitor rebuild time and index creation privileges in production.

`AdvancedRedisChatMemoryRepository` can search messages **across multiple conversations**, such as by type or content. This capability must be protected by authorization and user/tenant filtering at the business layer. Never expose raw global query results directly to any authenticated user.

### 6.5. Distinguishing Redis Chat Memory from Redis Vector Store

Two distinct starters:

```text
spring-ai-starter-model-chat-memory-repository-redis
spring-ai-starter-vector-store-redis
```

The Chat Memory Repository uses JSON and indexes to manage **messages per conversation**; Redis Vector Store uses embeddings/vector indexes to **find documents by similarity**. Installing the first starter does not configure an embedding model or vector index. Installing the second does not replace `ChatMemoryRepository`.

## 7. Cassandra: Keyspace, CQL Table, and TTL

### 7.1. Storage model

`CassandraChatMemoryRepository` uses Cassandra to record messages inside a **keyspace** and table **`ai_chat_memory`** using a time-series structure. Spring AI docs note that the repository can preserve traces of **previously written conversation windows** over time, useful for observing memory evolution—contrary to assuming every repository overwrites a single snapshot in place.

Cassandra table design depends on **partition key**, **clustering key**, and query patterns. Never copy MongoDB DDL or SQL schemas verbatim into CQL. Adding arbitrary secondary indexes does not necessarily improve queries: understand the queries supported by the repository and how data is partitioned per conversation.

### 7.2. Connection and table configuration

Example for a development Cassandra cluster on localhost, datacenter `datacenter1`:

```yaml
spring:
  cassandra:
    contact-points: localhost
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: springframework
  ai:
    chat:
      memory:
        cassandra:
          keyspace: springframework
          table: ai_chat_memory
          time-to-live: 2592000
```

In this configuration:

- `spring.cassandra.*` belongs to Spring Boot's Cassandra connection config: contact points, native protocol port, datacenter, and default keyspace.
- `spring.ai.chat.memory.cassandra.*` belongs to Cassandra repository configuration in Spring AI 2.1 documentation. Default `keyspace` is `springframework`; default `table` is `ai_chat_memory`.
- `2592000` seconds represents **30 days** of TTL in the example; this duration is illustrative, not mandatory.
- Keyspace `springframework` must already exist or be provisioned in a way supported by your **version and app privileges**. Do not assume the app has permission to create keyspaces.

**Note on documentation differences:** the official configuration table lists `spring.ai.chat.memory.cassandra.initialize-schema`, while the "Schema Initialization" section shows `spring.ai.chat.memory.repository.cassandra.initialize-schema=false` to disable table creation. Because two prefixes appear in the documentation itself, **check the configuration metadata or auto-configuration class of your exact dependency/version** before applying a property to disable schema initialization. Do not assume both names work. The sample config above intentionally omits this property; in production, manage table creation through a verified pipeline.

### 7.3. Inspecting tables and schema with cqlsh

With a CQL account having metadata read access and permissions for the target keyspace:

```sql
DESCRIBE KEYSPACE springframework;
DESCRIBE TABLE springframework.ai_chat_memory;
```

After the app creates test messages, inspect the actual partition/clustering keys via `DESCRIBE TABLE`. Write `SELECT` queries only against observed keys to avoid full scans poorly supported by Cassandra. Never use `ALLOW FILTERING` as a default "fix" for queries misaligned with the data model.

Because Cassandra uses distributed mechanics and TTL, verify **consistency levels**, node clock synchronization, retention periods, and timestamp ordering performed by the repository. TTL is not a substitute for purging sensitive data across backups.

**Tool message limitation:** Spring AI docs note `CassandraChatMemoryRepository` filters out `AssistantMessage` items with tool calls and `ToolResponseMessage` items when saving. Do not rely on it alone to reconstruct exact tool-calling loops.

### 7.4. When should indexes be optimized?

In Cassandra, a better question than "should we add a secondary index?" is "which **partition key and clustering key** does the repository query?". If the workload strictly reads a single conversation's messages in order, a schema aligned with that query matters far more than an arbitrary new index.

In production, evaluate messages per partition, retention/TTL policies, compaction, and read cost over aged data. Measure these against real workloads; never treat a single TTL value as optimal for every system.

## 8. Neo4j: Connection, Node Labels, and Graph Indexes

### 8.1. Differences of the property graph model

`Neo4jChatMemoryRepository` stores conversations and messages as **nodes and relationships**. Spring AI reads messages in ascending **message index** order to restore sequence. The repository can also store structures for tool calls, metadata, or media depending on the API and supported message types.

Neo4j fits well when an application already uses a knowledge graph or needs to link relational graph data; however, a **per-conversation message graph** still does not automatically become a Vector Store or a model knowledge base.

### 8.2. Connection configuration

Spring Boot example with local Neo4j and credentials from environment variables:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          neo4j:
            session-label: Session
            message-label: Message
            tool-call-label: ToolCall
            metadata-label: Metadata
            tool-response-label: ToolResponse
            media-label: Media
```

The labels above are defaults, so the `spring.ai.chat.memory.repository.neo4j` block can be omitted when unchanged. If customizing labels, use only valid identifiers: **starting with a letter or underscore**, followed by letters, digits, or underscores. For example, `Chat_Message` is valid while `chat-memory` is invalid; Spring AI may throw `IllegalArgumentException` on startup if labels are misconfigured.

### 8.3. How does Neo4j initialize indexes?

Per Spring AI 2.1, the repository **automatically ensures indexes for conversation IDs and message indices**. If valid custom labels are configured, indexes are created for those labels. Documentation does not require running table creation scripts upfront like JDBC; however, the database must be ready, reachable, and the account must hold privileges to create indexes/constraints at startup.

Verify in Neo4j Browser or `cypher-shell`:

```cypher
SHOW INDEXES;

MATCH (n:Session)
RETURN count(n) AS sessionNodes;

MATCH (n:Message)
RETURN count(n) AS messageNodes;
```

The queries above use **default labels** and only count nodes. If you configured custom `session-label`/`message-label` values, substitute your actual labels. In multi-user environments, never let regular users traverse all nodes or execute unauthenticated/unauthorized graph queries.

**Do not create a vector index** just to make `Neo4jChatMemoryRepository` work. Message/conversation indexes and vector indexes for similarity search are two separate structures serving different goals.

### 8.4. Watch out for migrations when renaming labels

Changing `message-label: Message` to `message-label: ChatMessage` only alters how the repository queries and creates new structures; it **does not relabel existing nodes** without a corresponding migration process. Old data may remain in the graph while becoming invisible to queries using the new label.

Therefore, when upgrading:

1. Back up the database/graph.
2. Record old labels, new labels, and existing indexes/constraints.
3. Test migration on a dataset copy.
4. Compare session/message counts and `findByConversationId` results before and after.
5. Deploy the new configuration only after verifying historical data remains accessible.

## 9. Index Configuration Is Not TTL Configuration

This is a frequent source of confusion when switching from one database to another.

| Aspect | MongoDB | Redis Stack | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Format** | BSON document. | RedisJSON document/key. | CQL rows in time-series table. | Nodes/relationships. |
| **"Schema init"** | Creates collection; optionally creates indexes. | Creates Redis Search index. | Creates CQL table (given valid keyspace/permissions). | Ensures indexes for configured labels. |
| **Indexes for reads** | Collection indexes, optionally TTL index. | Redis Query Engine / FT index. | Partition and clustering keys; query-driven design. | Indexes on conversation ID and message order. |
| **Standard repository TTL** | TTL in seconds. | Key TTL as duration. | Record-level TTL. | No equivalent Chat Memory TTL property in the official list. |
| **What to verify** | `getIndexes()`, documents, and TTL cleanup timing. | `FT.INFO`, RedisJSON, keys, and TTL. | `DESCRIBE TABLE`, partition/clustering, TTL. | `SHOW INDEXES`, node/relationship labels. |

TTL only answers **"when can data expire automatically?"**; indexes answer **"how can data be queried efficiently?"**. The two mechanisms do not replace each other. TTL can also cause the assistant to lose context between turns even with the right `conversationId`; applications should handle missing/expired data gracefully.

## 10. Integrating the Repository with ChatClient and Conversation ID

After verifying the NoSQL connection with a model-free example, integrate it with `ChatClient`. Assume the app already has a configured `ChatModel`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientMemoryConfiguration {
    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

A two-turn call using **the same conversation ID**:

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "6d710f1e-a1e1-4d13-834f-d1e3efb5eb56";

String first = chatClient.prompt()
        .user("I am learning Java 21.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which version of Java am I learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

The ID in this example is **illustrative**. Real apps must generate IDs server-side, map each ID to a user/tenant, verify ownership before every turn, and avoid sharing one hardcoded demo ID across all users.

**Especially important:** Spring AI requires the conversation ID parameter in the Advisor context **on every request**. Reusing one `ChatClient` instance does not automatically carry the previous call's ID into the next call. Omitting the ID when using a Memory Advisor can throw `IllegalArgumentException`.

If the LLM call succeeds yet forgets Java 21, do not blindly tweak indexes. Check in sequence:

1. Did both requests pass the **exact same conversation ID**?
2. Is the Advisor registered on `ChatClient`?
3. Does `chatMemory.get(id)` read back the turn-one messages?
4. Is the repository connected to the intended database/collection/index?
5. Has TTL expired or `maxMessages` evicted the older message?
6. Are the prompt and model capable of utilizing the retrieved context?

## 11. Authorization, Security, and Consistency

### 11.1. Never confuse conversation ID with access rights

`conversationId` is a lookup key, **not an authentication token**. If an endpoint allows a client to supply another user's ID and passes it directly to `ChatMemory.get(id)`, data can leak across users. A similar risk arises in Redis advanced search, Mongo queries, or Neo4j graph queries if tenant filtering is omitted.

Minimum design safeguards:

- Obtain `userId` and `tenantId` from an **authenticated** identity.
- Maintain a conversation ownership record linking `conversationId` to owner/tenant, verified server-side before every read/write/delete operation.
- Use least-privilege database accounts, TLS connections where appropriate, and keep secrets out of source code.
- Restrict or redact prompts, responses, and sensitive content from default logs/traces.
- Enforce retention and deletion policies across memory, history, vector indexes, and backups as required.

A key prefix like `tenant-a:` in Redis or a node label like `Message` in Neo4j **does not replace** application-layer authorization. Cross-conversation search indexes can even create new data exposure paths if left unprotected.

### 11.2. Full history differs from the memory window

`MessageWindowChatMemory` bounds messages kept as active context; it does not guarantee full history retention. Some repositories like Cassandra keep time-series records of written windows, yet **do not automatically satisfy all audit, retention, or full tool-event requirements**. To accurately export all turns, design a separate history store or use Session Memory tailored to your business needs.

### 11.3. Concurrency and ordering

If two requests sharing a `conversationId` read the same stale state and both write updates, **lost updates**, duplicated messages, or unexpected ordering can occur. Indexes or TTLs do not resolve race conditions at the `ChatClient` layer. For conversations needing strict order, consider per-conversation serialization, idempotency keys for retries, and concurrency testing against your exact NoSQL engine.

Read ordering also varies by repository: MongoDB/Redis/Cassandra typically rely on timestamps; Neo4j relies on message index. When evaluating stored data, never assume all engines handle identical timestamps or mutations identically.

### 11.4. Cost impact of indexes and retention

Indexes accelerate search but consume storage and add write overhead; `create-indices` in MongoDB or automatic startup index creation should be carefully governed on large collections. TTL saves storage yet can cause conversations to lose context. Moreover, durable memory **does not automatically lower token counts**: each Advisor turn can re-inject older messages into the prompt. Monitor database latency, index size, prompt length, and context hit rate together.

## 12. When Upgrading to Session Memory

Spring AI 2.1.0 recommends **Session Memory** over the legacy Chat Memory API. The architectural shift is that a session maintains an **event log** and builds an **active view** for prompts. As of the 2.1.0 documentation, the **JDBC Session Repository** is available; Session stores for Cassandra, Neo4j, MongoDB, and Redis are listed as planned roadmap items, so never assume they are available merely because the corresponding legacy Chat Memory Repositories exist.

Conceptual migration mapping:

| Legacy Chat Memory | New Session Memory |
| --- | --- |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` | Session view/window/compaction |
| NoSQL Chat Memory schema/index | Requires a supported session store/schema; cannot directly reuse legacy data. |

If moving to the JDBC Session Repository, data stored in legacy Chat Memory collections/keyspaces/indexes/graphs **is not automatically read** from the new session tables. Plan an export/import migration or separate history access, preserve authorization checks, and maintain event ordering. Never swap dependencies directly in production without migration testing.

## 13. Engine-by-Engine Verification Labs

### Exercise A — MongoDB

1. Install the MongoDB Chat Memory starter, configure the URI to a demo database, and set `create-indices: true`.
2. Run `NoSqlRoundTripDemo` and verify the `ai_chat_memory` collection appears.
3. Run `getIndexes()` to inspect actual indexes, change TTL in a test environment, and observe how indexes are created/updated.
4. Restart the application and call `get(id)` using the printed ID.

**Success criteria:** know the collection name, distinguish documents from indexes, and prove data survives restarts before TTL expires.

### Exercise B — Redis Stack

1. Connect to a Redis instance with RedisJSON + Search enabled.
2. Use the Redis repository, run two demo turns, and confirm `FT.INFO chat-memory-idx` works.
3. Change `key-prefix` in a test environment; explain why old keys no longer appear in the expected query scope.
4. Set a short TTL on demo data and verify after expiration.

**Success criteria:** distinguish **Redis key**, **Search index**, and **TTL**; recognize how the Redis repository differs from Redis Vector Store.

### Exercise C — Cassandra

1. Configure `contact-points`, `local-datacenter`, and a pre-provisioned keyspace.
2. Verify the `ai_chat_memory` table using `DESCRIBE TABLE` after startup.
3. Inspect the schema's partition/clustering keys and explain why `ALLOW FILTERING` should not be used indiscriminately.
4. Inspect data after TTL and note the tool-message persistence limitation.

**Success criteria:** understand the CQL schema for per-conversation queries, distinguish keyspace/table/TTL, and check the actual `initialize-schema` property for your version.

### Exercise D — Neo4j

1. Install the Neo4j starter, configure URI/username/password, and keep default labels.
2. Run the demo, run `SHOW INDEXES`, and count `Session`/`Message` nodes.
3. Test an invalid label in a demo environment and observe the startup failure.
4. Explain why renaming labels without migration makes old data unreachable.

**Success criteria:** distinguish graph message indexes from vector indexes; know how to manage label changes.

### Exercise E — Multi-User Scenario

Design an endpoint `POST /conversations/{id}/messages`. Specify where authenticated identity is obtained, how `ownerUserId` is verified, how the ID is passed to the Advisor, and how cross-conversation search is restricted. Using two users A and B, verify B cannot pass A's ID to read data even though the repository shares one database.

**Success criteria:** understand that **schemas/indexes alone do not enforce authorization** without application-layer checks.

## 14. Key Takeaways

- Each NoSQL backend has its **own connection and initialization mechanics**: MongoDB uses collections/indexes, Redis Stack uses RedisJSON/Search indexes, Cassandra uses keyspaces/CQL tables, and Neo4j uses nodes/relationships/indexes.
- Choose the **exact starter and property namespace**. Specifically, Redis Chat Memory uses `spring.ai.chat.memory.repository.redis.*` and does not reuse `spring.data.redis.*` by default.
- **Indexes speed up queries**, **TTL governs lifetime**, and **`MessageWindowChatMemory` decides which messages remain for the prompt**. None replaces another.
- Repositories store by `conversationId` but **do not authenticate ownership**. Enforce user/tenant authorization server-side.
- MongoDB and Cassandra Chat Memory repositories **do not fully persist tool-call messages** per documentation; for full tool-execution history, evaluate Session Memory or a dedicated audit store.
- Spring AI 2.1 marks NoSQL Chat Memory repositories *deprecated*; for new projects, check Session Memory backend support and plan data migration if switching mechanisms.

### Official References

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MongoDB, Redis, Cassandra, and Neo4j repositories; dependencies, properties, schemas/indexes, TTL, and message limitations.
- [Spring AI 2.1 — Modules and Starters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/reference/modules.html): starter coordinates and deprecated status of Chat Memory modules.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): Chat Memory and Session Memory transition.
- [Spring AI 2.1 — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): API mapping and status of session stores.
- [Redis — Redis with Spring AI](https://redis.io/docs/latest/integrate/spring-ai/): Redis Search/JSON requirements, Chat Memory configuration, and distinction from Redis Vector Store.
- [Spring Data MongoDB Reference](https://docs.spring.io/spring-data/mongodb/reference/): MongoDB configuration and index management.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): connectivity, keyspaces, and CQL.
- [Spring Data Neo4j Reference](https://docs.spring.io/spring-data/neo4j/reference/): Neo4j connectivity, graph mapping, and indexes.
