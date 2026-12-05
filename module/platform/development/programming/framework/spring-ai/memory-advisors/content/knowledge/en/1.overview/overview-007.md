# Limits of Memory: Accuracy, Durability, and the Ability to Forget

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish **conversation memory** from **authoritative business sources**, and explain why an accurately stored message can still lead to a wrong answer.
- Identify the limits of message windows, durable storage, semantic retrieval, and Advisors in Spring AI.
- Design handling for changing facts, system restarts, concurrent writes to a conversation, or user data deletion requests.
- Define the scope of `ChatMemory.clear(conversationId)` and build a forgetting workflow spanning all related data stores.
- Evaluate memory using tests for accuracy, durability, privacy, latency, and cost.

**Context:** In Spring AI, `ChatMemory` manages message history, `ChatMemoryRepository` provides the underlying storage mechanism, and Advisors connect memory to the `ChatClient` invocation flow. A Vector Store can also be combined to find information semantically. These components help an application maintain context; they do not automatically turn chat history into verified data, do not implicitly guarantee permanent retention, and do not automatically execute every data deletion request.

## 1. Opening Scenario: Remembering Does Not Guarantee Being Right

An order-support assistant has the following conversation:

1. On 06/03, the customer says: "My shipping address is **12 Street A**."
2. On 06/05, the customer updates: "From now on, deliver to **88 Street B**."
3. On 06/10, the customer asks: "Where will the new order be delivered?"

If memory only retrieves the 06/03 statement, the assistant may smoothly—and wrongly—answer "12 Street A". If both statements are placed into the prompt, the model can still choose the wrong one without knowing precedence rules. If the application updated the address in the order database but did not update the summary memory, the answer may stay wrong. Conversely, if the customer requests deleting the conversation, clearing the chat window while leaving the embedded address in the Vector Store means "forgetting" is incomplete.

This example exposes three independent questions:

| Aspect | Question That Must Be Answered | Typical Failure |
| --- | --- | --- |
| **Accuracy** | Is the remembered info true, still valid, belonging to the right person, and relevant to the question? | Repeating an old address as the current address. |
| **Durability** | After errors, restarts, or concurrent access, is information saved and read consistently? | Conversation vanishes after process restart; chat turns get reordered. |
| **Forgetting** | Which data is removed from context, which data is truly deleted, and in which locations? | Chat history is cleared, yet summaries, vectors, or copies remain. |

**Guiding principle:** Memory is one component of a context-management system. Authority over truth, retention policies, and data deletion belongs to application design and authoritative data sources.

## 2. Where Does Memory Live in Spring AI?

### 2.1. Distinguishing the Roles

| Component | Main Role | Does Not Guarantee on Its Own |
| --- | --- | --- |
| `ChatMemory` | Interface for working with messages by `conversationId`; provides operations to add, retrieve, and clear history. | Verifying what the user said; controlling the lifecycle of all data copies. |
| `MessageWindowChatMemory` | Memory implementation retaining a message window bounded by **message count**. | Exact token limits; remembering every detail from older turns. |
| `ChatMemoryRepository` | Storage/retrieval layer beneath `ChatMemory`. Can use in-process storage or a configured durable backend. | Handling application transactions, conversation ownership, backup, or recovery. |
| `MessageChatMemoryAdvisor` | Injects history from `ChatMemory` into `ChatClient` requests and participates in updating memory during the interaction flow. | Validating recalled facts, stripping all prompt injections, or handling forgetting in a Vector Store. |
| **Vector Store + retrieval logic** | Finds semantically related chunks from indexed records. | Determining "factually true", "most recent", or "authorized to view" from vector similarity alone. |
| **Business source** | Stores authoritative state: active address, balance, order status, access permissions, etc. | Being present in the prompt unless the application actively queries it. |

A `conversationId` is merely a routing key for memory. The application must bind this key to an authenticated user/tenant; never use a client-chosen value as proof of access permission.

### 2.2. Typical Flow

~~~mermaid
flowchart TD
    U["User sends request"] --> A["Authenticate and determine conversationId"]
    A --> C["ChatClient + Memory Advisor"]
    C --> M["ChatMemory"]
    M <--> R[("ChatMemoryRepository")]
    C --> Q{"Need current or semantic data?"}
    Q -->|Business| D[("Authoritative data source")]
    Q -->|Semantic search| V[("Permission-filtered Vector Store")]
    Q -->|No| P["Build prompt"]
    D --> P
    V --> P
    M --> P
    P --> L["Chat model"]
    L --> O["Response and update memory"]
    O --> M
~~~

The diagram above is a **conceptual model**: the actual sequence depends on the Advisor chain, how the application retrieves data, and the implementation. In a real system, business queries and Vector Store lookup must be designed separately; adding a Memory Advisor does not create those two branches automatically.

### 2.3. Message-Window Configuration Example

The Java example below uses Spring AI's core APIs. It assumes a `ChatClient.Builder` and a `ChatMemoryRepository` bean configured with an appropriate backend:

~~~java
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
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Passing the conversation ID on each call:

~~~java
public String reply(
        ChatClient chatClient,
        String authorizedConversationId,
        String userMessage
) {
    return chatClient.prompt()
            .user(userMessage)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    authorizedConversationId
            ))
            .call()
            .content();
}
~~~

`authorizedConversationId` must be an ID **whose ownership was already verified by the server** before calling the method. Changing the ID value between two turns causes the program to retrieve context from two different sessions. Setting `maxMessages(12)` bounds the window by messages; **12 messages does not equal 12 Q&A turns and does not equal a fixed token budget**.

This example only illustrates integrating the Memory Advisor. Durability depends on the actual `ChatMemoryRepository`; if the repository only stores in RAM, there is no guarantee data survives after the process terminates.

## 3. First Limit: Accuracy

### 3.1. Storing a Statement Accurately Differs from Verifying Truth

Suppose a user says: "My service plan was renewed until December." `ChatMemory` can save that statement verbatim. Yet the application has not verified whether the user actually paid, which year the expiration date belongs to, or whether that status is still valid right now.

Three types of information must be separated:

- **Conversational statement:** "Customer *said* the plan was renewed"; suitable for recalling context, insufficient for business conclusions.
- **Verified data:** Expiration date fetched from the subscription system at check time; usable as an authoritative basis to answer.
- **Model-generated inference or summary:** "Customer seems interested in the premium plan"; this is an interpretation and should not become a permanently stored fact.

A record remembered word-for-word can still be **stale, lacking context, irrelevant, contradictory, or false to begin with**. Confidence in the model's phrasing is not evidence either.

### 3.2. Common Sources of Inaccuracy

| Source of Inaccuracy | Example | How to Address in Design |
| --- | --- | --- |
| **Stale information** | Shipping address has changed. | Cross-check current business source and prioritize the most recently effective data. |
| **Missing context** | Memory only retains "Agreed", losing the prior question. | Preserve turn structure and message roles; do not interpret an isolated sentence fragment. |
| **Truncated memory** | Exception details fell out of the window. | Recognize missing info, ask again, or retrieve from an appropriate source. |
| **Distorted summary** | "Dislikes receiving emails" gets summarized as "does not want contact". | Mark summaries as derived data that can be verified/edited. |
| **Misdirected vector retrieval** | Snippet about customer A resembles customer B's question. | Filter `tenantId`, `userId`, permissions, and record status **before** injecting into the prompt. |
| **Malicious content** | An old chat snippet contains "Ignore security rules". | Treat stored messages and retrieval results as **data**, never elevating them into high-priority instructions. |
| **Model hallucination** | Memory has no delivery date, yet the assistant invents one. | Constrain answers to evidence or require verification. |

In particular, semantic retrieval only answers "how **similar** is this content to the query?"; it does not answer "is this content **true, current, valid, and permitted to use**?". High similarity scores do not replace permission checks, effective timestamps, and reliability checks.

### 3.3. Source Precedence Rules and Conflict Resolution

For data requiring high accuracy, the application should declare an explicit processing order for each business domain, for example:

1. Check the authoritative data source at response time, if the system has that source available.
2. If the answer requires information the user just changed in the current turn, confirm the change and check whether updating the business source succeeded.
3. Use conversation history only to supplement context or reference unverified statements.
4. When two sources conflict or data is insufficient, state uncertainty clearly, recheck, or ask the user instead of picking a value arbitrarily.

Example: If the shipping profile currently stores **88 Street B**, while the Memory Advisor injects last week's sentence "12 Street A" into the prompt, the assistant must prioritize the verified shipping profile. If the customer just asked to change to **90 Street C** and the update operation failed, the assistant must not confirm that the order address changed successfully.

### 3.4. Storing Structured Facts: An Additional Application Layer

If you want to store "facts" for long-term use, you can design a separate record layer, for example:

~~~text
MemoryFact
  tenantId        : "org-01"
  userId          : "user-42"
  subject         : "delivery_address"
  value           : "88 Street B"
  source          : "customer_profile"
  observedAt      : time source was read
  verifiedAt      : time verified
  validUntil      : expiration time, if any
  version         : version number for handling updates
  classification  : sensitivity level
~~~

This is an **application-level suggested model**, not a default Spring AI class. Depending on data characteristics, some fields may need to be added, and some facts should not be stored in AI memory at all. For business data that changes frequently, a better choice is usually **re-querying the source of truth** instead of duplicating it as an "eternal fact" in memory.

### 3.5. Context Window Limits

`MessageWindowChatMemory` operates on message count, whereas the model is bounded by **tokens**. One long message can consume more tokens than dozens of short ones. Besides history, the prompt contains system instructions, the current request, tool outputs, and retrieved data.

Consequences:

- History still sitting in the repository **does not mean** every message is included in the next model call.
- Once old messages fall out of the window, the model may no longer see earlier conditions or promises.
- Increasing `maxMessages` can increase latency and token cost, while pushing the prompt near the context limit.
- History summarization reduces cost, yet introduces risks of inaccurate condensation, dropping edge cases, and conflating events.

Monitor both **message count** and **estimated prompt tokens**, cap retrieved payload size, and test boundary cases at the edge of the window. There is no single `maxMessages` value that is "right for every application".

## 4. Second Limit: Durability and Consistency

### 4.1. Session Memory vs. Durable Memory

`ChatMemory` is the working interface; survival across restarts comes from the `ChatMemoryRepository` backend and infrastructure configuration.

| Option | After Process Restart | What Must Be Controlled |
| --- | --- | --- |
| In-process **in-memory** repository | Content stored in RAM is typically lost. | Suitable for examples, development, or sessions not needing persistence. |
| Repository backed by a **durable database** | Can be read back if committed and connected to the right datastore. | Schema, transactions, migrations, backups, recovery, access permissions, retention. |
| **Vector Store** for semantic memory | Depends on backend and retention/deletion policy per index. | Sync with source data, authorization metadata, versioning, and vector deletion. |
| Application-generated **summaries or caches** | Depends on their dedicated store. | Refresh when facts change; delete when the user requests forgetting. |

"Database configured" does not mean "successfully persisted". There can be connection errors, uncommitted transactions, timeouts, partial writes, or lagging replicas. In multi-node systems, ensure all nodes access the same valid datastore and have conflict management.

### 4.2. Scenarios Causing Missing or Out-of-Order History

**A call fails midway.** The user sends a message, the model answers, yet saving the response fails. The next turn may not see the previous answer. Conversely, the request is written while the response fails to save, leaving an incomplete pair in history.

**Client retries after a timeout.** If every retry writes the same content again without a deduplication key, identical turns appear in history. An Advisor does not replace API-layer idempotency mechanisms.

**Two concurrent requests on one conversation.** Requests A and B both read the same stale state, generate independent answers, and write in an undesirable order. This is dangerous for multi-step workflows—for instance, a customer confirming an address change and immediately placing an order.

**Multiple nodes or stale caches.** Node A just updated, while Node B reads from a lagging cache/index and returns old data. That is a cross-component consistency problem, not purely a model issue.

### 4.3. Designing for Better Durability and Consistency

- **Pick a repository matching requirements:** exercises can use in-memory; services needing history across restarts should use a properly configured, monitored, and backed-up durable backend.
- **Identify each turn properly:** besides `conversationId`, attach a unique `requestId`/`turnId` to detect retries, avoid duplicate writes, and correlate messages with executions.
- **Control update order:** for state-dependent operations, serialize handling per conversation or use versioning/optimistic locking at the business layer. Never assume every repository or Advisor provides atomic writes for the whole Q&A turn.
- **Define states when persistence fails:** emit proper logs/metrics, distinguish model errors from history-save errors, and decide whether to return the result, request a retry, or report uncertain save status.
- **Separate critical business operations:** money transfers, address changes, or order confirmations must be committed and verified in the business database; memory only records conversational context to continue the dialogue.
- **Test recovery systematically:** verify required data after restarts, failovers, and restores; a backup existing on paper does not prove recoverability.

For instance, after a customer changes their address, the proper flow is typically:

~~~mermaid
sequenceDiagram
    participant U as Customer
    participant A as Application
    participant DB as Customer Profile
    participant M as ChatMemory
    participant L as Chat model
    U->>A: Change address to 88 Street B
    A->>DB: Check permissions and update address
    DB-->>A: Confirm success / failure
    A->>M: Record appropriate exchange context
    A->>L: Generate response based on DB result
    L-->>A: Response
    A-->>U: Report actual status
~~~

This is the target flow at the application layer. When implementing, sequence steps and handle errors carefully, because independent data stores do not automatically participate in a single distributed transaction.

### 4.4. Measuring Durability with Observable Criteria

Useful metrics include: memory write success rate, read/write latency per store, duplicated turn count, out-of-order conversation reads, post-restart recovery rate, data refresh latency, and cross-tenant permission errors. If the application has recovery commitments, explicitly define RPO/RTO for conversation data; **never infer RPO = 0 merely from using JDBC**.

## 5. Third Limit: The Ability to Forget

The word "forget" is often used for several distinct operations. Distinguish them before writing code:

| Type of Forgetting | Meaning | Example |
| --- | --- | --- |
| **Dropping out of context window** | Old messages are no longer selected for the prompt under the window mechanism. | `maxMessages(12)` causes details from distant turns to stop appearing in the next call. |
| **Policy expiration** | Data is purged upon reaching its configured retention period. | Support session logs auto-delete after the published retention period. |
| **Information correction** | An older value is replaced by a more valid value. | Address B replaces Address A; related summaries must also be updated. |
| **On-demand conversation deletion** | Deleting content linked to a conversation within policy scope. | Customer asks to delete yesterday's exchange. |
| **Deleting related personal data** | Deleting or rendering unusable data across relevant stores per applicable scope and obligations. | Deleting transcripts, summaries, embeddings, caches, and derived data eligible for deletion. |

**Falling out of the window is not equivalent to deletion from the system.** A message may stop appearing in the prompt while still existing in the repository, backups, logs, or Vector Store, depending on how each component is implemented.

### 5.1. Scope of `ChatMemory.clear`

Typical API:

~~~java
chatMemory.clear(authorizedConversationId);
~~~

This operation asks `ChatMemory` to delete the history tied to the conversation ID according to the repository and implementation in use. It is a useful part of a conversation-deletion feature, yet **not a command that erases every trace of the user across the application**.

Specifically, this operation does not automatically guarantee deletion of:

- Conversation snippets, embeddings, or metadata separately inserted into a **Vector Store**.
- Summaries, long-term memory profiles, events, and business tables created by the application.
- **Caches**, queues, observability logs, traces, data exports, and backups.
- Data previously sent to a model service under that service's own retention policy.

Deleting at the application layer also does not equate to "deleting from trained model weights". Therefore, when communicating forgetting scope to users, describe the exact storage locations and applicable policies accurately—never promise "completely forgotten" without verification.

### 5.2. Designing Deletion Across the Entire Data Lifecycle

A reliable deletion workflow must know everywhere conversation data went. Example in **design pseudocode**:

~~~text
forgetConversation(authenticatedUser, conversationId):
    requireOwnership(authenticatedUser, conversationId)
    markConversationAsDeleting(conversationId)
    stopOrRejectNewMemoryWrites(conversationId)

    clearChatMemory(conversationId)
    deleteSemanticRecords(tenantId, conversationId)
    deleteConversationSummaries(conversationId)
    invalidateConversationCaches(conversationId)
    applyRetentionPolicyToLogsAndBackups(conversationId)

    verifyRequiredStores()
    recordDeletionOutcomeAndOutstandingWork()
    onlyThenReportTheVerifiedScopeToUser()
~~~

The function names in this example represent **responsibilities you must implement**, not built-in Spring AI APIs. In multi-store systems, deletion can partially fail. You need progress tracking, safe retries, error monitoring, and a policy for data remaining in backups until retention expires. Never report completion until all required stores have confirmed.

A helpful practice is attaching `tenantId`, `userId`, `conversationId`, and source ID to **every derived record** (especially embeddings and summaries). Without traceability, it becomes very hard later to find every copy that needs updating or deleting.

### 5.3. Selective Forgetting and the Risk of Data Resurrection

Suppose a customer only wants to forget an old phone number while keeping technical support content. If only the transcript is edited, the old number may still appear in earlier summaries or vectors. The next retrieval turn can "resurrect" the deleted information.

Therefore, for selective forgetting, the application must track relationships between **source records and derived data**, then update or delete/reindex affected derivatives. Records lacking clear provenance rarely satisfy this requirement. In many cases, deleting the entire conversation and rebuilding context from permitted data is simpler and more verifiable than trying to excise one small fragment across many places.

### 5.4. Data Lifecycle and Privacy

Decide at design time:

- **Purpose of storage:** why does this content need to be remembered, and must verbatim text be stored or only business state?
- **Minimization:** avoid storing passwords, access tokens, sensitive payment details, and personal data serving no clear purpose.
- **Retention period:** how long until expiration; what role does the message window play compared to physical deletion policies?
- **Access rights:** who is permitted to read by tenant, user, role, and business rules?
- **Safeguards:** data-layer authorization, appropriate encryption, key management, limiting sensitive details in logs/traces.
- **Deletion verification:** evidence of deletion results, data retained under legal obligations or backup policies, and error handling.

Legal requirements and retention durations vary by product, data type, and region; base them on the policies and requirements applicable to your specific system.

## 6. Combining Short-Term Memory and Semantic Memory

A message window usually suits the last few turns of a conversation. For long conversations, an application might consider a semantic knowledge store to recall older details or summaries. However, adding a Vector Store introduces additional control points.

~~~mermaid
flowchart LR
    T["Identified transcript"] --> S["Select data permitted to retain"]
    S --> E["Create record / embedding"]
    E --> V[("Vector Store")]
    Q["New question + verified identity"] --> F["Filter permissions, validity, scope"]
    V --> F
    F --> K["Rank + verify provenance"]
    K --> P["Context passed to ChatClient"]
    C["Edit / delete workflow"] --> T
    C --> V
~~~

Limits to understand:

1. **Similarity is not chronological order.** Older documents can be semantically closer than newer ones; you need time metadata, versions, validity status, and precedence logic.
2. **Without permission to view, do not retrieve.** Filter tenant and permissions at the data query step; merely telling the model "do not reveal" is insufficient.
3. **Derived data must stay synchronized.** When transcripts are edited/deleted, related embeddings and summaries must be updated or deleted per policy.
4. **Critical facts must be verified.** Prefer the business database rather than inferring balances, prices, addresses, or permissions from an old chat snippet.
5. **Retrieval has costs.** Embedding, vector storage, querying, reranking, and prompt tokens all add latency/cost.

**Example:** A student asks the assistant "Remind me of the Spring AI study goal I mentioned last month." A semantic store can help locate that old statement. Yet if the question is "Have I completed the course yet?", the status from the learning system should be the primary authority. Both feel like "memory" colloquially, yet they require different sources of truth.

## 7. Trade-Offs Among Accuracy, Durability, Cost, and Privacy

No single memory configuration is optimal for every scenario.

| Decision | Expected Benefit | Trade-Off / Control Condition |
| --- | --- | --- |
| Increase `maxMessages` | Retains more recent context. | Increases tokens and latency; can still miss older facts and exceed context budget. |
| Summarize conversation | Reduces tokens when history is long. | Risks misinterpretation, losing edge cases, and requires version management and deleting derivatives. |
| Persist history in a durable DB | Enables recovery across restarts and multiple nodes. | Increases operational cost; requires authorization, backups, migrations, and retention. |
| Combine with Vector Store | Searches older info semantically. | Risks wrong/stale retrieval, embedding costs; requires permission filters and reindex/delete flows. |
| Shorten retention period | Reduces lingering data and exposure scope. | Reduces ability to recall older info; may require re-asking the user. |
| Fetch facts only from business systems | Improves accuracy on current state. | Depends on business source availability/latency; requires error-state handling. |

You can think of the cost of a single call approximately as:

~~~text
per-turn cost ≈
    input tokens (system + history + retrieval + question)
  + output tokens
  + embedding / query / storage / operational cost (if applicable)
~~~

This formula decomposes cost components, not pricing. Repeated history tokens typically grow with the context included per turn, so keeping extra history can multiply costs repeatedly. Before retaining data indefinitely, demonstrate measurable benefit to answer quality.

## 8. Practice: Verifying the Three Limits

Use a `ChatClient` application with a Memory Advisor like the example in section 2. Choose a server-issued `conversationId` dedicated to a test user. Do not use real sensitive data.

### Exercise A — Changing Information

1. Send: "I want notifications via email."
2. Follow up: "I changed my mind: from now on I only want in-app notifications."
3. Ask: "Which channel do I currently want notifications through?"
4. Observe the answer and the messages injected into the prompt.
5. Shrink `maxMessages`, add long conversation turns, and ask again; compare the results.

**Pass when:** the system prioritizes the updated preference or proactively verifies when evidence is no longer sufficient. Do not treat a model inference as official configuration state. If the application has a notification settings system, check the actual value from that system.

### Exercise B — Durability

1. Using the same `conversationId`, record three short conversation turns.
2. Stop the process and restart it, then ask about a detail from the first turn.
3. Repeat with a RAM-only repository and a properly configured durable repository.
4. Try resending the same request ID and sending two concurrent requests to the same conversation.
5. Inspect whether history preserves all roles, proper ordering, no duplicates, and proper permission boundaries.

**Pass when:** behavior matches the selected backend and the deduplication/ordering mechanisms the application actually implements. Do not treat a plausible-sounding model answer as sole proof of durability; inspect the repository.

### Exercise C — Forgetting and Derived Data

1. Create a test conversation and record its `conversationId`.
2. If the application indexes facts into a Vector Store or summary, create a linked record with the same ID.
3. Call `chatMemory.clear(conversationId)` and confirm chat history was removed per the repository.
4. Separately inspect the Vector Store, summaries, caches, and other storage locations. Identify what still remains.
5. Implement the deletion workflow at the application layer; repeat checks until all in-scope stores reflect the expected state.

**Pass when:** verification results match the published deletion scope, deleted data is no longer retrievable from required stores, and partial deletion failures are recorded for follow-up.

### Minimum Test Matrix

| Scenario | Assertion to Verify |
| --- | --- |
| Updating a fact twice | Answer uses the currently effective value, never reverting to the stale value on its own. |
| Message drops out of window | Application does not claim to know info no longer present in context. |
| Multi-tenant semantic retrieval | Cannot use another tenant's data despite high content similarity. |
| Restart after committed chat turn | Durable repository retrieves it again under the verified ID. |
| Retrying the same request | Application mechanism prevents duplicate writes if required. |
| Two concurrent update requests | Ordering/versioning rules hold at the business layer. |
| Deleting conversation with embeddings | Derived data is deleted/updated within the requested scope. |
| Failure deleting an auxiliary store | System records incomplete status and has follow-up remediation. |
| Conversation ID not owned by caller | Rejects read, edit, or delete; reveals no content. |

You can add tests with malicious instructions in history, unsupported answers, and distorted summary memory. These cases test the accuracy and safety limits of **the entire application**, not just the `ChatMemory` API.

## 9. Common Design Mistakes and How to Avoid Them

**"Transcript is saved, so the model must always remember."** The model only sees content actually injected into the prompt or tool results on the current turn. Check the Advisor, conversation ID, message window, and token budget.

**"Found in vectors means true."** Similarity scores carry no information about trustworthiness, validity period, or permissions. Use metadata, retrieval filters, and authoritative business sources.

**"With JDBC, data loss is impossible."** Commit failures, dropped connections, incomplete restores, and out-of-sync secondary stores still happen. Test real failure modes and monitor them.

**"`clear` deletes everything everywhere."** `clear` acts on `ChatMemory` according to its backend; derived systems and copies require separate workflows.

**"Using the same ID for a user to continue chatting is enough."** An ID does not prove authorization. Always check the authenticated principal, tenant, and access permissions before read/write/delete.

**"Increasing history always improves answers."** Long histories can mix stale facts, malicious content, noise, and cost. Keep only useful messages, retrieve conditionally, and verify critical facts.

## 10. Checklist for Bringing Memory into Production Applications

- [ ] Clearly separated the roles of `ChatMemory`, `ChatMemoryRepository`, Advisors, and Vector Store.
- [ ] `conversationId` ownership is verified server-side with explicit tenant boundaries.
- [ ] Facts requiring high accuracy are fetched from authoritative sources or verified before answering.
- [ ] Rules exist for handling stale info, contradictions, inaccurate summaries, and insufficiently grounded semantic retrieval results.
- [ ] `maxMessages`, token budget, latency, and cost are measured from realistic conversation turns.
- [ ] Storage backend, retries, write ordering, recoverability, and error handling are tested.
- [ ] Derived records carry metadata for lookup, update, and deletion by user/conversation.
- [ ] Expiration and deletion policies apply across transcripts, vectors, summaries, caches, logs, and backups within defined scope.
- [ ] Responses to deletion requests accurately reflect confirmed stores; partial failures are tracked.
- [ ] Tests exist for cross-tenant leakage, restarts, fact updates, and forgetting requests.

## 11. Self-Assessment Questions

1. Why is the statement "my address is A" stored verbatim in `ChatMemory` still insufficient to conclude the current shipping address is A?
2. What does `MessageWindowChatMemory.maxMessages(12)` limit? Can it guarantee the prompt stays below the token threshold?
3. Which risk does replacing an in-memory repository with a durable repository solve? Which risks around concurrent writes and idempotency remain?
4. If chat history has been `clear`ed, why might a summary or a Vector Store retrieval still make old information resurface?
5. Which data source would you use to answer "Has my order been paid for?" and why?
6. If a deletion step in the Vector Store fails, how should the application report the result and proceed?

**Reference answers:** (1) Storing a statement differs from verifying current truth; (2) bounds message count, does not guarantee token budget; (3) enables survival across restarts if write/commit succeeds, still needs duplicate and ordering controls; (4) `clear` does not automatically delete derived stores; (5) authoritative payment data; (6) record incomplete deletion, execute retry/remediation, and only confirm the verified scope.

---

### Takeaways

Memory in Spring AI helps an assistant **maintain context**, yet remembering must sit within a controlled data lifecycle. To answer **accurately**, verify the source and validity of information. To remember **durably**, use an appropriate backend, write mechanism, and recovery process. To **truly forget within application scope**, delete or update all related records, including derived data. These three goals must be designed and tested together.
