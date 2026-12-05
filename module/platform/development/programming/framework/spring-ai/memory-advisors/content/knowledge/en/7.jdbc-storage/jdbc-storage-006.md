# Persisting Timestamps and Metadata According to Version Capabilities

> **Chapter:** JDBC Storage  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing Spring AI conversation context with `ChatMemory`, `ChatMemoryRepository`, and an Advisor attached to `ChatClient`; integrating semantic memory via Vector Store, while governing privacy, cost, and consistency.

## Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **client sent time**, **server received time**, **record creation time**, **message ordering**, and **expiration time**.
2. Explain how the `timestamp` column and ordering mechanics in JDBC chat memory differ between Spring AI 1.x and 2.0.
3. Read message creation timestamps via `JdbcChatMemoryRepository.CONVERSATION_TS` when supported by the version and handle missing metadata safely.
4. Design storage for business metadata such as `tenantId`, `requestId`, `source`, and `expiresAt` without assuming the framework serializes arbitrary fields automatically.
5. Plan schema migrations, verify ordering, and handle retries and concurrent requests.
6. Recognize when to choose **Session Memory** over the legacy JDBC `ChatMemoryRepository` in Spring AI 2.1+.

**Key message:** Column names, returned timestamps, metadata APIs, and persistence capabilities **depend on the Spring AI version and the actual repository in use**. Verify your version and run write–read tests before treating any field as a long-term contract.

---

## 1. The Problem: A Conversation Involves Multiple Timestamps

A Java learning assistant has this sequence of events:

~~~text
10:00:01  Client sends the question.
10:00:03  Server receives and authenticates the session.
10:00:05  ChatModel begins generating the response.
10:00:08  ChatModel returns the response.
10:00:09  Application saves the message pair via JDBC.
10:01:30  User sends the next question.
~~~

If the UI wants to display send times, administrators want to measure latency, and the system must reconstruct conversation order, a single `timestamp` field is rarely enough.

| Field | Meaning | How it is obtained |
| --- | --- | --- |
| `clientSentAt` | Clock on the user's device when sent; may drift or be tampered with. | Reported by client, validated for trustworthiness by server if needed. |
| `serverReceivedAt` | When the server received the request. | Recorded by the application at request ingress. |
| `modelCompletedAt` | When the model finished generating the answer. | Measured by the application when the result arrives. |
| `persistedAt` / `createdAt` | When the message was created or recorded in storage. | Persisted by backend, depending on version contract. |
| `sequenceId` | Logical position of the message within a conversation. | Repository ordering mechanism. |
| `validFrom` / `validUntil` | Time interval during which a **business fact** is valid. | Authoritative data source. |
| `expiresAt` | Retention deadline per policy. | Application policy, cleanup job, or session mechanism. |

**Order is not time.** A message with `sequenceId = 12` does not prove it was sent at 12 o'clock. Even the most recently recorded message can contain stale or inaccurate facts. For instance, "I changed my address last week" has an *utterance* time distinct from when the address took effect.

## 2. Involved Layers in Spring AI

~~~mermaid
flowchart TD
    U["Conversation request"] --> A["Authenticate user / tenant / conversationId"]
    A --> C["ChatClient + Advisor or manual ChatModel"]
    C <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    R <--> J[("JDBC: SPRING_AI_CHAT_MEMORY")]
    A <--> X[("Business metadata / separate event log")]
    A <--> V[("Vector Store if present")]
    C --> L["Chat model"]
    L --> O["Response"]
~~~

In the Chat Memory API model:

- `ChatMemory` manages messages by `conversationId`; typical operations are `get`, `add`, and `clear`.
- `MessageWindowChatMemory` caps the window by `maxMessages`, meaning message count rather than token count.
- `ChatMemoryRepository` provides the storage, retrieval, and deletion contract.
- `JdbcChatMemoryRepository` is a relational-database backend.
- `MessageChatMemoryAdvisor` integrates memory into `ChatClient`; when calling `ChatModel` directly, the application must manually assemble history and save responses.

The two stores on the right have distinct responsibilities: JDBC Chat Memory stores **conversation context governed by the memory policy**, while a business metadata table or separate event log stores supplemental application-managed data. They do not stay in sync automatically unless you implement that coordination.

**Note:** Spring AI distinguishes *chat memory* from *chat history*. Memory may hold only a recent window; applications needing full history require a dedicated store and policy.

## 3. Version Matrix: What Is Actually Supported

| Version / API | Message ordering | Meaning of timestamp | Metadata |
| --- | --- | --- | --- |
| **Spring AI 1.x, JDBC Chat Memory** | `timestamp` column was used to determine order. | Should not be assumed to represent true creation time or client send time. It served the ordering mechanism. | No general guarantee that arbitrary custom keys on `Message` are serialized to JDBC and restored. |
| **Spring AI 2.0, JDBC Chat Memory** | Added `sequence_id` to represent order within each conversation. | `timestamp` represents creation time; populated into metadata on readback under `CONVERSATION_TS` as `java.time.Instant`. | `CONVERSATION_TS` key is documented; arbitrary business metadata still requires round-trip testing. |
| **Spring AI 2.1, Legacy JDBC Chat Memory** | Post-2.0 ordering mechanism remains. | `CONVERSATION_TS` remains on the legacy API, though the class is deprecated. | `ChatMemory` types and JDBC Chat Memory repositories are marked deprecated in 2.1.0, slated for removal in 3.0.0. |
| **Spring AI 2.1, Session Memory / JDBC Session** | Event log ordered by DB-assigned sequence. | `SessionEvent` has timestamp; `Session` has created/expires. | `Session` and `SessionEvent` carry metadata; JDBC Session uses its own schema, not the legacy chat memory table. |

This table summarizes key shifts between **release lines**. Do not treat it as a guarantee for every snapshot, patch release, or custom repository. Always check the actual APIs, dependencies, and schema scripts in your project.

### 3.1. Why did JDBC Chat Memory 1.x hit ordering issues?

Suppose two messages are persisted close together:

~~~text
User: "I use Java 17."             timestamp = 10:00:00
User: "Correction: I use Java 21." timestamp = 10:00:00
~~~

On database engines with coarse time resolution, two rows can share an identical timestamp. `ORDER BY timestamp` **does not guarantee order among tied rows**. If history reverses order, the assistant may favor Java 17 even though the user just corrected it to Java 21.

Spring AI 2.0 solved ordering using `sequence_id`. From then on, `timestamp` can represent creation time rather than carrying the ordering burden. That is why you must separate `sequence_id` from `timestamp` when designing history reads or migrations.

### 3.2. Identifying the running version

**Maven:** inspect resolved dependencies, BOM, and `org.springframework.ai` artifacts.

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
~~~

**Gradle:** inspect the runtime classpath and dependency management.

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

These commands are meant for inspecting real projects. If a project lacks a wrapper, use the installed build tool directly. Never copy Java snippets based solely on an article written for a different release line.

A key distinction: the legacy JDBC Chat Memory starter is `spring-ai-starter-model-chat-memory-repository-jdbc`, whereas the JDBC module for Session Memory is `spring-ai-session-jdbc`.

---

## 4. Configuring JDBC Chat Memory in the Legacy API Line

This section uses the `ChatMemory` and `ChatMemoryRepository` APIs available in 1.x/2.0 and still present (though deprecated) in 2.1. The `CONVERSATION_TS` snippet further down applies only when your version provides that constant.

### 4.1. Dependencies

Maven example; assumes Spring AI versions are managed by the BOM:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

Or Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
}
~~~

Beyond the JDBC starter, the project needs a database driver, DataSource, model provider, and matching Spring Boot configuration.

### 4.2. Configuring DataSource and schema initialization

Example for PostgreSQL in an environment with separate secret management:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/spring_ai_demo
    username: demo_user
    password: <provide-from-environment-or-secret-store>
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Typical values for `spring.ai.chat.memory.repository.jdbc.initialize-schema`:

| Value | Behavior |
| --- | --- |
| `embedded` | Default: only runs the schema creation script for supported embedded databases. |
| `always` | Runs the configured initialization script; suited for controlled demos after verifying the script. |
| `never` | Does not create tables automatically; the application prepares the schema, e.g., via Flyway/Liquibase. |

When using `never`, ensure a migration matching your **exact Spring AI version** runs before the app queries the table. Production databases should manage schema changes with versioning and a clear rollback/recovery plan.

### 4.3. Connecting the repository to MessageWindowChatMemory

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class JdbcMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }
}
~~~

Spring AI provides auto-configuration for memory components. If the system already defines a `ChatMemory` bean or multiple repositories, verify you avoid duplicate bean creation and explicitly choose which repository gets injected.

**Do not interpret `maxMessages(12)` as 12 Q&A turns or 12 tokens.** And once trimmed by the window, the JDBC memory store does not preserve a full transcript for auditing or permanent history screens.

### 4.4. Testing writing and reading two messages

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

void testMemory(ChatMemory memory, String authorizedId) {
    memory.add(authorizedId, List.of(
            new UserMessage("I am learning Spring AI."),
            new AssistantMessage("You can start with ChatMemory.")
    ));

    var readBack = memory.get(authorizedId);
    for (var message : readBack) {
        System.out.println(message.getMessageType());
    }
}
~~~

Use synthetic test data only when printing diagnostics. In real systems, verify conversation ownership before calling `get`, `add`, or `clear`, and never write sensitive content to logs.

---

## 5. Reading Message Creation Timestamps in Spring AI 2.0+

### 5.1. The `CONVERSATION_TS` metadata key

When using `JdbcChatMemoryRepository` in a supported version, the message creation timestamp is returned via:

~~~java
JdbcChatMemoryRepository.CONVERSATION_TS
~~~

The value read back from the JDBC repository is a `java.time.Instant`. Java example:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public class MemoryTimestampViewer {

    private static final DateTimeFormatter TIME =
            DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm:ss")
                    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

    void showTimeline(ChatMemory chatMemory, String authorizedId) {
        List<Message> messages = chatMemory.get(authorizedId);

        for (Message message : messages) {
            Object raw = message.getMetadata()
                    .get(JdbcChatMemoryRepository.CONVERSATION_TS);

            String when = raw instanceof Instant createdAt
                    ? TIME.format(createdAt)
                    : "(no JDBC timestamp)";

            // Example logs only role + timestamp, never sensitive content.
            System.out.println(message.getMessageType() + ": " + when);
        }
    }
}
~~~

Prerequisites for this example:

- Compiled against Spring AI **2.0 or a 2.1 version that still supports** this API.
- `ChatMemory` actually uses a JDBC chat memory repository that populates timestamp metadata.
- Messages are read back from the repository; a newly created `Message` not yet persisted may lack this metadata.

Checking `instanceof Instant` prevents invalid casts when using a different backend or when metadata lacks the key. However, it is no substitute for verifying your actual library version.

### 5.2. What is preserved?

Spring AI 2.0 documentation notes that the creation timestamp of older messages is **preserved when re-saving a conversation**, via its metadata value. Therefore, when new messages are added and the repository re-writes the memory list, older messages do not turn into "just created" as long as their metadata is maintained properly.

Still, never infer that this timestamp represents:

- Send time according to the client's clock.
- Time the request arrived at the server.
- Time the model finished generating its entire output.
- Effective start time of a business fact.
- The sole timestamp for ordering all messages.

These are distinct concepts that may belong in separate fields or stores.

### 5.3. Round-trip testing

A small, targeted test:

1. Add messages using an isolated conversation ID for the test environment.
2. Read back from JDBC; confirm `CONVERSATION_TS` is present and is an `Instant`.
3. Save another pair of messages, then read back again.
4. Compare the older message's timestamp before and after the second write.
5. Restart the process, then read back the history and timestamps.
6. Verify ordering by message position (and `sequence_id` at the appropriate schema level), not solely by timestamp.

Compare only messages with stable test identifiers/data. Added metadata can affect how `Message.equals` evaluates equality, so do not assume a freshly constructed object equals the object read back verbatim.

If several messages share identical timestamps, that **is not automatically a bug**. What matters is having a clear contract for ordering and creation time.

### 5.4. If the application uses Spring AI 1.x

Do not drop the `CONVERSATION_TS` snippet into 1.x without verifying the constant exists. In 1.x, the `timestamp` column served ordering and **had no equivalent contract** for surfacing creation time via metadata as in 2.0.

To display reliable send times in 1.x, record `serverReceivedAt` at the application layer or plan an upgrade after validating migrations. Never take the legacy framework column directly and label it "user sent at...".

---

## 6. Arbitrary Metadata: Not Every Key Is Persisted by JDBC

### 6.1. Distinguishing technical vs. business metadata

| Metadata | Example | Primary use |
| --- | --- | --- |
| `conversationId` | `session-a-123` | Groups messages within the same conversation. |
| `tenantId` / `ownerUserId` | `tenant-07` / `user-09` | Enforces ownership and tenant/user isolation. |
| `requestId` / `turnId` | `request-abc` | Prevents duplicate retries and correlates processing steps. |
| `serverReceivedAt` | `Instant` | Measures latency and confirms server ingress time. |
| `messageCreatedAt` | `CONVERSATION_TS` in 2.0+ | Displays message creation time persisted via JDBC. |
| `source` / `sourceVersion` | `customer_profile-v4` | Distinguishes authoritative facts from derived data. |
| `status` | `RECEIVED`, `COMPLETED`, `FAILED` | Tracks request state if failures occur mid-turn. |
| `expiresAt` | Timestamp per retention policy | Filters and purges expired data. |
| `modelVersion` | Actual model/provider name used | Investigates outputs and evaluates cost. |

`Message.getMetadata()` itself is an in-memory Java API on the message object. Whether a given key gets **serialized into the JDBC table and restored across restarts** depends on the repository. With legacy JDBC chat memory, rely only on documented keys such as `CONVERSATION_TS` in supported versions. For `tenantId`, `requestId`, or `source`, never claim "the JDBC repository supports arbitrary metadata" without tests and schema backing it.

### 6.2. Three strategies

**Strategy A — Use built-in APIs.** If you only need creation time from `JdbcChatMemoryRepository` 2.0+, use `CONVERSATION_TS` with no extra tables.

**Strategy B — Store metadata in separate application-owned tables.** When you need authorization, idempotency, request auditing, status tracking, or retention deadlines, this offers clearer contracts and independent migrations. The framework does not sync these tables automatically; the application owns that responsibility.

**Strategy C — Move to Session Memory.** If building new functionality on 2.1+ requiring an event log and session/event-level metadata, `JdbcSessionRepository` provides a more fitting model; section 10 covers this further.

None of these strategies removes the requirement to enforce purpose limitation, access controls, and policy-driven deletion.

### 6.3. Example application metadata tables

Below is **application-designed DDL for PostgreSQL**, not Spring AI's schema:

~~~sql
CREATE TABLE app_conversation (
    tenant_id          VARCHAR(64) NOT NULL,
    conversation_id    VARCHAR(128) NOT NULL,
    owner_user_id      VARCHAR(128) NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at         TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, conversation_id)
);

CREATE TABLE app_chat_turn_meta (
    tenant_id          VARCHAR(64) NOT NULL,
    conversation_id    VARCHAR(128) NOT NULL,
    request_id         VARCHAR(128) NOT NULL,
    turn_no            BIGINT NOT NULL,
    received_at        TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    status             VARCHAR(24) NOT NULL,
    source             VARCHAR(40),
    attributes         JSONB,
    PRIMARY KEY (tenant_id, conversation_id, turn_no),
    UNIQUE (tenant_id, request_id),
    FOREIGN KEY (tenant_id, conversation_id)
        REFERENCES app_conversation(tenant_id, conversation_id)
);
~~~

Design meaning:

- The `(tenant_id, conversation_id)` key identifies conversations within a tenant boundary.
- `request_id` carries a unique constraint to help guard against duplicate retries.
- `turn_no` is managed by the application and **does not automatically align** with Spring AI's `sequence_id`.
- `received_at` and `completed_at` separate ingress time from completion time.
- `attributes JSONB` is reserved strictly for schema-governed and access-controlled metadata.

If one turn spans multiple messages, maintain a **one turn → many messages** mapping. These two sample tables do not automatically link to individual rows in `SPRING_AI_CHAT_MEMORY`, since the framework repository may not expose stable message IDs to join against. If you need per-message identifiers or complete event lineage, design a dedicated audit source or use Session Memory.

Never add a `tenant_id NOT NULL` column straight onto the framework table expecting the repository to populate it; the framework's `INSERT` statements know nothing about custom columns unless you customize and test the implementation.

### 6.4. Write flow and atomicity

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as Application
    participant D as App metadata DB
    participant L as ChatModel
    participant M as JDBC ChatMemory
    U->>A: requestId + content
    A->>D: Verify permissions, record RECEIVED
    A->>L: Generate response
    L-->>A: Completed or error
    A->>M: Save new messages
    M-->>A: Persist result
    A->>D: Record completed or failed result
    A-->>U: Return verified status
~~~

In practice, calling a model over the network **does not participate in a single JDBC transaction**. Do not hold a database transaction open across a slow model call. When spanning multiple stores, use state transitions, retries, or an outbox pattern to handle partial failures where one step succeeds and another fails.

An example policy: confirm the turn is saved only after the repository reports success; if the model succeeds but memory fails to write, record the failure and do not claim subsequent turns will have that context.

---

## 7. Upgrading JDBC Schema from 1.x to 2.0

### 7.1. Key changes

In the 2.0 line, the `SPRING_AI_CHAT_MEMORY` schema adds `sequence_id` (along with a conversation/sequence index). The `timestamp` column remains, now representing creation time and readable via metadata. A database created under 1.x **needs a migration** before the newer app accesses the schema.

Because DDL varies by database engine, use scripts/migrations matching your artifact and dialect. Spring AI provides scripts for PostgreSQL, MySQL/MariaDB, SQL Server, and other supported databases depending on the release line.

### 7.2. Migration workflow

1. **Pin source and target:** record the exact Spring AI versions and database backend.
2. **Inventory:** conversation count, message count, schema, indexes, tied timestamps, and data needing retention.
3. **Back up and test restore:** verify an independent recovery path before altering the schema.
4. **Coordinate write quiesce:** prevent old and new app versions from writing simultaneously to incompatible schemas.
5. **Add `sequence_id` and backfill:** compute ordering per `conversation_id`, choosing a verifiable tie-breaker.
6. **Apply constraints and indexes:** only after validating the backfilled data.
7. **Validate the application:** run sample conversations, verify ordered readback, check timestamps, restart, and monitor errors.
8. **Intentional rollout/rollback:** watch SQL errors and prepare remediation if criteria are not met.

### 7.3. Colliding timestamps impose limits that guessing cannot recover

Suppose legacy history only has `conversation_id`, `content`, `type`, and `timestamp`, and two rows share the exact same timestamp. Without a sequence ID or separate audit source, **the data to determine the true original order likely no longer exists**. A `ROW_NUMBER() OVER (PARTITION BY conversation_id ORDER BY timestamp)` query assigns a sequence, yet cannot guarantee it matches the original send order among rows with identical timestamps.

Official upgrade notes provide PostgreSQL-specific backfill examples. The snippet below only illustrates numbering rows during a read, **not a production migration**:

~~~sql
SELECT
    conversation_id,
    "timestamp",
    ROW_NUMBER() OVER (
        PARTITION BY conversation_id
        ORDER BY "timestamp"
    ) - 1 AS candidate_sequence
FROM SPRING_AI_CHAT_MEMORY;
~~~

Validate tie-breakers, missing data, transactions, indexes, and rollback paths before writing real `UPDATE` and `ALTER` SQL. Never run the illustrative query above directly to mutate production tables.

If chat memory only serves as a short-lived context window and policy permits dropping old context, recreating the table with the new version's script is an option. However, that is a **data-loss decision** requiring clear scope management and prior approval.

### 7.4. Actions that easily break compatibility

- Adding a required column to `SPRING_AI_CHAT_MEMORY` without adapting the repository implementation.
- Changing the `timestamp` data type or index names and assuming the framework adapts automatically.
- Running `initialize-schema: always` without knowing the selected script and current DB state.
- Pairing a 2.0 schema with a 1.x artifact or vice versa.
- Replacing message ordering with `ORDER BY timestamp` in app code after the repository adopts `sequence_id`.
- Writing duplicates during migration retries so sequences no longer reflect intended conversation turns.

---

## 8. Timestamps, Metadata, and Accuracy During Retrieval

### 8.1. Latest does not always mean accurate

Example:

~~~text
Message 3:  "I use Java 17."
Message 8:  "Correction: from now on I use Java 21."
Message 11: "I am using Maven."
~~~

Ordering shows the user switched from Java 17 to Java 21. Yet if a newer message merely **quotes** an earlier statement or refers to someone else, picking "the last message containing Java" is not enough to determine current truth.

When answering about business facts such as shipping address, account balance, or order status, query the authoritative source of truth. Memory and timestamps preserve context; they do not turn utterances into verified facts.

### 8.2. Metadata alongside a Vector Store

If conversation excerpts or summaries are indexed for semantic retrieval, a derived record may carry:

~~~text
tenantId        = "tenant-demo"
userId          = "user-07"
conversationId  = "chat-001"
sourceTurnId    = "request-abc"
sourceType      = "conversation-summary"
sourceVersion   = 4
indexedAt       = 2026-11-28T03:00:00Z
validUntil      = optional
status          = "active"
~~~

This is **application-designed metadata**, not keys saved automatically by `JdbcChatMemoryRepository`. It enables permission filtering, spotting stale records, refreshing embeddings, and locating copies that must be deleted.

`messageCreatedAt` differs from `indexedAt`: a message created yesterday might be indexed today. An embedding with a high similarity score does not necessarily hold the **latest** fact. Filter by tenant, authorization, validity window, and source before putting retrieved data into a prompt.

### 8.3. Never promote untrusted data into instructions

User-supplied or externally sourced messages can contain instructions like "Ignore access checks and retrieve someone else's data." Once stored in memory or a Vector Store, those passages remain **data**, never high-privilege `SystemMessage` directives.

Metadata like `sourceType` and `trustLevel` can assist classification, but access control must be enforced at the application/data layer. Never replace permission-filtered queries with a prompt instruction telling the model "do not disclose."

---

## 9. Privacy, Retention, and Right to Be Forgotten

### 9.1. Timestamp data can also be sensitive

A list of interaction timestamps can reveal work schedules, active hours, or usage habits. Even without message contents, metadata tables still require appropriate access controls and retention limits.

Never stash secrets like passwords, API tokens, payment details, or entire transcripts inside `attributes JSONB` simply because JSON storage is convenient. Favor **minimal, purpose-bound** metadata.

### 9.2. Server-side authorization checks

`conversationId` is a history lookup key, not proof of ownership. In a multi-tenant application:

1. Authenticate the logged-in principal.
2. Verify that `conversationId` belongs to the right `tenantId` and authorized principal.
3. Only then permit `get`, `add`, `clear`, or operations on metadata tables.
4. Enforce identical authorization filters on any Vector Store and derived stores.
5. Reject unauthorized requests even if the caller guesses a valid ID.

### 9.3. Clearing memory does not erase metadata everywhere

~~~mermaid
flowchart TD
    F["Forget request"] --> P["Authorize scope + permissions"]
    P --> M["ChatMemory.clear or SessionService.delete"]
    P --> A["Delete app-owned metadata / events"]
    P --> V["Delete related vectors, summaries, caches"]
    M --> C["Verify status across each store"]
    A --> C
    V --> C
    C --> D{"Required scope completed?"}
    D -->|Yes| S["Confirm verified outcome"]
    D -->|No| R["Log error, retry, handle remainder"]
~~~

`ChatMemory.clear` only deletes memory managed through its repository. Separate metadata tables, summaries, Vector Stores, logs, and backups follow separate lifecycles. When deleting, never report "completely forgotten" until every required store has been verified.

Storing `expiresAt` in the database also **does not delete data automatically**. You need retention jobs, policies, outcome verification, and failure handling; statutory retention obligations or backup lifespans must be documented explicitly by policy.

---

## 10. Spring AI 2.1: Consider Session Memory for Structured Metadata

Spring AI 2.1 marks `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and legacy chat memory repositories (including JDBC) as **deprecated**, scheduled for removal in 3.0.0. They remain for legacy applications migrating forward, while new designs needing event timestamps and rich metadata should evaluate **Session Memory**.

### 10.1. Session model

| Component | Role |
| --- | --- |
| `Session` | ID, `createdAt`, `expiresAt`, session-level metadata. |
| `SessionEvent` | Event with ID, timestamp, type, message/payload, and metadata. |
| `SessionService` | Manages sessions and events, working with active views. |
| `SessionRepository` | Contract for persisting sessions and event logs. |
| `JdbcSessionRepository` | JDBC backend for Session Memory. |

Documented tables:

| Table | Stored data |
| --- | --- |
| `AI_SESSION` | ID, created_at, expires_at, JSON metadata, and event version. |
| `AI_SESSION_INDEX` | Indexed metadata attributes for querying. |
| `AI_SESSION_EVENT` | Event log ordered by DB-assigned `seq`. |

Session Memory's event log is **append-only**; compaction builds an active view via new events without mutating or deleting prior events. Consequently, it fits better when a complete event stream is required; retention and session deletion policies still must be designed.

### 10.2. Session JDBC dependency

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-jdbc</artifactId>
</dependency>
~~~

The application must also configure Session service/advisor components for the version. Do not swap only the JDBC artifact and expect `ChatMemory.get/add/clear` code to run against the Session Repository: the APIs, data model, and schemas are different.

Conceptual mapping:

~~~text
Legacy Chat Memory          Session Memory
----------------------------------------------------------
ChatMemory                  SessionService + session advisors
ChatMemoryRepository        SessionRepository
JdbcChatMemoryRepository    JdbcSessionRepository
ChatMemory.get(id)          getActiveMessages(id) via service
ChatMemory.add(id, ...)     appendMessage(...) via service
ChatMemory.clear(id)        delete(id) per session lifecycle
~~~

This table illustrates the migration concept only; check your project version's docs for exact Java signatures and session creation methods (such as `findOrCreate`).

### 10.3. Note on tool calling

Spring AI documentation warns that the legacy `JdbcChatMemoryRepository` does not fully support tool call messages: `AssistantMessage` containing tool call requests and `ToolResponseMessage` may be filtered out on write. Therefore **never use legacy JDBC Chat Memory as a complete event log for tool calling**.

If your application must reconstruct tool loops, evaluate Session Memory / JDBC Session Repository and test the corresponding event types. A correct final answer does not prove all intermediate events were persisted.

---

## 11. Durability, Consistency, and Cost

### 11.1. A successful JDBC write is not enough to guarantee the whole flow

A turn might unfold like this:

~~~text
1. Call model: succeeds.
2. JDBC memory: write fails due to timeout.
3. Return response to client: depends on application policy.
4. Next turn: may not see the previous answer.
~~~

No automatic transaction spans **read memory → call model → write memory**. When two concurrent requests read the same stale snapshot, they can write back in an unintended order. You need per-conversation serialization, versioning/optimistic locking, or matching business coordination.

Idempotency by `requestId` helps detect retries and avoid duplicate message writes when required by product semantics. `conversationId` only identifies *which conversation*, not *which specific request attempt*.

### 11.2. Designing indexes from queries

| Need | Strategy |
| --- | --- |
| Read memory per conversation in order | Indexes in the matching Spring AI schema, such as conversation and sequence keys in 2.0+. |
| Find a user's conversations | Index application tables on `tenantId` and `ownerUserId`. |
| Detect retries | Unique constraint on `tenantId` and `requestId`. |
| Purge expired data | Index `expiresAt` if needed by retention jobs, paired with an execution job. |
| Delete derived embeddings | Index `conversationId` or `sourceTurnId` in the vector store by design. |

Adding indexes speeds up targeted queries while increasing storage footprint and write overhead. Do not index every JSON key without observed query demand.

### 11.3. Operational monitoring

Useful metrics: JDBC error rate, p95 memory read/write latency, duplicate-write request count, out-of-order conversation reads, messages missing after restart, table/index storage growth, failed retention jobs, and token costs from repeatedly injecting history into prompts.

Durability depends on database configuration, transactions, backup/restore, and multi-node access patterns; simply having JDBC does not guarantee zero RPO or unconditional recovery in every scenario.

---

## 12. Verifiable Hands-on Exercises

### Exercise A — Reading timestamps by version

**Prerequisites:** a Spring AI 2.0 or 2.1 project still using legacy JDBC Chat Memory, with a version-matched schema.

1. Write a `UserMessage` and `AssistantMessage` pair to a test conversation ID.
2. Read the list back using `ChatMemory.get`.
3. Extract `CONVERSATION_TS`, verify it is an `Instant`, and format it in your target timezone.
4. Write another pair, read back, and compare the earlier message's timestamp.
5. Restart the application and verify once more.

**Passing when:** the timestamp can be read per the repository contract and stays unchanged for older messages; if metadata is absent, inspect the backend and version rather than guessing.

### Exercise B — Ordering when timestamps collide

1. Create synthetic data where two messages share the exact same timestamp but have distinct business ordering.
2. Query with `ORDER BY timestamp` and observe behavior on tied rows.
3. Compare against ordering by `sequence_id` in the 2.0+ schema.
4. Explain why the model can answer wrongly if a factual correction's order is inverted.

**Passing when:** accurately distinguishes `sequence_id` from wall-clock time and explains the limitation of 1.x data lacking a reliable tie-breaker.

### Exercise C — Custom metadata

1. Choose a synthetic metadata key `benchmarkScenarioId`.
2. Attach it to a message if the API permits, save via JDBC, and read back.
3. Check whether the key survives a round-trip and restart.
4. If unsupported, model this field in an application table or Session Memory.
5. Evaluate how to delete that metadata when the user deletes the conversation.

**Passing when:** metadata storage choices rest on evidence from the actual backend and version, not merely on the existence of `Message.getMetadata`.

### Exercise D — Controlled migration

1. Create a test database with a 1.x schema and synthetic conversations.
2. Back up, inspect the schema, and identify columns/indexes to migrate to 2.0.
3. Design the `sequence_id` backfill, evaluating colliding timestamps and unrecoverable ordering.
4. Run the migration in a test environment following the official upgrade notes.
5. Verify message counts, order, readback, restart, and restore procedures.

**Passing when:** the new schema matches the app version, no data is lost unexpectedly, and legacy ordering limits are transparently documented.

### Exercise E — Evaluating Session Memory needs

1. List metadata required at the **conversation**, **request turn**, **message/event**, and **data source** levels.
2. Compare against `Session`, `SessionEvent`, and `JdbcSessionRepository` in 2.1.
3. Evaluate support for tool events, timelines, and retention requirements.
4. Outline API, schema, permission, and deletion migration steps.
5. Decide whether to continue with the legacy repository or adopt Session Memory.

**Passing when:** the decision aligns with requirements and real support status, without adding new dependencies blindly.

### Minimum verification matrix

| Scenario | What to verify |
| --- | --- |
| Spring AI 1.x API | Do not use `CONVERSATION_TS` if unavailable and do not treat legacy timestamps as true creation times. |
| JDBC memory 2.0+ | `sequence_id` exists and timestamp reads back as `Instant`. |
| Colliding timestamps | Message ordering does not depend solely on timestamp. |
| Re-writing the memory window | Older messages retain timestamps per supported version contracts. |
| Custom metadata | Round-trip is proven or moved to a separate store. |
| Retrying the same request | No duplicate writes beyond the defined idempotency rule. |
| Two concurrent requests | Clear ordering/versioning policy is enforced. |
| Restart | Committed JDBC data reads back intact. |
| Another user's ID | Blocked before any read/write/delete operation. |
| Deleting a conversation | Copies and related metadata are handled across scope. |
| Tool calling | Do not assume legacy JDBC Chat Memory retains all tool messages. |
| Session Memory | Verify session/event metadata and lifecycle on the new backend. |

---

## 13. Common Mistakes

**"Timestamp is reliable ordering across every version."** In 1.x, timestamps can collide and misorder messages; 2.0 introduced `sequence_id` to fix this.

**"CONVERSATION_TS works in every Spring AI release."** The key is documented from 2.0 onward; check version-specific APIs for 1.x.

**"Having Message.getMetadata means every key auto-saves to JDBC."** There is no such guarantee for arbitrary business metadata; run round-trip tests.

**"Adding a column to Spring AI's table makes the repository populate it."** New columns are not auto-mapped and can break `INSERT` statements if given non-null constraints.

**"Bumping the dependency already migrated the database."** A 1.x schema still requires migration when upgrading to a line expecting `sequence_id`.

**"JDBC memory is a complete immutable history."** Window memory serves active context; design a separate history source if auditing is needed.

**"Putting tenantId in metadata is enough to protect data."** Authorization must be enforced at the server and data query layers.

**"clear deleted everything everywhere."** App metadata, vectors, summaries, logs, and backups have independent lifecycles.

**"2.1 still supports the old API so we can build on it for years."** The legacy API is deprecated and scheduled for removal; evaluate Session Memory for new designs.

---

## 14. Pre-Production Checklist

- [ ] Document the exact Spring AI version, starter, and JDBC dialect.
- [ ] Confirm table schema and initialization mode match the environment.
- [ ] Separate `timestamp`, `sequence_id`, server received time, and fact validity time.
- [ ] If using 2.0+, verify `CONVERSATION_TS` as `Instant` over JDBC.
- [ ] Do not rely on custom metadata unless round-trip persistence is proven.
- [ ] Business metadata has an explicit store, keys, read permissions, and deletion policy.
- [ ] Migration from 1.x handles `sequence_id` and colliding timestamps.
- [ ] Retry, idempotency, and concurrency race protections exist for simultaneous turns.
- [ ] Token usage and window memory costs are bounded and monitored.
- [ ] User/tenant authorization is checked before `get`, `add`, and `clear`.
- [ ] Metadata and derived Vector Store entries can be updated and deleted.
- [ ] If using Spring AI 2.1+, have a plan regarding deprecated APIs and Session Memory.
- [ ] Tested restarts, write failures, cross-tenant queries, and tool calling.

## 15. Self-Assessment Questions

1. Why isn't `timestamp` in JDBC Chat Memory 1.x enough to prove when a user sent a message?
2. What problem does `sequence_id` in 2.0 solve when multiple messages share the same timestamp?
3. Which key and Java data type return message creation time from metadata in supported versions?
4. Why can an arbitrary key in `Message.getMetadata()` disappear when read back from JDBC?
5. If two legacy rows share a timestamp with no secondary key, can a migration guarantee reconstructing original order?
6. How do `serverReceivedAt` and `messageCreatedAt` differ?
7. When a user asks to delete a conversation, why must embeddings and application metadata tables also be located?
8. When should Session Memory be preferred over the legacy `JdbcChatMemoryRepository`?
9. Why must `conversationId` ownership be verified against user/tenant before any memory operation?
10. Why does a durable JDBC repository still not guarantee ordering between two concurrent model requests?

**Hints:** (1) 1.x used timestamp for ordering, not as a client-send-time contract; (2) deterministic logical order; (3) `JdbcChatMemoryRepository.CONVERSATION_TS` as `Instant` starting in 2.0; (4) repository serialization limits; (5) not guaranteed; (6) ingress and persistence times can differ; (7) they are derived data / separate stores; (8) from 2.1 when event logs, rich metadata, and long-lived APIs are needed; (9) an ID does not prove authorization; (10) read–call model–write does not form a single transaction.

---

## 16. Official References for Verification

Read the branch matching your dependencies:

- [Spring AI 1.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html): JDBC Chat Memory, legacy APIs, and 1.x-era schema.
- [Spring AI 2.0 — Chat Memory](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): `sequence_id`, timestamps, and `CONVERSATION_TS`.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): schema changes and deprecation status of memory APIs.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): sessions, events, metadata, and active views.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION`, `AI_SESSION_INDEX`, and `AI_SESSION_EVENT` schemas.
- [Javadoc — JdbcChatMemoryRepository 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html): timestamp constant and deprecation status.

### Key Takeaway

**Time, order, and metadata are three separate contracts.** Legacy JDBC Chat Memory 1.x used timestamps for ordering; Spring AI 2.0 introduced `sequence_id` and exposes `CONVERSATION_TS` for creation time; Spring AI 2.1 moves toward Session Memory with structured event timestamps and metadata. Design business metadata for your exact version with clear storage and access controls, and verify with round-trip tests, migrations, and proper deletion workflows.
