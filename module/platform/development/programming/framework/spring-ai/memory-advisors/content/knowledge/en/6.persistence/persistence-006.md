# InMemoryChatMemoryRepository and Limitations on Restart or Multi-Replica Runs

## 1. Lesson Objectives

In applications using Spring AI Memory Advisors, `InMemoryChatMemoryRepository` is a convenient choice for experimentation because it requires no database setup. It stores conversation messages directly in **the Java process's memory**. When deploying multiple application replicas or restarting the process, this trait becomes a critical limitation: the same `conversationId` can return different histories or no history at all.

After completing this lesson in the **Persistence** chapter, you will be able to:

- Describe the role of `InMemoryChatMemoryRepository` in the chain `ChatClient` → memory advisor → `ChatMemory` → `ChatMemoryRepository`.
- Manually configure an in-memory repository and `MessageWindowChatMemory`, while understanding Spring AI's default auto-configuration.
- Prove with code that a new repository does not contain data from an old repository, even when reusing the same `conversationId`.
- Explain context loss during restarts, rolling deployments, pod rescheduling, or replica scaling.
- Distinguish thread safety of an in-RAM data structure from conversation-level consistency when multiple requests update one conversation.
- Choose a shared store, control sensitive data, and evaluate costs when moving to production.

**Version scope:** Code examples use the `ChatMemory` and `ChatMemoryRepository` APIs of Spring AI 1.1.x/2.0.x. Starting in **Spring AI 2.1.0**, `InMemoryChatMemoryRepository`, other chat memory repositories, and `MessageChatMemoryAdvisor` are marked *deprecated*, slated for removal in 3.0.0. New projects should consider **Session Memory**; note that `InMemorySessionRepository` likewise does not share data across processes and does not survive restarts.

## 2. Where Does the In-Memory Repository Sit?

Language models generally do not retain history from a previous call on their own. An application built with Spring AI can inject relevant history into the prompt via these components:

| Component | What It Does | Data Lifecycle Relevance |
| --- | --- | --- |
| `ChatClient` | Sends prompts to `ChatModel` | Reused across many HTTP requests, yet creates no durable conversation store on its own. |
| `MessageChatMemoryAdvisor` | Retrieves messages and records conversation turns via `ChatMemory` | Requires an appropriate `conversationId` on each request. |
| `ChatMemory` | Decides which messages are retained for context | `MessageWindowChatMemory` limits the **message count**, not tokens. |
| `ChatMemoryRepository` | Writes, reads, and deletes messages for a `conversationId` | The backend determines where data lives and whether it survives restarts. |
| `InMemoryChatMemoryRepository` | Stores message lists in RAM using a `ConcurrentHashMap` | Each repository instance owns isolated data inside its respective JVM process. |

```mermaid
flowchart TD
    A["HTTP: conversationId + message"] --> B["ChatClient"]
    B --> C["MessageChatMemoryAdvisor"]
    C --> D["MessageWindowChatMemory"]
    D --> E["InMemoryChatMemoryRepository"]
    E --> F["ConcurrentHashMap in the JVM process"]
    C --> G["ChatModel"]
    G --> C
    C --> H["HTTP Response"]
```

In Spring AI's auto-configuration, when matching dependencies/beans exist and **no other repository** is declared, Spring AI can create `InMemoryChatMemoryRepository` as the default `ChatMemoryRepository` and `MessageWindowChatMemory` as the default `ChatMemory`. Thus, an app running smoothly on a developer's laptop may already be using RAM even if the developer never wrote `new InMemoryChatMemoryRepository()`.

**Important:** Being "in-memory" describes where data resides. It does not mean a `conversationId` only lives for a single HTTP request. As long as the same repository bean remains alive and the same ID is passed, consecutive requests within **the same process** can still read back stored content.

## 3. Creating Repository and Memory Explicitly

The Spring Boot configuration below clearly shows the relationship between the three beans. The imports belong to the Spring AI branch containing the `ChatMemory` API (e.g., 1.1.x/2.0.x); to obtain a `ChatClient.Builder` bean, add a model provider starter and configure an appropriate `ChatModel`.

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    // A singleton bean shared across requests in this application.
    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

This is an **explicit** configuration for learning; if auto-configuration already provides the desired in-memory repository, you do not need to declare the `chatMemoryRepository()` bean yourself. Never instantiate `new InMemoryChatMemoryRepository()` inside each controller method or per request, as every instantiation creates a fresh empty store.

When calling `ChatClient`, pass the conversation ID per request:

```java
String answer = chatClient.prompt()
        .user(userText)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In recent Spring AI versions of this branch, the memory advisor requires an explicit `conversationId`. One `ChatClient` bean can serve many users because the advisor relies on the per-turn ID, yet **an ID does not authenticate access rights**. The server must ensure callers can only use conversations belonging to them.

## 4. Hands-On: Three Repositories, One Conversation ID

This section runs with Spring AI model/memory classes without requiring an API key or calling a model. We create two repositories to simulate **two application replicas**, then create a third fresh repository to simulate **restarting** replica A.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class InMemoryRepositoryDemo {

    private static ChatMemory newMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    public static void main(String[] args) {
        String id = "demo-conversation-01";

        ChatMemoryRepository repositoryA = new InMemoryChatMemoryRepository();
        ChatMemory memoryA = newMemory(repositoryA);

        ChatMemoryRepository repositoryB = new InMemoryChatMemoryRepository();
        ChatMemory memoryB = newMemory(repositoryB);

        memoryA.add(id, List.of(
                new UserMessage("My name is Lan."),
                new AssistantMessage("Hello Lan!")
        ));

        System.out.println("A has: " + memoryA.get(id).size()); // 2
        System.out.println("B has: " + memoryB.get(id).size()); // 0

        memoryB.add(id, List.of(
                new UserMessage("I enjoy Java programming."),
                new AssistantMessage("Got it.")
        ));

        System.out.println("A after B writes: " + memoryA.get(id).size()); // 2
        System.out.println("B after B writes: " + memoryB.get(id).size()); // 2

        // Simulate A restarting: the new repository starts empty.
        ChatMemoryRepository repositoryAfterRestart =
                new InMemoryChatMemoryRepository();
        ChatMemory memoryAfterRestart = newMemory(repositoryAfterRestart);

        System.out.println("New A after restart: "
                + memoryAfterRestart.get(id).size()); // 0

        // Only affects data in old A; does not delete data in B.
        memoryA.clear(id);
        System.out.println("B after A clears: " + memoryB.get(id).size()); // 2
    }
}
```

Expected output of the snippet:

```text
A has: 2
B has: 0
A after B writes: 2
B after B writes: 2
New A after restart: 0
B after A clears: 2
```

**Why?** `repositoryA`, `repositoryB`, and `repositoryAfterRestart` are three distinct objects with three independent data regions. The string `id` is merely a **lookup key within a repository**; using the same key across two repositories does not connect them.

The example simulates a restart by instantiating a new repository within a single JVM. In a real deployment, restarting the application stops the old process and frees all RAM belonging to it. Because no file, database, or external service holds a copy of the data, the new repository created at startup has no history from the previous run.

### Testing with a Spring Boot Application

If you have a chat endpoint using the configuration from Section 3, create a new `conversationId` and send "My name is Lan" followed by "What is my name?" within the same process. Then:

1. **Restart the application** and resend the question with the old ID. With the default in-memory repository, history is gone; the model has no basis to know the name from earlier turns.
2. **Start two instances** on two different ports. Send the name introduction to A and the name question to B with **the same ID**. B does not receive the history A just saved.
3. **Send both messages to A** without restarting. A can still restore history within the window as long as that repository bean has not been replaced or cleared with `clear`.

Exact LLM responses are probabilistic; to conclude with certainty, inspect `chatMemory.get(id)` on each instance in a test environment or use the Java harness above. Avoid treating a model guessing a name correctly as proof that repositories shared data.

## 5. What Happens Behind a Load Balancer?

Suppose a chatbot service runs on two Spring Boot pods with identical configurations and a single `conversationId`. The load balancer may route user requests to different pods:

```mermaid
flowchart TD
    U["User / conversationId=conv-42"] --> L["Load Balancer"]
    L --> A["Pod A - JVM A"]
    L --> B["Pod B - JVM B"]
    A --> MA["InMemoryChatMemoryRepository A"]
    B --> MB["InMemoryChatMemoryRepository B"]
    MA --> RA["RAM A: isolated history"]
    MB --> RB["RAM B: isolated history"]
```

| Step | Request / Action | Handling Instance | Consequence with In-Memory Repository |
| --- | --- | --- | --- |
| 1 | "I am learning Spring AI" | A | A writes the message; B remains empty. |
| 2 | "What am I learning?" | B | B cannot find the message from step 1. |
| 3 | "Repeat the first sentence" | A | A may retrieve step 1, depending on memory window. |
| 4 | Rolling deployment replaces Pod A | New A | New A starts with an empty repository. |
| 5 | Load balancer routes to B | B | B still holds only the history written directly to B. |

The common symptom is a chatbot that **sometimes remembers and sometimes forgets**. If B also handles its own turns, the same `conversationId` can even produce **two diverging history versions**. Increasing the pod count never merges repository memory spaces.

### Can Sticky Sessions Solve This?

Sticky sessions / session affinity help the load balancer try to route the same user to one instance. This can **reduce the frequency** of hitting the wrong pod, yet problems remain:

- Pod crashes, restarts, replacements, or scale-down events erase history on that pod.
- Rolling updates spin up new pods with empty RAM.
- Dropped connections, cookie/routing changes, or requests from another device can be routed to another instance.
- A conversation can outlive the connection session tracked by the load balancer.

Thus sticky sessions only mitigate symptoms for short-lived setups; they do not provide durable storage or history visibility across all replicas.

## 6. Thread Safety Does Not Mean Conversation-Level Consistency

According to Spring AI documentation, `InMemoryChatMemoryRepository` uses `ConcurrentHashMap`. This structure allows multiple threads to access the map without corrupting its internal structure. However, `MessageWindowChatMemory`'s update logic can be a sequence of **read history → append messages → trim window → write snapshot back**. Those steps do not become a single atomic transaction merely because a thread-safe map is used.

A race condition can occur even inside a single JVM:

```text
T0: Repository holds [U1, A1]
T1: Request X reads [U1, A1]
T2: Request Y reads [U1, A1]
T3: X writes [U1, A1, U2, A2]
T4: Y writes [U1, A1, U3, A3]
Result: turn [U2, A2] can be lost even though X succeeded.
```

This illustrates the risk when an application allows **concurrent turns on the same `conversationId`**. Mitigation depends on infrastructure and requirements:

- Within a single process, turns can be queued/serialized per `conversationId`.
- With multiple replicas, local JVM locks are insufficient; shared coordination or versioned/transactional writes suited to the repository are required.
- Establish turn ordering at the business layer, handle retries, and prevent duplicate writes on request timeouts.
- Also guard concurrent reads and deletes: `clear(id)` on one request should not be accidentally resurrected by another slow request writing back stale data.

Moving from RAM to a shared database solves **storage location**, but does not automatically resolve read-modify-write conflicts. Both issues must be designed and tested separately.

## 7. Data Lifecycle, RAM Limits, and Cost

| Characteristic | `InMemoryChatMemoryRepository` | Operational Impact |
| --- | --- | --- |
| Storage location | Heap/RAM of the JVM holding the repository bean | Not shared across JVMs, pods, or containers. |
| Restart | No built-in recovery mechanism | History is lost on restart or process-replacing deployments. |
| Long-term storage | Does not write to disk or DB by default | Cannot satisfy auditing, crash recovery, or durable history requirements. |
| Message count limit | Governed by `ChatMemory` such as `MessageWindowChatMemory` | Default window is 20 messages; `maxMessages` does not cap bytes/tokens per message. |
| Automatic expiration | No durable TTL or time-based eviction guaranteed by the basic repository | Requires explicit `clear`, lifecycle policies, or switching to a TTL-capable backend. |
| Conversation count | Grows with stored, un-cleared IDs | Can consume substantial heap and trigger GC pressure as load rises. |
| Local storage latency | Typically low, no external network service calls | Good for demos/unit tests; this benefit trades off durability and shared state. |

Simple **capacity estimation example**: 2,000 conversations × 10 messages/conversation × 4 KiB of text payload = roughly **80,000 KiB (78 MiB) of payload**. Actual heap usage also includes Java objects, `String` overhead, lists, metadata, and management structures, so memory consumption can be much larger. If a message contains large JSON payloads or media data, memory usage increases further.

**`maxMessages(10)` does not cap RAM at "10 messages system-wide."** The limit applies **per conversation** under the window strategy. An application with tens of thousands of `conversationId` entries still retains substantial data without a deletion policy. Each message can also occupy vastly different byte sizes.

Regarding model cost, in-memory storage incurs zero external database query fees, yet history resent by the advisor to the LLM still consumes **tokens, latency, and API budget**. Monitor total conversation count, memory footprint, and token usage together.

## 8. When to Use It and When to Switch Stores

| Scenario | Is In-Memory Appropriate? | Options to Consider |
| --- | --- | --- |
| Java lessons, local laptop demos | **Yes** | Keep setup simple to focus on `ChatMemory` and advisors. |
| Isolated unit or integration tests | **Yes** | Create a fresh repository per test to avoid cross-test data leakage. |
| Demo-session chatbot where losing history is acceptable | Yes, if requirements state this clearly | Can run a single instance with a simple reset option. |
| Internal app needing conversations preserved across deployments | **Insufficient** | Persistent repository such as JDBC/shared database. |
| Multiple pods/replicas handling the same conversation | **Insufficient** | Shared store accessible by all replicas, with write-concurrency control. |
| Compliance requiring full history storage and retrieval | **Insufficient** | Dedicated chat history/event log store or appropriate Session Memory. |
| Recalling very old semantic information | Only addresses a portion of recent context | Add a vector store and retain authorized source data. |

### For Systems Still Using `ChatMemory` (Legacy API)

Choose a persistent `ChatMemoryRepository`, such as `JdbcChatMemoryRepository` connected to a PostgreSQL database shared across instances. Spring AI provides the starter `spring-ai-starter-model-chat-memory-repository-jdbc` and auto-configuration when dependencies and a `DataSource` are present:

```groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc"
}
```

Example data routing:

```mermaid
flowchart TD
    U["User / conversationId"] --> LB["Load balancer"]
    LB --> A["Pod A: ChatClient + Memory"]
    LB --> B["Pod B: ChatClient + Memory"]
    A --> DB[("Shared PostgreSQL / chat memory")]
    B --> DB
```

Every instance must point to the same backend, schema, and ID policy. Restarting A does not delete content in the database. Manage credentials, connection pools, migrations, backup/restore, and concurrency control procedures. **Note:** the legacy API's `JdbcChatMemoryRepository` does not fully persist tool-call/tool-response messages; if your application needs tool transcripts, use Session Memory or design appropriate event storage.

With MongoDB, Redis, Cassandra, or Neo4j, support for specific message types, TTL, and durability depends on the backend and actual configuration. "Using Redis" does not automatically guarantee survival across restarts if Redis persistence is disabled or keys have expired via TTL.

### For Spring AI 2.1.0+ Applications

Session Memory replaces `ChatMemory` with `SessionService` and `SessionRepository`. It stores conversation progression as an event log and builds a *view* for prompts, decoupling full activity storage from context window limits. For shared, durable data in multi-replica deployments, choose **`JdbcSessionRepository`** (starter `spring-ai-starter-model-session-jdbc`) backed by a central `DataSource` where supported.

```groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-session-jdbc"
}
```

Example Session Memory integration in the 2.1.0 line:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionChatConfiguration {
    @Bean
    ChatClient chatClient(ChatModel model, SessionService sessions) {
        return ChatClient.builder(model)
                .defaultAdvisors(SessionAdvisors.builder(sessions).build())
                .build();
    }
}
```

Inside a request-handling method, with `chatClient` injected and a server-managed `conversationId`:

```java
String reply = chatClient.prompt()
        .user(userText)
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

*Note:* This is a migration-oriented example and should not be mixed with `ChatMemory` configuration in a working application. Imports and dependencies must match your exact Spring AI version. The tables for legacy JDBC Chat Memory and new JDBC Session are **different**; switching starters does not automatically migrate old history. If old data must be preserved, plan a separate migration.

Even in Session Memory, `InMemorySessionRepository` remains a RAM-only store that loses data on restart and is not shared across replicas. **The "Session" API name does not replace choosing a persistent backend.**

## 9. Privacy and Conversation Partitioning

Storing data in RAM does not make it non-sensitive: chat content can appear in heap dumps, crash dumps, error logs, debugging tools, or memory snapshots. An in-memory repository also does not automatically provide encryption, PII masking, or data-protection enforcement.

Essential measures:

1. **Server-side authorization:** Bind `conversationId` to the authenticated identity and tenant; verify permissions on reads, writes, and deletes. Never use a fixed ID such as `default` for all users.
2. **Limit stored data:** Avoid storing API keys, passwords, card numbers, or security tokens inside messages. Filter or redact sensitive data per business requirements.
3. **Design retention:** Define when `chatMemory.clear(id)` or backend deletion mechanisms run; maintain workflows for user-requested deletion and retention policies.
4. **Appropriate logs/metrics:** Track ID counts, message counts, response latency, heap memory, and retrieval errors at an aggregate level; avoid logging verbatim conversation text in telemetry.
5. **Consistency when scaling:** Across multiple replicas, ensure every request hits the shared data store and conversation ownership is verified before sending context to the model.

A Vector Store can supplement long-term semantic recall, yet does not solve **conversation authorization, message ordering, and full history replay** on its own. Before running semantic vector retrieval, the system must also filter by user/tenant permissions.

## 10. Troubleshooting

| Symptom | Common Cause | How to Verify and Fix |
| --- | --- | --- |
| Chatbot remembers on requests 1–2 then forgets after deploy | Repository lives in the old process's RAM | Check pod restart timestamps; switch to a persistent store when conversations must survive. |
| Same ID sometimes remembers, sometimes forgets | Load balancer routes requests across instances with separate maps | Log technical instance IDs and compare `chatMemory.get(id).size()` per instance. |
| Enabling sticky sessions reduces errors, yet data still vanishes on scale | Relies on RAM inside a single pod | Switch to a shared repository; do not rely on routing for data durability. |
| Repository is empty after restart even without calling `clear` | All Java objects in the process were recreated | Expected behavior for in-memory; use persistent JDBC/session storage. |
| Same ID queried in two `ChatMemory` beans finds no data | Two memory beans point to two different repository instances | Check bean lifecycles and injected repository references. |
| A chat turn disappears when two requests run concurrently | Race between read–update–write of the message list | Serialize by conversation or use appropriate transactions/versioning. |
| Heap grows steadily and GC runs frequently | Many un-cleared conversations, long messages, multimodal data | Measure total conversations/messages/bytes, trim stored payloads, and enforce retention. |
| Two users' data gets mixed | Shared `conversationId`, missing authorization check | Generate per-user/tenant IDs and block unauthorized access. |
| Still missing old history after adding JDBC | No migration process moved RAM data to JDBC | Only new data is written to the shared store; history lost in RAM cannot self-recover. |

## 11. Pre-Deployment Verification Checklist

Create a repeatable test suite in an environment free of real customer data:

- **Single instance:** Send two turns with the same ID and verify history is read accurately from `ChatMemory`.
- **Two instances:** Send the first turn to A and the next to B. While still using in-memory, observe that B lacks A's history.
- **Restart:** Write messages, restart the application, and query the same ID. With a fresh in-memory repository, the result must be empty.
- **Deletion:** Call `clear(id)` on A and read back on B to see that deletion does not propagate across separate stores.
- **Concurrency:** Send two concurrent requests to one ID and check for lost turns or scrambled ordering.
- **Window and tokens:** Increase conversation counts, test long messages, and inspect heap size; `maxMessages` is not a byte/token cap.
- **Swap backend:** Re-run the same scenarios with a shared JDBC/session store; test single-instance restarts, rolling deployments, access control, and backup/restore.

When testing with an LLM, set `conversationId` on the server and measure message count via `chatMemory.get(id)` or the corresponding repository. You can include `instanceId`, hashed `conversationId` (if needed), `storedMessageCount`, `backendType`, and `restartCount` metrics to isolate bugs without logging sensitive content.

### Self-Check Questions

1. Why does the same `conversationId` not allow two pods to share history if both use `InMemoryChatMemoryRepository`?
2. What does `ConcurrentHashMap` solve, and why does it not guarantee every conversation turn is written in the right order?
3. If `maxMessages(10)` is set but the application serves 100,000 conversations, is heap usage guaranteed to stay small?
4. Which symptoms do sticky sessions reduce, and why do rolling deployments still cause context loss?
5. In Spring AI 2.1.0+, why is switching to `InMemorySessionRepository` insufficient to survive restarts?

## 12. Conclusion and References

`InMemoryChatMemoryRepository` is useful for learning, demos, and isolated testing: minimal configuration, fast access, and easy message lookup by ID. Its fundamental limitation is that **data is bound to the lifecycle and scope of a single repository inside one JVM**. When a product needs history preserved across restarts or served consistently across multiple replicas, choose a shared persistent repository, design authorization, and synchronize updates. For Spring AI 2.1.0+, Session Memory with JDBC Session Repository is Spring AI's recommended path forward.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): default repository, `InMemoryChatMemoryRepository`, `MessageWindowChatMemory`, `conversationId`, JDBC examples.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring `ChatClient` and per-request memory advisors.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, `InMemorySessionRepository`, `JdbcSessionRepository`, and log-based history storage.
- [Spring AI — Upgrade Notes 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecations and migration from Chat Memory to Session Memory.
