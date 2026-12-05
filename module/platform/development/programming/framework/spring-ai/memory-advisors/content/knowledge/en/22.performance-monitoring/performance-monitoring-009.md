# Choosing Behavior When the Repository or Vector Store Is Unavailable

## 1. Goals and Context

A Java learning assistant integrates `ChatClient` with `MessageChatMemoryAdvisor` to recall recent turns and `QuestionAnswerAdvisor` to fetch knowledge from a Vector Store. The learner asks: "Continue from the JDBC example I just sent and explain the test results." At that exact moment, the database backing `ChatMemoryRepository` stops responding. On another request, history works fine, yet the Vector Store holding Spring AI documentation fails to connect.

Should the application send the question to the model **without history**, return a temporary error, serve from cache, or queue for later processing? The answer depends on **which data source failed, data durability obligations, how strongly the question relies on that source, and privacy requirements**.

This lesson belongs to the **Performance and Monitoring** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, which covers managing conversational context through `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, context windows, Vector Stores, cost, and consistency.

After this lesson, you will be able to:

1. Distinguish history-reading repositories, history-writing repositories, knowledge-retrieval Vector Stores, and semantic-memory Vector Stores.
2. Choose intentionally among **fail closed**, **degraded/stateless mode**, and **deferred write** based on business policy.
3. Never confuse **no history/documents exist** with **unable to read history/documents**.
4. Never mark a chat turn as "saved" when memory persistence actually failed.
5. Configure bounded timeouts, retries, and circuit breakers without accidentally duplicating model calls or tool side effects.
6. Design request handling when the Vector Store fails while citations from authoritative knowledge sources are mandatory.
7. Separate "context lost" warnings from "remembered" promises, enforcing authorization and multi-tenant isolation.
8. Build dashboards covering `ChatClient`, repositories, Vector Stores, latency, errors, and recovery progress.
9. Test failures occurring before/after model calls, during streaming, under concurrency, during reconnects, and alongside deletions.

> **Version note:** In Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated** in favor of **Session Memory**; `VectorStoreChatMemoryAdvisor` is not deprecated. This lesson uses the legacy APIs because they remain common in existing applications, while cross-referencing `SessionRepository` behavior. The degraded/failover strategies presented here are **application-designed policies**, not automatic guarantees built into every Advisor.

## 2. Separating Dependencies and Failure Points

~~~mermaid
flowchart TD
    U["Authenticated user"] --> API["API: authorization + policy"]
    API --> ROUTE{"Allowed operation mode?"}
    ROUTE --> MEM["ChatClient + Memory Advisor"]
    ROUTE --> STATELESS["ChatClient without Memory Advisor"]
    MEM --> REPO[("ChatMemoryRepository / SessionRepository")]
    MEM --> RAG["RAG Advisor / Semantic Memory"]
    RAG --> VECTOR[("Vector Store")]
    VECTOR --> EMB["EmbeddingModel"]
    MEM --> MODEL["ChatModel"]
    STATELESS --> MODEL
    REPO --> OBS["Metrics / Traces"]
    VECTOR --> OBS
    MODEL --> OBS
~~~

| Dependency | Operation | Possible Failures | Impact |
|---|---|---|---|
| `ChatMemoryRepository` | `findByConversationId` / `saveAll` | Timeouts, pool exhaustion, DB failover | Cannot read history or persist new turns |
| `SessionRepository` | Read session events / append events | Timeouts, version conflicts, DB unavailable | Cannot verify view or commit events |
| RAG `VectorStore` | `similaritySearch` | Endpoint outage, unready index, embedding failure | Cannot retrieve documents needed to ground answers |
| Semantic-memory `VectorStore` | Search/write messages as Documents | Query/add failure or stale index | Cannot recall distant facts or persist new memories |
| `EmbeddingModel` | Vectorize query/document | Quota, timeout, bad credentials | Vector retrieval/ingest fails even while DB stays up |
| `ChatModel` | Generate response | Rate limits, streaming errors, timeouts | Incomplete reply; tokens may still be billed |
| Tool service | Lookup/execute action | API errors, partial side effects | Requires idempotency and tool-specific policies |

**Do not blame every error on "Vector Store down".** A similarity search can fail due to the embedding model, authentication, index/schema issues, filter expressions, or tenant permissions. Likewise, do not treat an `IllegalArgumentException` from a missing conversation ID as a retryable infrastructure outage.

### 2.1. Distinguishing Four Retrieval States

~~~text
FOUND:
    Store is reachable, matching data exists, and caller is authorized.

EMPTY:
    Store is reachable, query is valid, no matching data exists.

UNAVAILABLE:
    No reliable answer from store due to timeout/network/backend failure.

FORBIDDEN:
    Caller lacks permission or conversation/source is blocked.
~~~

`EMPTY`, `UNAVAILABLE`, and `FORBIDDEN` are **three distinct situations**. Returning `List.of()` when a DB times out turns an outage into "the user has never chatted before", causing the model to reason wrongly while the app remains oblivious.

## 3. Three Strategies to Choose Intentionally

### 3.1. Fail Closed — Reject or Pause the Request

Do not generate an answer when a mandatory source cannot be read, or when history-saving guarantees cannot be met.

**Appropriate when:**

- The user asks "Proceed per our earlier decision" while history is unreadable.
- The assistant performs work requiring transactional state or confidential context.
- Answers must strictly rely on internal policy backed by authorized RAG evidence.
- There is no safe way to verify owner/tenant, data version, or `DELETING` status.
- Business rules promise a chat turn is **durably persisted** before counting as successful.

**Behavior:** return `503 Service Unavailable` or an equivalent dependency status, with a stable error code, clear user message, and optional retry guidance. Never log raw prompts. Never silently substitute empty history.

### 3.2. Degraded Mode — Constrained Reply, Explicitly Disclosing Missing Context

You may answer **without memory/RAG** when the task is standalone and requires neither prior context nor mandatory sources.

**Good example:** "Explain what `@Bean` does in general" in a no-history practice mode while the repository is under maintenance.

Requirements:

- Server policy confirms the task is permitted to run statelessly.
- The client explicitly understands **the current turn neither reads nor saves history**.
- Use a separate `ChatClient` **with no Memory Advisor attached**, rather than merely swapping the `conversationId` parameter.
- Never claim "based on your earlier history" or fabricate non-existent RAG citations.
- Never use another user/tenant's cache or an unverified history copy.

**Degraded** is an intentional business mode, not hiding errors with `catch(Exception)`.

### 3.3. Deferred Write — Accept Business Turn and Backfill Later

Applies to **secondary data**, especially semantic-memory indexing, once the authoritative source of truth has committed to another durable store and vector updates can run asynchronously.

Example: the transcript with an event ID and version is safely committed, while `VectorStore.add(...)` is unreachable. A durable outbox records `PENDING_INDEX`, and a worker replays it when the backend recovers.

**Never use deferred write as an excuse to claim "durably saved" if even the primary source/outbox failed to commit.**

## 4. Behavior Selection Matrix by Dependency Level

| Scenario | Recommended Default Behavior | Conditions/Limits |
|---|---|---|
| Repository **read** fails, question depends on history | **Fail closed** | Never turn outages into brand-new conversations |
| Repository **read** fails, question is standalone & stateless allowed | **Degrade with disclosure** | Use zero history; never promise memory persistence |
| Repository **write** fails post-model-generation | **Report unsaved/commit failure** | Never automatically re-call the model to "fix" it |
| Repository **write** fails before accepting request | **Reject or switch to permitted stateless mode** | Readiness alone does not guarantee future writes succeed |
| RAG vector **read** fails, documents are mandatory | **Fail closed / withhold conclusion** | Never fabricate evidence/citations |
| RAG vector **read** fails, supplementary only | **Degrade with explicit limitation** | Give general knowledge only; never imply doc verification |
| Semantic memory vector **search** fails | **Pause long-term recall or fail closed** | Policy-dependent; never pretend to remember old preferences |
| Semantic memory vector **write** fails with separate source of truth | **Durable outbox + backfill** | Stable IDs, authorization, retries, and unindexed status |
| Authorization, tenant filter, or data corruption error | **Fail closed** | Not a transient error eligible for fallback |
| Unable to read `DELETING/DELETED` status | **Fail closed** | Never serve stale cache and accidentally resurrect threads |
| Transactional tool times out with uncertain result | **Reconcile; never blindly retry** | Idempotency keys and tool's authoritative state |
| Both repository and vector store fail | **Fail closed**, unless standalone mode permitted | Zero basis to generate memory- or doc-grounded answers |

**This is a recommended decision matrix**, not Spring AI's built-in default behavior. Final decisions depend on product contracts, data classification, compliance, and user consent where applicable.

## 5. Foundational Rule: Fail Safely Without Lying

Whichever option you choose, uphold these invariants:

1. **Authorization first:** memory/vector outages never permit bypassing tenant, conversation, or source checks.
2. **"Empty" differs from "unreadable":** preserve explicit error states; never return empty lists on timeouts.
3. **Never promise persistence before commit:** a model reply does not prove the repository succeeded.
4. **Never invent citations:** a RAG outage never allows the model to say "according to the retrieved document".
5. **Never replay tool side effects automatically:** retrying a whole model turn can send duplicate emails or double-charge transactions.
6. **Never treat shared in-memory fallbacks as durable storage:** RAM vanishes on restarts and lacks transactions/backups.
7. **Never relax authorization for availability:** never read another conversation's cache or widen vector filters.
8. **Never lose request state:** track attempt IDs, execution modes, and commit statuses so clients know what occurred.

~~~mermaid
flowchart TD
    Q["Request + authenticated principal"] --> AUTH{"Sufficient authorization?"}
    AUTH -->|No| DENY["403/404 per policy"]
    AUTH -->|Yes| TYPE{"Request needs history/evidence?"}
    TYPE --> MODE["Product policy: STRICT / OPTIONAL"]
    MODE --> HEALTH{"Repository / Vector Store available as required?"}
    HEALTH -->|Yes| FULL["ChatClient memory/RAG path"]
    HEALTH -->|No| TYPE
    TYPE -->|Required| FAIL["503: dependency unavailable"]
    TYPE -->|Optional| OPT{"Degradation permitted?"}
    OPT -->|No| FAIL
    OPT -->|Yes| ALT["Stateless or verified fallback source"]
    FULL --> COMMIT{"Committed as promised?"}
    COMMIT -->|Yes| OK["Return success with status"]
    COMMIT -->|No| FAILSAVE["Report unsaved; never blindly re-run model"]
    ALT --> DEG["Disclose degraded mode; never claim memory exists"]
~~~

This diagram illustrates **decision logic**; in real systems, dependency health can flip **after** a check passes. Execution gates must still catch errors from exact sources and preserve semantics when any mid-flight step fails.

## 6. When ChatMemoryRepository History Reads Fail

A traditional Memory Advisor uses `ChatMemory` to fetch history for `conversationId` and inject it into the prompt. `MessageWindowChatMemory` reads via `ChatMemoryRepository.findByConversationId(id)`.

If the read fails:

- Never return `List.of()` as if the conversation just began.
- Never silently switch to a different or `"default"` `conversationId`.
- If the question requires history, return a dependency-unavailable error code.
- If stateless mode is approved, route via a **`ChatClient` with no Advisor**, never stale data with uncertain permissions.

### 6.1. Dangerous Anti-Pattern: Faking "Empty" on Read Errors

~~~java
// DO NOT USE: anti-pattern example; other methods omitted intentionally.
@Override
public List<Message> findByConversationId(String conversationId) {
    try {
        return delegate.findByConversationId(conversationId);
    }
    catch (RuntimeException ex) {
        return List.of(); // Turns an outage into 'nothing was ever said'.
    }
}
~~~

Harm: the user asks "Per the contract we agreed on, what is the next step?", and the model sees no contract yet invents a plausible-sounding next step. Storage outages vanish from telemetry, leaving no way to separate empty history from unavailable storage.

### 6.2. Classifying Errors at the Adapter Boundary

Classify errors at the **infrastructure boundary**:

~~~text
RepositoryAdapter.findByConversationId(id):
    validate id and access scope
    call backend with bounded deadline
    if success:
        return FOUND(messages) or EMPTY([])
    if connection/timeout/resource unavailable:
        raise MemoryDependencyUnavailable(causeCategory)
    if invalid input / permission / corrupt data:
        raise the corresponding non-retryable error
~~~

`MemoryDependencyUnavailable` is an **application-defined error type**, not a built-in exception thrown by every Spring AI repository. JDBC, Redis, and MongoDB implementations throw different exceptions; the adapter translates only recognized infrastructure failures.

**Never catch every `RuntimeException` and convert it into unavailable**: programming bugs, invalid tenant filters, or corrupt payloads require separate investigation and must usually fail closed.

## 7. When Repository Writes Fail: Worse Than Read Failures

`ChatMemoryRepository.saveAll(conversationId, messages)` in the legacy API **replaces the entire message list** for an ID with a new snapshot. It is not an atomic append guarded by `expectedVersion`.

Consider a tricky case:

~~~mermaid
sequenceDiagram
    actor U as User
    participant S as Chat Service
    participant A as Memory Advisor
    participant M as ChatModel
    participant R as ChatMemoryRepository
    U->>S: 'Continue the lesson'
    S->>A: Read history
    A->>R: findByConversationId
    R-->>A: History H
    A->>M: H + question
    M-->>A: Assistant answer A
    A->>R: saveAll(H + user + A)
    R--xA: Timeout / connection error
    Note over A,R: Write may not have finished, or committed with lost ACK
    A-->>S: Memory save error
    S-->>U: Unconfirmed persistence status
~~~

When a timeout hits **after sending the write**, the client cannot know whether the transaction committed. Never assert "definitely not saved" or "definitely saved" from the exception alone; use an **`UNKNOWN_COMMIT`** state and reconcile later via transaction ID/event version where supported.

### 7.1. Never Retry the Entire Turn to Fix a Write Error

~~~java
// Dangerous: retrying entire ChatClient call may re-invoke model
// and re-execute tool side effects when failure occurs post-generation.
String result = retryTemplate.execute(ctx ->
    chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
            ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content()
);
~~~

`retryTemplate` here is an application-configured retry object. The issue is not the library name, but the **retry scope**: a repository failure at the tail end re-runs the model, burning tokens, altering the answer, and even re-invoking state-mutating tools.

Right approach:

1. Assign an `attemptId`/`requestId` per user turn.
2. Distinguish **pre-model** failures from **post-model** failures.
3. On uncertain write outcomes, reconcile authorized repository/event logs and attempt state before proceeding.
4. If a primary event store already committed, emit a **durable write event** for downstream synchronization.
5. Without a durable source of truth/outbox, **never promise future recall**.
6. Subsequent turns must not read stale history while assuming the failed turn succeeded.

### 7.2. Is an In-Memory Fallback Appropriate?

`InMemoryChatMemoryRepository` works well for demos, yet data lives in RAM and is not shared across pods. Switching to RAM during a DB outage while reusing the old `conversationId` causes:

- Users seeing chunks of history "vanish" after pod restarts.
- Two pods holding diverging histories.
- Lost updates when the DB recovers and snapshots collide.
- `DELETE` on the DB failing to purge RAM fallbacks.

Use temporary memory **only when it is an explicit product contract** with isolated scopes/IDs, TTLs, and clear recovery semantics. For critical data, **fail closed** is usually safer.

## 8. When the RAG Vector Store Does Not Respond

`QuestionAnswerAdvisor` queries `VectorStore` for `Document`s and injects evidence into the prompt. A RAG request has at least three outcomes:

- **Evidence found:** retrieval succeeded and returned authorized matching documents.
- **No evidence:** retrieval succeeded, yet zero documents matched.
- **Unable to retrieve:** vector DB, embedding model, or query layer failed.

Never conflate "empty RAG" with "RAG outage". With `RetrievalAugmentationAdvisor`, some setups handle empty contexts via `allowEmptyContext(true)`; **that is a policy for empty search results, not an automatic handler for connection outages**.

### 8.1. Mandatory RAG Evidence

Example: an assistant answering **internal company safety regulations**. When the index is unavailable:

- Never generate a response claiming "per company docs" using the model's pretraining knowledge.
- State clearly that the system **cannot verify against mandatory sources right now**.
- Never fabricate links or citations.
- Never drop metadata filters to scan the whole index just to "find something".

### 8.2. Supplementary RAG Only

Example: an assistant teaching basic Java theory where retrieved docs merely add examples:

- Route to a `ChatClient` without the RAG Advisor to explain general concepts.
- Explicitly disclose that **internal documentation could not be consulted**.
- Avoid making company-, project-, or user-specific claims.
- Never serve citations from a cache lacking valid permissions or current revisions.

Degradation decisions belong at the **application layer**; never patch `QuestionAnswerAdvisor` with a `catch` block swallowing vector errors and injecting empty documents silently.

## 9. Semantic Memory via VectorStoreChatMemoryAdvisor

`VectorStoreChatMemoryAdvisor` differs from `QuestionAnswerAdvisor`: it **reads similar conversation messages**, appends them to the system message, and **writes user/assistant messages to the Vector Store**. Hence outages can strike on **reads** or **writes**.

| Operation | On Failure | Recommended Handling |
|---|---|---|
| Semantic memory retrieval | Cannot recall past preferences/events | Memory-critical tasks: fail closed; standalone tasks: disclosed no-memory mode |
| Writing new memory | Next turn may forget what was just said | Never report "memory saved"; backfill only from a durable source of truth |
| Query embedding failure | Fails even while Vector DB is healthy | Monitor the embedding dependency separately |
| Slow indexing or eventual consistency | Newly written memory not yet searchable | Fall back to committed transcript/session store when read-your-writes is required |

**Never swap a `ChatMemory` repository for a Vector Store and assume equivalence**: vector retrieval matches by semantic similarity, whereas message windows/session views follow turn order. Switching memory paths alters what the model sees and requires a separately designed, evaluated mode.

Take care when pairing with `MessageChatMemoryAdvisor`: both sources may feed overlapping ideas. During degradation, never switch to another source without checking authorization, freshness, and token caps.

## 10. Designing Two Separate ChatClients for Controlled Routing

A clean, testable approach maintains a **normal `ChatClient`** with Memory Advisors and a **stateless `ChatClient`** with none. Example configuration with Spring AI 2.1 (legacy Chat Memory API):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatModesConfiguration {

    @Bean("statefulChatClient")
    ChatClient statefulChatClient(
            ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }

    @Bean("statelessChatClient")
    ChatClient statelessChatClient(ChatModel chatModel) {
        // No Memory Advisor; does not automatically read/write repository.
        return ChatClient.builder(chatModel).build();
    }
}
~~~

Example policy-driven routing service:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class ConversationModeService {

    public enum Policy { MEMORY_REQUIRED, STATELESS_ALLOWED }

    public record Reply(String content, String executionMode,
                        String storageState) {}

    public interface Access {
        // Actor already authenticated server-side.
        void requireWrite(String actorId, String conversationId);
    }

    public interface DependencyGate {
        // Advisory signal indicating whether dependency path is currently allowed.
        // Does NOT guarantee subsequent call succeeds.
        boolean memoryPathAvailable();
    }

    private final ChatClient stateful;
    private final ChatClient stateless;
    private final Access access;
    private final DependencyGate dependencies;

    public ConversationModeService(
            @Qualifier("statefulChatClient") ChatClient stateful,
            @Qualifier("statelessChatClient") ChatClient stateless,
            Access access, DependencyGate dependencies) {
        this.stateful = stateful;
        this.stateless = stateless;
        this.access = access;
        this.dependencies = dependencies;
    }

    public Reply reply(String actorId, String conversationId,
                       String question, Policy policy) {

        access.requireWrite(actorId, conversationId);

        if (!dependencies.memoryPathAvailable()) {
            if (policy == Policy.MEMORY_REQUIRED) {
                throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Conversation memory temporarily unavailable");
            }

            String answer = stateless.prompt()
                .system("Answer independently; do not pretend to know conversation history.")
                .user(question)
                .call()
                .content();

            // Does not write memory; never claim 'saved'.
            return new Reply(answer, "STATELESS_DEGRADED",
                "NOT_STORED");
        }

        String answer = stateful.prompt()
            .user(question)
            .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
            .call()
            .content();

        return new Reply(answer, "STATEFUL",
            "MEMORY_PATH_RETURNED_NOT_AUDITED");
    }
}
~~~

**Essential conditions to interpret this example properly:**

- `Access` and `DependencyGate` are application-defined interfaces, **not auto-provided Spring AI features**.
- `Policy` must originate from **server rules/user-accepted terms**, never allowing the client to flip `MEMORY_REQUIRED` to `STATELESS_ALLOWED` to bypass controls.
- `memoryPathAvailable()` is a **pre-request advisory check**, not a guarantee the backend survives to completion. If `stateful.prompt().call()` fails **after the model generates output**, report the write error/reconcile state—**never catch and silently re-run via stateless**.
- `MEMORY_PATH_RETURNED_NOT_AUDITED` indicates only that the Advisor-equipped `ChatClient` path returned, **not proof of durable commit**. `ChatClient.content()` alone does not guarantee persistence across every topology; when persistence is promised, record/verify commit status at the write point before reporting success.
- A `STATELESS_DEGRADED` reply should be clearly flagged in the UI as **not reading or saving history**. Never splice it silently into an official transcript claiming the model will remember it next turn.
- The stateless client here **carries no RAG, tools, or memory Advisors**; if other Advisors are needed, configure an explicit allowlist and verify permissions/sources.

This example demonstrates routing; production requires attempt tracking, timeouts, telemetry, source-of-truth persistence, and write-failure handling.

## 11. Vector Retrieval Gateway: Separating EMPTY and UNAVAILABLE

A testable design isolates `VectorStore` from product policy. An adapter searches with **server-built filters**, while a policy layer decides whether to answer without evidence.

### 11.1. Tenant-Scoped Search

Java example using `VectorStore` and `SearchRequest`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class TenantScopedVectorSearch {

    private final VectorStore store;

    public TenantScopedVectorSearch(VectorStore store) {
        this.store = store;
    }

    public List<Document> search(String tenantId, String question) {
        // tenantId must come from an authenticated Security principal,
        // never a model- or client-supplied parameter.
        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenantId", tenantId)
            .build();

        return store.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(4)
                .filterExpression(tenantFilter)
                .build()
        );
    }
}
~~~

This snippet illustrates **scoped search** only; you must configure indexes, `EmbeddingModel`, and verify backend support for metadata filtering. Without vector-query filters, downstream failover logic **cannot compensate for an authorization breach**.

### 11.2. Deciding Action After Adapter Classifies Failures

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class EvidencePolicy {

    public enum Need { REQUIRED, OPTIONAL }

    public record Result(List<Document> documents, boolean degraded) {}

    public static final class VectorDependencyUnavailable
            extends RuntimeException {

        public VectorDependencyUnavailable(Throwable cause) {
            super("Vector retrieval unavailable", cause);
        }
    }

    public Result retrieve(
            TenantScopedVectorSearch search,
            String authenticatedTenantId,
            String question, Need need) {

        try {
            List<Document> docs =
                search.search(authenticatedTenantId, question);

            if (docs == null) {
                // Null does not mean 'not found'.
                throw new IllegalStateException(
                    "VectorStore returned an invalid null result");
            }

            // EMPTY is a distinct valid state.
            return new Result(List.copyOf(docs), false);
        }
        catch (VectorDependencyUnavailable ex) {
            if (need == Need.REQUIRED) {
                throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Required evidence is temporarily unavailable");
            }

            // Do not label this result 'no documents found'.
            return new Result(List.of(), true);
        }
    }
}
~~~

**Error translation is a key integration seam:** `VectorDependencyUnavailable` is an **application-defined exception**, and `TenantScopedVectorSearch` above **does not yet translate backend exceptions** into it. In production, add an infrastructure adapter in between that catches known connection/timeout/overload exceptions and wraps them in `VectorDependencyUnavailable`—never catch generic `RuntimeException` for everything. Filter errors, corrupt data, auth errors, or permission failures must be handled separately and typically fail closed.

Also handle `docs.isEmpty()`: if evidence is **required**, empty results should cause the app to decline answering due to **insufficient evidence**—a distinct decision from backend unavailability, carrying its own status code and telemetry.

If using `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` for retrieval, enforce policy **inside the retrieval/Advisor layer** or route to another `ChatClient`. **Never search manually AND let the Advisor search again** while claiming fallback applied to that lookup.

### 11.3. Choosing Fallback Sources

Fallback sources can be signed/versioned document snapshots, access-controlled caches, or another search service sharing equivalent evidence guarantees.

You must verify:

- Caller still holds access rights, even after recent ACL updates.
- Data age does not exceed `maxStaleness` for the use case.
- `sourceId`, `revision`, update timestamp, and provenance verification exist.
- Zero shared caches across tenants/conversations.
- Expired data is never labeled "current policy".

Without these guarantees, **failing safely** beats reasoning from stale documents.

## 12. Timeouts, Retries, Circuit Breakers, and Bulkheads

Resilience mechanisms usually come from the **application, drivers, HTTP clients, or libraries like Resilience4j**; `MessageChatMemoryAdvisor` does not supply them automatically.

### 12.1. Bounded Timeouts and Full-Turn Budgets

Set an HTTP request deadline and partition budgets across steps:

~~~text
Illustrative total budget: 8,000 ms

Authorization             300 ms
Repository read           600 ms
Vector search            1,000 ms
ChatModel                5,000 ms
Repository write          500 ms
Buffer / overhead         600 ms
                        --------
Total                    8,000 ms
~~~

These figures are **budgeting examples**, not default settings. Base real budgets on SLOs, p95/p99 latency, and model/tool durations.

Rules:

- Configure connect/read/write timeouts on the **actual driver or network client**, not solely at the controller.
- Reactor `timeout(...)` sends `cancel` upstream, yet **does not guarantee a blocking JDBC call stopped** or the provider halted token billing.
- Even after a request times out, an old worker may finish and write memory. Use attempt/version/fencing to reject stale writers where needed.
- Never allow dozens of requests to block indefinitely on the database, exhausting connection pools, threads, or event loops.

### 12.2. Retry Only Truly Safe Operations

| Call | Safe to Retry Immediately? | Notes |
|---|---|---|
| Pure history read | Yes, bounded retries | Transient errors only; respect deadline and jitter |
| Vector similarity search | Yes, bounded retries | Never widen filters; embeddings also incur cost |
| `saveAll` after timeout | **Not by default** | May have committed; requires reconciliation/versioning |
| `VectorStore.add(...)` | Not by default | May partially write; needs stable IDs/idempotency |
| Session `appendEvent` with stable event ID | Conditionally | Verify backend idempotency contract |
| Entire `ChatClient.call()` | Not automatically | Model/tools/repository have side effects |
| Scheduling/sending email via tool | Never without idempotency | Timeouts do not prove zero execution |
| `DELETE` conversation | Only via idempotent workflow | Requires `DELETING` state and stale-writer blocking |

For reads, use **exponential backoff with jitter**, cap at 1–2 retries, and stop at the deadline. Never retry permission, schema, credential, filter, or invalid-input errors.

### 12.3. Circuit Breakers

A circuit breaker protects the application during sustained backend failures:

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure rate above threshold
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe succeeds per criteria
    HALF_OPEN --> OPEN: Probe fails
~~~

- `CLOSED`: forwards requests to the backend.
- `OPEN`: fails fast and triggers the defined fail/degrade policy; **never fabricates fake data**.
- `HALF_OPEN`: permits a few probes to test recovery.
- Maintain **separate breakers per dependency and operation kind** such as `memoryRead`, `vectorQuery`, and `vectorWrite`; a broken write path does not automatically mean reads are unusable.

Illustrative **Resilience4j** config (requires compatible starter in practice):

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      memoryRead:
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
      vectorQuery:
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        waitDurationInOpenState: 10s
  retry:
    instances:
      vectorQuery:
        maxAttempts: 2
        waitDuration: 150ms
~~~

Thresholds are **for discussion**. Writing YAML alone does not wrap `ChatMemoryRepository`/`VectorStore`: the app must attach **decorators, annotations, or programmatic wrappers**. Define clear failure predicates so circuit breakers never count `FORBIDDEN`/validation errors as backend outages.

### 12.4. Bulkheads, Rate Limits, and Queues

- **Bulkheads** cap concurrent backend calls to prevent resource exhaustion.
- **Rate limits** throttle load per actor/tenant, never bypassing authorization.
- **Bounded queues** suit per-conversation serialization; queues must never grow unbounded during outages.
- **Backpressure** matters for streaming, yet does not turn blocking DB I/O into non-blocking I/O.
- When a circuit breaker opens, fail fast or degrade per policy rather than forcing every caller to wait until the full deadline.

**Never share a single breaker across all conversations if errors affect only one tenant or collection/index**, yet never allocate infinite per-conversation breakers or metrics either.

## 13. When Can Vector Store Writes Use an Outbox?

A relatively safe way to defer indexing is a **transactional outbox**: commit source data and an indexing job in the same durable-store transaction.

~~~mermaid
sequenceDiagram
    participant S as Chat Service
    participant DB as Source DB + Outbox
    participant W as Index Worker
    participant VS as VectorStore
    S->>DB: Transaction: save transcript/event + outbox
    DB-->>S: COMMITTED
    S-->>S: Mark INDEX_PENDING
    W->>DB: Claim pending job + idempotency key
    W->>VS: Add/upsert document
    VS-->>W: ACK or timeout
    W->>DB: Mark indexed or schedule retry
    Note over W,VS: If ACK lost, verify before replaying
~~~

### 13.1. Minimum Outbox Job Schema

~~~text
vector_index_outbox:
  event_id            UUID, unique
  tenant_id           String
  conversation_id     String
  source_message_id   String
  source_revision     Long
  operation           UPSERT | DELETE
  status              PENDING | IN_PROGRESS | DONE | FAILED
  attempt_count       Int
  next_attempt_at     Timestamp
  created_at          Timestamp
  last_error_code     String nullable
~~~

You do not need to store **full raw text** inside the outbox. Store an authorized reference to the source record so the worker reads and applies policy right before embedding. If payloads are stored, encrypt them and enforce retention.

### 13.2. Conditions for Non-Duplicating Replay

1. **Stable IDs:** the same event/document keeps a consistent identity.
2. **Genuine backend upsert support:** `VectorStore.upsert(...)` in Spring AI is optional; default implementations may throw `UnsupportedOperationException`. Never call `add` assuming idempotency.
3. **Revision checks:** never index an older revision after the source moved forward.
4. **Tombstone/`DELETE` precedence:** never resurrect embeddings for a deleted conversation.
5. **Preserve tenant isolation:** workers must apply exact collections/filters.
6. **Bounded retries, backoff, dead-letter queues, and lag alerts.**
7. **Handle uncertain outcomes:** post-write timeouts may have committed; without idempotent APIs, reconcile instead of duplicating records.

**An outbox only works when both source data and the job commit durably.** If the primary source of truth is down, you cannot promise "we will backfill later" based on an in-RAM queue.

## 14. Caches and Fallback Sources: Useful Under Strict Conditions

Caches cut query volume during backend stress, yet introduce staleness and permission leakage risks.

| Cache | Usable? | Conditions |
|---|---|---|
| Public versioned Java docs | Usually yes | TTL, source revision, and provenance verification |
| Team-scoped internal docs | Conditionally | Re-verify ACL/tenant, encryption, TTL |
| User conversation history | Very cautiously | Owner ACLs, `DELETE` state, consistency, instance scope |
| Active permissions/contracts | Usually avoid stale reads | Require authoritative source; fail closed if unverified |
| Embedding cache | Yes | Embedding model version, no cross-tenant sharing, policy |
| "No data found" status | Conditionally | Never cache `UNAVAILABLE` errors as `EMPTY` |

**Never cache under a client-supplied `conversationId` key without verifying authorization**. If the authorization backend is down, never use a history cache as a bypass.

`stale-while-revalidate` can work for public docs, yet is usually unsafe for recently edited user data or current compliance rules. Measure `cache_age` and surface source freshness in responses.

## 15. Streaming: Errors Occurring After First Chunks Are Sent

With `ChatClient.stream().content()`, HTTP/SSE may already have sent status 200 and several `delta` events before a memory save or vector write fails.

~~~text
Client receives: "Create a ChatMemory bean..."
Client receives: "Then set maxMessages..."
Server:          Repository write timeout
Client:          Saw text but does not know whether it was saved
~~~

You cannot flip HTTP 200 to 503 **after headers are flushed**. Therefore, define a protocol contract:

- Each generation tracks an `attemptId` and states `STREAMING/COMPLETED/FAILED/CANCELLED/UNKNOWN_COMMIT`.
- Emit a `done` event only after **business completion rules** pass—not merely when token emission pauses.
- If commit fails mid-stream, send a standardized `error` event **if the socket remains open**; if disconnected, persist status for client status polling.
- Never treat `onErrorResume(... Flux.empty())` as safe error handling: it fabricates a silent completion.
- Use `doFinally` for lightweight metrics/cleanup, never to re-commit full memory or delete conversations.
- Cancelling does not undo tool side effects, provider token billing, or already-executed writes.

### 15.1. Observing Signals Without Altering the Stream

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        MemoryAdvisor.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .doOnError(error -> recordFailureCategory(error))
    .doOnCancel(() -> recordCancellation())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`recordFailureCategory`, `recordCancellation`, and `recordTerminalSignal` are application callbacks, not Spring AI APIs. They must never log raw prompts/chunks or run blocking DB calls on Netty event loops.

If business logic must separate memory read failures from write failures **inside an Advisor**, instrument adapters/repositories and explicit generation state rather than guessing failure location from a single `Flux` terminal signal.

## 16. Monitoring: Knowing When the System Degrades or Drops Data

Spring AI provides Micrometer observability for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`. Example observation names:

- `gen_ai.chat.client.operation`: `ChatClient` call/stream duration.
- `gen_ai.client.operation`: model provider operation.
- `db.vector.client.operation`: vector query/add/delete/upsert, when backend is instrumented.

Depending on exporter settings, Prometheus series may appear as `gen_ai_chat_client_operation_seconds_count`, `gen_ai_client_operation_seconds_count`, and `db_vector_client_operation_seconds_count`.

**Built-in metrics do not confirm "memory writes committed per contract"**. Add custom metrics at your adapters and business orchestration boundaries.

### 16.1. Essential Metrics

| Suggested Metric | Value Group | Purpose |
|---|---|---|
| `app.memory.read.failures` | `reason=timeout/unavailable` | Detect inability to read history |
| `app.memory.write.failures` | `reason=timeout/conflict` | Detect failed/uncertain commits |
| `app.vector.query.failures` | `reason=backend/embedding` | Isolate retrieval errors |
| `app.vector.write.failures` | `reason=backend/index` | Detect semantic-memory ingestion failures |
| `app.chat.degraded.requests` | `mode=stateless/no_rag` | Track degraded responses |
| `app.chat.rejected.requests` | `dependency=memory/vector` | Track fail-closed rejections |
| `app.chat.unknown_commit` | Zero raw ID labels | Track states needing reconciliation |
| `app.vector.outbox.pending` | Job count | Track backfill backlog |
| `app.vector.outbox.age.seconds` | Lag | Show semantic memory indexing delay |
| `app.dependency.circuit.state` | `closed/open/half_open` | Monitor breakers and recovery |
| `app.memory.operation.latency` | read/write | Spot p95/p99 spikes and pool contention |
| `app.chat.model.calls_per_turn` | Distribution | Catch retries duplicating model calls |
| `app.chat.permission.denied` | Count | Detect blocked unauthorized access |

Base alerts on **error ratios + request volume + sustained duration**, never one isolated error. Thresholds below are SLO design examples:

~~~text
ALERT: memory read errors > 2% in 5 minutes and >= 100 requests
ALERT: memory write unknown-commit > 0 in 5 minutes
ALERT: vector query availability < 99% in 10 minutes
ALERT: outbox oldest pending > 15 minutes
ALERT: degraded mode lasts longer than announced maintenance window
~~~

These thresholds are **not Spring AI defaults**; tune them to service criticality, traffic, and risk tolerance.

### 16.2. Custom Micrometer Counter Example

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class MemoryFailureMetrics {

    private final Counter readUnavailable;
    private final Counter writeUnavailable;

    public MemoryFailureMetrics(MeterRegistry registry) {
        readUnavailable = Counter
            .builder("app.memory.read.failures")
            .tag("reason", "unavailable")
            .register(registry);

        writeUnavailable = Counter
            .builder("app.memory.write.failures")
            .tag("reason", "unavailable")
            .register(registry);
    }

    public void recordReadFailure() {
        readUnavailable.increment();
    }

    public void recordWriteFailure() {
        writeUnavailable.increment();
    }
}
~~~

This snippet registers custom counters only, without adapter error-catching logic. Never pass `conversationId`, user IDs, emails, prompts, or exception messages into metric tags; they cause **high cardinality** and data leaks.

### 16.3. Useful Logging Without Data Leakage

Prefer logging:

~~~text
request_attempt=<opaque internal id>
dependency=memoryRepository
operation=saveAll
outcome=UNKNOWN_COMMIT
duration_ms=480
error_code=DB_TIMEOUT
mode=STATEFUL
~~~

These are sample fields, **not a requirement to log user IDs**. Never log raw conversation IDs, full message lists, RAG documents, tool results, or stack traces carrying sensitive payloads. Prompt/completion logging in Spring AI Observability is disabled by default; audit proxies, APMs, and custom loggers as well.

## 17. Backend Recovery: Avoid Instant Full-Traffic Jumps on "Healthy"

Service recovery should follow an explicit operational state machine:

~~~text
HEALTHY
   |
   | error rate hits threshold
   v
DEGRADED_OR_OPEN
   |
   | bounded probes succeed
   v
RECOVERING
   |
   | data verified and backlog stabilized
   v
HEALTHY
~~~

In the `RECOVERING` state:

1. Verify connection pools, schemas/indexes, embedding models, and permissions.
2. Confirm authorization/tenant filters were not bypassed during maintenance.
3. Reconcile `UNKNOWN_COMMIT` turns; never replay prompts that already called the model without checking first.
4. Drain the outbox in version/order with rate limits; prioritize `DELETE`/tombstones.
5. Reconcile transcript–memory–vector consistency; verify zero duplicate documents.
6. Verify requests for deleted conversations **cannot resurrect data** from stale workers.
7. Admit a small canary traffic slice before reopening full volume.
8. Watch error rates, lag, p95/p99, schema versions, and answer quality.

**A passing heartbeat does not prove every operation works.** A DB may succeed on reads yet fail writes, or vector queries may pass while ingestion fails on dimension mismatches.

### On-Call Incident Runbook

| Step | Check Questions |
|---|---|
| Detect | Did failures originate from repository, vector DB, embeddings, or `ChatModel`? |
| Scope | How many tenants, conversations, endpoints, and operations are impacted? |
| Protect | Should breakers open, load shed, write tools pause, or requests fail closed? |
| Communicate | Does UI/API clearly disclose degraded/unsaved status to users? |
| Recover | Can the backend both read **and write** under current schemas/ACLs? |
| Reconcile | Are there pending outbox items, `UNKNOWN_COMMIT`s, duplicates, or stale indexes? |
| Verify | Did synthetic probes and authorization/consistency tests pass? |
| Close | Have metrics/SLOs stabilized, backlogs drained, and post-mortem lessons been recorded? |

Never include real conversation payloads in incident reports without an approved process.

## 18. Fault-Injection Testing Before Production

You do not need to shut down a live multi-user database to test resilience; use fake repositories/vector gateways or isolated test environments.

### 18.1. Test Matrix

| Case | Minimum Expectation |
|---|---|
| Memory read returns valid empty | New conversation/no data; not reported as outage |
| Memory read times out | Never turns into empty history; strict policy returns 503 |
| Memory write times out **before** commit | Never promises persistence; attempt state clear |
| Memory write times out **after** commit | No duplicate write; reconciles `UNKNOWN_COMMIT` |
| Empty vector query | Separates zero evidence from backend outage |
| Vector query times out, evidence required | Withholds conclusion instead of using non-existent sources |
| Vector query times out, evidence optional | Can degrade with explicit notice and zero fake citations |
| Embedding endpoint fails | Does not misclassify as vector DB down |
| Invalid/unauthorized tenant filter | Fails closed; never retries or widens search |
| Vector write fails, source commit succeeds | Outbox stays pending and replays idempotently on recovery |
| Vector write fails, no durable source | Never promises future sync |
| Redis/DB recovers with wrong schema/index | Not marked fully healthy |
| Circuit open | Responds fast per policy without hammering backend |
| Concurrent turns on same conversation | Zero lost updates or unintended reordering |
| HTTP stream disconnects | Clear attempt state; never regenerates unconditionally |
| `DELETE` runs while outbox replays | Never resurrects documents of deleted conversation |
| User B spoofs A's conversation ID | Cannot read A's memory or evidence |

### 18.2. Unit Testing State-Separated Policy

Pure Java policy test with **zero external backend dependencies**:

~~~java
public final class DependencyDecision {

    public enum Availability { AVAILABLE, EMPTY, UNAVAILABLE }
    public enum Need { REQUIRED, OPTIONAL }
    public enum Action { USE_DATA, NO_EVIDENCE, DEGRADE, FAIL_CLOSED }

    public static Action choose(
            Availability availability, Need need) {

        return switch (availability) {
            case AVAILABLE -> Action.USE_DATA;
            case EMPTY -> Action.NO_EVIDENCE;
            case UNAVAILABLE ->
                need == Need.REQUIRED
                    ? Action.FAIL_CLOSED
                    : Action.DEGRADE;
        };
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DependencyDecisionTest {

    @Test
    void requiredSourceDownMeansFailClosed() {
        assertEquals(
            DependencyDecision.Action.FAIL_CLOSED,
            DependencyDecision.choose(
                DependencyDecision.Availability.UNAVAILABLE,
                DependencyDecision.Need.REQUIRED));
    }

    @Test
    void optionalSourceDownCanDegrade() {
        assertEquals(
            DependencyDecision.Action.DEGRADE,
            DependencyDecision.choose(
                DependencyDecision.Availability.UNAVAILABLE,
                DependencyDecision.Need.OPTIONAL));
    }

    @Test
    void emptyIsNotAnOutage() {
        assertEquals(
            DependencyDecision.Action.NO_EVIDENCE,
            DependencyDecision.choose(
                DependencyDecision.Availability.EMPTY,
                DependencyDecision.Need.REQUIRED));
    }
}
~~~

**Note:** `NO_EVIDENCE` does not automatically grant permission to make claims. Business logic must still specify that questions requiring mandatory docs **report insufficient evidence** rather than inventing answers, while standalone tasks may answer generally.

### 18.3. Stateful Integration Tests

- Fake `ChatMemoryRepository`: failing reads, failing writes, or throwing timeouts post-write.
- Fake `VectorStore`/adapter: returning empty, returning Documents, timing out, rejecting bad filters.
- Fake `ChatModel` with a call counter proving **zero automatic re-invocations** after memory save failure.
- Inspect actual persisted messages in repository and event/attempt tables, not merely HTTP status codes.
- Simulate double subscription on one stream; measure model call counts and tool side effects.
- Verify fallback mode bypasses Memory Advisors and writes nothing to official conversations.
- Race `DELETE` against outbox/index workers and active requests.

When using `StepVerifier` for streams, test `onComplete`, `onError`, and `cancel` individually; an `onErrorResume` fallback must never disguise a failed commit as success.

## 19. Common Implementation Mistakes

| Symptom | Root Cause | Fix |
|---|---|---|
| DB down yet chatbot says "new conversation" | Catching read errors and returning `List.of()` | Preserve `UNAVAILABLE`, fail closed, or use explicit stateless mode |
| Model replies, yet next turn forgets it | Memory write failed/timed out | Never promise saved; reconcile attempts |
| Retries send duplicate emails | Retrying entire `ChatClient`/tool loop | Stable attempts and tool idempotency |
| RAG outage yet model cites "internal docs" | Swallowing vector errors with misleading prompts | Fail closed when evidence is mandatory |
| Empty RAG query treated as outage | Conflating `EMPTY` and `UNAVAILABLE` | Classify retrieval outcomes explicitly |
| Vector DB healthy yet queries fail | Embedding quota, schema, or filters | Monitor dependencies/operations individually |
| Circuit breaker stays open forever | Missing half-open probes or faulty predicates | Bounded probes; exclude validation/403 from failures |
| Slow replies from excessive retries | Retrying repeatedly inside deadline | Bounded retries, jitter, bulkheads |
| Cache leaks another user's data | Cache key/filter missing owner/tenant | Verify authorization and scope pre-retrieval |
| Switching to RAM splits history | Per-instance local state diverges | Disclosed stateless mode or durable design |
| Outbox replay creates duplicate vectors | Assuming `add` is idempotent | Stable IDs + supported upsert or reconciliation |
| Deleted vector data reappears | Stale job retries after `DELETE` | Tombstone/revision checks before upserting |
| Logs show HTTP 200 while users see errors | Mid-stream error after headers flushed | Attempt status + error events |
| Permission errors retried like outages | Overly broad `catch` blocks | Block/record security errors separately |
| Healthy p95 while users wait ages | Measuring only completed requests, ignoring pending | Track in-flight/queued work and p99 |
| Marked healthy when only reads work | Health probe skips write/index checks | Verify each operation per policy |

## 20. Hands-On Exercises

### Exercise A — Decision Matrix

Take four cases: (1) user asks a standalone Java question, (2) user references a prior commitment, (3) user asks internal policy requiring citations, (4) user tries to continue a conversation currently being deleted.

For each case, choose `FAIL_CLOSED`, `DEGRADE`, or `DEFERRED_WRITE` when the repository or Vector Store fails. Justify based on access control, mandatory data, and accuracy.

**Pass criteria:** never turn unavailable data into empty; never use stateless mode for questions requiring mandatory history.

### Exercise B — Stateless ChatClient Fallback

Build the two `ChatClient`s from section 10. Simulate a repository read outage. For stateless-eligible tasks, invoke the memory-free client and display "history not read or saved". For history-dependent tasks, return 503. After recovery, confirm stateless turns never appear in `ChatMemory`.

**Pass criteria:** no shared path lets an Advisor read/write the repository while degraded.

### Exercise C — Commit Succeeded, ACK Lost

Create a fake repository that writes messages to RAM and then throws a simulated timeout. Record the attempt ID, verify stored contents, and confirm the system **never re-invokes `ChatModel`**. Compare with a fake repository failing before writing.

**Pass criteria:** separate `COMMITTED`, `FAILED`, and `UNKNOWN_COMMIT`; never falsely report unsaved.

### Exercise D — Mandatory vs. Optional RAG

Implement a retrieval gateway returning `FOUND`, `EMPTY`, `UNAVAILABLE`. Use authorized documents and a citation-required question. With required evidence, withhold conclusions if the backend fails or returns empty; with optional evidence, answer generally while disclosing docs were unavailable.

**Pass criteria:** never invent source IDs, widen tenant filters, or invoke a RAG Advisor redundantly after manual retrieval.

### Exercise E — Circuit Breakers and Heavy Load

Simulate 50 concurrent requests while the Vector Store times out after 10 seconds. Apply a `vectorQuery` breaker, bulkhead limits, and 1–2 backed-off retries. Measure in-flight counts, durations, and fail-fast responses.

**Pass criteria:** threads/connections do not exhaust; upon recovery, half-open probes and traffic ramp-up proceed safely.

### Exercise F — Semantic Memory Outbox

Persist a sanitized transcript/event and an outbox job in the same test transaction. Take the Vector Store down, bring it back up, and replay. Test duplicate replays, stale document revisions, and `DELETE` arriving while jobs stay pending.

**Pass criteria:** valid events index once per backend semantics; deleted data never resurrects.

### Exercise G — Dashboards and Alerts

Design a dashboard displaying `ChatClient` latency, repository read/write failures, vector query/write failures, degraded/rejected counts, unknown commits, circuit states, and outbox age. Configure an alert based on windowed error ratios and minimum requests.

**Pass criteria:** the dashboard reveals **which backend** is failing and which mode users received, without logging PII or raw conversation IDs.

### Self-Check Questions

1. When `findByConversationId` times out, why must you not return an empty list?
2. What distinguishes fail closed from degraded stateless mode?
3. Why doesn't omitting `conversationId` make an existing Memory Advisor cleanly stateless?
4. Should `saveAll` failures post-generation retry the entire `ChatClient` call?
5. How do you distinguish a failed commit from a committed write with a lost ACK?
6. How does an empty similarity search differ from a Vector Store outage?
7. When is RAG evidence strictly mandatory?
8. How does `VectorStoreChatMemoryAdvisor` differ from `QuestionAnswerAdvisor` in write responsibilities?
9. Why inspect `EmbeddingModel` when vector queries fail?
10. Do circuit breakers replace authorization and business policies?
11. Does a Reactor timeout guarantee a blocking JDBC call has terminated?
12. Why avoid retrying transactional tools without idempotency keys?
13. Is `VectorStore.upsert` guaranteed to work across every backend?
14. How must an outbox commit to support safe backfill?
15. Why can a stale history cache be more dangerous than declining to answer?
16. When SSE has already streamed partial output, how should an app report a commit failure?
17. Why is a passing read-only health probe insufficient to validate the write path?
18. Which metrics indicate prolonged degradation and pending indexing backlogs?

## 21. Summary

**Choosing behavior when repositories or vector stores are unavailable** is a decision about **data accuracy, access control, and reliability**, not merely performance tuning.

- **Fail closed** whenever history, evidence, authorization, or durable commits are mandatory and cannot be verified.
- **Degrade with disclosure** strictly for standalone tasks routed through a `ChatClient` free of the failed dependency—never pretend the model knows history or verified RAG sources.
- **Defer writes** only after durable source-of-truth and outbox commits, backed by idempotency, revision/deletion checks, and reconciliation before syncing Vector Stores.
- **Retries, circuit breakers, timeouts, and bulkheads** must be scoped per operation—never blindly retry full LLM/tool/memory chains.
- **Metrics and recovery** must distinguish reads/writes, empty/unavailable, backend/embeddings, unknown commits, degraded modes, lag, and privacy.

In **SPRING_AI_MEMORY_ADVISORS**, `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` wire memory cleanly, yet **they do not decide your application's failover contract**. With Spring AI 2.1+, Session Memory brings event logs and version-aware appends, yet still requires explicit policies whenever backends cannot read or write.

Final principle: **it is better to state clearly "data cannot be accessed or saved right now" than to deliver a fluent answer built on fake history, unverified sources, or false persistence promises**.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, and Session Memory direction.
- [Spring AI Reference — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, search, and empty evidence.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, embeddings, metadata filters, and per-backend upsert support.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log and active context views.
- [Spring AI API — SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): `appendEvents` with `expectedVersion` and event IDs.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`, `ChatModel`, Vector Store, and Micrometer metrics.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, Advisor context, and Conversation IDs.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loops and Memory Advisor interactions.
- [Resilience4j User Guide](https://resilience4j.readme.io/docs): circuit breakers, retries, bulkheads, time limiters, and retry configuration.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): timeouts, error/cancel handling, and streaming lifecycles.
