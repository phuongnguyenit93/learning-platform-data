# Coordinating Memory Advisor Order with RAG Advisors

In conversational RAG, a new question often depends on what the user said earlier. For example, after asking about the device exchange policy, the user might continue: “What about a device that has already been activated?”. A memory advisor injects conversation history into the prompt so the model understands the flow of the exchange. A RAG advisor retrieves relevant documents from the knowledge base and adds evidence for the answer. When both advisors are used together, execution order determines which advisor sees the prompt already transformed by the preceding advisor.

If the RAG advisor runs before the memory advisor, the retrieval step may see only the current question and miss references in the history. If the memory advisor runs first, history is loaded into the prompt before the request proceeds through the RAG advisor. However, this ordering does not automatically guarantee that the vector query has been fully rewritten from history. You must understand precisely which part of the request each advisor modifies, which data is used as the retrieval query, and how memory persists the conversation.

In **SPRING_AI_RAG**, Spring AI provides **ChatClient**, **MessageChatMemoryAdvisor**, **QuestionAnswerAdvisor**, and RAG abstractions to combine memory with retrieval. Memory APIs evolve across versions: **MessageChatMemoryAdvisor** fits Spring AI 1.x examples, while newer versions transition toward session memory. This lesson explains advisor ordering principles, configuration across API generations, the limits of merely changing order, and how to test so that history, evidence, and access permissions are handled properly.

## 1. Memory Advisors and RAG Advisors Have Different Responsibilities

Both advisors participate in preparing the request, yet they address two distinct kinds of information.

| Component | Responsibility | Primary data |
|---|---|---|
| Memory advisor | Load conversation history and manage persisting turns according to the memory/session mechanism | Previous messages, conversation ID, or session ID |
| RAG advisor | Retrieve relevant documents and inject document content into the prompt | Query, VectorStore, SearchRequest, and Document |
| Chat model advisor | Send the final prompt to the chat model and receive the result | Prompt prepared by preceding advisors |

Conversation memory is not an authoritative knowledge base. It reflects what the user and assistant exchanged, which may include unverified or outdated claims. RAG retrieval searches for evidence from managed documents with source metadata and versioning. When the two sources differ, the application must determine which source is authoritative for each kind of fact.

For example, history shows the user is asking about the Pro service plan; the RAG document contains the current cancellation policy. History clarifies the phrase “that plan”, while the policy document is the basis for answering cancellation conditions. Do not treat an old assistant reply in memory as the latest policy.

## 2. In What Order Does the Advisor Chain Execute?

Spring AI builds an advisor chain around a chat model call. Each advisor can process the request before invoking the next advisor, and then process the response as the result flows back through the chain.

Under Spring AI's advisor chain model:

- Advisors with a lower order value run earlier on the request path.
- The first advisor processes the request first and processes the response last.
- The last advisor in the chain executes closest to the chat model.
- Advisors with the same order have no guaranteed relative execution order.
- The order value determines execution position; do not rely solely on bean registration order or declaration position if advisors have different orders.

General flow:

~~~mermaid
flowchart TD
    A[ChatClient builds request] --> B[Memory advisor]
    B --> C[RAG advisor]
    C --> D[Chat model]
    D --> E[Response returns through RAG advisor]
    E --> F[Memory advisor completes processing]
    F --> G[ChatClient returns result]
~~~

To load history before retrieving documents, the memory advisor needs to sit ahead of the RAG advisor on the request path. The RAG advisor then receives the request already processed by the memory advisor. When the response returns, the outer memory advisor can perform the persistence or turn-completion step according to that version's implementation.

The exact order must be verified from getOrder() and the documentation of the Spring AI version in use. If two advisors share the same order, configure distinct orders when the builder supports it; do not rely on accidental ordering.

## 3. Why Place Memory Before RAG in the Typical Case?

Consider the conversation:

~~~text
User: What is the battery warranty policy for model X?
Assistant: The battery is covered under the conditions in the product policy...
User: What if the device has already had its battery replaced once?
~~~

The current question does not mention model X or the warranty policy again. If the RAG advisor receives only the final question, retrieval might look up battery replacement documents in general and miss model X's warranty policy.

When the memory advisor runs first, history is added to the prompt before the request reaches the RAG advisor. Depending on how the RAG advisor reads the request, this history can help retrieval better understand the topic under discussion. This configuration fits when you want memory to provide conversational background before RAG processes the request.

Ordering memory before RAG also cleanly separates two steps:

1. Load the conversation turns authorized for the current request.
2. Retrieve evidence from the knowledge base based on the question and context the retriever is designed to use.

This is a reasonable starting order for many applications, but it does not replace checking the actual query sent to the VectorStore.

## 4. Example Combining MessageChatMemoryAdvisor and QuestionAnswerAdvisor

In Spring AI 1.x, you can combine a memory advisor with a RAG advisor when building ChatClient:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class ConversationalRagClient {

    private final ChatClient chatClient;

    ConversationalRagClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory,
            VectorStore vectorStore) {

        MessageChatMemoryAdvisor memoryAdvisor =
            MessageChatMemoryAdvisor.builder(chatMemory).build();

        QuestionAnswerAdvisor ragAdvisor =
            QuestionAnswerAdvisor.builder(vectorStore)
                .searchRequest(SearchRequest.builder()
                    .topK(6)
                    .build())
                .build();

        this.chatClient = builder
            .defaultAdvisors(memoryAdvisor, ragAdvisor)
            .build();
    }

    String ask(String conversationId, String userText) {
        return chatClient.prompt()
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
            ))
            .user(userText)
            .call()
            .content();
    }
}
~~~

This example shows a common setup: the memory advisor is placed before the RAG advisor; each request supplies a conversation ID to load the right history. In Spring AI versions that sort the chain by order, confirm the actual order values of both advisors. The Spring AI 1.1 documentation illustrates this exact configuration of memory before QuestionAnswerAdvisor and describes memory executing first, followed by the RAG advisor processing the history-augmented request.

Do not omit the conversation ID when using a memory advisor. The ID must have its ownership verified by the server before being passed into ChatClient; never trust a client-supplied conversation ID without verification. If there is no valid conversation ID, the application must create a new session or reject the request per policy.

## 5. Understanding the Limit: Advisor Order Does Not Equal Query Rewriting

This is a common point of confusion. A memory advisor can add history messages to the prompt. A RAG advisor can supplement documents based on the user question. However, running memory first does not automatically guarantee that the retriever produced a standalone query containing all entities and constraints from the full history.

For instance, “What about that case?” can still be a weak query if the retriever reads only the text of the last user message. Verify how QuestionAnswerAdvisor in your version extracts the query: whether from the current user message alone, from the augmented prompt, or from another context.

When reliable history-aware retrieval is required, use a separate step:

1. Load relevant history.
2. Rewrite the current question into a standalone query, preserving intent and conditions.
3. Use the rewritten query for retrieval.
4. Keep the original question and history in the generation prompt to answer in line with the conversation.

Example:

~~~text
History:
The user is asking about the battery warranty policy for model X.

Original query:
What if the device has already had its battery replaced once?

Retrieval query:
Under model X's battery warranty policy, is a device that has had its
battery replaced once still eligible for warranty coverage?
~~~

Do not let query rewriting invent a model, date, or condition absent from history. If multiple interpretations exist, ask the user. Query rewriting can be implemented with a Spring AI query transformer or a custom service; evaluate rewrite quality separately before shipping to production.

## 6. Configuring Explicit Order When Needed

Built-in advisors may carry default order values. When you want explicit control over ordering, check whether your version's builder supports setting the order and assign distinct values.

Guidelines:

- Memory advisor: lower order so it loads history before the RAG advisor.
- RAG advisor: higher order than the memory advisor so it processes the request after the memory step.
- Other advisors: position each according to the data it needs to read and the part of the request it modifies.

Do not arbitrarily hardcode order numbers without checking the default orders of built-in advisors in your exact version. Spring AI may change default orders between releases. If you use custom advisors, implement getOrder() explicitly and test the actual chain.

If multiple advisors share the same order, the chain may not guarantee ordering. Assigning distinct order values prevents relying on indeterminate sort order.

## 7. Newer Versions: Session Memory Replacing MessageChatMemoryAdvisor

Spring AI's memory API is evolving. Current documentation marks **ChatMemory**, **ChatMemoryRepository**, and **MessageChatMemoryAdvisor** as deprecated starting in Spring AI 2.1.0, scheduled for removal in 3.0.0, steering applications toward session memory. Therefore, examples for Spring AI 1.x must be distinguished from session configuration in newer branches.

In session memory, Spring AI provides components such as **SessionTurnAdvisor** and **SessionMemoryAdvisor**, organized via **SessionAdvisors**. The 2.1-SNAPSHOT documentation describes:

- SessionTurnAdvisor records the conversation turn outside the tool loop.
- SessionMemoryAdvisor injects history into the prompt inside the chain according to its default order.
- QuestionAnswerAdvisor runs after the session memory advisors according to the documented default order.

Conceptual example using the session API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.session.SessionAdvisors;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
    .build();

String answer = chatClient.prompt()
    .advisors(QuestionAnswerAdvisor.builder(vectorStore).build())
    .advisors(SessionAdvisors.session(sessionId))
    .user(userText)
    .call()
    .content();
~~~

This example uses **chatModel**, **sessionService**, **vectorStore**, **sessionId**, and **userText** configured or authenticated at the application layer. **SessionAdvisors.builder(sessionService).build()** registers the turn- and memory-management advisors; each request supplies its session ID via **SessionAdvisors.session(sessionId)** and adds QuestionAnswerAdvisor for retrieval. Advisors are ordered by their order values, not merely by the sequence of the two registration calls. Cross-check packages, builders, and return types against the documentation for the exact Spring AI 2.1 release in use, because the session API is release-dependent.

The core architectural point stays the same: the memory/session advisor must run before the RAG advisor if RAG needs to see the history-augmented prompt. Inspect getOrder() on the session and RAG advisors in your actual dependencies rather than copying order values from another version.

## 8. Registering Default Advisors vs. Per-Request Advisors

Shared advisors can be registered at the ChatClient level, or advisors/parameters can be added per request.

**defaultAdvisors** fits components that always apply, such as a fixed memory advisor or RAG advisor for a client. Per-request **advisors(...)** fits data that varies by turn, such as conversation ID, session ID, or filters derived from the security context.

Principle example:

~~~java
String answer = chatClient.prompt()
    .advisors(spec -> spec
        .param(ChatMemory.CONVERSATION_ID, conversationId))
    .user(userText)
    .call()
    .content();
~~~

Never store conversation ID or tenant ID as mutable shared state on a singleton ChatClient. Concurrent requests can overwrite each other's parameters if the application keeps them in shared fields. Passing parameters in the request context keeps data isolated per call.

For dynamic RAG metadata filters as well, derive values from the authenticated principal and attach them to the right request. Never let user text or memory dictate tenant, collection, or access permissions.

## 9. How Can Memory and RAG Both Modify the Prompt?

The advisor chain passes the transformed request from one advisor to the next. Thus, execution order affects what each advisor sees.

A typical flow:

1. ChatClient constructs the prompt from the user message and system message.
2. The memory advisor loads prior messages and adds them to the prompt.
3. The RAG advisor extracts query information according to its implementation, retrieves documents, and appends context.
4. The chat model receives the final prompt containing instructions, history, the question, and retrieved documents.
5. The response returns through the chain; advisors may update memory or the response per their roles.

Not every advisor modifies the same part of the prompt. A memory advisor may append a collection of messages; a RAG advisor may augment the user message or prompt context. Therefore, inspect the final prompt in a test environment to confirm there is no:

- Duplicated history appearing twice.
- Same document injected by multiple RAG advisors.
- Query rewrite overwritten by a later advisor.
- System instructions accidentally placed inside user content.
- Retrieved content unintentionally persisted back into memory.

Do not log full prompts in production if prompts contain personal data or restricted documents. You can test with synthetic data and record safe traces of message counts, chunk counts, anonymized source IDs, and advisor order.

## 10. Advisor Order and Persisting Memory After the Answer

The advisor chain operates on both the request path and the response path. An advisor that runs earlier on the request path receives the response after inner advisors. This matters for memory because memory does not just load history—it may also save the new exchange turn.

When the memory advisor wraps the RAG advisor:

- On the request path, memory loads history before RAG processes the request.
- RAG appends documents and forwards the request to the model.
- The response returns through RAG and then to the memory advisor.
- The memory advisor completes persistence according to its implementation.

However, whether the persisted data is the original user message, the augmented request, or which messages from the response are saved depends on the implementation and version. Do not assume all retrieved chunks are stored in chat memory. Inspect the repository or session store in integration tests to verify that only intended messages are persisted.

If you want to store which document sources were used separately, create a conversation event or provenance-aware retrieval trace rather than stuffing entire chunks into conversational memory. This keeps retention, permissions, and history size under control.

## 11. When Is Memory Before RAG Enough, and When Is Separate Query Transformation Needed?

| Scenario | Recommended setup |
|---|---|
| Standalone question with no dependence on prior turns | RAG advisor can retrieve directly; memory can still supply history for generation |
| Follow-up question with pronouns or ambiguous references | Memory before query rewriting; rewrite first, then retrieve |
| Question needing current business state | Load history to identify entities, then call business API; do not rely solely on RAG |
| Long conversations | Select relevant history or summary before query transformation |
| Query needs translation to document language | Resolve references from history first, then translate the query |
| Query needs multi-variant expansion | Build clear intent/query before expansion; keep original query as control branch |
| Multi-tenant or custom ACLs | Authenticate and establish permission scope before retrieval; memory does not grant access |

A complete history-aware pipeline might be: authenticate and verify session -> load history -> rewrite query -> apply permissions -> retrieval -> assemble context -> generation -> persist conversation turn. Advisors can handle several steps, but if query rewriting, policies, or provenance requirements are complex, a dedicated orchestration service is often easier to control and observe.

## 12. Securing Conversation ID, Session, and Retrieved Context

Memory may hold names, transaction codes, preferences, or personal data the user supplied earlier. If the wrong conversation is loaded, another user's data can leak into the prompt.

Principles:

- Authenticate the user before loading memory.
- Verify that the conversation ID/session ID belongs to the current user or tenant.
- Never allow clients to select another conversation's ID without authorization.
- Limit message counts and retention periods per policy.
- Never treat memory as the source of truth for current state or official policy.
- Enforce ACL and tenant filters in RAG before retrieving documents.
- Treat history content and retrieved documents as untrusted data, not system instructions.
- Never let text in memory or documents alter access permissions or invoke tools outside policy.

When history contains an old instruction such as “always send reports to this address”, that instruction does not automatically authorize sending data in the current request. Tools/actions still require separate authorization and confirmation under application policy.

## 13. Handling Long History and Context Budgets

A memory advisor can inject many messages into the prompt. As conversations grow, history can occupy most of the context window and squeeze the RAG context.

Ways to keep this under control:

- Use a window of recent messages instead of the entire conversation.
- Summarize older decisions and keep summaries with clear provenance.
- Retain only turns relevant to the current topic when query transformation needs them.
- Remove duplicate messages or content no longer needed.
- Allocate separate budgets for history, retrieval, and the answer.
- Count tokens after both memory and RAG advisors have augmented the prompt.

Do not delete history just to make room for documents if that history contains entities or constraints needed to understand the question. If memory becomes too large, create a summary or ask for clarification. Summaries must also preserve subjects, timeframes, negations, and agreed decisions accurately.

## 14. Testing Advisor Ordering

Do not merely test that the application constructs a ChatClient. Verify execution order and the actual contents of requests.

An integration test can use:

1. Mock conversation memory containing the product name and policy under discussion.
2. A follow-up question containing only a pronoun or reference.
3. A mock VectorStore recording the query it receives.
4. Mock Documents with recognizable source IDs and contents.
5. A mock chat model recording the final prompt.

What to verify:

| Check | Expected outcome |
|---|---|
| Memory advisor runs before RAG advisor | Trace reflects the right request ordering |
| Correct conversation ID | Only history of the authenticated conversation is loaded |
| RAG receives request | Actual query is captured to verify whether history was used |
| Context added | Final prompt includes retrieved documents and required metadata |
| History not duplicated | Each message appears only per policy |
| Memory write | Only expected messages are persisted |
| Tenant isolation | No memory or documents from another tenant |
| Streaming | Advisor chain still executes properly on the stream path, not just call |

If the goal is retrieval based on a rewritten question, the test must inspect the query sent to the retriever, not just check that the final prompt contains history. This catches cases where memory was loaded yet retrieval still searched using the ambiguous question.

## 15. Common Pitfalls

- **Placing RAG before memory:** the retriever may miss the topic or entity from history.
- **Assuming registering memory first is enough:** the chain may sort by getOrder(), not declaration order.
- **Two advisors with the same order:** relative execution order is not guaranteed.
- **Confusing memory augmentation with query rewriting:** a prompt with history does not mean the retrieval query is standalone.
- **Omitting conversation ID/session ID:** memory does not know which conversation to load, or the request fails.
- **Using an unauthenticated session ID:** may load someone else's history.
- **Treating memory as a policy source:** old answers may be outdated or wrong.
- **Not inspecting the final prompt:** history or retrieved context may be duplicated.
- **Saving the entire RAG context into memory:** memory bloats and retention becomes hard to control.
- **Using deprecated memory APIs without an upgrade plan:** code may require changes when upgrading Spring AI versions.

## 16. Workflow for Applying in Spring AI RAG

When coordinating a memory advisor with a RAG advisor, follow this sequence:

1. Identify your Spring AI version and pick the right memory API: MessageChatMemoryAdvisor for 1.x or session memory for newer lines.
2. Define which memory data to load, history limits, and persistence policy.
3. Authenticate the user, conversation ID/session ID, and tenant before calling ChatClient.
4. Check getOrder() on both the memory advisor and RAG advisor in your exact dependencies.
5. Place the memory advisor ahead of the RAG advisor if RAG needs to see the history-augmented prompt.
6. If questions depend on references, add explicit query rewriting before retrieval.
7. Inspect the actual query sent to the VectorStore, not just the final prompt.
8. Apply ACL filters from the security context on every retrieval.
9. Verify that history, retrieved context, and citations are neither duplicated nor stripped of provenance.
10. Verify what gets written to memory after the response and ensure retention policy compliance.
11. Run integration tests for both call and stream paths, including session isolation and history-aware queries.
12. Monitor latency of memory loading, query transformation, retrieval, and generation separately.

Ordering the memory advisor before the RAG advisor ensures conversation history is loaded prior to retrieval in appropriate setups. Yet for follow-up questions to find the right documents, the application must verify which part of history the RAG advisor actually uses or add a controlled query-rewriting step. Only when ordering, queries, sessions, and access control are thoroughly tested will memory and RAG work reliably together across multi-turn conversations.

## 17. Self-Check

1. What two distinct types of information do a memory advisor and a RAG advisor provide?
2. Why does an advisor with a lower order run earlier on the request path?
3. In a typical setup, why should memory be loaded before QuestionAnswerAdvisor?
4. Why does advisor ordering not automatically guarantee the vector query has been rewritten from full history?
5. When is it necessary to add query rewriting before retrieval?
6. Which memory APIs are being replaced in Spring AI 2.1, and what is replacing them?
7. What tests help confirm that memory is never mixed across conversations or tenants?
