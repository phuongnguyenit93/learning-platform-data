# When Questions and Answers Are Persisted When a Model Call Fails in Spring AI

## 1. Problem: The User Asked a Question, Yet the Assistant Never Replied

An application uses `ChatClient` and `MessageChatMemoryAdvisor` to remember conversations:

```text
U1: I want to design a Java learning chatbot.
A1: You can start with ChatClient.

U2: I plan to store history in PostgreSQL.
A2: You can use a JDBC repository.

U3: How do I configure JDBC in detail?
    (Model provider times out; no complete answer)
```

The user sees "Unable to respond right now" and tries asking again. In the database, `U3` may already exist **without `A3`**. That is not necessarily a serializer bug: **questions and answers are persisted at two different points in time** in several Memory Advisor implementations.

If the application records state improperly, three issues emerge:

1. **Unpaired memory:** the next turn includes an unanswered `UserMessage`.
2. **Duplicate question on retry:** resending U3 can create two identical `UserMessage`s.
3. **UI vs. DB inconsistency:** sometimes the model answered yet the repository failed to write, so the UI shows A3 while memory does not.

This lesson belongs to the **Data Consistency** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, focusing on **"When Questions and Answers Are Persisted When a Model Call Fails."** The module covers managing context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`, storing/retrieving messages, window limits, extending semantic memory with Vector Stores, and controlling privacy, cost, and consistency.

**Core objective:** distinguish **when the system receives the question**, **when the model is called**, **when the model returns**, and **when memory actually commits**—then choose the right persistence policy when any step fails.

### After This Lesson, You Will Be Able To

- Explain the `before`/`after` lifecycle of `MessageChatMemoryAdvisor` in Spring AI lines using legacy `ChatMemory`.
- Determine memory state at each failure point: history read, user write, model call, response receipt, assistant write.
- Distinguish failures guaranteed not to have executed from **uncertain model outcomes** after a timeout.
- Design a **persist question immediately** or **commit complete turn only** policy with explicit trade-offs.
- Use `requestId`/idempotency, turn status, and business-data transactions.
- Handle streaming cancellation, tool calling, retries, short-circuiting Advisors, and concurrent requests.
- Write tests verifying actual repository contents rather than looking only at model output.
- Recognize differences with `VectorStoreChatMemoryAdvisor` and the Session Memory direction across versions.

## 2. Four Concepts That Must Not Be Conflated

| Event | Exact Meaning | What It Does NOT Prove |
| --- | --- | --- |
| **Request received** | API/controller received the user's request | That the model ran or the question committed to memory |
| **UserMessage added** | Memory write for U3 succeeded per repository contract | That the model processed U3 or A3 exists |
| **Model completed** | Downstream returned a valid response per active contract | That the AssistantMessage was durably persisted |
| **Response sent to client** | UI received partial or full output | That memory or transcript committed properly |

Also keep these distinct:

- **`ChatMemory`**: retained context state per policy, subject to window trimming.
- **`ChatMemoryRepository`**: persistence store for memory state; `saveAll` typically replaces the conversation's list.
- **Transcript/turn ledger**: application-designed business records tracking received turns, progress, and outcomes.
- **Vector Store**: documents/embeddings for semantic memory; not updated in the same transaction as ChatMemory by default.

**An HTTP 200 is not proof that memory committed; an HTTP 500 is not proof that the model never ran.**

## 3. Why Can't One Database Transaction Cover Everything?

A chat turn may involve:

```text
Database: read ChatMemory
Database: write UserMessage
External API: invoke LLM (network + provider)
Database: write AssistantMessage
Network: deliver HTTP/SSE response
```

In most architectures, an external LLM call **does not participate in the application database's ACID transaction**. If you wrap `@Transactional` around the entire network call:

- The transaction holds DB connections and locks while waiting on the model.
- The model provider may execute work even if your application rolls back.
- On timeout, it is unclear whether the provider finished or not.
- Bytes already sent to the browser cannot be rolled back like a DB statement.
- Tools with side effects (sending email, creating a booking) may have already completed.

```mermaid
flowchart LR
    A[HTTP request] --> B[DB: save received state]
    B --> C[LLM over network]
    C --> D[DB: save result]
    D --> E[Return response]
    C -. "Timeout / disconnect" .-> U[Unclear if model ran]
    D -. "DB error" .-> V[Model done yet memory uncommitted]
```

Policies must therefore define **commit boundaries** and **recovery mechanisms**, rather than promising "everything is atomic" merely because a transaction annotation is present.

## 4. Essential Behavior of MessageChatMemoryAdvisor

In the `MessageChatMemoryAdvisor` source across Spring AI's legacy API lines, the normal call path uses two phases:

**Pre-model phase (`before`):**

1. Resolve `conversationId` from Advisor context.
2. Read history via `chatMemory.get(conversationId)`.
3. Merge history and the current request into the prompt.
4. Extract current user/tool-response messages.
5. Call `chatMemory.add(conversationId, currentMessage)`.
6. Forward the request to the next Advisor/model.

**Post-model phase (`after`):**

1. Receive `ChatClientResponse` from downstream.
2. Extract assistant outputs from `ChatResponse` when available.
3. Call `chatMemory.add(conversationId, assistantMessages)`.
4. Return the response to `ChatClient`.

In this normal flow, **the question is written before the model finishes**, while the assistant message is written after a result arrives. That implementation detail directly shapes memory state on failure.

```mermaid
sequenceDiagram
    autonumber
    participant U as User/API
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel
    U->>A: U3, conversationId
    A->>M: get(conversationId)
    M->>R: findByConversationId
    R-->>M: [U1,A1,U2,A2]
    M-->>A: History
    A->>M: add(conversationId, U3)
    M->>R: saveAll / write U3
    R-->>M: Write success
    A->>L: Prompt containing history and U3
    alt Model succeeds
        L-->>A: A3
        A->>M: add(conversationId, A3)
        M->>R: write A3
        R-->>M: Write success
        A-->>U: A3
    else Model fails before response
        L--xA: Exception
        Note over M,R: U3 may already be saved; A3 is absent
        A--xU: Exception
    end
```

**Scope of this claim:** the diagram depicts legacy `MessageChatMemoryAdvisor` with `before`/`after` per inspected source/Javadoc. Do not assume it holds for **every Memory Advisor**, every release, every streaming path, or every tool-loop setup. When business logic depends on exact write timing, verify against the actual JAR/implementation running in your project.

### A Common Documentation Misreading

Phrases like "the Advisor saves user and assistant messages after a turn completes" may describe **what data ends up stored**, not a guarantee that **both messages are written together only after the model returns**. Always separate **"what gets saved"** from **"when it gets saved."**

## 5. Successful Execution of One Turn

Starting from empty memory and a simple user message:

```text
t0: API receives U1
t1: MemoryAdvisor.get(id)                 => []
t2: MemoryAdvisor.add(id, U1)             => [U1]
t3: ChatModel processes request
t4: ChatModel returns A1
t5: MemoryAdvisor.add(id, A1)             => [U1, A1]
t6: ChatClient returns response to controller
t7: Controller sends content to user
```

If `MessageWindowChatMemory` caps message count, `get` after the turn completes may return **the retained subset of history**, not necessarily the full list since thread creation. Throughout this lesson, to isolate failure states clearly, assume the window is large enough that no eviction occurs.

Do not rely on `t7` as sole proof of `t5` when your app has response serialization, caching, retries, or another persistence adapter.

## 6. Failure Map: When Does U Exist, and When Does A Exist?

This table covers the standard `MessageChatMemoryAdvisor` call path without other Advisors altering lifecycle. Entries describe **which mutations had a chance to run**, not database atomicity on partial write failure.

| Failure Point | New UserMessage | New AssistantMessage | Observable Outcome |
| --- | --- | --- | --- |
| Auth fails before reaching Advisor | Not written | Not written | No new turn in memory |
| `get(id)` fails | Not written | Not written | History cannot be assembled |
| `add(id,U)` fails before model | Unknown if partial write | Not written | Model likely not called |
| After `add(id,U)` succeeds, model times out | **U exists** | No A from `after` phase | History contains an unanswered user message |
| Model throws exception | **U exists** | No A from `after` phase | Error propagates; question remains |
| Model returns response, `add(id,A)` fails | **U exists** | A commit uncertain | Model succeeded yet caller sees an error |
| Both writes succeed, sending HTTP response fails | **U exists** | **A exists** | DB complete; client may not know |
| Client retries after timeout | Duplicate U possible | Duplicate A possible if retry re-runs | Must identify turn by request ID |

### What Does "Write Failed" Actually Mean?

If a repository throws an exception, never automatically assume the data **was definitely not written**. For example, a network timeout at commit can occur after the database already applied the change. With snapshot-replacing repositories, an unversioned retry can even overwrite messages from another request.

Distinguish **confirmed outcomes** from **states needing reconciliation**.

## 7. A Model Failure Does Not Mean "The Model Never Ran"

Separate failure types:

| Failure | Do We Know Whether the Provider Processed It? | Recommended Handling |
| --- | --- | --- |
| Pre-network validation error | Usually known not sent to provider | Return client error; keep policy clear for any saved U |
| Invalid auth / API key | Provider usually rejects pre-inference | Do not fake A; log error category and check U state |
| Confirmed rate limit | Provider rejected request | Controlled retry per backoff policy |
| Connection refused / unreachable | Likely never reached provider (verify network layer) | Classify as transport failure |
| Read timeout after sending request | **Uncertain** whether provider finished | Mark `UNKNOWN`; do not unconditionally rerun |
| Disconnect mid-stream | Provider generated at least partial output | Enforce clear partial/cancel policy |
| Process crash while receiving response | May have produced A before committing | Reconcile / inspect turn ledger |
| Output blocked by content filter / special finish reason | Response arrived, not necessarily a valid answer | Classify outcome rather than checking non-null only |

When a request times out, **not knowing whether the model produced output** differs from **knowing the model was never called**. That is why client-side database transactions alone cannot promise exactly-once model invocation.

## 8. Is an Unpaired UserMessage Always "Bad" Data?

Not necessarily. A `UserMessage` can intentionally be saved before the assistant replies to:

- Record the user's real intent.
- Display the sent question even when the model fails.
- Allow the user to resume or request a retry.
- Support state diagnostics.

However, if memory immediately feeds that unpaired `U3` into the next prompt with no status, the model may treat it as a pending question or answer U3 before handling U4:

```text
Memory after error:
  U1, A1, U2, A2, U3

User sends:
  U4: "Okay, answer the next question."

Prompt:
  U1, A1, U2, A2, U3, U4
```

This sequence is structurally valid yet **differs** from completed history. The application must choose whether to:

1. Keep unpaired U3 as part of the dialogue.
2. Mark `FAILED/UNKNOWN` status in a business store.
3. Keep U3 in the transcript yet **exclude it from the model prompt view** until resolved.
4. Let the user click Retry on U3 with the same request ID.
5. Ask the user whether to continue from U3 or skip it.

**Never insert a fake `AssistantMessage("Model failed")` into memory as if the model answered** when it is merely an infrastructure notice. If the UI needs to show an error, represent it in a separate status event.

## 9. Three Common Persistence Policies

### Policy A — Persist Question Immediately, Persist Answer on Success

```text
RECEIVED
  -> save U
  -> invoke model
  -> save A
  -> COMPLETED
```

This closely mirrors legacy `MessageChatMemoryAdvisor`'s `before`/`after` lifecycle.

**Pros:** never loses track of an accepted question if the model fails after U commits; fits UIs showing sent requests.

**Cons:** can leave unpaired U without A, requiring recovery or status separation.

### Policy B — Persist U/A Pair Only After Model Success

```text
RECEIVED (turn ledger)
  -> invoke model
  -> obtain A
  -> atomic commit [U,A] to canonical transcript
  -> COMPLETED
```

**Pros:** model prompt history only contains turns considered complete by application rules.

**Cons:** without a turn ledger, requests vanish on model failure; if the model succeeds yet DB commit fails, recovery is needed.

### Policy C — Persist State-Driven Events and Build a Separate History View

```text
TurnEvent:
  USER_SUBMITTED
  MODEL_REQUESTED
  MODEL_OUTPUT_READY / MODEL_FAILED / MODEL_RESULT_UNKNOWN
  TURN_COMMITTED
  TURN_CANCELLED

Prompt view:
  Only messages matching policy (e.g. completed turns).
```

**Pros:** ideal when auditing, recovery, retries, tool loops, and streaming matter; explicit state everywhere.

**Cons:** requires dedicated schema, transactions, indexing, view filtering, and orchestration—not just flipping a flag on `MessageWindowChatMemory`.

| Requirement | Policy to Consider |
| --- | --- |
| Simple chatbot accepting unpaired U | A |
| Only include completed turns in prompts | B or C |
| Need audit/resume/timeout distinction | C |
| Need full transcript retention | B/C with transcript source of truth |
| Only want to limit context size | View/compaction without deleting source events |
| Tools with side effects | C plus idempotency/outbox for side effects |

No single policy fits every application.

## 10. Distinguishing "Memory Write" from "Turn Commit"

`ChatMemory.add(conversationId, messages)` may be called multiple times for one turn. By contrast, a **turn commit** is an application-defined concept, e.g.:

> "A turn is complete when the question, valid response, and metadata are consistently persisted in the authoritative store."

Two distinct operations:

```text
chatMemory.add(id, U)            -> Memory has seen U
chatMemory.add(id, A)            -> Memory has seen U,A

turnLedger.commit(id, requestId) -> Business state confirms the turn
```

`ChatMemoryRepository` has no built-in `status=COMMITTED`, `requestId`, or `modelCallId` fields under a universal contract. Getting those requires an application layer or Session Memory with appropriate event payloads.

### Keep the Source of Truth Clear

If you only have `MessageWindowChatMemory` with `maxMessages=10`, old messages get evicted from the repository on `add`. An evicting memory **must not** serve as the complete audit transcript.

Handling failures cleanly often requires:

- **Turn ledger**: tracks per-request state.
- **Canonical transcript**: stores committed messages in order.
- **Prompt view**: selects eligible messages from the transcript.
- **ChatMemory**: working memory if still using legacy Advisors.
- **Vector Store**: independent semantic memory with separate updates and deletes.

## 11. Standard Configuration with MessageChatMemoryAdvisor: Know Its Limits

Legacy `ChatMemory` API example in Spring AI 1.x/2.x:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI learning assistant. Answer in English.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

On each call:

```java
String result = chatClient.prompt()
        .user("How do I configure ChatMemoryRepository?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
```

**Notes:**

- `authorizedConversationId` must be server-authenticated and authorized, never a raw user-supplied string.
- Do not manually call `chatMemory.add(...)` before or after the same turn if the Advisor already manages that lifecycle.
- Do not assume U/A are written in a single transaction.
- `maxMessages(20)` caps messages and does not guarantee room for a U/A pair if the window is small and tool messages proliferate.
- When upgrading to Spring AI 2.1+, review deprecated memory APIs and Session Memory; the snippet above illustrates legacy usage.

## 12. Inspecting Memory State After Model Failure

A lab should use a **stub ChatModel throwing an exception** and an in-memory repository—no production API key needed.

Test scenario:

```text
Given:
  conversationId = "failure-test-A"
  memory = []
  ChatClient with MessageChatMemoryAdvisor(memory)
  Stub ChatModel throws exception on call()

When:
  client.prompt().user("U1").advisors(id).call()

Then:
  client call throws exception.
  memory.get("failure-test-A") is inspected.

Expected under the investigated before/after implementation:
  Contains UserMessage("U1") if before.add succeeded.
  Contains no AssistantMessage since after received no response.
```

This scenario is a **contract test for a specific implementation/version**, not an assertion about every Spring AI release. If test results differ, check the exact class/JAR, Advisor order, caches/guards, and exception type before "patching" memory.

### Testing Two Consecutive Calls

```text
Call 1: U1 -> model failure
Memory may be [U1]

Call 2: U1 (retry) -> model success -> A1
Memory may be [U1, U1, A1]
```

The application must decide whether such duplication is acceptable. Legacy `MessageChatMemoryAdvisor` provides no **business-request idempotency key** inside the basic `ChatMemory` contract.

## 13. When Failure Happens Writing UserMessage, Does the Model Run?

In the `before` flow, `chatMemory.add(conversationId, U)` runs **before** `chain.nextCall(...)`. If `add` throws an exception, the request normally does not reach the model down that chain.

However, a repository exception **does not always mean the write did not commit**. For example:

```text
DB persists U on server
  -> network drops before ACK returns to application
  -> repository adapter throws timeout
  -> Memory Advisor skips calling model
```

Now the repository may hold U even though the model was never called. How to handle it:

1. Record `requestId`/turn state beforehand or via a controlled write path if required.
2. Query and reconcile after errors rather than assuming "write failed means no data exists."
3. Avoid blindly retrying `saveAll` when concurrent requests share the conversation ID.
4. Use optimistic concurrency or queuing for concurrent requests.

**Never invoke the model down an alternate bypass path after `before` fails** just to "salvage the answer"; doing so skips memory and security logic in the chain.

## 14. When the Model Succeeds Yet Writing AssistantMessage Fails

This is an often-overlooked failure window:

```text
t0: U3 is already saved.
t1: Model produces valid A3.
t2: Advisor after calls ChatMemory.add(A3).
t3: Repository throws a write error.
t4: Caller may receive an exception.
```

At least three actual outcomes are possible:

1. **A3 was not written:** history has unpaired U3.
2. **A3 was written yet the ACK was lost:** history has U3/A3, yet the caller sees an error.
3. **Interleaved write:** another request updated the same conversation and messages got overwritten or scrambled.

On retry, do not immediately call the model again. First check **whether the turn status/response was already saved**. If valid A3 exists from the first attempt, run persistence/reconciliation rather than generating a brand-new A3 at extra token cost.

### Essential Data to Retain

- `requestId`/turn ID.
- Authorized `conversationId`.
- Valid U and A payloads (where permitted to store).
- Model start/end timestamps.
- Commit status.
- Categorized failure reason without logging secrets.
- Provider request ID/usage if available and allowed.

An in-memory response cache helps brief retries but does not survive crashes. Strict requirements call for a durable result store or event/outbox.

## 15. When the Response Reached the UI Yet Is Missing from Memory

Streaming exposes this most clearly, though synchronous HTTP can hit it too if custom code flushes output before persistence.

```text
Browser: already displays "You can use JdbcChatMemoryRepository..."
Database: holds only the question.
Browser sends next question: "Explain that example."
Model: lacks the prior A in memory.
```

To avoid conflating **answered** with **persisted**, track distinct statuses:

```text
MODEL_COMPLETED  -> model produced an answer
PERSISTING       -> writing canonical transcript/memory
COMMITTED        -> data committed per policy
DELIVERED        -> client received data (does not mean read)
```

These are **application-designed states**, not standard Spring AI enums.

If UX requires guaranteed memory persistence before showing final results, commit before emitting `DONE` or use a non-streaming response post-commit. You cannot retroactively turn an SSE stream that already sent chunks into an un-sent synchronous response.

## 16. An Explicit Turn State Machine

Instead of inferring state purely from message counts in ChatMemory, design a **turn ledger**:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> MODEL_RUNNING: Call starts
    MODEL_RUNNING --> MODEL_READY: Valid response received
    MODEL_RUNNING --> FAILED: Confirmed error, no response
    MODEL_RUNNING --> UNKNOWN: Timeout/lost ACK, uncertain result
    MODEL_RUNNING --> CANCELLED: Cancelled per policy
    MODEL_READY --> COMMITTED: Saved U+A successfully
    MODEL_READY --> PERSIST_PENDING: Repository error/lost ACK
    PERSIST_PENDING --> COMMITTED: Reconciliation succeeded
    PERSIST_PENDING --> UNKNOWN: Commit uncertain
    UNKNOWN --> COMMITTED: Evidence shows result was saved
    FAILED --> [*]
    CANCELLED --> [*]
    COMMITTED --> [*]
```

### Why Is the `UNKNOWN` State Needed?

Sending a request and losing connection leaves it unclear whether the provider produced output. Marking `FAILED` and auto-retrying can trigger duplicate model calls or unwanted side effects. `UNKNOWN` forces recovery logic to inspect known evidence before deciding whether to retry.

### States Require Explicit Transition Rules

| State | Allowed Actions | Forbidden Assumptions |
| --- | --- | --- |
| `RECEIVED` | Authenticate, validate request, prepare history | That model was called |
| `MODEL_RUNNING` | Track timeouts, await result | That a response will arrive |
| `MODEL_READY` | Commit U/A or write outbox | That U/A is durable |
| `PERSIST_PENDING` | Idempotently retry persistence | That model needs re-calling |
| `FAILED` | Inform user of confirmed failure; apply retry policy | That an AssistantMessage exists |
| `UNKNOWN` | Reconcile, apply timeout policy, bounded auto/manual decision | That provider definitely skipped work |
| `COMMITTED` | Serve saved response; continue dialogue | That client definitely received it |
| `CANCELLED` | Record cancel state; handle partial data | That all upstream work stopped |

## 17. Minimal Turn Ledger Schema Design

Example application-managed fields:

```text
conversation_turn
  tenant_id
  conversation_id
  turn_id
  client_request_id
  input_hash
  status
  user_text_ref / encrypted_user_payload
  assistant_text_ref / encrypted_assistant_payload
  model_profile
  model_request_id
  error_category
  created_at
  updated_at
  committed_at
  version
```

**Recommended data invariants:**

- Appropriate unique key, e.g., `(tenant_id, conversation_id, client_request_id)`.
- Derive user/tenant from authenticated context, never trusting the client body.
- `input_hash` detects reusing a request ID with a different payload.
- `version` supports optimistic concurrency/state transitions.
- Only policy-valid turns enter the **committed transcript view**.
- Retention and encryption matched to data sensitivity.
- Separate `MODEL_READY` from `COMMITTED`.

### Be Careful with Unique Keys

If a client reuses the same `requestId` for different content, never silently return the old answer. Compare hashes/request metadata and return an appropriate conflict. `conversationId` alone does not distinguish two different turns.

## 18. Java Example: Call Model First, Commit U/A Pair Later via a Custom TurnStore

To demonstrate a **commit only completed turns to history** policy, we call `ChatModel` directly without attaching `MessageChatMemoryAdvisor` on this path. The interfaces below belong to a **custom application layer**, not Spring AI core.

### 18.1. Turn Storage Contract

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

interface TurnStore {

    // Must be atomic + unique per conversation/requestId.
    TurnReservation reserve(String conversationId, String requestId,
                            String inputHash);

    // Returns only committed history readable by the current user.
    List<Message> committedHistory(String conversationId);

    // Within ONE business DB transaction:
    // append U/A to canonical transcript + mark COMMITTED.
    void commitTurn(String conversationId, String requestId,
                    UserMessage user, AssistantMessage assistant);

    // Record failure/UNKNOWN via version-checked status update.
    void markUnknown(String conversationId, String requestId,
                     String errorCategory);
}

record TurnReservation(boolean newlyReserved,
                       boolean alreadyCommitted,
                       String committedAnswer) {}
```

**Note:** this is an illustrative interface requiring a real database implementation for durability. Never treat empty stub methods as real idempotency. `reserve(...)` must verify authorization before or inside the transaction, enforce unique keys, handle locks/versions, and distinguish in-progress requests from committed ones.

### 18.2. Turn-Coordinating Service

```java
import java.util.ArrayList;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

final class AtomicTurnChatService {

    private final ChatModel chatModel;
    private final TurnStore turnStore;
    private final ConversationAccessGuard accessGuard;

    AtomicTurnChatService(ChatModel chatModel,
                          TurnStore turnStore,
                          ConversationAccessGuard accessGuard) {
        this.chatModel = chatModel;
        this.turnStore = turnStore;
        this.accessGuard = accessGuard;
    }

    String reply(String authenticatedUserId,
                 String conversationId,
                 String requestId,
                 String question,
                 String inputHash) {

        // Never read history before verifying permissions.
        accessGuard.verifyCanWrite(
                authenticatedUserId, conversationId);

        TurnReservation reservation =
                turnStore.reserve(conversationId, requestId, inputHash);

        if (reservation.alreadyCommitted()) {
            return reservation.committedAnswer();
        }
        if (!reservation.newlyReserved()) {
            // A request with the same ID is in progress or UNKNOWN.
            throw new IllegalStateException(
                    "Request is in progress or needs reconciliation");
        }

        var messages = new ArrayList<Message>();
        messages.add(new SystemMessage(
                "You are a Spring AI learning assistant. Answer in English."));
        messages.addAll(turnStore.committedHistory(conversationId));
        UserMessage user = new UserMessage(question);
        messages.add(user);

        ChatResponse response;
        try {
            response = chatModel.call(new Prompt(messages));
        }
        catch (RuntimeException modelError) {
            // After timeout, provider execution may be UNKNOWN.
            // Do not auto-retry the model here.
            try {
                turnStore.markUnknown(conversationId, requestId,
                        modelError.getClass().getSimpleName());
            }
            catch (RuntimeException stateError) {
                modelError.addSuppressed(stateError);
            }
            throw modelError;
        }

        if (response == null || response.getResult() == null) {
            turnStore.markUnknown(conversationId, requestId,
                    "EMPTY_MODEL_RESULT");
            throw new IllegalStateException("Missing model result");
        }

        AssistantMessage assistant = response.getResult().getOutput();

        if (assistant == null || assistant.getText() == null) {
            turnStore.markUnknown(conversationId, requestId,
                    "NON_TEXT_RESPONSE");
            throw new IllegalStateException(
                    "Expected text-only assistant response");
        }

        // If commit fails, do NOT auto-retry the model.
        // Reconcile via requestId/turn status before another attempt.
        turnStore.commitTurn(conversationId, requestId, user, assistant);

        return assistant.getText();
    }
}

interface ConversationAccessGuard {
    void verifyCanWrite(String authenticatedUserId, String conversationId);
}
```

This snippet demonstrates **coordination independent of legacy Memory Advisors** for text-only chat without tool calls. It is not yet a complete multi-replica or streaming solution. In production, `TurnStore` must enforce per-conversation ordering, transactional commits, and request ID mapping; `ConversationAccessGuard` needs real authorization enforcement. Compute `inputHash` from a verified canonical payload rather than trusting a client-supplied hash.

**Never combine `MessageChatMemoryAdvisor` on the same call** if it also loads/saves U/A; doing so creates two history owners and breaks the "commit pair together" policy.

### Why Not Put `@Transactional` Around `chatModel.call`?

`commitTurn` is the DB transaction that needs atomicity: appending U/A + setting `status=COMMITTED`. The network model call belongs **outside** long database transactions. `reserve` and `commitTurn` each run short transactions, with the interval between them tracked via turn state.

## 19. Limitations of the Commit-After-Model Example

Even with atomic `commitTurn`, several issues remain:

1. **Model returns response, then JVM crashes before commit:** A can be lost if not persisted elsewhere.
2. **DB commit succeeds, then ACK to service drops:** caller may throw even though data committed.
3. **Two turns on the same ID run concurrently:** both can build prompts from the same history snapshot.
4. **Model returns tool calls:** `getText()` may be empty in a tool round; a text-only flow must reject or enter tool execution.
5. **Client retries with same ID:** `reserve` must distinguish committed, in-progress, unknown, and payload mismatch.
6. **Sensitive response data:** needs retention, encryption, ACLs, and no full-text logging.
7. **Provider usage may be absent:** do not default missing cost/token counters to 0.
8. **Window compaction:** if the history source is a canonical transcript, select a bounded view before building the Prompt.

Thus "write only after model" settles **one timing choice**, not full distributed consistency.

## 20. Preserving Responses on Commit Failure: Outbox or Pending State

A stronger architecture adds a durable `MODEL_READY` save before updating projections:

```text
ChatModel returns A
  -> DB transaction: save A to turn result + status MODEL_READY
  -> DB transaction: append U/A to canonical transcript, COMMITTED
  -> outbox event "TURN_COMMITTED"
  -> worker updates ChatMemory view / Vector Store
```

If the turn ledger and canonical transcript live in the **same database engine** with suitable transactions, one transaction can append messages and mark committed together. If `ChatMemoryRepository` or Vector Store resides on **another storage system**, a single SQL transaction cannot span them all automatically.

### Transactional Outbox

When updating a Vector Store after commit, write an **outbox event** in the same DB transaction as the source data:

```text
Transaction:
  INSERT committed U/A
  UPDATE turn status
  INSERT outbox event
COMMIT

Worker:
  READ outbox
  UPSERT semantic memory (idempotent)
  MARK event processed
```

If the worker crashes after upserting yet before marking the outbox processed, the event will be reprocessed. Therefore use **stable document IDs / idempotent upserts**, never assuming queues deliver exactly once.

### Do Not Unconditionally Create Semantic Memory from Failed Requests

Even if the model never answered, U might contain user-stated facts. Still, embedding/persisting them long-term must follow **content and privacy policies**, not merely the event of U being saved. A failed prompt containing a secret must not automatically enter permanent Vector Store memory.

## 21. Idempotency Differs from `conversationId` and Retry Counts

You need three distinct identifiers:

| Key | Scope | Purpose |
| --- | --- | --- |
| `conversationId` | Entire thread | Selects history and policy |
| `requestId` / idempotency key | One specific send intent | Identifies retries of the **same turn** |
| `attemptId` | One execution attempt | Diagnoses model/provider/DB attempts |

Example:

```text
conversationId = "thread-A"
requestId      = "request-U3"
attemptId      = "try-1"

Client timeout -> retry
conversationId = "thread-A"
requestId      = "request-U3"   <-- stays the same
attemptId      = "try-2"       <-- may change
```

If the first attempt already committed A3, a retry with the same `requestId` must return the stored result (subject to current permissions) and **not call the model again**. If the first attempt is `UNKNOWN`, do not immediately re-invoke without a verification/authorization policy.

**Sending identical text is not enough to identify the same turn.** A user may intentionally ask the exact same question twice. Content hashes only serve as supporting checks; `requestId` is the business key agreed by client and server.

## 22. Retry Policy by Failure Point

| Scenario | What to Retry? | What to Avoid |
| --- | --- | --- |
| Validation fails before model | Fix input/config | Endless retries of invalid data |
| Provider returns 429 with Retry-After | Retry call honoring quota/backoff | Synchronized retry storms |
| Model times out, outcome unclear | Reconcile first; optional business retry | Claiming provider definitely never ran |
| Model produced A, DB write fails | **Retry persistence** idempotently | Re-calling model just to get a fresh A |
| DB times out after commit | Query by request ID/status | Re-inserting U/A |
| HTTP response fails after commit | Return committed result on retry | Creating a new turn because UI missed it |
| Vector upsert fails | Retry outbox / idempotent projection | Re-committing canonical transcript |
| Tool caused side effect, then request timed out | Check tool idempotency/state | Blindly re-invoking the tool |

An HTTP retry policy does not guarantee exactly-once side effects. For actions like booking tickets or sending emails, enforce idempotency at the **tool service itself** whenever possible, not only in memory.

## 23. Concurrent Handling of Two Turns on the Same `conversationId`

Suppose A and B share a conversation:

```text
A: read H
B: read H
A: save U_A
B: save U_B
A: model -> A_A
B: model -> A_B
B: save A_B
A: save A_A
```

Memory can end up as:

```text
[H, U_A, U_B, A_B, A_A]
```

This order does not pair U/A sequentially; with a read–modify–write repository, one turn can even be lost entirely.

**Schedulers or Advisor ordering do not create a conversation lock.** For consistency:

- Serialize turns per conversation ID via a queue/actor/lock suited to your deployment scope.
- Use versioning/optimistic concurrency per commit and safely retry commit-level conflicts.
- Assign server-generated `turn sequence` numbers instead of relying solely on timestamps.
- Prevent turn B from reading A's `MODEL_RUNNING` state as completed history if policy requires completed turns.
- Define UI display order and commit order, especially with streaming.

Across multiple replicas, `synchronized` in one JVM is not a cluster-wide lock. When strict ordering is needed, use shared coordination.

## 24. Streaming: Displaying Tokens Is Not Committing AssistantMessage

With `ChatClient.stream().content()`, the model emits text chunks:

```text
U3 received.
Model emits:
  chunk 1: "You"
  chunk 2: " can"
  chunk 3: " use JDBC..."
Client receives chunks 1, 2.
Network drops before chunk 3.
```

Questions to answer:

1. Does the Advisor save the user message before opening the stream?
2. Is the assistant output aggregated/saved when the publisher **completes** or in another callback?
3. If the subscriber **cancels**, does the final persistence callback run?
4. If the model emits `onError`, what state remains in memory?
5. If chunks streamed yet final persistence fails, what does the UI show?
6. If the provider stops due to content filters or tool calls, does business logic treat that as a "complete" response?

`MessageChatMemoryAdvisor` source aggregates stream responses for the `after` branch in current lines; however, actual write timing under **cancel/error/empty stream** must be tested on your exact version. Never assume `doFinally` always has a valid `AssistantMessage` to pass to `chatMemory.add`.

### Sample Streaming Policy

```text
Stream started       -> Turn status STREAMING
Chunk sent           -> UI renders; do not write DB per chunk
Stream complete      -> Validate final response
Response valid       -> Commit U/A or mark MODEL_READY
Commit success       -> Emit DONE/COMMITTED event
Stream cancel/error  -> Mark CANCELLED/UNKNOWN per contract
```

This is an application-designed protocol. If you persist partial responses, mark them clearly in the transcript/audit store—**never disguise a partial output as a final `AssistantMessage`**.

## 25. Why Not Write the Assistant Message on Every Chunk?

Anti-pattern:

```java
return modelText.doOnNext(chunk ->
        chatMemory.add(conversationId,
                new AssistantMessage(chunk)));
```

This creates:

- Hundreds of synchronous DB writes on reactive signal threads.
- Dozens of fragmented `AssistantMessage`s for one turn.
- Continuous eviction in `MessageWindowChatMemory`.
- Unrecoverable partial fragments on mid-stream errors.
- Duplicate messages on retry/cancel.
- Unnecessary I/O cost and contention.

Instead, buffer chunks per **turn** in bounded memory and persist at the defined completion boundary. With tool calls, media, or multi-generation assistant messages, never merely concatenate `Flux<String>` and claim you reconstructed the entire response.

## 26. Blocking Synchronous I/O on Reactive Paths

When manually coordinating `ChatMemoryRepository` reads/writes in WebFlux, calling blocking APIs on event-loop threads causes stalls.

Offload pattern:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<List<Message>> loadHistory(String conversationId) {
    return Mono.fromCallable(() -> chatMemory.get(conversationId))
            .subscribeOn(Schedulers.boundedElastic());
}

Mono<Void> persistTurn(String conversationId,
                       List<Message> completedTurn) {
    return Mono.fromRunnable(() ->
                    chatMemory.add(conversationId, completedTurn))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
```

This illustrates a **self-orchestrated** service, not advice to add extra `chatMemory.add` calls around an active `MessageChatMemoryAdvisor`. If using a built-in Advisor with its own scheduler, verify actual call/stream execution and schedulers before wrapping further.

**Never use `Mono.just(chatMemory.get(id))` to "go reactive"**: `get` runs eagerly before creating the Mono. And never fire-and-forget `subscribe()` on writes while telling the client it committed; link publishers into a controlled lifecycle or use a durable outbox/job.

## 27. Tool Calling: One Question Can Involve Multiple Model Rounds

With tool calling:

```text
User U3
  -> Model: Assistant tool call
  -> Tool: result
  -> Model: Assistant final answer A3
```

If a tool succeeds against an external system and a later step fails, the Memory Advisor may lack a final A3. Yet a real side effect (like creating a booking) **already happened**. A simple U/A persistence policy cannot describe the full business state.

Spring AI 2.1 documentation notes that `MessageChatMemoryAdvisor` sits outside `ToolCallingAdvisor` by default; it reads history once and saves **the user message and final assistant response**, without persisting intermediate tool messages automatically. Configuring the Advisor inside the loop to capture tool messages requires repository support for those message types and dedicated testing.

### When a Tool Succeeds Yet the Final Model Call Fails

```text
U3: "Create a study reminder"
Tool: Reminder created in calendar
Final model call: TIMEOUT
Memory: may hold only U3
Business side effect: REMINDER ALREADY CREATED
```

Never blindly retry the whole tool loop. Use tool idempotency, dedicated turn-ledger events, and reconciliation. A `ChatClient` error does not prove the reminder was never created.

## 28. Short-Circuiting Advisors and Memory Effects

A guard, quota, or cache Advisor may return early without calling the model.

```text
AuthorizationGuard -> MessageChatMemoryAdvisor -> ChatModel
```

If the Guard blocks before calling `nextCall`:

- The downstream Memory Advisor never runs.
- No `before.add(U)` happens in that Memory Advisor.
- The model is never invoked along that branch.

Conversely:

```text
MessageChatMemoryAdvisor -> CacheAdvisor -> ChatModel
```

If `CacheAdvisor` returns an early hit, the Memory Advisor may have already saved U in `before`, and `after` may save the cached assistant response if valid. **You cannot assume memory is written only when the model actually executes.**

| Chain | Outcome | What to Verify |
| --- | --- | --- |
| Guard → Memory → Model | Guard rejects | No memory read/write |
| Memory → Guard → Model | Guard throws | U may already be written |
| Cache → Memory → Model | Cache hit | Downstream memory misses the turn |
| Memory → Cache → Model | Cache hit | Upstream memory may store U/A from cache |
| Memory → Model | Model fails | Unpaired U possible |
| Memory → Model | Model succeeds, after-write fails | A may be uncommitted |

**Advisor ordering is part of consistency and privacy policy.** Enforce authorization at the service/API boundary before any Memory Advisor touches the repository, rather than relying only on a late guard near the model.

## 29. VectorStoreChatMemoryAdvisor Has Different Persistence Semantics

`VectorStoreChatMemoryAdvisor` retrieves memories via similarity search and writes documents into a `VectorStore` instead of `ChatMemoryRepository`.

Spring AI 2.1 docs describe the general flow:

1. Search memories for the same conversation ID relevant to the question.
2. Append retrieved memories to the system prompt.
3. Write the **UserMessage** to the Vector Store.
4. When downstream returns a response, write the **AssistantMessage**.

Thus on model failure, the **user document may already be embedded and saved**, while the assistant document is absent. Failures can also arise from the embedding service, vector writes, metadata filters, or indexing, not solely from `ChatModel`.

### Vector Store–Specific Consequences

- No atomicity between the two `Document` writes.
- ANN indexes may lag, so immediate queries right after writing miss the record.
- Metadata filtering by `conversationId` must be enforced in the backend, yet it **is not authorization**.
- Retrying the same question can create duplicate documents unless deterministic IDs / idempotent upserts are used.
- Calling `ChatMemory.clear(id)` does not automatically delete stored vectors.
- Failed user inputs can linger in long-term retrieval; define explicit retention and privacy policies.

If your policy is "only write long-term memory after a completed turn," turning on VectorStore Chat Memory by default is not enough; build a controlled commit pipeline or verify the exact implementation behavior.

## 30. Privacy When Persisting Questions Before Calling the Model

Some content should not be retained long, even if the model fails:

```text
U3: "My temporary password is ..."
Model call: failed
Memory: may still hold U3.
```

Risks:

1. Sensitive data gets persisted before storage policies inspect it.
2. The model never processed it yet the DB keeps it.
3. Error logs dump the entire U3 payload.
4. A semantic memory writer embeds U3, extending its retention.
5. Another account guesses the conversation ID and reads history if authorization is missing.

### Mitigations

- Authorize **before** any Memory Advisor reads or writes.
- Define allowed message types; mask/redact sensitive values where appropriate.
- Bound retention for failed questions and pending data.
- Keep secrets out of error messages in request status / turn ledgers.
- Implement deletion workflows covering ChatMemory, canonical transcripts, Vector Stores, summaries, caches, logs, and replicas in scope.
- Apply encryption, ACLs, and backup policies proportional to sensitivity.

**Early persistence aids auditing yet expands data-protection responsibility**, even when the model never answered.

## 31. Observing the Right Timestamps and Milestones

Track per-phase metrics without logging full prompts:

```text
request.id                  = ...
conversation.id.masked      = ...
turn.status                 = MODEL_RUNNING / COMMITTED / UNKNOWN
memory.read.started         = ...
memory.read.finished        = ...
user.write.confirmed        = true/false/unknown
model.invocation.started    = ...
model.invocation.finished   = ...
model.finish.reason         = ... (if provided)
assistant.write.confirmed   = true/false/unknown
response.delivered          = true/false/unknown
model.input.tokens          = ... (if provided)
model.output.tokens         = ... (if provided)
```

These fields are an **application-designed observability schema**, not official Spring AI property names.

### What to Inspect During an Incident

- Stack traces and exception classes without logging secrets.
- Timestamps before/after each repository call.
- `requestId`, target store, and write attempt count.
- Provider request ID if available.
- Conversation version / turn sequence.
- Any automatic retries in the HTTP client, model SDK, or other Advisors.
- Guards or caches running before or after the Memory Advisor.
- Any tool side effects executed prior to failure.
- Streamed chunks and cancellation signals.

Never use HTTP send counts to measure model invocations when retries or tool loops exist.

## 32. Failure Window Test Matrix

| Case | Failure Point | What to Verify |
| --- | --- | --- |
| F1 | Controller rejects before `ChatClient` | No memory read or write |
| F2 | `ChatMemory.get` throws | Model not called; no bogus U saved |
| F3 | `ChatMemory.add(U)` throws | Inspect actual DB; downstream model not called |
| F4 | `ChatModel` throws | Under legacy Advisor, U may remain; no A from `after` |
| F5 | `ChatModel` returns normally | Valid U/A in proper order |
| F6 | `ChatMemory.add(A)` throws | Model not automatically re-called |
| F7 | DB write succeeds yet ACK times out | Reconcile by ID; no duplicate writes |
| F8 | Client retries same request ID | No new turn created if already committed |
| F9 | Client retries old ID with altered payload | Rejected as conflict |
| F10 | Two requests share conversation ID | No lost updates per SLA |
| F11 | Stream emits chunks then fails | A not marked complete |
| F12 | Stream cancelled by subscriber | Partial/cancel policy applied |
| F13 | Cache hit before Memory Advisor | No writes by downstream Advisor |
| F14 | Cache hit after Memory Advisor | Inspect U/A writes per implementation |
| F15 | Guard blocks after Memory Advisor | U may already be written; test and fix Advisor order |
| F16 | Tool creates side effect, final model fails | No blind tool repetition on retry |
| F17 | Vector Store adds user, assistant fails | Two documents not assumed atomic |
| F18 | Model returns content-filter / empty output | Outcome not treated as valid assistant answer |
| F19 | Process crashes after model, before commit | Recovery path or accepted loss defined |
| F20 | Spring AI version upgrade | Regression tests verify write timing |

Every case should assert **repository contents, model/tool invocation counts, error/response states, request status, and access control**—not merely "exception thrown."

## 33. Building Tests with Mock Models and Real Memory

An effective integration test uses:

- `InMemoryChatMemoryRepository` to avoid touching production databases.
- `MessageWindowChatMemory` with a sufficiently large window.
- The exact `MessageChatMemoryAdvisor` version under test.
- A test double or Mockito `ChatModel` returning A or throwing exceptions on demand.
- Isolated `conversationId` values per test.
- A spy/wrapper around `ChatMemory` or the repository recording `get/add` order.

Code-like test case:

```text
Arrange:
  repo = InMemoryChatMemoryRepository
  memory = MessageWindowChatMemory(maxMessages=20)
  chatModel = mock
  client = ChatClient.with(MessageChatMemoryAdvisor(memory))
  chatModel.call(prompt) throws RuntimeException("provider error")

Act:
  invoke client with U1, conversationId=test-A

Assert:
  model called once
  exception propagated
  readback contains U1 when before write committed
  readback does not contain A1
  no cross-talk to test-B
```

### Why Use a Spy Repository?

Checking `memory.get(id)` after an error alone does not tell you:

- Whether `add(U)` ran once or multiple times.
- Where a write rolled back or timed out.
- Which Advisor ran first or last.
- Whether eviction dropped older messages.

A spy/recording repository or fault-injecting test DB verifies both **timing** and **persisted state**.

### Pure ChatMemory Test to Verify Stored Data

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

void checkUnpairedUser(ChatMemory memory, String testConversationId) {
    memory.clear(testConversationId); // Use only a test-fixture ID.

    memory.add(testConversationId,
            List.of(new UserMessage("U1")));

    List<Message> history = memory.get(testConversationId);

    if (history.size() != 1
            || !(history.get(0) instanceof UserMessage)) {
        throw new AssertionError("Expected a pending user message");
    }

    // Only in the success test branch:
    memory.add(testConversationId,
            List.of(new AssistantMessage("A1")));
}
```

This test proves `ChatMemory` **can hold an unpaired U**, not that a given Advisor version writes U before the model. To prove Advisor behavior, run an integration test on the Advisor itself.

## 34. Testing the Commit-After-Model Policy

With `AtomicTurnChatService`:

**Scenario 1 — model fails**

```text
Given:
  TurnStore starts in MODEL_RUNNING
  ChatModel.call() throws exception

Expected:
  canonical transcript does not append a complete U/A pair
  turn status classified as UNKNOWN/FAILED per policy
  exception propagates
  no automatic second model invocation attempt
```

**Scenario 2 — model succeeds, commit fails**

```text
Given:
  model returns A1
  TurnStore.commitTurn() throws error

Expected:
  model is not called again
  commit status flagged for reconciliation
  client is not falsely told save succeeded
  retry with requestId checks store first
```

**Scenario 3 — retry after successful commit**

```text
Given:
  requestId=K is COMMITTED with A1

When:
  client resends same requestId=K with identical payload

Expected:
  returns saved A1
  ChatModel.call() is not invoked again
  transcript has no duplicate U1/A1
```

**Scenario 4 — retry with different payload**

```text
Given:
  requestId=K belongs to inputHash=H1

When:
  client sends K with inputHash=H2

Expected:
  returns conflict
  model does not run and nothing is written
```

These scenarios cannot be verified using legacy `ChatMemory` alone; test `TurnStore` and real transactions to confirm unique constraints and optimistic concurrency.

## 35. HTTP API Handling and User-Facing Error Messages

A REST endpoint can return turn state details:

```json
{
  "conversationId": "thread-example",
  "requestId": "request-example",
  "status": "UNKNOWN",
  "message": "Could not confirm the outcome; please check status before retrying."
}
```

This is a **suggested application API format**, not a default Spring AI response.

| Scenario | Suggested HTTP / UX Strategy |
| --- | --- |
| Auth or ownership failure | 401/403 per config, before touching memory |
| Invalid input | 400, without calling model |
| Same request ID, different payload | 409 Conflict |
| Request still in progress | 202/409 per API with polling/status endpoint |
| Model provider unavailable | 502/503 or domain error status |
| Uncertain outcome | `UNKNOWN` status for client querying |
| Turn already committed | 200 with saved response |
| DB commit failure | Inform user save is unconfirmed; expose status lookup |

Exact HTTP codes depend on your API contract. Never "mask" a model failure by returning HTTP 200 with a fake assistant string if downstream systems might treat the turn as successful.

## 36. Post-Incident Recovery and Reconciliation

A recovery job keyed by `requestId` or `turnId` can inspect turns stuck in `MODEL_RUNNING`, `UNKNOWN`, or `PERSIST_PENDING` for too long.

Suggested workflow:

1. Load the turn by tenant/conversation/request ID.
2. Verify system-job permissions and retention policies.
3. Check whether the canonical transcript already holds U/A for that turn ID.
4. If already committed: update status if needed; **do not re-call the model**.
5. If a durable `MODEL_READY` response exists: retry committing with idempotency/version checks.
6. If the model outcome is unclear with no evidence: apply timeout policy or ask the user to confirm retry.
7. If a tool had side effects: reconcile business state with the tool service before acting again.
8. Write a minimal audit trail free of unnecessary sensitive data.
9. Flag unrecoverable turns for operator or UI handling.

**Avoid jobs that blindly "rerun the model for every turn older than 30 seconds"** without considering `UNKNOWN` outcomes, provider/tool side effects, and quotas. That can double bills or trigger unintended actions.

## 37. Spring AI 2.1 and Session Memory: Migration Does Not Fix Every Failure Automatically

Spring AI 2.1 marks legacy `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` **deprecated as of 2.1.0**, targeted for removal in 3.0. New applications should evaluate **Session Memory**.

Session Memory uses:

- `SessionRepository` as the event store.
- `SessionEvent` with ID, timestamp, and metadata.
- `SessionMemoryAdvisor` to load views and persist request/tool messages plus model responses.
- `SessionTurnAdvisor` to track turns outside the tool loop and optionally compact afterward.
- Views/compaction that preserve turn boundaries without deleting the append-only source log.

Official docs also note that `SessionMemoryAdvisor` may **persist the request message before the model responds**, then persist the response later. Therefore, **adopting Session Memory does not mean U/A suddenly commit atomically together**.

### Key Differences

| Question | Legacy ChatMemory | Session Memory |
| --- | --- | --- |
| Source data | List of messages by ID, replaceable via `saveAll` | Append-only event log + view |
| Windowing | `MessageWindowChatMemory` can evict | Per-session view/filter/compaction |
| Message metadata | Varies by repository/type | `SessionEvent` carries ID and metadata |
| Tool messages | Depends on Advisor position and repository; outside loop defaults to final only | Session Advisors handle tool rounds in richer detail |
| Request written before response? | Yes in the inspected legacy `before` flow | Yes in the documented Session Memory flow |
| U/A atomic across model call? | Not built in | Not built in |
| Business retry/idempotency | Managed by application | Still requires application orchestration |

Do not mistake the word "session" for a distributed transaction spanning `ChatModel`, tools, and databases. You still must design error states, request ordering, access control, and idempotency.

## 38. What Guarantees Can You Actually Claim?

State guarantees within their true scope rather than making sweeping claims:

| Guarantee | How to Achieve It | Limitations |
| --- | --- | --- |
| U saved before model runs | Advisor `before` + successful repo write | Must verify implementation and write failures |
| A saved when model returns | Advisor `after` + successful repo write | Can fail post-model; streaming differs |
| U/A commit in one DB transaction | Custom turn store in **one** DB with transaction | Does not cover model/provider/tools |
| Retrying same request ID does not duplicate | Unique key + idempotent turn state | Does not eliminate external provider/tool duplicates |
| No unauthorized memory reads | Authorization before memory + repo isolation | Must enforce across every endpoint and thread |
| No lost turns under concurrent requests | Per-conversation serialization + versioning | Must cover the real distributed deployment |
| Only completed turns enter prompts | Canonical transcript + prompt view | Requires custom implementation/filtering, not legacy default |
| Conversations survive restarts | Durable repository + backups | Retention/eviction can still remove messages |
| Semantic memory matches transcript | Outbox + idempotent projection + reconciliation | May be eventually consistent |
| End-to-end exactly once | Generally impossible across external providers/tools | At best business-level near-exactly-once effects |

Stating guarantees precisely keeps teams from confusing "we used JDBC transactions" with "data can never be lost or duplicated."

## 39. Progressive Hands-On Lab

### Step 1 — Verify Versions

Record the Spring AI BOM, Memory Advisor class, `ChatMemoryRepository`, model/provider, and whether streaming/tool loops are active. Check Javadoc/source for `before`/`after` on your exact version.

### Step 2 — Test the Happy Path

Create a fresh test conversation. Send U1 and let the model return A1. Read `memory.get(id)` and verify roles and U1/A1 ordering.

### Step 3 — Fail at the Model

Use a stub `ChatModel` that throws an exception. Check whether U2 is in memory without A2, and inspect `add` call counts on a repository spy.

### Step 4 — Fail Writing U

Use a test repository wrapper throwing an exception on user write. Verify the model is not called along the standard chain, and do not assume the write rolled back if a mock adapter simulates a lost ACK.

### Step 5 — Fail Writing A

Have the model return A3, then throw from the repository when saving the assistant message. Verify the model generated a response yet memory may lack A3.

### Step 6 — Test Retries

Resend the failed turn's request ID. Build a test `TurnStore` preventing duplicate U/A writes if the turn already committed. Try changing the payload while keeping the ID: it must report a conflict.

### Step 7 — Add Two Concurrent Requests

On the same conversation ID, stagger two model responses. Observe the race and fix it with appropriate queuing, locking, or versioning.

### Step 8 — Test Streaming

Have the model emit three chunks and cancel after chunk two. Verify status, memory readback, and that no fake "complete" `AssistantMessage` is saved.

### Step 9 — Test Tool Side Effects

Create a mock tool placing a test order. Time out the final model call; on retry, verify a second order is not created thanks to tool-layer idempotency.

### Step 10 — Test Short-Circuiting

Place a guard both before and after the Memory Advisor. Check whether U gets saved before the guard rejects the request.

### Step 11 — Add a Vector Store

Index only policy-approved memories. Force the vector write to fail and observe outbox/reconciliation without artificially rolling back the `ChatModel` result.

### Step 12 — Write Operational Runbooks

Document every status, commit point, `UNKNOWN` handling, retry policy, timeout, retention/privacy rule, unpaired-U recovery, and actual guarantees achieved.

## 40. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| New question appears in memory after model error | Advisor wrote U in `before` | Inspect implementation and repository post-error |
| No A in memory even though UI showed answer | `after` write failed, stream cancelled, or delivery preceded commit | Trace model result and DB writes |
| Two identical questions in a row | Client retried without request idempotency | Check request ID and turn status |
| No memory at all after failure | Failed before `before.add`, repo rolled back, or window evicted | Trace `get`/`add`/order |
| Model ran even though DB write U failed | Alternate call path bypassed Advisor or custom code | Inspect chain and call counts |
| Prior turn duplicated in prompt | Manual history add + Memory Advisor both loading | Keep a single history owner |
| Unpaired question confuses model | Prompt view does not filter pending turns | Filter completed turns or handle unpaired U |
| Different answer after retry | Model nondeterminism or changed context | Do not treat retries as exact replay |
| Tool ran twice | Retried entire loop without idempotency | Audit tool request IDs |
| Memory lost on restart | In-memory repo or retention eviction | Check backend and retention rules |
| U/A out of order | Two concurrent requests | Turn sequencing / versioning |
| Another user's data leaked | Read memory before authorization | Check Advisor order and ACLs |
| Semantic memory holds sensitive failed prompt | Vector writer indexed U before approval | Gate/redact content and enforce retention |
| DB committed yet caller saw error | ACK timeout after commit | Reconcile by turn ID |
| Logs show "0 tokens" on cancelled stream | Missing usage treated as zero | Distinguish missing from zero |
| Behavior changed after Spring AI upgrade | Lifecycle/API change or new tool loop | Run failure-window regression tests |

## 41. Self-Assessment Questions

1. Why can U already exist in `ChatMemory` even though `ChatModel` threw an exception?
2. In the legacy `MessageChatMemoryAdvisor` flow, what do `before` and `after` typically do?
3. If `add(U)` fails, is it guaranteed the DB did not persist U? Why or why not?
4. If the model times out, can you assert the provider definitely did not run?
5. When the model returned A yet `add(A)` failed, why shouldn't you immediately re-call the model?
6. Is `ChatMemoryRepository.saveAll` an append-only log?
7. How does `conversationId` differ from `requestId` and `attemptId`?
8. What are the pros and risks of saving the question before calling the model?
9. Why can inserting `AssistantMessage("System error")` corrupt memory?
10. Once the client receives SSE chunks, can you claim the assistant message is persisted?
11. Why is `doFinally` unsuitable for unconditionally saving a complete `AssistantMessage`?
12. If a short-circuiting guard sits after the Memory Advisor, might U already be saved?
13. Does a cache hit before a Memory Advisor trigger memory writes in that downstream Advisor?
14. Why can two concurrent requests on the same conversation ID cause a lost update?
15. Does `@Transactional` around a network model call make U, A, and the model atomic?
16. Why do you need an `UNKNOWN` state instead of marking every timeout `FAILED`?
17. When can you retry persistence alone without retrying the model?
18. How do you prevent retries with the same request ID from writing duplicates?
19. Why is uniqueness on `conversationId` alone insufficient?
20. Does a Vector Store commit in the same transaction as `ChatMemoryRepository` by default?
21. Why doesn't clearing `ChatMemory` automatically delete semantic memory?
22. A tool created a booking before the model failed; how should retries behave?
23. Does Session Memory automatically solve atomicity across the model and database?
24. Which telemetry fields help distinguish a model failure from a memory write failure?
25. Why are retaining a full transcript and maintaining a memory window two distinct requirements?

## 42. Key Principles to Remember

**When questions and answers are persisted is a consistency design decision, not a minor detail.** In the inspected `before`/`after` flow of legacy `MessageChatMemoryAdvisor`, the question can be saved **before** `ChatModel` runs, while the answer is saved **after** a response arrives. Consequently, a model failure can leave an unpaired `UserMessage`, and an assistant-write failure can occur after the model already succeeded.

For stronger guarantees, define a **turn ledger**, **request IDs / idempotency**, an **UNKNOWN** state, an authoritative transcript store, and a **commit only completed turns** policy when business logic demands it. Never try to force an external LLM call into a database transaction, never blindly retry tool side effects, never fake assistant replies, and never equate displayed tokens with persisted messages.

On Spring AI 2.1+, **Session Memory** improves event structure and views without eliminating failure windows. Whether using `ChatMemory` or Session Memory, test on your exact version, authorize `conversationId` before reading history, reconcile state after failures, and monitor what truly committed. That is the foundation for conversation memory that stays **coherent, recoverable, duplicate-free, and leak-free**.

## Official Documentation

- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, `MessageChatMemoryAdvisor`, and API lifecycle.
- [Spring AI – Tool Calling and Memory](https://docs.spring.io/spring-ai/reference/api/tools.html): Advisor inside/outside tool loops and persisted messages.
- [Spring AI – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event logs, active views, compaction, and differences from `ChatMemory`.
- [Spring AI – Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): request message saved before response, session events, tool rounds, and streaming.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `before`/`after`, `CallAdvisor`/`StreamAdvisor`, and short-circuiting.
- [Spring AI source – MessageChatMemoryAdvisor](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before` saving user/tool responses and `after` saving assistant output; `main` branch code may differ from releases.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecation of legacy memory and migration toward Session Memory.
- [Project Reactor – Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html): `onError`, `onComplete`, and streaming pipeline semantics.

*Code snippets are explicitly marked as legacy API examples or application abstractions, not guarantees across all Spring AI versions. This lesson describes persistence lifecycles and recovery mechanisms; compilation/integration testing and specialized Content QA belong to STEP 6 of the workflow.*
