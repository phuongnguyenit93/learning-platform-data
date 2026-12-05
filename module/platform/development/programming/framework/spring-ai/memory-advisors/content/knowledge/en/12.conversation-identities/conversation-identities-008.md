# Managing Conversation Lifecycle on Logout or Retention Expiration

> **Chapter:** Conversation Identities  
> **Scope:** Spring AI Memory Advisors — managing the lifecycle of a `conversationId` used by `ChatMemory`, `ChatMemoryRepository`, and memory Advisors inside `ChatClient`; deciding when to resume, close, expire, delete, and clean up related data copies. This also covers semantic memory in `VectorStore`, privacy, cost, and consistency.

## Learning Objectives

When a user clicks **Log out**, should the application delete all saved messages? If a conversation sits inactive for 30 days, what happens to `ChatMemoryRepository`, documents indexed in `VectorStore`, and image files uploaded by the user? If an LLM call is still running when a conversation is deleted, can it write back the freshly deleted data?

No single default answer fits every product. This lesson helps you design **an explainable, enforceable, and testable lifecycle policy**:

1. Distinguish **authentication session**, **user**, **conversation**, and **processing turn**.
2. Decide the impact of logout on account-bound conversations vs. guest/anonymous conversations.
3. Design `ACTIVE`, `CLOSED`, `DELETING`, and `DELETED` states along with proper state-transition rules.
4. Separate inactivity deadlines, backend TTLs, retention policies, and explicit deletion requests.
5. Integrate permission and conversation-status checks before invoking memory Advisors.
6. Design multi-store deletion, partial-failure handling, and safeguards against in-flight requests resurrecting memory.
7. Build tests for logout, expiration, retries, concurrency, restarts, vector memory, and data erasure.

## 1. Four Identifiers That Must Never Be Conflated

A conversational application typically involves at least four identifier types:

| Identifier | Represents | Typical Lifecycle | Use Directly as Conversation ID? |
| --- | --- | --- | --- |
| `userId` | An authenticated user identity | Persists across many logins | **Should not** stand in for each conversation |
| `sessionId` | A login or browser session | Ends on logout or session expiration | Should not be equated with a persistent conversation |
| `conversationId` | One specific conversation thread | May span multiple sessions or be deleted per policy | **Yes**, it is `ChatMemory`'s history selection key |
| `turnId` / `requestId` | One logical processing turn or request | Short-lived, used for tracing and retry deduplication | No; may be associated with a conversation |

**Example:** user A has two conversations: "Learning Spring AI" and "Drafting an email." A logs in on a phone, then later on a laptop. One `userId` corresponds to multiple `sessionId`s; both sessions can be authorized to access both `conversationId`s if the product permits.

Using `userId` as a single `conversationId` merges both topics into one history. Using `sessionId` as `conversationId` for long-lived chats prevents users from finding old threads when logging back in. Define **conversation scope based on product goals**, then issue separate, unguessable IDs backed by ownership records.

### 1.1. Conversation ID Is a Key, Not Proof of Access

When calling a memory Advisor, a common pattern is:

```java
String answer = chatClient.prompt()
    .user("Please continue the Java example from the previous turn.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

This passes the ID so the Advisor selects history. **It does not verify** that the caller is authorized for that `conversationId`. The backend must check authenticated identity, ownership/authorization, and conversation status **before** accessing memory or running the model.

Never configure a shared `ChatMemory.CONVERSATION_ID` across all users. Never trust a `userId` or `tenantId` injected by the client into metadata to make authorization decisions.

## 2. Logout Does Not Automatically Mean Deleting All Conversations

Logout primarily terminates or invalidates an **authentication session**. Deleting a conversation is a **data-lifecycle** decision. The two can happen together, yet they must be specified explicitly.

| Scenario | What Should Logout Affect? | What Should Not Be Assumed by Default? |
| --- | --- | --- |
| Account with persisted history for reuse | Ends the session and revokes that session's access; conversations may remain | Deleting all history solely due to logout |
| Guest mode with ephemeral session chats | Ends the session; may mark the conversation for deletion per user disclosure | Continuing to access guest history from a new unauthorized session |
| Privacy / non-persistent mode | Purges permitted operational data when the session ends per published policy | Assuming cookie expiration equals deleting database memory |
| User clicks **Delete conversation** | Triggers deletion workflow for the selected conversation | Deleting all other conversations on the account |
| User clicks **Delete account** | Triggers cleanup across all in-scope data and legal obligations | Assuming clearing `ChatMemory` for the current ID suffices |

**Product principle:** logging out, closing a tab, ending a session, inactivity expiration, and data deletion requests are **distinct events**. Never collapse them into a single blanket `clear()` callback without considering retention intent and user expectations.

### 2.1. Scenario A — Account-Bound Conversations

A user studies Spring AI on machine A, logs out, and logs in on machine B. If the product promises persistent history, the conversation remains stored under `conversationId` and must be authorized by the backend once A re-authenticates.

Correct flow:

```text
Login A -> gets session S1 -> opens conversation C42
Sends turns -> C42's memory is updated
Logout -> S1 is invalidated
Login A on another device -> new session S2
Verify S2 belongs to A and A is authorized for C42 -> C42 resumes
```

Avoid letting logged-out session S1 keep calling the API because the server checked only `conversationId` without checking the session/identity.

### 2.2. Scenario B — Guest Conversations

A site lets guests chat without logging in. Guest conversations may live under a cookie/session or scoped access token. If the user clicks **End session**, the application can close and clear that session's memory if that matches product policy.

For anonymous guests, there is no durable `userId` establishing ownership. The application must enforce a **session-to-conversation binding mechanism**, never allowing clients to supply an arbitrary ID to read history. If a user loses their session, design recovery explicitly; never grant access merely for "guessing the right ID."

### 2.3. Scenario C — Closing Only the UI

Closing a tab or losing network connectivity is not necessarily logging out. If the product persists conversations, history remains. If the product uses ephemeral chats, rely on an **inactivity timeout** rather than an unreliable tab-close event. Never rely on browser JavaScript events as the sole trigger for data deletion.

## 3. Conversation Lifecycle State Model

Each conversation should have its own business record at the application layer. For example:

| State | Meaning | Permitted Actions |
| --- | --- | --- |
| `ACTIVE` | Permitted to read and append turns once permissions are verified | Read history, invoke memory Advisor, write new turns |
| `CLOSED` | Interaction has ended, not necessarily deleted yet | May allow authorized reads; rejects new turns unless reopened |
| `DELETING` | Deletion requested; cleanup running across related stores | Blocks all new turns and normal reads; executes cleanup/retries |
| `DELETED` | Required deletion scope completed and confirmed | Blocks history reads/writes; retains minimal lawful audit traces if required |

These states are an **illustrative application design**, not a built-in Spring AI enum.

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Create conversation and grant permissions
    ACTIVE --> CLOSED: End or inactivity timeout
    CLOSED --> ACTIVE: Reopen if policy permits
    ACTIVE --> DELETING: Delete requested / retention expired
    CLOSED --> DELETING: Delete requested / retention expired
    DELETING --> DELETED: Required cleanup completed
    DELETING --> DELETING: Retry failed cleanup step
    DELETED --> [*]
```

**Why is `DELETING` needed?** Deletion can span multiple stores: JDBC/NoSQL messages, business transcripts, media, embeddings, and caches. A successful `clear()` does not prove every system finished deleting. The intermediate state blocks new turns and enables retrying incomplete cleanup steps.

### 3.1. State Transition Table

| Event | From State | To State | Condition |
| --- | --- | --- | --- |
| Send question | `ACTIVE` | `ACTIVE` | Caller authorized, session valid, turn accepted |
| Close conversation | `ACTIVE` | `CLOSED` | Owner or business rule permits |
| Reopen | `CLOSED` | `ACTIVE` | Not expired/deleted and policy permits |
| Retention expired | `ACTIVE/CLOSED` | `DELETING` | Retention deletion deadline reached |
| Delete requested | `ACTIVE/CLOSED` | `DELETING` | Authorized principal requests deletion |
| Cleanup succeeded | `DELETING` | `DELETED` | Every in-scope store processed/confirmed |
| Send question | `DELETING/DELETED` | Unchanged | Rejected; no new messages created |

Never allow a slow background task to **automatically revert `DELETING` back to `ACTIVE`**. Reopening a closed conversation requires a controlled, authorized action under explicit policy, never a side effect of a request retry.

## 4. Separating Session Timeouts, Inactivity, TTL, and Retention

These time concepts are easily confused:

| Mechanism | What Does It Measure? | What Usually Happens on Expiration? |
| --- | --- | --- |
| **Authentication session timeout** | Duration before the login session becomes invalid | Requires re-authentication; does not necessarily delete conversations |
| **Conversation inactivity timeout** | Time since the last confirmed interaction | Closes/locks the conversation or triggers a policy workflow |
| **Backend TTL** | Lifetime of a key/document/record in the underlying store | Data may auto-expire; does not imply other copies were deleted |
| **Retention deadline** | Latest time data is allowed/required to be stored per policy | Triggers deletion or state transition per defined obligations |
| **Memory window** | Count of recent messages to retain | Evicts excess messages; **not a wall-clock timer** |

Example of a product with independent settings:

```text
Login session: expires after 30 minutes of inactivity.
Conversation: reopenable within 14 days.
Memory window: up to 12 most recent messages.
History deletion: on demand or when published retention expires.
Media/embeddings: deletion policy synchronized with the conversation.
```

These durations are **design examples only**, not Spring AI defaults or legal advice. Products must define them based on purpose, user commitments, and applicable laws/policies.

### 4.1. Sliding Expiration vs. Absolute Expiration

- **Sliding expiration:** extends the inactivity deadline upon valid interaction; suitable for active sessions, yet can prolong storage indefinitely without an upper bound.
- **Absolute expiration:** caps lifetime from creation or a fixed milestone; new activity does not extend it automatically.

A policy can combine both limits:

```text
expiresAt = min(lastActivityAt + inactivityLimit, createdAt + absoluteLimit)
```

This is an illustrative business formula. Decide whether `lastActivityAt` is measured from **request receipt** or **turn completion**; that choice affects expiry when models run slowly or requests fail.

**Warning:** never use the browser's clock to determine retention. Use server-controlled timestamps stored consistently (typically UTC) and test timezone/clock-skew edge cases.

### 4.2. TTL Expiration Does Not Guarantee Scope-Complete Deletion

Redis can expire keys; a NoSQL store can TTL documents; JDBC usually needs an application/job cleanup mechanism. Yet `ChatMemoryRepository` may be only **one data source**.

If TTL deletes messages while a vector index still retains their embeddings, semantic retrieval can continue surfacing old facts. If an object store keeps uploaded images, source data persists. Therefore, maintain an **application-level source of truth for deletion state** to coordinate and verify every store.

## 5. Choosing a Logout Policy with a Decision Table

Before writing a logout callback, decide product behavior:

| Question | Example Answer | Technical Consequence |
| --- | --- | --- |
| Is the conversation tied to an account or guest session? | Account | Do not delete messages on every logout; check permissions on re-login |
| Can the user continue on another device? | Yes | Keep `conversationId` independent of `sessionId` |
| Is there an ephemeral privacy mode? | Yes | Use a dedicated namespace and policy; purge when the session ends |
| Does logout clear history? | Only for temporary guest chats | Delete only conversations bound to that session, not the whole account |
| How long is retention? | As published by product | Store `expiresAt`/policy in business metadata and run a sweeper |
| Are media, vector memory, or audits present? | Yes | Run a multi-store cleanup workflow, not just `ChatMemory.clear` |
| Must some records be retained? | Depends on data type and law | Isolate records that cannot be immediately deleted with separate access and retention controls |

**Safety point:** users must know what the system actually does. If the UI says "Log out" and the product keeps history for the next login, that is expected behavior. Conversely, if the UI says "Permanently delete" while the backend clears only a cookie, expectations are violated.

## 6. Storing Ownership and State at the Application Layer

`ChatMemoryRepository` is built to store conversation messages. Do not assume it includes permission tables, business state, retention deadlines, or cross-store deletion orchestration.

An application-defined record might look like:

```java
import java.time.Instant;

// Illustrative business DTO, NOT a built-in Spring AI class.
record ConversationRecord(
    String conversationId,
    String tenantId,
    String ownerUserId,
    String guestSessionId,
    String status,
    Instant createdAt,
    Instant lastActivityAt,
    Instant expiresAt
) {}
```

A real design should specify:

- `ownerUserId` for authenticated accounts; `guestSessionId` only if the product supports guest chats.
- `tenantId` or namespace for multi-tenant environments, verified by the backend.
- `status` with valid state transitions, never modifiable directly by clients.
- `expiresAt` computed from policy and server time.
- Potentially `version` for optimistic locking or a `deletionJobId` for safe cleanup retries.

**Do not inject this entire record into the prompt.** Owner, session, retention, and deletion fields are orchestration/authorization metadata, not information the model needs to answer questions.

### 6.1. Memory Access Must Always Pass Validation

```mermaid
flowchart TD
    R["Request: question + conversationId"] --> S["Backend: authenticate identity"]
    S --> A{"Authorized for conversationId?"}
    A -->|No| F["Deny access"]
    A -->|Yes| E{"ACTIVE and not expired?"}
    E -->|No| G["Skip history: close or initiate deletion"]
    E -->|Yes| L["ChatClient + Memory Advisor"]
    L <--> M["ChatMemory"]
    M <--> DB[("ChatMemoryRepository")]
    L --> O["Reply / update turn per policy"]
```

Backend checks before calling the Advisor prevent a user from supplying someone else's ID to read memory. However, **checking only at the start is insufficient to stop all races**: if the conversation transitions to `DELETING` while the model is running, you must still block the final write or handle newly produced data per state rules.

## 7. Java Example: Verifying Permissions Before Using Memory Advisor

Configuring `ChatMemory` and `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
            MessageChatMemoryAdvisor.builder(memory).build()
        ).build();
    }
}
```

This assumes a suitable `ChatMemoryRepository` bean exists. The repository may be in-memory for learning or backed by a persistent store to survive restarts; persistence capabilities and builder APIs depend on the Spring AI version and starter configured.

A service should require **an authenticated identity** and verify state:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationChatService {
    private final ChatClient chatClient;
    private final ConversationRegistry registry;

    ConversationChatService(ChatClient chatClient,
                            ConversationRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    String ask(String authenticatedUserId,
               String conversationId,
               String question) {
        registry.requireWritableByOwner(
            authenticatedUserId, conversationId);

        return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Application-designed contract, NOT a Spring AI interface.
interface ConversationRegistry {
    void requireWritableByOwner(String userId, String conversationId);
}
```

`requireWritableByOwner(...)` must verify owner/tenant, `ACTIVE` state, and deadline against a trusted record. `authenticatedUserId` must never be an arbitrary client parameter; controllers obtain it from the server-verified identity. For guest conversations, enforce a separate authorization mechanism tied to a server-bound session/token.

**Scope of this example:** the service verifies before calling the model, but does not yet handle deletions occurring *while* the model runs. Concurrency handling is covered in section 10.

## 8. Controlled Conversation Deletion

`ChatMemory.clear(conversationId)` deletes memory by ID. It is useful, yet **reflects only the scope of memory/repository**. The application may also hold:

| Data Location | Contents | Corresponding Cleanup |
| --- | --- | --- |
| `ChatMemoryRepository` | Messages currently in memory | `ChatMemory.clear(id)` |
| Business transcript store | Turns saved separately for history/auditing | Delete or handle per retention/applicable rules |
| `VectorStore` | Embeddings, chunks, and conversation metadata | Delete by managed ID/metadata and proper permissions |
| Object storage | Uploaded images, audio, video, files | Delete objects or revoke access and apply data lifecycle |
| Cache/Redis | Temporary context/session copies | Invalidate or delete matching keys |
| Logs/traces/backups | Operational traces or snapshots | Minimize upfront; apply retention and system capabilities |

If policies or laws mandate retaining certain data, manage purpose, access control, and expiration separately—never promise "immediate erasure of everything" while mandatory copies remain.

### 8.1. State-Driven Deletion Workflow

```mermaid
sequenceDiagram
    participant U as User
    participant App as Backend
    participant Registry as Conversation Registry
    participant Memory as ChatMemory
    participant Other as Vector/Media/Transcript

    U->>App: Request delete conversation C42
    App->>Registry: Verify owner + transition ACTIVE/CLOSED -> DELETING
    Registry-->>App: Deletion claimed
    App->>Memory: clear(C42)
    App->>Other: Delete related data per policy
    alt All required steps succeed
        App->>Registry: Mark DELETED
    else Any step fails
        App->>Registry: Keep DELETING, record retry needed
    end
    App-->>U: Return appropriate processing status
```

This is the logical flow. Depending on sensitivity and infrastructure capabilities, deletion may not finish within a single HTTP request. APIs should accurately distinguish **deletion accepted** from **all deletion steps completed**.

### 8.2. Java Example for Deletion

```java
import java.time.Clock;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationDeletionService {
    private final ConversationDeletionRegistry registry;
    private final ChatMemory chatMemory;
    private final ExternalConversationData externalData;
    private final Clock clock;

    ConversationDeletionService(ConversationDeletionRegistry registry,
                                ChatMemory chatMemory,
                                ExternalConversationData externalData,
                                Clock clock) {
        this.registry = registry;
        this.chatMemory = chatMemory;
        this.externalData = externalData;
        this.clock = clock;
    }

    void requestDeletion(String authenticatedUserId, String conversationId) {
        // Registry layer must check permissions and transition state atomically.
        boolean claimed = registry.claimDeletionForOwner(
            authenticatedUserId, conversationId, clock.instant());

        if (!claimed) {
            // Registry must distinguish unauthorized, already deleted,
            // and in-progress requests to return the right status.
            return;
        }

        // Simplified example: sequential execution, not a distributed TX.
        // If any step fails, remain DELETING for controlled retries.
        chatMemory.clear(conversationId);
        externalData.deleteAssociatedData(conversationId);
        registry.markDeleted(conversationId, clock.instant());
    }
}

// Contracts below are APPLICATION-designed, not Spring AI APIs.
interface ConversationDeletionRegistry {
    boolean claimDeletionForOwner(
        String ownerId, String conversationId, java.time.Instant now);
    void markDeleted(String conversationId, java.time.Instant now);
}

interface ExternalConversationData {
    void deleteAssociatedData(String conversationId);
}
```

Treat this example as a **responsibility skeleton**, not a complete production deletion service:

- `claimDeletionForOwner(...)` must execute a conditional, authorized state transition—never an unchecked `SELECT` followed by `UPDATE`.
- `deleteAssociatedData(...)` must manage each related store, ideally via idempotent steps and explicit tracking state.
- If execution fails mid-way, the system needs a path to resume from `DELETING`, rather than merely re-calling `requestDeletion(...)` and exiting because `claimed=false`.
- Never attach a JDBC `@Transactional` annotation and assume it covers `ChatMemory`, vector stores, object storage, or model calls outside that transaction.
- When using background jobs/queues for deletion, use an outbox or durable scheduling so `DELETING` records are never orphaned if the app restarts.

## 9. Handling Logout Events in Spring Security Applications

For apps with persistent accounts, **logout handlers usually do not call `chatMemory.clear` for all conversations**. They focus on terminating sessions/tokens and revoking session access; conversations eligible for retention persist per policy.

For **temporary guest conversations** configured to delete on logout, hook a handler into the logout flow to **mark/schedule deletion for conversations owned by that guest session**:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.logout.LogoutHandler;

// Spring Security integration example using application contracts.
final class GuestConversationLogoutHandler implements LogoutHandler {
    private final GuestConversationLifecycle lifecycle;

    GuestConversationLogoutHandler(GuestConversationLifecycle lifecycle) {
        this.lifecycle = lifecycle;
    }

    @Override
    public void logout(HttpServletRequest request,
                       HttpServletResponse response,
                       Authentication authentication) {
        var session = request.getSession(false);
        if (session != null) {
            // Lifecycle acts only on IDs bound to the session by the backend.
            lifecycle.closeGuestConversationsForSession(session.getId());
        }
    }
}

// Application-defined contract, not a Spring Security API.
interface GuestConversationLifecycle {
    void closeGuestConversationsForSession(String serverSessionId);
}
```

In Spring Security, register the handler as supported by your version, such as `http.logout(logout -> logout.addLogoutHandler(handler))`. The snippet assumes the HTTP session serves as the backend lookup key for bound guest chats—**never trust a conversation ID sent by the client in a logout request**.

Implementation notes:

1. The logout flow must genuinely invalidate/revoke the session per security configuration; this handler does not replace Spring Security's logout mechanics.
2. The handler should mark or enqueue durable cleanup rather than blocking the HTTP request waiting on remote stores.
3. With JWTs, SSO, or distributed sessions, logout and token revocation differ from HTTP sessions; apply the matching authentication mechanism.
4. Ending a login session on **one device** must not necessarily delete conversations active on **another device**.
5. Never attach an account-wide memory-wiping handler if policy keeps conversations after logout.

## 10. Race Condition: Deleted History Reappears

This is a critical bug in memory-Advisor systems. Consider two parallel operations:

```text
T1 - Chat request:
  1. Checks C42 is ACTIVE.
  2. Advisor reads ChatMemory(C42).
  3. Model processes for several seconds.

T2 - Delete conversation:
  4. Transitions C42 to DELETING.
  5. ChatMemory.clear(C42) succeeds.
  6. Deletes related media / vectors.

T1 continues:
  7. Model responds.
  8. Advisor writes new U/A to ChatMemory(C42).

Result: C42 was requested to be deleted, yet contains new messages.
```

This is a **race between business state and the memory write path**. Checking permissions/status only at request start cannot prevent step 8. `ChatMemoryRepository` alone does not know the conversation is `DELETING` unless you explicitly coordinate them.

### 10.1. Remediation Strategies

Depending on product guarantees and topology:

- **Serialize per conversation:** route chat turns and deletions through matching synchronization or key-based queues so deletion cannot interleave with a committing turn.
- **Guard writes by state:** check state/version at the commit point so data cannot be written when `DELETING/DELETED`. Because Advisors write automatically, use an appropriate hook/policy or wrapper rather than assuming a controller check suffices.
- **Cancel/reject in-flight turns:** once deletion starts, stop accepting new requests and define how running requests are handled.
- **Post-drain cleanup:** wait for/drain in-flight requests, lock the ID scope, or run a final reconciled cleanup pass leaving zero new records.
- **Tombstone and read checks:** mark deleted in the registry so APIs never read or show remnants, while still physically purging stores per policy—never equate hiding with deletion.

In multi-instance deployments, a single-JVM lock is insufficient; use a cross-instance mechanism that handles mid-operation process crashes.

### 10.2. Deletion API Retries

Delete requests may arrive twice due to client timeouts. A solid API is business-idempotent:

- First call: transitions `ACTIVE` to `DELETING` and schedules cleanup.
- Subsequent calls: return accepted or in-progress status, **without triggering overlapping deletions that corrupt other data**.
- Once finished: report completion matching scope.
- If a cleanup step fails: resume from the incomplete state rather than skipping because state is already `DELETING`.

Data stores vary in how they behave when deleting missing entries; design retries so repeated deletions are harmless.

## 11. Retention Expiration: A Deletion Cron Alone Is Not Enough

A rigorous retention implementation requires two paths:

1. **Direct access path (read/write):** before reading or writing, reject expired conversations even if the cleanup job has not run yet.
2. **Cleanup path (sweeper/worker):** periodically find expired conversations, transition state, and delete data per policy.

Why both? Schedulers can lag, pause, lose connectivity, or restart. Relying solely on a job allows expired conversations to be read between the deadline and the next sweep.

```mermaid
flowchart TD
    REQ["Request to conversation C42"] --> CHECK{"Backend: unexpired, right owner, ACTIVE?"}
    CHECK -->|Yes| CHAT["Use ChatClient + Advisor"]
    CHECK -->|No| DENY["Reject/close per policy"]
    SCHED["Retention sweeper"] --> FIND["Find expired conversations"]
    FIND --> MARK["Conditionally claim DELETING state"]
    MARK --> CLEAN["Clean up memory, media, vectors, cache, transcript"]
    CLEAN --> DONE{"All required steps complete?"}
    DONE -->|Yes| DELETED["Mark DELETED"]
    DONE -->|No| RETRY["Log error and safely retry"]
    RETRY --> CLEAN
```

### 11.1. Fields to Track

| Business Field | Purpose |
| --- | --- |
| `createdAt` | Starting timestamp for absolute expiration if applicable |
| `lastActivityAt` | Computes inactivity deadline if policy uses one |
| `expiresAt` | Timestamp when the conversation may no longer be resumed/read per policy |
| `retentionPolicyId` / version | Identifies which policy was applied |
| `status` | Blocks access and coordinates cleanup |
| `deletionRequestedAt` | Tracks delete requests and processing SLAs |
| `cleanupProgress` | Prevents skipping stores after partial failures |

These field names are suggestions for **application business metadata**. Spring AI `ChatMemoryRepository` does not provide corresponding columns or APIs by default.

### 11.2. Never Use `maxMessages` as Retention

`MessageWindowChatMemory.maxMessages(12)` only caps message count under the memory policy. It neither guarantees data expires after 12 days nor guarantees the repository retains other history. Design retention separately, even when using a database with TTL support.

## 12. When Vector Stores and Multimodal Data Are Involved

A conversation can produce extra records outside the memory repository:

```text
conversation C42
  ├── ChatMemoryRepository: user/assistant messages
  ├── VectorStore: embedded notes or snippets
  ├── Object store: uploaded images, audio, and documents
  ├── Transcript/audit: authorized business records
  └── Cache/session: temporary references or summaries
```

**Vector memory:** if the app saves user preferences to `VectorStore`, attach owner/tenant and provenance for accurate deletion/updates. Deleting one conversation does not necessarily mean deleting **all** account preferences; distinguish memories scoped solely to C42 from memories the user consented to keep independently.

**Media:** a `UserMessage` containing an image may store only metadata or a reference. `ChatMemory.clear(C42)` does not prove image bytes in object storage were removed. The workflow must check object ownership and avoid deleting files still referenced by other valid objects.

**Tool events:** a tool call may trigger side effects (e.g., sending an email or placing an order). Deleting a conversation does not undo executed business actions. Records retained for legal or operational compliance must be governed separately with appropriate access controls and expiration.

### 12.1. Block Leaks Before Physical Deletion Completes

Once `DELETING` is confirmed:

- Stop supplying history to new LLM calls.
- Stop returning vector retrieval results tied to the conversation marked for deletion.
- Revoke media access, signed URLs where possible, and invalid session links.
- Execute physical cleanup per system and track progress.

Hiding data from APIs is a safeguard during deletion; it **does not replace** purging data from stores per policy.

## 13. Privacy, Cost, and Operations

### 13.1. Privacy

Conversation history can contain personal data, internal information, access tokens, or sensitive files. A sound policy requires:

1. Storing data only with a clear purpose and appropriate retention period.
2. Enforcing backend permissions before every `get`/`add`/`clear` or Advisor invocation.
3. Purging related copies within the authorized scope.
4. Redacting or minimizing prompts/history in logs and traces; never creating sensitive copies just for debugging.
5. Using minimal-sensitivity synthetic data in tests; never testing deletion/concurrency on real conversations.
6. Separating "delete one conversation," "delete all account data," and "log out"; each has a distinct scope.

### 13.2. Cost

- **Keeping data too long** inflates database, index, object storage, backup costs, and breach surface.
- **Keeping too little** strips necessary context, forcing users to repeat questions and increasing model calls.
- **Long windows** inflate tokens when memory Advisors prepend history to prompts; unrelated directly to retention deadlines.
- **Multi-store cleanup** consumes operations, bandwidth, and queries; batch work, rate-limit load, and monitor progress.
- **Embeddings and derived extracts** also require lifecycle policies; deleting source messages while leaving vector indexes creates unnecessary cost and risk.

The goal is neither always deleting earliest nor keeping longest, but **honoring user commitments, business needs, and applicable limits**.

### 13.3. Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Count of `ACTIVE/CLOSED/DELETING` conversations | Tracks backlog and workflow health |
| Time from deadline/delete request to completion | Checks retention/deletion SLOs |
| Failed cleanup tasks and retry counts | Detects out-of-sync stores |
| Requests blocked for expiration/unauthorized access | Monitors data boundaries |
| Messages remaining after `clear` in tests | Verifies memory layer |
| Growth/size of media and vector indexes | Controls cost and leftover copies |
| In-flight turns at deletion time | Evaluates post-cleanup rewrite risk |

Prefer metrics free of sensitive payloads; if logging IDs for tracing, apply proper protection and retention limits.

## 14. Common Mistakes

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Logout wipes all saved user history | Equating session with conversation or calling `clear` indiscriminately | Decouple logout policy from conversation retention |
| Re-login fails to remember chat | Using session ID as conversation ID or RAM-only repository | Use durable owner-scoped conversation IDs; verify repository |
| User B reads A's history | Backend skips owner/tenant checks or uses shared ID | Enforce ACLs before Advisor and memory; test cross-account access |
| Expired conversations remain accessible | Relying only on cron cleanup without blocking read/write paths | Verify `expiresAt` and status on every request |
| `clear` succeeds, yet data still surfaces in RAG | Vector index not purged or permissions not revoked | Synchronize cleanup and retrieval filters |
| Image deleted, yet URL remains accessible | Unmanaged object lifecycle/permissions | Revoke access and delete objects per policy |
| Messages reappear right after deletion | In-flight LLM request writes back after `clear` | Block writes via state/version; coordinate in-flight turns and cleanup |
| Two delete requests error or delete wrong items | Missing idempotency or unguarded delete state | Atomically claim `DELETING`; make cleanup steps idempotent |
| "Closed" conversation still accepts new turns | Changed only UI state without server enforcement | Enforce `ACTIVE` on backend and commit path |
| TTL purges data earlier than promised | Backend TTL misaligned with retention | Separate timeouts, TTLs, and retention; test failover |
| Backups retain data past expiration | Backup/restore lifecycle has separate retention | Disclose and operate backup lifecycles accurately |
| Deleting one conversation wipes shared preferences | Missing provenance/owner scoping on memories | Tag provenance and deletion scope on vector memories |

## 15. Five Hands-On Labs

### Lab A — Separating Sessions from Conversations

Create account A with two conversations C1/C2. Log A in on session S1, send several turns to C1, log out, then log in on S2. Verify S1 can no longer call the API, while S2 accesses C1/C2 per policy. Then have account B attempt to read C1's history.

**Passing criteria:** login session rights are decoupled from conversation lifecycle, and B is rejected before accessing memory.

### Lab B — Guest Policy and Logout

Create a guest conversation bound to a backend session. Upon logout, mark the conversation `CLOSED` or `DELETING` per policy. Attempt to reopen it from a new unauthorized session.

**Passing criteria:** zero history leaks from an ended guest session; cleanup resumes reliably after a system restart.

### Lab C — Inactivity and Retention

Inject a mock `Clock` into the service. Set `createdAt`, `lastActivityAt`, and `expiresAt` for two conversations: one valid and one expired. Disable the scheduler and attempt direct reads/writes via the API.

**Passing criteria:** the expired conversation is blocked even before the cleanup job runs. Enable the job and verify it transitions state and cleans up the exact scope.

### Lab D — Race Between Chat and Deletion

In a test environment, use a fake `ChatModel` that pauses to keep T1 in flight; have T2 request deletion on the same conversation ID. Once T2 begins deletion, let T1 finish and inspect `ChatMemory.get(id)` plus registry state.

**Passing criteria:** no new messages appear after deletion finishes, and any new request for the deleted ID is blocked. If the setup does not guarantee this yet, implement locking/versioning or in-flight draining to fix it.

### Lab E — Deleting Across Memory, Vectors, and Media

Create a conversation with messages, an embedding sourced from C1, and a sample image in object storage. Request deletion of C1 and simulate a failure during vector deletion. Verify C1 stays `DELETING`, blocks access, retries cleanup, and only then transitions to `DELETED`.

**Passing criteria:** state is verifiable per store, partial failures recover cleanly, and content from other conversations is untouched.

## 16. Review Questions

1. Why should `userId`, `sessionId`, and `conversationId` not share the same value?
2. Under what circumstances should logout preserve conversations, and when should it trigger deletion?
3. Why is an unguessable conversation ID not an authorization mechanism?
4. How does `CLOSED` differ from `DELETING`, and why must new chat turns be rejected in `DELETING`?
5. How do session timeout, inactivity timeout, TTL, retention, and `maxMessages` differ?
6. Why must a delayed scheduler never permit reading an expired conversation?
7. Is `ChatMemory.clear(id)` sufficient to delete uploaded images and `VectorStore` memories?
8. How can an in-flight LLM request recreate messages after `clear`?
9. When multi-store deletion partially fails, which state enables safe retries without reopening access?
10. Why should logging out on one device not necessarily delete conversations actively used on another device?
11. Why does deleting one conversation not necessarily erase all long-term user preferences?
12. What must be verified when migrating a repository from RAM to JDBC/NoSQL to retain history across restarts?
13. How do you measure deletion completion times without logging sensitive chat content?

**Remember:** **logout is an authentication event**, whereas **closing, expiring, and deleting a conversation are data-lifecycle policies**. With Spring AI, `conversationId` selects history for `ChatMemory` and Advisors, while its access rights and state must be controlled by the backend. Separate sessions from conversations, reject reads immediately upon expiration or deletion, coordinate in-flight requests, use retryable deletion workflows across `ChatMemoryRepository`, `VectorStore`, and media stores, and enforce retention and cost tracking aligned with product commitments.
