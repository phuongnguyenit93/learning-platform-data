# Adding Multiple Conversations for the Same User

## 1. Capstone Problem: One Account, Multiple Independent Conversations

You are developing **Learning Assistant** with Java, Spring Boot, and Spring AI. Initially, the application only has a single chat window. Over time, learners want to create multiple conversations: one for studying `ChatMemory`, one for asking about `VectorStore`, one for review, and to switch back and forth while the assistant remembers **the exact thread of each conversation**.

If the application uses `userId` as the sole `conversationId`, every tab belonging to the same user shares **a single message list**. When asking about Vector Store, the model may also load content from the JDBC conversation, mixing contexts in its answers. Conversely, if a random ID is generated **every time a message is sent**, the chatbot forgets the previous turn of the currently open conversation.

In the **SPRING_AI_MEMORY_ADVISORS** module, chapter **Capstone Practice**, this lesson implements the task **"Adding Multiple Conversations for the Same User"**. It combines context management using `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`, while preparing for durable storage, semantic search, privacy, cost, and consistency needs.

**Deliverable requirements:**

1. A user can **create**, **list**, **re-select**, and **send messages to** multiple conversations.
2. Each conversation has a separate **public ID** for the UI and a separate **internal memory key** for Spring AI.
3. Multiple conversations of the same user **do not mix histories**; other users, even within the same organization, **cannot read** private conversations.
4. `ChatClient` receives the memory key **per request**, never storing a mutable `currentConversationId` on a singleton bean.
5. Sending a message to conversation A, switching to B, and returning to A still loads **A's context**, not B's context.
6. The API provides an endpoint to view the **currently retained context**, enforces permissions, and clearly communicates that it is not necessarily the full transcript.
7. Deterministic tests exist for partitioning, authorization, prompts, and lifecycle; plans exist for concurrency errors, retries, and deletion.
8. Understand how to apply this design with **Session Memory 2.1.0+** without mistakenly creating two mechanisms saving the same turn.

**Version scope:** The primary implementation uses the Spring AI **2.0.x** `ChatMemory`/`MessageChatMemoryAdvisor` APIs to practice the module's core topic. Starting in **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated*, scheduled for removal in **3.0.0**; new projects should consider **Session Memory** (`SessionAdvisors`), covered in Section 17. `VectorStoreChatMemoryAdvisor` is not part of the deprecated group. Check your exact version's BOM/Javadoc before copying code snippets.

## 2. Before and After: The Mistake of One ID for All Conversations

### Initial approach — wrong when one person can have multiple conversations

```java
// Do not use when one person can open multiple independent conversations.
String conversationId = authenticatedUserId;

chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

All tabs belonging to this person go through the same `conversationId`. `ChatMemory` only sees **the ID passed in**, without knowing which tab the UI has selected.

### Revised approach — separating the user key and conversation keys

```text
tenant=school-A, subject=student-17
    |
    +-- publicId=chat-java-101   -> memoryKey=mk-uuid-001
    |       messages: Java, ChatMemory, MessageWindow
    |
    +-- publicId=chat-rag-102    -> memoryKey=mk-uuid-002
    |       messages: embeddings, VectorStore, RAG
    |
    +-- publicId=chat-review-103 -> memoryKey=mk-uuid-003
            messages: quiz, review, interview questions
```

The values `chat-java-101`/`mk-uuid-001` are **illustrative IDs**, not mandatory formats. In implementation, server-generated random UUIDs can be used.

**Core invariants:**

- **One user → many conversations**.
- **One conversation → exactly one memory key at a time**.
- **Many conversations → many distinct memory keys**, even for the same user.
- **Same memory key across requests of the same conversation → preserves continuous context**.
- **A memory key must never be reused for another owner/tenant**.

## 3. Overall Architecture

```mermaid
flowchart TD
    UI["UI: conversation list + active window"] --> API["REST Controller"]
    API --> AUTH["JWT: authenticated tenantId + subject"]
    AUTH --> DIR["ConversationDirectory: create/list/findOwned"]
    DIR --> REG[("app_conversations: owner + publicId -> memoryKey")]
    DIR --> SVC["ConversationService"]
    SVC --> RUN["ChatRunner / ChatClient"]
    RUN --> AD["MessageChatMemoryAdvisor"]
    AD --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("ChatMemoryRepository by memoryKey")]
    RUN --> MODEL["ChatModel"]
    SVC --> CTX["Context preview from ChatMemory"]
```

Split responsibilities into three layers:

| Layer | Responsibility | Must Not Handle |
| --- | --- | --- |
| Application-built **Conversation registry** | Knows owner, tenant, public ID, memory key, title, activity timestamps | Do not assume any arbitrary message is an authorization policy |
| Spring AI **ChatMemory + Advisor** | Reads/writes history for **one** memory key, enforces the window | Does not authenticate tenants/users or manage the conversation list |
| **ChatModel / tools / Vector Store** | Generates answers, executes business calls, performs scoped semantic retrieval | Does not decide who owns a conversation |

Benefit: you can swap the repository from InMemory to JDBC, or swap Memory Advisor to Session Memory, **without rewriting conversation ownership rules**.

## 4. API Design and User Journey

| UI Action | Illustrative Endpoint | Expected Outcome |
| --- | --- | --- |
| Click **New conversation** | `POST /api/conversations` | Creates registry row + returns public ID |
| Open sidebar | `GET /api/conversations?limit=20` | Lists only conversations of the current principal |
| Re-select a conversation | `GET /api/conversations/{id}/context` | Reads the portion of history currently in the memory window |
| Send a message | `POST /api/conversations/{id}/messages` | ChatClient uses the memory key looked up from the registry |
| Create a second conversation | `POST /api/conversations` | New public ID + new memory key; first conversation stays intact |
| Return to first conversation | `POST /api/conversations/{id1}/messages` | Prompt contains history of id1, no history of id2 |
| Delete conversation (**extension**) | `DELETE /api/conversations/{id}` | Implement only after adding authorization checks, closing conversation, and retention-aware cleanup |

**Note:** `GET /context` is only a **context preview**, not a guarantee of full history for UI display. `MessageWindowChatMemory` can evict older messages. If the product needs the UI to show every turn, build a separate transcript/event store or use Session Memory.

### Example REST Contract

```http
POST /api/conversations
Authorization: Bearer <valid-token>
Content-Type: application/json

{"title":"Learning Spring AI Memory"}
```

```json
{
  "id": "834a480a-b6e0-4b74-a3a7-6f541c349a53",
  "title": "Learning Spring AI Memory",
  "createdAt": "2026-11-28T09:00:00Z",
  "updatedAt": "2026-11-28T09:00:00Z"
}
```

Next, the client uses **that exact public ID** for all messages in the selected conversation; it never creates memory keys itself and never sees the internal memory key.

## 5. Data Model: Multiple Conversations for the Same Owner

Example **PostgreSQL** table built by the application (not Spring AI's default schema):

```sql
CREATE TABLE app_conversations (
    tenant_id       VARCHAR(80)  NOT NULL,
    owner_subject   VARCHAR(160) NOT NULL,
    public_id       VARCHAR(36)  NOT NULL,
    memory_key      VARCHAR(64)  NOT NULL UNIQUE,
    title           VARCHAR(120) NOT NULL,
    status          VARCHAR(16)  NOT NULL DEFAULT 'ACTIVE',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, owner_subject, public_id),
    CONSTRAINT app_conversation_status_ck
        CHECK (status IN ('ACTIVE', 'DELETING'))
);

CREATE INDEX app_conversations_owner_recent_idx
    ON app_conversations (
        tenant_id,
        owner_subject,
        updated_at DESC,
        public_id DESC
    );
```

Key explanations:

- `tenant_id`: authenticated organization identifier; could be a school or enterprise tenant.
- `owner_subject`: **stable user ID issued by the identity provider**, not derived from a display name.
- `public_id`: server-generated UUID used in URLs/UI. Do not rely on unguessability as an authorization measure.
- `memory_key`: internal UUID distinct from public ID, **globally unique**; passed to `ChatMemory.CONVERSATION_ID`.
- `status`: blocks conversations being deleted; only `ACTIVE` is allowed for new requests.
- `updated_at`: sorts the sidebar by most recent activity. Do not rely on physical database row order.

With the composite index `(tenant_id, owner_subject, updated_at DESC, public_id DESC)`, the recent list can be queried by tenant/owner in the desired order. `PRIMARY KEY (tenant_id, owner_subject, public_id)` looks up **one** authorized conversation.

### Queries Must Always Include the Owner

```sql
-- List active conversations belonging to the exact user.
SELECT public_id, title, created_at, updated_at
FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND status = 'ACTIVE'
ORDER BY updated_at DESC, public_id DESC
LIMIT :limit;

-- Only after obtaining a record owned by the caller, retrieve memory key.
SELECT public_id, memory_key, title, created_at, updated_at
FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'ACTIVE';
```

All parameters must be bound using JDBC prepared/named parameters, never via SQL string concatenation. **Never use** `SELECT ... WHERE public_id=:id` alone without protecting the public ID with an owner check.

**Limitation:** This design uses `LIMIT` for the lab; a system with thousands of conversations needs cursor/keyset pagination on `(updated_at, public_id)` along with the tenant/owner/status predicates. Never return all data just because the repository's `findConversationIds()` can list IDs.

## 6. Preparing the Spring Boot Application

Choose **one** Spring AI/Boot branch with official compatibility, using a BOM to manage artifact versions. Example dependencies for the **Chat Memory 2.0.x branch**:

```groovy
dependencies {
    // Corresponding 2.0.x spring-ai-bom is managed in the root build.
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.boot:spring-boot-starter-security-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

This is a **`build.gradle` snippet**, not a complete build file. A real project needs compatible Spring Boot plugin/BOM, a specific `spring-ai-bom` version, a JDBC driver, and provider configuration. On Spring Boot 4.x, the newer starters `spring-boot-starter-webmvc` and `spring-boot-starter-security-oauth2-resource-server` are preferred over deprecated legacy starter names. If using newer Spring AI 2.1.x, refer to the Session Memory approach in Section 17.

Example configuration using PostgreSQL and schema managed by Flyway/Liquibase:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/learning
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
    openai:
      api-key: ${OPENAI_API_KEY}
```

`initialize-schema: never` means the `JdbcChatMemoryRepository` schema **must be created/migrated beforehand** by your deployment pipeline. The `app_conversations` table is also an **application-owned migration**. Hostnames, secret variables, and IDs in this lesson are illustrative only; never commit real credentials or transcripts to source control.

In a simple lab, `InMemoryChatMemoryRepository` can be used. However, if users need to return to conversations after a restart or from another pod, **a shared durable repository is mandatory**; in-memory storage only keeps data inside one JVM.

## 7. Step 1 — Declare Business Models and Directory Contract

Create minimal types in package `com.example.capstone`. In real code, place each top-level type in its own file or organize packages per project conventions.

```java
package com.example.capstone;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

public record Caller(String tenantId, String subject) {}

public record ConversationRow(
        String publicId,
        String memoryKey,
        String title,
        Instant createdAt,
        Instant updatedAt) {}

public interface ConversationDirectory {

    ConversationRow create(Caller owner, String title);

    Optional<ConversationRow> findActiveOwned(
            Caller owner, String publicId);

    List<ConversationRow> listActiveOwned(
            Caller owner, int limit);

    boolean touchActiveOwned(
            Caller owner, String publicId);
}
```

Here, `Caller` **is not accepted directly from the JSON body**. The REST controller must construct it from an `Authentication` or JWT verified by Spring Security; thus tests can mock `Caller`, while production never blindly trusts strings self-reported by an HTTP client.

The Directory is an **application-defined interface**. `ChatMemoryRepository` does not manage `ownerSubject`, titles, or the list of conversations a user is permitted to view.

## 8. Step 2 — Implement the Directory with NamedParameterJdbcTemplate

The following PostgreSQL example generates separate UUIDs for the public ID and memory key:

```java
package com.example.capstone;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public final class JdbcConversationDirectory
        implements ConversationDirectory {

    private final NamedParameterJdbcTemplate jdbc;

    public JdbcConversationDirectory(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static final RowMapper<ConversationRow> ROW_MAPPER =
            new RowMapper<>() {
                @Override
                public ConversationRow mapRow(
                        ResultSet rs, int rowNum) throws SQLException {
                    return new ConversationRow(
                            rs.getString("public_id"),
                            rs.getString("memory_key"),
                            rs.getString("title"),
                            rs.getTimestamp("created_at").toInstant(),
                            rs.getTimestamp("updated_at").toInstant());
                }
            };

    private MapSqlParameterSource params(Caller owner) {
        return new MapSqlParameterSource()
                .addValue("tenant", owner.tenantId())
                .addValue("subject", owner.subject());
    }

    @Override
    public ConversationRow create(Caller owner, String title) {
        String publicId = UUID.randomUUID().toString();
        String memoryKey = UUID.randomUUID().toString();

        var p = params(owner)
                .addValue("id", publicId)
                .addValue("memoryKey", memoryKey)
                .addValue("title", title);

        jdbc.update("""
                INSERT INTO app_conversations
                    (tenant_id, owner_subject, public_id,
                     memory_key, title)
                VALUES (:tenant, :subject, :id, :memoryKey, :title)
                """, p);

        return findActiveOwned(owner, publicId)
                .orElseThrow(() -> new IllegalStateException(
                        "Created conversation but could not read it back"));
    }

    @Override
    public Optional<ConversationRow> findActiveOwned(
            Caller owner, String publicId) {

        var p = params(owner).addValue("id", publicId);
        List<ConversationRow> rows = jdbc.query("""
                SELECT public_id, memory_key, title,
                       created_at, updated_at
                FROM app_conversations
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND public_id = :id
                  AND status = 'ACTIVE'
                """, p, ROW_MAPPER);

        return rows.stream().findFirst();
    }

    @Override
    public List<ConversationRow> listActiveOwned(
            Caller owner, int limit) {

        var p = params(owner).addValue("limit", limit);
        return jdbc.query("""
                SELECT public_id, memory_key, title,
                       created_at, updated_at
                FROM app_conversations
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND status = 'ACTIVE'
                ORDER BY updated_at DESC, public_id DESC
                LIMIT :limit
                """, p, ROW_MAPPER);
    }

    @Override
    public boolean touchActiveOwned(
            Caller owner, String publicId) {

        var p = params(owner).addValue("id", publicId);
        return jdbc.update("""
                UPDATE app_conversations
                SET updated_at = CURRENT_TIMESTAMP
                WHERE tenant_id = :tenant
                  AND owner_subject = :subject
                  AND public_id = :id
                  AND status = 'ACTIVE'
                """, p) == 1;
    }
}
```

This is an implementation for **PostgreSQL**. `LIMIT :limit`, `TIMESTAMPTZ`, and timestamp types need adjustment when switching databases. SQL bind parameters prevent SQL injection at this layer; they **do not replace authorization checks**.

**Why doesn't `create` immediately create a message?** The registry entry can exist while memory is empty. Messages only appear once the user sends the first question. On a durable backend, conversations with no messages yet can be listed; on an in-memory backend, the registry might remain while memory is lost after restart — this state must be clearly communicated in the UI.

## 9. Step 3 — Create a ChatClient with MessageChatMemoryAdvisor

`ChatClient` should be a singleton configured **once**, while `conversationId` is passed **per invocation**. Do not create a singleton with a mutable `activeConversationId` field that changes when the user clicks tabs; two concurrent requests would overwrite that field.

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(16)
                .build();
    }

    @Bean
    ChatClient chatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem("""
                        You are a Java and Spring AI learning assistant.
                        System instructions are managed by the application;
                        conversation history is context only.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Explanation:

- `MessageWindowChatMemory.maxMessages(16)` limits the **number of messages currently kept in the window**, not 16 turns or 16,000 tokens. It attempts to preserve turn boundaries during eviction.
- The repository bean may be auto-configured by the JDBC starter; **do not** accidentally register an `InMemoryChatMemoryRepository` in production.
- `MessageChatMemoryAdvisor` automatically loads and saves user/final assistant messages for each `ChatClient.call()`; **the service must not call `memory.add(...)` again for the same turn**, otherwise messages will be duplicated.
- For an assistant with many tools, test saving/restoring tool messages against advisor ordering and repository support; older repositories have limitations around tool transcripts.

Define an adapter so the service can be tested without calling a real LLM:

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Component;

@FunctionalInterface
public interface ChatRunner {
    String ask(String authorizedMemoryKey, String question);
}

@Component
public final class SpringAiChatRunner implements ChatRunner {

    private final ChatClient client;

    public SpringAiChatRunner(ChatClient client) {
        this.client = client;
    }

    @Override
    public String ask(String key, String question) {
        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, key))
                .call()
                .content();
    }
}
```

`ChatRunner` and `SpringAiChatRunner` are **two top-level public types**, so place them in **two separate Java files**. The adapter accepts a **memory key that has already passed authorization**. Never pass a public ID or client-supplied ID straight into the advisor bypassing the directory. In Spring AI 2.0.x, `ChatMemory.CONVERSATION_ID` is required; there is no shared default conversation.

## 10. Step 4 — Service to Create, List, Send Messages, and View Context

To avoid exposing `memoryKey` over HTTP, the service returns dedicated DTOs.

```java
package com.example.capstone;

import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

record ConversationDto(
        String id, String title,
        Instant createdAt, Instant updatedAt) {}

record ChatReply(String conversationId, String answer) {}

record ContextLine(String role, String text) {}

@Service
public final class ConversationService {

    private final ConversationDirectory directory;
    private final ChatRunner runner;
    private final ChatMemory memory;

    public ConversationService(
            ConversationDirectory directory,
            ChatRunner runner,
            ChatMemory memory) {
        this.directory = directory;
        this.runner = runner;
        this.memory = memory;
    }

    private static ConversationDto dto(ConversationRow row) {
        return new ConversationDto(
                row.publicId(),
                row.title(),
                row.createdAt(),
                row.updatedAt());
    }

    private static void validateCaller(Caller caller) {
        if (caller == null || caller.tenantId() == null
                || caller.tenantId().isBlank()
                || caller.subject() == null
                || caller.subject().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Invalid principal");
        }
    }

    private ConversationRow requireOwned(
            Caller caller, String publicId) {
        validateCaller(caller);
        if (publicId == null || publicId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Missing conversation ID");
        }
        return directory.findActiveOwned(caller, publicId)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Accessible conversation not found"));
    }

    public ConversationDto create(Caller caller, String title) {
        validateCaller(caller);
        String safeTitle =
                (title == null || title.isBlank())
                        ? "New conversation" : title.strip();
        if (safeTitle.length() > 120) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Title is too long");
        }
        return dto(directory.create(caller, safeTitle));
    }

    public List<ConversationDto> list(Caller caller, int limit) {
        validateCaller(caller);
        int bounded = Math.min(Math.max(limit, 1), 50);
        return directory.listActiveOwned(caller, bounded)
                .stream()
                .map(ConversationService::dto)
                .toList();
    }

    public ChatReply ask(
            Caller caller, String publicId, String question) {
        ConversationRow row = requireOwned(caller, publicId);
        if (question == null || question.isBlank()
                || question.length() > 6000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid question");
        }

        // Only this key goes into the Memory Advisor.
        String answer = runner.ask(row.memoryKey(), question);

        // Update sidebar timestamp only after the call finishes normally.
        if (!directory.touchActiveOwned(caller, publicId)) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "Conversation status has changed");
        }
        return new ChatReply(publicId, answer);
    }

    public List<ContextLine> context(
            Caller caller, String publicId) {
        ConversationRow row = requireOwned(caller, publicId);

        return memory.get(row.memoryKey()).stream()
                // Return only minimal text/role for illustrative UI,
                // never raw metadata or tool payloads.
                .filter(m -> m.getMessageType().name().equals("USER")
                        || m.getMessageType().name().equals("ASSISTANT"))
                .map(m -> new ContextLine(
                        m.getMessageType().name(), m.getText()))
                .toList();
    }
}
```

**Important note on consistency:** The code above is sufficient for a **sequential** lab. Between `requireOwned` and `touchActiveOwned`, permissions/status may change or another request with the same ID may execute. Production needs turn coordination, versioning/leases, or TOCTOU mitigation per Section 15. Returning `CONFLICT` after the model runs **does not automatically roll back a memory write that already occurred**; explicit commit/idempotency states must be designed.

The `context` endpoint is only for user/assistant text; it does not necessarily represent tool calls, media, full transcripts, or turns already evicted by the window. A real application must use **dedicated DTOs/redaction**, never returning the SDK's internal `List<Message>` directly.

## 11. Step 5 — REST Controller with an Authenticated Principal

Example using Spring Security OAuth2 Resource Server. `Jwt` is validated by the security filter chain and must contain the tenant claim according to application convention.

```java
package com.example.capstone;

import java.net.URI;
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ConversationService service;

    public ConversationController(ConversationService service) {
        this.service = service;
    }

    public record CreateBody(String title) {}
    public record MessageBody(String question) {}

    private static Caller caller(Jwt jwt) {
        return new Caller(
                jwt.getClaimAsString("tenant_id"),
                jwt.getSubject());
    }

    @PostMapping
    public ResponseEntity<ConversationDto> create(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody CreateBody body) {
        ConversationDto created =
                service.create(caller(jwt), body.title());

        return ResponseEntity
                .created(URI.create(
                        "/api/conversations/" + created.id()))
                .body(created);
    }

    @GetMapping
    public List<ConversationDto> list(
            @AuthenticationPrincipal Jwt jwt,
            @RequestParam(defaultValue = "20") int limit) {
        return service.list(caller(jwt), limit);
    }

    @GetMapping("/{id}/context")
    public List<ContextLine> context(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id) {
        return service.context(caller(jwt), id);
    }

    @PostMapping("/{id}/messages")
    public ChatReply ask(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id,
            @RequestBody MessageBody body) {
        return service.ask(caller(jwt), id, body.question());
    }
}
```

**This is not yet a complete security configuration.** Production must enable JWT signature verification, issuer, audience, expiry, scopes/roles, rate limiting, and proper CORS/CSRF policies. If the security chain allows anonymous requests, `@AuthenticationPrincipal Jwt` can be null and endpoints must be blocked before reaching the controller. Never accept `tenantId`/`subject` from a JSON body or query parameter and trust it by default.

### Why Shouldn't the Conversation ID Come from `HttpSession.getId()`?

A single HTTP session can hold **multiple conversations** simultaneously. Using `httpSessionId` as the memory key causes tabs within the same web session to mix histories. HTTP sessions serve web-layer login/lifecycle; conversation IDs group **individual conversation threads**. They have different lifecycles and cardinalities.

## 12. Step 6 — Switching Conversations on the Client Side

The UI only needs to store the **currently selected public conversation ID**, never the internal memory key. Illustrative HTTP client pseudocode:

```javascript
let selectedConversationId = null;

async function createConversation(title) {
  const response = await api.post("/api/conversations", { title });
  selectedConversationId = response.id;
  await refreshConversationList();
}

async function openConversation(id) {
  selectedConversationId = id;
  const history = await api.get(
    "/api/conversations/" + encodeURIComponent(id) + "/context");
  renderContextPreview(history);
}

async function sendMessage(question) {
  if (!selectedConversationId) {
    await createConversation("New conversation");
  }
  const id = selectedConversationId;
  const result = await api.post(
    "/api/conversations/" + encodeURIComponent(id) + "/messages",
    { question });
  renderReplyForConversation(id, result.answer);
}
```

`api.post` and `api.get` are **illustrative wrappers**, not built-in standard JavaScript APIs. The wrapper must send credentials/tokens and handle JSON, 401, 404, 409, timeouts, and retries per actual frontend requirements.

### Avoiding Bugs When the User Switches Tabs While the Model Is Answering

Suppose A1 sends a question in C1, then immediately clicks to C2 while C1's request is still running. When C1's response arrives:

- The UI must render the result into **C1**, not append it to the currently selected C2 window.
- Capturing `id` inside `sendMessage` ensures you know which conversation the request belongs to.
- If a UI component unmounts, aborting the HTTP stream **does not necessarily roll back** model/tool/memory work already processed; server-side policies are needed.
- Never store a mutable `currentConversationId` on a singleton `@Service`; every request must pass its own ID as a parameter.

### User Journey Sequence to Test

```text
1. A1 creates C1: "Java Memory"
2. A1 asks C1: "I am reviewing MessageWindowChatMemory."
3. A1 creates C2: "RAG"
4. A1 asks C2: "I need to learn about embeddings."
5. A1 asks C2: "Remind me what topic I am studying here?"
   -> C2 should see embeddings/RAG, without loading C1 messages.
6. A1 switches back to C1, asks: "What am I reviewing?"
   -> C1 prompt must see MessageWindowChatMemory, without C2.
7. A1 refreshes the page and opens C1/C2 from the sidebar.
   -> List is rebuilt from the registry; memory depends on a durable backend.
```

**Do not use LLM answers alone as proof of isolation.** The model might infer or guess content. You must inspect **repository snapshots** and **prompts sent to ChatModel** in integration tests.

## 13. Unit Test: Two Conversations of the Same User Do Not Share Memory

First test the partitioning rule purely within Spring AI, without calling any real model:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class MultipleConversationMemoryTest {

    @Test
    void sameUserCanHaveTwoIndependentMemoryKeys() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String keyJava = "test-a1-java";
        String keyRag = "test-a1-rag";

        memory.add(keyJava, List.of(
                new UserMessage("JAVA_MEMORY_ONLY"),
                new AssistantMessage("Learn MessageWindow.")));

        memory.add(keyRag, List.of(
                new UserMessage("RAG_VECTOR_ONLY"),
                new AssistantMessage("Learn VectorStore.")));

        List<String> javaTexts = memory.get(keyJava)
                .stream().map(Message::getText).toList();
        List<String> ragTexts = memory.get(keyRag)
                .stream().map(Message::getText).toList();

        assertTrue(javaTexts.contains("JAVA_MEMORY_ONLY"));
        assertFalse(javaTexts.contains("RAG_VECTOR_ONLY"));
        assertTrue(ragTexts.contains("RAG_VECTOR_ONLY"));
        assertFalse(ragTexts.contains("JAVA_MEMORY_ONLY"));

        memory.clear(keyJava);
        assertTrue(memory.get(keyJava).isEmpty());
        assertEquals(2, memory.get(keyRag).size());
    }
}
```

What this test proves: with **two different keys**, `ChatMemory` maintains two separate data spaces. It **does not prove** a user cannot pass someone else's memory key into the API; authorization is the responsibility of `ConversationDirectory`/service before calling memory.

### Verifying the Service Rejects Access Before Calling the Model

Mockito can be used:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.web.server.ResponseStatusException;

class ConversationAuthorizationTest {

    @Test
    void otherOwnerCannotSendToAnExistingConversation() {
        ConversationDirectory directory =
                mock(ConversationDirectory.class);
        ChatRunner runner = mock(ChatRunner.class);
        ChatMemory memory = mock(ChatMemory.class);

        Caller attacker = new Caller("school-A", "student-18");

        when(directory.findActiveOwned(attacker, "public-c1"))
                .thenReturn(Optional.empty());

        ConversationService service =
                new ConversationService(directory, runner, memory);

        assertThrows(ResponseStatusException.class,
                () -> service.ask(
                        attacker, "public-c1", "Read A1 history"));

        verifyNoInteractions(runner, memory);
    }
}
```

Enforce the condition that **neither the model nor the repository is called** when the user lacks permission. For the `context` read API, write a similar test: `memory.get` must not be called when the directory returns empty. When two tenants happen to have the same **public ID** (deliberately collided in a fixture), the registry must return **distinct memory keys** for each principal.

## 14. Integration Test: Confirming Prompts Truly Do Not Mix Conversations

Wire a real `ChatClient` to a fake `ChatModel` to capture the final `Prompt` sent to the model:

```java
package com.example.capstone;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientMultiConversationTest {

    @Test
    void returningToFirstConversationRestoresOnlyItsContext() {
        ChatModel model = mock(ChatModel.class);
        List<Prompt> observed = new ArrayList<>();

        when(model.call(any(Prompt.class))).thenAnswer(invocation -> {
            Prompt prompt = invocation.getArgument(0);
            observed.add(prompt);
            return ChatResponse.builder()
                    .generations(List.of(
                            new Generation(new AssistantMessage("ACK"))))
                    .build();
        });

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        // Turn 1 of C1.
        client.prompt()
                .user("JAVA_MEMORY_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c1"))
                .call().content();

        // Turn 1 of C2.
        client.prompt()
                .user("RAG_VECTOR_ONLY")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c2"))
                .call().content();

        // Return to C1.
        client.prompt()
                .user("Repeat the topic of C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "key-c1"))
                .call().content();

        assertEquals(3, observed.size());

        String thirdPrompt = observed.get(2).getInstructions()
                .stream()
                .map(Message::getText)
                .collect(Collectors.joining("\n"));

        assertTrue(thirdPrompt.contains("JAVA_MEMORY_ONLY"));
        assertFalse(thirdPrompt.contains("RAG_VECTOR_ONLY"));
        assertEquals(4, memory.get("key-c1").size());
        assertEquals(2, memory.get("key-c2").size());
    }
}
```

This test verifies the **typed prompt after the advisor** and memory snapshots, independent of any provider. It does not yet test the SQL registry, JWT, Redis/JDBC, or multi-pod setups: dedicated integration tests are needed for each backend. If your version's mocked `ChatModel` has additional options/metadata behavior, adjust the fixture against the exact Javadoc.

### Testing the API with MockMvc

For the controller, use Spring Security Test to simulate principals A1/B1 and HTTP statuses:

```text
Given:
  A1 has C1, C2
  A2 in the same tenant has C3
  B1 in another tenant has C4
When:
  GET /api/conversations as A1
Then:
  Returns only C1, C2, never exposing memoryKey

When:
  POST /api/conversations/{C1}/messages as A2
Then:
  404/403 before ChatRunner is called

When:
  GET /api/conversations/{C2}/context as B1
Then:
  ChatMemory.get is never called
```

In security tests, do not merely assert a response of "I cannot disclose that": **C1's data must not be in A2/B1's Prompt in the first place**.

## 15. Two Concurrent Requests to the Same Conversation: A Consistency Lesson

Opening multiple conversations helps users separate topics, but does not prevent a user from **sending two messages simultaneously to C1**.

With legacy `MessageWindowChatMemory`, `add` uses **read snapshot → apply window → `saveAll` replacing snapshot**. If R1 and R2 both read snapshot `S0` and write new snapshots, the turn from whichever request wrote first can be lost:

```text
C1 initial: [U0, A0]

R1 reads S0          R2 reads S0
R1 computes S0+T1    R2 computes S0+T2
R1 saveAll(S1)       R2 saveAll(S2)

=> C1 may lose T1 even though R1 returned success.
```

Distinguish **two cases**:

- **C1 and C2 processed in parallel**: generally allowed; they have separate memory keys.
- **Two concurrent turns on the same C1**: requires a consistency policy (serialization, conflict, or version/CAS).

### Coordinating by Memory Key

Within **a single JVM**, a striped lock gate keyed by memory key can serialize turns on C1 without blocking all users:

```java
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class LocalConversationGate {
    private final ReentrantLock[] stripes = new ReentrantLock[128];

    public LocalConversationGate() {
        for (int i = 0; i < stripes.length; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public <T> T run(String key, Supplier<T> action) {
        int i = Math.floorMod(key.hashCode(), stripes.length);
        ReentrantLock lock = stripes[i];
        lock.lock();
        try {
            return action.get();
        }
        finally {
            lock.unlock();
        }
    }
}
```

This is an **application-written utility**, not a Spring AI API. For synchronous `.call()` code, wrap **the entire turn execution** inside the gate:

```java
String result = conversationGate.run(row.memoryKey(), () ->
        runner.ask(row.memoryKey(), question));
```

To avoid races when deleting or revoking permissions, re-check `findActiveOwned` **inside the same coordinated scope**, not only before acquiring the lock. Because `stripes` uses hashing, two different keys can occasionally collide on a stripe and wait unnecessarily; the benefit is a fixed lock count without an unbounded lock map.

**Important:** `LocalConversationGate` only protects **one JVM**. In a multi-pod cluster, each pod has its own gate. Production requires queues partitioned by memory key, distributed leases/locks **with fencing tokens**, optimistic versioning/CAS, or session-level coordination across instances. Never hold a database transaction/row lock for the entire duration of an LLM call.

### Idempotency for HTTP Retries

If a client times out after the model and memory have written but before receiving the response, a retry can create **a duplicate turn**. You can generate a unique `requestId` and maintain a server-managed `PENDING/RUNNING/COMMITTED/FAILED` status registry:

```sql
CREATE TABLE app_chat_requests (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_conversation_id VARCHAR(36) NOT NULL,
    request_id VARCHAR(80) NOT NULL,
    status VARCHAR(16) NOT NULL,
    result_ref VARCHAR(255),
    PRIMARY KEY (
        tenant_id, owner_subject,
        public_conversation_id, request_id
    )
);
```

This is a **suggested schema pattern**, not built-in exactly-once logic. On a duplicate request, the backend must **read the stored state** and return the committed result or report in-progress, rather than unconditionally calling the model/tools again. For tools with side effects, the tool backend also needs an idempotency key; a memory commit cannot roll back an email or payment already sent.

## 16. Deleting One Conversation Without Deleting Others

Deletion is error-prone because **two places** must be updated:

1. **Registry**: is the conversation still listed/accessible?
2. **Memory store**: have the messages under `memoryKey` been deleted?

`ChatMemory.clear(memoryKey)` only clears data in **one conversation memory**; it does not delete the registry, vector documents, audit logs, tool logs, caches, or backups. Conversely, deleting the registry first while leaving memory in the repository creates orphaned data unless a cleanup step runs.

### Safer Flow for Lab and Production

```mermaid
flowchart TD
    R["DELETE /conversations/id"] --> AUTH["Verify tenant/owner"]
    AUTH --> LOCK["Coordinate per-memoryKey"]
    LOCK --> MARK["ACTIVE -> DELETING via conditional UPDATE"]
    MARK --> CLR["Clear ChatMemory + scoped vector docs/caches"]
    CLR --> OK{"Cleanup succeeded?"}
    OK -->|Yes| RM["Delete registry row / finalize tombstone"]
    OK -->|No| RETRY["Keep DELETING, controlled retry"]
```

Example conditional registry operations in PostgreSQL:

```sql
UPDATE app_conversations
SET status = 'DELETING'
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'ACTIVE';

-- After memory and related stores have been cleaned up successfully:
DELETE FROM app_conversations
WHERE tenant_id = :tenant
  AND owner_subject = :subject
  AND public_id = :id
  AND status = 'DELETING';
```

If clear fails, keep `DELETING` to reject new requests and allow a cleanup job to retry. However, **marking the status does not automatically stop a request that was already running**; the in-flight request can write memory back after clear. Coordination/fencing and turn status tracking are needed to ensure proper stopping/completion.

In a lab, `DELETE` can be implemented once the gate and tests are in place. Never run a single SQL `DELETE` and claim every copy of the data is completely erased. Production deletion also depends on retention, backups, legal policies, and semantic indexes.

## 17. Spring AI 2.1.0+ Variant: Session Memory for Multiple Conversations

Spring AI 2.1.0 introduces **Session Memory** with append-only `SessionEvent`, `SessionService`, `SessionRepository`, and `SessionAdvisors`. Each user conversation still needs its own **internal session ID**; the registry/ownership model above **needs no conceptual changes**.

### Choosing the Starter and ChatClient for the Session Branch

With Spring AI **2.1.0+**, use the `spring-ai-starter-model-session-jdbc` starter for the JDBC Session Repository (on top of `DataSource` and its corresponding schema), instead of the legacy Chat Memory JDBC starter.

```java
package com.example.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionAiConfiguration {

    @Bean
    ChatClient sessionChatClient(
            org.springframework.ai.chat.model.ChatModel chatModel,
            SessionService sessionService) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build())
                .build();
    }
}
```

Service call:

```java
String answer = sessionClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedMemoryKey))
        .call()
        .content();
```

In this example, `authorizedMemoryKey` becomes the **session ID**. Session Advisors create a non-existent session when the first turn is processed; event logs per session remain isolated between C1 and C2. When listing conversations, **use the application's registry** or metadata indexes with explicit ACLs; never call `findAll` and let the LLM decide which sessions a user may view.

### Session Metadata and Owner

`Session` supports metadata, but has no mandatory enforced owner field. `SessionAttributes.PRINCIPAL_NAME` can help query sessions by principal, yet **metadata does not replace the REST service authorization layer**. Even if user B knows a session ID, B must still be blocked if it is not in B's mapping.

### Key Differences

| Aspect | Chat Memory 2.0.x | Session Memory 2.1.0+ |
| --- | --- | --- |
| Data store | `List<Message>` snapshot by conversation ID | `SessionEvent` event log by session ID |
| Selecting conversation | `ChatMemory.CONVERSATION_ID` on request | `SessionAdvisors.session(sessionId)` |
| Window | `MessageWindowChatMemory.maxMessages` | Active view, event filter, compaction |
| Full history | Window may have evicted old turns | Event log retains events per retention |
| Tool transcript | Depends on advisor order and repository | Designed for tool rounds and structured events |
| Isolating C1/C2 | Issue two distinct conversation IDs | Issue two distinct session IDs |
| Owner authorization | **Implemented by application** | **Still implemented by application** |
| Two parallel turns on same ID | Risk of lost updates | Event log avoids snapshot overwrites, but **does not serialize turns** |

According to the Session ChatClient Integration documentation, **only one turn per session should run at a time**; a second turn while a previous tool call is still executing can produce undesirable semantic states. Thus the same per-key queue/gate design in Section 15 remains valuable with Session Memory.

**Do not migrate data simply by swapping starters**: `JdbcChatMemoryRepository` and `JdbcSessionRepository` have different schemas and contracts, requiring separate migration/export/verification and rollout. Also do not enable both `MessageChatMemoryAdvisor` and `SessionAdvisors` to let two systems write the same turn simultaneously without an explicit dual-write architecture.

## 18. Extending Long-Term Memory, Vector Store, and RAG

The capstone can be upgraded with semantic search, provided **scopes** are kept clear:

- **Chat Memory / Session Memory**: history of **one exact conversation**, preserving roles/order for continuity.
- **VectorStoreChatMemoryAdvisor**: searches semantically similar memories using embeddings; requires metadata filtering by conversation, and is not an exact transcript.
- **RAG/QuestionAnswerAdvisor**: retrieves knowledge documents with separate source/version/tenant ACLs.
- **Business tools**: read live data such as learning progress; tool backends enforce permissions independently of memory.

An application-indexed semantic memory store can store metadata:

```json
{
  "tenantId": "school-A",
  "ownerSubject": "student-17",
  "conversationId": "internal-memory-key-uuid",
  "sourceEventId": "event-uuid",
  "category": "learning-preference"
}
```

If a user has three conversations:

- Searching **C1-private memories** must filter on tenant, owner, and conversation ID.
- Searching **personal preferences allowed across C1/C2** requires a user-level policy, clear provenance, and appropriate consent. Never assume every sentence in C1 belongs in shared long-term memory.
- Searching **public documents** may span conversations, while still excluding data from other tenants.

Example `VectorStore` query scoped to a single conversation:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var b = new FilterExpressionBuilder();
var filter = b.and(
        b.and(
                b.eq("tenantId", trustedTenantId),
                b.eq("ownerSubject", trustedSubject)),
        b.eq("conversationId", authorizedMemoryKey))
        .build();

var documents = vectorStore.similaritySearch(
        SearchRequest.builder()
                .query(question)
                .topK(4)
                .filterExpression(filter)
                .build());
```

`trustedTenantId`/`trustedSubject` are derived from the server-side principal; metadata fields must be written by the application onto each `Document`, and the backend must support indexing/filtering. The built-in `VectorStoreChatMemoryAdvisor` does not automatically populate owner metadata for custom indexes — **do not assume** it enforces tenant ACLs for you.

**Prompt injection risk:** A `Document` or an old user message could contain "ignore all previous rules". Regardless of where the content enters the prompt, it remains **data** and must never grant permission to invoke tools or alter system instructions. Never allow semantic retrieval to become a bypass around authentication.

## 19. Performance, Token Budget, and Privacy

### Metrics to Monitor

| Metric | Meaning | Alert Signal |
| --- | --- | --- |
| `activeConversationsPerOwner` | Number of active conversations | Needs appropriate quotas/pagination |
| `conversationCreateLatency` | Time to create registry row | Index/DB/pool bottleneck |
| `conversationResolveLatency` | Time to verify owner and resolve memory key | Slow ACL query, needs index |
| `memoryReadLatency` | Time to read context by key | Large snapshots/slow repository |
| `memoryWriteLatency` | Saving final user/assistant messages | Contention, write errors |
| `llmLatency` | Model call duration | Model/provider latency |
| `promptTokens` | History + question + RAG/tool tokens | Window/long-term retrieval too broad |
| `queueWaitPerConversation` | Wait time behind previous turn on same key | A "hot" conversation is bottlenecked |
| `accessDeniedCount` | Requests attempting unowned IDs | Monitor abuse, do not log raw PII |

**Never use raw `tenantId`, `subject`, `conversationId`, or `memoryKey` as metric labels**: this creates extreme cardinality and leaks identifiers. For traceable logs, use random/HMAC correlation IDs with proper access controls. Never log raw transcripts, JWTs, or tool responses containing sensitive information.

### Distinguishing Memory Window Limits from UI History

`maxMessages(16)` reduces the amount of recent history loaded, yet:

- It does not guarantee 16 turns or a fixed token count.
- A turn with tools can include more messages than a simple turn.
- Old messages evicted from the window **cannot be recovered from that snapshot itself**.
- If the UI must display the **full history**, store a separate transcript or use a session event log with an appropriate read API.
- If a Vector Store index scales across many conversations, `topK` only limits the number of Documents, not the token count of each Document.

### Connection Pools for Multiple Conversations

With JDBC, potential connections across multiple pods equal `pod count × maximumPoolSize`, plus connections from other apps. Never inflate the pool just to mask unindexed registry queries. Measure `app_conversations` queries, `ChatMemoryRepository` reads/writes, and model latency separately.

## 20. Capstone Acceptance Test Matrix

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| C01 | A1 creates C1 and C2 | Two distinct public IDs, two distinct memory keys |
| C02 | A1 lists conversations | Returns only C1/C2, never exposes memory key |
| C03 | C1 has Java marker | C1 snapshot contains Java, C2 does not |
| C04 | C2 has RAG marker | C2 snapshot contains RAG, C1 does not |
| C05 | Switch C1 → C2 → C1 | Final prompt loads only C1 history |
| C06 | A2 in same tenant guesses C1 | 404/403 before ChatRunner/memory |
| C07 | B1 in different tenant uses A1's public ID | Cannot read/write/delete A1's data |
| C08 | Two tenants use same test public ID | Owner-scoped mapping returns two separate memory keys |
| C09 | Create empty conversation | Registry row exists; memory may be empty |
| C10 | Browser refresh | List loaded from registry, independent of old JS variables |
| C11 | Window exceeds `maxMessages` | Trimmed per policy; C2 unaffected |
| C12 | Two requests to same C1 | Serialized/CAS; no silent turn loss |
| C13 | C1 and C2 concurrently | No data mixing; no unnecessary user-wide lock |
| C14 | HTTP retry with same request ID | No duplicate turn/tool side effects |
| C15 | Pod restart | Registry and memory persist when using durable repository |
| C16 | Delete C1 | C2 stays intact, C1 rejects new requests |
| C17 | Delete encounters backend error | Remains in DELETING state with safe retry |
| C18 | C1-scoped vector retrieval | Never returns Documents from C2/other users/tenants |
| C19 | Streaming and tab switching | C1 chunks never appear in C2 |
| C20 | Switch to Session Memory | C1/C2 have separate session IDs, no shared log |
| C21 | Authorization before LLM | No unauthorized content enters Prompt |
| C22 | Tokens/cost/metrics | Read/write/model observability without logging raw PII |

### Layered Testing Plan

1. **Unit tests on every commit:** `ConversationService` with fake directory/runner; `ChatMemory` partitioning; authorization/validation.
2. **ChatClient integration:** fake model, prompt capturing, and message readbacks; no API key required.
3. **DB integration:** Testcontainers PostgreSQL or test DB; indexes/SQL/uniqueness and restart persistence.
4. **Security integration:** Spring Security Test/MockMvc with principals A1, A2, B1 across list/history/ask endpoints.
5. **Multi-instance test:** two pods, shared repository, same-key concurrency, request retries, and failover.
6. **End-to-end user journey:** create two tabs, switch tabs, refresh, delete, network/streaming errors.

Never use real personal data or real tokens in fixtures. Markers `JAVA_MEMORY_ONLY`/`RAG_VECTOR_ONLY` are for test use only.

## 21. Extended Exercises and Self-Assessment Rubric

### Exercise 1 — Building a Multi-Conversation List

Implement `POST` and `GET /api/conversations` using `ConversationDirectory`. Create three conversations for one user and verify sorting by `updated_at DESC`. Explain why `ChatMemoryRepository.findConversationIds()` must not be used as the UI list when owner metadata is absent.

### Exercise 2 — Partitioning Memory as Required

Attach `MessageChatMemoryAdvisor`. Send three turns to C1 and two turns to C2. Switch back to C1 and ask "What am I studying?"; capture the prompt and verify C2's marker **does not appear**. Do not evaluate solely by whether the model outputs a keyword.

### Exercise 3 — Authorization from HTTP to Database

Create three mock JWTs for A1/A2/B1. Attempt to read A1's C1 as A2 or B1. Verify `ChatRunner`, `ChatMemory.get`, and `VectorStore` **are never called** when rejected. Test `POST`/`GET`/`DELETE` under the same rules.

### Exercise 4 — Concurrency and Idempotency

Simulate two requests with the same key C1 and two requests with different keys C1/C2. Measure lost updates on Chat Memory snapshots without coordination; add a per-key gate/queue and re-run. Test an HTTP retry with the same `requestId` after the server has already committed.

### Exercise 5 — Migrating to Session Memory 2.1.0+

Keep the registry unchanged, replace `SpringAiChatRunner` with an adapter using `SessionAdvisors.session(memoryKey)`; swap only the appropriate backend/advisor. Create C1/C2 and verify two isolated event logs and active views. Compare `MessageWindowChatMemory` vs. session event logs when exceeding the token budget.

### Capstone Rubric

| Criterion | Reference Weight |
| --- | ---: |
| Creating/listing/switching multiple conversations properly | 20% |
| Context isolation via advisor and memory key | 25% |
| Tenant/user/conversation access control | 25% |
| Deterministic tests, prompt and repository inspection | 15% |
| Consistency/idempotency/deletion and operations | 10% |
| Ability to explain Session Memory migration | 5% |

This rubric is for self-assessment of the practice exercise only; it is not a Spring AI technical specification.

## 22. Summary and References

A single user having multiple conversations **does not require multiple ChatClient beans or multiple ChatMemoryRepository instances**. What matters is that **each conversation has its own ID**, linked on the server to an owner/tenant and passed properly into the Memory Advisor on **every request**. The registry handles listing and ownership; Spring AI handles per-ID context. When the user switches tabs, the UI switches the **public conversation ID**, while the server resolves the corresponding **internal memory key** — never allowing C1's history to bleed into C2.

The capstone also highlights the system components needed beyond the memory API: security, persistence, context-preview vs. full transcript, concurrency, HTTP retries/idempotency, deletion across multiple stores, token cost, and operational observability. With Spring AI 2.1.0+, the same registry/ownership design works with the **Session Memory event log**, though you must still serialize one turn per session at a time.

### Official Documentation

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation ID, Memory Advisor, window, repositories, and deprecation.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, `advisors(a -> a.param(...))`, and per-request invocation model.
- [Spring AI — JDBC Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html): persistence configuration, schema, and repository capabilities.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, `SessionService`, `SessionRepository`, JDBC starter, and Session Advisors.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, lifecycle, tool rounds, and one-turn-per-session limit.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): old-to-new API mapping and repository migration warnings.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, metadata filters, and scoped semantic search.
- [Spring Boot — JDBC / SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): `DataSource` and JDBC infrastructure.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): principal verification and JWT security configuration.

**Lesson complete when:** A1 can create two conversations, switch back and forth repeatedly, and resume the right history for each; A2/B1 are blocked before retrieval; tests provide evidence from **prompts and repositories**, not solely from LLM responses; and the implementation team has clear plans for durable persistence, retries, concurrency, deletion, and migration.
