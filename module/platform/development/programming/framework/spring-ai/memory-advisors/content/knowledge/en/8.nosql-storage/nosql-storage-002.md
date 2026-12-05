# Neo4jChatMemoryRepository and Graph-Based Conversation Representation

## 1. Lesson Objectives

In the **SPRING_AI_MEMORY_ADVISORS** module, we use `ChatMemory`, `ChatMemoryRepository`, and advisors attached to `ChatClient` to maintain context across multiple conversation turns. When an application needs to store data outside JVM memory, `Neo4jChatMemoryRepository` is a NoSQL option based on a **property graph**: conversations and messages are represented as **nodes**, and relationships between them are represented as **relationships**.

This lesson is part of the **NoSQL Storage** chapter and focuses on using Neo4j as a message store for Spring AI. After this lesson, you will be able to:

- Explain `Session`, `Message`, `ToolCall`, `ToolResponse`, `Metadata`, and `Media` nodes and how they relate to Java `Message` types.
- Connect Spring Boot to Neo4j and use `Neo4jChatMemoryRepository` via auto-configuration or the builder.
- Save, restore, and delete messages by `conversationId` and inspect data with Cypher.
- Distinguish the repository's message storage capabilities from `MessageChatMemoryAdvisor`'s ability to **observe the tool loop**.
- Evaluate window trimming, data durability, graph queries, authorization, cost, and concurrent updates.
- Understand why **Neo4j chat memory does not automatically become a knowledge graph or vector memory**.

**Version scope:** The hands-on code uses the Spring AI 1.1.x/2.0.x `ChatMemory` API. Starting from **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the related repositories are marked *deprecated* and scheduled for removal in 3.0.0; Spring AI recommends **Session Memory** for new projects. At the time of the Spring AI 2.1.0 documentation, Session Memory has in-memory and JDBC repositories, while a dedicated session adapter for Neo4j is planned. Do not treat `Neo4jChatMemoryRepository` as `Neo4jSessionRepository`.

## 2. Why Can Conversations Be Represented as a Graph?

A conversation is not just a sequence of strings. Each turn has a sender, order, content, metadata, and potentially tool-calling steps. In a graph model, we can represent the conversation, messages, and their subcomponents as linked entities.

Example **conceptual model** (arrows to subcomponents only indicate relationships, not the full exact relationship names of every version):

```mermaid
flowchart TD
    S["Session: conversationId=lesson-42"] -->|"HAS_MESSAGE"| U["Message #0: USER"]
    S -->|"HAS_MESSAGE"| A["Message #1: ASSISTANT"]
    S -->|"HAS_MESSAGE"| T["Message #2: TOOL"]
    A -. "component link" .-> TC["ToolCall"]
    T -. "component link" .-> TR["ToolResponse"]
    A -. "component link" .-> MD["Metadata"]
    U -. "component link" .-> ME["Media"]
```

In this representation, `Session` is the **node label for a conversation in the legacy chat memory repository**. It is **not synonymous** with the `Session` object or `SessionService` of the new Session Memory API. When querying an existing graph, always verify the library version and actual labels.

| Graph component | Typical role | Relation to Spring AI |
| --- | --- | --- |
| `Session` | Root point representing a `conversationId` | Groups messages belonging to the same conversation. |
| `Message` | Content and role of a message | Corresponds to `SystemMessage`, `UserMessage`, `AssistantMessage`, `ToolResponseMessage`. |
| `ToolCall` | Tool call details from the assistant | May include name, call ID, and arguments. |
| `ToolResponse` | Result returned by a tool | Preserves the data link between the call request and its result. |
| `Metadata` | Supplementary data attached to a message | For example, business labels or framework-converted attributes. |
| `Media` | Multimodal data/references | Useful when a message includes images, audio, or other media types. |

The names above are the **configurable default labels** of `Neo4jChatMemoryRepository`. The repository supports structures for tool calls, tool responses, metadata, and media; **do not assume** every Java value type or every media block is restored intact across all releases. For real data, perform a write-then-read test.

### How does a graph differ from a message list?

At the API layer, `ChatMemoryRepository.findByConversationId(id)` still returns `List<Message>`. Neo4j is only the **underlying storage**; the application does not manually convert nodes into `Message` instances on every advisor call. Spring AI documentation states that `Neo4jChatMemoryRepository` returns messages in **ascending message index**, i.e., oldest-to-newest order.

The strength of a graph is being able to inspect or extend relationships in a database natively supporting graph queries. However, **the built-in repository does not automatically extract entities, preferences, or user-topic relationships**, nor does it generate embeddings. If you want a knowledge graph or semantic recall, you need an additional processing pipeline and corresponding schema.

## 3. From `ChatClient` to Neo4j Data

```mermaid
flowchart LR
    H["HTTP request: ID + message"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory"]
    M --> R["Neo4jChatMemoryRepository"]
    R <-->|"Bolt driver"| N[("Neo4j graph")]
    A --> L["ChatModel / LLM"]
    L --> A
    A --> O["HTTP response"]
```

Three layers have distinct responsibilities:

1. **`MessageChatMemoryAdvisor`** reads history before the model call, adds history to the prompt, and writes the messages it observes after receiving the response.
2. **`ChatMemory`** manages the list used as context. `MessageWindowChatMemory` keeps up to `maxMessages` per its rules, preserving `SystemMessage` and trimming at turn boundaries in supported versions.
3. **`ChatMemoryRepository`** persists the given snapshot. `Neo4jChatMemoryRepository` maps this data into Neo4j and reads it back by `conversationId`.

Flow of a turn:

```text
request(conversationId="lesson-42", user="What am I learning?")
   -> advisor fetches history from repository
   -> ChatMemory builds corresponding context
   -> ChatClient sends prompt to model
   -> advisor writes the messages of the turn it observes
   -> repository saves data to Neo4j
   -> subsequent request retrieves again by the same conversationId
```

Do not confuse **history stored in the graph** with **every event that ever occurred in the application**. When `MessageWindowChatMemory` trims turns, the repository receives the trimmed snapshot. If you need full history for auditing or recovery, use a dedicated event/chat history store or an appropriate Session Memory model.

### Core repository operations

```java
List<Message> history = repository.findByConversationId(conversationId);

repository.saveAll(conversationId, updatedMessages);

repository.deleteByConversationId(conversationId);
```

`saveAll(id, messages)` writes the **entire list state** for the conversation, not an incremental append per message. If `[U1, A1]` is currently stored and you call `saveAll(id, [U2])`, the old list may be replaced by `[U2]`. Normally, go through `chatMemory.add(id, message)` to apply the window policy. Concurrent updates to the same ID still require separate coordination.

## 4. Setting Up Spring Boot and Connecting to Neo4j

Assume a Spring Boot project with Java 17+ and a compatible Spring AI version managed via `spring-ai-bom`. To store chat memory in a graph, add the starter:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-neo4j'

    // Only needed when calling an LLM via ChatClient in the same application:
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

If using Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-neo4j</artifactId>
</dependency>
```

The dependencies above assume the project **already** declares a compatible BOM and Spring Boot starter; do not mix Spring AI 1.x, 2.0.x, and 2.1.x on the same classpath. To run direct repository tests, you do not need an AI model or API key. Only `ChatClient` requires a model starter/provider and model access configuration.

In `application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}

  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

`spring.neo4j.*` is the Neo4j driver configuration managed by Spring Boot. Set `NEO4J_PASSWORD` and (if using the provider in the example) `OPENAI_API_KEY` via environment variables or a secret manager. Never write real passwords into Git repositories, shared YAML files, or logs. When running only `ChatMemoryRepository` tests, you can omit the OpenAI starter and the `spring.ai.openai` section.

The Neo4j Chat Memory starter provides **auto-configuration** for `Neo4jChatMemoryRepository`. When properly configured and the Neo4j connection works, Spring AI can use this repository instead of the default in-memory repository. Avoid declaring another `ChatMemoryRepository` unless you intentionally manage selection.

### Declaring `ChatMemory` and the advisor

Create `MemoryConfiguration.java` under a package scanned by Spring Boot:

```java
package com.example.ai;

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
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem("You help with learning Java and Spring AI.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

The `ChatMemoryRepository` bean is injected from the starter's auto-configuration. The `ChatMemory` bean created by the application only configures the `maxMessages(12)` policy. This is a **message count**, not tokens, turns, or total database nodes. When memory is trimmed, repository graph data can also be replaced according to the new snapshot.

In an API handling individual requests, always pass a specific ID:

```java
String response = chatClient.prompt()
        .user(userText)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In newer Spring AI releases of this API, `ChatMemory.CONVERSATION_ID` is a **required** parameter for the memory advisor; there is no shared default ID. On the server, verify that the current user is authorized for that `conversationId`.

### Creating the repository manually without auto-configuration

If you already have a Neo4j `Driver` bean and need to manage repository creation yourself:

```java
import org.neo4j.driver.Driver;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.neo4j.Neo4jChatMemoryRepository;

ChatMemoryRepository repository = Neo4jChatMemoryRepository.builder()
        .driver(driver)
        .build();
```

Use this only as an **alternative** to auto-configuration, not alongside creating two identical repositories. In a production application, manage `Driver` as a shared bean to leverage connection pooling and lifecycle management.

## 5. Default Labels and Configuration

Neo4j does not use tables like relational databases. It attaches labels to nodes and stores properties as key–value pairs. Spring AI allows overriding the label names used by `Neo4jChatMemoryRepository`:

| Configuration property | Default label | Purpose |
| --- | --- | --- |
| `spring.ai.chat.memory.repository.neo4j.session-label` | `Session` | Conversation node. |
| `spring.ai.chat.memory.repository.neo4j.message-label` | `Message` | Message node. |
| `spring.ai.chat.memory.repository.neo4j.tool-call-label` | `ToolCall` | Tool call node. |
| `spring.ai.chat.memory.repository.neo4j.tool-response-label` | `ToolResponse` | Tool result node. |
| `spring.ai.chat.memory.repository.neo4j.metadata-label` | `Metadata` | Metadata node. |
| `spring.ai.chat.memory.repository.neo4j.media-label` | `Media` | Media node. |

For example, to distinguish application labels in a shared database:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          neo4j:
            session-label: AiConversation
            message-label: AiChatMessage
            tool-call-label: AiToolCall
            tool-response-label: AiToolResult
            metadata-label: AiMessageMetadata
            media-label: AiMedia
```

Label names must be **valid Neo4j identifiers**: starting with a letter or underscore, followed only by letters, digits, or underscores. Invalid values trigger an `IllegalArgumentException` at startup.

**Changing labels on a system with existing data is not a harmless change.** Queries and indexes may point to different labels, making old history unreadable under the new configuration. Plan a migration and test reading back before renaming labels. The repository automatically ensures indexes for `conversationId` and the **message index**; it does not run SQL schemas, but still requires appropriate Neo4j connection and privilege grants.

## 6. Hands-on Direct Message Write, Read, and Delete

This is a repository check without calling an LLM. It can be used in an integration test or a test service. Use a randomly generated ID to avoid overwriting real user conversations:

```java
package com.example.ai;

import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

public class Neo4jMemoryProbe {

    private final ChatMemoryRepository repository;

    public Neo4jMemoryProbe(ChatMemoryRepository repository) {
        this.repository = repository;
    }

    public void verifyRoundTrip() {
        String id = "lesson-neo4j-" + UUID.randomUUID();

        try {
            repository.saveAll(id, List.of(
                    new UserMessage("I am learning Spring AI."),
                    new AssistantMessage("I will remember the lesson context.")
            ));

            List<Message> restored = repository.findByConversationId(id);
            if (restored.size() != 2
                    || restored.get(0).getMessageType() != MessageType.USER
                    || restored.get(1).getMessageType() != MessageType.ASSISTANT) {
                throw new IllegalStateException(
                        "Did not restore expected message count or roles");
            }

            System.out.println("ID: " + id);
            for (Message message : restored) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }
        }
        finally {
            // Clean up only the test data created by this example.
            repository.deleteByConversationId(id);
        }
    }
}
```

When running, invoke `verifyRoundTrip()` from a test or test bean with an injected `ChatMemoryRepository`. All operations go through the **same Neo4j driver/database**. You should get back the two messages in order: `USER`, then `ASSISTANT`. This is only a baseline check; for messages with metadata, media, or tool calls, also verify those subcomponents.

To test **recovery across restarts**, split this into two **separate** steps:

1. Use a fixed test ID under your control. Write messages to Neo4j and stop the application **without deleting the ID**.
2. Restart the application using the same Neo4j configuration and call `findByConversationId(id)`. Data should persist if the database remains intact and no deletion/schema change occurred. At the end of the test, call `deleteByConversationId(id)` to clean up your test ID.

Do not use the `finally` block from the first example in a restart test, because it intentionally deletes the data as soon as the probe finishes. Also avoid testing with an `InMemoryChatMemoryRepository` or an ephemeral Neo4j container whose volume is wiped on restart.

## 7. Inspecting the Graph with Cypher

Neo4j Browser or a Cypher console helps confirm that the conversation became linked nodes. After writing a **test** conversation, supply the `conversationId` parameter and run the following read-only query using the **default labels**:

```cypher
MATCH (s:Session {id: $conversationId})-[:HAS_MESSAGE]->(m:Message)
RETURN s.id AS conversationId,
       properties(m) AS messageProperties
LIMIT 20;
```

To inspect nodes linked to each message:

```cypher
MATCH (s:Session {id: $conversationId})-[:HAS_MESSAGE]->(m:Message)
OPTIONAL MATCH (m)-[r]->(part)
RETURN properties(m) AS messageProperties,
       type(r) AS relationshipType,
       labels(part) AS partLabels,
       properties(part) AS partProperties
LIMIT 50;
```

The second query helps explore the actual relationships of the running version. It may return multiple rows for the same message because one message can have multiple subcomponents. Sub-labels or property names may vary by version and configuration.

**Note on ordering:** `LIMIT` does not define Cypher result ordering. Spring AI documentation guarantees `Neo4jChatMemoryRepository` returns messages in ascending message index order via `findByConversationId`; if writing custom Cypher to export transcripts, inspect the **actual index property name** in the graph and specify an explicit `ORDER BY`. Do not rely on UI node display order as conversation order.

If you changed `session-label` or `message-label`, replace `Session` and `Message` in Cypher with the new labels. Never concatenate user-supplied `conversationId` strings into Cypher; always use **parameters** and enforce authorization checks on the application side.

### What should you observe after writing data?

- There is one conversation node matching the test ID.
- Message nodes are attached to the conversation via `HAS_MESSAGE`.
- Text/role data and ordering index exist in message properties according to the actual schema.
- Subcomponents such as metadata, media, and tool calls appear when input messages contain relevant data and the backend supports storing them.
- After `deleteByConversationId(id)`, querying the test ID again no longer returns that history.

Do not manually edit or delete internal repository nodes via Cypher while `ChatMemory` is actively using them. To delete a conversation, use the repository/application API with authorization checks to avoid corrupting relationships or leaving orphan nodes.

## 8. Tool Calls: Backend Support Still Requires Advisor Visibility

An `AssistantMessage` can request a tool call, while the tool's result resides in a `ToolResponseMessage`. Spring AI 2.0 documentation specifies Neo4j, Redis, and InMemory as built-in repositories capable of storing **all message types for tool calling**, unlike some JDBC/Cassandra/MongoDB repositories in the legacy chat memory API.

However, that **does not mean** every conversation through `ChatClient` automatically contains full tool nodes. By default in Spring AI 2.0, `MessageChatMemoryAdvisor` runs **outside** the `ToolCallingAdvisor` loop: it only sees the `UserMessage` and the final `AssistantMessage` of the turn. Intermediate tool calls and tool responses do not enter the repository.

```mermaid
flowchart TD
    U["USER asks order status"] --> MA["Default memory advisor"]
    MA --> TL["ToolCallingAdvisor loop"]
    TL --> TC["ASSISTANT calls getOrder"]
    TC --> TR["TOOL returns result"]
    TR --> TA["ASSISTANT final answer"]
    TA --> MA
    MA --> NR["Neo4j: saves USER + final ASSISTANT"]
```

In **Spring AI 2.0.x**, if you truly need to persist the full tool chain, place the memory advisor inside the tool loop with an order higher than `ToolCallingAdvisor.DEFAULT_ORDER`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

// Spring AI 2.0.x; ChatModel and ChatMemory configured.
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build();
```

If using the `ToolCallingAdvisor` auto-registered by `ChatClient`, Spring AI 2.0 handles disabling internal history to avoid duplicate writes when the memory advisor sits inside the tool loop. If building a custom tool advisor, check `disableInternalConversationHistory()`. In Spring AI 1.x, the tool loop runs at the model layer, so advisors cannot observe intermediate steps this way.

After configuring, verify by reading back `findByConversationId(id)` and comparing tool call IDs, tool names, arguments/results, and ordering. Backend **support** for tool messages only describes serializer capability; actual persistence in a live application also depends on advisor flow, model, and version.

## 9. How Does Neo4j Chat Memory Differ from Neo4j Vector Store?

These serve two different roles even when both use Neo4j:

| Aspect | `Neo4jChatMemoryRepository` | `Neo4jVectorStore` |
| --- | --- | --- |
| Primary data | List of `Message` items by `conversationId` | `Document` or chunks with embeddings. |
| Retrieval goal | Fetch ordered history to build the conversation prompt | Find passages close in vector space by content/semantics. |
| API suite | `ChatMemoryRepository`, `ChatMemory`, memory advisors | `VectorStore` and corresponding retrieval advisors. |
| Conversation order | Crucial; repository reads by message index | Results are typically ranked by similarity, not conversation order. |
| Embedding model requirement | Not required to store regular messages | Requires an embedding model and properly configured vector index. |
| Tool transcript reconstruction | Can store tool message structure in the legacy API when observed by the advisor | Does not guarantee sequential reconstruction of a tool-calling turn. |

**`Neo4jChatMemoryRepository` does not automatically generate vector embeddings, find "similar past chats," or construct a knowledge graph from text.** For long-term semantic memory, combine `VectorStoreChatMemoryAdvisor` with a `Neo4jVectorStore` or another vector store. Each source needs its own tenant constraints, returned-data limits, and retention policies.

For example, a `MessageWindowChatMemory.maxMessages(12)` window retains recent turns. A vector store finds passages describing learning preferences from distant history. Before inserting those passages into the prompt, the application bounds the result count and token budget. Vector retrieval can miss items or match false positives, so authoritative business facts such as permissions, payments, or order status must come from trusted systems of record.

## 10. Multiple Replicas, Cost, and Consistency

Unlike `InMemoryChatMemoryRepository`, Neo4j is an external service. If two Spring Boot replicas connect to the **exact same Neo4j database** and schema, conversation data can be read by both replicas even if one pod restarts. This does not automatically guarantee valid ordering when two requests write to the same conversation concurrently.

```mermaid
flowchart TD
    U["User / conversationId"] --> LB["Load balancer"]
    LB --> A["Pod A: ChatMemory"]
    LB --> B["Pod B: ChatMemory"]
    A --> D[("Shared Neo4j database")]
    B --> D
```

**Concurrent update risk:** `MessageWindowChatMemory.add` may perform a read-history → append → trim-window → `repository.saveAll` sequence. Two parallel requests with the same ID can read the same stale snapshot and overwrite each other. The fact that each Neo4j operation is transactional does not automatically make the **entire application-level read-modify-write sequence** atomic.

Solutions depend on scale: serialize turns by `conversationId`, use partitioned queues, distributed locks across instances, or appropriate versioning/transaction mechanisms. Do not rely on local JVM locks when running multiple pods. Also handle timeouts/retries carefully to avoid writing duplicate turns.

Costs to monitor:

- **Connections and I/O:** Neo4j incurs network round-trips, latency, and database resources; the `Driver` pool should be shared and tuned appropriately.
- **Graph size:** Conversations, messages, metadata/tool/media nodes, and indexes all consume storage. `maxMessages` limits messages per conversation, not the number of conversations or individual message sizes.
- **LLM tokens:** Durable Neo4j storage does not automatically reduce tokens; each advisor turn can re-send history and retrieved context. Monitor `promptTokens` and provider billing.
- **Backups, retention, and migrations:** Plan Neo4j backup/restore, schema/index upgrades, on-demand deletion policies, and restore verification.

## 11. Privacy and Data Safety

Conversations can contain usernames, customer data, internal code, or sensitive tool results. When stored as graph nodes, risks also arise if a Cypher query traverses relationships across multiple conversations. The repository only groups by `conversationId`; **an ID is not an authorization mechanism**.

Required practices:

1. Generate or validate `conversationId` server-side, checking ownership and tenant on **every** read, write, and delete operation.
2. Configure Neo4j accounts with **least privilege**, separate staging and production environments, and use TLS over untrusted networks.
3. Never write API keys, passwords, login tokens, or unnecessary sensitive data into messages, metadata, or tool results.
4. Design deletion, retention, and backup policies. Calling `chatMemory.clear(id)` affects only the active store; it does not automatically purge copies in logs, backups, or vector stores.
5. If building a knowledge graph or extended queries in the same database, always constrain results by tenant/ACL. Graph path traversals must never exceed the caller's permission scope.
6. Avoid logging raw transcripts; monitor message counts, latency, errors, costs, and tokens in aggregate to prevent accidentally leaking sensitive data into telemetry.

## 12. Common Issues

| Symptom | Possible cause | Troubleshooting |
| --- | --- | --- |
| Cannot inject `Neo4jChatMemoryRepository` | Missing starter or auto-configuration excluded | Verify dependencies, Spring AI BOM/Boot compatibility, and startup logs. |
| Neo4j connection failure | Wrong URI/credentials, network, TLS, or database not ready | Verify environment variables, Bolt connectivity, and account permissions. |
| Cypher query returns 0 despite app writes | Wrong ID, database, or label, or trimmed/deleted by memory | Check `findByConversationId(id)`, label config, and indexes; use a valid test ID. |
| Cypher syntax error related to dynamic labels | Neo4j server does not support the syntax used by the Spring AI version | Check the Neo4j server/driver/Spring AI compatibility matrix; upgrade or align stack versions. |
| Missing tool nodes after tool-using chat | Default advisor runs outside the tool loop | Check advisor order and tool loop API; test direct round-trip against the repository. |
| Some tool/metadata/media fields lost | Serializer does not support the concrete value types or version mismatch | Round-trip test each field; sanitize/normalize metadata appropriately. |
| Chatbot forgets older history | `MessageWindowChatMemory` evicted older data | Increase window reasonably or persist separate event history combined with summaries/vector recall. |
| Two requests for the same ID drop a turn | Read-modify-write race on snapshot | Serialize by conversation or use shared concurrency coordination. |
| Old conversations disappear after renaming labels | Queries no longer match old data labels | Plan data migration; never rename labels ad hoc in production. |
| Old chats missing after switching to Session Memory | Chat memory repository and session repository use different schemas | Design a dedicated import/migration process; do not assume automatic conversion. |

## 13. Hands-On Exercises and Check Questions

**Exercise 1 — Round-trip:** Use `Neo4jMemoryProbe` from Section 6. Write two messages and read them back; verify count, `MessageType`, text, and order. Open Neo4j Browser to inspect nodes by ID; clean up data using the repository API afterward.

**Exercise 2 — Window:** Create `MessageWindowChatMemory.maxMessages(4)`, add three consecutive user/assistant pairs with the same ID, and read back with `chatMemory.get(id)`. Compare the turns remaining in memory with `Message` nodes after window trimming; explain why the Neo4j store still may not hold full history.

**Exercise 3 — Multiple instances:** Run two Spring Boot instances connected to Neo4j. Send a message to A, then read from B using the same ID. Restart A and confirm B can still read it; then send two concurrent requests with the same ID to observe how the application must coordinate ordering.

**Exercise 4 — Tool loop:** In Spring AI 2.0.x, compare the default memory advisor (outside the tool loop) with an inside-loop configuration. Inspect tool-call IDs/results in both the repository and the graph; do not rely solely on node counts.

**Exercise 5 — Semantic storage:** Create a query requiring information from a much older chat turn. Distinguish retrieving **ordered messages** from `Neo4jChatMemoryRepository` from using a vector store to find **relevant passages**. Propose result/token limits and authorization filters.

An implementation passes when you have evidence of reading back messages with accurate roles and order, querying the graph by the right `conversationId`, preventing cross-user data leaks, surviving restarts with a durable database, controlling concurrent writes, and knowing when tool transcripts are not recorded.

## 14. References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `Neo4jChatMemoryRepository`, starter, builder, labels, indexes, `ChatMemory`, API versions, and Session Memory.
- [Spring AI — Tool Calling: Memory and the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): advisor placement, tool messages, and supported backends.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, `SessionRepository` architecture, and available session repositories.
- [Spring AI — Neo4j Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/neo4j.html): Neo4j driver configuration and separate vector memory system.
- [Neo4j — Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): `MATCH`, parameters, labels, `ORDER BY`, and graph inspection.
