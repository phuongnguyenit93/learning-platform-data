# Checking Permissions When Resuming, Listing, or Deleting Conversations

## 1. Learning Objectives

An AI assistant storing history by `conversationId` can serve many learners. User A has a Spring Boot conversation with ID `9d48...`; user B has a different conversation. If the application allows B to submit A's ID and retrieve history, continue chatting, or delete that chat, A's data can be exposed or altered.

In Spring AI, `ChatMemory.get(id)`, `ChatMemory.add(id, ...)`, `ChatMemory.clear(id)`, and `ChatMemoryRepository.findByConversationId(id)` use **the supplied ID to select history**. They are not an account-level authorization system. Therefore, **the application must verify that the current user is permitted to perform the requested operation on that specific conversation before accessing `ChatMemory`/Repository or calling `ChatClient` with Memory Advisor**.

This lesson belongs to the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. After studying it, you will be able to:

- Distinguish **conversation identity**, **user identity**, **tenant scope**, and **access permissions**.
- Identify the permissions required when **resuming**, **listing**, and **deleting** conversations.
- Prevent Insecure Direct Object Reference / Broken Object Level Authorization (IDOR/BOLA) vulnerabilities when clients modify conversation IDs.
- Separate the `ChatMemoryRepository` message store from the application-managed metadata/ownership store.
- Implement a service layer that enforces permission checks before invoking `ChatClient`, `ChatMemory`, or the repository.
- Evaluate data deletion across transcripts, caches, summaries, and Vector Stores; handle concurrency, tokens, cost, and consistency.

The main examples use Spring AI 1.x `ChatMemory`/`ChatMemoryRepository` and `MessageChatMemoryAdvisor` APIs. In Spring AI 2.1+, these APIs are marked deprecated as part of moving toward **Session Memory**, yet the application-layer authorization principles still apply.

## 2. Which Question Does Conversation ID Answer?

Consider four distinct concepts:

| Concept | Example | Meaning |
|---|---|---|
| **User ID** | `user-17` | Who is logged in? |
| **Tenant ID** | `school-a` | Which organization/data scope does the user belong to? |
| **Conversation ID** | `d7d4c7e7-...` | Which conversation thread is being operated on? |
| **Permission** | `READ`, `WRITE`, `DELETE` | What is this user allowed to do with that conversation? |

`conversationId` is a **key for selecting data**, not proof of ownership. If your API only checks "does this ID exist" and grants access, someone who knows or guesses another person's ID can read, modify, or delete the resource.

This belongs to the **IDOR** (Insecure Direct Object Reference) vulnerability class, often described in APIs as **BOLA** (Broken Object Level Authorization).

Example flaw:

~~~http
GET /api/conversations/1001/messages
Authorization: Bearer <token-of-user-B>
~~~

If conversation `1001` belongs to user A, user B changing the path from `1002` to `1001` must not allow B to view A's content.

**Random UUIDs make guessing harder, but do not replace authorization checks.** An ID leaked via links, logs, screenshots, or third-party systems can still be exploited if the server relies solely on ID secrecy.

## 3. Three Operations, Three Authorization Questions

An assistant application with a "Conversation List" UI typically exposes these actions:

| Operation | Example API | Permission to Verify | Risk if Skipped |
|---|---|---|---|
| **Resume** | `POST /api/conversations/{id}/messages` | Permitted to **write/participate** in the conversation; status is active | Reading A's history via Advisor and appending messages to A |
| **List** | `GET /api/conversations` | Visible only for conversations the user is granted access to | Leaking IDs, titles, timestamps, metadata, or history of other accounts |
| **Delete** | `DELETE /api/conversations/{id}` | Permitted to **delete** that conversation | Deleting someone else's data or accidentally deleting organizational resources |

An illustrative policy for a system supporting shared conversations:

| Role on a Conversation | View Content | Resume/Write | List in Personal List | Delete |
|---|---|---|---|---|
| Owner | Yes | Yes | Yes | Yes |
| Collaborator with write access | Yes | Yes | Yes if policy permits | No by default |
| Viewer with read access | Yes | No | Yes if policy permits | No |
| Same-tenant user without grant | No | No | No | No |
| User in another tenant | No | No | No | No |

This is an **illustrative policy**, not built-in Spring AI authorization. Real applications may define `ADMIN_DELETE`, `SHARE`, `EXPORT`, or mandatory data retention rules. Permissions must derive from business logic and be checked consistently across APIs.

### Authentication Does Not Replace Authorization

- **Authentication**: the request comes from a logged-in user.
- **Authorization**: the logged-in user is permitted to perform **this** action on **this** conversation.

A request with a valid JWT must still be rejected if that user is not authorized for the requested conversation ID.

## 4. Recommended Architecture: Separate Ownership from `ChatMemory`

Spring AI's `ChatMemoryRepository` stores and retrieves message lists by conversation ID. The core methods of the classic API include:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

This interface **has no `userId` or `tenantId` arguments to verify ownership on its own**. Therefore, store metadata and access rights in a separate store controlled by the application.

Example management table schema:

~~~text
conversation_registry
  id                  UUID / String (conversation ID)
  tenant_id           String
  owner_user_id       String
  title               String
  status              ACTIVE | DELETING | DELETED
  created_at          Timestamp
  updated_at          Timestamp
  version             Number (optional for optimistic locking)

conversation_grant
  conversation_id     String
  tenant_id           String
  user_id             String
  permission          READ | WRITE | DELETE
~~~

A single call can follow this flow:

~~~mermaid
flowchart TD
    R["Client request<br/>conversationId"] --> AU["Authenticate caller"]
    AU --> ID["Actor = userId + tenantId<br/>from verified identity"]
    ID --> AC{"Check permissions and status<br/>in conversation_registry"}
    AC -->|Unauthorized| DENY["Reject; do not read ChatMemory"]
    AC -->|Authorized| OP["Execute operation"]
    OP --> MEM["ChatMemory / ChatMemoryRepository"]
    OP --> CLI["ChatClient + Memory Advisor"]
    MEM --> OUT["Controlled result"]
    CLI --> OUT
~~~

**Permissions must be checked before the Advisor runs**, because Memory Advisor may read history from the repository as soon as it processes the request. Never wait until the model responds before checking whether the caller had permission.

### Data That Must Be Separated

`conversation_registry` is the source of truth for owner, tenant, permissions, and conversation status. `ChatMemoryRepository` is the source of context messages. If you need to retain **full transcripts** for users or business needs, maintain a dedicated storage policy: `MessageWindowChatMemory` may evict older messages based on `maxMessages`.

Additionally, semantic memory via a Vector Store must store owner/tenant metadata and enforce permissions at retrieval time; never pull another tenant's documents simply because a vector matches the query.

## 5. Obtaining Caller Identity from a Trusted Source

A Spring Boot application can use Spring Security Resource Server to verify a JWT. In the example below, the verified token's `sub` is `userId` and the `tenant_id` claim is issued by the authentication system.

~~~java
import org.springframework.security.oauth2.jwt.Jwt;

public record Actor(String tenantId, String userId) {

    public static Actor fromVerifiedJwt(Jwt jwt) {
        if (jwt == null) {
            throw new IllegalArgumentException("Authentication is required");
        }

        String userId = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (userId == null || userId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing verified identity claims");
        }

        return new Actor(tenantId, userId);
    }
}
~~~

**Critical condition:** this example holds only when Spring Security has **verified signature, issuer, audience/expiration per applicable configuration** and the application trusts the issuer of `tenant_id`. Claim names may differ in your system; never trust a `tenantId` sent by the client in the request body or header.

Example of **untrusted input for authorization decisions**:

~~~json
{
  "conversationId": "conversation-of-user-A",
  "userId": "user-A",
  "tenantId": "school-A",
  "message": "Continue this conversation"
}
~~~

If user B supplies A's `userId` and `tenantId`, the server must never treat those two values as the caller's identity. Caller identity must come from the authenticated `Authentication`/principal.

## 6. Building an Application-Layer Authorization Component

To focus on principles, the example declares an **application contract**; `ConversationDirectory` and `ConversationAccess` below are interfaces you implement using JPA/JDBC/an appropriate authorization store, **not built-in Spring AI classes**.

~~~java
import java.util.List;

public enum Permission {
    READ, WRITE, DELETE
}

public record ConversationSummary(
    String id, String title, String status
) {}

public interface ConversationAccess {

    // Reject if unauthorized or status is no longer ACTIVE.
    void requireActivePermission(
        Actor actor, String conversationId, Permission permission
    );

    // Return only conversations the actor is allowed to view.
    List<ConversationSummary> listVisible(
        Actor actor, int limit
    );

    // Verify DELETE permission and transition ACTIVE -> DELETING
    // in a single conditional DB operation.
    void markDeletingIfAuthorized(
        Actor actor, String conversationId
    );

    void markDeleted(String conversationId);
}
~~~

In real Java code, each `public` top-level type above must reside in its own matching file; they can be nested types when demonstrating in one file. Calling these interfaces illustrates the business-layer design and does not constitute a working CRUD layer until implemented.

Key implementation rules:

1. Resolve the actor from a trusted source.
2. Locate the conversation by `conversationId` **within the same tenant**.
3. Check ownership or a grant for the actor matching **the requested permission**.
4. Verify `ACTIVE` status.
5. Only then call `ChatMemory`, the repository, or `ChatClient`.
6. For state-changing operations, control concurrent requests so checks cannot be bypassed by mid-flight deletions or revocations.

### SQL Query Checking Ownership

This example illustrates an **owner-only resume policy**; if collaborators are supported, add the corresponding grant checks:

~~~sql
SELECT id, tenant_id, owner_user_id, status
FROM conversation_registry
WHERE id = :conversationId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
~~~

Use parameterized SQL bound by JDBC/JPA; never concatenate user values directly into SQL strings. This query only proves permission under the example's **owner-only policy**. For systems with `conversation_grant`, check `READ/WRITE/DELETE` permissions explicitly.

## 7. Resuming a Conversation: Check Permissions Before `ChatClient`

In the resume API, the client supplies the conversation ID and message; the server authenticates the actor, verifies `WRITE`, and only then invokes `ChatClient` with `ChatMemory.CONVERSATION_ID`.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ConversationAccess access;
    private final ChatClient chatClient;
    private final ChatMemory chatMemory;

    public ConversationService(
            ConversationAccess access,
            ChatClient chatClient,
            ChatMemory chatMemory) {
        this.access = access;
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
    }

    public String continueConversation(
            Actor actor, String conversationId, String userText) {

        if (userText == null || userText.isBlank()) {
            throw new IllegalArgumentException("Message must not be blank");
        }

        // Mandatory before any history read/write via Advisor.
        access.requireActivePermission(actor, conversationId, Permission.WRITE);

        return chatClient.prompt()
            .user(userText)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId
            ))
            .call()
            .content();
    }

    public java.util.List<ConversationSummary> listMine(Actor actor) {
        return access.listVisible(actor, 30);
    }

    public void deleteConversation(Actor actor, String conversationId) {
        // Transition state first: block new turns from using this conversation.
        access.markDeletingIfAuthorized(actor, conversationId);

        // Removes conversationId data from ChatMemory.
        chatMemory.clear(conversationId);

        access.markDeleted(conversationId);
    }
}
~~~

`deleteConversation` demonstrates a **basic deletion path**. In production systems, deleting transcripts, Vector Store entries, caches, backups, and metadata may span multiple stores; `markDeletingIfAuthorized` should be durable and retryable, and the deletion workflow must handle failures in `clear` or cleanup steps. Never treat those three calls as a single atomic cross-store transaction.

`MessageChatMemoryAdvisor` must be registered on the exact `ChatClient` bean injected into `ConversationService`. Configuration example:

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

### Why Not Call `ChatClient` Before Checking Permissions?

If `chatClient.prompt().advisors(...).call()` runs first, Memory Advisor can retrieve private messages of conversation A and inject them into a prompt for B. Even if the controller checks `WRITE` after the model replies and discards the response, the data was already retrieved and potentially transmitted to the model service.

**Place permission checks at the service boundary before invoking the Advisor.** If multiple entry points exist (REST, WebSocket, streaming, jobs, tools), ensure all of them enforce equivalent checks.

## 8. Controller Example: ID from URL, Actor from Security Principal

The example below assumes Spring Security is configured as a Resource Server and `@AuthenticationPrincipal Jwt` carries a verified token:

~~~java
import java.util.List;

import org.springframework.http.HttpStatus;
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

    public record UserMessageRequest(String message) {}
    public record AnswerResponse(String answer) {}

    @PostMapping("/{id}/messages")
    public AnswerResponse continueChat(
            @PathVariable String id,
            @RequestBody UserMessageRequest request,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = Actor.fromVerifiedJwt(jwt);
        String answer =
            service.continueConversation(actor, id, request.message());
        return new AnswerResponse(answer);
    }

    @GetMapping
    public List<ConversationSummary> list(
            @AuthenticationPrincipal Jwt jwt) {
        return service.listMine(Actor.fromVerifiedJwt(jwt));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        service.deleteConversation(Actor.fromVerifiedJwt(jwt), id);
    }
}
~~~

The controller above shows only the happy path. A complete application requires Spring Security authentication/authorization configuration, mapping exceptions to proper HTTP statuses, input limits, pagination, timeout controls, and retry-safe deletion handling.

To avoid disclosing whether a conversation ID exists, many systems return the same **404** status for both "not found" and "unauthorized," depending on security policy. `401` suits unauthenticated callers; `403` can be used when explicitly signaling an authenticated caller lacks permission. Whichever response style is chosen, **never return conversation content before checking permissions**.

## 9. Listing Conversations: Do Not Return `findConversationIds()` Directly

`ChatMemoryRepository.findConversationIds()` returns the list of IDs known to the repository. It **does not accept a user ID or tenant ID as an authorization filter**.

Dangerous example:

~~~java
@GetMapping("/api/conversations")
public List<String> listAll() {
    // Wrong for regular user endpoints: leaks IDs belonging to many users.
    return chatMemoryRepository.findConversationIds();
}
~~~

When the backend is shared by multiple users, the result can contain IDs outside the caller's scope. Filtering only in the UI is insufficient: the network response already contains unauthorized data.

### Listing from an Actor-Scoped Metadata Store

Example query for an owner's list within the same tenant:

~~~sql
SELECT id, title, status, updated_at
FROM conversation_registry
WHERE tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE'
ORDER BY updated_at DESC, id DESC
LIMIT :pageSize;
~~~

For systems with shared permissions, include grants in the query; ensure users see only conversations they are permitted to view.

**The list itself is sensitive data:** IDs, user-chosen titles, timestamps, and group names can leak information. Return only display-safe DTOs; never return raw `Message` objects or internal metadata.

### Pagination and Performance Rules

- Use a small `pageSize` capped by a server-enforced maximum.
- Use keyset/cursor pagination for larger datasets; keep ordering deterministic to avoid duplicates or skipped items.
- Create an appropriate index on `(tenant_id, owner_user_id, status, updated_at)`.
- Remember that the list can change as conversations are created, deleted, or shared.
- Avoid calling `findByConversationId` for every ID just to build a title list, unless there is a clear business requirement and each ID is authorized.

`findConversationIds()` can be useful for privileged internal maintenance tasks, yet should never serve directly as a user-facing conversation listing API.

## 10. Deleting Conversations: Authorization and Data Scope

Deleting a chat often has lasting effects and may touch multiple stores:

| Data Source | What May It Contain? | Considerations |
|---|---|---|
| `ChatMemory` / `ChatMemoryRepository` | Messages currently retained for the Advisor | `chatMemory.clear(id)` or `repository.deleteByConversationId(id)` |
| Dedicated transcript store | Full UI history, attachments | Delete/hide per business rules and retention policy |
| Metadata and grants tables | Owner, title, status, share permissions | Block new operations, revoke grants, mark deletion status |
| Vector Store | Embeddings and snippets extracted from the conversation | Delete by source/tenant ID across all relevant collections |
| Summaries, caches, search indexes | Derived artifacts from history | Invalidate or purge related copies and records |
| Logs, backups, audit trails | Activity records and historical snapshots | Handle per retention policies, schedules, and legal obligations |

`chatMemory.clear(id)` clears only memory managed by that `ChatMemory` implementation; **it does not automatically purge copies** in transcript stores or Vector Stores. Likewise, `deleteByConversationId(id)` on the classic repository removes only repository-managed storage.

### Safe Deletion Sequence

~~~mermaid
flowchart TD
    REQ["DELETE conversationId"] --> AUTH{"Authenticate + check DELETE"}
    AUTH -->|Invalid| DENY["Reject before deleting"]
    AUTH -->|Authorized| MARK["Conditionally transition ACTIVE -> DELETING"]
    MARK --> BLOCK["Block new resumes/listings by state"]
    BLOCK --> CLEAN["Delete ChatMemory and related data"]
    CLEAN --> CHECK{"Cleanup succeeded?"}
    CHECK -->|Yes| DONE["Mark DELETED"]
    CHECK -->|Not yet| RETRY["Keep DELETING and perform controlled retries"]
~~~

**Transitioning status to `DELETING` before cleaning data** blocks new chat turns during deletion. Enforce this state across all read/write paths, not just by hiding UI buttons.

Use SQL to combine the state transition and ownership check in **one** statement:

~~~sql
UPDATE conversation_registry
SET status = 'DELETING',
    updated_at = CURRENT_TIMESTAMP
WHERE id = :conversationId
  AND tenant_id = :tenantId
  AND owner_user_id = :userId
  AND status = 'ACTIVE';
~~~

If **0** rows are updated, no `ACTIVE` conversation belonging to that owner in the verified tenant exists; reject the request or apply controlled idempotent semantics. Policies allowing collaborators or admins must include the appropriate permission predicates.

### Preventing Writes When a Resume Request Is In-Flight

A request may pass the `WRITE` check and await a model response just as a `DELETE` request arrives. Without race-condition controls, the Advisor could write a message **after** deletion finishes.

To solve this, use a per-conversation-ID lock/lease, re-verify status right before persisting, cancel in-flight tasks, enforce version checks, or serialize operations per conversation in a queue. The exact choice depends on the repository and required consistency level. Checking permissions **once at the start of a request** is necessary yet insufficient for concurrent deletions.

## 11. Permissions When Using Advisors and Vector Stores

`MessageChatMemoryAdvisor` uses the conversation ID from advisor context:

~~~java
chatClient.prompt()
    .user("Continue the previous lesson")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId
    ))
    .call()
    .content();
~~~

**The value in the Advisor context only identifies which history to fetch.** It does not carry an authenticated owner, nor does it check grants or tenants. Hence, outer code must verify `WRITE` or `READ` before invoking `ChatClient`.

If the application uses a **Vector Store** for semantic memory, enforce permissions at both layers:

1. Permission to resume/read the conversation when using `ChatMemory`.
2. Permission to retrieve embedded documents derived from conversation history or tenant/user data.

For example, a vector record may carry metadata `tenant_id`, `conversation_id`, and `owner_user_id`. Query filters must be constructed from **the authenticated identity and authorized IDs**, never blindly accepting filter expressions sent by the client.

**Vector similarity is not authorization.** A highly relevant passage belonging to someone else's conversation must be filtered out at the retrieval layer; never rely on the model to decide whether to use it.

## 12. Testing Authorization with a Scenario Matrix

Set up two users A/B, two tenants X/Y, and three conversations:

- `C1` belongs to A in tenant X.
- `C2` belongs to B in tenant X.
- `C3` belongs to B in tenant Y.

Assume only owners can WRITE/DELETE and no share grants exist. Test matrix:

| Actor | Operation | ID | Expected Result |
|---|---|---|---|
| A / X | Resume | C1 | Allowed; message written only to C1 |
| A / X | Resume | C2 | Denied before calling Advisor |
| A / X | Resume | C3 | Denied due to different tenant and owner |
| A / X | List | — | Sees only C1 |
| B / X | List | — | Sees only C2 |
| A / X | Delete | C2 | Denied; C2 data untouched |
| A / X | Delete | C1 | Allowed; state transitions to DELETING/DELETED |
| A / X | Resume | Deleted C1 | Denied; no new messages |
| B / Y | Resume | C3 | Allowed |
| Unauthenticated caller | Any | C1/C2/C3 | Denied due to missing authentication |

### Meaningful Automated Tests

In exercises, use the service and an isolated test repository to prove:

1. **`ChatClient` is never called** when `requireActivePermission` denies `WRITE`.
2. **`chatMemory.clear` is never called** when the user lacks DELETE permission.
3. **Listings never leak titles/IDs** of other conversations, even within the same tenant.
4. Swapping the conversation ID in the URL or body cannot bypass authorization.
5. Once deletion updates state, new requests cannot resume; test both requests executing concurrently.
6. When sharing is enabled, READ permission never implies WRITE or DELETE.

Avoid checking only HTTP status codes. For leak-prevention tests, verify the backend never executed sensitive operations when unauthorized.

## 13. Common Mistakes

| Symptom | Root Cause | Fix |
|---|---|---|
| User B reads A's chat by changing ID | Only checked ID existence; missed owner/tenant check | Enforce object-level authorization before `ChatMemory.get`/Advisor |
| Listing displays multiple users' conversations | Returned `findConversationIds()` directly | Query from a user/tenant-scoped metadata store |
| Viewer can delete conversations | Used a single coarse "has access" flag | Separate `READ`, `WRITE`, and `DELETE` |
| Deleted facts still surface in RAG | Cleared only `ChatMemory`, not vectors/caches | Scope deletion across all related stores |
| Deleted conversation still receives new messages | Race between `DELETE` and in-flight request | Set `DELETING` state, block new writes, handle concurrency |
| Using `default` ID for all users | Conversations not separated | Issue unique IDs; enforce permissions and tenant checks |
| JWT claims diverge from current permissions | Relied solely on stale ownership claims | Check current permissions/ownership in the application store |
| Hidden in UI yet accessible via API | Only hid buttons without server-side enforcement | Enforce checks in the service/data-access layer |
| Using client-supplied vector filters | Client can drop/alter tenant filters | Build server-side filters from the verified actor |
| Logs expose conversation IDs and content | Logged raw requests/prompts verbatim | Mask/redact IDs and avoid logging sensitive payloads |

## 14. Cost, Privacy, and Consistency

**Privacy:** history may contain personal or proprietary business data. Every read/write/delete must enforce checks on actor, tenant, purpose, and granted permissions. When writing audit logs, store the minimum fields needed for investigation and avoid logging full message bodies.

**Cost:** checking permissions typically adds a metadata query, which is mandatory for data protection. Optimize with indexes and scoped queries instead of skipping checks. When Advisors fetch history or RAG retrieves many chunks, model tokens and latency grow; control `maxMessages`, retrieved document counts, and actual token usage.

**Consistency:** permissions can be revoked, users can switch tenants, and conversations can be deleted or transferred. Long-running operations (streaming, tool calling, multi-store deletion) must re-check current state at critical boundaries. Updates must prevent situations where one store marks `DELETED` while another still allows resumption.

**Memory limits:** `MessageWindowChatMemory` holds a bounded number of messages; even a persistent repository does not automatically retain a complete transcript. When a conversation is deleted, determine whether summaries or embeddings derived from evicted messages exist and handle them consistently.

## 15. Hands-On Exercises

### Exercise A — Resumption Permission Check

Create two users A and B in the same tenant, each with one conversation ID. Implement a minimal `ConversationAccess` storing ownership in a test database. Attach `MessageChatMemoryAdvisor` to `ChatClient`; first let A send a message to C1, then have B attempt to resume C1 by changing the ID.

**Acceptance criteria:** B's request is rejected **before** `ChatClient`/Advisor reads messages or calls the model. Inspect C1's memory to confirm no new message from B exists.

### Exercise B — Listing and Pagination

Create ten conversations for A and ten for B sharing one `ChatMemory` repository. Implement `GET /api/conversations` returning at most five items per page from the metadata store. Log in as A and B to verify neither sees the other's titles or IDs.

**Acceptance criteria:** returned data stays strictly within the owner's scope, maintains deterministic ordering, and never exposes global `findConversationIds()` directly to clients.

### Exercise C — Deletion and Concurrency

Have A delete C1 concurrently while another request attempts to resume C1. Set state `DELETING` and guarantee no new message is written after deletion completes. Intentionally fail the repository deletion step once, then rerun cleanup based on the recorded state.

**Acceptance criteria:** no code path resumes a conversation in deleting state; retries never re-grant permissions or accidentally delete another ID.

### Exercise D — Deleting Semantic Memory

Assume C1's history produced `Document` entries in a Vector Store. Delete C1 and query using tenant/owner filters: chunks originating from C1 must no longer be returned when policy requires deletion. If the system maintains backups or logs, describe corresponding retention timelines and operational limits.

**Acceptance criteria:** clearly distinguish clearing `ChatMemory` from deleting transcripts and Vector Store records, and specify actor retrieval permissions.

### Self-Check Questions

1. Why does a conversation ID generated as a UUID still require ownership verification?
2. Why is `findConversationIds()` unsuitable as a user-facing list endpoint?
3. Which permissions are needed to resume, list, and delete a conversation?
4. Does Memory Advisor check user/tenant permissions on its own?
5. How do you ensure a `DELETE` request cannot delete someone else's data?
6. Why is the `DELETING` state useful when multiple requests execute concurrently?
7. Does clearing with `chatMemory.clear(id)` also delete embeddings and caches?
8. Why must Vector Store authorization run before constructing the prompt for the LLM?

## 16. Session Memory Direction and Newer APIs

In Spring AI 2.1.0+, the classic `ChatMemory`/`ChatMemoryRepository`/`MessageChatMemoryAdvisor` APIs are gradually transitioning toward **Session Memory**. Method signatures and storage models change, yet authorization requirements remain unchanged:

- Session/conversation IDs select data; **they are not authorization tokens**.
- Read, resume, list, or delete a session only after verifying permissions for the actor and tenant.
- When multiple stores or session events exist, define deletion scope and recovery behavior.
- In multi-user applications, an ownership and grant metadata store remains valuable even when using `SessionService` and `SessionRepository`.

Never assume migrating from `ChatMemory` to Session Memory automatically solves IDOR, ownership, `DELETE` permissions, or Vector Store authorization.

## 17. Summary

**Before resuming, listing, or deleting a conversation, the application must verify the caller's permission for that exact conversation ID and tenant.** `ChatMemory`/`ChatMemoryRepository` only manage messages by ID; `MessageChatMemoryAdvisor` only wires history into the `ChatClient` flow. Neither component knows which user is allowed to view or delete a conversation.

A secure design separates **identity** from the authentication system, **ownership and grants** from the application metadata store, and **messages** from `ChatMemoryRepository`. Check `WRITE` before calling the Advisor, list via permission-scoped queries, verify `DELETE` before deleting, and manage state across concurrent flows. If you also use a Vector Store, transcripts, caches, or summaries, access and deletion policies must cover those copies as well.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): conversation IDs, `ChatMemory`, repositories, and the Session Memory roadmap.
- [Spring AI Java API 1.1.4 — ChatMemoryRepository](https://docs.spring.io/spring-ai/docs/1.1.4/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `findConversationIds`, `findByConversationId`, `saveAll`, `deleteByConversationId`.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): implementing method-level authorization and isolating authorization logic.
- [OWASP — IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): enforcing object-level authorization and treating hard-to-guess IDs strictly as defense in depth.
