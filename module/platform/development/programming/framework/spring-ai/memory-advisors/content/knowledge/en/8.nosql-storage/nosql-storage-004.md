# RedisChatMemoryRepository and Supported Version Conditions

When a conversational application runs across multiple instances, keeping history in each process's RAM means `ChatClient` calls may not see the same context. **`RedisChatMemoryRepository`** is a **`ChatMemoryRepository`** implementation in Spring AI that stores conversation messages on **Redis Stack** so multiple processes can access a shared data store. However, you cannot simply add a dependency named Redis and expect it to work across every Spring AI version and every Redis server. You must check the **Spring AI version, starter name, configuration prefix, required Redis modules, and API evolution**.

This lesson belongs to the **NoSQL Storage** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The overall goal of the module is to manage context via **`ChatMemory`**, **`ChatMemoryRepository`**, and **`Advisor`**s attached to **`ChatClient`**, practice window bounds, combine semantic retrieval with a **Vector Store**, and address privacy, cost, and consistency. Here, we focus specifically on `RedisChatMemoryRepository`, how to configure it, and how to decide on using it as Spring AI evolves its memory API across versions.

> **Key points before starting:** Spring AI 2.0 docs cover `RedisChatMemoryRepository` using **Redis Stack 7.0+** with **RedisJSON** and **Redis Query Engine**. Starting in **2.0.1**, the Redis chat memory configuration prefix changed. Starting in **2.1.0**, `ChatMemory` and its related repositories are marked deprecated in favor of **Session Memory**, with legacy APIs scheduled for removal in 3.0.0. Always consult the documentation for your **exact project version** before choosing an implementation approach.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`RedisChatMemoryRepository`** from **`ChatMemory`**, **`MessageWindowChatMemory`**, **`MessageChatMemoryAdvisor`**, and a Vector Store.
2. Identify version support conditions and explain the configuration prefix change before and after **2.0.1**.
3. Provision a Redis Stack instance with the required modules instead of relying on a barebones Redis server.
4. Add the Redis chat memory repository starter via Maven with a compatible Spring AI BOM.
5. Configure host, port, ACLs, password, search index, key prefix, TTL, and query limits.
6. Use the Redis repository from the Spring context to save/read messages by conversation ID and attach it to `ChatClient` via an Advisor.
7. Verify persisted data, expiration, conversation ID scoping, consistency, and durability boundaries.
8. Recognize when to keep the legacy memory API for maintenance and when to prepare a migration to Session Memory.

Prerequisites: Java, Spring Boot, Maven, Spring AI message types, and basic Redis operations.

## 2. Where Does Redis Fit in the Conversation Flow?

~~~mermaid
flowchart TD
    U["User sends message + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <-->|"get / add / clear"| M["ChatMemory<br/>MessageWindowChatMemory"]
    M <-->|"read / save / delete"| R["RedisChatMemoryRepository"]
    R <-->|"RedisJSON + Redis Query Engine"| S[("Redis Stack")]
    A --> L["ChatModel"]
    L --> A
    A --> C
    C --> U
    Q["Authorized advanced query task"] -->|"AdvancedRedisChatMemoryRepository"| R
~~~

| Component | Responsibility | Misconceptions to avoid |
|---|---|---|
| **ChatModel** | Calls the AI model and receives responses | Does not create conversation memory by itself |
| **ChatClient** | Builds prompts and applies Advisors | Does not decide the Redis store on its own |
| **MessageChatMemoryAdvisor** | Fetches and writes history for each `ChatClient` call | Tool-call persistence depends on Advisor placement and version |
| **ChatMemory** | Interface for managing messages by conversation ID | Not a Redis client |
| **MessageWindowChatMemory** | Keeps a window of the most recent messages | Not a token limit or a complete transcript archive |
| **RedisChatMemoryRepository** | Reads, writes, and deletes messages in Redis Stack | Does not authenticate the owner of a conversation ID |
| **AdvancedRedisChatMemoryRepository** | Provides extended queries by content, type, time, and metadata | Does not replace access control enforcement |
| **Vector Store** | Searches data by embedding similarity | Not equivalent to storing ordered message history |

`RedisChatMemoryRepository` stores messages as **JSON documents** and uses a **search index** for query operations. It fits scenarios needing low latency and shared memory access. Redis can act as a cache or a durable store depending on operational setup, but **storing in Redis does not automatically guarantee survival across every restart or outage**.

## 3. Version Support Conditions in Spring AI

Seeing a class name mentioned in documentation is not enough to conclude it exists in your project's version. Deciding to use `RedisChatMemoryRepository` must start by **identifying your exact Spring AI BOM and active dependencies**.

| Version line | Status to know | Action |
|---|---|---|
| **Spring AI 1.0.x** | 1.0 Chat Memory docs do not list `RedisChatMemoryRepository` as a built-in repository | Do not copy Redis examples from 2.0 docs assuming the class/starter exists; verify actual artifacts |
| **Spring AI 2.0.0** | 2.0 docs introduce `RedisChatMemoryRepository` and the Redis starter; config prefix in 2.0.0 docs is `spring.ai.chat.memory.redis.*` | Use the configuration matching 2.0.0 |
| **Spring AI 2.0.1+ in 2.0 line** | 2.0.1 Upgrade Notes rename the auto-configuration module and prefix to `spring.ai.chat.memory.repository.redis.*` | Use the new prefix; do not confuse with the old module name |
| **Spring AI 2.1.0+** | `ChatMemory`, `MessageChatMemoryAdvisor`, and legacy memory repositories including Redis are marked **deprecated** | For new projects, inspect **Session Memory** and the replacement roadmap; for existing apps, plan migration |
| **Planned Spring AI 3.0.0** | Docs announce plans to **remove** legacy `ChatMemory`/repository APIs in 3.0.0 | Do not design new systems with a long-term dependency on APIs scheduled for removal |

**Be cautious with version milestones:** this table reflects official docs checked at the time of writing. It is **not a guarantee** for every snapshot, milestone, or future release. If an app is on 1.x, a community plugin might offer a custom Redis mechanism; that does not make it the official Redis starter documented for Spring AI 2.0.

### 3.1. Specific changes in 2.0.1

The upgrade notes state the renaming of the **auto-configuration module**:

~~~text
Before 2.0.1:
  spring-ai-autoconfigure-model-chat-memory-redis
  spring.ai.chat.memory.redis.*

From 2.0.1:
  spring-ai-autoconfigure-model-chat-memory-repository-redis
  spring.ai.chat.memory.repository.redis.*
~~~

The **starter** name used in the Redis docs is:

~~~text
org.springframework.ai:spring-ai-starter-model-chat-memory-repository-redis
~~~

**Do not confuse the starter name with the auto-configuration module name.** The starter is the dependency typically chosen by a Spring Boot application; the auto-configuration module is part of the feature's internal dependency structure. For 2.0.1, the docs mention temporary compatibility support for the old name/prefix, while also announcing that compatibility classes will be removed in a future release.

### 3.2. What does deprecated mean?

`deprecated` means the legacy API may remain present to ease transitions, but **should not be treated as a long-term architectural target**. Spring AI 2.1 introduces **Session Memory**, where a session logs events and builds a view for prompt assembly. At the time the 2.1 docs describe the transition, a **Redis session store is not yet available as a complete one-to-one replacement** and is listed as planned.

Thus there are two distinct decisions:

- **Maintaining an existing application:** you may continue using `RedisChatMemoryRepository` on supported versions while tracking deprecations and testing before upgrades.
- **New designs or major upgrades:** prioritize checking the Session Memory mechanisms supported in your target version; choose the legacy Redis repository only if you accept future migration costs and have checked the status of a Redis session store.

Do not swap `RedisChatMemoryRepository` for a similarly named Session Memory class without verifying that it actually exists in your specific dependency version.

## 4. Server Requirements: Redis Stack, RedisJSON, and Query Engine

`RedisChatMemoryRepository` **requires more than a Redis server offering basic string and hash commands**. According to the documentation, this implementation uses JSON documents and a Redis search index, requiring:

1. **Redis Stack 7.0 or newer** or a compatible managed Redis service offering equivalent capabilities.
2. **RedisJSON** to store/query JSON structures.
3. **Redis Query Engine / RediSearch** to build indexes and execute searches.
4. Network reachability and an account permitted to connect, read/write data, and create indexes if auto-initialization is enabled.
5. An appropriate **Jedis** client; the official starter pulls in the matching dependency.

Therefore, running the default `redis:7` image is **not sufficient proof** that RedisJSON and search indexing are enabled. For cloud-managed Redis services, verify the actual version and enabled modules rather than inferring from the service name.

### 4.1. Local lab environment with Docker

A simple local example:

~~~bash
docker run --name spring-ai-memory-redis \
  -p 127.0.0.1:6379:6379 \
  -d redis/redis-stack-server:latest
~~~

The `latest` image above is for learning; in reproducible environments, **pin a verified version or digest**, and configure a volume/Redis persistence if data must survive container replacement.

Verify the server and modules (when `redis-cli` is available in the container):

~~~bash
docker exec spring-ai-memory-redis redis-cli PING
docker exec spring-ai-memory-redis redis-cli MODULE LIST
~~~

You should see `PONG` and confirm the server includes **JSON** and **Search** capabilities. Displayed module names may vary across distributions. If modules are missing, switch images/services or enable the required modules.

**Security:** the local Docker command binds only to loopback and configures no password. Do not expose this snippet directly to the Internet or store real user data; production systems require private networking, ACLs, secrets, and TLS.

## 5. Adding the Starter with the Spring AI BOM

For a Spring Boot project with a compatible Spring AI 2.0.x line, add the BOM and the Redis starter. Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-redis</artifactId>
    </dependency>

    <!-- Only needed if the application calls an OpenAI model -->
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

`spring-ai.version` is a project property that must point to an actual released version compatible with your Spring Boot version. If you are only testing **`ChatMemoryRepository`** and Redis, you do **not need to call a model or supply an API key**, although a full app still needs an appropriate model starter.

Do not pin an arbitrary version on the Redis starter while the BOM manages other components at a different version. If Maven reports **Could not find artifact**, check the exact version, repository source (release/milestone), and that version's documentation. This is usually a **version/artifact** issue rather than a Redis connection failure.

### 5.1. Verifying dependencies before writing code

In a working Maven project, inspect the dependency tree:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

In the output, confirm that the Redis starter and related libraries resolve to the same version family. If following 2.0.1+ docs, note that the new auto-configuration module name includes **repository**. When upgrading, consult the **Upgrade Notes** for that exact version; never read a class name from the latest docs page and assume an older project already has it.

## 6. Configuring the Redis Repository by Version

### 6.1. Spring AI 2.0.1+ in the 2.0 line

Example **application.yml** using the new prefix:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            host: ${CHAT_REDIS_HOST:localhost}
            port: ${CHAT_REDIS_PORT:6379}
            username: ${CHAT_REDIS_USERNAME:}
            password: ${CHAT_REDIS_PASSWORD:}
            index-name: spring-ai-memory-idx
            key-prefix: spring-ai-memory:
            time-to-live: 24h
            initialize-schema: true
            max-conversation-ids: 1000
            max-messages-per-conversation: 1000
~~~

Example values are configured for a lab environment. **CHAT_REDIS_PASSWORD** must never be stored in plaintext in Git. In production, use a secret manager; verify ACL rules and TLS settings on the Redis service. If local development has authentication disabled, omit username/password instead of setting empty strings.

| Property under `spring.ai.chat.memory.repository.redis` | Purpose | Documented default |
|---|---|---|
| `host` | Redis hostname | `localhost` |
| `port` | Redis port | `6379` |
| `username` | Redis ACL username | Unset |
| `password` | Redis password | Unset |
| `index-name` | Search index name holding memory data | `chat-memory-idx` |
| `key-prefix` | Prefix for message store keys | `chat-memory:` |
| `time-to-live` | TTL for memory entries, e.g. `24h` or `30d` | No automatic expiration |
| `initialize-schema` | Create the index on startup if missing | `true` |
| `max-conversation-ids` | Maximum number of IDs returned when listing | `1000` |
| `max-messages-per-conversation` | Maximum messages returned when querying a conversation | `1000` |

**Note:** `max-messages-per-conversation` configures the query result limit in the Redis repository; `MessageWindowChatMemory.maxMessages(...)` is the window policy enforced by `ChatMemory`. Both relate to message counts, yet **they are neither the same property nor do they have the same meaning**.

### 6.2. For Spring AI 2.0.0: legacy prefix

2.0.0 documentation describes these properties:

~~~yaml
spring:
  ai:
    chat:
      memory:
        redis:
          host: localhost
          port: 6379
          index-name: spring-ai-memory-idx
          key-prefix: spring-ai-memory:
          time-to-live: 24h
          initialize-schema: true
~~~

This example is **specifically for the legacy configuration branch**. On 2.0.1+, use the new prefix from Section 6.1. Do not leave both property groups active without understanding precedence; you might accidentally connect to the wrong server or apply the wrong TTL.

### 6.3. Index name and key prefix

`index-name` identifies the search index created or used by the Redis repository; `key-prefix` scopes the application's key namespace. When multiple environments share a Redis instance, separate index/prefix values for **dev**, **staging**, and **production**, and isolate permissions where required.

Setting a prefix **does not create user-level authorization**. Do not assume users are isolated merely because conversation IDs have different prefixes; real protection requires authorization checks at the API/service layer and, when needed, store/ACL isolation in Redis.

### 6.4. What does initialize-schema mean in Redis?

`initialize-schema=true` here does not create SQL tables. It lets auto-configuration **create the Redis search index** if the index does not yet exist. In production, if index management is governed separately, consider `false` and ensure the index is pre-created with the right schema.

Index creation failures can stem from a **missing Redis Query Engine**, insufficient permissions, or an incompatible pre-existing index; do not fix them by disabling initialization and skipping query verification.

## 7. Creating ChatMemory with the Redis Repository

With a valid starter and properties, Spring Boot provides the matching **`ChatMemoryRepository`** bean. The application can construct `ChatMemory` through the interface, keeping memory usage code independent of the backend.

~~~java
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
}
~~~

This snippet does not manually instantiate `InMemoryChatMemoryRepository`. If legacy code declared an in-memory repository bean and the Redis starter also creates one, resolve the duplicate beans or remove the unneeded bean. Verify that the injected repository is actually **`RedisChatMemoryRepository`** when intending to persist to Redis.

In some Spring AI configurations, `ChatMemory` can be auto-configured when a repository is present. The example above shows how to **explicitly set the window size**. Avoid declaring redundant duplicate `ChatMemory` beans in your project configuration.

### 7.1. Connecting ChatClient via an Advisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

On an authenticated request, pass `conversationId` to the Advisor:

~~~java
String answer = chatClient.prompt()
        .user("Explain RedisChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Every call using the memory advisor must attach a valid conversation ID. This example uses the legacy `ChatMemory` API; on versions migrated to Session Memory, API names and Advisor wiring must follow the migration guide.

**Integration rule:** once the Advisor records the current turn's history, do not also call `memory.add(...)` to double-write the same messages without deduplication. Also, do not assume intermediate tool requests/responses within a turn are always saved: behavior depends on the Spring AI version and the Advisor's ordering relative to the tool-calling loop.

## 8. Verifying RedisChatMemoryRepository Independently of ChatModel

To verify Redis is storing messages, you **do not need to send requests to a real model**. Use the `ChatMemory` and repository beans directly and perform read/write operations. With Spring Boot, you can define an internal probe service:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.stereotype.Service;

@Service
public class RedisMemoryProbe {

    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public RedisMemoryProbe(
            ChatMemory memory,
            ChatMemoryRepository repository) {
        this.memory = memory;
        this.repository = repository;
    }

    public void writeSample() {
        memory.add("redis-lab-01", List.of(
                new UserMessage("I am learning Spring AI."),
                new AssistantMessage(
                        "You can use ChatMemory to store context.")
        ));
    }

    public List<String> conversationIds() {
        return repository.findConversationIds();
    }

    public int messageCount() {
        return memory.get("redis-lab-01").size();
    }

    public void removeSample() {
        memory.clear("redis-lab-01");
    }
}
~~~

To verify, **invoke `writeSample()` exactly once in a test environment**, then check `messageCount()` and `conversationIds()`. With an active Redis repository and an unexpired TTL, `redis-lab-01` history will contain two messages; the ID list should include `redis-lab-01`, provided the result count hasn't exceeded the query limit and pushed that ID out of the returned set.

Do not place `writeSample()` in a recurring startup hook during a restart-persistence test. If sample data is re-written on every boot, you cannot tell whether you are reading old data or newly created data.

### 8.1. Cross-process verification scenario

1. Start Redis Stack with your chosen index, prefix, and credentials.
2. Start application instance **A**, call `writeSample()`, and confirm `messageCount() == 2`.
3. Stop **A**; keep the Redis server and data running.
4. Start application instance **B** with the same Redis host, index, prefix, and configuration; **only call `messageCount()`**, without writing sample data.
5. Confirm history still holds two messages while within the TTL window.
6. Call `removeSample()` and confirm the conversation ID and messages are removed from the active store.

This scenario proves **shared data across application processes** while Redis stays running. To verify **durability across restarts of Redis itself**, also verify RDB/AOF snapshots, volumes, and Redis's actual persistence configuration.

### 8.2. TTL test

In a test environment, configure a short TTL (e.g. `30s` if the backend supports that `Duration`), save a new conversation, confirm immediate readability, and read again after expiration. Depending on write timing and per-key expiration rules, some messages may expire before others. Do not rely on this test to assume an entire conversation expires atomically as a single unit.

**TTL does not replace controlled data deletion policies.** If a user requests full deletion of their data, also account for backups, logs, transcripts, and Vector Store data outside Redis.

## 9. Advanced Queries with AdvancedRedisChatMemoryRepository

Beyond basic `ChatMemoryRepository` operations, Spring AI 2.0 describes **`AdvancedRedisChatMemoryRepository`**. This interface supports searching by message type, content, time, and metadata using Redis's search index.

Conceptual API example (requires exact imports from your active version):

~~~java
AdvancedRedisChatMemoryRepository advancedRepo =
        (AdvancedRedisChatMemoryRepository) repository;

// Find messages containing content related to Spring AI.
List<MessageWithConversation> results =
        advancedRepo.findByContent("Spring AI", 50);

// Find user messages within the scope managed by the repository.
List<MessageWithConversation> userMessages =
        advancedRepo.findByType(MessageType.USER, 100);
~~~

**Do not blindly cast an arbitrary `ChatMemoryRepository` to `AdvancedRedisChatMemoryRepository`**: if the actual bean is JDBC or in-memory, the cast will fail. Use advanced features only when you have confirmed the active implementation supports this interface. Because results from these methods can span **multiple conversations**, any API exposing them must filter by ownership/tenant before returning data.

### 9.1. Metadata indexing

A 2.0.1+ prefixed configuration:

~~~yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            metadata-fields:
              - name: category
                type: tag
              - name: priority
                type: tag
              - name: score
                type: numeric
~~~

Documented metadata index types include **tag**, **text**, and **numeric**. This is an index configuration for the Redis repository; it does not automatically create authentication or a Vector Store.

**Content search via Redis Query Engine differs from embedding retrieval via a Vector Store.** Full-text queries primarily match words and indexes; semantic search generally requires embeddings and similarity scoring. Do not equate `findByContent` with vector similarity search.

## 10. TTL, Message Window, and Query Limits Are Three Distinct Concepts

| Mechanism | Where applied | Example | Effect |
|---|---|---|---|
| **TTL** | Redis repository / stored entries | `time-to-live: 24h` | Entries may be evicted by Redis upon expiration |
| **Message window** | `MessageWindowChatMemory` | `maxMessages(12)` | Keeps recent conversation history by message count |
| **Read limit** | Redis repository | `max-messages-per-conversation: 1000` | Caps how many messages a query can return |
| **ID listing limit** | Redis repository | `max-conversation-ids: 1000` | Caps how many IDs can be returned when listing |
| **Token limit** | Prompt/model policy outside repo | Measure input tokens before sending | Controls context-window fit and inference cost |

Suppose `maxMessages=12` and `time-to-live=24h`: you can lose messages either because the **window drops older messages** or because **Redis TTL expires**. The two mechanisms are independent; a message still within the last 12 messages whose TTL has expired cannot be recovered from Redis. Conversely, a long TTL does not keep messages beyond `maxMessages` in active memory.

If the application needs **full, long-term, exportable user transcripts**, create a dedicated business/audit history store. `RedisChatMemoryRepository` is meant for **model context**, not a guarantee of storing every message permanently.

## 11. Privacy, Consistency, and Operations

### 11.1. Authorization by conversation ID

`conversationId` is just a lookup key. When receiving an ID from an HTTP request, the application must authenticate and verify the conversation belongs to the current user/tenant **before** calling `memory.get(id)`, `memory.add(id,...)`, or `memory.clear(id)`.

Never expose `findConversationIds()` or global `findByContent` queries directly to regular users. They can return data belonging to other users. If you need a "My Conversations" screen, maintain a conversation catalog with `owner_user_id`, `tenant_id`, and `updated_at`, sorted and paginated at the application layer.

### 11.2. Protecting Redis and conversation data

Operational safeguards to apply:

- Place Redis in a private network, configure least-privilege ACLs, and enable TLS where appropriate.
- Read passwords from a secret manager; never store them in Git, print them in logs, or leak them in exception responses.
- Use distinct prefixes/indexes per environment; restrict index creation/deletion privileges.
- Maintain explicit TTL, retention, backup, recovery, and on-demand deletion policies.
- Control sensitive content inside messages and advanced queries, especially in logs and search outputs.
- Monitor memory usage, evictions, connections, indexes, latency, and message counts to forecast infrastructure costs.

### 11.3. Shared Redis does not automatically solve race conditions

Two concurrent requests for the same conversation ID can read the same stale history and both write updates. If the message-append flow performs **read → merge → write**, lost updates or out-of-order writes can occur depending on the implementation. Applications with strict consistency requirements must test under real concurrency with their exact repository/version and consider per-conversation serialization, idempotency keys for retries, or suitable synchronization strategies.

When using tool calls, streaming, or multi-step interactions, verify which message types the repository persists and which messages the Advisor actually observes. In newer versions, **the Memory Advisor's order relative to `ToolCallingAdvisor`** can determine whether only the final USER–ASSISTANT pair is stored or intermediate messages are recorded as well.

## 12. Common Errors and Root-Cause Isolation

| Symptom | Possible cause | What to check |
|---|---|---|
| Maven cannot find Redis starter | Spring AI version lacks the artifact or wrong repo/BOM | Check BOM/version and exact-version docs |
| Cannot find `RedisChatMemoryRepository` at compile time | API not in actual dependency, incompatible package/version | Inspect dependency tree instead of copying imports from other doc versions |
| Properties declared but have no effect | Using 2.0.0 prefix in 2.0.1+ or vice versa | Confirm exact version and supported prefix |
| `unknown command JSON.SET` or index creation fails | Redis lacks RedisJSON or Redis Query Engine | Check Redis Stack 7+, `MODULE LIST`, index permissions |
| Connection refused | Wrong host/port, server not running, wrong network/container address | Check Redis reachability from the app host |
| Authentication/ACL error | Wrong username/password or insufficient permissions | Verify secrets and ACLs without printing passwords |
| Memory still disappears between requests | Using `InMemoryChatMemoryRepository` or competing beans | Inspect injected bean and starter |
| Data disappears after some time | TTL expired, window eviction, deleted key, or Redis eviction policy | Check TTL, `maxMessages`, server metrics |
| Data lost when Redis restarts | Persistence disabled, container lacks volume, or data not flushed | Check RDB/AOF/volumes and durability settings |
| `findConversationIds` misses IDs | `max-conversation-ids` limit, TTL, or mismatched index | Check result limits and index |
| Conversations mixed across users | Reused IDs or missing owner/tenant verification | Bind IDs to server-verified identity |
| Deprecation warnings in 2.1 | API entering transition to Session Memory | Plan migration using Upgrade Notes |

**Recommended diagnostic order:** Spring AI version → starter/classpath → configuration prefix → Redis Stack/modules → authentication & network → actual injected bean → index/key prefix → TTL & window → conversation ID authorization.

## 13. Hands-On Exercises

### Exercise 1 — Identify the version

Given three projects: **Spring AI 1.0.x**, **2.0.0**, and **2.0.1**. Decide which projects can rely on official Redis integration docs; list the starter name and configuration prefix to check for each.

**Success criteria:** do not blindly apply 2.0 examples to a 1.0 project; distinguish **`spring.ai.chat.memory.redis`** from **`spring.ai.chat.memory.repository.redis`**.

### Exercise 2 — Start Redis Stack

Run Redis Stack locally in your learning environment, using `redis-cli PING` and `MODULE LIST` to confirm the JSON and Search modules. Explain why running a plain Redis server without these modules is insufficient.

**Success criteria:** state the requirements for Redis Stack 7.0+, RedisJSON, and Redis Query Engine.

### Exercise 3 — Test the repository

Add the matching Redis starter, configure index/prefix/TTL, and build `MessageWindowChatMemory` from `ChatMemoryRepository`. Write two USER–ASSISTANT pairs to `lab-redis-a` and one pair to `lab-redis-b`; read them back and list IDs.

**Success criteria:** IDs stay isolated, messages persist in the right repository; `maxMessages` bounds only each conversation's window.

### Exercise 4 — Distinguish TTL from window

Choose `maxMessages=4` and `time-to-live=24h`. Sequentially add six USER/ASSISTANT messages to the same ID and predict which messages fall out of the window. Then configure a short TTL in a test database to observe stored entries expiring.

**Success criteria:** explain both independent mechanisms and avoid confusing them with token limits.

### Exercise 5 — Handle consistency

Simulate two concurrent requests arriving for the same conversation ID. Identify where reading stale history, duplicate writes, or lost updates can happen. Propose a coordination approach, measure latency, and describe a retry strategy.

**Success criteria:** state at least one invariant for message ordering and one safeguard against duplicate writes.

### Exercise 6 — Plan an upgrade

A system currently running `RedisChatMemoryRepository` on Spring AI 2.0.x needs to move to 2.1 and eventually 3.0. List the deprecated APIs, verify the status of Redis Session Store in the target version's docs, and outline a plan to preserve data across the architecture change.

**Success criteria:** distinguish actively maintained APIs from APIs slated for removal, and do not assume a Redis Session Store exists without verifying.

## 14. Self-Check Questions

1. What responsibility does `RedisChatMemoryRepository` fulfill compared to `ChatMemory`?
2. Why is `redis:7` unlikely to meet this repository's requirements?
3. How did Spring AI 2.0.1 change the auto-configuration module name and configuration prefix?
4. How does the Redis starter name differ from the auto-configuration module name?
5. What does deprecation in 2.1 mean for new projects?
6. Can a Redis Session Store be assumed available in every 2.1 release?
7. What different aspects do `time-to-live`, `maxMessages`, and `max-messages-per-conversation` control?
8. What data structure does `initialize-schema` create in Redis?
9. Why is `findByContent` not equivalent to semantic search via a Vector Store?
10. Is sharing Redis across multiple instances sufficient to guarantee message ordering and prevent lost updates?
11. If a user guesses another user's conversation ID, where must the application block access?
12. If you need full transcripts, why shouldn't you rely solely on `RedisChatMemoryRepository` with TTL?

## 15. Key Takeaways

**`RedisChatMemoryRepository`** is a backend that stores conversation messages in **Redis Stack**, used alongside **`ChatMemory`** and **`Advisor`**s when an application calls `ChatClient`. Setting it up properly requires satisfying all of: a **Spring AI version supporting the class/starter**, **Redis Stack 7.0+ with RedisJSON and Redis Query Engine**, the **version-appropriate configuration prefix**, the right repository bean, and properly tuned index/key prefix and TTL policies.

When learning and maintaining projects, remember the **2.0.1 prefix change** and the **2.1.0 deprecation** of `ChatMemory`/Redis repository APIs. Base your strategy on the target version and the migration path to Session Memory. Redis reduces latency and shares memory across instances, but it does not automatically solve user/tenant authorization, full transcript retention, durability across all failures, token costs, or per-turn race conditions.

### References

- [Spring AI 2.0 Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): `RedisChatMemoryRepository`, starter, Redis Stack, and 2.0.0 configuration prefix.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Redis repository options, TTL, indexing, query APIs, and deprecation notices in current docs.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): module/prefix changes in 2.0.1 and migration from `ChatMemory` to Session Memory.
- [Spring AI Reference — Chat Client / Memory](https://docs.spring.io/spring-ai/reference/api/chatclient.html): integrating memory into `ChatClient` and Advisor notes.
