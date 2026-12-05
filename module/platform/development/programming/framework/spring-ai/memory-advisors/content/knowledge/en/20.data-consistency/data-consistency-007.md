# Designing Request IDs to Support Safe Retry Handling

> **Chapter:** Data Consistency  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Learning Scope:** Managing conversation context with `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, message windows, and semantic memory `VectorStore`; designing request IDs (`requestId`) to control retries, authorization, cost, and consistency.  
> **Practical API Line:** Spring AI **2.0.x**, Java **17+**, Spring Boot, with PostgreSQL persistence examples. Legacy Chat Memory APIs are marked deprecated as of Spring AI 2.1.0; see Section 19.

## 1. Real-World Problem: The User Asked Once, the System Recorded Twice

A learner clicks Send on a question:

```text
USER: "Please summarize the ChatMemoryRepository section I just studied."
```

The backend calls the model and the model processes the question, yet the HTTP connection drops before the browser receives the answer. The browser retries automatically. If the application cannot tell that this is **the same business request**, it may:

- Call the model **a second time**, incurring extra tokens and cost.
- Write two `UserMessage`s with identical text into `MessageWindowChatMemory`.
- Write two different `AssistantMessage`s because LLM outputs are non-deterministic.
- Evict older turns prematurely because `maxMessages` fills up with duplicates.
- Insert two vector documents into `VectorStore`, duplicating semantic memory.
- Trigger external side-effecting tools (scheduling, sending email, creating tickets) **twice**.

A user may also intentionally ask the same question at **two different times**. Therefore, you cannot use message text alone as a unique key to merge two requests.

**System requirement:** when the same *logical request* is resent, the backend must recognize it, avoid processing it concurrently as two independent turns, and either return the completed result or accurately report an unfinished state.

**This is not a built-in feature of `ChatMemory.CONVERSATION_ID`.** A conversation ID groups *different turns* into one thread; a request ID identifies one logical turn and its attempts.

## 2. Three IDs with Distinct Roles

| ID | Scope and Lifecycle | Example | Purpose |
| --- | --- | --- | --- |
| `conversationId` | Spans multiple turns in one thread | `conv-5f8a...` | Selects memory/history per conversation; passed to `ChatMemory.CONVERSATION_ID` |
| `requestId` (idempotency key / turn ID) | Stable across **all retries of one logical turn** | `req-7a14...` | Detects duplicate requests; tracks state and replays results |
| `attemptId` | Changes on **each execution** / provider call | `attempt-003` | Distinguishes attempts, measures failures and cost; never used to deduplicate retries |

Example:

```text
conversationId = C123
  requestId = R01: asks "What is ChatMemory?"
       attemptId = A01 (timeout)
       attemptId = A02 (retry if policy allows)
  requestId = R02: asks "What about ChatMemoryRepository?"
       attemptId = A03 (succeeded)
  requestId = R03: user INTENTIONALLY asks "What is ChatMemory?" again
       attemptId = A04
```

`R01` and `R03` have **identical content yet are two distinct turns**. Conversely, `A01` and `A02` are two attempts of the **same R01**. Relying solely on the question string or conversation ID misclassifies them.

### 2.1. Who Issues the Request ID?

Two valid designs exist:

1. **The frontend generates a random UUID** when the user triggers a send action and reuses that UUID for automatic retries. The backend validates format, enforces scope, and persists constraints; the ID grants no permissions.
2. **The backend issues a turn ID** before processing starts and sends it to the client; on connection failure, the client reuses that ID. This requires an endpoint or handshake to mint the ID before calling the model.

The invariant is **same logical turn → same `requestId`**, whereas an intentional new turn → new request ID. Never generate a fresh UUID inside each retry handler, and never reuse one fixed UUID across an entire conversation.

Suppose the client sends a header:

```http
POST /api/chat/threads/thread-42/turns HTTP/1.1
Idempotency-Key: 8ca3ca98-ef4a-451b-b075-e6af7208a57d
Content-Type: application/json

{"message":"What am I learning?"}
```

The `Idempotency-Key` header is an **application HTTP convention**, not a parameter Spring AI automatically reads. Your service must inspect and enforce it with its own database/transactions; `ChatClient` does not deduplicate merely because the header is present.

## 3. What Does "Idempotent" Mean in an LLM-Calling System?

An operation is **business-idempotent** if executing the same logical request multiple times produces no extra external side effects beyond the permitted outcome of the first execution.

For a `ChatClient` API, distinguish these guarantee levels:

| Guarantee Level | Example | When Can It Be Promised? |
| --- | --- | --- |
| **At-most-one active execution** | Two HTTP requests with the same ID never call the model concurrently | With an atomic claim lock on the request ID |
| **Replay of successful result** | Post-success retry returns the saved answer without calling the model | With a durable result store and scope/fingerprint checks |
| **Exactly-once turn write in internal DB** | Never two `turn` rows for one request ID | With a UNIQUE constraint and transaction writing state + turn data |
| **System-wide exactly-once** | Never calling external model/tools twice despite crashes/networks | **Cannot be inferred** from internal DB transactions; requires idempotency in external systems or reconciliation |
| **No lost turns under retries** | Two different requests in one thread stay ordered | Requires per-`conversationId` coordination, not just request-ID locking |

Crucially, the model may **have already generated an answer** while the backend missed it due to a timeout; there is no way to prove from an exception alone that the model never ran. A retry may invoke the provider again and incur a second charge. With tool calling, external side effects may have happened before the error occurred.

**Practical goal:** establish a clear idempotency boundary at the application layer, only report provable states, and handle **unknown-outcome** states explicitly.

## 4. Lifecycle of a Turn with an Idempotency Key

Each request ID can be tracked with a state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING: INSERT claim (did not exist)
    PENDING --> SUCCEEDED: commit result + state
    PENDING --> FAILED_FINAL: permanent input/policy error
    PENDING --> IN_DOUBT: timeout / post-side-effect error / worker crash
    IN_DOUBT --> PENDING: reconciliation + fenced retry
    IN_DOUBT --> SUCCEEDED: committed result found
    IN_DOUBT --> FAILED_FINAL: verified cannot complete
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

| State | When a Duplicate Request Arrives | Illustrative API Response |
| --- | --- | --- |
| **Key absent** | Atomic claim; only one caller becomes owner | Proceed with processing |
| `PENDING` with active lease | Do not call model again | `202 Accepted` or `409 Conflict` with `Retry-After` |
| `SUCCEEDED` | Return the **saved result** | `200 OK`, same `requestId` and answer |
| `FAILED_FINAL` | Return same error / prompt to fix input | Appropriate 4xx or domain error state |
| `IN_DOUBT` | Never blindly retry with unknown external side effects | `202`, investigate / reconcile |
| Same key, **different payload** | **Reject**; never reuse old record for new request | `409 Conflict` |

This is a **recommended application state machine**, not a built-in Spring AI enum. Choosing HTTP `202` vs. `409` for an in-flight request is an API design decision; keep it consistent and document it for clients.

### 4.1. Two Concurrent Requests Flow

```mermaid
sequenceDiagram
    participant C1 as HTTP request #1
    participant C2 as Retry #2
    participant DB as Idempotency DB
    participant AI as ChatClient / Model
    C1->>DB: claim(tenant, requestId, fingerprint)
    DB-->>C1: OWNER + fencing token 1
    C2->>DB: claim(same tenant, requestId)
    DB-->>C2: PENDING (not owner)
    C2-->>C2: Return 202, do not call model
    C1->>AI: call(model)
    AI-->>C1: answer
    C1->>DB: completeIfOwner(token=1, answer)
    DB-->>C1: SUCCEEDED
    C1-->>C1: HTTP 200
    Note over C2: Subsequent retries read the saved answer
```

**Do not do:** a separate `SELECT` checking the key does not exist followed by `INSERT` without a UNIQUE constraint / atomic insert. Both requests can observe "absent" and both call the model.

## 5. Scoping the Idempotency Key Properly

Never key solely by raw `requestId` and let all users share one table without authorization checks. Two common options exist:

- Key by `(tenantId, requestId)`. Turn IDs must be unique within a tenant; reusing an old key on another conversation returns a **conflict** due to differing fingerprints. Easy to enforce that one ID represents **one action**.
- Key by `(tenantId, conversationId, requestId)`. IDs may repeat across conversations, though full scope checks are required on every read/write. Fits APIs issuing per-thread sequential IDs.

In this lesson, we choose **`PRIMARY KEY (tenant_id, request_id)`** and include `conversation_id` in the fingerprint. Never use `PRIMARY KEY (request_id)` if client-generated IDs lack global uniqueness guarantees; never serve one tenant's cached answer to another.

### 5.1. Fingerprinting the Request Payload

If a client reuses a request ID while changing the question, model, tool permissions, or conversation ID, it is **not the same operation**. Store a fingerprint computed over business-significant parameters:

```text
fingerprint = HMAC-SHA256(serverSecret, canonical(
  tenantId,
  authenticatedUserId,
  conversationId,
  question,
  modelPolicyVersion,
  allowedToolScope,
  relevantOptions
))
```

**This is a design formula, not a Spring AI API.** Use a server-secret HMAC to reduce brute-force guessing of short questions from hashes; never log canonical payloads or fingerprints alongside guessable hints. `canonical(...)` needs deterministic encoding, schema versioning, and stable serialization—independent of JSON key ordering, locale, or incidental whitespace.

**Not every config knob must enter the fingerprint.** Include fields that change operation semantics, document the API contract, and specify what happens if config/model versions roll during retries. `requestId` alone never replaces fingerprinting.

### 5.2. Enforce Authorization Before Exposing Cached Results

Keep this order:

1. Authenticate user/tenant.
2. Verify user is permitted to access `threadId`; resolve the **canonical conversation ID** on the backend.
3. Validate request ID and input; compute fingerprint per policy.
4. Claim/lookup record within the verified scope.
5. Return cached answers only if **owner, conversation, and fingerprint** match.

Never disclose whether a request ID exists, its status, or its answer just because the caller knows a UUID. UUIDs prevent collisions—**they are not authorization tokens**.

## 6. Durable State Table: Let the Database Arbitrate

A single-JVM `ConcurrentHashMap` can prototype the idea but fails across multiple instances or restarts. Use a **store with a UNIQUE constraint and atomic claim operation**. PostgreSQL example:

```sql
-- Illustrative business schema, NOT a built-in Spring AI table.
CREATE TABLE chat_turn_claim (
    tenant_id        VARCHAR(128) NOT NULL,
    request_id       UUID NOT NULL,
    user_id          VARCHAR(128) NOT NULL,
    conversation_id  VARCHAR(256) NOT NULL,
    payload_hmac     CHAR(64) NOT NULL,
    state            VARCHAR(32) NOT NULL,
    owner_token      UUID,
    fence            BIGINT NOT NULL DEFAULT 1,
    lease_until      TIMESTAMPTZ,
    answer_ciphertext BYTEA,
    error_code       VARCHAR(80),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, request_id),
    CHECK (state IN (
        'PENDING', 'SUCCEEDED', 'FAILED_FINAL', 'IN_DOUBT'))
);

CREATE INDEX idx_chat_claim_conversation
    ON chat_turn_claim (tenant_id, conversation_id, created_at);
```

**Design rationale:**

- `PRIMARY KEY (tenant_id, request_id)` arbitrates **who won the claim**. Never rely on in-memory `if (!exists) insert` checks.
- `conversation_id`/`user_id`/`payload_hmac` catch keys reused in the wrong scope or with altered content.
- `owner_token` and `fence` reject late completions from an evicted worker after ownership transferred.
- `lease_until` flags seemingly abandoned requests for inspection/reconciliation. **Lease expiry does not prove the provider never processed the request.**
- `answer_ciphertext` represents encrypted stored results; alternatively, store a reference ID pointing to an access-controlled result store.
- `error_code` should be a short allow-listed code, never raw exceptions containing prompts or tool arguments.
- `created_at` and `updated_at` aid retention and monitoring; do not use them as the sole conversation ordering key.

For sensitive applications, manage encryption keys, retention periods, backup purging, and table ACLs. Because the idempotency table may hold cached answers, it **contains personal data**, not harmless operational logs.

### 6.1. Atomic Claim with `INSERT ... ON CONFLICT`

```sql
-- Run in a short transaction; ownerToken is server-generated.
INSERT INTO chat_turn_claim (
    tenant_id, request_id, user_id, conversation_id,
    payload_hmac, state, owner_token, lease_until
)
VALUES (
    :tenantId, :requestId, :userId, :conversationId,
    :payloadHmac, 'PENDING', :ownerToken,
    now() + interval '90 seconds'
)
ON CONFLICT (tenant_id, request_id) DO NOTHING
RETURNING tenant_id, request_id, fence, owner_token;
```

If `RETURNING` yields one row, the caller **won the new claim**. If it returns zero rows, read the existing state in **a subsequent statement** and verify owner/scope/fingerprint:

```sql
SELECT user_id, conversation_id, payload_hmac,
       state, fence, owner_token, lease_until,
       answer_ciphertext, error_code
FROM chat_turn_claim
WHERE tenant_id = :tenantId AND request_id = :requestId;
```

Under PostgreSQL `READ COMMITTED`, if the insert conflicts with a concurrent committing transaction, a `SELECT` **after the insert completes** sees the fresh statement snapshot. Handle transaction/deadlock retries cleanly, and do not assume `SELECT` always finds a row if concurrent deletion/retention runs.

**Never:** see `INSERT ... DO NOTHING` return nothing and still proceed to call the model. Failing to win the claim means the caller **is not the owner**.

### 6.2. Commit Success Only While Still Owner

```sql
UPDATE chat_turn_claim
SET state = 'SUCCEEDED',
    answer_ciphertext = :encryptedAnswer,
    owner_token = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE tenant_id = :tenantId
  AND request_id = :requestId
  AND state = 'PENDING'
  AND owner_token = :ownerToken
  AND fence = :fence
RETURNING request_id;
```

If zero rows are updated, the worker **must not report the result as committed**. Ownership may have been revoked, another path may have completed the request, or scope may no longer match; re-read and reconcile.

**Important:** this update only proves the claim table updated. If memory, full transcripts, vector indexes, or external tools live in other stores, updating the claim **does not imply every side effect committed**.

### 6.3. Why Not Hold One Database Transaction Across the Model Call?

An LLM call can take several seconds or longer. Holding `SELECT ... FOR UPDATE` / an open transaction across that interval ties up locks and DB connections, causing contention or DB timeouts.

Prefer:

1. Short transaction to **claim** the request.
2. Call model/tools **outside any DB transaction**, with timeouts and budgets.
3. Short transaction to **commit** the result if the fence is still valid.
4. Recovery/reconciliation if the process dies between steps.

If the system requires sequential turns within a conversation, use a **per-conversation queue** or fenced lease in the coordination layer; never assume claiming by `requestId` orders distinct requests in the same `conversationId`.

## 7. Sample Java Service: Blocking Duplicates at the ChatClient Boundary

A safe API separates **authorization**, **idempotency store**, **fingerprinting**, and **model invocation**. The example below is a **service wired to domain ports/interfaces**; provide PostgreSQL implementations for those ports.

```java
package com.example.learning.consistency;

import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

record VerifiedPrincipal(String tenantId, String userId) {}

interface ConversationAccess {
    // Verify ownership and return backend-resolved canonical conversation ID.
    String requireOwner(VerifiedPrincipal principal, UUID threadId);
}

interface RequestFingerprint {
    // HMAC of canonical payload; never return or log raw prompts.
    String fingerprint(
            VerifiedPrincipal principal, String conversationId,
            String question);
}

enum ClaimType {
    OWNER, PENDING, SUCCEEDED, IN_DOUBT, FAILED_FINAL, CONFLICT
}

record ClaimDecision(
        ClaimType type, UUID ownerToken, long fence,
        String cachedAnswer) {}

interface TurnClaimStore {
    // Atomically INSERT UNIQUE, verifying owner/scope/fingerprint.
    ClaimDecision claim(
            VerifiedPrincipal principal, UUID requestId,
            String conversationId, String fingerprint);

    // Commit/replay must use the same key and fencing token.
    boolean completeIfOwner(
            VerifiedPrincipal principal, UUID requestId,
            UUID ownerToken, long fence, String answer);

    // Never guess rollback when model/DB outcomes are uncertain.
    void markInDoubtIfOwner(
            VerifiedPrincipal principal, UUID requestId,
            UUID ownerToken, long fence, String errorCode);
}

enum ReplyStatus { COMPLETED, IN_PROGRESS, UNCERTAIN, REJECTED }

record AskReply(
        ReplyStatus status, String answer, boolean replayed) {}

@Service
public final class IdempotentChatService {

    private final ConversationAccess access;
    private final RequestFingerprint fingerprint;
    private final TurnClaimStore claims;
    private final ChatClient chatClient;

    public IdempotentChatService(
            ConversationAccess access,
            RequestFingerprint fingerprint,
            TurnClaimStore claims,
            ChatClient chatClient) {
        this.access = access;
        this.fingerprint = fingerprint;
        this.claims = claims;
        this.chatClient = chatClient;
    }

    public AskReply ask(
            VerifiedPrincipal principal, UUID threadId,
            UUID requestId, String question) {

        if (principal == null || threadId == null || requestId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }

        // Check permissions BEFORE looking up idempotency records.
        String conversationId = access.requireOwner(principal, threadId);
        String payloadHmac = fingerprint.fingerprint(
                principal, conversationId, question);

        ClaimDecision decision = claims.claim(
                principal, requestId, conversationId, payloadHmac);

        return switch (decision.type()) {
            case SUCCEEDED ->
                    new AskReply(ReplyStatus.COMPLETED,
                            decision.cachedAnswer(), true);
            case PENDING ->
                    new AskReply(ReplyStatus.IN_PROGRESS, null, false);
            case IN_DOUBT ->
                    new AskReply(ReplyStatus.UNCERTAIN, null, false);
            case FAILED_FINAL, CONFLICT ->
                    new AskReply(ReplyStatus.REJECTED, null, false);
            case OWNER -> generateAndComplete(
                    principal, conversationId, requestId,
                    question, decision);
        };
    }

    private AskReply generateAndComplete(
            VerifiedPrincipal principal, String conversationId,
            UUID requestId, String question, ClaimDecision decision) {

        try {
            String answer = chatClient.prompt()
                    .user(question)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            if (answer == null || answer.isBlank()) {
                claims.markInDoubtIfOwner(principal, requestId,
                        decision.ownerToken(), decision.fence(),
                        "EMPTY_ANSWER");
                return new AskReply(ReplyStatus.UNCERTAIN, null, false);
            }

            boolean committed = claims.completeIfOwner(
                    principal, requestId, decision.ownerToken(),
                    decision.fence(), answer);

            if (!committed) {
                // Never return an answer uncommitted to the claim store.
                return new AskReply(ReplyStatus.UNCERTAIN, null, false);
            }
            return new AskReply(ReplyStatus.COMPLETED, answer, false);
        }
        catch (RuntimeException error) {
            claims.markInDoubtIfOwner(principal, requestId,
                    decision.ownerToken(), decision.fence(),
                    "MODEL_OR_MEMORY_FAILURE");
            return new AskReply(ReplyStatus.UNCERTAIN, null, false);
        }
    }
}
```

### 7.1. What Exactly Does This Service Guarantee?

**If `TurnClaimStore` genuinely enforces UNIQUE/transactions/fencing**, this service prevents two HTTP calls with the same request ID from **concurrently entering the model**. While a `SUCCEEDED` claim exists, retries receive the saved answer without calling the model.

However, this code **does not guarantee "memory holds only one USER and one ASSISTANT"** because `MessageChatMemoryAdvisor` may still **write USER in `before()`** before the model returns. If the model errors, memory may already be mutated. `answer.isBlank()` is also checked **after** the Advisor may have written output.

Moreover, if the model answered and wrote memory yet the claim update failed, the service returns `UNCERTAIN`. A retry must not treat that as a brand-new turn; reconcile using the authoritative state store and the retry rules in Section 10.

**Never call `claims.markInDoubtIfOwner` blindly inside catch if that method itself just threw**: handle claim-persistence failures via safe event logs, standardized error codes, and recovery workflows. This pattern clarifies boundaries; production requires policies for DB errors, timeouts, and provider exceptions.

### 7.2. Mapping `AskReply` to HTTP

```text
COMPLETED + replayed=false → 200/201 + answer + requestId
COMPLETED + replayed=true  → 200 + cached answer + requestId
IN_PROGRESS                → 202 + requestId + Retry-After
UNCERTAIN                  → 202 + requestId + investigating status
REJECTED due to payload mismatch → 409 Conflict
REJECTED due to bad input       → 400/422 (per API contract)
```

These are mapping suggestions, **not HTTP statuses generated by Spring AI**. Never treat `500` as a signal to "mint a new requestId": doing so causes clients to duplicate side effects.

## 8. Binding Request State to Conversation Turn Data

If the product must prove a turn **was persisted exactly once** in the application database, maintain a `chat_turn` table as the canonical source of truth:

```sql
CREATE TABLE chat_turn (
    tenant_id         VARCHAR(128) NOT NULL,
    conversation_id   VARCHAR(256) NOT NULL,
    request_id        UUID NOT NULL,
    turn_sequence     BIGINT NOT NULL,
    user_payload      BYTEA NOT NULL,
    assistant_payload BYTEA NOT NULL,
    committed_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, conversation_id, request_id),
    UNIQUE (tenant_id, conversation_id, turn_sequence)
);
```

`user_payload` and `assistant_payload` are encrypted/serialized representations of the application's messages—**not necessarily plain text only**. Tools/media require a richer event schema; this two-payload table illustrates a **completed text-only turn**.

Within the **same database transaction**, you can:

```sql
BEGIN;

-- Lock the thread row to allocate monotonically ordered turn_sequence.
SELECT next_sequence
FROM chat_conversation
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
FOR UPDATE;

-- chat_conversation table must be created and maintained separately.
-- INSERT only if absent; unique constraint blocks duplicate requestId writes.
INSERT INTO chat_turn (
    tenant_id, conversation_id, request_id,
    turn_sequence, user_payload, assistant_payload
) VALUES (
    :tenantId, :conversationId, :requestId,
    :sequence, :encryptedQuestion, :encryptedAnswer
)
ON CONFLICT (tenant_id, conversation_id, request_id) DO NOTHING;

-- Increment next_sequence ONLY if INSERT actually created a new turn.
-- In the same transaction, transition claim to SUCCEEDED
-- while requestId/ownerToken/fence remain valid.

COMMIT;
```

This is a **transaction blueprint**, not a complete stored procedure: `chat_conversation`, `next_sequence`, inserted-row checks, claim updates, and conflict handling must be implemented concretely. Never increment the sequence when an insert is ignored as a duplicate. Never hold the thread lock across the entire model generation time.

**Benefit:** `chat_turn` and claim state commit **atomically when sharing one DB/transaction**. However, if `MessageChatMemoryAdvisor` writes to a **separate** `ChatMemoryRepository`, or a Vector Store/index updates outside the transaction, those side effects still need separate coordination.

### 8.1. Memory as a Read Model, Turn Log as Source of Truth

A stronger design for products needing retries and auditing:

```mermaid
flowchart LR
    HTTP["HTTP + requestId"] --> AUTH["Auth + ownership"]
    AUTH --> CLAIM["Unique request claim"]
    CLAIM --> MODEL["ChatModel/ChatClient<br/>no auto memory write on this path"]
    MODEL --> TX["DB transaction:<br/>chat_turn + claim + outbox"]
    TX --> HISTORY[("Turn log<br/>source of truth")]
    TX --> OUTBOX[("Outbox")]
    OUTBOX --> PROJECT["Idempotent projector"]
    PROJECT --> WINDOW["ChatMemory window"]
    PROJECT --> VECTOR["VectorStore memory if permitted"]
```

In this model:

- **Canonical turn log** carries unique `requestId` and `turn_sequence`. A turn commits only once the response satisfies business validation.
- `ChatMemory` is a **projection** used to build prompts, not the primary ledger; it can be rebuilt from valid turns after restarts.
- `VectorStore` is another semantic projection with deterministic IDs per event/document and scoped deletion support.
- `Outbox` commits in the same transaction as `chat_turn`, then workers update projections via **idempotent upserts**. On crash, events replay without duplicating memory or vectors.

To control commits like this diagram, **do not attach `MessageChatMemoryAdvisor` to that model-call path**, because the default Advisor writes memory before/after the model on its own lifecycle. Call `ChatModel` with prompts assembled from verified history, or customize `ChatClient` without the auto-writing memory Advisor on that route. With tools, RAG, and streaming, preserve workflow and message types carefully rather than swapping a single call line.

## 9. Two Levels of Coordination: Per Request and Per Conversation

A request ID only deduplicates **attempts of the same turn**. It does not order **two distinct turns** in the same conversation.

```text
Same conversation C:
R1: "I want to learn JDBC."            (slow model)
R2: "Switch to Spring AI."             (fast model)

R2 finishes before R1.
If written in completion order: [R2, R1]
Next turn's model may think JDBC was the latest choice.
```

Spring AI 2.0.x's `ChatMemoryRepository.saveAll(conversationId, messages)` has **full-snapshot replacement** semantics. `MessageWindowChatMemory.add` reads history, appends messages, trims the window, and writes back. Two requests with **different request IDs** on the same conversation can still race:

```mermaid
sequenceDiagram
    participant A as R1
    participant B as R2
    participant M as Memory repository
    A->>M: get(C) -> [U0,A0]
    B->>M: get(C) -> [U0,A0]
    A->>M: saveAll([U0,A0,U1,A1])
    B->>M: saveAll([U0,A0,U2,A2])
    Note over M: U1/A1 may be overwritten
```

To prevent this, combine **two layers**:

| Layer | Key | What It Protects |
| --- | --- | --- |
| **Idempotency claim** | `(tenantId, requestId)` | Prevents duplicate execution of the same turn |
| **Conversation sequencing** | `(tenantId, conversationId)` | Prevents losing or reordering distinct turns |

### 9.1. Serialization Approaches

1. **Per-conversation ID queue:** all turns for a conversation go through one ordered partition/consumer or queue; the next turn starts only after the prior turn reaches a clear state. Easiest way to enforce "learner changed mind afterward."
2. **Per-conversation lease + fencing:** acquire turn rights at service entry with an epoch/version incremented on ownership transfer; commits check the fence. Requires lease renewal during long model calls.
3. **Optimistic concurrency:** each turn reads `historyVersion` and commits conditionally on version unchanged; on conflict, rebuild context and decide whether to re-call the model or notify the user. Never assume the old answer stays valid after history changed.
4. **Append-only turn log:** persist events by `turn_sequence` and project memory views from it, avoiding unversioned snapshot overwrites in business flows.

**Note:** a `synchronized` lock on one instance does not protect other Spring Boot instances. A database lock around `saveAll` alone is insufficient if reads and model calls already ran concurrently. Avoid holding a DB transaction open across model calls; prefer well-scoped queues/leases or commit-time version checks.

### 9.2. When the Client Sends Turn R2 Before R1 Finishes

Define the API contract explicitly:

- **Strict sequence:** R2 queues behind R1; the frontend shows "processing previous turn."
- **User cancellation:** user cancels R1, backend marks cancel and blocks late R1 commits; R2 starts from allowed state.
- **Parallel reasoning:** permit concurrent turns as **two branches** or with explicit conflict resolution—never pretend they form a single linear transcript.

No single choice fits every product. For tutors whose context depends heavily on the previous turn, strict sequencing is usually easiest to keep correct.

## 10. Retrying After Timeouts, Crashes, and Unknown States

Retries are never a blind `catch (Exception) { callAgain(); }` loop. Before retrying, determine **which step already finished**.

| Failure Location | What May Have Happened | Risk of Immediate Retry | Safe Decision |
| --- | --- | --- | --- |
| Before claiming request ID | No owner yet | Safe to re-claim | Retry with the **same key** |
| After claim, before model call | `PENDING` remains in DB | Concurrent requests with same key blocked | Reconcile owner/lease, transfer ownership with fence |
| Inside `MessageChatMemoryAdvisor.before()` | USER may already be saved | USER may be duplicated | Inspect memory state and run recovery |
| Model timeout | Provider may have run / billed | Duplicate answers/calls possible | Mark `IN_DOUBT`, limit retries, check provider/tools |
| Model answered, DB write failed | Output in RAM only, no durable receipt | No answer to replay post-crash | Cost-aware retry/recovery per explicit policy |
| Canonical turn saved, HTTP send failed | Turn already committed | Duplicate turn without unique key | Return cached answer from saved turn |
| Memory saved, claim DB update failed | Memory may hold USER/ASSISTANT | Advisor retry could write again | Reconcile by request ID in authoritative store |
| External tool called, network failed | Tool side effect may have occurred | Double booking/payment/email | Tool-specific idempotency key or outcome check |
| Stream sent partial chunks then cancelled | Client saw partial output; memory may differ | Wrong concatenation/duplication | Mark `CANCELLED`/`IN_DOUBT`; never fake completion |
| Thread deleted while retry is running | Stale writer may resurrect deleted data | Violates data-deletion request | `DELETING`/`DELETED` state and commit-time fencing |

### 10.1. An Expired Lease Is Not an Unconditional License to Retry

Suppose worker A holds a lease until 11:00:30 while calling the model. At 11:00:31, worker B sees the lease expired. If B restarts immediately while A is still running, the system triggers **two model calls**.

Better lease/fencing handling:

1. Transition stale claims without heartbeats to `IN_DOUBT` for inspection.
2. Verify whether the **canonical turn result** already persisted; if committed, replay it.
3. When policy permits re-execution, atomically issue a new `ownerToken` and increment `fence`.
4. Reject any late commit from worker A carrying the old fence, even if the provider responds later.
5. If A already ran a non-idempotent external tool, DB fencing **cannot automatically undo that tool**.

Without real heartbeats/leases, **never pick an arbitrary fixed timeout and declare the request definitely failed**. LLMs may legitimately take longer for tool loops or streaming replies.

### 10.2. Which Errors Are Retryable?

With backoff/jitter, you can typically retry transient connection failures, HTTP 429, or 5xx **when** provider/tool contracts and turn state allow. Never retry indefinitely on:

- Authentication / authorization errors.
- Key reused with different payload (`409`).
- Invalid input or schema (`400`/`422`).
- Policy-blocked output where retrying identical input changes nothing.
- External tools whose execution status remains unverified.

Retries increase token/model calls even if only one `chat_turn` ends up in the database. Report cost per **attempt** and business volume per **requestId**.

## 11. Idempotency for Streaming and SSE

Streaming complicates matters because the client may already receive data **before** `SUCCEEDED` commits. Example:

```text
R1: SSE "Hel" -> "lo" -> connection drops
Backend: model may finish afterward
Client reconnects: still requestId=R1
```

Never assume opening a fresh `Flux` with the same prompt "resumes the old stream." With cold publishers, each subscription can re-invoke the model.

### 11.1. Choosing a Reconnect Policy

| Approach | Pros | Trade-Offs |
| --- | --- | --- |
| **No resume support** | Simple to build | Client sees `PENDING` and polls for final answer or error |
| **Replay once `SUCCEEDED`** | Retries receive exact stored answer | Does not replay original chunk cadence |
| **Durable SSE event log** | Resumes via `Last-Event-ID`/cursor | Must persist ordered chunks/events with ACLs, retention, and size caps |
| **Share one in-flight stream in one node** | Reduces duplicate model calls per process | Fails if the process dies or client hits another node |

Example API contract:

```http
POST /api/chat/threads/thread-42/turns
Idempotency-Key: 8ca3ca98-ef4a-451b-b075-e6af7208a57d

{"message":"Please explain ChatClientMessageAggregator"}
```

Server returns `requestId` and a `statusUrl`. Client polls or watches:

```http
GET /api/chat/turns/8ca3ca98-ef4a-451b-b075-e6af7208a57d
```

In production, the GET endpoint must also verify ownership so knowing a UUID never exposes someone else's answer. With SSE event IDs, verify the cursor belongs to that exact `tenant/requestId`; never accept cursors across streams.

### 11.2. Aggregators Do Not Solve Idempotency

`MessageAggregator` and `ChatClientMessageAggregator` combine chunks into final responses at their respective API layers. They do **not** automatically:

- Persist `requestId` in a uniquely constrained database table.
- Prevent two subscriptions from making two model calls.
- Guarantee final callbacks run after stream error/cancel.
- Pass idempotency keys to external tools.
- Commit canonical turns and vector documents in one transaction.

With `MessageChatMemoryAdvisor`, USER may write in `before()` and ASSISTANT after stream aggregation. A mid-stream failure may leave only USER. To avoid duplicating USER on retry, do not merely tack on `doOnError` to the `Flux`; design explicit commit boundaries or reconciliation.

## 12. External Side Effects: Tools, Vector Store, and Outbox

### 12.1. Tool Calling May Need Its Own Key

One request `R1` may invoke several tool steps:

```text
R1 -> searchDocs (read-only)
   -> createStudyPlan (DB write)
   -> sendEmailNotification (external service)
```

Deduplicating `R1` at the HTTP boundary **does not guarantee** `sendEmailNotification` runs only once if a worker crashes and resumes at the wrong point. Side-effecting tools need a **stable operation ID**, e.g. `R1:createStudyPlan:v1`, and tool-level idempotency:

- DB-writing tool: unique key `(tenantId, operationId)` in the same transaction.
- External provider supporting idempotency keys: pass a deterministic operation key and verify the provider's contract.
- Provider lacking idempotency: persist outbox + state, verify outcomes by business IDs/compensation; **never promise exactly-once**.

**Never reuse one key across two different tools.** If `createStudyPlan` and `sendEmail` share a key with a provider scoping keys per namespace, you risk false collisions or untraceable outcomes.

### 12.2. `VectorStoreChatMemoryAdvisor` and Duplicate Embeddings

`VectorStoreChatMemoryAdvisor` persists message text into `VectorStore`. Retrying the whole `ChatClient` call can add near-duplicate documents under **different vector IDs**. Subsequent top-K searches then surface redundant copies, inflating tokens and hurting diversity.

Fix when **self-managing ingestion**:

```text
documentId = stableId(tenantId, conversationId, requestId, messageRole)
metadata = { conversationId, tenantId, requestId, messageType }
```

This is a **design rule**, not how default `VectorStoreChatMemoryAdvisor` assigns document IDs. Idempotent upserts require backend update-by-ID support or controlled delete/insert backed by a ledger and verified behavior. If a turn emits multiple assistant/tool events, include an event index / part ID to avoid collisions.

**Deletion:** `chatMemory.clear(conversationId)` does not automatically purge `VectorStore`. When a request is cancelled or deleted, outbox/projectors must avoid indexing data for conversations in `DELETING`/`DELETED`.

### 12.3. An Outbox Does Not Mean Consumers Run Exactly Once

An outbox worker may process an event and crash before marking `DELIVERED`; the event will be redelivered. Thus **each projection consumer must also be idempotent**:

| Projection | Deduplication Strategy |
| --- | --- |
| Chat history | Unique `(tenantId, requestId, eventIndex)` |
| Memory window | Rebuild from ordered turn log or apply monotonic versions |
| Vector index | Stable document ID + upsert/ledger; deduplicate by event ID |
| Audit event | Unique event ID or idempotent insert |
| External tool | Provider idempotency key or reconciliation |

Never use an outbox to drive a consumer calling `repository.saveAll` on stale snapshots, as a late redelivery can overwrite newer memory state. Each projection needs its own **ordering and version/offset**.

## 13. Privacy and Request ID Lifecycle

Idempotency prevents duplicate work, yet its records still hold user and behavioral data:

- Never embed emails, phone numbers, or raw questions inside `requestId`. Random UUIDs beat human-readable identifiers.
- Never log raw questions, model outputs, tool arguments, post-retrieval prompts, or `ChatClientResponse.context()` just to trace duplicates.
- For fingerprints, use keyed HMACs (or equivalent protection) and encrypt/ACL cached answers; evaluate dictionary-attack risks on short inputs.
- Authorize every `claim`/`getStatus`/`getResult`/`delete` call by tenant/user/thread; never treat a UUID as a bearer token.
- Enforce TTLs/retention on `chat_turn_claim`, cached results, attempt logs, and event buffers. Once TTL expires, **the deduplication guarantee expires too**; never claim infinite deduplication.
- When a user deletes a conversation, purge related claims, turns, stream events, and vectors per policy while blocking late retries from resurrecting data.
- Avoid forwarding user idempotency keys to external provider/tool logs needlessly; generate scoped operation keys when external idempotency is required.

### 13.1. Do Not Purge Records Too Early

If `SUCCEEDED` claims expire after 5 minutes while frontends still retry at 10 minutes, the backend treats the key as new and may re-invoke the model. Set idempotency retention **longer than the practical retry window** and document that window.

If you need longer duplicate detection without retaining full cached answers long-term, keep a **minimal tombstone** `(tenantId, requestId, fingerprint/status/turnRef)` for the appropriate period—bearing in mind tombstones are still user-linked data subject to deletion policies.

### 13.2. Deleting a Conversation While Requests Are In Flight

Once a conversation transitions to `DELETING`, the backend must:

1. Reject new request claims for that conversation.
2. Flag/cancel in-flight requests or invalidate fencing tokens to block **new commits**.
3. Delete chat memory, canonical turn logs, and related vectors per policy.
4. Prevent stale retries carrying known `requestId`s from **recreating** memory post-deletion.
5. Align state with backup/replica retention rather than claiming "instant physical erasure" without evidence.

Clearing only `ChatMemoryRepository` misses cached answers in the idempotency table and semantic memory records.

## 14. Cost and Observability: Count Attempts Separately from Turns

| Metric | Appropriate Breakdown | Question It Answers |
| --- | --- | --- |
| `logical_turns_total` | Final state of `requestId` | How many distinct user turns were submitted? |
| `provider_attempts_total` | Provider/model/error type | How many model calls occurred per turn? |
| `idempotency_replay_total` | Endpoint / tenant group | How many retries were served from cache? |
| `claim_conflict_total` | Conflict reason | Is anyone reusing keys with altered payloads? |
| `in_flight_duplicate_total` | `PENDING` | How many concurrent duplicates were coalesced? |
| `in_doubt_total` and claim age | Recovery queue | Are stuck requests awaiting investigation? |
| `fencing_reject_total` | Worker/operation | Did stale owners attempt late writes? |
| `conversation_version_conflict_total` | Service | Are lost-update races occurring? |
| `memory_message_count` | Role/count, no text | Are duplicate USERs or abnormal evictions happening? |
| `vector_duplicate_event_total` | Projection | Are embeddings being indexed twice? |
| `tokens_input/output` and `llm_cost` | Allowed provider/model/tenant | Are retries driving up cost? |

Never place raw `requestId`/`conversationId` in **high-cardinality labels** across time-series metrics; keep them in access-controlled traces/logs with masking and retention. Report cost per **attempt** and business turns per **requestId**.

In multi-provider setups, also measure tool invocations, Vector Store queries, prompt message counts, and DB/queue latencies. Answering a user once does not mean you only paid once if retries triggered multiple attempts.

## 15. Testing: Proof Must Live in State and Side Effects

With LLMs, asserting that a response contains a phrase does not prove idempotency. A buggy service can call the model **twice** and get identical text both times. Tests must assert:

- Model/provider/tool invocation counts.
- `chat_turn` row counts and claim states.
- Message lists in `ChatMemoryRepository` by role and order.
- Number of vector documents indexed per logical turn.
- Retry behavior for same key, altered payload, altered conversation, and altered tenant.
- Recovery across restarts, network failures, and concurrent arrivals.

### 15.1. Contract Test Matrix

| Test Case | Requests | What to Verify |
| --- | --- | --- |
| New turn | R1, payload P | Only one owner wins claim; model may be called |
| Concurrent retry while running | R1/P twice concurrently | One `OWNER`, one `PENDING`; one model call |
| Retry after success | R1/P while `SUCCEEDED` | Returns exact cached answer; **zero** new model calls |
| Same key, different payload | R1/P then R1/Q | `CONFLICT`; never serves P's answer to Q |
| Same key, different conversation | R1/C1 then R1/C2 | `CONFLICT` under chosen scope |
| Two distinct requests, same thread | R1/C and R2/C | Both succeed; no lost updates or reordering |
| Two tenants | tenantA/R1 and tenantB/R1 | Independent scopes; no leaked answers |
| Same text, different `requestId` | R1/P then R2/P | Two **intentional** turns; never merged |
| Model throws before output | R1/P | `IN_DOUBT` or policy failure state; never faked success |
| DB update fails after model | R1/P generated answer | Never reports "committed" when state is uncertain |
| Crash post-commit before HTTP 200 | R1/P then retry | Serves from canonical store; no second turn |
| Stale lease owner replies late | Owner A fence 1, B fence 2 | A cannot commit; A's output never treated as committed |
| Tool executes then times out | R1 with external tool | Reconciled or tool-idempotent; no duplicate side effects |
| Retry past TTL | R1 after record expires | Behavior matches documented TTL policy |
| Stream completes then reconnects | R1 | Replays saved answer/events; no new model stream |
| Stream cancel/error | R1 | Partial text not treated as final; no duplicate writes |
| Delete thread mid-turn | C enters `DELETING` | Old worker cannot resurrect memory |
| Vector projector replay | Same event twice | Never two vectors for one logical event |

### 15.2. JUnit 5: Contract Test on `TurnClaimStore`

The example below **assumes** a `TurnClaimStore` bean backed by PostgreSQL or an equivalent test store. The interfaces/records are application ports from Section 7, not Spring AI classes:

```java
package com.example.learning.consistency;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TurnClaimStoreContractTest {

    @Autowired TurnClaimStore claims;

    @Test
    void retryReplaysCommittedResponse() {
        VerifiedPrincipal principal =
                new VerifiedPrincipal("tenant-1", "user-1");
        UUID requestId = UUID.randomUUID();
        String conversationId = "test-conv-" + UUID.randomUUID();
        String fingerprint = "test-hmac-1";

        ClaimDecision first = claims.claim(
                principal, requestId, conversationId, fingerprint);
        assertEquals(ClaimType.OWNER, first.type());

        assertTrue(claims.completeIfOwner(
                principal, requestId,
                first.ownerToken(), first.fence(), "Answer A"));

        ClaimDecision retry = claims.claim(
                principal, requestId, conversationId, fingerprint);
        assertEquals(ClaimType.SUCCEEDED, retry.type());
        assertEquals("Answer A", retry.cachedAnswer());
    }

    @Test
    void sameKeyCannotBeReusedWithDifferentPayload() {
        VerifiedPrincipal principal =
                new VerifiedPrincipal("tenant-2", "user-2");
        UUID requestId = UUID.randomUUID();
        String conversationId = "test-conv-" + UUID.randomUUID();

        ClaimDecision original = claims.claim(
                principal, requestId, conversationId, "hash-P");
        assertEquals(ClaimType.OWNER, original.type());

        ClaimDecision changed = claims.claim(
                principal, requestId, conversationId, "hash-Q");
        assertEquals(ClaimType.CONFLICT, changed.type());
    }

    @Test
    void staleOwnerCannotCompleteAfterFencingChange() {
        // Arrange: via admin/test fixture, transfer ownership from fence=1
        // to fence=2 as permitted by recovery policy.
        // Act: call completeIfOwner with the old token/fence.
        // Assert: returns false and newer data is not overwritten.
        // Implement fixture against real TurnClaimStore.
    }
}
```

The first two tests check the **idempotency contract**. The third test is a **test skeleton** without assertions yet: wire a fixture/hook against the real DB to simulate ownership transfer, and do not count it as proving safety until setup and assertions are complete.

### 15.3. Concurrent Claim Test

In an integration test, submit the same `(tenant, requestId, conversationId, fingerprint)` from two threads behind a barrier:

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.*;
import static org.junit.jupiter.api.Assertions.*;

VerifiedPrincipal principal =
        new VerifiedPrincipal("test-tenant", "test-user");
UUID requestId = UUID.randomUUID();
String conversationId = "test-conv-" + UUID.randomUUID();
String payloadHmac = "test-hmac";

ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch start = new CountDownLatch(1);
try {
    Callable<ClaimDecision> call = () -> {
        start.await();
        return claims.claim(
                principal, requestId, conversationId, payloadHmac);
    };
    Future<ClaimDecision> one = pool.submit(call);
    Future<ClaimDecision> two = pool.submit(call);
    start.countDown();

    ClaimDecision a = one.get(10, TimeUnit.SECONDS);
    ClaimDecision b = two.get(10, TimeUnit.SECONDS);

    long owners = List.of(a, b).stream()
            .filter(x -> x.type() == ClaimType.OWNER)
            .count();
    assertEquals(1, owners);
    assertEquals(1, List.of(a, b).stream()
            .filter(x -> x.type() == ClaimType.PENDING)
            .count());
}
finally {
    pool.shutdownNow();
}
```

Place this inside a `@Test` method backed by a **real database and unique constraint**. Run repeatedly, scale up thread counts, and test across **two instances** to expose races; a single passing run never proves absence of bugs across all schedules. The 10-second bound is a **test timeout**, not a production provider SLA.

### 15.4. Testing ChatMemory and Persistent Storage

With default `MessageChatMemoryAdvisor`, verify separately:

1. Model call succeeds and `requestId` R1 reaches `SUCCEEDED`; retrying R1 replays cleanly and **never re-enters the Advisor**.
2. Model throws after `before()`: inspect `ChatMemory.get(conversationId)` to observe saved USER and verify recovery policy.
3. Two **distinct** `requestId`s on one conversation: test sequential/optimistic-version rules, not just request-ID uniqueness.
4. With a persistent repository, restart the app between turns and between claim/model/commit; verify state survives.
5. With `VectorStoreChatMemoryAdvisor`, assert document counts via **authoritative event IDs/metadata**, not purely `similaritySearch(topK)`.

Unit tests with fake models verify call counts; SQL/NoSQL integration tests verify transactions, ordering, and consistency; real Vector Store tests verify metadata filters, IDs, and deletion.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `conversationId` as idempotency key | Distinct turns collapse into one | Issue a dedicated `requestId` per logical turn |
| Minting a new `requestId` on every retry | Duplicates go undetected | Keep the exact same key across all attempts of one turn |
| Hashing raw question text as `requestId` | Two intentional identical questions merge | Random `requestId` + fingerprint to catch payload changes |
| Using only a local `ConcurrentHashMap` | Two nodes can run the model simultaneously | Atomic claim in a shared store |
| `SELECT NOT EXISTS` followed by `INSERT` | Race between two concurrent requests | UNIQUE constraint + atomic `INSERT`/compare |
| Skipping fingerprint/scope comparison | Old key replays cached answer for wrong request | Check tenant, user, conversation, and payload |
| Treating timeout as "model never ran" | Retries duplicate cost and side effects | `IN_DOUBT` state and reconciliation |
| Assuming `ChatMemory.CONVERSATION_ID` deduplicates | USER/ASSISTANT can be written twice | Service-layer and state-store idempotency |
| Locking only around `saveAll` | Read–modify–write still loses updates | Per-conversation queue/version/lease |
| Returning answer before committing state | Client sees success yet retries cannot replay | Commit receipt/canonical turn before confirming success |
| Writing claim and turn to two separate DBs and calling it atomic | Partial writes/deletes on failure | Same-DB transaction or outbox/saga with reconciliation |
| Automatically starting a new model call on lease expiry | Two parallel executions | Fencing + checking prior outcome |
| Retrying a `Flux` via fresh subscription | Model may run again | Stable `requestId` + explicit replay/status |
| Saving every stream chunk to memory | Window bloats and scrambles order | Commit only complete output per policy |
| Believing outbox guarantees exactly-once consumers | Consumers can still receive redeliveries | Idempotent projectors keyed by event ID |
| Deleting `ChatMemory` while forgetting claims/vectors | Data lingers or resurrects | Multi-store deletion workflow and stale-writer blocking |
| Retaining cached answers forever | Unbounded sensitive data retention | Transparent TTLs, encryption, and retention rules |
| Putting request/user IDs in metric labels | Cardinality explosion and metadata leaks | Controlled traces for IDs, aggregate metrics |

## 17. Case Study Exercise

**Scenario:** A tutoring system uses a singleton `ChatClient`, `MessageChatMemoryAdvisor` retaining 8 messages, and `VectorStoreChatMemoryAdvisor` for semantic memory. Two learners A and B belong to different tenants; A owns conversation C1.

```text
08:00:00 A sends request R1: "Summarize Java Streams"
08:00:01 Server writes USER in memory and begins calling the model.
08:00:03 Model finishes answer; HTTP connection drops.
08:00:04 Browser retries R1 (same question).
08:00:05 A sends new request R2: "Now let's learn Spring AI."
08:00:06 B sends R1 in another tenant asking "What is JDBC?"
08:00:07 A requests deleting C1.
```

### Questions

1. Distinguish C1's `conversationId`, R1/R2's `requestId`, and each model call's `attemptId`. Does B sending the same string R1 trigger a conflict when claims are keyed by `(tenantId, requestId)`?
2. Explain which `requestId` the client must reuse at 08:00:04 and why it must not mint a new ID.
3. Write `INSERT ... ON CONFLICT DO NOTHING` pseudocode for atomic `claim` and describe the retry response while R1 is `PENDING`.
4. 08:00:03 alone does not prove R1's claim is `SUCCEEDED`. Distinguish "answer committed to DB" from "answer still only in RAM."
5. When R2 arrives while R1's state is uncertain, should you queue, cancel, or run in parallel? State your chosen policy and its memory impact.
6. What if the same `requestId` R1 arrives with the message changed to "What is Kotlin?" How must the backend respond, and what fields belong in the fingerprint?
7. Suppose Worker A holds `fence=3` when its lease expires; Worker B receives `fence=4` after reconciliation. When A returns its response late, how do you block its commit?
8. If `MessageChatMemoryAdvisor` already saved USER before the model timed out, why doesn't storing `requestId` in the claim table automatically remove that USER?
9. Design `chat_turn` or a canonical event log with a unique key ensuring R1 is never recorded twice, and explain how to rebuild `MessageWindowChatMemory` from it.
10. Pick an SSE reconnect strategy: return status/answer post-completion or replay event chunks. Which extra fields must be stored?
11. If R1's tool sent an email before timing out, is the shared `requestId` enough to stop resending? What additional operation ID is needed?
12. With two tenants sharing a `VectorStore`, how do you avoid duplicate indexing and avoid deleting B's data when A deletes C1?
13. Which metrics separate **logical turn count**, **attempt/provider call count**, and retry-driven cost?
14. Choose an idempotency record TTL matching client retry windows and deletion rules; what happens if a client retries after TTL expiry?

### Reference Hints

- A's R1 and R2 are **two distinct turns**. The 08:00:04 retry must reuse **R1**; do not invoke the model a second time while R1 holds an active claim or already succeeded.
- `(tenantId, requestId)` isolates A/R1 and B/R1, yet the backend must still enforce authorization and verify fingerprint/owner so one user cannot hijack another's key inside the same tenant.
- R2 requires **conversation sequencing** beyond idempotency claiming. While R1 is uncertain, queuing R2 is a conservative way to prevent out-of-order history.
- Model completion **does not prove** the answer committed. Only replay from verified durable storage.
- Fencing rejects stale writers **at commit time**; it cannot undo an external tool call that already ran.
- Deleting C1 must block in-flight R1/R2 from writing back and cover canonical turn logs, short-term memory, vector indexes, caches, and idempotency records.

## 18. Pre-Deployment Checklist

- [ ] Separate `conversationId`, `requestId`, and `attemptId` across APIs, databases, and traces.
- [ ] Every logical turn keeps one stable request ID across retries; new turns get new IDs.
- [ ] Enforce server-side ownership checks and canonical conversation ID resolution.
- [ ] Scope request IDs cleanly by tenant with UNIQUE constraints / atomic claiming.
- [ ] Reject reused keys carrying different payloads with conflict; never return another request's answer.
- [ ] Maintain fingerprint/canonicalization versioning and rules for model policy changes.
- [ ] Track `PENDING`/`SUCCEEDED`/`FAILED_FINAL`/`IN_DOUBT`; never equate timeouts with rollbacks.
- [ ] Replay committed answers instead of re-calling the model when `SUCCEEDED`.
- [ ] Pair leases with fencing and outcome verification before reassigning ownership.
- [ ] Maintain per-conversation serialization or versioning to avoid lost updates.
- [ ] Account for Memory Advisor auto-writing USER/ASSISTANT and edge cases where retries pollute memory.
- [ ] When strong commits are required, maintain a unique turn log plus idempotent outbox/projectors.
- [ ] Give side-effecting tools dedicated operation IDs and reconciliation.
- [ ] Define clear SSE/stream reconnect, completion, and cancellation rules.
- [ ] Prevent duplicate vector indexing for the same event using deterministic IDs/metadata when self-managed.
- [ ] Thread deletion blocks stale writers and purges claims, results, history, memory, and vectors in scope.
- [ ] Configure TTLs for idempotency records, cached answers, logs, and event buffers.
- [ ] Write integration tests for concurrent claims, crashes/restarts, fencing, retries/cancellations, and cross-tenant isolation.
- [ ] Track logical turns separately from provider attempts and model/tool costs.
- [ ] Never log raw prompts, cached answers, contexts, or sensitive IDs.

## 19. References and Version Notes

**Verification scope:** Spring AI examples use the `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and Advisor contracts from the **2.0.x** line. `TurnClaimStore`, SQL tables `chat_turn_claim`/`chat_turn`, fingerprinting, state machines, and outboxes here are **supplementary business designs**, not built-in Spring AI idempotency utilities.

Official Spring AI resources:

- [Spring AI 2.0 — Chat Memory and ChatMemory/Advisor Lifecycle](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — ChatClient API and Per-Request Advisor Params](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Upgrade Notes: Mandatory Conversation ID, Default ID Removed](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — ChatMemoryRepository Javadoc: `saveAll` Replaces Snapshot](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html)
- [Spring AI 2.0.1 — MessageWindowChatMemory Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Tool Calling: Memory Outside the Tool Loop](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory and 2.1 Deprecation Warning](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)

Consistency and retry references:

- [PostgreSQL — INSERT, ON CONFLICT, and RETURNING](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation and Concurrency](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [RFC 9110 — HTTP Semantics, Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html)
- [IETF — Idempotency-Key HTTP Header (Internet-Draft; check current spec/version)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)

**Version note:** starting in Spring AI **2.1.0**, legacy `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated** in favor of **Session Memory**, an architecture storing events and deriving prompt views. Session Memory improves structured turn and tool-event management, yet **does not replace** HTTP/API idempotency keys, external tool transactions, or provider retry guarantees. When upgrading versions, re-verify session APIs, context keys, persisted schemas, and migration plans.

**Conclusion:** `conversationId` selects **where history lives**, `requestId` identifies **one logical turn** to prevent duplicate processing, and `attemptId` separates **individual executions**. A safe retry system requires atomic claims, fingerprints and ownership checks, durable result replay, per-conversation sequencing, fencing/reconciliation for uncertain outcomes, and dedicated idempotency for side effects outside the model. Without these pieces, a simple "Retry" button can duplicate memory, scramble order, and quietly inflate costs.


