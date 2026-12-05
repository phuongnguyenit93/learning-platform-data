# CassandraChatMemoryRepository and the Conversation-Based Storage Model

> **Chapter:** NoSQL Storage  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Contents:** Store and retrieve messages by `conversationId` using Apache Cassandra; connect `CassandraChatMemoryRepository` with `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`; manage windows, retention time, privacy, cost, and consistency.  
> **Hands-on API branch:** Spring AI **2.0.x**, examples use **2.0.3** with Spring Boot **4.1.x** and Java **21**. Legacy `ChatMemory` and repository APIs have been marked deprecated since Spring AI 2.1.0; see Section 15.

## 1. Why Use Cassandra to Store Conversation Memory?

A language model does not automatically retain state between requests. For a learning assistant to answer "Which section was I studying last time?", the application must reload several messages from the previous conversation into the prompt. In Spring AI, `ChatMemory` selects which messages to keep, `ChatMemoryRepository` stores/retrieves the data, and an advisor attaches memory to `ChatClient`.

`InMemoryChatMemoryRepository` is simple, but data only lives in the process. When deploying multiple instances, restarting, or routing a request to another instance, process-local RAM can cause inconsistent context. **`CassandraChatMemoryRepository`** is a durable storage option powered by **Apache Cassandra** so multiple processes can share conversation data through a cluster.

Cassandra fits applications with a large number of conversations that need distributed scaling, high availability, and **TTL (time to live)** policies. However, "using Cassandra" by itself does not guarantee correct ordering, concurrent writes, access control, or full history retention. Those requirements still need to be designed and verified.

After this lesson, you will be able to:

- Distinguish between `MessageWindowChatMemory` and `CassandraChatMemoryRepository`.
- Explain the **partition-by-conversation**, **clustering-by-time/snapshot** model and how older windows are stored.
- Configure the starter, Cassandra connection, keyspace, table, and TTL using the exact Spring AI 2.0.x properties.
- Use the repository via auto-configuration or create it manually from `CqlSession`.
- Write/read/delete memory, verify isolation between two conversation IDs, and test persistence across restarts.
- Identify limitations around tool call storage, eviction, concurrent write conflicts, and privacy risks.

## 2. Separating Memory Strategy from Storage Technology

Spring AI defines two layers of responsibility:

| Component | Responsible for | Does not guarantee by itself |
| --- | --- | --- |
| `MessageWindowChatMemory` | Merging new messages, keeping a window of at most `maxMessages`, trimming older messages at turn boundaries, and prioritizing `SystemMessage` | Does not store the entire transcript |
| `ChatMemoryRepository` | Providing find, replace-save, and delete operations by conversation ID | Does not decide the eviction strategy |
| `CassandraChatMemoryRepository` | Implementing the repository contract on Cassandra using a time-series schema and supporting TTL configuration | Does not replace access control checks or lost-update protection |
| `MessageChatMemoryAdvisor` | Invoking memory in the `ChatClient` request/response flow | Does not automatically store all intermediate tool-call steps |
| `VectorStoreChatMemoryAdvisor` | Retrieving relevant content using embeddings and similarity | Not a chronologically ordered transcript store |

```mermaid
flowchart TD
    USER["Learner (authenticated)"] --> API["API / Conversation Service"]
    API --> CLIENT["ChatClient"]
    CLIENT --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> WINDOW["MessageWindowChatMemory<br/>maxMessages = 10"]
    WINDOW --> REPO["CassandraChatMemoryRepository"]
    REPO <--> DB[("Cassandra Cluster<br/>keyspace / table")]
    CLIENT --> MODEL["ChatModel"]
    API -.-> AUDIT["Full chat history (if needed,<br/>separate design and authorization)"]
    API -.-> VECTOR["VectorStore / semantic recall<br/>(if configured separately)"]
```

**Processing flow:** the advisor fetches context by `conversationId`, sends it to the model, and updates memory. `MessageWindowChatMemory` decides which messages remain in the window; the repository handles storage and retrieval. Switching the backend to Cassandra does not change `maxMessages` or the trimming rules of `MessageWindowChatMemory`.

## 3. Conversation-Based Cassandra Storage Model

### 3.1. Partition key and clustering key

Cassandra is optimized for predefined queries. For chat data, the primary query is **"read memory for a conversation ID"**. Therefore, data must be organized to avoid scanning the entire cluster:

- **Partition key** identifies the group of data belonging to the same conversation, such as `conversation_id` or `session_id`. Records with the same partition key are grouped for bounded queries.
- **Clustering key** determines the order of records within a partition, such as an update ID or timestamp (potentially combined with an identifier to avoid collisions).
- **Payload** contains the serialized messages/window, preserving the content and roles supported by the repository.
- **TTL** allows data to expire after the configured retention period; TTL and the message count in a window are **two independent limits**.

Spring AI's Javadoc also exposes related default column names such as `DEFAULT_SESSION_ID_NAME`, `DEFAULT_EXCHANGE_ID_NAME`, and `DEFAULT_MESSAGES_COLUMN_NAME`; the builder allows customizing partition/clustering keys and conversation ID mapping. **Do not assume the library's schema solely from column names**: inspect the actual table created by your exact version.

An **illustrative schema to understand Cassandra design** (not the DDL provided by Spring AI) might look like:

```sql
-- BUSINESS ILLUSTRATION, do not use instead of Spring AI schema.
CREATE TABLE demo_chat.chat_window_snapshots (
    conversation_id text,
    snapshot_id timeuuid,
    messages_json text,
    PRIMARY KEY ((conversation_id), snapshot_id)
) WITH CLUSTERING ORDER BY (snapshot_id ASC);
```

If `conversation_id` is chosen as the partition key, querying a single conversation does not require `ALLOW FILTERING`:

```sql
-- Applies only to the illustration table above.
SELECT snapshot_id, messages_json
FROM demo_chat.chat_window_snapshots
WHERE conversation_id = 'tenant-a:user-7:thread-1'
ORDER BY snapshot_id ASC;
```

For real systems, avoid unbounded partition growth: a conversation spanning years or an ID shared across many users can create a **hot partition**. Measure partition size, write frequency, TTL policy, and archival strategy before scaling.

### 3.2. Time-series characteristics of CassandraChatMemoryRepository

According to Spring AI documentation, `CassandraChatMemoryRepository` uses a **time-series** schema that can retain **snapshots of past chat windows**. Messages are returned in **oldest → newest** timestamp order when loading context. Therefore, distinguish between:

| Data | Role | Is it a reliable full transcript? |
| --- | --- | --- |
| **Current memory window returned by `findByConversationId`** | Messages that can be sent back to the LLM | No; the window may have evicted older messages |
| **Snapshots previously written in Cassandra** | Historical trace of past windows, depending on schema/TTL | Not by default; may contain duplicates, miss tool events, or have expired via TTL |
| **Full chat history with message/event IDs** | Reconciliation, audit, history UI, replay if needed | Only when proactively designed and tested by the application |

Example of a memory limited to **4 messages** (each turn is USER + ASSISTANT):

```text
Write 1: [U1, A1]
Write 2: [U1, A1, U2, A2]
Write 3: [U2, A2, U3, A3]  <- current window

Cassandra may retain previous window snapshots as time-series;
however, ChatMemory.get(id) should still only be understood as the current memory.
```

In particular, do not build an audit feature by simply scanning snapshots and treating every appearance of U2/A2 as a new message: the same message can appear across multiple snapshots. For audit or legal compliance, use a dedicated event store with unique IDs and retention policies.

### 3.3. The API contract remains ChatMemoryRepository

```java
public interface ChatMemoryRepository {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

By **logical contract**, `saveAll` **replaces all current messages** of a conversation rather than appending elements to the end. Cassandra may implement logical replacement via a time-based snapshot mechanism; check the exact branch implementation for physical storage details. To add a new turn while applying eviction, call `ChatMemory.add` or use the advisor:

```java
chatMemory.add(conversationId, List.of(
        new UserMessage("U3"),
        new AssistantMessage("A3")
));
```

Do not call `repository.saveAll(id, List.of(U3, A3))` directly intending to append, as the current read result may end up containing only U3/A3. Likewise, `deleteByConversationId` removes the associated memory in the repository, but is not proof that every copy in backups, audit logs, or vector indexes has been deleted.

## 4. Dependency and Version Setup

For Spring AI **2.0.x**, the exact artifact for the Cassandra repository is:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-cassandra</artifactId>
</dependency>
```

Place the dependency above inside `<dependencies>` of a Maven project that has imported the **Spring AI BOM**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.0.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The **Spring Boot 4.1.x** line is managed by the corresponding Spring Boot parent/BOM. Java 21 is used for this hands-on guide (minimum Java 17). If you need to call an LLM through `ChatClient`, also add an appropriate **model starter**, such as `spring-ai-starter-model-openai`, and configure the model connection details.

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:4.1.3')
    implementation platform('org.springframework.ai:spring-ai-bom:2.0.3')

    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-cassandra'

    // Add only when ChatClient needs to connect to a specific model:
    // implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

In a Gradle project, the Spring Boot/Java plugins still need to be declared in the `plugins` block. Choose one consistent mechanism to import the BOM; if using `io.spring.dependency-management`, avoid duplicating conflicting version management.

> **Note when reading docs from older branches:** starting from Spring AI 2.0, repository starters were renamed to `spring-ai-starter-model-chat-memory-repository-*` and properties use the prefix `spring.ai.chat.memory.repository.*`. Do not copy the legacy `spring.ai.chat.memory.cassandra.*` prefix from outdated guides. For each release, verify the `@ConfigurationProperties` section in the Javadoc.

## 5. Preparing Cassandra and the Keyspace

You need a running Cassandra cluster reachable from the machine running Spring Boot over the native CQL port (typically **9042**). For learning environments, a single local node is sufficient; production environments require proper datacenter replication design, security, backups, and access controls.

Example of creating a **dedicated keyspace for this lesson** with `cqlsh`:

```sql
-- For single-node local Cassandra only, for learning purposes.
CREATE KEYSPACE IF NOT EXISTS learning_memory
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

Verify:

```sql
DESCRIBE KEYSPACE learning_memory;
```

For multi-datacenter production clusters, use an appropriate replication strategy such as `NetworkTopologyStrategy` with an operations-approved replication factor. Do not copy `SimpleStrategy` with replication factor 1 into production.

**Create the keyspace before the application initializes tables.** Depending on the environment, the application user may not have permission to create keyspaces/tables; in that case, a DBA or migration pipeline must create the schema. Setting `initialize-schema: true` in Spring AI should not be treated as a replacement for production schema management.

## 6. Configuring Spring Boot 4.1 and Spring AI 2.0.x

Example `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: "127.0.0.1:9042"
    local-datacenter: "datacenter1"
    keyspace-name: "learning_memory"
  ai:
    chat:
      memory:
        repository:
          cassandra:
            keyspace: "learning_memory"
            table: "ai_chat_memory"
            messages-column: "messages"
            initialize-schema: true
            time-to-live: 30d
```

The `local-datacenter` setting must match the actual datacenter name (check via cluster/CQL config); `datacenter1` is only an example. If Cassandra runs on another host, update `contact-points`. For environments with authentication or TLS, configure the CQL driver/`CqlSession` accordingly and use a secret manager; never commit passwords to Git.

| Property | Purpose | Example value |
| --- | --- | --- |
| `spring.cassandra.contact-points` | Initial contact node for driver cluster discovery | `127.0.0.1:9042` |
| `spring.cassandra.local-datacenter` | Driver's local datacenter | `datacenter1` |
| `spring.cassandra.keyspace-name` | Default keyspace for Spring Boot's `CqlSession` | `learning_memory` |
| `spring.ai.chat.memory.repository.cassandra.keyspace` | Keyspace used by Spring AI repository | `learning_memory` |
| `spring.ai.chat.memory.repository.cassandra.table` | Memory table name | `ai_chat_memory` |
| `spring.ai.chat.memory.repository.cassandra.messages-column` | Payload column name | `messages` |
| `spring.ai.chat.memory.repository.cassandra.initialize-schema` | Allow table creation on startup | `true` |
| `spring.ai.chat.memory.repository.cassandra.time-to-live` | Data retention duration (`Duration`) | `30d` |

**Defaults documented by Spring AI:** keyspace `springframework`, table `ai_chat_memory`, column `messages`, `initialize-schema=true`; omitting TTL means no default expiration. For production environments, consider `initialize-schema: false` and managing tables through controlled migrations.

### Verifying the created schema

After starting the application with valid permissions and configuration:

```sql
DESCRIBE TABLE learning_memory.ai_chat_memory;
SELECT * FROM learning_memory.ai_chat_memory LIMIT 5;
```

Inspect the actual DDL to identify the partition/clustering keys and payload column. **Do not run the `demo_chat.chat_window_snapshots` example DDL from Section 3 in place of Spring AI's table**: that was only an illustration. Avoid unbounded `SELECT *` on tables containing user data in production.

## 7. Connecting the Cassandra Repository to MessageWindowChatMemory

### 7.1. Using auto-configuration

When Spring Boot successfully configures `CqlSession` and the Cassandra repository starter is on the classpath, Spring AI can auto-create the `CassandraChatMemoryRepository` bean. You can inject this repository and wire it into `MessageWindowChatMemory`:

```java
package com.example.memory;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CassandraMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(CassandraChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }
}
```

If the application already has a suitable auto-configured `ChatMemory` bean, do not create a second one. **An application should have a clear choice of which repository and `ChatMemory` `ChatClient` uses**; multiple beans of the same type can cause bean resolution errors or silently use the wrong store.

### 7.2. Creating the repository manually from CqlSession

When you need to manage `CqlSession`, keyspace/table, or TTL manually, you can use the documented factory API:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.cassandra.CassandraChatMemoryRepositoryConfig;

// cqlSession is already created/configured to connect to the cluster.
CassandraChatMemoryRepositoryConfig config =
        CassandraChatMemoryRepositoryConfig.builder()
                .withCqlSession(cqlSession)
                .withKeyspaceName("learning_memory")
                .withTableName("ai_chat_memory")
                .withTimeToLive(Duration.ofDays(30))
                .build();

ChatMemoryRepository repository =
        CassandraChatMemoryRepository.create(config);

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();
```

The snippet above assumes `cqlSession` is of type `CqlSession`, the keyspace exists, and the user has appropriate permissions. The builder also supports `withPartitionKeys`, `withClusteringKeys`, `withMessagesColumnName`, `withChatExchangeToPrimaryKeyTranslator`, and `disallowSchemaChanges`. Only customize keys if you control both the schema and the ID-to-primary-key mapping; mismatched changes can make old memory unreadable.

**Choose one approach:** either use auto-configuration or create the repository manually. If registering a `ChatMemoryRepository` bean yourself, ensure Spring AI auto-configuration does not create a competing bean; check `@Qualifier`/`@Primary` when multiple stores exist for different domains.

## 8. Using Memory with ChatClient and Advisor

Once the application has a `ChatClient.Builder` from a model starter (OpenAI, Ollama, or another provider), attach `MessageChatMemoryAdvisor` to `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientMemoryConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Example of calling two turns in the same conversation:

```java
String conversationId = "tenant-a:user-7:thread-1";

String first = chatClient.prompt()
        .user("I am learning CassandraChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which repository am I learning about?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` is a required parameter for the memory advisor in this branch; do not use a single default ID shared across everyone. Build the ID from tenant/user/thread information on the backend **and verify ownership** before reading or deleting. With the same ID, the second turn receives context from the first turn. When testing repository behavior without incurring model costs, call `ChatMemory.add/get` directly as shown in Section 9.

Do not call `chatMemory.add(...)` again to manually re-record a turn already saved by `MessageChatMemoryAdvisor`. Duplicate writes fill the window faster and increase the tokens sent to the model.

## 9. API-Key-Free Experiment: Save, Read, and Window Trimming

This example runs once you have a `ChatMemory` bean backed by the Cassandra repository:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

// Ensure memory uses maxMessages(4) for this experiment.
String idA = "tenant-a:user-7:thread-test";
String idB = "tenant-a:user-8:thread-test";

memory.clear(idA);
memory.clear(idB);

memory.add(idA, List.of(
        new UserMessage("U1: I am learning Java"),
        new AssistantMessage("A1: Start by learning class structure")));
memory.add(idA, List.of(
        new UserMessage("U2: I am learning Spring AI"),
        new AssistantMessage("A2: Explore ChatClient")));

List<Message> firstWindow = memory.get(idA); // U1, A1, U2, A2

memory.add(idA, List.of(
        new UserMessage("U3: What is a Repository?"),
        new AssistantMessage("A3: The layer that stores and retrieves memory")));

List<Message> secondWindow = memory.get(idA); // U2, A2, U3, A3
List<Message> otherWindow = memory.get(idB);  // []
```

Try calling `memory.get(idA)` from another application instance sharing the same cluster/keyspace configuration: the data for `idA` remains readable if the repository write succeeded. Restart the application and read `idA` again to verify **persistence**, then run `clear` to clean up the test.

**Expected results with `maxMessages(4)`:**

| Milestone | `idA` | `idB` |
| --- | --- | --- |
| After U1/A1 and U2/A2 | `[U1,A1,U2,A2]` | `[]` |
| After U3/A3 | `[U2,A2,U3,A3]` | `[]` |
| After application restart, DB intact | `[U2,A2,U3,A3]` | `[]` |
| After `clear(idA)` | `[]` | `[]` |

This is the logical behavior of the window. Older snapshots may still be physically written under the time-series model, but **`get(idA)` does not thereby become a full history API**. If you need to inspect physical data, check with authorized `cqlsh` access and compare against the actual schema.

## 10. TTL, Eviction, and Data Deletion Are Three Different Mechanisms

| Mechanism | Trigger | Effect | Misconception to avoid |
| --- | --- | --- | --- |
| **Window eviction** | Adding messages beyond `maxMessages` | `ChatMemory` chooses messages no longer kept in the active context | Does not guarantee removing every trace from time-series/backups |
| **Cassandra TTL** | Data reaches its configured expiration | Stored data expires and is reclaimed by Cassandra's internal mechanics | Does not count messages; not an instant purge from all replicas/files |
| **Delete by conversation** | Authorized user/application deletion request | `deleteByConversationId` or `ChatMemory.clear` removes the ID's state from the repository | Does not automatically delete logs, exports, backups, or vector indexes |

The `time-to-live: 30d` example is a bounded demo policy; there is no universal TTL for all systems. Low-sensitivity learning data may have a different retention period from healthcare/financial data. TTL must be determined according to data regulations, privacy requirements, storage cost, and recovery needs.

Cassandra uses **tombstones** when data is deleted or expires and reclaims space during compaction. TTL does not mean data vanishes immediately from every file or backup. Monitor tombstone counts, read latency, and compaction schedules on high-volume clusters.

To store full chat history long-term, design an event store with `messageId`, `conversationId`, `sequence`, role, payload, timestamp, and access control. **Do not use memory snapshots as the sole audit source**, especially when tool calls, media, or retention-bounded messages are involved.

## 11. Write Concurrency, Consistency, and Scalability

`ChatMemoryRepository.saveAll` is a **logical replacement** operation. `MessageWindowChatMemory.add` typically executes the sequence:

```text
Request A: read oldWindow -> merge newA -> trim -> saveAll
Request B: read oldWindow -> merge newB -> trim -> saveAll
```

If both A and B read the same initial state, the last write can cause a **lost update** for the other operation. Cassandra is a distributed database, but it does not automatically turn an application-level read-modify-write cycle into a single atomic transaction.

Measures to consider:

- **Serialize by conversation ID** in the service/queue when a user sends multiple questions concurrently. In multi-instance deployments, an in-memory lock on a single instance is not enough.
- For self-managed repository designs, use versioning or **lightweight transactions (LWT/CAS)** if compare-and-set is truly required; benchmark cost and latency because LWTs are more expensive than regular writes.
- Assign unique IDs to requests/messages and handle retries carefully to avoid duplicate writes when the model or network fails.
- Choose a consistency level suited to your needs: read/write consistency must be calibrated with replication factor, cluster topology, and "read-your-writes" requirements.
- Bound conversation/partition size, distribute load across tenants, and monitor accumulated snapshot/time-series records.

**Conversation IDs** should suffice to separate conversations and avoid containing access tokens or readable PII when possible. In many systems, a random ID combined with an authorized owner-mapping table is safer and easier to manage than embedding raw emails or phone numbers directly into the key.

## 12. Tools, Multimodal Data, and Semantic Memory

### 12.1. Limitations when storing tool calls

According to Spring AI documentation, the legacy `CassandraChatMemoryRepository` **does not fully support** tool-calling messages: `AssistantMessage` instances containing tool calls and `ToolResponseMessage` instances may be **filtered out during save**. Therefore, do not rely on this repository as proof that every tool execution step was persisted.

`MessageChatMemoryAdvisor` in standard configuration also primarily stores the user exchange and the final answer after tools complete. When an agent application requires replaying tool events, evaluate **Session Memory** with a repository supporting all event types; Spring AI 2.1 includes a JDBC session repository, while a Cassandra session store is listed in the documentation as planned.

### 12.2. Metadata and multimodal messages

A `Message` can hold text, metadata, media, or structured parts. Before selecting a backend, build a **round-trip** test for the exact data types your application uses. Do not assume `getText()` represents the entire content to serialize. When upgrading Spring AI or drivers, re-test preservation of roles, ordering, and extended data.

### 12.3. Cassandra repository vs. Cassandra Vector Store

Both can use Cassandra, but serve different purposes:

| Component | What data does it store? | Typical query |
| --- | --- | --- |
| `CassandraChatMemoryRepository` | Snapshots/messages of a conversation following memory rules | Fetch context by `conversationId` in chronological order |
| `CassandraVectorStore` or another `VectorStore` | Vector embeddings and metadata of documents/conversation snippets | Retrieve passages semantically similar to a query |

`VectorStoreChatMemoryAdvisor` can add long-term semantic memory, and **does not activate automatically** just because a Cassandra repository is configured. Storing embeddings requires an embedding model, indexing policy, tenant filtering, and cost control; vector similarity does not equate to chronological conversation order.

## 13. Common Errors and Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `NoHostAvailableException` / cannot connect | Wrong `contact-points`, port, network, TLS, or node not ready | Check `cqlsh`, firewall, driver, and Cassandra logs |
| Driver reports wrong local datacenter | `local-datacenter` does not match cluster | Inspect node datacenter and fix `spring.cassandra.local-datacenter` |
| `InvalidQueryException: Keyspace ... does not exist` | Keyspace not created or mismatched names in config | Create keyspace/migration first; align `keyspace-name` and `repository.cassandra.keyspace` |
| `Unconfigured table` | `initialize-schema=false` without pre-created table, or missing DDL privileges | Run `DESCRIBE TABLE`, check permissions/migrations |
| Repository properties ignored | Using old `spring.ai.chat.memory.cassandra.*` prefix | Switch to `spring.ai.chat.memory.repository.cassandra.*` on 2.0.x |
| `NoUniqueBeanDefinitionException` | Manually creating a repository while auto-config also creates one, or multiple backends exist | Choose one bean, use `@Qualifier` when multiple repos are genuinely needed |
| Memory gone after restart | Previously using `InMemoryChatMemoryRepository`, wrong keyspace/ID, expired TTL, or non-persistent DB | Verify which bean is injected; read from the right cluster/keyspace/ID; check TTL |
| Assistant forgets earlier conversation details | `MessageWindowChatMemory` evicted them or TTL expired | Increase window while measuring tokens; add summary/semantic memory if permitted |
| Tool results disappear | Legacy Cassandra repository does not fully support tool messages | Consider Session Memory for workflows requiring replay |
| Data from two users mixed | Conversation ID reused or missing authorization checks | Partition IDs by user/thread and enforce ownership checks in the backend |
| Turn lost when sending two messages simultaneously | Read-modify-write on the same snapshot causes lost update | Serialize by conversation ID; check concurrency and retries |
| Reads slow down over time | Oversized partition, too many snapshots/tombstones, non-key queries | Monitor partition/TTL, review query design and retention |

## 14. Verification with Integration Tests

Because Cassandra is central to this lesson, **test against an actual test cluster** (such as one provided by Testcontainers) rather than mocking `ChatMemoryRepository`. A verification scenario:

1. Create a dedicated keyspace and configure a short TTL only in the test environment when testing expiration.
2. Start the application with the Cassandra starter; verify the `CassandraChatMemoryRepository` bean exists and the table is created or migrated.
3. Use `ChatMemory` with `maxMessages(4)`, add `U1/A1` and `U2/A2` for ID A; read them back in the exact order.
4. Add `U3/A3` and verify only `U2/A2/U3/A3` remains in the **current window**.
5. Read ID B belonging to another owner: empty result; the application API must reject access to A if user B requests it.
6. Destroy the application context and create a new context pointing to the **same Cassandra cluster**; verify the current window of A is still readable.
7. Call `clear(A)` or `deleteByConversationId(A)` and verify subsequent reads return empty. Separately verify environment policies for deleting history/backup records.
8. Run two concurrent requests for the same ID with multiple parallel writes to check for lost updates, ordering issues, and duplicate messages. If failures occur, add service-level concurrency control and re-run.

A check **without requiring a model provider** once the Cassandra-backed `ChatMemory` bean is injected:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

@SpringBootTest
class CassandraMemoryIntegrationTest {

    @Autowired
    ChatMemory memory; // Cassandra-backed bean already configured with maxMessages(4).

    @Test
    void separatesConversationsAndEvictsOldTurn() {
        String a = "test:student-a:thread-1";
        String b = "test:student-b:thread-1";
        memory.clear(a);
        memory.clear(b);

        memory.add(a, List.of(new UserMessage("U1"), new AssistantMessage("A1")));
        memory.add(a, List.of(new UserMessage("U2"), new AssistantMessage("A2")));
        memory.add(a, List.of(new UserMessage("U3"), new AssistantMessage("A3")));

        List<Message> actual = memory.get(a);
        assertEquals(List.of("U2", "A2", "U3", "A3"),
                actual.stream().map(Message::getText).toList());
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                actual.stream().map(Message::getMessageType).toList());
        assertEquals(List.of(), memory.get(b));

        memory.clear(a);
    }
}
```

In a real project, include the appropriate Spring Boot test dependencies and point to a running test Cassandra instance. The test above verifies windowing and ID isolation; it does **not** fully test persistence across restarts, TTL, or HTTP authorization, so add dedicated tests for the remaining steps above.

## 15. Upgrade Notes and API Limitations

As of **Spring AI 2.1.0**, `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the legacy JDBC/Cassandra/Neo4j/MongoDB/Redis repositories are marked **deprecated**, scheduled for removal in **3.0.0**. These APIs still work in the 2.1 line, but new systems should not take a long-term dependency on them without an upgrade plan.

**Session Memory** separates storing conversation events from selecting context segments for the prompt. When full tool-calling steps, event consistency, and structured history persistence are required, evaluate Session Memory first. In the 2.1 documentation, **the JDBC session repository is available**, whereas session stores for Cassandra and several other NoSQL backends are listed as **planned**; do not assume one exists simply because the legacy `CassandraChatMemoryRepository` is available.

References:

- [Spring AI 2.0 — Chat Memory and CassandraChatMemoryRepository](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0.1 Javadoc — CassandraChatMemoryRepository](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/cassandra/CassandraChatMemoryRepository.html)
- [Spring AI 2.0.1 Javadoc — CassandraChatMemoryRepositoryConfig.Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/cassandra/CassandraChatMemoryRepositoryConfig.Builder.html)
- [Spring AI 2.0.1 Javadoc — Cassandra repository properties configuration](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/model/chat/memory/repository/cassandra/autoconfigure/CassandraChatMemoryRepositoryProperties.html)
- [Spring AI — Cassandra repository documentation and updated properties prefix](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html)
- [Spring Boot 4.1 — Connecting to Cassandra](https://docs.spring.io/spring-boot/4.1/reference/data/nosql.html)
- [Apache Cassandra — CQL partition, clustering, and data ordering](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html)
- [Spring AI — Upgrade Notes and Session Memory](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

## 16. Applied Exercise and Self-Assessment

**Scenario:** You operate a learning assistant with 2,000 users, each having multiple conversations. Requirements: remember the last few turns, survive restarts, delete memory when a learner requests it, and prevent leaking messages between learners.

1. Design how `conversationId` is assigned per user and thread; explain why ownership must be verified in the service before reading/deleting.
2. Set up local Cassandra and create keyspace `learning_memory`; declare the Spring AI 2.0.x starter and `spring.ai.chat.memory.repository.cassandra.*` properties. Inspect `DESCRIBE TABLE` to confirm the actual schema.
3. Create a `MessageWindowChatMemory` bean backed by `CassandraChatMemoryRepository`, set `maxMessages(4)`, and run the `U1/A1, U2/A2, U3/A3` test. Record the final window.
4. Restart the application and read back using the **same cluster/keyspace and conversation ID**. Distinguish the active memory state from older snapshots that may still remain in the time-series table.
5. Enable a 30-day TTL, describe which data is subject to expiration, and explain why window eviction is insufficient for personal data deletion requests.
6. Explain how the application handles two concurrent requests for the same ID, tool calls unsupported by the repository, and semantic recall needs using `VectorStore`.
7. If a new system moves to Spring AI 2.1.x, explain why Session Memory should be evaluated and why the existing Cassandra repository is not yet equivalent to a session store.

**Success criteria:** version-accurate connection configuration, distinguishing partition/clustering/snapshots from the `ChatMemory` window, reading memory back after restarts, implementing deletion and ID isolation, and understanding TTL, concurrency, tool message limitations, and the upgrade path.
