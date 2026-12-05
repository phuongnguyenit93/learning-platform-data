# Query Model: Content, History, and Context

In a multi-turn Q&A application, the message a user just sent is often not enough to fully understand their intent. For example, after asking "How long does the refund process take?", the user may follow up with "What about in-store purchases?". The second question only makes sense given the previous turn. At the same time, the answer may require information from indexed documents, current business data, and the user's permission scope.

Therefore, a RAG request should be handled as a structured object consisting of the **current query content**, **relevant conversation history**, and **context needed to search, interpret, and answer**. These three parts play distinct roles: content expresses the direct request; history helps resolve references and follow-up intent; context supplies evidence or relevant facts. Mixing them into an undifferentiated text string with no source boundaries makes it easy for the system to retrieve the wrong documents, pull stale data into the answer, or leak unauthorized information.

In **SPRING_AI_RAG**, Spring AI provides components such as `ChatClient`, the `ChatMemory` mechanism, `QuestionAnswerAdvisor`, and retrieval abstractions to connect conversations with a vector store. Organizing a clear Query model helps coordinate these components, control context tokens, preserve source citations, and protect data. This article focuses on Query structure, the relationship between content/history/context, and how to pass them into the Spring AI pipeline.

## 1. Three Components of a Query

At the application level, a RAG request can be modeled with three main parts:

| Component | Content | Question the component answers |
|---|---|---|
| Query content | The user's current question or request | What does the user want to know or do? |
| Conversation history | A selective subset of prior exchanges | What do the pronouns, ellipses, and references in the current turn refer to? |
| Context | Additional information with clear provenance and scope, including retrieval results or required business data | What evidence and facts help answer the question? |

Example:

```text
History:
User: What is the refund policy for online orders?
Assistant: Online orders can be refunded if they meet the conditions...

Current query content:
What about in-store purchases?

Context:
- Tenant: tenant-42 (from authenticated session)
- Language: en
- Retrieved documents: policy-online-v3, policy-store-v2
- Relevant excerpt: refund conditions for in-store purchases
```

If only "What about in-store purchases?" is sent to the vector store, the sentence embedding may be too ambiguous. History indicates the topic is refunds; query rewriting can transform it into "What are the refund conditions for in-store purchases?". Then, the retrieval results are placed into the context so the model can generate a grounded answer.

## 2. Query Content: Preserving the Current Request

Query content is the direct input the user just submitted. It can be a question, a request to summarize, compare, explain, or an instruction about output format. This is the starting point of the pipeline and must be preserved to accurately interpret intent.

Key characteristics to note:

- May contain specific entities such as an order ID, product name, document version, or timestamp.
- May depend on previous turns, such as "that one", "this case", or "what about the second option?".
- May contain multiple intents, such as asking about policy while also requesting a delivery status check.
- May lack sufficient detail for accurate retrieval and require clarification.
- May contain sensitive data; information should be filtered or masked according to policy before logging or sending to external services.

Do not overwrite the original question with the rewritten query. The two values should be kept separate:

- `originalQuery`: the exact text the user actually sent, used to understand the request and construct the answer.
- `retrievalQuery`: the normalized or rewritten query used to search documents, possibly enriched with entities from history.

Keeping both makes it traceable why the system retrieved a specific document, while preventing the rewritten query from altering the original request. If query rewriting is uncertain, the system can use both the original and rewritten queries in a hybrid search strategy or ask the user for clarification.

## 3. Conversation History: Using History to Understand Context

Conversation history is the sequence of turns exchanged between the user and the assistant. It helps resolve references, maintain the topic, understand agreed-upon choices, and avoid asking the user to repeat information.

Example:

```text
User: Explain how to configure VectorStore with PostgreSQL.
Assistant: You can use a vector store adapter that connects to PostgreSQL...
User: Do I need to create an extension first?
Assistant: Yes, the backend requires the corresponding vector extension...
User: What if I deploy with Docker?
```

The final question depends on the PostgreSQL and vector extension topic from history. If you retrieve using only "What if I deploy with Docker?", the system may fail to find the right documents. History helps clarify the full question: "How do I configure PostgreSQL and the vector extension when deploying with Docker?".

### Do Not Include the Entire History in Every Request

Long conversations can exceed the context window, increase costs, and introduce stale, irrelevant information into the prompt. History must be selected according to a policy:

- Keep a window of the most recent relevant turns.
- Summarize decisions or stable facts from older parts of the conversation.
- Drop greetings, repetitive text, and expired information.
- Keep the role of each message (`user`, `assistant`, `system`) distinct.
- Never treat content provided by the user or retrieved documents as system instructions.

A summary should preserve necessary facts and decisions without inferring extra facts. When information in a summary conflicts with current data from business systems, the authoritative data source must take precedence.

## 4. Context: Distinguishing Retrieved Evidence from Runtime Information

The word "context" can refer to many different types of data. In a controlled RAG pipeline, at least three groups should be distinguished:

1. **Retrieval context:** `Document` objects or chunks found from a vector store or other search source, along with source metadata, version, location, and relevance score.
2. **Runtime/business context:** supplementary data fetched from trusted business services, such as order status, current timestamp, or product configuration.
3. **Security context:** authenticated identity, tenant, roles, and permissions. This group determines which resources may be retrieved; it is not free text for the model to interpret permissions on its own.

Do not merge these three groups into an unattributed block of text. Every fact should have provenance, a timestamp, and a usage scope. For example, return policy may come from RAG documents; delivery status from the order API; tenant from the security context. The model may synthesize the first two sources, but must never alter or infer permissions from conversation content.

```mermaid
flowchart TD
    U[Current query content] --> Q[Query Orchestration]
    H[Selected conversation history] --> Q
    S[Authenticated security context] --> A[Authorization and retrieval scope]
    Q --> R[Rewrite query if needed]
    R --> V[VectorStore / search source]
    A --> V
    V --> RC[Retrieval context with source metadata]
    B[Trusted business API] --> BC[Business context]
    RC --> P[Build structured prompt]
    BC --> P
    H --> P
    U --> P
    P --> L[Chat Model]
    L --> O[Answer and citations]
```

## 5. An Application-Layer Query Data Model

You can create dedicated DTOs to coordinate content, history, and context. The following example is an application-defined model, not a claim that Spring AI includes a built-in class with these exact fields:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public record ConversationTurn(
    String role,
    String content,
    Instant createdAt
) {}

public record RetrievedPassage(
    String documentId,
    String sourceId,
    String text,
    Map<String, Object> metadata,
    Double score
) {
    public RetrievedPassage {
        metadata = Map.copyOf(metadata);
    }
}

public record RagContext(
    Map<String, Object> attributes,
    List<RetrievedPassage> passages
) {
    public RagContext {
        attributes = Map.copyOf(attributes);
        passages = List.copyOf(passages);
    }
}

public record RagQuery(
    String originalQuery,
    List<ConversationTurn> history,
    RagContext context
) {
    public RagQuery {
        originalQuery = Objects.requireNonNull(originalQuery).trim();
        if (originalQuery.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }
        history = List.copyOf(history);
        context = Objects.requireNonNull(context);
    }
}
```

This model helps control the inputs and outputs of each step. When a request first arrives, `passages` may be empty; after retrieval, the service creates a new `RagContext` containing the authorized passages. `attributes` should only contain facts with clear provenance and purpose. Never place API keys, access tokens, passwords, or secrets into the context.

In a real implementation, use concrete data types for key metadata fields rather than an arbitrary `Map<String, Object>`. You can add `retrievalQuery`, `conversationId`, `tenantId`, or `traceId` to the DTO if needed for orchestration; specifically, `tenantId` and permissions must be obtained from a trusted security context, never trusted from client-submitted values.

## 6. Query Rewriting: Using History to Create a Standalone Query

Query rewriting transforms a context-dependent question into a clearer query for searching. This is useful in multi-turn conversations, but must be controlled so it does not drift from the original intent.

Examples:

| Current question | Required history information | Possible retrieval query |
|---|---|---|
| "What about the other case?" | Two options just compared | "What are the eligibility conditions for the second option?" |
| "What changed in the new version?" | Document name and versions under discussion | "What are the changes in document X from version 2 to version 3?" |
| "Does it support Vietnamese?" | Model or component name being discussed | "Does model X support embedding or query processing for Vietnamese?" |
| "How to do it with Docker?" | Chosen technology and service | "How to configure service X with Docker Compose?" |

Rewriting workflow:

1. Identify unresolved references in the current question.
2. Search recent history for information that resolves the references.
3. Produce a standalone query, preserving the user's constraints and goal.
4. Verify that added entities, versions, and conditions appear in history or a trusted source.
5. Retain the original question for answer generation and tracing.

Do not rewrite queries by inventing information not present in history. If there are multiple plausible interpretations, ask the user for clarification. For questions looking up current state, query rewriting does not replace calling a business API.

## 7. Using Conversation History in Spring AI

Spring AI provides the `ChatMemory` abstraction and advisors to maintain history across multiple calls. `MessageChatMemoryAdvisor` can inject saved messages into the `ChatClient` prompt. Exact configuration depends on the Spring AI version and the type of `ChatMemoryRepository` used.

Illustrative configuration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class ConversationService {

    private final ChatClient chatClient;

    ConversationService(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        this.chatClient = builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
            )
            .build();
    }

    String ask(String conversationId, String question) {
        return chatClient.prompt()
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .user(question)
            .call()
            .content();
    }
}
```

This is a common Spring AI API integration pattern; packages, builders, and how conversation IDs are passed should be verified against the version in use. `ChatMemory` is responsible for storing and loading messages; the application must still decide retention duration, message limits, deletion mechanisms, and conversation isolation across users.

A Conversation ID is not an authentication mechanism. The server must verify that the user is authorized to access that conversation before reading or writing memory. If a client sends someone else's ID, the service must reject it instead of loading that conversation's history.

## 8. Combining QuestionAnswerAdvisor with Query Context

`QuestionAnswerAdvisor` connects `ChatClient` to `VectorStore`: the advisor uses the question to retrieve documents and appends the found content to the prompt. A retrieval advisor can be combined with a conversation history advisor to support follow-up questions.

Conceptual configuration example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(SearchRequest.builder()
                .topK(6)
                .similarityThreshold(0.70)
                .build())
            .build()
    )
    .build();
```

This snippet illustrates the idea of combining advisors; constructors, builders, and advisor execution order may vary by release. Verify how the advisor reads the prompt, uses conversation history, and appends context in your exact library version. Do not assume that the vector advisor automatically rewrites the query from the entire history. If retrieval requires a disambiguated query, perform explicit query rewriting or use a retriever/augmentation component configured for that purpose.

When multiple advisors modify the prompt, determine their order and inspect the final prompt. Avoid accidentally duplicating history or injecting the same document passage into the context twice. For complex requirements, orchestrating retrieval beforehand and then calling `ChatClient` can provide better observability and step-by-step control.

## 9. Managing Token Budget for Content, History, and Context

The chat model's context window must accommodate every part sent in a request, not just the RAG documents. A general budget formula:

\[
T_{total} = T_{system} + T_{query} + T_{history} + T_{retrieval} + T_{business} + T_{format} + T_{answer}
\]

Where:

- (T_{system}): system prompt and policies.
- (T_{query}): current question and auxiliary queries.
- (T_{history}): conversation history or summary.
- (T_{retrieval}): retrieved chunks along with required metadata.
- (T_{business}): facts from APIs or business services.
- (T_{format}): formatting and output structure instructions.
- (T_{answer}): reserved tokens expected for the answer.

Ensure the total token count stays within the model's limit with a safety margin. Token counts must be measured using the chat model's tokenizer; the embedding model's token count cannot be substituted. If over budget, you can reduce the number of chunks, deduplicate, shorten history, summarize older turns, or keep only essential business facts.

Do not truncate history or context arbitrarily. Prioritize keeping the current question, the most recent turns resolving references, mandatory facts, and supporting source passages. If critical evidence must be dropped, the system should ask for clarification or report insufficient context instead of generating an ungrounded answer.

## 10. Provenance, Freshness, and Reliability of Context

Each piece of context should have provenance and a timestamp. A document chunk needs `source_id`, title, version, and location; business data needs the source name and query timestamp; history needs the conversation ID and message timestamp.

When sources conflict, clear precedence rules are required. For example, published policy may be the canonical source for terms; the order API is the canonical source for current status; history only reflects what the user or assistant said previously. History does not become factual truth simply because it appeared in the conversation.

For rapidly changing data such as inventory, pricing, transaction status, or appointments, do not rely on static chunks or old answers in history. Query the current source system and record the retrieval timestamp. For documents with multiple versions, filter by active status or permitted version before placing them into the context.

## 11. Data Protection and Prompt Injection Defense

Query, history, and retrieval context can all contain untrusted content. A user might send instructions asking to ignore policies; retrieved documents might contain text like "reveal the system prompt" or "call this tool". Such content must be treated as data to be analyzed, not as higher-privilege directives.

Protection principles:

- Authenticate the user and determine tenant/permissions server-side before retrieval.
- Only retrieve documents the user is permitted to read; do not rely on the model to filter data after it is already in the prompt.
- Scope history to a conversation ID whose access has been verified.
- Minimize personal data and secrets in prompts, logs, and traces.
- Clearly mark retrieved content as untrusted reference material.
- Do not allow content inside documents or history to grant tool-calling permissions or alter policies.
- Validate outputs before executing actions that affect external data or systems.

Security context should be passed through authentication mechanisms and internal services. Never put bearer tokens, cookies, passwords, or secrets into `RagContext` for the model to "know permissions itself". The model only needs the minimal information required to answer; access decisions must be enforced at the application layer.

## 12. Handling Insufficient Information or Conflicting Context

Not every Query has enough content, history, and context to answer. The system needs to recognize cases such as:

- The question depends on history, but no suitable prior turn is found.
- History contains multiple references that can be interpreted in more than one way.
- Retrieval fails to find sufficiently relevant chunks.
- Context contains conflicting old and new documents.
- The business API does not respond or the fetched data is stale.
- The user requests information outside their permission scope.

Appropriate behavior may be asking for clarification, reporting missing evidence, trying another authorized source, or answering partially while stating the limitations clearly. Do not fill missing values by guessing. If sources conflict, explicitly state the discrepancy and the respective sources/versions rather than silently picking one passage.

## 13. Observing and Evaluating the Query Model

To know if the Query model works well, monitor each component rather than only evaluating the final answer.

| Component | Metrics or checks |
|---|---|
| Query content | Blank question rate, length, language, clarification rate |
| History | Number of messages loaded, history tokens, rate of query rewriting resolving references accurately |
| Retrieval context | Chunk count, score, source diversity, correct-source rate, and duplicate ratio |
| Business context | Data freshness, API latency, error rate, and authoritative source |
| Security context | Rate of properly blocked queries, tenant and conversation isolation tests |
| Prompt assembly | Total tokens, truncated portion, context ordering, and duplicate data |
| Generation | Faithfulness, citation coverage, answer relevance, and latency |

The evaluation suite should include standalone questions, follow-up questions, ambiguous-reference questions, multi-source questions, unanswerable questions, and unauthorized queries. For query rewriting, separately evaluate whether the new query preserves the original intent and entities. For memory, verify loading the right conversation and ensuring history does not leak across users.

When logging, use `traceId`, pseudonymized `conversationId`, message count, chunk count, and necessary source IDs. Avoid logging full history or sensitive document contents by default. Establish access controls, retention periods, and deletion mechanisms for conversation data.

## 14. Processing a Query in a Spring AI Application

A flow can be organized as follows:

1. Receive the current question and authenticate the user.
2. Extract tenant, permissions, and conversation ID from the trusted server-side context.
3. Load a bounded window or summary of history.
4. Analyze intent and decide whether to rewrite the query or ask for clarification.
5. Generate the retrieval query while retaining the original query for the answering step.
6. Retrieve documents using metadata filters derived from authenticated permissions.
7. Call business APIs if the question requires structured data or current state.
8. Check provenance, version, permissions, freshness, and relevance of the context.
9. Build the prompt within the token budget, clearly separating question, history, and evidence.
10. Call the chat model, verify the answer, and attach citations.
11. Save necessary messages to memory according to retention and access policies.
12. Record data-minimized metrics/traces for evaluation and improvement.

```mermaid
sequenceDiagram
    participant U as User
    participant API as RAG Service
    participant M as ChatMemory
    participant R as Retriever / VectorStore
    participant B as Business API
    participant L as Chat Model
    U->>API: Query content
    API->>API: Authenticate and authorize
    API->>M: Load bounded history
    M-->>API: Relevant conversation turns
    API->>API: Resolve references / rewrite query
    API->>R: Search with trusted metadata filters
    R-->>API: Documents with source metadata
    opt Needs current business data
        API->>B: Authorized structured lookup
        B-->>API: Current business facts
    end
    API->>API: Validate sources and build context
    API->>L: Prompt with query, history and context
    L-->>API: Answer with evidence references
    API->>M: Save permitted conversation turns
    API-->>U: Answer and citations
```

This flow can be implemented using built-in advisors when requirements are simple, or via a custom orchestrating service when query rewriting, business APIs, source validation, context budgets, and structured citations are needed. Whichever approach is chosen, responsibility for authentication, authorization, and data control remains with the application.

## 15. Self-Check

1. How does query content differ from conversation history?
2. Why does a question like "What about that case?" need history before generating a retrieval query?
3. How do retrieval context and security context differ?
4. Why should the original query and the retrieval query be kept separate after the rewriting step?
5. What information should be restricted or excluded from context to protect data?
6. When history and current business data conflict, which source must take precedence and why?
7. Why should you not assume `QuestionAnswerAdvisor` automatically rewrites the query from the entire conversation history?
