# Sharing a ChatClient Safely Across Multiple Users

## 1. Objective and Real-World Scenario

A Spring Boot chatbot service can serve thousands of users with **a single `ChatClient` bean**. The benefit is sharing model configuration, system prompts, and the advisor chain instead of creating a new client for every HTTP request. What matters is that **conversation history must belong to the right user and the right conversation**, even when many requests run concurrently on the same application.

In the **SPRING_AI_MEMORY_ADVISORS** module, this **ChatClient Integration** chapter focuses on the boundary between shared configuration and per-request state. After this lesson, you will be able to:

- Explain why a single pre-configured `ChatClient` can be shared across multiple users.
- Pass the question, `conversationId`, and advisor parameters into **each `prompt()` call**, avoiding user-specific info in global configuration.
- Bind a conversation to an authenticated identity and verify ownership before reading or writing memory.
- Distinguish independence between conversations from the problem of **two concurrent requests updating the same conversation**.
- Combine `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, windowed memory, and semantic memory without leaking data across tenants.
- Choose a shared repository when scaling across multiple instances, and design tests for privacy, cost, and consistency.

**Version note:** The main examples use `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` from Spring AI 1.1.x/2.0.x. Starting in **Spring AI 2.1.0**, `ChatMemory` and its related advisors are marked *deprecated* and scheduled for removal in 3.0.0; Spring AI moves toward **Session Memory**. User authentication, conversation provisioning, and authorization remain equally necessary when migrating APIs.

## 2. Which Components Are Shared and Which Belong to a Request?

A `ChatClient` created via `ChatClient.Builder` primarily holds **shared configuration**. Spring AI auto-configures a *prototype*-scoped `ChatClient.Builder` when a suitable `ChatModel` exists; each injection point can receive its own builder. A typical application calls `build()` once in a `@Configuration` bean and injects that `ChatClient` into services/controllers.

| Component | Recommended Scope | Notes |
| --- | --- | --- |
| `ChatModel`, built `ChatClient` | Shared across the application when config and dependencies fit | Client initializes a new request spec on each `prompt()`. |
| `ChatClient.Builder` | Used to create/configure the client, typically at startup | Builder mutates configuration; never run per-user builder mutations on a shared instance. |
| `MessageChatMemoryAdvisor` | Can be registered in `defaultAdvisors` of a shared client | Advisor reads the ID from **each call's** context, never hardcoding one ID for everyone. |
| `ChatMemory`, `ChatMemoryRepository` | Shared beans serving many IDs | Data is partitioned by `conversationId` and repository capabilities; it does not check ownership itself. |
| `ChatClient.ChatClientRequestSpec` from `prompt()` | A single specific request | Holds that request's text, options, advisor parameters, and tool registrations. |
| Internal `conversationId` | A single specific conversation | Must be bound by the server to an authenticated user/tenant. |
| Identity, access rights, and question | A single HTTP request | Derived from the authenticated security context, never from a forgeable body field. |

Overview diagram:

```mermaid
flowchart TD
  A["User A: request / conversation A"] --> G["Authenticate + check permission"]
  B["User B: request / conversation B"] --> G
  G --> R["Select internal memory key by owner"]
  R --> C["Same ChatClient bean"]
  C --> D["MessageChatMemoryAdvisor"]
  D --> M["ChatMemory"]
  M --> K[("Shared ChatMemoryRepository")]
  K --> A1["Conversation A history"]
  K --> B1["Conversation B history"]
  C --> L["ChatModel"]
```

**Sharing a `ChatClient` does not automatically mean sharing history.** Isolation depends on the ID passed into the advisor, the storage backend, and application-level authorization checks. Conversely, creating a separate `ChatClient` per user **does not replace** authorization if those clients still write to the same memory key.

## 3. Two Designs That Easily Mix Up Data

### Mistake 1: Using One ID for Everyone

```java
// WRONG: all users read/write the same history stream.
String answer = chatClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
        .call()
        .content();
```

If user A says “My order ID is A123” and user B then asks “What is my order ID?”, the advisor could inject A's history into B's prompt. That is a **context leakage** bug, not merely degraded answer quality.

Recent Spring AI releases **no longer have** `ChatMemory.DEFAULT_CONVERSATION_ID`: `MessageChatMemoryAdvisor` requires an explicit `ChatMemory.CONVERSATION_ID` and fails if it is missing. Still, hardcoding `"default"` yourself remains a security bug even if the code runs.

### Mistake 2: Storing User Data in a Shared Field

```java
// WRONG: request state stored on a singleton service.
@Service
class UnsafeChatService {
    private final ChatClient chatClient;
    private String currentConversationId;

    UnsafeChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String ask(String conversationId, String question) {
        this.currentConversationId = conversationId;
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        this.currentConversationId))
                .call()
                .content();
    }
}
```

Two threads can interleave as follows: A sets `currentConversationId = "A"`, B sets `"B"`, and then A reads the field after B overwrote it. Consequently, request A accidentally uses B's ID. Adding `volatile` or using `AtomicReference` **does not** fix this design flaw: there is still only one shared slot holding the latest ID for all requests.

The solution is keeping `conversationId` in a **local variable** of the call and passing it only to the newly created request spec. Avoid storing request specs, `Authentication`, or per-user data in mutable fields of singleton advisors/services.

## 4. Configuring a Shared `ChatClient`

Assume the Spring Boot app has a `ChatModel` starter and an auto-configured `ChatClient.Builder`. Declare a `ChatClient` and a `ChatMemory` explicitly:

```java
package com.example.multiuser;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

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
                .defaultSystem(
                        "You are a Java learning assistant. Answer clearly and within scope.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

These beans are shared across all requests. In a Spring AI setup with the corresponding memory starter, an in-memory `ChatMemoryRepository` may be provided by default when no other repository is declared. It is handy for learning and testing, yet does not survive restarts and is not shared across instances. In real deployments, switch to a shared repository such as JDBC if history must persist across deployments.

What **can be shared** is the general system prompt and advisor setup. What **must never be hardcoded** in beans is `conversationId`, questions, login tokens, tenant identifiers, Vector Store filter parameters, or per-request permissions.

## 5. Protecting Conversations: Public ID vs. Internal Memory Key

`ChatMemoryRepository` accepts `conversationId` as a read/write key; it **does not know** which user owns that ID. If an HTTP client supplies an arbitrary ID and the server passes it straight to the advisor, someone could guess or obtain another user's ID and make the system read unauthorized history.

A secure design uses two kinds of identifiers:

| Identifier | Who Creates / Manages It? | Purpose |
| --- | --- | --- |
| `publicConversationId` | Issued by server and sent to client; should be unpredictable like a random UUID | Selects the conversation in the API and UI. |
| `memoryKey` | Generated by server and stored with the conversation record | Internal key used with `ChatMemory.CONVERSATION_ID`, never needing to leave the server. |
| `ownerSubject`, `tenantId` | Taken from verified identity and server-side records | Verifies ownership before returning `memoryKey`. |

Example **PostgreSQL** table for mapping ownership:

```sql
CREATE TABLE ai_conversation (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_subject VARCHAR(256) NOT NULL,
    memory_key VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ai_conversation_owner
    ON ai_conversation (tenant_id, owner_subject);
```

When creating a conversation, the server generates `id = UUID.randomUUID()` and `memory_key = UUID.randomUUID().toString()`, then inserts the row with `tenant_id` and `owner_subject` from a validated identity. Each conversation has a **distinct memory key**, even when the same user creates multiple conversations.

On access, the server looks up the key using **all three conditions**: `id`, `tenant_id`, and `owner_subject`. Do not look up by `id` alone and hope model-layer logic enforces permissions. Missing or unauthorized records should return `404 Not Found` or an appropriate denial per system policy, avoiding leaking whether someone else's conversation exists.

```mermaid
sequenceDiagram
    participant U as User
    participant S as API + Spring Security
    participant O as Conversation ownership DB
    participant C as Shared ChatClient
    participant M as Memory repository
    U->>S: POST publicConversationId + message
    S->>S: Verify token / user / tenant
    S->>O: Query id AND tenant AND owner
    alt Unauthorized
        O-->>S: No result
        S-->>U: 404/403
    else Authorized
        O-->>S: Internal memoryKey
        S->>C: prompt().user().advisors(memoryKey)
        C->>M: Read/write by memoryKey
        M-->>C: Right conversation history
        C-->>U: Answer content
    end
```

This design requires **an ownership-mapping database** alongside the chat memory store. One database can host both datasets under separate schemas/tables; `ChatMemoryRepository` does not itself provide conversation management and authorization.

## 6. REST API Example Accepting Verified Identity

The example below illustrates an application using Spring Security OAuth2 Resource Server, a JWT verified for signature/issuer/audience per project configuration, and a configured `ChatMemoryRepository`. Assume the identity provider includes a `tenant_id` claim; this is **an application convention**, not a mandatory claim in every JWT.

With Gradle Groovy DSL, typical dependencies needed (versions managed by compatible Spring Boot BOM and Spring AI BOM):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
    implementation 'org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc'
    runtimeOnly 'org.postgresql:postgresql'
}
```

`application.yml` (pulling all secrets from environment/secret manager):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${JWT_ISSUER_URI}
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

In production, you must verify **audience**, token scopes, trusted tenant mapping, and access rules via Spring Security/authorization server configuration. The code below focuses only on selecting the conversation before calling `ChatClient`; it **does not replace your project's full security configuration**.

### 6.1. Reading `memoryKey` from a Record the User Owns

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.web.server.ResponseStatusException;

@Repository
public class ConversationAccess {

    private final JdbcTemplate jdbc;

    public ConversationAccess(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String requireMemoryKey(
            String tenantId, String ownerSubject, UUID publicId) {

        String key = jdbc.query(
                """
                SELECT memory_key
                  FROM ai_conversation
                 WHERE id = ?
                   AND tenant_id = ?
                   AND owner_subject = ?
                """,
                rs -> rs.next() ? rs.getString("memory_key") : null,
                publicId, tenantId, ownerSubject);

        if (key == null) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Conversation not found");
        }
        return key;
    }
}
```

This SQL query takes `tenantId` and `ownerSubject` from the **authenticated** identity, not the request body. Even if the UUID exists but belongs to another user, the query still returns no `memoryKey`. `JdbcTemplate` uses bound parameters, avoiding SQL string concatenation from input.

### 6.2. Service Sharing `ChatClient`, Passing ID Per Call

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public ChatService(ChatClient chatClient, ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String ask(
            String tenantId, String ownerSubject, UUID publicId,
            String question) {

        // Authorize before the advisor can read or write memory.
        String memoryKey = access.requireMemoryKey(
                tenantId, ownerSubject, publicId);

        // Each prompt() has its own request spec and context.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryKey))
                .call()
                .content();
    }
}
```

There is no `currentUser`, `currentTenant`, or `currentConversationId` field on `ChatService`. Two HTTP requests can share `chatClient` while passing **two different `memoryKey` values** into two separate request specs.

### 6.3. Controller Extracting User and Tenant from JWT

```java
package com.example.multiuser;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatService chats;

    public ChatController(ChatService chats) {
        this.chats = chats;
    }

    public record AskRequest(UUID conversationId, String message) {}
    public record AskReply(String answer) {}

    @PostMapping("/messages")
    public AskReply ask(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody AskRequest input) {

        if (jwt == null || jwt.getSubject() == null
                || jwt.getSubject().isBlank()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Missing valid tenant");
        }

        if (input == null || input.conversationId() == null
                || input.message() == null
                || input.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId and message must not be empty");
        }

        return new AskReply(chats.ask(
                tenantId, jwt.getSubject(),
                input.conversationId(), input.message()));
    }
}
```

The `/api/chat/messages` endpoint must be protected by Spring Security Resource Server with a validated JWT; `@AuthenticationPrincipal` does not configure authentication by itself. The `tenant_id` claim name and associated permissions must be standardized in your identity provider/application. Never accept client-supplied `tenantId` or `userId` fields in JSON as a substitute for verified identity.

HTTP example:

```http
POST /api/chat/messages
Authorization: Bearer <access-token-of-current-user>
Content-Type: application/json

{
  "conversationId": "0252722f-8e88-4ad5-ab23-f4572794b82c",
  "message": "I am learning Spring AI. Please remember that."
}
```

Only use an ID **previously created by the server** for the current user; conversation creation endpoints and auth setup are outside this example's scope. The ownership query rejects nonexistent UUIDs or UUIDs belonging to another user/tenant.

## 7. User Independence and Concurrent Write Risks

Two kinds of concurrency must be distinguished:

| Scenario | Shared `ChatClient` | Memory Handling Needed |
| --- | --- | --- |
| User A and user B ask at the same time, different IDs | Safely creates two separate request specs and runs independently | Repository returns each ID's history; ensure custom advisors hold no shared mutable fields. |
| User A opens two conversations at the same time | One shared client | Each conversation has its own memory key; never merge two threads just because they share an owner. |
| Two tabs update **one** conversation simultaneously | One shared client | Risk of both turns reading the same snapshot and overwriting each other; needs serialization or conflict control. |
| Two pods serve the same conversation | Each pod has its own client, no issue | Repository must be shared and enforce a consistency strategy for the same ID. |

**A shared `ChatClient` does not guarantee that two requests writing to the same conversation are ordered safely.** With `MessageWindowChatMemory`, adding messages typically reads the current list, appends messages, trims the window, and calls `ChatMemoryRepository.saveAll`. Two concurrent requests can interleave:

```text
T0: Memory ID X = [U1, A1]
T1: Request R2 reads [U1, A1]
T2: Request R3 reads [U1, A1]
T3: R2 writes [U1, A1, U2, A2]
T4: R3 writes [U1, A1, U3, A3]
=> R2 may be lost from the final snapshot despite already receiving a reply.
```

Even if the database runs each `saveAll` inside a transaction, **the full read–modify–write sequence** at the memory layer can still be non-atomic. This can be solved by:

1. Serializing turns per `memoryKey`, without blocking other users' conversations.
2. With multiple pods, using queues or distributed locks/versioning; an in-JVM `synchronized` block is not enough.
3. Establishing ordering before calling the LLM, and controlling retries and timeouts so one turn is not recorded twice.
4. Limiting concurrent in-flight turns per conversation; returning a busy status or queuing according to UI design.

Never use a single global lock across all conversations unnecessarily, as that forces independent users to wait on one another.

## 8. One Repository Across Multiple Instances and Memory Window Limits

`InMemoryChatMemoryRepository` keeps data in each process's RAM. When the app restarts or a load balancer routes a request to another pod, a `conversationId` can return empty or divergent history.

```mermaid
flowchart TD
    U["User with verified conversation"] --> LB["Load balancer"]
    LB --> P1["Pod A: ChatClient + Advisor"]
    LB --> P2["Pod B: ChatClient + Advisor"]
    P1 --> D[("Shared JDBC ChatMemoryRepository")]
    P2 --> D
```

With a shared JDBC repository, both pods read the same store and can preserve context across a pod restart. Ensure identical schema, connection credentials, and memory key rules, and test concurrent updates. The legacy JDBC Chat Memory API **does not store full tool-call/tool-response messages**; if full tool transcripts are required, evaluate Session Memory with `JdbcSessionRepository`.

`MessageWindowChatMemory.maxMessages(12)` only limits **the number of messages in one conversation**; it does not limit tokens, does not guarantee storing full history, and does not cap total conversations in the store. A single user sending a long document can produce a huge prompt even with few messages. Cap request lengths, concurrent turns, restored history, and token budgets, and track provider usage.

## 9. Combining Semantic Memory While Maintaining Tenant Separation

`VectorStoreChatMemoryAdvisor` can retrieve semantically relevant messages or content to supplement short-term memory. However, vector queries normally **do not automatically follow `ChatMemoryRepository` ownership rules**. When sharing a vector store:

- Every document/chunk must carry trusted metadata such as `tenantId`, `ownerSubject`, internal `conversationId`, and retention policy.
- Every similarity query must apply a **server-side authorization filter** and return only chunks within the authorized scope. Never take `tenantId` or filters from user prompt text.
- Never let tenant A's data enter tenant B's prompt, even if a vector result has a high similarity score.
- Distinguish similarity search results from strictly ordered conversation history. A vector store does not replace full retrieval from a chat repository or business data source.
- Synchronize deletions across the chat repository, vector index, caches, and data replicas per retention policy.

A critical test: user A stores information exclusive to tenant A; user B asks a question with a very similar embedding. Retrieval results for B **must never contain** A's documents. Checking `ChatMemory.get(id)` alone is insufficient in this case.

## 10. Streaming, Tool Calling, and User Data

With `.stream()`, the application still shares `ChatClient` and sets `memoryKey` per request:

```java
Flux<String> reply = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, memoryKey))
        .stream()
        .content();
```

Before returning the `Flux` from the controller, conversation ownership must be verified. If asynchronous work happens inside the stream, do not rely on HTTP request `ThreadLocal` values to find the tenant after switching threads; propagate identity/context via reactive context mechanisms.

When a client disconnects mid-stream, the stream can receive a `cancel`. Do not assume the advisor saved a complete answer. Verify behavior for `onComplete`, `onError`, and `cancel`, and define which turns are eligible as context for subsequent calls. With tool calling, tool outputs must also be authorized: never pass a tool handle, token, or user A's data into user B's request via shared mutable fields.

Registering a tool like `tools(new UserSpecificTools(...))` **per request** can be appropriate if the tool instance is built for a verified identity. Enforce lifecycle and authorization at the tool layer; do not treat the memory advisor as an authorization system for APIs invoked by tools.

## 11. Multi-User Security Testing Sequence

A minimal test suite should simulate two users A and B, each with at least two conversations, plus a second tenant:

| Scenario | Action | Expected Outcome |
| --- | --- | --- |
| A continues same conversation | A sends their name, then asks again with the same ID | A's memory is restored within window bounds. |
| A starts a new conversation | Use A's new ID | Does not automatically load history from the previous conversation. |
| B uses A's public ID | B sends a request carrying A's ID | API returns 404/403 before calling `ChatClient`; never reads/writes A's memory. |
| Another tenant with matching user subject | Query under another tenant | Never receives `memoryKey` from the first tenant. |
| Two concurrent requests from different users | Send simultaneously to one `ChatClient` bean | Each response has the right context; user IDs never mix. |
| Two tabs on the same conversation | Send two concurrent turns to one ID | Ordering and conflict rules are enforced; no turn silently lost. |
| Two pods + restart | Send alternating requests across two pods, then restart one pod | With a shared persistent repository, history remains retrievable. |
| Multi-tenant vector search | B asks content closely matching A's private data | ACL filter blocks A's results. |
| Delete conversation | A requests deletion of an authorized conversation | Only permitted data is deleted across both memory and secondary stores per policy. |

When checking for data isolation, do not just ask the LLM “Who am I?” and trust its reply. The model might guess right or wrong by chance. Inspect ownership records, the selected `memoryKey`, `chatMemory.get(id)`, and filtered metadata lists (never log raw transcripts in production).

### Pre-Deployment Checklist

- `ChatClient` and advisor beans hold only shared config, never request/user state in mutable fields.
- Every `prompt()` passes `ChatMemory.CONVERSATION_ID` from an **ownership-verified memory key**.
- Clients know only public IDs; the server verifies `tenant + owner + conversation` before any read/write/delete/list operation.
- A serialization strategy exists when one conversation receives concurrent requests.
- Repository is persistent, accessible to all instances, and backed by migrations/backups/retention if data must survive restarts.
- Vector retrieval and tool execution enforce ACL filters independent of `ChatMemoryRepository` partitioning.
- Monitor tokens, latency, error rates, concurrency, and stream cancellation behavior; avoid placing PII/secrets in metrics/logs.

## 12. Moving to Session Memory in Spring AI 2.1.0+

Starting in Spring AI 2.1.0, **Session Memory** stores history as an event log and uses advisors to build context. For new projects, you can use `spring-ai-starter-model-session-jdbc` with a `DataSource` and a shared `SessionService`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient chatClient(ChatModel model, SessionService sessions) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessions).build())
            .build();
}

// On each request, after verifying ownership:
String reply = chatClient.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(memoryKey))
        .call()
        .content();
```

These are two illustrative snippets belonging to two separate places (bean config and request handling), not a single complete Java file. When multiple `ChatModel` beans exist, Spring AI recommends keeping the auto-configured builder or using `ChatClientBuilderConfigurer` so observability and customizers are not lost. Session Memory still **requires an explicit ID per request**, still requires ownership verification, and still faces race risks if turns in the same session run concurrently without application coordination.

`InMemorySessionRepository` also loses data on restart and is not shared across pods. For production persistence, check `JdbcSessionRepository`. Data in legacy JDBC Chat Memory tables **is not automatically read** by the new JDBC Session Repository; migration is a separate task.

## 13. Summary and Exercise

You can **share a single `ChatClient` bean across multiple users** because shared configuration and per-request data live in separate objects. The safety requirement is selecting memory via an **authorized** conversation key, ensuring advisors/custom tools never store improperly scoped mutable state, and using a repository that manages data reliably across instances.

**Exercise:** Use two test accounts and an `ai_conversation` table. Create one conversation per account, send distinct facts, and then swap `publicConversationId` between the two accounts. The API must return an authorization error before invoking the model. Next, fire two concurrent requests to the same ID and propose a serialization mechanism; finally, test tenant-filtered vector search if semantic memory is enabled.

## References

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): prototype-scoped `ChatClient.Builder`, `ChatClient` in controllers, default advisors, and request-spec.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory by `conversationId`, using `MessageChatMemoryAdvisor`, repositories, and migration.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): mandatory explicit `ChatMemory.CONVERSATION_ID`; removal of default IDs.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, session advisors, event storage, and JDBC store.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT validation and principal mapping.
