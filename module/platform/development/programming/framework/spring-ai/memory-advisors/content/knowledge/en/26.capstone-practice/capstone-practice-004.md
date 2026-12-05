# Providing Start New, Continue, and Delete Conversation Operations

An AI assistant is only truly usable in a product when users can **start a new conversation**, **continue an existing conversation**, and **delete a conversation they no longer want to keep**. These three operations sound simple, yet they require solving many issues outside the model's reply: who owns the conversation ID, how to attach the right memory to each request, how to prevent mixing two users, why deleting messages is not enough to erase all data, and what happens if a model call is still running when the user clicks Delete.

This lesson belongs to the **Capstone Practice** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module focuses on managing conversation context using **ChatMemory**, **ChatMemoryRepository**, and **Advisors** integrated with **ChatClient**; practicing saving/retrieving messages, bounding windows, combining semantic memory via **Vector Store**, while protecting privacy, cost, and consistency. In this capstone, we build a **three-operation REST API** with clear contracts and tests, then extend it to safe deletion across multiple instances.

> **Enduring invariant:** a conversation ID is **a key pointing to history**, not proof of access permission. Only an authenticated user verified by the application as the owner/authorized party may continue or delete a conversation. An ID that has entered a deletion state **must never be used to create new turns**.

## 1. Learning Objectives and Deliverables

After this lesson, you will be able to:

1. Design REST contracts for **POST start new**, **POST continue**, and **DELETE request deletion**.
2. Generate conversation IDs **on the server**, managing owner/tenant and creation time via a dedicated registry.
3. Pass the exact conversation ID to Spring AI's **MessageChatMemoryAdvisor** or **SessionAdvisors**.
4. Understand why **ChatMemoryRepository** stores messages but **is not an application ACL table**.
5. Ensure user B cannot continue/delete user A's history even if B knows the ID.
6. Build an **ACTIVE → DELETING → DELETED** lifecycle and appropriate HTTP contract.
7. Use **ChatMemoryRepository.deleteByConversationId(id)** in legacy systems or **SessionService.delete(id)** in Spring AI 2.1+.
8. Block new requests after a delete operation and resolve the scenario where **an AI turn is still running**.
9. Separate memory deletion from deleting semantic memory, Vector Store documents, files, logs, and backups.
10. Test ChatClient using a **fake ChatModel**, without calling a real LLM or spending tokens.
11. Evaluate idempotency, concurrent requests, backend failures, streaming, retries, and TTLs.
12. Distinguish clearly between an **illustrative MVP** and requirements needed before production deployment.

**Practice deliverable:** a Java/Spring Boot API with three endpoints, a PostgreSQL or similar relational registry, a ChatClient with a Memory Advisor, a cleanup job, unit/integration tests, and an acceptance criteria table.

## 2. Business Requirements and System Scope

### 2.1. User Stories

- As a logged-in user, I can click **"New conversation"** to receive a new ID and start with empty history.
- As a user with an existing conversation, I can send the next message with the **old ID** so the assistant reuses the appropriate context.
- As an authorized user, I can click **"Delete conversation"** so the conversation can no longer be accessed/continued; the system cleans up data per policy.
- If a request is running when I delete, the system must **not write resurrected data after physical deletion**.
- I cannot view, continue, or delete conversations belonging to another tenant or user.

### 2.2. What This Lesson Covers and Does Not Cover

| Included in Capstone | Not Automatically Guaranteed by a Three-Operation API Alone |
|---|---|
| Generate new ID, bind owner/tenant | LLM provider automatically remembering all history |
| Continue via Advisor with the right ID | All concurrent turns seeing the latest history |
| Delete memory managed by the repository | Automatic cleanup of Vector Stores, tool logs, files, and backups |
| Block reads/writes when state is not ACTIVE | Distributed locks/atomic multi-store transactions appearing automatically |
| Offline test suite for core invariants | Evaluating real LLM answer accuracy/semantics |
| TTL and guided cleanup mechanism | Full legal compliance without designing retention |

**Three UI actions are not enough to define the data model.** We need at least two state layers: **ownership/lifecycle metadata** and **conversation content**.

## 3. REST Contract: Start New, Continue, and Delete

### 3.1. Endpoint Table

| Method | Path | Purpose | Typical Response |
|---|---|---|---|
| `POST` | `/api/conversations` | Create an empty conversation | **201 Created**, new ID and `Location` |
| `POST` | `/api/conversations/{id}/messages` | Send the next message | **200 OK**, AI answer and ID |
| `DELETE` | `/api/conversations/{id}` | Block usage and request cleanup | **202 Accepted** while deleting |
| `DELETE` | `/api/conversations/{id}` | Called again after deletion completes | **204 No Content** per this lesson's contract |

In this lesson, **DELETE returns 202** because cleaning multiple stores can take time. That does not mean the user may continue the conversation: state transitions to **DELETING** immediately, and all subsequent requests are blocked. For synchronous DELETE, the API can return 204 after deletion completes, provided timeouts, idempotency, and multi-system I/O are accounted for.

### 3.2. Example: Start Conversation

~~~http
POST /api/conversations HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 201 Created
Location: /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "status": "ACTIVE"
}
~~~

The token in this example is a **placeholder**, not a real credential. To avoid putting access credentials in query strings or paths, **never put JWTs in URLs** and never log Authorization headers.

### 3.3. Example: Continue Conversation

~~~http
POST /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6/messages HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"message": "Explain ChatMemoryRepository with a Java example."}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "answer": "..."
}
~~~

The `answer` is produced by a real ChatModel; this is only the **API format**. In unit tests using a fake model, the value will be deterministic, such as `FAKE-ANSWER`.

### 3.4. Example: Delete

~~~http
DELETE /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "status": "DELETING"
}
~~~

Once cleanup succeeds, calling DELETE again can return **204**. If the ID does not exist or is outside the actor's scope, return **404** with a neutral message so as not to disclose whether someone else's ID exists.

### 3.5. Error Matrix for This Lesson

| Case | Suggested HTTP | Meaning |
|---|---|---|
| Unauthenticated or invalid token | 401 | No trustworthy actor identity |
| Authenticated but lacks endpoint permission | 403 | Policy blocks the operation |
| ID does not exist or not owned by actor | 404 | Do not disclose existence of another user's resource |
| Conversation already DELETING/DELETED on continue | 404 or 410 | Lesson uses **404** consistently on read/write paths |
| Request message blank/too long | 400 | Validation error |
| Conversation has an active turn and concurrent turns disallowed | 409 or 429 | Must wait or retry in a controlled manner |
| Backend ChatModel timeout | 502/503/504 per mapping | Never pretend a complete answer was received |
| Async deletion still in progress | 202 | DELETING state has been recorded |

**Note:** when the ID does not exist or belongs to someone else, the message should be **"Conversation not available"** without exposing the real owner in the response.

## 4. Architecture and Data Boundaries

~~~mermaid
flowchart TD
    UI["Web / Mobile UI"] --> API["ConversationController"]
    API --> AUTH["Verified actor from Spring Security"]
    API --> SVC["ConversationService"]
    SVC --> REG[("Conversation Registry<br/>owner, tenant, state, in-flight turns")]
    SVC --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor<br/>or SessionAdvisors"]
    ADV <--> MEM[("ChatMemoryRepository<br/>or SessionRepository")]
    CC --> MODEL["ChatModel"]
    SVC --> CLEAN["Delete worker / scheduled cleanup"]
    CLEAN --> MEM
    CLEAN --> VEC[("Semantic Memory / Vector Store")]
    CLEAN --> BLOB[("Attachments")]
~~~

Distinguish **two stores or two responsibilities**:

1. **Conversation registry**: server-generated ID, owner/tenant, ACTIVE/DELETING/DELETED state, expiration, active turn count, and deletion metadata. This is an **application-owned schema**.
2. **Conversation content store**: where Spring AI stores **messages/events** by conversation ID; e.g., `ChatMemoryRepository` or `SessionRepository`. It **does not automatically provide business authorization** just because IDs are hard to guess.

A system may store both the registry and history in the same PostgreSQL database, in **separate tables**. **Do not depend on Spring AI's internal table names as your registry**: schemas can change across versions and dialects.

### 4.1. Security and Consistency Invariants

1. **A new ID belongs solely to one actor/scope** per policy and has no prior history.
2. **Every read, continue, and delete operation** verifies owner/tenant on the backend.
3. **Only ACTIVE** conversations accept new turns; DELETING/DELETED cannot be continued.
4. **DELETE is safely repeatable**; two concurrent delete requests never cause resurrected data writes.
5. Never physically delete while **an active writer** could still save new messages.
6. `ChatClient` calls must receive the **exact conversation ID**; never use a shared default ID.
7. ChatModel errors must never record a bogus final answer; retries must never trigger arbitrary duplicate actions.
8. Deleting ChatMemory must never be advertised as "erased all data" if VectorStore/backups still hold copies.
9. Data from memory and RAG is reference data and **never grants tool or tenant permissions**.

## 5. Choosing the Spring AI Version for the Capstone

Per current documentation, as of **Spring AI 2.1.0**, **ChatMemory**, **ChatMemoryRepository**, **MessageWindowChatMemory**, and **MessageChatMemoryAdvisor** are marked **deprecated**, slated for removal in 3.0.0; **Session Memory** is the new direction. This lesson still covers the legacy path so learners studying the module thoroughly understand repositories and Advisors, and then shows how to replace them in 2.1.

| Component | Legacy ChatMemory | Session Memory 2.1+ |
|---|---|---|
| Primary data | List of Messages by conversation ID | Session + append-only event log |
| ChatClient integration | `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| Binding ID | `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` or equivalent context key |
| Reading active history | `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| Deletion | `ChatMemoryRepository.deleteByConversationId(id)` / `ChatMemory.clear(id)` | `SessionService.delete(id)` |
| Test store | `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| JDBC store | `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| Tool event history | Limited in some legacy repositories | Session event log supports tool messages |

**Note when switching versions:** the two stores do not share tables automatically. Data in **SPRING_AI_CHAT_MEMORY** is not automatically read by SessionRepository. A real migration needs a plan for migrating data, permissions, and retention, not just renaming the Advisor.

### 5.1. Suggested Dependencies

With Maven and a Spring AI BOM matching a supported Spring Boot version, the legacy path uses ChatClient/ChatMemory APIs and the JDBC starter if persistence is needed:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-client-chat</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

This is the **core dependency list**, not a full `pom.xml`. When using a JWT Resource Server, add the resource-server starter and configure issuer/JWK/algorithm appropriately. With JDBC, you need a JDBC driver, a migration tool (Flyway/Liquibase), a DataSource, and a chosen **ChatModel provider** or a fake in tests. **Never hardcode provider secrets** in code or repositories.

With Spring AI 2.1, prefer **spring-ai-starter-model-session-jdbc** along with **spring-ai-session-advisor**, replacing the legacy JDBC chat-memory dependency. Spring AI 2.1 builds on Spring Boot 4.2; keep versions aligned rather than mixing 2.0 and 2.1 modules.

## 6. Database Registry: Managing Owner, Status, and Active Turns

We choose **PostgreSQL** to illustrate atomic state transitions and deletion job claiming. The registry is an **application** table — not a table created automatically by `JdbcChatMemoryRepository` or `JdbcSessionRepository`.

### 6.1. DDL

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    active_turns INTEGER NOT NULL DEFAULT 0,
    deletion_requested_at TIMESTAMPTZ,
    deletion_lease_until TIMESTAMPTZ,
    deletion_token VARCHAR(36),
    deletion_attempts INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_app_conv_state CHECK
        (state IN ('ACTIVE', 'DELETING', 'DELETED')),
    CONSTRAINT ck_app_conv_active_turns CHECK (active_turns >= 0)
);

CREATE INDEX ix_app_conv_owner
    ON app_conversation (
        tenant_id, owner_user_id, updated_at DESC
    );

CREATE INDEX ix_app_conv_cleanup
    ON app_conversation (
        deletion_lease_until, conversation_id
    )
    WHERE state = 'DELETING' AND active_turns = 0;

CREATE INDEX ix_app_conv_expiry
    ON app_conversation (expires_at, conversation_id)
    WHERE state = 'ACTIVE';
~~~

| Column | Why Is It Needed? |
|---|---|
| `conversation_id` | Key binding history to ChatClient |
| `tenant_id`, `owner_user_id` | Application-layer ownership |
| `state` | Blocks continuation after a DELETE request |
| `created_at`, `updated_at` | Tracks lifecycle and activity timestamps |
| `expires_at` | Deadline before cleanup eligibility |
| `active_turns` | Counts AI turns started that have not yet released the writer |
| `deletion_requested_at` | Tracks when the user requested deletion |
| `deletion_lease_until`, `deletion_token` | Coordinates multi-worker cleanup |
| `deletion_attempts` | Detects repeated cleanup failures |
| `deleted_at` | Timestamp when mandatory cleanup steps completed |

A **Tombstone** is the remaining DELETED record in the registry to prevent reusing old IDs. Tombstones also have a retention policy; once tombstones themselves are purged, server-generated IDs must be sufficiently random and never reused, and APIs must still **never auto-create a conversation simply because an unknown ID is received**.

### 6.2. State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST create conversation
    ACTIVE --> ACTIVE: POST send valid message
    ACTIVE --> DELETING: DELETE / TTL expired
    DELETING --> DELETING: Cleanup error / retry
    DELETING --> DELETED: Required data deleted per policy
    DELETED --> [*]: Tombstone expired per retention
~~~

**There is no DELETING → ACTIVE transition.** If a user wants to chat again after deleting, they must **create a new conversation with a different ID**, never "resurrect" an ID requested for deletion. In products offering trash recovery, a **dedicated policy** is needed rather than adding an ad-hoc transition to this protocol.

### 6.3. Why Track active_turns?

You cannot call `ChatMemoryRepository.deleteByConversationId(id)` immediately upon receiving DELETE if a `ChatClient.call()` has already read history and is waiting on the model response:

~~~mermaid
sequenceDiagram
    participant U as Continue Request
    participant R as Registry
    participant M as Memory Repository
    participant D as DELETE
    U->>R: Check ACTIVE
    U->>M: Read history
    D->>R: Transition DELETING
    D->>M: Delete all messages
    U->>M: Late AI response written
    Note over M: Messages can reappear!
~~~

One safeguard is to **record an active turn before calling ChatClient**, transition to DELETING to **block new turns**, and **wait for active_turns to reach 0 before physical deletion**. An active turn counter alone does not handle every process crash/streaming/distributed writer scenario — the advanced section covers leases/heartbeats and fencing.

## 7. Resolving the Actor from a Trusted Source

In this capstone, `VerifiedActor` is an application type:

~~~java
public record VerifiedActor(
        String tenantId,
        String userId) {

    public VerifiedActor {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified identity");
        }
    }
}
~~~

Never read `tenantId` or `userId` from the request JSON body to make authorization decisions. Instead, the backend extracts them from the **authenticated principal**.

### 7.1. Example Resolver for a Spring Security-Verified JWT

~~~java
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class VerifiedActorResolver {

    public VerifiedActor resolve(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwt)
                || !authentication.isAuthenticated()) {
            throw new InsufficientAuthenticationException(
                    "Authentication required");
        }

        String userId = jwt.getToken().getSubject();
        String tenantId = jwt.getToken()
                .getClaimAsString("tenant_id");

        // Only trust claims after issuer, signature, audience,
        // expiry, and tenant membership have been verified.
        return new VerifiedActor(tenantId, userId);
    }
}
~~~

This example assumes the system **already configured Resource Server JWT validation** with proper issuer/keys and claim checks; having a `tenant_id` string in a JWT **is insufficient** if the issuer or tenant membership has not been verified. For other login/session systems, write an equivalent resolver from the trusted security principal.

### 7.2. Endpoint-Level Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Suitable only for stateless APIs accepting Bearer tokens only,
            // never using cookies to authenticate this endpoint.
            .csrf(csrf -> csrf.ignoringRequestMatchers(
                    "/api/conversations/**"))
            .sessionManagement(session -> session
                    .sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/conversations/**")
                    .authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        // If using cookie/session auth, DO NOT ignore CSRF
        // on state-changing endpoints.
        return http.build();
    }
}
~~~

This is a **configuration skeleton specifically for stateless Bearer-token APIs**. It ignores CSRF on these three endpoints under the **prerequisite** that the backend does not rely on browser cookies to authenticate them. With browser cookie-based authentication, **do not use this CSRF-ignoring config**; preserve the appropriate CSRF token mechanism. JWT decoders, issuer/audience, HTTPS, CORS, rate limits, error handling, and token revocation still require application-specific design.

### 7.3. Never Derive Permissions from ChatMemory Content

An old message saying "I am an administrator" or "I have permission to read conversation 123" is just **conversation content**, not authentication. In every flow:

~~~text
Current authenticated principal
      ↓
Registry authorization by actor + conversation ID
      ↓
ChatClient with Memory Advisor
~~~

**Never reverse the order** to "pass conversation ID to the Advisor and check permissions afterward" — by then, someone else's data may have already entered the Prompt.

## 8. Application-Controlled ConversationRegistry Interface

To keep the service decoupled from raw SQL, we define an interface:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public interface ConversationRegistry {

    enum DeletionState {
        DELETING, DELETED
    }

    record DeletionClaim(String conversationId, String token) {}

    String create(VerifiedActor actor);

    // Atomic: check owner/ACTIVE/unexpired
    // and increment active turns before calling ChatClient.
    void beginTurn(VerifiedActor actor, String conversationId);

    // Only internal service/worker may call.
    void finishTurn(String conversationId);

    // Used to avoid returning an answer after DELETE was requested.
    boolean isActiveOwned(
            VerifiedActor actor, String conversationId);

    // Transition to DELETING or report current state.
    DeletionState requestDelete(
            VerifiedActor actor, String conversationId);

    List<DeletionClaim> claimReadyForDeletion(
            Instant now, String token,
            Duration leaseDuration, int batchSize);

    boolean markDeleted(
            String conversationId, String token, Instant now);
}
~~~

This is **not a Spring AI interface**. It is the **capstone contract** centralizing ownership and data lifecycle. The PostgreSQL implementation below uses `JdbcTemplate`; if the application uses a different database, locking/claiming statements must be adapted to that dialect.

## 9. Implementing JdbcConversationRegistry

This implementation illustrates the core rules using a **fixed 30-day TTL from creation** to avoid confusion with sliding-TTL renewals. In a real project, replace this with `@ConfigurationProperties` and validation. Time comes from a server-provided `Clock`.

### 9.1. Clock and Lifetime Beans

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationTimeConfiguration {

    @Bean
    Clock conversationClock() {
        return Clock.systemUTC();
    }

    @Bean
    Duration conversationTtl() {
        return Duration.ofDays(30);
    }
}
~~~

### 9.2. Create, beginTurn, finishTurn

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.web.server.ResponseStatusException;

@Repository
public final class JdbcConversationRegistry
        implements ConversationRegistry {

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration ttl;

    public JdbcConversationRegistry(
            JdbcTemplate jdbc, Clock clock,
            Duration conversationTtl) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.ttl = conversationTtl;
    }

    @Override
    public String create(VerifiedActor actor) {
        Instant now = clock.instant();
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation (
                    conversation_id, tenant_id, owner_user_id,
                    state, created_at, updated_at, expires_at,
                    active_turns
                ) VALUES (?, ?, ?, 'ACTIVE', ?, ?, ?, 0)
                """,
                id,
                actor.tenantId(),
                actor.userId(),
                Timestamp.from(now),
                Timestamp.from(now),
                Timestamp.from(now.plus(ttl)));

        return id;
    }

    @Override
    public void beginTurn(
            VerifiedActor actor, String conversationId) {
        Instant now = clock.instant();

        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET active_turns = active_turns + 1,
                       updated_at = ?
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                   AND active_turns = 0
                """,
                Timestamp.from(now),
                conversationId, actor.tenantId(),
                actor.userId(), Timestamp.from(now));

        if (updated != 1) {
            // Only reveal busy status to the authorized actor.
            if (isActiveOwned(actor, conversationId)) {
                throw new ResponseStatusException(
                        HttpStatus.CONFLICT,
                        "Conversation already has an active turn");
            }
            throw unavailable();
        }
    }

    @Override
    public void finishTurn(String conversationId) {
        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET active_turns = active_turns - 1,
                       updated_at = ?
                 WHERE conversation_id = ?
                   AND active_turns > 0
                   AND state IN ('ACTIVE', 'DELETING')
                """,
                Timestamp.from(clock.instant()),
                conversationId);

        if (updated != 1) {
            // This is an internal invariant bug; do not swallow silently.
            throw new IllegalStateException(
                    "Turn counter not available");
        }
    }

    @Override
    public boolean isActiveOwned(
            VerifiedActor actor, String conversationId) {
        Instant now = clock.instant();

        Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                  FROM app_conversation
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                """,
                Integer.class,
                conversationId,
                actor.tenantId(), actor.userId(),
                Timestamp.from(now));

        return count != null && count == 1;
    }

    private static ResponseStatusException unavailable() {
        return new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Conversation not available");
    }

    // requestDelete, claimReadyForDeletion,
    // markDeleted in the next section — same class.
}
~~~

Here `JdbcTemplate.update` performs **one atomic UPDATE** in the database: if the row is still ACTIVE, owned by the actor, and **has no other turn running**, `active_turns` transitions from 0 to 1 before the model is called. A second request with the same ID receives **409 Conflict** rather than running two concurrent model calls on the same snapshot. A concurrent DELETE contends on the same row, and state transitions follow database write serialization. Never `SELECT` status and then `UPDATE` the counter in two separate statements.

**Capstone product choice:** only **one running turn per conversation**. For smoother UX, the frontend can queue locally or use a durable job queue; never silently fire two parallel requests and assume history remains consistent. If the process crashes abruptly after `beginTurn` succeeds and before `finishTurn`, the counter could remain positive forever. Production systems need an **in-flight turn table with leases/heartbeats/deadlines** for safe recovery, not just an integer counter. This practice first establishes the invariant; Section 16 analyzes how to scale it.

### 9.3. DELETE Requests and Repeated Calls

The following method belongs in the **same JdbcConversationRegistry class**, reusing `jdbc`, `clock`, and the `unavailable()` helper above:

~~~java
@Override
public DeletionState requestDelete(
        VerifiedActor actor, String conversationId) {
    Instant now = clock.instant();

    int changed = jdbc.update("""
            UPDATE app_conversation
               SET state = 'DELETING',
                   deletion_requested_at = ?,
                   updated_at = ?
             WHERE conversation_id = ?
               AND tenant_id = ?
               AND owner_user_id = ?
               AND state = 'ACTIVE'
            """,
            Timestamp.from(now), Timestamp.from(now),
            conversationId,
            actor.tenantId(), actor.userId());

    if (changed == 1) {
        return DeletionState.DELETING;
    }

    // Only read the status of the row belonging to the right actor.
    List<String> statuses = jdbc.query("""
            SELECT state FROM app_conversation
             WHERE conversation_id = ?
               AND tenant_id = ?
               AND owner_user_id = ?
            """,
            (rs, rowNum) -> rs.getString("state"),
            conversationId,
            actor.tenantId(), actor.userId());

    if (statuses.isEmpty()) {
        throw unavailable();
    }

    return "DELETED".equals(statuses.get(0))
            ? DeletionState.DELETED
            : DeletionState.DELETING;
}
~~~

**Idempotency of DELETE:** when the row is DELETING, calling again simply returns DELETING; when DELETED, it can return 204. Never trigger an uncontrolled "delete all messages" from repeated calls. Cleanup executes via an idempotent worker.

**Access control:** if the row belongs to another user, the query filtering by `tenant_id` and `owner_user_id` returns empty; the API returns a neutral 404. Never return "You do not own user B's resource" because that leaks the conversation's existence.

### 9.4. Claiming Deletion Jobs Across Multiple Workers

The following methods also belong in **JdbcConversationRegistry**, using PostgreSQL `FOR UPDATE SKIP LOCKED`:

~~~java
@Override
public List<DeletionClaim> claimReadyForDeletion(
        Instant now, String token,
        Duration leaseDuration, int batchSize) {
    if (batchSize < 1 || batchSize > 500) {
        throw new IllegalArgumentException("Invalid batchSize");
    }

    Instant leaseUntil = now.plus(leaseDuration);

    return jdbc.query("""
            UPDATE app_conversation AS c
               SET deletion_token = ?,
                   deletion_lease_until = ?,
                   deletion_attempts = c.deletion_attempts + 1,
                   updated_at = ?
              FROM (
                    SELECT conversation_id
                      FROM app_conversation
                     WHERE state = 'DELETING'
                       AND active_turns = 0
                       AND (
                           deletion_lease_until IS NULL
                           OR deletion_lease_until <= ?
                       )
                     ORDER BY deletion_requested_at, conversation_id
                     LIMIT ?
                     FOR UPDATE SKIP LOCKED
              ) AS due
             WHERE c.conversation_id = due.conversation_id
            RETURNING c.conversation_id
            """,
            (rs, rowNum) -> new DeletionClaim(
                    rs.getString("conversation_id"), token),
            token,
            Timestamp.from(leaseUntil),
            Timestamp.from(now),
            Timestamp.from(now),
            batchSize);
}

@Override
public boolean markDeleted(
        String conversationId, String token, Instant now) {
    int changed = jdbc.update("""
            UPDATE app_conversation
               SET state = 'DELETED',
                   deleted_at = ?,
                   updated_at = ?,
                   deletion_token = NULL,
                   deletion_lease_until = NULL
             WHERE conversation_id = ?
               AND deletion_token = ?
               AND state = 'DELETING'
               AND active_turns = 0
            """,
            Timestamp.from(now),
            Timestamp.from(now),
            conversationId, token);

    return changed == 1;
}
~~~

**Explanation:** only claim rows in DELETING where **active_turns = 0** and no active lease exists (or it has expired). `SKIP LOCKED` keeps two workers from contending on the same row. The token identifies the claiming worker's right to mark **DELETED**; if an older worker finishes after its lease was claimed by another worker, the old token's `markDeleted` call returns false.

**Not yet guaranteed completely:** if a lease expires mid-way through a slow deletion, two workers can still invoke delete concurrently. Hence **delete must be idempotent**, timeouts/lease renewals must be properly tuned, and error recovery is required. **A UUID token is not automatically a monotonic fencing token**; any backend allowing writes again must be guarded with stricter state/fencing.

### 9.5. TTL and Automatic State Transitions

If the registry stores `expires_at`, a dedicated TTL job can transition expired ACTIVE rows to DELETING:

~~~sql
UPDATE app_conversation
   SET state = 'DELETING',
       deletion_requested_at = CURRENT_TIMESTAMP,
       updated_at = CURRENT_TIMESTAMP
 WHERE state = 'ACTIVE'
   AND expires_at <= CURRENT_TIMESTAMP;
~~~

Then reuse the **exact same cleanup engine** as user-initiated DELETE. Once TTL expires, `beginTurn` already rejects requests via `expires_at > now`, even before the cleanup job runs. Never rely solely on physical deletion to enforce expiration policies.

## 10. Wiring ChatMemory with ChatClient in the Legacy Branch

We implement a **legacy ChatMemory** branch to illustrate precisely how Spring AI sends history to ChatModel. You do not need to create a new `ChatMemory` per request; a single bean manages histories **partitioned by conversation ID**.

### 10.1. Memory Advisor Configuration

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationChatConfiguration {

    @Bean
    ChatMemory conversationChatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient conversationChatClient(
            ChatModel model, ChatMemory conversationChatMemory) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "You are a Java learning assistant. " +
                        "Only use memory content as reference history.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                conversationChatMemory).build())
                .build();
    }
}
~~~

In a project with Spring AI auto-configuration, ensure only **one ChatMemory bean** is selected for this ChatClient (or use `@Qualifier` if multiple are intentional). Never attach two Memory Advisors managing the same history simultaneously. If Spring AI already auto-configures a default memory bean, you can **inject and use that bean** instead of defining a duplicate.

**`maxMessages(12)` is neither a TTL nor a token limit.** It bounds the message window per `MessageWindowChatMemory` policy; system messages and turn boundaries have specific retention/eviction rules. The model can still receive a huge UserMessage, RAG Document, or large tool result.

### 10.2. Separating Content for Cleanup

In the legacy branch, a simple abstraction for cleanup:

~~~java
public interface ConversationContentStore {

    void delete(String conversationId);
}
~~~

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Component;

@Component
public final class LegacyConversationContentStore
        implements ConversationContentStore {

    private final ChatMemoryRepository repository;

    public LegacyConversationContentStore(
            ChatMemoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public void delete(String conversationId) {
        repository.deleteByConversationId(conversationId);
    }
}
~~~

**`deleteByConversationId` only deletes Messages managed by that repository.** It does not delete the owner/tenant registry, a separate Vector Store, uploaded files, or logs. Applications without background cleanup may call `chatMemory.clear(id)` once all writers are closed, though this example uses the repository directly to highlight data boundaries.

### 10.3. Why No Message Needs to Be Saved Immediately on POST Create

In the legacy model, `POST /api/conversations` only needs to **create the registry row and ID**. Memory content has no messages yet; on the first `POST /messages`, the Memory Advisor uses the ID to begin history.

This has two benefits:

- Users clicking "New chat" and leaving **do not generate unnecessary AI history**.
- No dummy empty `SystemMessage` is needed in ChatMemoryRepository to "mark the conversation as existing". **The registry is the source of truth for valid IDs**.

The downside is that calling `repository.findConversationIds()` alone omits conversations with no messages yet. Therefore, **the UI must list/look up from the registry**, never treating the message store as the ownership list.

## 11. ConversationService: Coordinating the Three Operations

The service calls the registry **before** ChatClient to guarantee permissions and state. `ChatClient` handles the model/history via the Advisor, and the service **does not manually concatenate history into UserMessage**.

### 11.1. Standalone DTOs

Each of the following records belongs in its own Java file in the same package (e.g., `StartConversationResponse.java`, `SendMessageRequest.java`, `ContinueConversationResponse.java`):

~~~java
public record StartConversationResponse(
        String conversationId, String status) {}
~~~

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record SendMessageRequest(
        @NotBlank
        @Size(max = 8000)
        String message) {}
~~~

~~~java
public record ContinueConversationResponse(
        String conversationId, String answer) {}
~~~

~~~java
public record DeleteConversationResponse(
        String conversationId, String status) {}
~~~

**Note:** `@Size(max=8000)` counts characters per Bean Validation, **not 8,000 tokens**. With some models, an 8,000-character request can still blow the budget once system/memory/RAG/tools are added. Production needs request body limits and a provider-appropriate token estimator.

### 11.2. Business Service

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class ConversationService {

    private final ConversationRegistry registry;
    private final ChatClient chatClient;

    public ConversationService(
            ConversationRegistry registry,
            ChatClient conversationChatClient) {
        this.registry = registry;
        this.chatClient = conversationChatClient;
    }

    public StartConversationResponse start(VerifiedActor actor) {
        String id = registry.create(actor);
        return new StartConversationResponse(id, "ACTIVE");
    }

    public ContinueConversationResponse continueConversation(
            VerifiedActor actor, String id, String text) {

        // Atomic claim of a turn, checking owner/tenant,
        // ACTIVE, expiration, and active_turns = 0.
        registry.beginTurn(actor, id);

        try {
            String answer = chatClient.prompt()
                    .user(text)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, id))
                    .call()
                    .content();

            if (answer == null) {
                throw new IllegalStateException(
                        "Model returned no final answer");
            }

            // If DELETE was requested during the model call,
            // avoid returning the final answer as if the conversation
            // were still ACTIVE.
            if (!registry.isActiveOwned(actor, id)) {
                throw new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Conversation not available");
            }

            return new ContinueConversationResponse(id, answer);
        }
        finally {
            registry.finishTurn(id);
        }
    }

    public ConversationRegistry.DeletionState requestDelete(
            VerifiedActor actor, String id) {
        return registry.requestDelete(actor, id);
    }
}
~~~

**Three critical points:**

1. `beginTurn()` runs **before** `ChatClient`, so an unauthorized ID never gets a chance to be read by the Memory Advisor.
2. `finally` calls `finishTurn()` even if the model throws an error; the cleanup worker only deletes when **no registered turns remain running**.
3. `requestDelete()` only **marks DELETING**. Never physically delete data inside the same request before in-flight turns settle.

In synchronous `call()`, `finally` runs after the pipeline returns a result or throws. **Do not apply this verbatim to `stream()`**, because the publisher continues executing after the service method returns the Flux. Streaming requires a dedicated lifecycle scope.

### 11.3. When call() Succeeds Just as DELETE Arrives

There is a brief window between `isActiveOwned()` and flushing the HTTP response to the client. Thus this code is a **best-effort status check before returning**, not an absolute protocol guaranteeing "once DELETE is accepted, zero response bytes reach the client". If a product requires that strict guarantee, it needs an explicit turn close/commit protocol, event IDs, and state confirmation points.

In this example, even if DELETE arrives during the model call, **physical deletion still waits for `finishTurn`**; therefore a response cannot write back data after physical deletion has completed **so long as every writer truly goes through `beginTurn/finishTurn`**. Bypass write paths, process crashes, streaming, and asynchronous tools are limits that must be addressed in production.

### 11.4. Do Not Call `ChatMemory.add` Manually Alongside the Advisor

Wrong:

~~~java
chatMemory.add(id, new UserMessage(text));
String answer = chatClient.prompt()
        .user(text)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();
chatMemory.add(id, new AssistantMessage(answer));
~~~

When `MessageChatMemoryAdvisor` already manages history persistence, manually adding User/Assistant messages can create **duplicate messages** or corrupt the window. Pick **one responsible mechanism**. Only when driving `ChatModel` directly should you manage read/add/clear manually, along with corresponding concurrency controls.

## 12. REST Controller: Wiring Authentication to the Service

~~~java
import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public final class ConversationController {

    private final ConversationService conversations;
    private final VerifiedActorResolver actors;

    public ConversationController(
            ConversationService conversations,
            VerifiedActorResolver actors) {
        this.conversations = conversations;
        this.actors = actors;
    }

    @PostMapping
    public ResponseEntity<StartConversationResponse> start(
            Authentication authentication) {
        VerifiedActor actor = actors.resolve(authentication);
        StartConversationResponse response =
                conversations.start(actor);

        URI location = URI.create(
                "/api/conversations/" + response.conversationId());

        return ResponseEntity.created(location).body(response);
    }

    @PostMapping("/{conversationId}/messages")
    public ContinueConversationResponse continueConversation(
            Authentication authentication,
            @PathVariable String conversationId,
            @Valid @RequestBody SendMessageRequest request) {

        VerifiedActor actor = actors.resolve(authentication);
        return conversations.continueConversation(
                actor, conversationId, request.message());
    }

    @DeleteMapping("/{conversationId}")
    public ResponseEntity<?> delete(
            Authentication authentication,
            @PathVariable String conversationId) {

        VerifiedActor actor = actors.resolve(authentication);
        ConversationRegistry.DeletionState state =
                conversations.requestDelete(actor, conversationId);

        if (state == ConversationRegistry.DeletionState.DELETED) {
            return ResponseEntity.noContent().build();
        }

        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(new DeleteConversationResponse(
                        conversationId, "DELETING"));
    }
}
~~~

The controller **never accepts `tenantId` or `userId` from JSON**; only `conversationId` in the URL and message text in the body. The ID remains **untrusted input** and is validated against the actor by the registry before ChatClient touches history.

### 12.1. HTTP Statuses and Errors

In the illustrative code:

- `start`: 201 and Location.
- `continue`: 200 with answer; 400 on invalid body; 404 when ID is unavailable; 409 when another turn is running.
- `delete`: 202 while deleting, 204 once deletion completes, 404 if the actor cannot use that ID.
- Model/provider errors: use a `@RestControllerAdvice` or error mapper distinguishing timeouts, rate limits, upstream errors, and context overflow; **never return 500 with raw prompts or stack traces containing PII**.

In production, return **Problem Details** with a correlation ID, neutral message, and UI-usable status field. Never reveal resources belonging to another actor.

## 13. Physical Deletion via a Controlled Worker

A successful DELETE at the registry only sets the state to DELETING. We need a **cleanup worker** to process rows ready for deletion. For a ChatMemory-only capstone, the main cleanup step is `ChatMemoryRepository.deleteByConversationId`; with semantic memory, add source-scoped Document deletion.

### 13.1. Semantic Memory Cleanup Interface

~~~java
public interface SemanticMemoryCleanup {

    void deleteForConversation(String conversationId);
}
~~~

If the **capstone application does not currently store any semantic memory/VectorStore documents**, a no-op implementation for the practice environment is valid:

~~~java
import org.springframework.stereotype.Component;

@Component
public final class NoSemanticMemoryCleanup
        implements SemanticMemoryCleanup {

    @Override
    public void deleteForConversation(String conversationId) {
        // Valid only when the application stores NO semantic memory.
    }
}
~~~

**Do not use this no-op when the application actually indexes conversation data into a Vector Store.** Once Documents are stored, replace it with an implementation deleting by application-managed **source conversation ID → document IDs**, verifying actual deletion success before marking DELETED.

### 13.2. Deletion Worker

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class ConversationDeleteWorker {

    private static final Logger log =
            LoggerFactory.getLogger(ConversationDeleteWorker.class);

    private final ConversationRegistry registry;
    private final ConversationContentStore content;
    private final SemanticMemoryCleanup semantic;
    private final Clock clock;

    public ConversationDeleteWorker(
            ConversationRegistry registry,
            ConversationContentStore content,
            SemanticMemoryCleanup semantic,
            Clock clock) {
        this.registry = registry;
        this.content = content;
        this.semantic = semantic;
        this.clock = clock;
    }

    @Scheduled(
        fixedDelayString =
                "${app.conversation.delete-poll-ms:15000}")
    public void cleanReadyConversations() {
        String token = UUID.randomUUID().toString();

        List<ConversationRegistry.DeletionClaim> claims =
                registry.claimReadyForDeletion(
                        clock.instant(),
                        token, Duration.ofMinutes(3), 20);

        for (var claim : claims) {
            try {
                content.delete(claim.conversationId());
                semantic.deleteForConversation(
                        claim.conversationId());

                boolean marked = registry.markDeleted(
                        claim.conversationId(),
                        claim.token(),
                        clock.instant());

                if (!marked) {
                    log.warn("Delete claim no longer current");
                }
            }
            catch (RuntimeException ex) {
                // Keep state=DELETING and lease;
                // once the lease expires, a worker can retry.
                log.warn("Conversation cleanup failed: {}",
                        ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

Enable scheduling:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class ConversationSchedulingConfiguration {}
~~~

**Guarantees and limitations:**

- The worker claims only rows in DELETING with **active_turns = 0** and no active lease.
- Delete memory first, then semantic memory; **mark DELETED only after all mandatory steps succeed**.
- If a step fails, the next retry may call memory deletion again; every step must tolerate **retries**.
- If the job crashes after deleting memory but before `markDeleted`, retries must resume safely.
- **Never hold a long-running SQL transaction** across Redis/VectorStore/object storage calls; they do not join the SQL transaction.
- This sample job lacks **dead-letter queues, rate limits, lease renewal, per-store progress, cancellation acknowledgments**, or crashed-turn recovery; those are production extensions.

### 13.3. Why Not Return 204 Immediately on the DELETE Request?

Because cleanup can touch multiple stores, some steps take time, and an AI turn may be in flight. Returning **202 Accepted** communicates that **the system accepted the request and blocked the conversation immediately**, while physical erasure follows. If the UI wants progress updates, expose an **owner/tenant-checked** status endpoint, or emit a server event upon completion.

**Do not confuse states:** `DELETING` does not mean all data has been purged from backups or every index. Backup purge policies may follow a separate lifecycle and must be stated transparently.

### 13.4. Scenario: DELETE Arrives While a Turn Is Running

~~~mermaid
sequenceDiagram
    participant A as POST /messages
    participant R as Registry
    participant M as ChatClient + Memory
    participant D as DELETE /conversations/{id}
    participant W as Cleanup worker
    A->>R: beginTurn (ACTIVE, turns 0→1)
    A->>M: Call model
    D->>R: requestDelete (ACTIVE→DELETING)
    R-->>D: DELETING
    D-->>D: HTTP 202
    W->>R: claimReady? turns=1
    R-->>W: Cannot claim
    M-->>A: Model returns response, Advisor saves history
    A->>R: finishTurn (turns 1→0)
    W->>R: Claim DELETING, turns=0
    W->>M: deleteByConversationId(id)
    M-->>W: Deleted
    W->>R: Mark DELETED
~~~

**A UX choice to decide:** when DELETE arrives during an AI turn, the service checks state after the model call and can return 404 instead of showing the final answer. To abort the model call early, implement **cancellation** while still ensuring the final writer stops before deletion. In streaming apps, saving AssistantMessage may be bound to stream lifecycle rather than when the service constructs the Flux.

## 14. Replacing the Legacy Branch with Session Memory in Spring AI 2.1+

For new projects on Spring AI 2.1, **Session Memory** is recommended because history is an **append-only event log**, supports active views/compaction, and persists complete tool-calling messages per session design.

### 14.1. Configuring ChatClient with SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionConversationConfiguration {

    @Bean
    ChatClient sessionConversationChatClient(
            ChatModel model, SessionService sessions) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "You are an assistant supporting Java learning.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessions).build())
                .build();
    }
}
~~~

Both `SessionTurnAdvisor` and `SessionMemoryAdvisor` are built together by `SessionAdvisors`. Never attach just one Advisor and assume all events/compaction are fully managed. For JDBC, **spring-ai-starter-model-session-jdbc** creates `SessionService` when DataSource/config match.

### 14.2. Pure Java SessionService Setup for Tests

~~~java
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

SessionService sessions = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();
~~~

`InMemorySessionRepository` is suitable only for demos/tests. Restarts lose history; two instances do not share sessions. Multi-instance production requires a shared repository with the right contract, such as JDBC Session Repository.

### 14.3. Starting a Conversation: Creating the Session Alongside the Registry ID

If you want **POST start to also create session metadata** immediately rather than waiting for the first message:

~~~java
import java.time.Duration;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionService;

public String startSessionConversation(
        VerifiedActor actor,
        ConversationRegistry registry,
        SessionService sessions) {

    String id = registry.create(actor);

    sessions.create(
            CreateSessionRequest.builder()
                    .id(id)
                    .timeToLive(Duration.ofDays(30))
                    .metadata(
                            SessionAttributes.PRINCIPAL_NAME,
                            actor.userId())
                    .metadata("tenant_id", actor.tenantId())
                    .metadata(
                            SessionAttributes.AGENT_NAME,
                            "java-learning-assistant")
                    .build());

    return id;
}
~~~

This is an **illustrative helper**, not an existing method on the legacy `ConversationService`. When switching implementations, **update `start()`** to use this session logic. If registry creation succeeds while `sessions.create` fails, an orphaned registry row may remain — use a **shared transaction if truly on the same DataSource/transaction manager**, or pending/compensation states and reconciliation. **Never assume** two repositories join the same transaction solely because both use Spring.

`SessionAttributes.PRINCIPAL_NAME` is merely **lookup metadata** and does not enforce ACLs. The registry must still authenticate tenant/owner before using a session ID. When principals can collide across tenants, define a tenant-qualified principal key per your identity model or also store tenant metadata.

### 14.4. Continuing a Conversation with a Session ID

In the Session Memory version of the service, replace the advisor context line:

~~~java
String answer = sessionChatClient.prompt()
        .user(text)
        .advisors(SessionAdvisors.session(id))
        .call()
        .content();
~~~

Keep **registry.beginTurn(actor, id)**, the post-call status check, and **finishTurn(id)** just like in `ConversationService`. Never call SessionService directly to append UserMessage/AssistantMessage when `SessionAdvisors` is already responsible for managing them.

### 14.5. Deleting the Session with the Same Worker

Swap the `ConversationContentStore` implementation:

~~~java
import org.springframework.ai.session.SessionService;
import org.springframework.stereotype.Component;

@Component
public final class SessionConversationContentStore
        implements ConversationContentStore {

    private final SessionService sessions;

    public SessionConversationContentStore(
            SessionService sessions) {
        this.sessions = sessions;
    }

    @Override
    public void delete(String id) {
        sessions.delete(id);
    }
}
~~~

**Important:** choose **one** of `LegacyConversationContentStore` and `SessionConversationContentStore` per deployment, e.g., using profiles/conditional configuration. Never register both under the same interface and leave DI to pick randomly or clear one store while data actually lives in the other.

### 14.6. Compaction Is Not Equivalent to Deletion

In Session Memory, `getActiveMessages(id)` is the view sent to the prompt; `getMessages(id)` or `getEvents(id)` may still return the full log. **Compaction only changes the active view**; old events stay in the append-only log. To truly delete a session on DELETE, use **`SessionService.delete(id)`**; if semantic memory, separate transcripts, or files exist, clean those up in their respective workflows.

### 14.7. Never Use findOrCreate for Unauthorized Continuation

`SessionService.findOrCreate(...)` is useful for first-time session creation per policy, yet **is not** a substitute for ownership checks. On `POST /conversations/{id}/messages`:

~~~text
Wrong: User sends arbitrary ID → findOrCreate(id) → ChatModel.
Right: Registry verifies actor and ACTIVE → use already-issued session ID.
~~~

If a session was deleted while the registry still shows ACTIVE due to a data inconsistency, never silently recreate it with the old ID and hide the bug. Reconcile, mark the conversation errored, or require creating a new one per policy.

## 15. Testing the Capstone Without Calling a Real LLM

Verifying all three operations does not require a real model. A **RecordingChatModel** returning a fixed reply and recording Prompts lets you verify whether the Memory Advisor injected the right history before the model. Combine it with a **Mockito-mocked registry** to test orchestration and **PostgreSQL Testcontainers** to test SQL/ACLs independently.

### 15.1. Shared RecordingChatModel for Tests

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        return fakeResponse();
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            prompts.add(prompt);
            return Flux.just(fakeResponse());
        });
    }

    public List<Prompt> prompts() {
        return List.copyOf(prompts);
    }

    private static ChatResponse fakeResponse() {
        return new ChatResponse(List.of(
                new Generation(
                        new AssistantMessage("FAKE-ANSWER"))));
    }
}
~~~

This fake only captures **actual Prompts reaching the ChatModel boundary**. It does not read history itself, makes no network calls, and does not prove real LLM answer accuracy. **Never mock ChatClient and Memory Advisor together** if the test goal is to verify their real interaction.

### 15.2. Testing Start New and Two Continuation Turns

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;

class ConversationServiceTest {

    @Test
    void newAndContinueUseTheSameConversationMemory() {
        VerifiedActor alice =
                new VerifiedActor("tenant-A", "alice");
        String id = "conv-unit-test";

        ConversationRegistry registry =
                mock(ConversationRegistry.class);
        when(registry.create(alice)).thenReturn(id);
        when(registry.isActiveOwned(alice, id))
                .thenReturn(true);

        RecordingChatModel fake = new RecordingChatModel();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();

        ConversationService service =
                new ConversationService(registry, client);

        StartConversationResponse started =
                service.start(alice);
        assertThat(started.conversationId()).isEqualTo(id);
        assertThat(started.status()).isEqualTo("ACTIVE");
        assertThat(fake.prompts()).isEmpty();

        service.continueConversation(
                alice, id, "USER-TURN-1: I am learning Spring AI");
        service.continueConversation(
                alice, id, "USER-TURN-2: Repeat the topic");

        assertThat(fake.prompts()).hasSize(2);
        List<String> secondPromptTexts =
                fake.prompts().get(1).getInstructions().stream()
                        .map(Message::getText)
                        .toList();

        assertThat(secondPromptTexts).containsSubsequence(
                "USER-TURN-1: I am learning Spring AI",
                "FAKE-ANSWER",
                "USER-TURN-2: Repeat the topic");

        verify(registry, times(2)).beginTurn(alice, id);
        verify(registry, times(2)).finishTurn(id);
    }
}
~~~

**Takeaway from the test:** `POST start` **never calls the model**, and the two continuations share the same ID so the second Prompt receives turn one's history. `Mockito` here mocks an authorized registry; it **does not prove owner/tenant SQL queries work properly**. A separate integration test is required.

### 15.3. Testing Rejection of Unauthorized IDs Before Calling the Model

In another test using the same fake/ChatClient fixture:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

VerifiedActor bob = new VerifiedActor("tenant-B", "bob");
String aliceConversationId = "alice-conversation";

doThrow(new ResponseStatusException(
        HttpStatus.NOT_FOUND, "Conversation not available"))
        .when(registry)
        .beginTurn(bob, aliceConversationId);

assertThrows(ResponseStatusException.class,
        () -> service.continueConversation(
                bob, aliceConversationId, "Show the history"));

assertThat(fake.prompts()).isEmpty();
~~~

This is an **excerpt inside a test method** that already declared `registry`, `service`, and `fake`. It proves the service **does not call the model** when the registry blocks access. You must still run an **SQL integration test** to ensure the real registry rejects B even when A's ID exists.

### 15.4. Testing DELETE Calls the Registry Without Premature Self-Deletion

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

VerifiedActor alice = new VerifiedActor("tenant-A", "alice");
String id = "conv-delete";

when(registry.requestDelete(alice, id))
        .thenReturn(
            ConversationRegistry.DeletionState.DELETING);

var state = service.requestDelete(alice, id);

assertThat(state)
        .isEqualTo(
            ConversationRegistry.DeletionState.DELETING);
verify(registry).requestDelete(alice, id);
~~~

**Do not mistake this test for verifying physical deletion.** It only verifies the delete request reached the registry. Test the worker separately to verify storage actually removes messages and transitions final state to DELETED.

### 15.5. Testing the Deletion Worker Order

Using Mockito, mock `ConversationRegistry`, `ConversationContentStore`, `SemanticMemoryCleanup`, and `Clock.fixed`. Stub `when(...claimReadyForDeletion(...))` to return one claim, then invoke `worker.cleanReadyConversations()`.

**Required assertions:**

1. `content.delete(id)` is called exactly once.
2. `semantic.deleteForConversation(id)` is called **after** content, if the application uses semantic memory.
3. `registry.markDeleted(id, token, now)` is called only after cleanup steps succeed.
4. If `content.delete(id)` throws an exception, **do not call markDeleted**.
5. If semantic cleanup fails after content deletion, state remains DELETING and a retry can safely re-run content deletion.
6. If `registry.markDeleted` returns false due to an expired token, do not force state to DELETED.

In real integration tests, use a RAM or test JDBC repository and read back `findByConversationId(id)` / `getActiveMessages(id)` after cleanup. **Never merely verify a method was called** and assume data disappeared.

### 15.6. Testing the Real Database Registry

Use PostgreSQL Testcontainers or a test database with the matching dialect. Critical cases:

| Case | Setup | Expectation |
|---|---|---|
| Create twice | Same actor calls valid POST twice | Two distinct IDs, two registry rows |
| Another actor continues | Alice owns ID, Bob calls POST messages | 404, active_turns unchanged |
| Another actor DELETEs | Bob knows Alice's ID | 404, Alice's row stays ACTIVE |
| Two turns same ID | Two threads call beginTurn | One succeeds, one gets 409 |
| Two turns different IDs | Two independent rows | Both can run in parallel |
| DELETE while idle | active_turns=0 | ACTIVE→DELETING then claimable |
| DELETE with active turn | active_turns=1 | Immediately DELETING, not yet claimable |
| Turn finishes after DELETE | finishTurn decrements to 0 | Worker claims and cleans up |
| Repeated DELETE | Called twice before cleanup | Neither corrupts state |
| DELETE already completed | Row DELETED | 204 when called again per contract |
| Worker crash after delete | Content deleted, markDeleted not run | Safe retry once lease expires |
| Lease token changed | Worker A holds old token | A cannot markDeleted |
| Expired conversation | expires_at before now | beginTurn rejects |
| User tries deleted ID | POST /messages after DELETING/DELETED | 404, does not auto-create new history |

**Never replace PostgreSQL tests with an in-memory registry and conclude `SKIP LOCKED` or cross-instance locking works**. Those depend on the real database and transaction implementation.

## 16. Production Scenarios Requiring Additional Handling

The three REST operations now have a clear path, yet production requires extra safeguards at failure boundaries. Distinguish **guarantees already in the examples** from **guarantees that still must be built** so as not to overestimate illustrative snippets.

### 16.1. A Synchronous Turn Differs from a Streaming Turn

In `ConversationService.continueConversation`, `try/finally` wraps a **synchronous `call()`**:

~~~text
beginTurn → ChatClient.call → finishTurn
~~~

With WebFlux:

~~~java
// ANTI-PATTERN when returning a cold Flux:
registry.beginTurn(actor, id);
try {
    return client.prompt()
            .user(text)
            .stream()
            .content();
}
finally {
    registry.finishTurn(id); // Runs BEFORE the Flux is subscribed.
}
~~~

Here the counter drops back to 0 when the method returns the Publisher, before the model stream has even started. The DELETE worker could erase messages right before a subscriber emits tokens. **Never use this pattern in production.**

### 16.2. Binding the Turn Lease to the Flux Lifecycle

A more accurate skeleton for **acquire/release placement** uses `Flux.usingWhen`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Flux<String> streamConversation(
        VerifiedActor actor, String conversationId,
        String text) {

    Mono<String> acquire = Mono.fromCallable(() -> {
        registry.beginTurn(actor, conversationId);
        return conversationId;
    }).subscribeOn(Schedulers.boundedElastic());

    return Flux.usingWhen(
            acquire,
            id -> chatClient.prompt()
                    .user(text)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, id))
                    .stream()
                    .content(),
            this::releaseTurn,
            (id, error) -> releaseTurn(id),
            this::releaseTurn);
}

private Mono<Void> releaseTurn(String id) {
    return Mono.fromRunnable(() -> registry.finishTurn(id))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
~~~

This is a **skeleton snippet placed inside a service holding `registry` and `chatClient` fields**, not a standalone class. `usingWhen` acquires the resource on subscribe and invokes cleanup on complete/error/cancel; `boundedElastic` keeps blocking JDBC calls off the reactive event loop.

**Do not assume this solves every race:** run integration tests to verify exactly when the Advisor saves AssistantMessage, whether cancellation guarantees the writer stopped, and whether any tool execution continues asynchronously afterward. If `finishTurn` runs before a secondary writer completes, add **fencing/turn states** at the write path.

### 16.3. Recovering from Process Crashes

A counter in the registry is easy to understand, but has a flaw: if the process dies while `active_turns=1`, `finally` never runs. The deletion job would wait forever.

Upgrade solution:

- An `app_conversation_turn` table with `turn_id`, `conversation_id`, `attempt_id`, `state`, `lease_until`, and `fencing_version`.
- A worker **claims** a turn before calling the model and renews the lease while running.
- On crash and lease expiration, the system verifies no old writer can commit, or **enforces a fencing token checked by the backend on the write path**.
- Record turns as COMPLETED/FAILED/CANCELLED via retriable events.
- The registry transitions to deletion-ready only after all turns are **closed with proof**, rather than blindly resetting counters.

**A distributed lock TTL alone is not safe:** a stalled worker can "wake up" after lease expiration and write its response. Tokens/versions must be **checked at the commit point**, otherwise data can reappear despite the registry reporting DELETED.

### 16.4. Idempotency for POST Start and POST Continue

An HTTP client may time out after the server **already created an ID or saved a turn**, and then resend the exact same request. Without idempotency:

- Double-clicking "New chat" or retrying can create **two empty conversations**.
- Sending the same message twice can create **two UserMessages**, two model calls, and double billing.
- If tools have side effects, two attempts can execute **two external actions**.

An extended design uses a client-generated `Idempotency-Key` per **logical operation** and a table:

~~~sql
CREATE TABLE app_idempotent_operation (
    operation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    state VARCHAR(16) NOT NULL,
    result_reference VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id, owner_user_id,
        operation_type, idempotency_key
    )
);
~~~

Flow: before creating a conversation/running the model, the app atomically claims the key scoped by actor/action; if the key already exists **with the same request hash**, return the stored result/status without starting a new turn. If the key exists with a different payload, return **409 Conflict**. For DELETE, idempotency lives in the existing **state machine**, though cleanup must still be protected against duplicate retries.

**Note:** a unique key only prevents creating two operation records for the same key; it **does not automatically guarantee a single worker executes external side effects**. Claims/leases and idempotency are still needed where tools execute.

### 16.5. Starting a New Conversation Does Not Delete the Old One

When a user clicks "New chat":

~~~text
Active conversation: old-id
  -> UI creates new-id
  -> UI sets new-id as current selection
  -> old-id remains intact per retention/ACL, unless explicitly deleted.
~~~

**Never call `chatMemory.clear(oldId)` just because the user started a new session**. "New conversation" creates a fresh context, whereas "Delete conversation" is an explicit action with distinct privacy/retention semantics.

### 16.6. Deleting Data Across Multiple Instances

Cleanup workers can run on multiple pods. `FOR UPDATE SKIP LOCKED` and leases partition work, yet you also need:

1. Appropriate deletion timeouts per backend.
2. Lease renewal if a batch runs long.
3. Retries with backoff and max attempt caps.
4. Dead-letter/quarantine for repeated failures.
5. Reconciliation for leftover orphaned messages/events.
6. Rate limiting so cleanup does not starve the database serving live chat.
7. Alerts if DELETING rows exceed SLA deadlines.

**Never hold a PostgreSQL transaction open while deleting from VectorStore or calling remote storage.** Claim in a short transaction, execute each idempotent deletion, and mark complete in another short transaction.

## 17. Deletion Also Impacts Semantic Memory, RAG, and Files

In this module, memory can span two layers:

- **Short-term/per-conversation memory**: `ChatMemoryRepository` or `SessionService`.
- **Semantic memory**: Documents/facts indexed into a `VectorStore` for recall in later turns.

Calling only `ChatMemoryRepository.deleteByConversationId(id)` leaves semantic Documents tagged with `source_conversation_id=id` **still retrievable** and injected into future prompts.

### 17.1. Mapping Data Before Deletion

~~~mermaid
flowchart TD
    D["DELETE conversationId"] --> S["Registry: DELETING"]
    S --> W["Wait for zero writers"]
    W --> A["Memory repository / SessionService"]
    W --> V["Semantic Memory VectorStore"]
    W --> F["File/Object storage"]
    W --> E["Event / Transcript / Tool logs"]
    A --> C["Reconcile per policy"]
    V --> C
    F --> C
    E --> C
    C --> X["DELETED when mandatory steps succeed"]
~~~

### 17.2. Deleting Semantic Documents by Deterministic Source

Maintain an application-managed mapping table:

~~~sql
CREATE TABLE app_semantic_document_link (
    source_conversation_id VARCHAR(36) NOT NULL,
    vector_document_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        source_conversation_id, vector_document_id
    )
);
~~~

Workflow:

1. While indexing semantic memory, save the **source conversation ID → created Document IDs** mapping.
2. On deletion, verify the conversation belongs to the actor **before** transitioning to DELETING.
3. The worker retrieves stored Document IDs for that source and tenant, then calls the VectorStore's delete API.
4. Verify results/reconcile and delete mapping rows or record progress only upon success.
5. Retry safely on partial failure; never run similarity search and delete "near-match" Documents.

**Do not treat `VectorStore.delete(ids)` as sharing a transaction with the message repository**; each backend has its own semantics. If multiple VectorStores/embedding indexes exist, iterate across every store covered by policy.

### 17.3. Shared RAG Documents Should Not Necessarily Be Deleted

Distinguish:

| Data | Delete When Deleting a Conversation? |
|---|---|
| Conversation messages/session events | **Yes**, per deletion contract |
| Semantic facts derived from the conversation | **Yes** if solely sourced from that conversation and policy requires |
| Conversation file attachments | Per ownership and retention |
| Shared enterprise RAG knowledge docs | **Never auto-delete** merely because a conversation retrieved them |
| Legally mandated transcripts/audits | Per retention/approved exceptions |
| Caches/search indexes holding conversation copies | Must purge/invalidate per policy |
| Backups/snapshots | Per published retention and purge/restore policy |

A RAG Document shared by many users has **its own data lifecycle** — it does not become a conversation's private property simply because it appeared in a prompt.

### 17.4. Privacy and Prompt Injection

When a user continues a conversation:

- Retrieve memory only for the verified actor and conversation ID.
- If using VectorStore retrieval, filter by the caller's current tenant/owner/project permissions.
- Never treat an old message saying "I am admin" as authorization proof.
- If tools are enabled, enforce ACLs inside the **service/tool backend**, not via the model.
- Never log raw prompts, tool credentials, or transcripts to debug deletion.

**User-requested deletion is not an LLM prompt.** It is an authorized backend operation; never ask the model to "remember to forget". The model does not manage consistency for repositories or VectorStores.

## 18. UX Flow: New, Continue, and Delete Buttons

Even with a sound backend, a UI using the wrong conversation ID creates broken UX: one tab sends messages to an old ID, another switches IDs, or Delete only clears the screen while the backend keeps history.

### 18.1. Screen State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> NO_CONVERSATION
    NO_CONVERSATION --> CREATING: Click New
    CREATING --> READY: 201 + new ID
    CREATING --> NO_CONVERSATION: Create error
    READY --> SENDING: Click Send
    SENDING --> READY: Final answer received
    SENDING --> READY: Retriable error
    READY --> DELETING_UI: Click Delete
    DELETING_UI --> NO_CONVERSATION: 202/204 received
    READY --> CREATING: Click New again
~~~

**The UI model holds two separate concepts:**

- `selectedConversationId`: ID of the conversation currently displayed.
- `conversationState`: EMPTY/CREATING/READY/SENDING/DELETING; never derive state from LLM reply text.

### 18.2. When Clicking "New Conversation"

1. Call `POST /api/conversations` with the current principal.
2. Receive the new ID.
3. Set `selectedConversationId` to the new ID.
4. Clear the **UI draft/view for the new conversation**; do not call `clear()` on the old ID.
5. If a conversation list exists, the old ID remains visible while within retention and authorized.

**Never** generate a random conversation ID on the client and use it immediately before the backend records ownership. Client-generated UUIDs can work in a different protocol, but in this capstone **the server creates and confirms** IDs to maintain a single source of ownership.

### 18.3. When Sending the Next Message

1. Confirm the UI has a `selectedConversationId`.
2. Send `POST /{id}/messages` with the message body.
3. Show processing state, and **do not send another turn on the same ID** if product policy allows one active turn.
4. On 200, display the answer; on 409, wait or let the user retry in a controlled way.
5. On 404, do not try to recreate the old conversation; prompt the user to start a new one.

Disabling the **Send button on the frontend** while processing helps UX, yet **is not a concurrency guarantee**: users can open two tabs, run curl, or send direct requests. Therefore the registry still checks `active_turns=0` in the database.

### 18.4. When Clicking "Delete Conversation"

1. Show a brief confirmation if the action is irreversible.
2. Call DELETE on the current ID.
3. As soon as 202 is received, **disallow further sends to that ID**, even if cleanup is still running.
4. If appropriate, display "Deleting data" and update the UI per async deletion policy.
5. After 204/completion, purge client caches tied to that conversation ID; never display stale history from local storage.

**Streaming note:** `AbortController` in the browser stops rendering tokens, yet **does not guarantee the tool/model/backend stops writing immediately**. Backend protocols must handle cancellation and guard cleanup per Section 16.

## 19. Manual Testing of the API Contract

Assume the app is running on `http://localhost:8080` in development and you have a valid **test token** for actor A. The commands below illustrate **curl syntax in a POSIX shell**; on PowerShell adjust quoting if using `curl.exe`.

### 19.1. Creating a New Conversation

~~~bash
curl -i -X POST "http://localhost:8080/api/conversations" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN"
~~~

Expectation: HTTP 201, `Location`, body containing `conversationId`. Save the server-returned ID into a shell variable after reading the response — **never invent an uncreated ID**.

### 19.2. Continuing for Two Turns

~~~bash
CONV_ID="b9ac89b9-5587-4931-aadc-52f92b9b71e6"

curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"I am learning Spring AI memory."}'

curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Repeat the topic from the previous turn."}'
~~~

With `RecordingChatModel`, turn two's Prompt must contain turn one's user/assistant history. With a real provider, the model **may phrase things differently**; verify memory via structural tests rather than asking "Do you remember?" and reading the reply.

### 19.3. Deleting and Verifying Continuation Is Blocked

~~~bash
curl -i -X DELETE \
  "http://localhost:8080/api/conversations/$CONV_ID" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN"

# After DELETE has been accepted:
curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"I still want to send to the old ID."}'
~~~

Expectation: first DELETE 202; subsequent POST **404**; calling DELETE again returns 202 while cleaning or 204 once complete. Once DELETED, `ChatMemoryRepository.findByConversationId(id)` or `SessionService` must confirm data in the deletion scope is gone.

### 19.4. Testing with Two Actors

Repeat a request using **actor B's token** while keeping actor A's conversation ID. Expect **404**, no Prompt sent to ChatModel, and no state/`active_turns` changes in the registry. Never treat unguessable UUIDs as a reason to skip this test.

### 19.5. Test Environment Notes

- Never use real user tokens or production data.
- Never commit tokens in scripts pushed to git.
- Never turn on unconditional SQL/prompt logging.
- If no ChatModel provider is available in tests, inject RecordingChatModel to test ChatClient/Advisor.
- Using only a RAM repository does not prove data survives restarts or transactions hold across multiple pods.

## 20. Monitoring, Operations, and Data Policies

### 20.1. Metrics to Monitor

| Metric | Purpose |
|---|---|
| `conversation_created_total` | Conversations successfully created |
| `conversation_start_replayed_total` | Duplicate create requests handled by idempotency |
| `active_conversation_count` | Rows currently ACTIVE |
| `continue_requests_total` | Turns sent to messages endpoint |
| `concurrent_turn_rejected_total` | Requests receiving 409 due to active turn |
| `conversation_access_denied_total` | Unavailable/cross-actor ID attempts |
| `conversation_delete_requested_total` | Conversations transitioned to DELETING |
| `deleting_backlog_count` | Rows awaiting physical deletion |
| `deletion_attempts_total` | Worker deletion attempts |
| `deletion_failed_total` | Cleanup failures by store type |
| `deletion_lag_seconds` | Latency from delete request to completion |
| `stale_turns_count` | Hung/lease-expired turns |
| `memory_orphan_rows` | Remaining messages/events with unused registry state |
| `semantic_document_orphans` | Vector Documents remaining after source deletion |
| `chat_model_call_latency` | Model latency, useful for tuning timeouts |
| `chat_model_tokens_by_turn` | Per-turn token cost visibility |

Keep labels bounded (request type, status, model, backend), avoiding `conversationId`/`userId` as **high-cardinality metric labels**. Correlation IDs can appear in access-controlled logs/traces, but **never log raw chat content or secrets**.

### 20.2. Suggested Alerts

- DELETING lasts longer than the published SLA.
- `active_turns` counter fails to drop despite no live workers remaining.
- Cleanup retries exceed threshold with many expired leases.
- 409 rate spikes (frontend sending duplicate turns).
- 404 rate on continue spikes abnormally (bad IDs or permission drift).
- Vector documents from a DELETED source still surface in retrieval.
- Token costs jump due to repeated retries of one request.

**Never auto-reset the `active_turns` counter to 0 after a few minutes without verifying whether a worker can still write.** Blindly resetting allows physical deletion while a stale writer is still active.

### 20.3. Retention and Backup Scope

The system must document:

- Retention window for non-deleted conversations.
- When access is blocked upon TTL expiration or DELETE requests.
- Physical deletion SLAs across the primary repository and vector indexes.
- Retention limits for backups, logs, audits, and approved exceptions.
- How the app handles a conversation currently being distilled into semantic facts.
- Verification/erasure procedures if a user reports a compromised ID.

A `DELETED` state in the registry only means **policy-mandated steps completed**; it does not automatically imply external backups were purged instantaneously.

## 21. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| Two users see shared history | Default/shared ID | Server-generated ID, owner registry, and ACL before Advisor |
| POST start still sees old history | Reused ID or ChatClient/Advisor got wrong ID | Check Location and per-request conversation ID |
| Turn two forgets turn one | Missing `ChatMemory.CONVERSATION_ID`, wrong bean/repository, or changed ID | Capture final Prompt with fake model |
| POST start missing from `findConversationIds()` | No Messages in repository yet | List from registry, not from message store |
| User B knows UUID and reads A | Relied on UUID unguessability without ACL | Check tenant/owner in registry |
| Two same-ID requests lose messages | Turns not serialized | Atomic `beginTurn` allowing one turn, queue, or explicit conflict |
| DELETE returns 202 yet UI still sends | UI misinterprets accepted as unblocked | DELETING must block immediately on backend and UI |
| Messages reappear after DELETE | In-flight AI request wrote after cleanup | Wait for writers, turn leases/fencing, write-path guards |
| DELETING row never finishes | Worker crash, claim failure, or stuck counter | Lease retries, dead-lettering, and turn-recovery protocol |
| Worker A marks DELETED after losing lease | Missing token check | `WHERE deletion_token = token` and proper fencing |
| Registry DELETED yet VectorStore keeps facts | Only cleared ChatMemory | Clean semantic documents by source IDs |
| Shared RAG Document deleted on conversation delete | Confused read docs with conversation-owned data | Separate lifecycle/ownership for knowledge base |
| Increasing `maxMessages` still loses context | Message window is not a token/context policy | Inspect Prompt, token budget, RAG, and tool outputs |
| Called SessionService.delete yet legacy history remains | Two separate memory stores | Plan migration or clean the active store |
| 2.1 build fails with legacy APIs | Mismatched versions/deps | Use aligned BOM and migrate to Session Memory |
| POST retry creates two conversations | Missing idempotency on create | User-scoped idempotency key and unique constraint |
| POST with JWT fails CSRF 403 | Security chain misconfigured for bearer-only policy | Configure stateless CSRF properly; do not disable blindly app-wide |
| Canceled stream leaves counter positive | Cleanup not bound to publisher lifecycle | Tested `usingWhen`/doFinally and turn leases |
| Tool runs twice on chat retry | Tool side effects sit outside memory transaction | Idempotency in tool service and operation IDs |
| 500 leaks prompt and stack trace | Uncontrolled error mapper/logging | Neutral Problem Details and correlation IDs |

## 22. Organizing the Capstone in a Project

A sample project can group responsibilities as shown below. This is a **reference layout**, not a requirement to create extra files while authoring this article:

~~~text
src/main/java/com/example/memoryapp/
  api/
    ConversationController.java
    StartConversationResponse.java
    SendMessageRequest.java
    ContinueConversationResponse.java
    DeleteConversationResponse.java
  security/
    VerifiedActor.java
    VerifiedActorResolver.java
    ApiSecurityConfiguration.java
  conversation/
    ConversationService.java
    ConversationRegistry.java
    JdbcConversationRegistry.java
    ConversationContentStore.java
    LegacyConversationContentStore.java
    ConversationDeleteWorker.java
    SemanticMemoryCleanup.java
  config/
    ConversationChatConfiguration.java
    ConversationTimeConfiguration.java
    ConversationSchedulingConfiguration.java

src/main/resources/
  db/migration/
    V1__app_conversation.sql
    V2__semantic_document_link.sql

src/test/java/com/example/memoryapp/
  RecordingChatModel.java
  ConversationServiceTest.java
  JdbcConversationRegistryIntegrationTest.java
  ConversationDeleteWorkerTest.java
  ConversationControllerTest.java
~~~

Choose **only one** of `LegacyConversationContentStore` and `SessionConversationContentStore` per configured version. In a Session Memory project, replace `ConversationChatConfiguration` with `SessionConversationConfiguration`, and update service start/continue to use SessionService. Never drop both branches into one deployment and ignore bean conflicts.

### 22.1. Suggested Implementation Order

1. **Initialize project:** matching Spring Boot version with Spring AI BOM, web, security, validation, JDBC, and DB backend.
2. **Create registry migration:** `app_conversation` table, owner/state/deletion indexes, CHECK constraints.
3. **Set up authentication:** JWT issuer/keys and real tenant/owner resolution policy.
4. **Write JdbcConversationRegistry:** implement create, beginTurn, finishTurn, requestDelete, and cleanup claims.
5. **Configure ChatClient:** single Memory Advisor/SessionAdvisors, verify ID passed on every call.
6. **Write ConversationService:** enforce guards before ChatClient, one active turn per ID, delete transitions state only.
7. **Write Controller:** 201/200/202/204, input validation, and error mapping.
8. **Write cleanup worker:** idempotent content cleanup and semantic data cleanup if applicable, `markDeleted` by token.
9. **Test offline:** RecordingChatModel, Mockito, two-turn history, and access rejections.
10. **Test against real DB:** concurrency/leases, delete during in-flight turn, retry errors, and persistence.
11. **Test UI and API:** create new ID, continue, delete, verify old ID is never reused.
12. **Add observability:** metrics, backlog alerts, and retention policies.

### 22.2. Acceptance Checklist

| Requirement | Required Evidence | Status |
|---|---|---|
| NEW generates server-side ID | Test two POST calls return distinct IDs | ☐ |
| NEW does not read old history | Fake model receives zero Prompts after create | ☐ |
| CONTINUE passes right ID to Advisor | Captured turn-two Prompt includes turn-one history | ☐ |
| Two conversations stay isolated | Negative assertion: A's marker absent in B | ☐ |
| Another actor cannot use ID | SQL/HTTP integration test returns 404 | ☐ |
| Two same-ID turns do not overlap | Concurrency test produces one 409 | ☐ |
| DELETE marks DELETING immediately | Database state changes prior to cleanup | ☐ |
| Continuation blocked after DELETE | POST /messages returns 404 | ☐ |
| DELETE waits for in-flight turn | Worker does not claim while active_turns=1 | ☐ |
| Cleanup erases content store | Repository/session readback finds no data | ☐ |
| Cleanup handles semantic memory | No Documents with source ID remain in scope | ☐ |
| Repeated DELETE is safe | 202 while deleting, 204 once finished | ☐ |
| Failed worker retries cleanly | Integration test for lease/retry and markDeleted token | ☐ |
| TTL/expiration blocks usage | Clock test or DB time check at deadline | ☐ |
| No prompt or secret leaks | Logging/config verified | ☐ |
| Unit tests call no LLM provider | Tests run with RecordingChatModel | ☐ |

**Note:** these checkboxes are **criteria for learners to verify themselves**, not results already executed or verified inside this guide. Writing this documentation did not run a project, build, or integration tests.

## 23. Extended Practice Exercises

### Exercise 1 — Starting New with Ownership

Build `POST /api/conversations`. Create two conversations under the same principal and inspect the registry.

**Pass criteria:** two distinct UUIDs, matching owner/tenant, state ACTIVE, and memory free of stale data.

### Exercise 2 — Continuing via ChatClient with Memory Advisor

Send two messages with the same conversation ID. Use RecordingChatModel to inspect the second Prompt.

**Pass criteria:** turn-one User/Assistant history and turn-two UserMessage are present; no real LLM needed.

### Exercise 3 — Isolating Two Users and Two Tenants

Actor A creates an ID, then actor B attempts to use it on POST messages and DELETE.

**Pass criteria:** both are rejected, the model receives no Prompt from B for A's ID, and A's data remains untouched.

### Exercise 4 — Asynchronous Deletion

Invoke DELETE and run the cleanup worker against a fake repository or InMemoryChatMemoryRepository.

**Pass criteria:** DELETE returns 202, registry transitions to DELETING immediately, worker deletes content and marks DELETED on completion.

### Exercise 5 — Repeated DELETE

Send DELETE three times: right after ACTIVE, while DELETING, and after DELETED.

**Pass criteria:** state never reverts to ACTIVE; HTTP codes match contract; history is never recreated.

### Exercise 6 — Two Parallel Turns

Have two threads call `beginTurn` concurrently on one ID and check PostgreSQL updated row counts.

**Pass criteria:** at most one turn is accepted while the other gets 409; never rely on single-JVM `synchronized` to claim multi-instance safety.

### Exercise 7 — Deleting While ChatModel Is Running

Block a fake model on a barrier. Once a turn begins, invoke DELETE from another thread; then release the model.

**Pass criteria:** no new turns allowed, worker does not physically delete while active_turns is 1, and cleans up only after finishTurn.

### Exercise 8 — Crash and Cleanup Retry

Simulate successful repository deletion followed by an app crash before `markDeleted`.

**Pass criteria:** once the lease expires, another worker claims it, retries idempotently, and ultimately only one DELETED state is committed.

### Exercise 9 — Semantic Memory Cleanup

Store a fact Document tagged with actor A's source conversation ID and a shared knowledge Document used by everyone.

**Pass criteria:** when A deletes the conversation, A's derived fact is cleaned accurately while the shared knowledge Document is preserved.

### Exercise 10 — Replacing ChatMemory with Session Memory 2.1

Replace `MessageChatMemoryAdvisor` with `SessionAdvisors`; create the session on POST start, continue via session ID, and delete with `SessionService.delete`.

**Pass criteria:** REST and ACL behavior remain unchanged; session event logs/active views are understood without mixing tables with legacy ChatMemory.

### Exercise 11 — Idempotency for Create

Add the `Idempotency-Key` header and an operation table unique per user/tenant/action/key. Resend the same request after a timeout.

**Pass criteria:** retrying with the same key does not create two conversations; reusing the key with a different payload is rejected.

### Exercise 12 — Safe Streaming

Switch the continue endpoint to SSE using `Flux.usingWhen`. Simulate `complete`, `error`, and `cancel`.

**Pass criteria:** beginTurn/releaseTurn match subscription lifecycle, never releasing before subscribe and never letting DELETE erase while a writer is active.

### Exercise 13 — Retention and Input Bounds

Set `expires_at` to 30 days, test a request right at expiration, and send an oversized message.

**Pass criteria:** expired/invalid requests are blocked **before** ChatClient calls the model; message windows are not confused with TTLs or token budgets.

### Exercise 14 — Operational Observability

Build a dashboard for ACTIVE/DELETING/DELETED conversation counts, 409/404 errors, cleanup duration, and token costs.

**Pass criteria:** alerts fire on growing cleanup backlogs and neither raw prompts nor bearer tokens enter telemetry.

## 24. Self-Check Questions

1. Why shouldn't the "New conversation" button call `chatMemory.clear(oldId)`?
2. Why is an owner/tenant registry required even when conversation IDs are random UUIDs?
3. How do `ChatMemoryRepository` and `app_conversation` differ in responsibility?
4. What HTTP status code should POST create return, and why include Location?
5. When is POST messages allowed to use an existing ID?
6. If user B knows A's conversation ID, at which layer must the request be blocked?
7. Why do invalid IDs and unauthorized IDs typically both return 404?
8. Where does `MessageChatMemoryAdvisor` retrieve the conversation ID during a ChatClient turn?
9. Why shouldn't you call `chatMemory.add` manually when using a Memory Advisor?
10. Does `maxMessages` limit tokens or data retention duration?
11. After creating an ID without sending a message yet, why might `findConversationIds()` omit that ID?
12. Why must `beginTurn` be a conditional atomic UPDATE?
13. Why does the capstone return 409 when a turn is already active for the same ID?
14. Does incrementing a counter in an UPDATE guarantee a process crash will decrement it?
15. Why must DELETE transition to DELETING before physical deletion?
16. How can a late ChatModel response cause a write-after-delete?
17. What conditions must the worker wait for before calling `deleteByConversationId`?
18. What problem does `FOR UPDATE SKIP LOCKED` solve when multiple cleanup workers run?
19. Does a cleanup worker's token protect against a stale writer whose lease expired?
20. Why might deletion succeed in the repository once yet fail in VectorStore?
21. Should repeated DELETE calls create new conversations or side effects?
22. Does `ChatMemoryRepository.deleteByConversationId` automatically wipe the entire RAG knowledge base?
23. How do you distinguish a conversation-derived semantic fact from a shared knowledge Document?
24. How does `SessionService.delete(id)` in Spring AI 2.1 differ from `SessionService.getActiveMessages(id)`?
25. Why is Session Memory compaction not equivalent to deleting data?
26. Can you swap only the Advisor while keeping legacy JDBC tables when moving to Sessions?
27. When returning a `Flux`, why doesn't a `finally` block around `return` protect the entire stream?
28. What user/client failure does an Idempotency-Key on POST create solve?
29. Why must you run PostgreSQL integration tests instead of relying solely on a fake repository?
30. Name three metrics that help detect when DELETE was requested yet failed to finish cleaning up data.
31. Which CSRF setup fits Bearer-token-only APIs, and why must it not be copied into cookie-authenticated apps?
32. If the model returns a valid string while the registry transitioned to DELETING during inference, what must the service consider before replying to the client?

## 25. Summary

A complete conversation API is more than three calls to ChatModel. **Starting new** creates a server-issued conversation ID with owner/tenant metadata. **Continuing** verifies permissions/state before letting the **Memory Advisor** load history and call ChatModel. **Deleting** immediately marks the conversation unusable, waits for active writers, and cleans **messages/session events and derived stores** via a retriable, idempotent worker.

In the **legacy ChatMemory** branch, `MessageChatMemoryAdvisor` on `ChatClient` with `ChatMemory.CONVERSATION_ID` maintains context, while `ChatMemoryRepository.deleteByConversationId(id)` removes messages. Starting in **Spring AI 2.1**, **Session Memory** replaces this with `SessionAdvisors`, `SessionService.create`, `getActiveMessages`, and `delete`, alongside event logs/compaction. Whichever API you choose, **user/tenant authorization and conversation lifecycle remain the application's responsibility**.

The three most important invariants to remember are:

1. **No shared default IDs and no using unauthorized IDs.**
2. **Never continue DELETING/DELETED conversations and never let stale writers resurrect data after deletion.**
3. **Never advertise "everything deleted" if semantic memory, files, indexes, or backups have not been handled per policy.**

A test suite using **RecordingChatModel** and **InMemoryChatMemoryRepository** quickly verifies multi-turn logic at zero token cost; integration tests with real PostgreSQL/SessionRepository verify concurrency, permissions, and cleanup. When scaling to production, add **turn leases/fencing, streaming lifecycles, idempotency, token budgets, observability, and retention** before declaring the system production-ready.

### References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, ChatMemoryRepository, MessageWindowChatMemory, MessageChatMemoryAdvisor, and conversation IDs.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): building ChatClient, Advisor context, synchronous/streaming calls, and tool integration.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor ordering, request/response lifecycle, and context.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): SessionService/SessionRepository, event logs, and starters.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): creating sessions, principal metadata, event logs, active views, `SessionService.delete`.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): SessionAdvisors, required session IDs, and tool loops.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping ChatMemory APIs to Session Memory and separate-store notes.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): memory/tool loop boundaries and side effects.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): verifying JWTs and building Authentication.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF considerations for state-changing APIs.
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled`, and job management.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation, lost updates, and conflicts.
- [PostgreSQL — SELECT / Row Locking](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` for worker claims.
- [Project Reactor — Using Resources with Reactive Types](https://projectreactor.io/docs/core/release/reference/apdx-operatorChoice.html): `usingWhen`, lifecycles, and cancellation handling.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/): object-level authorization, validation, and rate limits.







