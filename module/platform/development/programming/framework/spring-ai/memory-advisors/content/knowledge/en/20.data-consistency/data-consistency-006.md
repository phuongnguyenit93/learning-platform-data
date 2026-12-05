# Retries, Timeouts, and the Risk of Duplicate Messages

> **Chapter:** Data Consistency  
> **Scope:** Spring AI Memory Advisors — handling errors and retries in applications using `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and Advisors. The focus is determining whether a conversation turn has **actually been processed/persisted**, preventing duplicate messages, protecting history across conversations, and controlling consistency with streaming, `VectorStore`, or tools with side effects.

## Learning Objectives

A user sends "Please explain Redis memory," waits 20 seconds, and sees a timeout error. They click **Retry**. Will this be the first model call, or the second? Before the timeout, the model may have already replied, the Memory Advisor may have written the user/assistant pair, and only the HTTP response was lost on the way back.

Without distinguishing those possibilities, retries easily leave history containing:

```text
USER:      Please explain Redis memory.
ASSISTANT: Redis can store state...
USER:      Please explain Redis memory.   <-- the same business turn re-executed
ASSISTANT: Redis is commonly used...      <-- a fresh reply, not the original one
```

In this lesson, you will:

1. Distinguish **HTTP requests**, **logical conversation turns**, **model invocations**, and **repository records**.
2. Understand why a timeout does not tell you whether the backend succeeded or failed.
3. Design idempotency keys / `turnId` and durable turn states to detect retries.
4. Analyze three forms of duplication: repository records, duplicate prompt injection, and repeated tool / `VectorStore` side effects.
5. Choose safe retries for transient errors using backoff/jitter, deadlines, and attempt limits—avoiding unconditional `retryWhen` around an entire LLM call.
6. Handle concurrent requests on the same `conversationId`, stream cancellations, and in-flight deletion requests.
7. Build fault-injection tests at every boundary: before calling the model, after the model responds, while writing memory, and after commit before the HTTP response.

**Technical scope:** examples describe Spring AI with `MessageChatMemoryAdvisor` and `MessageWindowChatMemory` on versions supporting those APIs. Memory write behavior, streaming, and default Advisor sets may vary across versions. Turn-management interfaces such as `TurnLedger` and `ConversationGate` are **application-designed contracts**, not built-in idempotency features of Spring AI.

## 1. Define "One Turn" Before Talking About Duplicates

In a chat system, four entities can carry distinct IDs:

| Entity | Example ID | Meaning |
| --- | --- | --- |
| Conversation | `conversationId = c-17` | Holds the history thread |
| Logical turn | `turnId = t-42` | One Q&A action the user intends to execute **once** |
| Transport request | `httpRequestId = req-003` | One HTTP transmission; retries get new request IDs |
| Model invocation | `modelAttemptId = ai-002` | One call to the model provider; one turn may produce multiple attempts |

Example:

```text
conversationId: c-17
turnId:         t-42

HTTP request #1: req-001
  model invocation: ai-001
  client timeout

HTTP request #2: req-002      (retry of the same turn)
  turnId remains t-42
  DO NOT automatically create model invocation ai-002
  before determining the state of turn t-42.
```

**Identical text does not automatically mean a duplicate turn.** A user can say "Continue" twice at two different moments, each with a different `turnId` and meaning. Conversely, a resent request may differ in whitespace or metadata while still retrying one logical action; define a clear fingerprinting rule rather than relying purely on `String.equals(...)`.

### 1.1. Three Consistency Layers to Consider

| Layer | Question to Answer | Unit of Control |
| --- | --- | --- |
| **Protocol / API** | Does a client retry create an extra turn? | `turnId`, idempotency key, request fingerprint |
| **Context & Memory** | Are questions/answers saved or injected into prompts multiple times? | `ChatMemory`, `ChatMemoryRepository`, Advisor policy |
| **External Side Effects** | Do tools, vector indexing, emails, or orders execute twice? | Each system's transaction / unique key / idempotency |

No single blanket lock makes all three layers exactly-once automatically. Define **where records are created, when they commit, and how each layer retries**.

## 2. Timeline: Timeouts Can Happen at Many Points

A typical turn:

```mermaid
sequenceDiagram
    participant Client as Browser
    participant API as Backend API
    participant Advisor as Memory Advisor
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel / Provider

    Client->>API: POST /chat (conversationId, turnId)
    API->>API: AuthN + AuthZ + claim turn
    API->>Advisor: ChatClient request
    Advisor->>Repo: Read history
    Repo-->>Advisor: History
    Advisor->>Model: Send prompt
    Model-->>Advisor: Assistant response
    Advisor->>Repo: Update history per implementation
    Repo-->>Advisor: Ack
    Advisor-->>API: Result
    API->>API: Record turn state COMPLETED
    API-->>Client: Return response
```

Mark the failure points:

| Failure Point | What Is Certain? | What Remains Uncertain? |
| --- | --- | --- |
| A — before backend receives request | Likely nothing done | Whether request reached the server on ambiguous network errors |
| B — after claiming `turnId`, before model | In-progress turn record exists | Whether memory was read or model was called |
| C — request sent to provider, provider client times out | Model may be running or finished | Whether output was generated, billed, or returned |
| D — model returns response, memory write times out | Model produced output | Whether repository committed or not |
| E — memory committed, API fails writing ledger or returning HTTP | History may already be saved | Whether client received output and ledger updated |
| F — client receives partial stream then disconnects | Some chunks displayed | Whether provider is still running or memory saved anything |

**Core conclusion:** a timeout means "the caller **did not receive a result in time**," not proof that "the executor **did nothing**." A system aiming for safe retries must model an **indeterminate** (in-doubt/unknown) outcome state.

### 2.1. Pre-Dispatch Errors Differ from Post-Dispatch Errors

If you know for certain a request was rejected **before** calling the provider and before any durable mutation, retrying the logical turn does not duplicate a model call. However, network-boundary errors leave you **uncertain** whether the provider received the call. Never default to treating such failures as "never executed."

This resembles calling a payment API: a missing response does not prove the transaction wasn't processed. An LLM may not create a financial charge like a payment, yet it **still incurs token cost**, tool rounds may cause side effects, and the Memory Advisor may persist the turn.

## 3. Three Forms of "Duplication" in Spring AI

### 3.1. Duplicate Records in the Repository

An app manually calls `ChatMemory.add(...)` before/after using a client wired with `MessageChatMemoryAdvisor`, or re-processes the same `turnId` after a timeout. The repository ends up holding two `UserMessage` or `AssistantMessage` entries for one turn.

```text
Memory store:
  U1, A1,
  U2, A2,
  U2, A2       <-- from retry, import, or two writers
```

If memory uses a message-count window, duplicates consume slots and evict older useful context early. Subsequent turns may also feed those duplicates into the prompt, inflating tokens and introducing noise.

### 3.2. Duplication in Prompts Without Repository Duplication

A service manually calls `chatMemory.get(id)` to pass `.messages(history)` **while also** calling a `ChatClient` wired with `MessageChatMemoryAdvisor`. The Advisor may inject the same history again into the request.

```java
// PATTERN AT RISK OF DOUBLING CONTEXT:
List<Message> history = chatMemory.get(conversationId);

String answer = advisedChatClient.prompt()
    .messages(history)
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Memory itself still holds each message once, yet the prompt sent to the model carries two copies. **Checking `ChatMemory.get(id)` alone cannot catch this bug**: inspect the final prompt sent to the model using a test double or controlled tracing.

### 3.3. Duplicate Side Effects Outside Memory

Repeating a `ChatClient` request can:

- Call the model twice and pay twice.
- Run tools—sending emails, creating tickets, updating orders—twice.
- Insert two nearly identical documents into `VectorStore`.
- Produce two different replies for the same question when model sampling is non-deterministic.
- Emit "completed" notifications, events, or metrics multiple times.

This category cannot be fixed merely by deleting duplicate messages from `ChatMemoryRepository`. You must enforce idempotency at **each side-effect source**.

## 4. Durable State of a Conversation Turn

To let a client retry without creating a new turn, the backend needs a separate **turn ledger** tracking state per business key.

| Sample State | Meaning | Response to Retry with Same Key |
| --- | --- | --- |
| `IN_PROGRESS` | Turn claimed; final outcome not yet settled | Return "in progress," wait boundedly, or provide status URL |
| `COMPLETED` | Turn finished per application's commit definition | Return the **stored result**; do not call the model again |
| `FAILED_BEFORE_DISPATCH` | Verified never sent to provider/tools; no side effects | Safe to reprocess via a new conditional claim |
| `INDETERMINATE` | May have produced output or written history; outcome unproven | Reconcile; **never blindly re-call the model** |
| `CANCELLED` | User requested stop or connection dropped | Verify actual upstream/commit state before allowing retry |

These are **suggested application states**, not built-in Spring AI enums. Systems may add `FAILED_FINAL`, `WAITING_FOR_TOOL`, `PARTIAL`, `EXPIRED`, or conflict-resolution states.

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Atomically claim turnId
    IN_PROGRESS --> COMPLETED: Verified result/commit
    IN_PROGRESS --> FAILED_BEFORE_DISPATCH: Confirmed never sent externally
    IN_PROGRESS --> INDETERMINATE: Timeout/error post-dispatch
    IN_PROGRESS --> CANCELLED: Cancelled, outcome needs verification
    FAILED_BEFORE_DISPATCH --> IN_PROGRESS: Valid retry, new claim
    INDETERMINATE --> COMPLETED: Reconciliation finds commit
    INDETERMINATE --> IN_PROGRESS: Only when proven safe + new claim/fence
    CANCELLED --> COMPLETED: Reconciliation finds completion
    CANCELLED --> INDETERMINATE: Downstream unclear
```

### 4.1. What Commit Point Counts as `COMPLETED`?

The application must decide explicitly. For example, committing "a turn is complete when both the answer and memory are saved" requires:

1. A final assistant answer exists.
2. Memory/repository confirmed persistence per policy.
3. The turn ledger can return the stored result to retries.

If history succeeds while the turn ledger fails to update, the apparent state remains **indeterminate**. If the ledger marks `COMPLETED` before memory finishes writing, retries see the answer while the next turn lacks context. Avoiding this requires deliberate commit/reconciliation boundaries, not merely swapping two lines of code.

**There is no automatic distributed transaction** spanning HTTP clients, `ChatModel`, `ChatMemoryRepository`, `VectorStore`, and tools. End-to-end "exactly once" requires far more than a single `turn_id` table.

## 5. Designing Properly Scoped Idempotency Keys

### 5.1. Key for One Logical Question

A common design:

```text
idempotencyScope = tenantId + ownerId + conversationId + turnId

requestFingerprint = hash(
  normalizedUserInput,
  modelRoute,
  relevantRequestOptions,
  semanticVersion
)
```

`turnId` is generated once by the client or server for **one logical action** and kept constant across retries. If the user deliberately asks a new question—even with identical text—it gets a new `turnId`.

`requestFingerprint` detects **key reuse with different content**, rather than deciding "two identical strings are the same turn." Normalize carefully: stripping whitespace or media metadata can alter meaning. For images/audio, compute fingerprints from verified content digests/references, not text alone.

### 5.2. Illustrative Turn Ledger Table

```sql
-- Illustrative DDL; adapt syntax/types/indexes for your database.
CREATE TABLE chat_turn (
    tenant_id         VARCHAR(100) NOT NULL,
    owner_id          VARCHAR(100) NOT NULL,
    conversation_id   VARCHAR(160) NOT NULL,
    turn_id           VARCHAR(160) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    status            VARCHAR(32)  NOT NULL,
    fence_token       BIGINT       NOT NULL,
    answer_ref        VARCHAR(255),
    started_at        TIMESTAMP    NOT NULL,
    updated_at        TIMESTAMP    NOT NULL,
    PRIMARY KEY (
        tenant_id, owner_id, conversation_id, turn_id
    )
);
```

The crux is the **database-level unique constraint**. Two separate `if (!exists) insert` statements cannot prevent concurrent requests from racing. Claiming must be atomic (unique-key insert, compare-and-set, or equivalent transaction).

Never trust client-supplied `tenantId`/`ownerId` strings for authorization. Extract the authenticated identity on the backend, verify ownership of `conversationId`, and only then claim.

### 5.3. Four Claim Outcomes

| Outcome | Condition | What the API Should Do |
| --- | --- | --- |
| `STARTED` | Key absent; claim succeeded | Exactly one worker earns the right to execute the turn |
| `RUNNING` | Key exists and is in progress | Do not start another model call; let client poll/watch |
| `COMPLETED` | Key already finished | Return verified cached/stored result reference |
| `CONFLICT` | Same key, different fingerprint | Return business error, e.g., HTTP 409 |

For `INDETERMINATE` turns, add a `REQUIRES_RECONCILIATION` outcome rather than conflating it with `STARTED`. If a turn is `CANCELLED`, business policy must define whether it resumes, shows partial output, or requires a new turn.

**Use the right order:** authenticate owner → check conversation is active → atomically claim ID → coordinate per-conversation concurrency → invoke Advisor/Model → reconcile commit → return result.

## 6. Java Example: Blocking Retries Before ChatClient

This example focuses on application-layer coordination. Types like `TurnLedger`, `ConversationGate`, and `ConversationAccess` **are not part of Spring AI** and must be backed by an appropriate database/coordinator.

### 6.1. Explicit Claim Contract

```java
// Java 21: application-defined records and sealed interfaces.
sealed interface TurnClaim
        permits Started, Running, Completed, Conflict, Unresolved {}

record Started(long fence) implements TurnClaim {}
record Running() implements TurnClaim {}
record Completed(String answer) implements TurnClaim {}
record Conflict() implements TurnClaim {}
record Unresolved() implements TurnClaim {}

interface TurnLedger {
    // Atomic per (ownerId, conversationId, turnId) within tenant namespace.
    TurnClaim claim(String ownerId, String conversationId,
                    String turnId, String requestHash);

    // Record COMPLETED only if fence is still the valid owner.
    void completeIfOwned(String ownerId, String conversationId,
                         String turnId, long fence, String answer);

    // NEVER overwrite a COMPLETED turn back to INDETERMINATE.
    void markIndeterminateIfOwned(String ownerId, String conversationId,
                                  String turnId, long fence);
}

interface ConversationAccess {
    void requireWritableByOwner(String ownerId, String conversationId);
}

interface ConversationGate {
    // Scope closes when permit releases; must support multi-instance if needed.
    AutoCloseable acquire(String conversationId);
}
```

In multi-tenant production, `tenantId` must also be part of every operation, not just a DB column. The compact example assumes `ownerId` is already globally namespaced and verified; even better is passing an `AuthorizedConversation` holding server-verified tenant/owner/ID.

### 6.2. Turn-Coordinating Service

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

// Architectural pattern. Supporting collaborators are implemented by the application.
final class IdempotentChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;
    private final TurnLedger ledger;
    private final ConversationGate gate;

    IdempotentChatService(ChatClient chatClient,
                          ConversationAccess access,
                          TurnLedger ledger,
                          ConversationGate gate) {
        this.chatClient = chatClient;
        this.access = access;
        this.ledger = ledger;
        this.gate = gate;
    }

    String ask(String authenticatedOwnerId,
               String conversationId,
               String turnId,
               String question,
               String requestHash) throws Exception {

        access.requireWritableByOwner(
            authenticatedOwnerId, conversationId);

        TurnClaim claim = ledger.claim(
            authenticatedOwnerId, conversationId, turnId, requestHash);

        if (claim instanceof Completed done) {
            return done.answer();
        }
        if (claim instanceof Conflict) {
            throw new IllegalStateException(
                "turnId already used with different request content");
        }
        if (claim instanceof Running) {
            throw new IllegalStateException(
                "Turn already accepted, please query status");
        }
        if (claim instanceof Unresolved) {
            throw new IllegalStateException(
                "Outcome uncertain; must reconcile before retrying");
        }

        Started started = (Started) claim;
        try (AutoCloseable permit = gate.acquire(conversationId)) {
            // Re-verify after waiting at the gate.
            access.requireWritableByOwner(
                authenticatedOwnerId, conversationId);

            String answer = chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

            // Must reflect the business commit definition.
            ledger.completeIfOwned(
                authenticatedOwnerId, conversationId,
                turnId, started.fence(), answer);
            return answer;
        } catch (Exception problem) {
            // Conservative because model/Advisor/repository may have run.
            ledger.markIndeterminateIfOwned(
                authenticatedOwnerId, conversationId,
                turnId, started.fence());
            throw problem;
        }
    }
}
```

**Key points of this example:**

1. Two HTTP requests sharing `turnId` never invoke `ChatClient` twice thanks to atomic claiming.
2. `Completed` serves the stored result without calling the model again.
3. `Running`/`Unresolved` never assume the prior attempt failed.
4. `ConversationGate` protects ordering across distinct turns in the same conversation.
5. `fence` prevents an evicted worker from overwriting a newer worker if storage checks the token.
6. `markIndeterminateIfOwned` must be conditional and **never** regress a `COMPLETED` turn.

**Intentional limitation of this example:** `chatClient.prompt().call()` and `ledger.completeIfOwned(...)` do not share a distributed transaction. If the Memory Advisor persisted data and then the ledger write failed, the turn enters `INDETERMINATE`. The service above **blocks blind retries**, yet does not by itself prove "exactly-once memory writes." You still need reconciliation and potentially a redesigned write path as in Section 13. `requestHash` must be computed/verified consistently on the server rather than trusting a dummy value sent by the client.

### 6.3. Controllers and Response Status Codes

An API might accept:

```json
{
  "conversationId": "c-17",
  "turnId": "t-42",
  "question": "Explain ChatMemoryRepository with a Java example"
}
```

Authenticate the user on the backend; never rely on owner/tenant values from the request body for authorization.

Suggested API behavior:

| Status | Illustrative API Response |
| --- | --- |
| New claim and completed | HTTP 200 with answer + `turnId` |
| Retry of `COMPLETED` | HTTP 200 with identical saved result |
| Same key still `IN_PROGRESS` | HTTP 202 + status endpoint, or HTTP 409 per contract |
| Same key, different payload | HTTP 409 Conflict |
| Unclear side effects | HTTP 202/409 with "reconciling" status |
| Overload / rate limit | HTTP 429 or 503, `Retry-After` if known |

These are API design choices, not fixed rules imposed by Spring AI. What matters is **never claiming a turn failed/never ran** when the backend lacks proof.

## 7. Memory Advisors vs. Manual Persistence

`MessageChatMemoryAdvisor` typically:

1. Reads history by `ChatMemory.CONVERSATION_ID` before the call.
2. Appends history to the prompt.
3. Interacts with `ChatMemory` to persist turn messages per its implementation.

If the service already wires the Advisor, **do not manually add the same message pair with `ChatMemory.add(...)`** before and after the call just to "be sure it saved":

```java
// PATTERN PRONE TO DUPLICATES — do not use as standard practice.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)));

String answer = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)));
```

Depending on version, the Advisor may already write those messages. Adding a second write path risks duplicates in the repository, memory window, or subsequent prompts.

### 7.1. Key Diagnostic Questions

| What to Check | How to Check |
| --- | --- |
| Who owns writing user/assistant messages? | List active Advisors and every `ChatMemory.add` call site |
| How many times was the turn written? | Re-read history by ID; inspect roles, order, and turn metadata |
| Does the prompt duplicate history? | Inspect the final request before the model using test doubles |
| Did retry trigger a second model call? | Count invocations per `turnId` in tracing |
| Did the repository persist or only accept the call? | Read back / verify ack per backend contract |
| Did the memory window evict vital messages too soon? | Check message count and order across multiple turns |

Using `MessageWindowChatMemory.maxMessages(10)` only bounds retained messages by policy; it **does not** deduplicate, enforce strict token caps, or generate business `turnId`s.

### 7.2. ChatMemoryRepository Has No Built-In Per-Turn Idempotency Key

APIs such as `findByConversationId`, `saveAll`, and `deleteByConversationId` read and write message snapshots. They do not carry a universal `turnId` across implementations to reject "user/assistant for this turn already written."

If you need **business-turn** exactly-once semantics, add a turn ledger, transaction/gate, or uniquely keyed message/event store. Never rely on comparing `UserMessage` text strings to delete "duplicates": a user can legitimately ask the exact same question twice.

## 8. `saveAll`, Memory Windows, and Lost Update Risks

In Spring AI versions supporting `ChatMemoryRepository`, `saveAll(conversationId, messages)` normally means **saving the current retained list**, not unconditionally appending deltas.

Suppose a memory window retains 4 messages:

```text
saveAll(C1, [U1, A1])
saveAll(C1, [U1, A1, U2, A2])
saveAll(C1, [U2, A2, U3, A3])
```

If a custom backend appends the entire list every time, it duplicates messages and keeps entries that should have left the window. Retrying `saveAll` after a timeout makes append bugs even more dangerous.

### 8.1. Does Snapshot Replacement Make Retries Completely Safe?

**No.** Replacing the same snapshot can be more idempotent than appending, yet when two requests run on the same conversation:

```text
T1: read(C1) = [U1, A1]
T2: read(C1) = [U1, A1]

T1: saveAll(C1, [U1, A1, U2, A2])
T2: saveAll(C1, [U1, A1, U3, A3])

=> If T2 writes last, U2/A2 can be lost.
```

This is a **lost update**, not a duplicate. A backend can guarantee each replacement is atomic yet still fail to make the overall read–modify–write cycle atomic.

### 8.2. Safeguards

- At most one in-flight turn per `conversationId` if dialogue requires strict ordering.
- Storage-level CAS/versioning or appropriate transactions where supported by implementation and coordination APIs.
- Fencing/leases when a worker may lose ownership due to crashes or timeouts.
- An event log with `turnId` and sequence numbers for reconciliation under strict requirements.
- Never mask backend read errors by returning an empty list as if memory never existed.

Avoid holding a database transaction open for an entire tens-of-seconds LLM call whenever possible; separate claiming/committing, versioning, and recovery instead.

## 9. Conditional Retries: Which Failures Should Be Retried?

Not all exceptions are equal.

| Scenario | Auto-Retry Entire LLM Turn? | Reason |
| --- | --- | --- |
| Request never left process and caused no side effects, clearly verified | Allowed within limits | No prior model/tool invocation |
| Provider HTTP 429 and request known unexecuted | Allowed per policy/`Retry-After` | Respects quotas and deadlines |
| 503/connection reset after sending body to provider | **Not by default** | Unknown whether provider processed it |
| Read-only metadata query hits network error | Usually safe for bounded retries | No state mutation, still bound timeouts/quotas |
| `ChatMemoryRepository.saveAll` times out after send | Verify backend; never blindly re-append | Write may have succeeded |
| Email/order tool times out | Only if tool is idempotent or reconciled | Side effect may already have happened |
| Stream emitted tokens then failed | Do not retry full stream from scratch | User may see repeated text; model/tools re-run |
| 400/401/403 or invalid input/schema | No | Retrying identical invalid data will not succeed |
| Conversation deleted or expired | No | Violates data lifecycle policy |

**Rule of thumb:** before retrying, determine **whether the operation is read-only or a write**, whether it could have executed already, whether its outcome can be observed/reconciled, and whether downstream honors idempotency keys.

### 9.1. Backoff, Jitter, and `Retry-After`

Immediate retries across thousands of requests cause **retry storms**. A sound policy includes:

- Maximum attempt count and an overall deadline.
- Exponential backoff with jitter to avoid synchronized waves.
- Honoring `Retry-After` headers when compatible with the overall deadline.
- Bounding concurrent connections/requests; never letting retries blow past quotas.
- Exception classification; never retrying auth failures, bad inputs, or indeterminate outcomes blindly.
- Circuit breakers/bulkheads for unstable dependencies.

Never slap a default "retry up to 10 times" onto costly model calls or side-effecting tools. Base retry counts on risk, SLOs, and real telemetry.

### 9.2. Reactor Retry: Safe Example for Read Operations

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.retry.Retry;

Mono<List<Message>> readHistory = Mono.fromCallable(
        () -> chatMemory.get(conversationId))
    .subscribeOn(Schedulers.boundedElastic()) // if repository is blocking
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(this::isTransientReadFailure)
    );
```

`isTransientReadFailure` is an **application-written method** matching appropriate transient read exceptions. This snippet illustrates retrying a read operation—not recommending manual history reads when `MessageChatMemoryAdvisor` already manages memory in the same turn.

In production, timeouts/deadlines and retries must align with HTTP threads, schedulers, connection pools, and backend limits. Reads should cause no side effects; if a read updates access timestamps, evaluate that separately.

### 9.3. Dangerous Retry Pattern for Calls with Side Effects

```java
// AVOID: resubscribing the entire pipeline can re-invoke the model.
Flux<String> risky = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .retryWhen(Retry.backoff(3, Duration.ofMillis(300)));
```

If upstream already emitted chunks, invoked tools, or wrote history, resubscribing replays side effects. Retry only **specific steps proven safe**, never the entire pipeline regardless of turn state.

## 10. Timeouts: Multiple Distinct Time Bounds Are Needed

A chat application typically involves:

| Timeout / Deadline | Purpose | Risk If Misunderstood |
| --- | --- | --- |
| Client HTTP timeout | Prevents endless browser waits | Backend may keep running |
| Proxy / load balancer idle timeout | Closes silent connections | Model may still be generating |
| Admission / queue deadline | Caps time spent waiting for a slot | Request may be accepted yet undispatched |
| Model / provider connect timeout | Caps TCP/TLS setup | Network errors do not guarantee body wasn't received |
| Time-to-first-token deadline | Caps wait for initial chunk | Not the total duration of the whole stream |
| Stream idle timeout | Detects stalls between chunks | Stream can still run very long if chunks trickle |
| Total turn deadline | Caps total resource spend per turn | Deadline may expire before side effects are confirmed |
| Repository operation timeout | Caps storage read/write I/O | Write timeout does not prove data failed to commit |

### 10.1. `timeout()` on a `Flux` Is Not Necessarily a Total Deadline

```java
Flux<String> content = chatClient.prompt()
    .user(question)
    .stream()
    .content()
    .timeout(Duration.ofSeconds(30));
```

With `Flux.timeout(Duration)`, a stream emitting chunks every 29 seconds can **run far longer than 30 seconds**; this operator typically bounds the gap between signals. To enforce a **total wall-clock deadline** from subscription, apply an explicit overall deadline/cancellation source or request-level coordinator.

On timeout or cancellation, never mark `FAILED_BEFORE_DISPATCH` once the request left for the model/tools. Transition to a state matching the certainty of your evidence.

### 10.2. A Deadline Is Not a License to Retry Infinitely

A retry is permissible only when:

1. Time remains within the overall deadline.
2. Retry budgets and rate quotas are not exhausted.
3. The turn's state permits retrying.
4. Side effects of the retried step are safe/idempotent or reconciled.

For instance, a client waits 10 seconds while the backend enforces a 45-second business deadline. The client timing out does not automatically stop backend work. If the client resends after 10 seconds, the backend must recognize the **same `turnId`** instead of starting a new turn.

## 11. Streaming: Displaying Chunks Does Not Mean Committed

With `ChatClient.stream().content()`, the client may already see part of the assistant response when the connection drops. At that moment:

- The model may still be running at the provider.
- Tools may already have executed.
- The Memory Advisor may not have saved the assistant message yet—or may have saved it depending on implementation.
- If the backend retries from scratch, already-shown chunks may appear **a second time**.

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as SSE Backend
    participant AI as Model/Tool
    participant Memory as Memory Repository

    UI->>API: turnId=t-42, open stream
    API->>AI: Call model
    AI-->>API: chunk 1
    API-->>UI: token event, seq=1
    AI-->>API: chunk 2
    API-->>UI: token event, seq=2
    UI-xAPI: Connection lost
    Note over API,AI: Unclear if upstream stopped immediately
    AI-->>API: May keep generating or finish
    API->>Memory: May write per policy/Advisor
    UI->>API: Retry with same turnId
    API-->>UI: Status or replay stored chunks
```

### 11.1. Three Policies When the Client Disconnects

| Policy | How It Works | What Must Be Guaranteed |
| --- | --- | --- |
| **Cancel and never save partial as complete** | Stop downstream if possible; mark `CANCELLED/INDETERMINATE` | Never store truncated text as a complete assistant response |
| **Continue in backend; let client poll status** | Model finishes under control; client gets result post-commit | Durable ledger and deadline/resource quotas |
| **Resume / replay** | Persist chunks by `turnId + sequence` and stream missing tail | Durable event/chunk store, access checks, anti-duplicate replay |

Not every provider supports resuming token generation from the exact cut point. **SSE resume** is an application protocol and chunk-log problem—not something `retryWhen` solves.

### 11.2. Duplicate Tokens/Chunks After Reconnect

A replay-capable client should track:

```text
turnId: t-42
lastReceivedSequence: 12

Reconnect -> GET /turns/t-42/events?after=12
Server returns only events with sequence > 12 from a valid event log.
```

Never use chunk text as an ID (two chunks can contain identical characters). Without a durable chunk log and proper authorization, clearly inform the user "stream interrupted; exact resume unavailable" rather than replaying the turn as if nothing happened.

### 11.3. Does Memory Save Partial Output?

Depending on Advisor and version, memory may update when the stream completes, upon receiving a finish reason, or via dedicated response aggregation. Always test **complete/error/cancel** using a fake model and read back `ChatMemory.get(id)`. Never infer persistence from tokens visible on screen.

If the application must record `PARTIAL` state, store it in the business turn ledger/transcript rather than turning incomplete text into a complete `AssistantMessage` without metadata.

## 12. Multiple Turns on the Same Conversation: Retries Are Not the Only Bug

Two requests with **different `turnId`s on the same `conversationId`** can also drop context:

```text
T1 sends U2, reads history [U1,A1].
T2 sends U3, also reads history [U1,A1].
T2 finishes first and saves [U1,A1,U3,A3].
T1 finishes later and writes [U1,A1,U2,A2].

=> U3/A3 can be lost from the final snapshot.
```

This is a lost update, not a "client retry." A per-turn idempotency key **does not resolve** contention between two distinct turns.

### 12.1. Mitigations

- **One in-flight turn per conversation:** reject or queue incoming turns while the prior turn runs.
- **Multi-instance gate:** local JVM locks do not suffice when scaling horizontally.
- **Version / fencing:** block a stale worker from writing after ownership moved to another worker.
- **Read-after-write / ordered commit:** require the next turn to read history confirmed by the prior turn.
- **Bounded queue:** cap queued turns with appropriate deadlines and cancellation.

Never hold a database transaction open across a multi-second model call just to solve everything: it exhausts connections and causes lock contention. The coordination layer can grant single-turn ownership and commit snapshots with version checks.

### 12.2. When the Conversation Has Been Deleted

A dangerous race:

```text
T1 starts calling ChatClient.
T2 requests deleting C1, transitions to DELETING.
T2 runs chatMemory.clear(C1) successfully.
T1 model replies and Advisor writes C1 memory again.
```

C1 reappears. To prevent this, block writes when `DELETING`/`DELETED`, drain/cancel in-flight turns, or enforce state checks inside the commit path. Blocking only new requests at the controller while allowing old in-flight requests to write unconditionally is insufficient.

## 13. When Stronger Guarantees Are Needed: Separate Business State from AI Context

For a simple learning assistant, an idempotent API and per-conversation gate may eliminate most duplicates. However, if chat turns also create tickets, send emails, trigger transactions, or persist long-term facts in `VectorStore`, separate responsibilities more cleanly.

### 13.1. Reference Architecture

```mermaid
flowchart TD
    HTTP["HTTP / SSE: conversationId + turnId"] --> ACL["Verify owner + ACTIVE"]
    ACL --> CLAIM["TurnLedger: atomic claim / fingerprint"]
    CLAIM -->|COMPLETED| CACHE["Return stored result"]
    CLAIM -->|RUNNING/UNKNOWN| STATUS["Return status; do not re-call model"]
    CLAIM -->|STARTED| GATE["ConversationGate / quota"]
    GATE --> AI["ChatClient + Memory/Tool Advisors"]
    AI --> RESULT["Staged result and side-effect outcomes"]
    RESULT --> COMMIT["Commit per policy + update ledger"]
    COMMIT --> OUTBOX["Outbox/event to sync other stores"]
    OUTBOX --> M[("ChatMemory / transcript")]
    OUTBOX --> V[("VectorStore / external systems")]
    COMMIT --> CACHE
```

This diagram shows a **target separation of concerns**, not a claim that every `MessageChatMemoryAdvisor` implementation supports staged commits natively. If the Advisor already writes memory automatically before application code receives the response, account for that write path in your commit design or pick another orchestration model.

### 13.2. Three Levels of Consistency Guarantees

| Level | Practical Guarantee | Implementation Pattern |
| --- | --- | --- |
| **At-most-one active attempt** | One worker processes a key at a time | Unique claim, lease/fence, gate |
| **Idempotent result API** | Post-completion retries get identical output | Persist turn response and serve cached result |
| **Consistent records / side effects** | No lost or duplicated events per store contract | Same-DB transactions, outbox, unique event IDs, reconciler, idempotent consumers |

A system may still call the provider twice after a network/worker crash while ensuring the user sees a single committed turn. Thus **"exactly-once user-visible commit" differs from "exactly-once model invocation."** The model provider must expose its own idempotency contract if you need tighter control over provider-side invocations.

### 13.3. How Does a Transactional Outbox Help?

If the turn ledger and an event/outbox live in the **same transactional database**, both commit atomically:

```text
BEGIN TRANSACTION
  UPDATE chat_turn SET status='COMPLETED', answer_ref=...
  INSERT INTO outbox_event(event_id, turn_id, type, payload_ref)
COMMIT

Worker afterward:
  reads outbox
  updates transcript/vector/notification
  marks event processed
```

Consumers may receive duplicate events, so they still require unique event IDs and idempotent handling. An outbox prevents "ledger completed yet external sync event lost," **without turning a DB transaction into a distributed transaction with `ChatModel` or `VectorStore`**.

### 13.4. When Automatic Advisor Writes Do Not Fit

If business rules demand that user/assistant events commit alongside the turn ledger in **one transaction**, you may need to:

- Use `ChatClient` without auto-writing memory Advisors on critical flows, persisting transcripts/memory via an explicit coordinator.
- Build a custom repository/Advisor supporting versions, fencing, and your commit policy.
- Separate working prompt memory from the `turnId`-keyed business event log.

Never mix an Advisor's automatic writes with a separate `chatMemory.add(...)` path for the same turn without checks to prevent duplicates.

## 14. Reconciling Indeterminate States After Timeouts

A turn cannot stay `INDETERMINATE` forever. You need an observable reconciliation workflow with its own deadline.

### 14.1. Reconciliation Steps

1. Read the turn ledger by `turnId`: owner, status, fence, request fingerprint, and last timestamp.
2. Check whether the worker/lease is still alive or a model/tool call is in flight.
3. Inspect stored outputs (if any), outbox events, and messages/provenance for that turn.
4. Query external side-effecting tools by their dedicated idempotency keys.
5. Transition to `COMPLETED` only when full commit evidence exists.
6. If proven unexecuted and safe, permit retry under a fresh claim/fence.
7. If still undeterminable, apply policy-defined resolution and inform the user clearly—never spawn a duplicate turn.

**Warning:** default `ChatMemoryRepository` implementations may store only role/text **without a stable per-message `turnId`**, making it ambiguous which turn wrote a message. Reliable reconciliation requires IDs/provenance in a transcript/event store or custom repository—never guess from matching strings.

### 14.2. Why Can't You Just Match Similar Answers?

Models are non-deterministic: two calls with the same prompt can return different phrasing. Conversely, short answers ("Agreed") can legitimately recur across turns. Therefore, **similar text is not a unique identifier**.

Reconcile using reliable correlation keys like `turnId`, `eventId`, `modelAttemptId`, and snapshot versions—not by comparing `Message.getText()`.

## 15. Vector Store and Tools: Each Store Needs Its Own Deduplication Policy

### 15.1. With `VectorStoreChatMemoryAdvisor`

An Advisor persisting semantic memories into `VectorStore` may create a new document/embedding on every run. If a retry replays the turn, the store can hold two near-duplicate records, bloating the index and repeating the same memory on retrieval.

Safeguards:

- Attach `conversationId` and backend-verified owner/tenant metadata.
- Attach a `turnId`/source ID per document if idempotency is required.
- Use deterministic document IDs / upserts or a uniquely constrained ID-mapping table **when supported by the backend**, verifying actual adapter behavior.
- Never rely on similarity filters or `topK` to deduplicate business records.
- On conversation deletion, delete vector documents too—not just `ChatMemory.clear(id)`.

`VectorStoreChatMemoryAdvisor` does not necessarily share a backend with `ChatMemoryRepository`. Fixing duplicates in the repository does not remove duplicates already indexed into vectors.

### 15.2. With Side-Effecting Tools

Suppose a tool calls an email service:

```text
turnId = t-42
toolActionId = "send-email:t-42:notification-1"

First call times out after the email was actually sent.
Retry with the same toolActionId:
  email backend returns prior result or reconciles,
  NEVER sends the email a second time.
```

An HTTP-ingress idempotency key only prevents duplicates if **that turn execution itself** never reruns. Tools also need their own idempotency because an Advisor may retry model/tool rounds internally or a worker may crash right after the tool executes.

If the target service lacks idempotency support, use an outbox, request-state tracking, or manual confirmation before risky actions. Retry/backoff alone never guarantees exactly-once execution.

## 16. Privacy, Retention, and Cost

### 16.1. Verify Conversation Ownership Before Retrying

A retry may arrive after:

- The user logged out.
- User permissions were revoked.
- The conversation expired under retention rules.
- The conversation moved to `DELETING`.

The backend must **re-check permissions and state on every incoming request**, even with a valid idempotency key. Never allow an old turn retry to reopen access to expired or deleted data.

Serving a cached `COMPLETED` response is still a **data read**: enforce authorization. Cached answers may hold sensitive information, so apply conversation-aligned retention and deletion rather than storing them forever in the ledger.

### 16.2. Costs Driven by Retries

| Cost Dimension | How Retries Increase It |
| --- | --- |
| Model input/output | Re-invoking the provider generates new tokens |
| Embeddings / vector queries | Re-computing embeddings and re-querying |
| Vector writes / indexing | Storing duplicate memories or chunks |
| Database | Repeatedly reading/writing message snapshots |
| External tools / APIs | Duplicate emails, notifications, or paid calls |
| Streaming infrastructure | Holding connections, queues, and buffers longer |
| Operational complexity | Reconciliation jobs, retry workers, and monitoring |

A good retry policy improves success rates **without runaway side effects and cost**. Count logical turns, execution attempts, and model/tool invocations separately so 100 HTTP requests are never confused with 100 user turns.

### 16.3. Idempotency Key TTL

Idempotency keys need not live forever, yet **must not be purged prematurely** while clients might still retry or tools await reconciliation. Balance retention against:

- Possible retry windows, including prolonged offline clients.
- Maximum duration for providers, tools, and reconciliation jobs.
- Conversation retention and user deletion requests.
- Storage cost for ledgers, cached responses, and logs.

If the ledger expires while memory or tool effects persist, a very late retry could run as a brand-new turn. Define explicit behavior for expired keys and late retries rather than letting caches silently evict without an API contract.

## 17. Observing Failures Without Logging Sensitive Data

| Signal | Metric / Event to Record | What It Helps Detect |
| --- | --- | --- |
| HTTP retry | Requests sharing the same `turnId` | Client resubmissions |
| Model re-invocation | `modelAttemptId` count per turn | Unsafe retries |
| Tool duplicate | Reuse count per `toolActionId` | Duplicate side effects |
| Claim conflict | `idempotency.conflicts` | Same key, altered payload |
| Unknown outcome | `INDETERMINATE` turn count and age | Reconciliation backlog |
| Memory mismatch | Message counts per ID/turn, role, and version | Duplicates / lost updates |
| Streaming cancel | `CANCEL` signals and turn states | Partial / truncated replies |
| Provider 429/5xx | Status codes, retry delays, total attempts | Rate limits / overload |
| Conversation gate | Wait time, active count per conversation | Contention on same ID |
| Cost | Tokens / embeddings / tool calls per quota group | Retry storms |

Never log verbatim prompts, secret tokens, tool responses, or memory text in production. Use synthetic fixtures for content debugging, redact sensitive fields, and restrict log access/retention. For metrics, avoid high-cardinality raw `conversationId`/`turnId` labels; keep correlation IDs in controlled traces/logs rather than unbounded metric tags.

## 18. Fault-Injection Matrix: Test Failures at the Exact Boundary

| Test Scenario | How to Simulate | Expected Result |
| --- | --- | --- |
| Initial claim | Two requests with same key arrive concurrently | Only one gets `STARTED`; the other gets `RUNNING` |
| Same key, different payload | Resend with altered fingerprint | `CONFLICT`; model not invoked |
| Retry after completion | Simulate dropped HTTP response post-commit | Returns cached result; model call count unchanged |
| Clear pre-dispatch failure | Fake provider never received request | Retries per policy; no duplicates written |
| Post-dispatch timeout | Model executes yet client receives no result | `INDETERMINATE`; no blind retry |
| Repository save timeout **after commit** | Fake store writes then throws exception | Reconciliation sees committed write; no re-append |
| Repository save timeout **before commit** | Fake store throws before writing | Old snapshot intact; state reflects uncertainty cleanly |
| Two distinct `turnId`s on same conversation | Interleave reads and writes | Gate/version prevents lost updates |
| Advisor + manual write on same turn | Call `ChatMemory.add` alongside Advisor | Test catches duplicate messages in memory |
| `.messages(history)` + Advisor | Inspect final prompt | Test catches duplicated history in prompt |
| Client cancels SSE | Cancel after a few chunks | `PARTIAL`/`CANCELLED` state honors policy |
| Retry entire Flux | Intentionally apply unconditional `retryWhen` | Test demonstrates risk of re-running model/tools |
| Tool times out after side effect | Fake tool creates event then times out | Retry with same action ID creates no second event |
| Vector memory retry | Two writes for same source turn | No duplication with proper upsert/unique ID |
| Delete conversation mid-turn | Transition to `DELETING` while model runs | History is not resurrected after deletion |
| Two tenants with similar IDs | User B tries A's ID | ACL blocks before retrieval; no memory leak |
| Worker restarts mid-flight | Crash post-model before ledger commit | Moves to reconciliation; key not treated as new |

### 18.1. Testing Without Depending on Real LLM Output

Use a fake `ChatModel` that counts invocations and returns deterministic text, paired with a fake repository offering **pre-commit and post-commit failure modes**. For streaming APIs, use `StepVerifier` to check complete/error/cancel signals alongside memory and ledger readbacks.

Never write tests that merely assert the model "answered plausibly." A semantically reasonable answer can still come from a prompt containing duplicated history or a turn executed twice.

### 18.2. Asserting Actual Model Invocation Counts

```text
GIVEN turnId=t-42 does not exist yet
WHEN  two requests with the same key arrive concurrently
THEN  only one request is allowed to dispatch the model
AND   the other request receives RUNNING or equivalent status

GIVEN turnId=t-42 is already COMPLETED with saved response
WHEN  client retries same key and fingerprint
THEN  returns cached result
AND   modelInvocationCount(t-42) does not increment
AND   message count for turn t-42 does not increase
```

This is a behavioral test specification, not directly compilable JUnit code. Real systems also need concurrency tests, DB unique-constraint verification, cross-process retries, and provider-limit tests.

## 19. Five Hands-On Exercises

### Exercise A — Reproduce Duplicates Without Idempotency

1. Configure a `ChatClient` with `MessageChatMemoryAdvisor` and a test repository.
2. Send question U1 on conversation C1 and simulate the client missing the HTTP response.
3. Resend the same question in a new HTTP request **without `turnId`**.
4. Inspect C1 history, model call count, and stored messages.
5. Add `turnId`/atomic claiming and rerun the scenario.

**Pass criteria:** distinguishes a retry of the same turn from two identical-text turns, and proves the model does not run twice once `COMPLETED`.

### Exercise B — Simulate Pre-Commit and Post-Commit Timeouts

1. Build a fake store with two failure modes: throw **before writing** and throw **after writing succeeds**.
2. Reuse the same `turnId` in both cases; inspect the turn ledger and memory after failure.
3. Try blindly retrying via append to observe duplication.
4. Replace with `INDETERMINATE` status and a reconciliation workflow.
5. Verify `COMPLETED` is never reported without proof matching your commit definition.

**Pass criteria:** explains how the exact same exception can correspond to two distinct durable states.

### Exercise C — Coordinate Two Concurrent Turns

1. Seed C1 with `[U1,A1]`.
2. Launch T2 and T3 concurrently with distinct `turnId`s.
3. Force both to read the old snapshot and inspect the lost update.
4. Add a per-conversation gate and verify T3 runs only after T2 finishes per policy.
5. Repeat with two conversations C1/C2 to confirm users do not block each other globally.

**Pass criteria:** idempotency keys guard the same turn while gates/versions guard multiple turns on the same conversation; the two solve different failure modes.

### Exercise D — Streaming, Cancellation, and Safe Retries

1. Create a fake model emitting 5 sequenced chunks.
2. Have the client receive two chunks and cancel.
3. Inspect `ChatMemory.get(id)` and turn state without assuming the response finished.
4. Test wrapping the whole Flux in `retryWhen` in a test harness to count model invocations.
5. Design a client tracking `turnId` using a durable status/replay endpoint or clearly reporting lack of resume support.

**Pass criteria:** no repeated chunks or tools from unconditional retries; partial vs. completed states stay unambiguous.

### Exercise E — Side Effects, Privacy, and Cost

1. Create a mock ticket-creation tool accepting a unique `toolActionId`.
2. Make the tool time out after creating the ticket; retrying with the same ID must not create a second ticket.
3. Create users A/B; verify backend rejects B accessing A's `conversationId` even if B knows `turnId`.
4. Have A delete the conversation while a turn is running; verify memory is never resurrected.
5. Measure total model calls, embeddings, DB writes, and cost before/after adding idempotency.

**Pass criteria:** no out-of-policy duplicate side effects, no cross-tenant leakage, and metrics proving retry cost savings.

## 20. Review Questions

1. How does `turnId` differ from `conversationId`, `httpRequestId`, and `modelAttemptId`?
2. Why is identical message text insufficient to conclude two requests are a duplicate turn?
3. Does a timeout after sending a request to the model prove the provider never processed it?
4. How do duplicates in the memory repository differ from duplicates appearing only in prompts?
5. Why is a DB unique constraint needed instead of `if (!exists) insert`?
6. How should a retry with the same key yet a different fingerprint be handled?
7. Why must `INDETERMINATE` never automatically be treated as `FAILED_BEFORE_DISPATCH`?
8. When can a cached response from a `COMPLETED` turn be returned without re-calling the model?
9. Why is `ChatMemoryRepository.saveAll` not a delta-append operation?
10. Is atomic snapshot replacement enough to prevent lost updates between two distinct turns?
11. Why shouldn't you call `chatMemory.add(...)` manually for a turn already written by a Memory Advisor?
12. When can repository reads retry with backoff, and when do writes require reconciliation?
13. Why does wrapping an entire pipeline in `Flux.retryWhen(...)` risk calling models and tools twice?
14. Will a steady token stream necessarily terminate after 30 seconds under `Flux.timeout(Duration.ofSeconds(30))`?
15. Why does the client closing the connection not guarantee the provider stopped billing?
16. Is `turnId` at HTTP ingress enough to stop duplicate emails if a tool retries internally?
17. What does a transactional outbox solve, and what does it fail to guarantee regarding `ChatModel`?
18. How do you reconcile a turn if `ChatMemoryRepository` does not attach turn IDs to messages?
19. Once a conversation enters `DELETING`, which write paths must be blocked?
20. Which metrics distinguish HTTP retries, model retries, and tool retries?

**Takeaway:** in Spring AI Memory Advisors, **timeout does not mean failure**, and **identical text does not mean the same turn**. Issue a `turnId` per logical action, atomically claim before invoking the model, persist durable states, and serve cached results for retries after completion. For uncertain outcomes, **reconcile instead of blindly retrying**. Distinguish duplicates in prompts, `ChatMemoryRepository`, and tools/`VectorStore`; guard concurrent turns on the same `conversationId` with gates/versions, protect complete/error/cancel in streaming, and enforce authorization on every request. Only with these boundaries clear can retries boost reliability without multiplying data, side effects, and cost.

## References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): memory concepts, repositories, and Advisors by version.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): ordering, request/response scope, and active Advisors.
- [Project Reactor — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): retries, backoff, and distinguishing reactive error signals.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive request handling, streaming, and HTTP lifecycles.
