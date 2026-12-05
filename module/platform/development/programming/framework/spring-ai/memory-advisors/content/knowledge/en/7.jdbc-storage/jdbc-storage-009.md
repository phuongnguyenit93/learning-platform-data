# Recovering Conversations After an Application Restart

> **Chapter:** JDBC Storage  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Preserving and restoring conversation context across stop/restart cycles of a Spring AI application using `JdbcChatMemoryRepository`, `ChatMemory`, and `ChatClient`'s Memory Advisor.

## 1. Real-World Scenario and Learning Objectives

A Java learning assistant receives a conversation:

- Turn 1: "I am learning Spring AI and want to use Java 21."
- Turn 2: "I want to study ChatMemory further."

Later, the application redeploys or restarts for maintenance. The learner returns and asks: "Which Java version did I choose?" If history lived only in RAM, the new process no longer has those messages. If history was persisted to a durable database and the application reuses **the exact conversation ID**, the system can read back the messages retained by memory and inject them into the next prompt.

That is the problem solved in this lesson: **restoring persisted conversation context after a Spring AI application restarts**.

After this lesson, you will be able to:

1. Explain why `InMemoryChatMemoryRepository` loses data with the process lifecycle and why JDBC recovers across restarts.
2. Configure a `JdbcChatMemoryRepository` backed by PostgreSQL or an equivalent durable relational database.
3. Distinguish the lifecycles of the **application**, **JVM**, **JDBC connection**, **database**, and **conversation ID**.
4. Run an experiment **write history → stop app → restart → read history** without calling an LLM.
5. Attach `MessageWindowChatMemory` and `MessageChatMemoryAdvisor` to `ChatClient` to continue the conversation.
6. Diagnose "using JDBC yet still losing conversations" cases: ephemeral DBs, missing tables, mismatched IDs, wrong repository bean config, schema changes, or window limits.
7. Identify security, cost, consistency, tool-message limitations, and the upgrade path toward Session Memory.

## 2. Understanding "Conversation Recovery" Properly

When an application restarts, Java objects such as `ChatClient`, `ChatMemory`, and Spring beans are instantiated fresh. The old process's RAM does not transfer automatically to the new process. However, an independently managed database keeps committed rows intact.

**Conversation recovery** does not mean resuming the same JVM or "reactivating memory" inside the LLM itself. It means:

1. Messages worth retaining were **successfully persisted** to the database before the old process stopped.
2. The new process connects to **the same durable data source** and compatible schema.
3. The new process resolves **the user's same conversation ID**.
4. `ChatMemory.get(conversationId)` or the Memory Advisor reads the stored messages.
5. The application injects them into the prompt when needed, allowing the model to reuse context.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Learner
    participant App1 as App - Run 1
    participant DB as Persistent PostgreSQL
    participant App2 as App - Run 2
    participant AI as ChatModel

    User->>App1: "I use Java 21" (ID=C42)
    App1->>DB: Save message under C42
    DB-->>App1: Write succeeded
    Note over App1: Application stops / redeploys
    Note over DB: Database and data remain intact
    Note over App2: Fresh startup, connected to same DB
    User->>App2: "Which Java did I pick?" (ID=C42)
    App2->>DB: Fetch history for C42
    DB-->>App2: Message "I use Java 21"
    App2->>AI: Prompt + restored history
    AI-->>App2: Context-aware response
    App2-->>User: Reply
~~~

The model may phrase replies slightly differently across runs. **More reliable technical proof** is inspecting the message list returned by JDBC after restart first, and only then testing follow-up questions with an LLM.

### 2.1. What survives, and what does not?

| Component | After Spring Boot restart | Reason |
| --- | --- | --- |
| Old process's `ChatMemory` bean | Gone | Object lived in JVM heap memory. |
| `InMemoryChatMemoryRepository` | Old data gone | Stored data inside process memory. |
| `JdbcChatMemoryRepository` | Bean recreated | The bean is a fresh Java object, yet reads the existing DB data. |
| Committed messages in PostgreSQL on durable disk | Readable again | Data lives in an independent persistent store. |
| Conversation ID held only in a temporary variable | At risk of loss | Application must persist or re-resolve the ID. |
| History already evicted by window policy | Does not reappear | Repository only keeps the persisted memory slice. |
| Semantic memory in a separate Vector Store | Depends on that store | Separate data source; does not auto-sync with JDBC chat memory. |

**Two independent requirements:** you need both a **durable store** and **a way to look up the same conversation**. Having a database while generating a brand-new ID every turn still feels like "forgetting"; keeping the same ID with an in-memory repository also fails across restarts.

## 3. Roles of ChatMemory, Repository, and Advisor

Within the **SPRING_AI_MEMORY_ADVISORS** module, classes hold distinct responsibilities:

| Component | Role in recovery |
| --- | --- |
| `ChatMemory` | API for adding, retrieving, and clearing messages by `conversationId`. |
| `MessageWindowChatMemory` | Manages retained message count per window policy, delegating to an underlying repository. |
| `ChatMemoryRepository` | Contract for storing and retrieving message sets by conversation ID. |
| `JdbcChatMemoryRepository` | JDBC implementation using a relational database to persist data across app lifecycles. |
| `ChatClient` | Builds requests and invokes the AI model. |
| `MessageChatMemoryAdvisor` | Fetches history before calling the model and manages memory updates across the ChatClient lifecycle. |

~~~mermaid
flowchart TB
    C["ChatClient"]
    A["MessageChatMemoryAdvisor"]
    M["MessageWindowChatMemory"]
    R["JdbcChatMemoryRepository"]
    D[("PostgreSQL / SPRING_AI_CHAT_MEMORY table")]
    C --> A --> M --> R --> D
    D --> R --> M --> A
~~~

**Note:** JDBC persists data across runs, yet `ChatMemoryRepository` **does not inject history into prompts on its own**. For the model to use context, the application still needs a configured Memory Advisor or manual prompt assembly from `chatMemory.get(id)`.

## 4. Mandatory Conditions for Data to Survive Restarts

For verifiable recovery, check every condition below:

1. **The data source does not vanish when the app stops.** For example: PostgreSQL on a standalone server or container backed by a persistent volume. With H2, `jdbc:h2:mem:...` is in-memory only, whereas `jdbc:h2:file:...` writes to disk when configured properly.
2. **Connecting to the exact same database and schema.** JDBC URL, database name, default schema, DB user privileges, and network endpoint must stay consistent.
3. **The chat memory schema exists and matches the version.** Spring AI uses `SPRING_AI_CHAT_MEMORY` structured for the dialect and release version.
4. **Writes succeeded before shutdown.** If a call was mid-flight, rolled back, or a stream was canceled, expected messages may not have committed.
5. **The conversation ID is preserved.** The backend must retrieve the prior conversation's ID and enforce access permissions.
6. **The application actually uses the JDBC repository.** Avoid accidentally declaring an `InMemoryChatMemoryRepository` or wiring a different `ChatMemory`.
7. **The window policy has not evicted the target facts.** Data deleted or trimmed from `MessageWindowChatMemory` will not reappear simply because the DB is up.
8. **The active ChatClient call path uses that same memory.** If multiple ChatClients/Advisors exist, wire the intended memory into the endpoint users hit.

A highly effective diagnostic question is: **After a restart, does calling `ChatMemoryRepository.findByConversationId(id)` directly return the old messages?** If yes yet the bot still misses them, check the Advisor, prompt, and ID. If no, inspect writes, the database, and the schema first.

## 5. Preparing the Hands-on PostgreSQL Environment

The following example has two phases:

- **Phase A:** verify saving and reading via `ChatMemory` without calling an AI model.
- **Phase B:** optionally add `ChatClient` and a Memory Advisor for continued Q&A.

### 5.1. PostgreSQL must have persistent storage

If you already have a PostgreSQL instance for this course, you can reuse that database. When using Docker Compose locally, for example:

~~~yaml
# compose.yml - illustrative config, contains no real secrets
services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_DB: spring_ai_memory_demo
      POSTGRES_USER: memory_demo
      POSTGRES_PASSWORD: local_demo_only_change_me
    ports:
      - "5432:5432"
    volumes:
      - memory_pgdata:/var/lib/postgresql/data

volumes:
  memory_pgdata:
~~~

Start the database:

~~~bash
docker compose up -d
~~~

**The `memory_pgdata` volume** preserves PostgreSQL data across normal container stops/restarts. Running `docker compose down -v` or deleting the volume removes the data. Sample credentials here are solely for local practice; real environments must use secret management, network restrictions, and least-privilege accounts.

Do not confuse **restarting the Spring Boot application** with **wiping the database**. This experiment requires stopping only the app process while leaving PostgreSQL data intact.

### 5.2. Dependencies for JDBC chat memory

With Maven, add the JDBC memory starter and PostgreSQL driver, managed by a consistent Spring AI version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Equivalent Gradle (Groovy DSL):

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
~~~

In a complete Spring Boot project, dependencies and versions also depend on the Spring Boot BOM, Spring AI BOM, and existing DataSource setup. The JDBC memory starter auto-configures the repository; you also need the driver, a valid datasource, and a model starter if actually invoking `ChatClient`.

**No LLM API key is needed** to test `ChatMemory.add/get` with JDBC; model credentials are only needed when moving to interactive chat.

### 5.3. Configuring datasource in application.yml

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_memory_demo
    username: memory_demo
    password: ${DB_PASSWORD:local_demo_only_change_me} # demo only

  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always # for learning environment
~~~

This config is intended solely for experimenting with a new database and the starter's SQL schema. For PostgreSQL, **the default `initialize-schema` is `embedded`**, meaning auto-initialization does not run as it does for embedded databases. When the table does not exist yet, pick an explicit schema creation strategy.

| `initialize-schema` value | Meaning | Scenario |
| --- | --- | --- |
| `embedded` (default) | Auto-initializes only for recognized embedded databases. | Short demos with an embedded DB. |
| `always` | Runs schema initialization on startup. | Controlled practice environments; confirm DDL is safe to re-run. |
| `never` | Spring AI skips schema initialization. | Environments managed by Flyway/Liquibase or a DBA. |

To verify restarts, **never let startup execute a script that drops and recreates the table**. In real deployments, use controlled migrations with `initialize-schema: never`. For lab verification, once the schema is created on the first run, you can switch to `never` on the next run to focus purely on proving existing data reads back.

**Upgrade note:** Spring AI 2.0.0 added `sequence_id` to the JDBC schema to preserve message order. Legacy databases require a compatible migration; bumping dependencies without migrating can break reads and writes. Extract SQL schemas from your exact running version rather than mixing scripts across versions.

## 6. Configuring ChatMemory with the Right JDBC Repository

Once the JDBC starter provides the matching `ChatMemoryRepository`, inject it into `MessageWindowChatMemory`.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JdbcMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }
}
~~~

Conceptual path of `chatMemory.add(id, messages)`:

~~~mermaid
flowchart LR
    ADD["ChatMemory.add(id, messages)"]
    WINDOW["Window handling"]
    SAVE["Repository.saveAll(id, snapshot)"]
    DB[("JDBC Table")]
    ADD --> WINDOW --> SAVE --> DB
~~~

Meanwhile, `chatMemory.get(id)` retrieves the list currently managed for that ID via the repository.

**Common pitfall:** Let Spring AI auto-configure the JDBC repository, or intentionally declare one JDBC bean. If you manually declare a `@Bean ChatMemoryRepository` returning `new InMemoryChatMemoryRepository()`, the application may fall back to RAM even with PostgreSQL and the JDBC starter present.

Never instantiate a new repository per request. The repository bean must rely on the managed datasource and Spring Boot's lifecycle.

## 7. Key Experiment: Write on Run 1, Read on Run 2

This is the most direct way to **prove recovery across restarts**. No `ChatModel` is needed, and nothing depends on nondeterministic LLM replies.

### 7.1. Demo program

Assuming your Spring Boot app already has PostgreSQL, the schema, and `ChatMemory` configured as above, add a `CommandLineRunner`:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class RestartProofRunner {

    @Bean
    CommandLineRunner verifyRestart(
            ChatMemory memory,
            ChatMemoryRepository repository,
            Environment environment) {

        return args -> {
            String id = environment.getProperty(
                    "demo.conversation-id",
                    "student-42-session-01");

            String mode = environment.getProperty(
                    "demo.mode",
                    "read");

            if ("write".equalsIgnoreCase(mode)) {
                // Run once before stopping the application.
                memory.add(id, List.of(
                        new UserMessage(
                                "I want Java 21 examples"),
                        new AssistantMessage(
                                "Recorded Java 21 preference")
                ));

                System.out.println("Wrote conversation: " + id);
                System.out.println(
                        "Messages after write: "
                        + repository.findByConversationId(id).size());

            } else if ("read".equalsIgnoreCase(mode)) {
                // New process reads from the existing database.
                List<Message> history =
                        memory.get(id);

                System.out.println("Recovered ID: " + id);
                System.out.println(
                        "Recovered messages: " + history.size());

                // Print synthetic content only in demo environments.
                for (Message message : history) {
                    System.out.println(
                            message.getMessageType()
                            + ": "
                            + message.getText());
                }

            } else {
                throw new IllegalArgumentException(
                        "demo.mode must be write or read");
            }
        };
    }
}
~~~

This code does not instantiate a new JDBC repository itself. It injects the exact `ChatMemory` and `ChatMemoryRepository` wired by Spring Boot, verifying the real runtime configuration.

Whenever possible, inspect the actual bean class and database connection metrics in your test environment to verify it did not fall back to an in-memory repository.

### 7.2. First run: write data

Start the application with arguments:

~~~bash
java -jar target/learning-app.jar --demo.mode=write --demo.conversation-id=student-42-session-01
~~~

`target/learning-app.jar` is an example name; replace it with the JAR produced by your project.

Expected output once `CommandLineRunner` finishes:

~~~text
Wrote conversation: student-42-session-01
Messages after write: 2
~~~

Confirm writes succeeded and transactions committed. Then **stop the Spring Boot application** normally, keeping PostgreSQL and its volume intact.

### 7.3. Second run: read back without writing more

Restart **the same application** with the same datasource and ID:

~~~bash
java -jar target/learning-app.jar --demo.mode=read --demo.conversation-id=student-42-session-01
~~~

With the proper schema and repository, expected output:

~~~text
Recovered ID: student-42-session-01
Recovered messages: 2
USER: I want Java 21 examples
ASSISTANT: Recorded Java 21 preference
~~~

This proves **a brand-new JVM** read back the messages persisted by the previous JVM. It needed no carried-over variables, HTTP sessions, or Java heap objects from the earlier run.

If you run the second time with a different ID, such as `student-42-session-02`, the result will be an empty list because that is a distinct conversation.

### 7.4. Inspecting directly in the database

In a test environment, you can count messages per conversation ID via SQL (matching the table name created by the starter):

~~~sql
SELECT conversation_id, COUNT(*) AS message_count
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id
ORDER BY conversation_id;
~~~

This query checks record counts only without dumping sensitive content into logs. When using another schema or version, verify exact table and column names before copying SQL.

**Never rely solely on SQL COUNT:** to confirm recovery for `ChatClient`, also verify `memory.get(id)` returns the expected messages honoring window policy and ordering.

### 7.5. Before/after verification table

| Moment | Action | Expectation |
| --- | --- | --- |
| Run A | `ChatMemory.add(id, [U1, A1])` | Repository saves data under the chosen ID. |
| Stop app | JVM terminates | None of A's Java beans or variables remain. |
| Run B | Instantiate new ChatMemory bean against same DB | Able to access the saved repository. |
| Run B | `ChatMemory.get(id)` | Returns U1, A1 unless evicted/cleared. |
| Run B | `ChatMemory.get(otherId)` | Reads only `otherId`'s conversation, empty if never created. |
| Run B | Continue appending U2/A2 | New history builds atop the retained part of that conversation. |

## 8. Restoring into ChatClient via Memory Advisor

Once JDBC readback is verified, the next step is feeding that history back into live chat.

Example `ChatClient` bean, assuming the project configures a matching `ChatModel`/AI model starter:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningAssistantConfiguration {

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder,
            ChatMemory memory) {

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(memory)
                                .build())
                .build();
    }
}
~~~

The service layer must pass **the exact conversation ID of the previous conversation**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String verifiedConversationId,
                      String question) {

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        verifiedConversationId))
                .call()
                .content();
    }
}
~~~

Suppose the previous run included **"I want Java 21 examples"**. After a restart, as long as the same ID is passed and JDBC still holds the message, the Memory Advisor reads and injects that history into the model request. Thus, when the learner asks **"Which Java did I choose?"**, the model has the facts to answer.

**Do not manually re-inject history from `memory.get(id)` into the prompt when `MessageChatMemoryAdvisor` already manages that same memory**. Doing so duplicates context or causes unpredictable write behavior.

In Spring AI versions with `MessageChatMemoryAdvisor`, `ChatMemory.CONVERSATION_ID` must be supplied per request; do not rely on a single global default ID across all users.

## 9. How to Store and Look Up the Conversation ID

Memory is retrieved by **key**, not by the user's current question. Therefore, design the key lifecycle alongside the database lifecycle.

A sensible domain data model:

~~~text
users
  user_id

conversations
  conversation_id
  owner_user_id
  tenant_id
  title
  created_at

SPRING_AI_CHAT_MEMORY
  conversation_id
  ...
~~~

This diagram illustrates logical relationships only. `users` and `conversations` are application-designed tables; **Spring AI does not enforce owner/tenant authorization solely via `ChatMemoryRepository`**.

When a user starts a new conversation, the backend issues an unpredictable ID, stores the user/tenant ownership mapping, and returns an appropriate reference to the client. When they return after a restart, the backend authenticates the user, checks authorization against the domain conversation table, and only then invokes `ChatMemory`/`ChatClient`.

### 9.1. Example secure flow

~~~mermaid
flowchart TD
    Q["User reopens the conversation"]
    A["Authenticate user + tenant"]
    V{"Is user authorized for conversation ID?"}
    N["Reject, do not access memory"]
    R["Use verified ID"]
    G["ChatMemory.get(ID) / Advisor"]
    M["ChatClient processes context"]
    Q --> A --> V
    V -->|No| N
    V -->|Yes| R --> G --> M
~~~

Do not trust an unguessable UUID alone. The key locates data; access permission must be enforced by the backend. In multi-tenant apps, colliding or client-tampered IDs can leak history without authorization checks.

### 9.2. Never generate a brand-new ID on every request

Incorrect functionally:

~~~java
String conversationId = UUID.randomUUID().toString();
// If repeated per question, later turns lose access to the right history.
~~~

Correct in principle:

~~~java
// Generate ID once when user starts a new conversation.
// Save ID <-> owner/tenant mapping.
// Each subsequent turn reuses the permission-verified ID.
String verifiedConversationId =
        conversationAccess.requireReadableConversation(
                currentUserId,
                requestedConversationId);
~~~

`conversationAccess` is an illustrative **application-implemented** component, not a Spring AI class. To separate read and write privileges cleanly, design distinct authorization methods for querying history versus sending new messages.

## 10. Context Window Limits What Gets Restored

JDBC durability and the history length retained by `ChatMemory` are two separate concerns.

Suppose `MessageWindowChatMemory` is configured as:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(4)
        .build();
~~~

The conversation proceeds through three turns:

| Turn | USER | ASSISTANT |
| --- | --- | --- |
| 1 | "I am learning Java 21" | "Noted" |
| 2 | "Explain ChatMemory" | "ChatMemory holds context" |
| 3 | "Next is JDBC" | "JDBC uses a database" |

For simple turns without special messages, the window policy retains only messages from **turn 2 and turn 3** in the repository. After a restart, turn 1 data is not "recovered" because **it is no longer in the persisted snapshot**.

This is the intended effect of the memory policy, **not a JDBC bug**. Furthermore:

- `maxMessages(4)` caps **message count**, not 4 exchanges or 4 tokens.
- Policies can handle system messages and turn boundaries specially depending on version.
- A single message can be very long, so input token counts can still grow large.
- To preserve **the entire** history for auditing or UI display, use a dedicated history store or an event-log architecture; never treat the prompt window as a permanent archive.
- When older details from long ago are needed, supplement with summaries or a Vector Store while managing stale facts and access filters.

## 11. Consistency After Restarts and Across Multiple Instances

Connecting to a durable database does not automatically make concurrent updates safe.

### 11.1. `saveAll` calls and lost updates

Many windowed `ChatMemory` implementations read the current list, append new messages, trim by policy, and call `repository.saveAll(id, snapshot)`. `saveAll` has **full-replace semantics over all existing messages of a conversation**.

If two requests sharing a conversation ID both read the stale snapshot and save sequentially:

~~~mermaid
sequenceDiagram
    participant X as Request X
    participant DB as JDBC Repository
    participant Y as Request Y
    X->>DB: Read [U1, A1]
    DB-->>X: [U1, A1]
    Y->>DB: Read [U1, A1]
    DB-->>Y: [U1, A1]
    X->>DB: saveAll([U1, A1, U2, A2])
    Y->>DB: saveAll([U1, A1, U3, A3])
    Note over DB: U2/A2 may be overwritten
~~~

Even though the database executes each transaction cleanly, **read → call model → write** spans longer than a single DB transaction and is prone to collisions. When strict sequential history is needed, consider per-conversation-ID queuing, optimistic locking/versioning, or an append-only design. Across multiple instances, single-JVM locks are insufficient.

### 11.2. In-flight calls when the server stops

While a user sends a message:

1. The application may have received the question without saving it yet.
2. The model may be mid-generation.
3. The Advisor or app layer may be mid-write.

If the process terminates abruptly, **you cannot assume the full turn was saved**. Inspect commit conditions, transactions, error/timeout handling, stream cancellation, and retries. In critical apps, assign per-turn IDs to prevent duplicate writes on retries and implement graceful shutdown for in-flight work.

### 11.3. Multiple instances sharing one database

Two instances pointing to the same datasource can read shared JDBC data without each holding a full RAM copy. However, schema, versions, ID generation, and concurrency rules must align. If instance A points to database X while instance B points to database Y, user experience changes unpredictably depending on routing.

## 12. Common Issues After Restarting

| Symptom | First check | Remediation |
| --- | --- | --- |
| After restart `get(id)` is empty | Actually using `InMemoryChatMemoryRepository`? | Verify the JDBC bean is injected into `ChatMemory`; remove unintended RAM beans. |
| PostgreSQL is running yet empty | Did the Docker volume or DB data survive? | Use a durable DB/volume and avoid wiping volumes during restart tests. |
| DB has rows, yet conversation not found | Is `conversationId` identical to before? | Persist ID ↔ user/tenant mappings and reuse the exact prior ID. |
| Error: table `SPRING_AI_CHAT_MEMORY` does not exist | Is `initialize-schema` still default `embedded`? | Bootstrap schema for your dialect/version or apply migrations. |
| Startup reports schema/column errors | Upgraded Spring AI without migrating schema? | Migrate the table per upgrade notes, especially `sequence_id` in Spring AI 2.0. |
| Only last few messages recover; earlier ones gone | Is `maxMessages` too small or was `clear` called? | Distinguish context window from full history; adjust architecture accordingly. |
| ChatMemory reads history, yet LLM "forgets" | Does ChatClient have the Memory Advisor? Passed ID? | Check the active ChatClient/Advisor and that the prompt receives history. |
| Two rapid questions drop a turn | Concurrent snapshot writes on the same ID | Serialize or version updates per conversation. |
| Tool history does not recover | JDBC `ChatMemoryRepository` filters tool-call messages | Evaluate Session Memory JDBC if full tool message retention is required. |
| H2 with JDBC still loses data | Does the URL say `jdbc:h2:mem:`? | Switch to file-based H2 or a persistent DB server. |
| Conversation shows up in another user's account | Checked owner/tenant access before `get`? | Enforce authorization in the backend; never trust client-supplied IDs. |
| New Session Memory cannot find old data | Switched from `SPRING_AI_CHAT_MEMORY` to session repo? | The two stores use different tables; build a dedicated data migration plan. |

### 12.1. Layered diagnostic checklist

~~~text
[1] Does the request have the right conversation ID and pass authorization?
      |
[2] Does the ChatMemory bean point to the JDBC repository?
      |
[3] Are the JDBC URL, database, schema, and DB permissions right?
      |
[4] Does the table hold rows for that conversation ID?
      |
[5] Does repository.findByConversationId(id) return data?
      |
[6] Does chatMemory.get(id) return the expected history slice?
      |
[7] Does the Memory Advisor inject them into the ChatClient prompt?
      |
[8] Does the LLM receive the complete request and answer?
~~~

In steps 4–6, use synthetic data and check message counts/types in production; only log verbatim contents in safe test environments.

## 13. Technical Limits of JDBC ChatMemoryRepository

JDBC persists conversations durably, yet not every message type or metadata field is guaranteed across all versions.

### 13.1. Ordering and timestamps

Spring AI 2.x documentation notes that `JdbcChatMemoryRepository` retrieves messages **oldest to newest**, using `sequence_id` in the schema to maintain order. Creation-time metadata can be read via `JdbcChatMemoryRepository.CONVERSATION_TS`.

When upgrading from an older schema, apply migrations before relying on these columns. Avoid ad-hoc manual SQL updates that scramble message ordering within a conversation.

### 13.2. Tool calling is not fully restored by this API

In the `JdbcChatMemoryRepository` API line documented by Spring AI, **`AssistantMessage` instances containing tool calls and `ToolResponseMessage` instances are filtered out on save**, so you cannot expect those tool messages to reappear on readback.

If your product needs full tool-call lifecycle replay, evaluate **Session Memory with the JDBC session repository**, designed to persist a broader range of event types. This lesson focuses on text context recovery through `ChatMemory` within the module scope.

### 13.3. Upgrading from ChatMemory to Session Memory

According to Spring AI **2.1.0** documentation, `ChatMemory`, its repositories, `MessageChatMemoryAdvisor`, and corresponding auto-configurations **are deprecated** with removal planned in **3.0.0**. The replacement direction is **Session Memory**:

| Conversation Memory API | Session Memory Direction |
| --- | --- |
| `ChatMemory` | `SessionService` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` per new contract |
| `spring-ai-starter-model-chat-memory-repository-jdbc` | `spring-ai-starter-model-session-jdbc` |

**Important:** the two JDBC repositories **do not share tables**. If an application switches to Session Memory, legacy data in `SPRING_AI_CHAT_MEMORY` **is not automatically read** by `JdbcSessionRepository`. Retaining historical conversations requires a verified data migration accounting for message types, ordering, privacy, and schema compatibility. Never swap dependencies alone and assume data was migrated.

## 14. Privacy and Cost of Long-Term Storage

Recoverable data also means data persists longer than a single process lifecycle, making data governance essential.

### 14.1. Access rights and data lifecycle

- Bind conversations to **user/tenant** in an authorization data source; validate before every read, write, or delete.
- Use least-privilege DB accounts, encrypted connections, and secret/environment-based credential management.
- Define retention deadlines, on-demand deletion, backup/restore controls, and copy tracking.
- Avoid logging verbatim `List<Message>`, prompts, or private info while debugging restarts.
- If a conversation is deleted from `ChatMemory` yet was also indexed in a Vector Store or separate audit system, propagate deletion/sync to those stores accordingly.

### 14.2. Cost and performance

| Cost type | When it occurs | How to monitor |
| --- | --- | --- |
| Storage footprint | Messages live in the DB and backups. | Conversation count, message count, table size. |
| JDBC reads/writes | Every memory operation, especially full-snapshot `saveAll`. | Query latency, throughput, locks, transactions. |
| History in prompt | Memory Advisor sends history to the model. | Input tokens, prompt size, LLM latency. |
| Semantic memory | Embedding and Vector Store queries if enabled. | Query volume, stale/duplicate hits, retrieval latency. |
| Migrations/backups | During schema upgrades or incident recovery. | Recovery time and integrity checks. |

Storing 10,000 messages in a database does not mean sending all 10,000 to the model. Conversation memory needs a window policy or selective context retrieval to bound tokens and reduce noise. Full archival history should be governed independently of prompt context.

## 15. Reliable Recovery Testing

A test running inside **a single JVM** does not prove data survives restarts. True verification requires two separate runs pointing to the same persistent database.

### 15.1. Integration test scenario

| Step | Action | Passing criterion |
| --- | --- | --- |
| 1 | Initialize PostgreSQL with a persistent volume and standard schema. | JDBC connection succeeds. |
| 2 | Run A: use ID `course-42` and save one U/A pair. | `findByConversationId("course-42")` returns the pair. |
| 3 | Fully stop application A without deleting the database. | JVM A is gone. |
| 4 | Run B: build a fresh ChatMemory connected to the same DB. | Retrieves U/A using the same ID. |
| 5 | Read an unused ID `course-43`. | Never reads `course-42`'s messages by mistake. |
| 6 | Append a second U/A turn in B. | Stored data reflects the window policy. |
| 7 | Stop B, start C, and query again. | Retained messages continue to appear. |
| 8 | Test an ID the current user does not own. | Backend rejects before hitting JDBC. |

### 15.2. Testing window limits separately

Set `maxMessages(4)`, send three Q&A turns via `ChatMemory.add` or Memory Advisor, then restart. If the earliest turns were evicted by the window policy, that **is not a recovery failure**.

A good verification sequence compares `repository.findByConversationId(id)` **right before shutdown** against data **right after restart**. Both results should match if no writes, deletes, or migrations occurred in between.

### 15.3. Multi-instance testing

Have instance A write a conversation and instance B read from the same database and ID without concurrent updates. Once verified, add a test sending two concurrent writes to the same ID to check for lost updates. Keep persistence tests separate from concurrency tests at first so failure causes stay clear.

## 16. Comprehensive Lab Exercise

**Context:** a teaching assistant manages conversations for multiple students. The application redeploys weekly yet needs to resume ongoing study questions.

**Requirements:**

1. Set up PostgreSQL with a durable volume and the JDBC chat memory schema matching your Spring AI version.
2. Configure `spring-ai-starter-model-chat-memory-repository-jdbc` and `MessageWindowChatMemory(maxMessages=20)`.
3. Write history for two conversations `student-a-session-01` and `student-b-session-01` with synthetic text, then read them back via `ChatMemory.get`.
4. Stop and restart the JVM using the same database and both IDs. Prove both histories recover accurately without mixing.
5. Switch the ID on one call and observe why it returns empty; fix by reusing the app-managed ID.
6. Attach `MessageChatMemoryAdvisor` to `ChatClient` to test follow-up questions if a model provider is available.
7. Test a short window to prove evicted messages do not magically reappear after a restart.
8. Document user/tenant authorization, backup/deletion policies, and a mitigation plan for concurrent writes on the same ID.
9. Describe `JdbcChatMemoryRepository`'s tool-message limits and when to evaluate Session Memory for full conversation archiving.

**Completion criteria:** demonstrated via data read back from a fresh JVM; database and ID preserved; clear distinction between JDBC persistence, `ChatMemory` windowing, `ChatClient` Advisors, and long-term history stores; no real user data used in debugging.

## 17. Self-Check Questions

**1. Once the JDBC repository is enabled, is history guaranteed to survive a restart?**

Not automatically. The database must be durable, writes must commit, the schema must match, the app must connect to the right DB with the right conversation ID, and the window policy must not have evicted the data.

**2. Why isn't `InMemoryChatMemoryRepository` enough?**

It keeps messages inside process RAM; once the JVM exits, those objects and in-RAM data are gone.

**3. Why does `jdbc:h2:mem:chat` still lose data?**

Because that H2 mode stores data in memory, bound to the in-memory database lifecycle. "JDBC" is merely a connectivity interface, not a guarantee of disk-backed storage.

**4. After a restart, `repository.findByConversationId(id)` returns history, yet the bot still forgets—what should you check?**

Check that `ChatMemory` uses the right repository, `ChatClient` has the Memory Advisor attached, the conversation ID is passed properly, history actually reaches the prompt, and token limits aren't truncating it.

**5. Is a random UUID alone enough for security?**

No. An unpredictable UUID helps identify records; the backend must still verify user ownership and tenant scope before reading or writing.

**6. Does `maxMessages(20)` guarantee recovering a full 100-turn conversation?**

No. The window is designed to cap retained messages. For complete history, use an independent store or an event-log model.

**7. Does increasing `maxMessages` after a restart bring back previously evicted messages?**

No, if those messages were already overwritten/deleted from the repository. Raising the limit cannot recreate missing rows.

**8. Do two instances sharing PostgreSQL automatically prevent lost turns from race conditions?**

No. The read–process–write sequence with `saveAll` still risks lost updates when the same ID runs concurrently; ordering/versioning strategies are needed.

**9. When switching from ChatMemory to Session Memory, is legacy JDBC history automatically reused?**

No. The repositories use different tables; a migration plan is required if older conversations must be preserved.

## 18. Conclusion

**Recovering conversations after an application restart** is the ability to retrieve durably persisted messages from `JdbcChatMemoryRepository` via **the right conversation ID** in a new Spring AI process. JDBC handles durable storage, `ChatMemory` determines which context stays retained, and `ChatClient`'s Memory Advisor brings that history back into model calls.

To prove it works, run a **two-run test against the same database**, verifying data via `get` or `findByConversationId` before trusting LLM answers. At the same time, govern access control, schemas/migrations, message windows, concurrent requests, and companion stores so memory remains both helpful and controllable.

### References

- [Spring AI Reference – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): JDBC repository, schema initialization, `ChatMemory`, Advisors, tool-message limits, and upgrade direction.
- [Spring AI Reference – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): schema and package changes and migration notes across versions.
- [Spring AI Reference – JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): the new JDBC architecture when moving to Session Memory.
