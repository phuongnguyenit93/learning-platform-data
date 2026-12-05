# Generating Server-Side Conversation IDs and Binding Them to Authenticated Identities

An AI assistant can serve thousands of users, each opening many different conversations. To maintain accurate history, Spring AI uses a **conversation ID** as a key to retrieve messages from **ChatMemory**. However, **a conversation ID is not proof of ownership**. If an application accepts any ID from the browser and passes it directly into memory, a user can guess or swap IDs to read another account's history.

The solution is to have **the server generate an unguessable conversation ID**, **record ownership in a business data store**, and **verify permissions against the authenticated identity before every read/write/delete operation**. That way, `ChatClient` and Memory Advisor receive only IDs approved by the application.

This lesson belongs to the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module covers managing context with **ChatMemory**, **ChatMemoryRepository**, **Advisors** attached to **ChatClient**, message window limits, combining semantic memory from a **Vector Store**, and controlling privacy, cost, and consistency. The focus of this lesson is the **authentication → authorization → conversation ID → ChatMemory** boundary, a core security prerequisite for those components.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **user identifier**, **tenant identifier**, **conversation ID**, and **the retrieval key in ChatMemory**.
2. Generate conversation IDs on the server using a sufficiently strong random ID generator.
3. Create a conversation catalog table with **owner_user_id**, **tenant_id**, and lifecycle fields.
4. Obtain identity from a trusted authentication mechanism rather than client-declared data.
5. Verify ownership or access permissions before passing **ChatMemory.CONVERSATION_ID** to Memory Advisor.
6. Design endpoints for creating conversations, sending messages, listing, and deleting without leaking history across accounts.
7. Explain the limitations of an unguessable UUID: it does not replace authorization checks, nor does it govern retention or integrity.
8. Write test scenarios covering two users and two tenants with different permissions.

Prerequisites: Java, Spring Boot, REST APIs, basic Spring Security, and familiarity with `ChatMemory` and `ChatClient`.

## 2. Distinguishing Four Types of Identifiers

| Identifier | What Is It Used For? | Trusted Source |
|---|---|---|
| **User ID** | Identifies a system user | Identity provider or internal user table mapped after authentication |
| **Tenant ID** | Identifies an organization/data space and authorization policy | Verified claims combined with server-side membership verification |
| **Conversation ID** | Identifies a logical conversation thread | **Server-generated**, stored in the conversation catalog |
| **Memory key** | Key used to read and write messages in `ChatMemoryRepository` | Determined by the application from an authorized conversation |

Example:

~~~text
Tenant:       school-01
User:         member-108
Conversation: 93519a89-e036-4fd0-a8c3-d4026d75aefe

Business catalog:
  (school-01, member-108)
      owns
  93519a89-e036-4fd0-a8c3-d4026d75aefe

ChatMemory:
  key = 93519a89-e036-4fd0-a8c3-d4026d75aefe
  messages = [USER, ASSISTANT, USER, ASSISTANT, ...]
~~~

**ChatMemory knows how to retrieve messages by ID, but does not inherently know which user or tenant is authorized for that ID.** `ChatMemoryRepository` implementations such as InMemory or JDBC also do not provide an owner-scoped conversation catalog by default.

For multi-tenant applications, you can use a namespaced memory key, such as **tenant-ID + conversation-ID**. Even so, namespacing is merely a key-level data isolation technique; **it does not replace authorization checks**. In the examples below, UUIDs are globally unique so the UUID itself serves as the memory key; access policies still live in the business table.

## 3. Why Not Let the Client Pick an Arbitrary ID?

An insecure integration typically looks like this:

~~~java
// INSECURE: conversationId goes straight from the HTTP request into ChatMemory.
String answer = chatClient.prompt()
        .user(request.text())
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                request.conversationId()))
        .call()
        .content();
~~~

If the client sends an ID belonging to another conversation, Memory Advisor may pull the wrong history or append to it. Using **UUID v4**, long IDs, or a hashed string does not fix this flaw: an ID can appear in URLs, logs, shared messages, screenshots, or leak through API errors.

### 3.1. Three Design Rules

1. **The server generates new IDs.** The conversation creation endpoint does not accept an ID dictated by the browser; the client only receives the ID returned by the server.
2. **The server checks permissions for existing IDs.** Every request to send messages, fetch history, rename, delete, or export transcripts checks owner/tenant or granted membership permissions.
3. **Only then does the server pass the ID to ChatMemory.** Once verification passes, supply the approved ID to the Advisor via **ChatMemory.CONVERSATION_ID**.

### 3.2. Unguessability Is Not Authorization

Java's **UUID.randomUUID()** generates a version 4 UUID backed by a suitable random number source, with a very large ID space. It reduces the chance of guessing other IDs compared to sequential numbering like **1, 2, 3...**. Yet an ID can still be copied or accidentally leaked, so **the mandatory authorization requirement remains a verified identity plus a server-side permission record**.

Avoid key-generation schemes like:

~~~text
conversationId = userEmail
conversationId = username + "-chat"
conversationId = currentDate + "-" + incrementalNumber
conversationId = request.getParameter("id")    // Unchecked
conversationId = "default"                      // Easily mixes everyone into one history
~~~

The examples above can be guessable, contain personal information, collide across tenants, or reuse a single ID for multiple conversations.

## 4. Architecture: Authenticate and Authorize Before Memory Advisor

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant R as Conversation Registry
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemoryRepository
    B->>S: POST /conversations/{id}/messages + access token
    S->>S: Verify token and principal
    S->>R: userId, tenantId, conversationId
    R->>R: Check owner/tenant/state
    alt Authorized
        R-->>C: Allow using conversationId
        C->>A: ChatClientRequest + verified ID
        A->>M: Fetch messages by ID
        M-->>A: Stored history
        A-->>C: Model output / update memory
        C-->>B: Reply
    else Unauthorized
        R-->>B: 404 or 403 per policy
    end
~~~

The diagram shows that **authorization checks must happen before ChatMemory retrieval**. Returning **404 Not Found** for unauthorized IDs helps avoid leaking whether that ID exists. Choosing between 404 and 403 depends on the API contract; apply it consistently without leaking information through error messages or response timing.

### 4.1. Do Not Rely on System Prompts for Security

Instructions such as "do not reveal other users' conversations" are guidance for the model, not an access-control enforcement mechanism. Once an Advisor has placed another user's messages into the prompt, the data has already crossed the security boundary. Authorization must happen **before retrieval**, in application code or the data-service layer.

## 5. Designing the Conversation Catalog Table

**ChatMemoryRepository** stores messages, while the application needs to manage **metadata and ownership**. A PostgreSQL business table can start like this:

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    title VARCHAR(255),
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_conversation_state
        CHECK (state IN ('ACTIVE', 'CLOSED', 'DELETING'))
);

CREATE INDEX idx_conversation_owner_updated
    ON app_conversation (
        tenant_id, owner_user_id,
        updated_at DESC, conversation_id DESC
    );
~~~

This is an **application-designed table**, not the default schema of JDBC `ChatMemoryRepository`. Both stores can share PostgreSQL while serving distinct responsibilities.

| Column | Why It Is Needed |
|---|---|
| **conversation_id** | Global key mapped to `ChatMemory` |
| **tenant_id** | Scopes data isolation across organizations |
| **owner_user_id** | Owner of the conversation |
| **title** | Display title, avoiding querying all messages just to render a list |
| **state** | Blocks chat operations when a conversation is closed or being deleted |
| **created_at** | Operations, display, and auditing |
| **updated_at** | Sorting recent conversations |

If a conversation can be shared among multiple people, a single **owner_user_id** column is insufficient. In that case, introduce a dedicated membership/permissions table, such as **app_conversation_member(conversation_id, user_id, permission)**, and verify permissions like **READ**, **WRITE**, and **DELETE**. Never automatically grant every member of a tenant access to every conversation in that tenant.

### 5.1. Use Stable User Identifiers

Authentication tokens typically include **sub (subject)**, issuer, and additional claims. Depending on the system, `subject` may only be unique within an issuer; email and display name can change. When supporting multiple identity providers, map **(issuer, subject)** to a unique **internal user ID**. Do not assume an email address is a stable or non-reusable owner key.

**tenant_id** must also come from a server-verified source. If tenants can be switched in the UI, the server must verify that the user is actually a member of the selected tenant instead of trusting an arbitrary HTTP header.

## 6. Generating Server-Side Conversation IDs in Java

A business service can accept a verified **AuthenticatedActor**, generate a UUID itself, and persist an ownership record. We use **JdbcTemplate** for illustration, though JPA or another repository can be used depending on the project.

### 6.1. Identity Data Type

~~~java
public record AuthenticatedActor(
        String tenantId,
        String userId
) {}
~~~

**AuthenticatedActor** must be constructed from server-side authentication/authorization, never deserialized directly from client-sent JSON. For readability, the following examples assume the actor has been verified and carries stable IDs.

### 6.2. ConversationRegistry Managing Ownership

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class ConversationRegistry {

    private final JdbcTemplate jdbc;

    public ConversationRegistry(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String create(AuthenticatedActor actor) {
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation
                    (conversation_id, tenant_id, owner_user_id, state)
                VALUES (?, ?, ?, 'ACTIVE')
                """,
                id, actor.tenantId(), actor.userId());

        return id;
    }

    public void requireActiveOwner(
            AuthenticatedActor actor, String conversationId) {

        Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                FROM app_conversation
                WHERE conversation_id = ?
                  AND tenant_id = ?
                  AND owner_user_id = ?
                  AND state = 'ACTIVE'
                """,
                Integer.class,
                conversationId, actor.tenantId(), actor.userId());

        if (count == null || count == 0) {
            // Do not reveal whether the conversation exists under another owner.
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Conversation not found");
        }
    }
}
~~~

Key points:

1. **UUID.randomUUID()** executes on the server.
2. The new ID is stored alongside **tenantId** and **userId** from the authenticated actor.
3. **requireActiveOwner(...)** verifies all three conditions—ID, tenant, and owner—while requiring `state = 'ACTIVE'`.
4. Any invalid ID or ID belonging to another user is blocked **before ChatMemory is called**.

At higher scale, use a **SELECT 1 ... LIMIT 1** query, an appropriate index, and a permission caching strategy if genuinely needed. Note that authorization caches must invalidate entries when permissions change.

**Technical prerequisites:** the example uses Java text blocks, requiring a supporting Java version. The application needs the Spring JDBC dependency, a configured `DataSource`, and a migration creating the business table before startup. Adding only the ChatMemory JDBC starter does not automatically create **app_conversation**.

## 7. Obtaining Identity from Spring Security

An application must not accept JSON like the following and assume the user is authenticated:

~~~json
{
  "userId": "victim-123",
  "tenantId": "another-company",
  "message": "Show me the history"
}
~~~

A common setup is **Spring Security OAuth2 Resource Server** verifying a JWT, then reading the principal from the Security Context. The example below assumes the application has configured **issuer**, signature/expiration validation, and any required validators; **tenant_id** is a claim reliably issued by the identity provider.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
public class ActorResolver {

    public AuthenticatedActor fromJwt(Jwt jwt) {
        if (jwt == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        String subject = jwt.getSubject();
        String tenant = jwt.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN,
                    "Missing required identity claims");
        }

        // In multi-IdP systems, map
        // (issuer, subject) to an internal user ID.
        return new AuthenticatedActor(tenant, subject);
    }
}
~~~

**Note:** simply having the `Jwt` class or a tenant claim **is not sufficient for security**. Configure the resource server to properly validate signature, issuer, audience, and token expiration according to system requirements; verify tenant membership on the server when multiple organizations or tenant switching exist. In multi-issuer systems, map `subject` to an internal user ID as noted in section 5.1.

Never use **request.getParameter("userId")**, an unverified **X-User-Id**, or a tenant supplied in the request body as the source of access rights. If a trusted reverse proxy performs authentication on behalf of the application, you must still establish a clear header-verification, network, and proxy-identity contract.

## 8. Binding the Authorized ID to ChatClient

### 8.1. Configure ChatMemory and Memory Advisor Once

In-memory configuration example for learning:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemoryRepository memoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**ChatModel** comes from the model starter chosen by the project (OpenAI, Ollama, or another provider). **ChatMemoryRepository** can be swapped to JDBC so history survives restarts; that does not change the conversation ID authorization principle.

### 8.2. Service Verifying Permissions Before Calling AI

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ConversationRegistry registry;
    private final ChatClient client;

    public ConversationChatService(
            ConversationRegistry registry,
            ChatClient client) {
        this.registry = registry;
        this.client = client;
    }

    public String ask(
            AuthenticatedActor actor,
            String conversationId,
            String question) {

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        // MUST check before Memory Advisor retrieves history.
        registry.requireActiveOwner(actor, conversationId);

        return client.prompt()
                .system("You are an assistant helping to learn Spring AI in English.")
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
~~~

In the code above, calling **.advisors(...param(...))** only passes the conversation ID to the Memory Advisor already registered via **defaultAdvisors**. It does not register the Advisor a second time.

**Do not call `ChatMemory.get(conversationId)` before `requireActiveOwner`.** Permission checks must apply even if the content is only used to generate an answer rather than returned directly as a transcript over HTTP.

### 8.3. Concurrency Between Permission Check and Model Call

The simple example performs a **permission check followed by a model call**. While the model is processing, the owner's permission might be revoked or the conversation might transition to `DELETING`. This is a **time-of-check/time-of-use (TOCTOU)** issue.

For systems requiring strong consistency, apply a **turn lock**, **conversation version**, **lease**, or per-conversation-ID serialization policy, combined with re-checking state before committing updates. Do not hold a JDBC transaction locking the database across a potentially long-running model call; instead, design the workflow to terminate or discard in-flight turns when permissions change.

## 9. REST API Design: Server Generates, Client Reuses ID

A basic API contract:

| Endpoint | Meaning | Permissions to Check |
|---|---|---|
| **POST /api/conversations** | Create a new conversation ID | Must be logged in with permission to create in the current tenant |
| **GET /api/conversations** | List own conversations | Filter by user/tenant from verified identity |
| **POST /api/conversations/{id}/messages** | Send a new message to the conversation | Must have WRITE permission for the ID |
| **GET /api/conversations/{id}/messages** | Read displayable history | Must have READ permission for the ID |
| **DELETE /api/conversations/{id}** | Delete/close per policy | Must have DELETE permission or be the owner |

### 9.1. Illustrative Controller with Verified JWT

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ActorResolver actors;
    private final ConversationRegistry registry;
    private final ConversationChatService chat;

    public ConversationController(
            ActorResolver actors,
            ConversationRegistry registry,
            ConversationChatService chat) {
        this.actors = actors;
        this.registry = registry;
        this.chat = chat;
    }

    public record CreateConversationResponse(String conversationId) {}
    public record SendMessageRequest(String text) {}
    public record SendMessageResponse(String answer) {}

    @PostMapping
    public ResponseEntity<CreateConversationResponse> create(
            @AuthenticationPrincipal Jwt jwt) {

        AuthenticatedActor actor = actors.fromJwt(jwt);
        String id = registry.create(actor);

        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new CreateConversationResponse(id));
    }

    @PostMapping("/{id}/messages")
    public SendMessageResponse send(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String id,
            @RequestBody SendMessageRequest body) {

        AuthenticatedActor actor = actors.fromJwt(jwt);
        String answer = chat.ask(actor, id, body.text());
        return new SendMessageResponse(answer);
    }
}
~~~

In a production application, add **Bean Validation** on request DTOs, content length limits, rate limiting, tenant authorization, and consistent error handling. Ensure the controller **neither accepts `ownerUserId` or `tenantId` as authentication data from the request body**, nor lets the client specify an ID upon creation.

For APIs using Bearer JWTs, Spring Security must genuinely enforce authentication on these endpoints and validate the appropriate issuer/audience. A minimal **application.yml** example specifying the issuer source:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OIDC_ISSUER_URI}
~~~

This is not a complete security configuration; configure authorization rules, audience validators, and tenant permissions according to your system's security design. **Never disable authentication just to demo conversation IDs.**

## 10. Listing Conversations Safely

**ChatMemoryRepository.findConversationIds()** returns IDs across the scope managed by that repository, which does not mean they are filtered by owner. Therefore, **do not use its result directly for a "My Conversations" endpoint**.

Instead, query the registry table by the authenticated identity:

~~~sql
SELECT conversation_id, title, updated_at
FROM app_conversation
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
  AND state <> 'DELETING'
ORDER BY updated_at DESC, conversation_id DESC
LIMIT :pageSize;
~~~

Here **tenantId** and **userId** are parameters taken from `AuthenticatedActor`, not user-supplied values to escalate privileges. For large datasets, use cursor/pagination and an owner index; if a user has many conversations, do not load full message contents just to render the list.

Always enforce separate authorization checks on **GET /api/conversations/{id}/messages**; filtering the list protects only the listing screen and does not stop a user from calling the endpoint directly with someone else's ID.

## 11. Deleting a Conversation: Metadata and Memory Are Two Different Stores

A common mistake is deleting only from **app_conversation** while leaving history in `ChatMemoryRepository`, or calling only **memory.clear(id)** and leaving metadata displaying an empty thread.

A deletion workflow needs a clear policy, for example:

~~~mermaid
flowchart TD
    D["DELETE /conversations/{id}"] --> A["Authenticate and check DELETE permission"]
    A --> S["Mark state=DELETING and block new messages"]
    S --> M["Clear ChatMemory for ID"]
    M --> T["Delete / hide transcript, metadata, and related indexes"]
    T --> F["Record completion or idempotent retry"]
~~~

In practice:

- **ChatMemory.clear(id)** deletes messages in the configured memory store; it does not automatically delete business tables, transcripts/audit logs, or Vector Store data.
- When data spans multiple stores, deletion does not necessarily fit into a single database transaction. Use an outbox/retry job and a **DELETING** state to guarantee eventual consistency.
- Backups, retention, and data erasure rights must follow application requirements and applicable regulations.
- Before starting deletion, block new write requests for the conversation; if a model request is in flight, the workflow must handle late-arriving responses.

When an application supports **sharing or ownership transfer**, add an access-revocation and auditing workflow rather than merely updating the owner column in the table.

## 12. Notes on Using `MessageWindowChatMemory` and Vector Store

**MessageWindowChatMemory** keeps a finite portion of history by message count. A conversation ID bound to an identity remains valid even when the window has evicted older messages: **ownership is never inferred from what remains in the window**.

**Vector Store** can hold notes or document chunks retrieved semantically. When combining retrieval with history:

1. Identify the authenticated user/tenant before querying vectors.
2. Apply owner, tenant, or share-permission filters directly at the retrieval layer.
3. Inject into the prompt only documents the user is permitted to view.
4. Never treat a valid conversation ID as permission to access every document in the Vector Store.

For example, user A's conversation might ask about a document that only user B is allowed to read. A's memory ID is valid, yet Vector Store retrieval must still deny B's document. **Conversation context authorization and retrieved data authorization are two distinct checks.**

Regarding cost, the choice of ID does not directly reduce tokens; using the right ID prevents mixing in someone else's history. **maxMessages**, summarization policies, and retrieved document limits are what substantially govern prompt size. Measure tokens and latency separately rather than counting only conversations.

## 13. Real-World Risks and Mitigations

| Scenario | Risk | Mitigation |
|---|---|---|
| Client picks an arbitrary conversation ID | Reading or writing another user's history | Server generates IDs and checks registry permissions |
| Reading owner from untrusted body/header | Spoofing a user or tenant | Derive identity from Security Context and verify membership |
| Using email as owner ID | Email changes or gets reassigned | Use a stable internal user ID |
| Reusing a single default conversation ID | Mixing multiple users' histories | Random UUID per conversation |
| Hard-to-guess ID without permission checks | Data exposure if the ID leaks | Enforce authorization on every endpoint |
| Listing via global `findConversationIds` | Exposing conversation IDs across accounts | Query registry filtered by owner and tenant |
| Creating an in-memory `ChatMemoryRepository` per request | Lost history or inconsistent behavior | Use proper bean scope and persistent backend when needed |
| Two concurrent requests on the same ID | Out-of-order turns or lost updates | Synchronization, versioning/sequencing, and retry handling |
| Permission revoked while model is running | Late response writes into a closed conversation | Block writes, re-check state, and design lifecycle transitions |
| Deleting from only one store | Orphaned data or inconsistent UI state | Coordinated deletion/reconciliation workflow |
| Querying Vector Store without tenant filter | Pulling another user's documents into the prompt | Apply data filters before the model call |
| Logging tokens and full prompts | Leaking secrets or personal data | Log minimal metadata and protect log access |

### 13.1. Handling Invalid IDs

If the API expects UUID-formatted conversation IDs, validate syntax:

~~~java
import java.util.UUID;

public static UUID parseConversationId(String id) {
    try {
        return UUID.fromString(id);
    }
    catch (IllegalArgumentException ex) {
        throw new IllegalArgumentException(
                "Invalid conversation identifier");
    }
}
~~~

Syntax validation reduces malformed input errors, but **a valid UUID still does not prove access rights**. You must still check the record against the actor. In production systems, return consistent HTTP 400/404 responses through an exception handler and enforce input length limits.

## 14. Testing Authorization with Two Users and Two Tenants

A reliable test suite requires both permitted and denied cases. Set up sample data:

| Actor | Tenant | User ID | Conversation |
|---|---|---|---|
| A | school-01 | user-01 | conv-A, server-generated |
| B | school-01 | user-02 | conv-B, server-generated |
| C | school-02 | user-01 | conv-C, server-generated |

**Note:** `user-01` across two tenants may represent the same account or two separate accounts depending on the system; the registry must evaluate both tenant and internal identity. Never infer permissions from matching usernames.

### 14.1. Required Test Scenarios

1. **A creates a conversation.** Server returns a UUID; an owner/tenant record for A exists in the registry.
2. **A sends two turns to their ID.** Memory Advisor receives the same conversation ID, and A's history stays isolated.
3. **B sends a message to A's ID.** The service must deny it before calling `ChatClient` or the memory repository.
4. **C uses A's ID.** Denied even if the user ID matches, because the tenant differs.
5. **A supplies a valid UUID that does not exist.** API returns an error without leaking data.
6. **A lists conversations.** Sees only IDs A is authorized for, never B's or C's IDs.
7. **A deletes the conversation.** New requests to the same ID are denied; memory is cleaned up per policy.
8. **Two concurrent requests on the same ID.** Verify ordering, final record state, retries, and behavior when permissions are revoked.

### 14.2. Testing with a Fake ChatClient/ChatMemory

When testing authorization, use a **mock `ChatModel`** or a spy wrapping **ChatMemory** to count reads and writes. For rejected requests, the critical assertion is:

~~~text
registry.requireActiveOwner(actorB, convA)
    -> NOT_FOUND / FORBIDDEN

chatClientCalls == 0
memoryReads == 0
memoryWrites == 0
~~~

Do not assert only that the HTTP response is 404. If the code already read history before returning 404, data has crossed the security boundary even though it did not appear in the HTTP body.

In integration tests, use a security context or signed/mocked test JWT through Spring Security's testing mechanisms. Avoid using real user tokens or calling paid AI services to test a simple authorization rule.

## 15. Hands-On Exercises

### Exercise 1 — Fix an Insecure Endpoint

Given an endpoint accepting **conversationId**, **userId**, and **message** in the request body and calling `ChatClient` directly with that conversation ID, refactor the design to:

- Never accept `userId` as an authentication source.
- Generate the ID on the server when creating a conversation.
- Verify permissions before any memory read or write.
- Return an appropriate error if the ID is unauthorized.

**Acceptance criteria:** a user cannot read or modify someone else's history even when knowing the exact ID.

### Exercise 2 — Build a JDBC Registry

Create the **app_conversation** table from section 5 and the **ConversationRegistry** class from section 6. Using two mock actors with different tenants or users, create two conversations and test **requireActiveOwner**.

**Acceptance criteria:** only the owner in the matching tenant is accepted; invalid IDs or other users' IDs are blocked.

### Exercise 3 — Connect ChatClient and Memory

Attach **MessageChatMemoryAdvisor** once to `ChatClient`, using **MessageWindowChatMemory** with `maxMessages = 8`. Run two turns with the same ID, then test another ID.

**Acceptance criteria:** histories are separated by ID, no duplicate writes occur from registering the Advisor twice, and every request passes authorization checks before retrieval.

### Exercise 4 — Design Conversation Sharing

Add a requirement that user A can grant read access to B without granting write access. Add a membership table and enforce READ/WRITE checks per endpoint.

**Acceptance criteria:** both tenant and granular permissions are verified; merely knowing the ID or having read permission does not grant write access.

### Exercise 5 — Design Deletion and Error Recovery

Suppose metadata deletion succeeds while Redis memory deletion fails. Build a workflow using **DELETING**, idempotent retries, and reconciliation so stale data cannot be accessed again.

**Acceptance criteria:** new chat requests are blocked while the conversation is deleting, errors are recorded, and cleanup can resume reliably.

## 16. Self-Check Questions

1. How do a conversation ID and a user ID differ?
2. Why does a UUID v4 ID still not replace authorization checks?
3. Why should the client not supply its own conversation ID upon creation?
4. What is considered a trusted source for obtaining the owner user ID?
5. Why is verifying tenant membership necessary rather than just reading a tenant name from a header?
6. Does `ChatMemoryRepository` inherently know which user owns a conversation?
7. At what point before Memory Advisor must authorization checks execute?
8. Why is **findConversationIds()** unsuitable for a "My Conversations" endpoint without filtering?
9. Does `MessageWindowChatMemory` evicting old messages end ownership of the conversation?
10. When switching to a JDBC or Redis repository, do the conversation ID authorization rules change?
11. What issues can arise if a model call is running when the owner's permissions are revoked?
12. Why must deleting a conversation handle both metadata and memory?
13. Why does a valid conversation not imply access to every document in the Vector Store?
14. In tests, why should you assert **memoryReads == 0** for rejected requests?

## 17. Summary

**A conversation ID is a key for identifying context, not an access credential.** The server should generate random, unguessable conversation IDs and store their mapping to authenticated identities in a business registry. Every operation to read history, append messages, list, and delete must verify **tenant, owner or share permissions, and conversation state** before using the ID with **ChatMemory**.

In Spring AI, Memory Advisor should receive **ChatMemory.CONVERSATION_ID** only after permissions have been verified. **ChatMemoryRepository** stores messages; it does not replace metadata tables and authorization logic. In production deployments, combine proper authentication, stable IDs, tenant isolation testing, concurrency controls, multi-store deletion mechanisms, and context/cost limits. That foundation keeps conversational memory both useful and isolated across users.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, and conversation IDs.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): passing per-call Advisor parameters.
- [Spring Security Reference — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Bearer JWT validation and claim checks.
- [OWASP Cheat Sheet — Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): per-request authorization checks and preventing unauthorized object access.
