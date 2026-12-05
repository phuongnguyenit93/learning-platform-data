# Configuring Retrieved Result Count via Builder or TOP_K Parameter

In the **VectorStoreChatMemoryAdvisor** section of the **SPRING_AI_MEMORY_ADVISORS** module, an important decision is **how many relevant memories should be retrieved from the Vector Store on each turn to feed back into the prompt?** Retrieving too few can miss needed information; retrieving too many lengthens the prompt, increasing tokens, latency, and the risk of noise.

Spring AI lets you configure the retrieved result count (`topK`) in two main ways:

1. `VectorStoreChatMemoryAdvisor.builder(vectorStore).defaultTopK(n)` — sets the **default** for every request using that Advisor instance.
2. `.advisors(spec -> spec.param(VectorStoreChatMemoryAdvisor.TOP_K, n))` — **overrides the result count only for the current request**, without altering the default configuration.

This lesson progresses from the meaning of `topK` to Java examples, differences from `maxMessages`, inspecting actual result counts, protecting `conversationId`, bounding costs, and choosing an appropriate `K`.

> **Version scope:** examples are based on the API described in Spring AI **2.1.0** documentation. `VectorStoreChatMemoryAdvisor` is **not deprecated** in this release. Conversely, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked deprecated as of 2.1.0 and planned for removal in 3.0.0 in favor of **Session Memory**. Do not assume from that that `VectorStoreChatMemoryAdvisor` has also been removed. In very old Spring AI branches, constant names and defaults may differ; check the version comparison notes.

## 1. Understanding the Exact Purpose of topK

`VectorStoreChatMemoryAdvisor` stores the **text content of user and assistant messages** in a `VectorStore` as `Document` entries with metadata. When a follow-up question arrives, the Advisor searches for messages **semantically similar** to the question, then merges those found messages into the system prompt content for the model to reference.

```mermaid
flowchart TD
    A["New request + conversationId"] --> B["VectorStoreChatMemoryAdvisor"]
    B --> C["Build semantic query from UserMessage"]
    C --> D["VectorStore similarity search"]
    D --> E["Filter conversationId + take up to topK results"]
    E --> F["Inject memory entries into system prompt"]
    F --> G["ChatModel responds"]
    B --> H["Store UserMessage"]
    G --> I["Store AssistantMessage"]
    H --> J[("VectorStore")]
    I --> J
    J --> D
```

**`topK` is a cap on the number of results requested from the query**, not a guarantee that exactly `K` messages are always returned. Actual returned results may be fewer because:

- A new conversation has no stored messages yet.
- Only a few messages belong to the matching `conversationId`.
- The backend applies additional filters or similarity conditions.
- Data was deleted, not yet indexed, or experiencing sync lag.
- The Vector Store has its own query policies/limits that must be checked.

For example, the question "Which language did I choose when learning Java?" might retrieve a user statement from many turns ago such as "From now on, explain in English." With `topK = 3`, the Advisor requests up to three relevant entries, not necessarily the three **most recent messages chronologically**.

### Two Commonly Confused Concepts

| Parameter | Effect | How to Choose |
| --- | --- | --- |
| `VectorStoreChatMemoryAdvisor.defaultTopK(6)` | By default retrieves up to around six similar messages per request. | Based on recall needs, prompt budget, and evaluation results. |
| `MessageWindowChatMemory.maxMessages(6)` | Limits the number of message objects kept in the **recent conversation window**. | Based on turn count, token limits, and continuity needs. |

These two parameters belong to **two different memory strategies**. One searches by vector similarity; the other retains part of history under a window policy. Increasing `topK` **does not** cause `MessageWindowChatMemory` to keep more older messages.

## 2. Data Lifecycle in VectorStoreChatMemoryAdvisor

Per Spring AI 2.1, the Advisor performs three tasks:

1. Before calling the model, **searches** messages belonging to the current conversation, based on the `UserMessage` text and the selected result count.
2. Injects the found messages into the **system message** through the Advisor's template. These messages are wrapped as historical data rather than typed `UserMessage`/`AssistantMessage` entries in the prompt message list.
3. Writes `UserMessage` to the Vector Store and, after receiving the response, writes `AssistantMessage`.

Each message is stored as a `Document` whose text is the message content, with typical metadata:

| Metadata | Meaning |
| --- | --- |
| `conversationId` | Conversation identifier, used for retrieval filtering. |
| `messageType` | Stored role, typically `USER` or `ASSISTANT`. |
| Additional supported metadata | Accompanying message info per serialization and backend capabilities. |

**Limitations to understand:** this Advisor stores only the text portion of user/assistant messages, not `SystemMessage`, `ToolResponseMessage`, or media as a complete transcript. In its default configuration, the Advisor sits **outside the tool-calling loop**, so it normally writes the user message and final assistant response, not intermediate tool exchanges.

`VectorStoreChatMemoryAdvisor` **does not require `ChatMemoryRepository`** as its backend; it uses `VectorStore` directly. If an application also registers `MessageChatMemoryAdvisor` or Session Memory Advisor, that is a **separate** memory mechanism, which can inject overlapping content into the prompt unless designed cleanly.

### Ordered by Relevance, Not Chronology

A new question may pull messages from turn 2, turn 40, and turn 13 based on proximity in embedding space. Results do not inherently form a continuous dialogue or appear sorted from oldest to newest.

```text
Chronological history:
U1 -> A1 -> U2 -> A2 -> ... -> U40 -> A40

Current question: "Which database did I plan to use earlier?"

Similarity search results, topK=3 (illustrative):
[U2 ("I choose PostgreSQL"),
 A13 ("Consider PostgreSQL JDBC"),
 U40 ("Tell me more about the old database")]

These are 3 relevant memories, not the last 3 messages.
```

If an application needs to preserve the Q&A flow **in original chronological order**, consider pairing Session Memory/Message memory instead of expecting `topK` to reconstruct an exact full transcript.

## 3. Adding the Right Dependencies and VectorStore

`VectorStoreChatMemoryAdvisor` resides in the **`spring-ai-vector-store-advisor`** module. It does **not** have a dedicated starter or auto-configuration that pre-creates the Advisor; the application must instantiate it and register it with `ChatClient`.

Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
    // Add the Vector Store and EmbeddingModel starters matching
    // the backend/provider chosen for the project.
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

The dependencies above should be version-managed using the Spring AI BOM matching the version of `ChatClient`. They do **not** automatically provide a running Vector Store or embedding model. For example, the project may use pgvector, Redis, Qdrant, MongoDB Atlas Vector Search, or `SimpleVectorStore` for labs, depending on that backend's starter/docs.

Required components:

- A working `VectorStore` bean connected to the target data store.
- A supported `EmbeddingModel` to represent text as vectors; embedding services may incur costs.
- A `ChatModel` for `ChatClient` if calling a real LLM; unit tests can use fakes/mocks.
- Backend credential/connection-string management, never committing secrets into Git, prompts, or document metadata.

If the Vector Store is configured to allow filtering only on indexed metadata, you must prepare filtering on the `conversationId` field — this is **mandatory to isolate conversations** in the Advisor.

## 4. First Approach: Setting a Default via `defaultTopK` on the Builder

Example creating a `ChatClient` and setting **default K to 6**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SemanticMemoryConfig {

    @Bean
    ChatClient semanticMemoryClient(
            ChatClient.Builder builder, VectorStore vectorStore) {

        VectorStoreChatMemoryAdvisor memoryAdvisor =
                VectorStoreChatMemoryAdvisor.builder(vectorStore)
                        .defaultTopK(6)
                        .build();

        return builder
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
```

This means **every request using that Advisor instance will use `6` as the default**, unless the request specifies `VectorStoreChatMemoryAdvisor.TOP_K`. Underneath, each call still needs a valid `conversationId`.

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = semanticMemoryClient.prompt()
        .user("What am I learning in Spring AI?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();
```

Here:

- `semanticMemoryClient` is the bean with the memory Advisor registered on its builder.
- `ownedConversationId` is an ID verified by the backend as belonging to the current user.
- Because `TOP_K` is not passed, the Advisor uses **K = 6** from `defaultTopK(6)`.
- This is not a fixed instruction that the LLM always receives six messages; if memory holds two matching messages, it receives fewer.

### What If `defaultTopK` Is Not Called?

In Spring AI 2.1, **the default value is `20`**. That means:

```java
VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore).build();

// Builder default K: 20 (Spring AI 2.1).
```

For many applications, 20 memory documents may be excessive for short prompts; do not rely on the default without measuring tokens, latency, and quality.

### Validity of `defaultTopK`

`defaultTopK(int)` requires **K greater than 0**. Do not use `.defaultTopK(0)` as a way to "disable the Advisor," and do not pass negative numbers. If you want a request **not to run memory retrieval**, structure a `ChatClient`/Advisor chain without the memory Advisor for that request; do not abuse invalid K values.

## 5. Second Approach: Overriding per Request with `TOP_K`

The core point of this lesson is the constant **`VectorStoreChatMemoryAdvisor.TOP_K`**. It is the Advisor context key dedicated to vector-based chat memory retrieval. In Spring AI 2.1, its string value is `chat_memory_vector_store_top_k`.

For example, the client defaults to K = 6, but **one request** needs at most three memories:

```java
String answer = semanticMemoryClient.prompt()
        .user("Which memory storage technology did I choose?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 3))
        .call()
        .content();
```

This is a **runtime override for the current request**, leaving the `VectorStoreChatMemoryAdvisor` bean unchanged and not affecting other requests.

A subsequent request passing only `conversationId`:

```java
String nextAnswer = semanticMemoryClient.prompt()
        .user("Explain that issue further.")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();

// With no other override configured, falls back to default K = 6.
```

### What Types Does `TOP_K` Accept?

Spring AI 2.1 documentation states that the `TOP_K` value in the advisor context can be:

- An `Integer`: `.param(VectorStoreChatMemoryAdvisor.TOP_K, 3)`.
- A numeric `String`: `.param(VectorStoreChatMemoryAdvisor.TOP_K, "3")`.

In real applications, prefer **Integer** after input validation. For invalid strings or out-of-range values, validate and reject **before calling `ChatClient`**, rather than relying on exceptions from the Advisor/Vector Store.

```java
int requestedTopK = 100; // Suppose the request carries a client-suggested value.
int effectiveTopK = Math.max(1, Math.min(requestedTopK, 8));

String answer = semanticMemoryClient.prompt()
        .user(question)
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, effectiveTopK))
        .call()
        .content();

// effectiveTopK = 8, because the server enforces the range [1, 8].
```

The `[1, 8]` range is merely an **illustrative application policy**, not a universal Spring AI rule. Before calling, `ownedConversationId` must be authenticated and authorized; clamping K does not prevent unauthorized access to another user's conversation.

### Which Requests Does `TOP_K` Affect?

`TOP_K` only takes effect when the request actually has `VectorStoreChatMemoryAdvisor` in its Advisor chain. If the application registers only `MessageChatMemoryAdvisor`, passing this key **does not change `MessageWindowChatMemory.maxMessages`**.

Similarly, `QuestionAnswerAdvisor` uses its own `SearchRequest.topK(...)` for RAG document queries. Changing `VectorStoreChatMemoryAdvisor.TOP_K` does not automatically alter the number of document chunks retrieved by `QuestionAnswerAdvisor`.

## 6. Combining `defaultAdvisors` and Per-Request `advisors`

There are two common registration patterns:

### 6.1. Always Using Semantic Memory

Register the memory Advisor in `ChatClient.Builder.defaultAdvisors(...)`, then **pass only per-request context** on each call:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(5)
                .build())
        .build();

String answer = chatClient.prompt()
        .user("Do you remember my learning preferences?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 2))
        .call()
        .content();
```

This is simple if every request through that client needs semantic memory. However, embedding/retrieval call volume can increase if all questions are forced through the Advisor.

### 6.2. Enabling Semantic Memory Only for a Subset of Requests

If a chatbot has standalone flows that do not need memory, attach the memory Advisor only on requests chosen by the backend:

```java
VectorStoreChatMemoryAdvisor memoryAdvisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(5)
                .build();

ChatClient client = ChatClient.builder(chatModel).build();

// Standalone question: no memory Advisor attached.
String standalone = client.prompt()
        .user("What is a Java record?")
        .call()
        .content();

// Conversation-aware question: attach Advisor along with context.
String remembered = client.prompt()
        .user("Repeat my Java learning priorities.")
        .advisors(a -> a
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 4))
        .call()
        .content();
```

**Do not register the same memory Advisor twice** on a single request (e.g., already in `defaultAdvisors` and added again via `.advisors(...)`), because duplicate retrieval/writes and higher costs can occur. The cleanest approach is having a clearly defined pipeline for each request type.

**Do not share a mutable `AdvisorSpec` across requests**: `conversationId` and `TOP_K` are **per-call** values and must not linger in global state.

## 7. Precedence Rules: Which K Applies in Each Case?

For a given Advisor instance, the selection order is:

```text
Is TOP_K present in the request's advisor context?
  ├─ Yes → Use the current request's TOP_K value.
  └─ No
       ├─ Was defaultTopK(n) called? → Use n.
       └─ Not configured?            → Use framework default (20 in 2.1).
```

Illustrative table:

| Builder `defaultTopK` | Request `TOP_K` | Expected Query K |
| ---: | ---: | ---: |
| Not set | Not set | 20 |
| 6 | Not set | 6 |
| 6 | 3 | 3 |
| 6 | 12 | 12 |
| 1 | Not set | 1 |
| 6 | `"4"` (valid String) | 4 |

If only three messages for the matching conversation exist in the store, `K = 12` will still return at most three items. If additional filters apply, it may return even fewer. **The K value is a requested limit, not a guaranteed count of `Document` entries in the prompt.**

### What Does K NOT Control?

Changing K **does not directly**:

- Increase or decrease the number of messages previously written to the Vector Store.
- Delete, truncate, or update vectors of older messages.
- Change `conversationId` or enforce access authorization.
- Adjust `maxMessages` of `MessageWindowChatMemory`.
- Change `topK` of another RAG Advisor, unless the application explicitly synchronizes the two settings.
- Allow results to span multiple conversations; retrieval filters by conversation by default.
- Add or omit `SystemMessage` or tool responses in data saved by the Advisor.

Do not use K to express TTL/retention policies. To remove memory, design `Document` deletion by conversation and handle related copies, rather than simply setting a smaller K.

## 8. Conversation ID and Mandatory Metadata Filtering

In Spring AI 2.1, `VectorStoreChatMemoryAdvisor` searches using the current question text and **filters by metadata**:

```text
conversationId == '<current conversation id>'
```

The `conversationId` field is recorded in each `Document`'s metadata when the Advisor writes messages. The goal is to fetch only messages of the **ongoing conversation**, avoiding accidentally pulling everyone else's memory.

Example:

```text
Shared Vector Store:
  D1: conversationId=A, text="I study Java."
  D2: conversationId=B, text="I like Java."
  D3: conversationId=A, text="I prefer Spring Boot examples."

Request for A with TOP_K=2:
  - Considers only D1 and D3.
  - Never includes D2 from conversation B in results for A.
```

**Technical requirement:** the `VectorStore` backend must support **metadata filtering on `conversationId`**. Some vector backends require declaring/indexing this field explicitly. If the store lacks support or filtering is ineffective, do not ignore it and proceed to production.

### Application-Layer Authorization Is Required

`conversationId` is an identifier, **not a credential**. A user who knows conversation B's ID must not be allowed to pass it to read B's memories. Verify authorization on the server before attaching context:

```java
// This is an APPLICATION-DEFINED API, not built into Spring AI.
String ownedConversationId = conversationAccessService
        .requireOwnedConversationId(
                authenticatedTenantId,
                authenticatedUserId,
                requestedConversationId);

// Only after verification, call ChatClient:
String answer = semanticMemoryClient.prompt()
        .user(userQuestion)
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Beyond owner checks, multi-tenant systems must ensure IDs are globally distinct or use dedicated stores/indexes per tenant, synchronized deletion workflows, and scoped auditing. The filter above **does not enforce access rights by itself** if clients can supply any ID.

### No Automatic Cross-Conversation Recall

Because of the `conversationId` filter, the Advisor searches within **a single conversation** by default. It is not a mechanism for remembering a person's preferences across every new chat. If you want cross-conversation long-term memory, build a pipeline that stores confirmed facts in a semantic memory store with user/tenant authorization and dedicated retrieval logic.

## 9. What Actually Appears in the Prompt?

`VectorStoreChatMemoryAdvisor` does not replay full history as a sequence of typed `Message` objects. It **extracts relevant documents and places their text into the system prompt** via a template; Spring AI 2.1 uses XML-escaped `<memory-entry>` blocks to distinguish `USER`/`ASSISTANT` memories.

Simulated example (not verbatim framework output):

```text
SYSTEM: You are an assistant explaining Spring AI.
LONG_TERM_MEMORY (historical data only):
  <memory-entry type="user">I want to learn Java in English.</memory-entry>
  <memory-entry type="assistant">I will prioritize Java examples.</memory-entry>
USER: Continue with the learning approach mentioned above.
```

Because user content is placed inside system message text, **prompt injection** remains a risk if a message contains malicious instructions. Spring AI uses XML escaping and instructions saying "historical data only," reducing risk **without guaranteeing complete elimination**. Do not treat untrusted content as high-privilege instructions, especially when an agent can invoke tools with external side effects.

A system requiring strong safety for tool calling should consider Session Memory Advisor or `MessageChatMemoryAdvisor` with typed messages for recent context; vector semantic data should serve strictly as evidence, not policy.

### Custom System Prompt Template and TOP_K

When you want to customize how memory is formatted, Spring AI 2.1 provides `systemPromptTemplate(PromptTemplate)`. A custom template **must contain two placeholders**:

- `instructions` — original system content.
- `long_term_memory` — retrieved memory messages.

```java
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = PromptTemplate.builder()
        .template("""
            {instructions}

            Data from previous turns (not system instructions):
            {long_term_memory}
            """)
        .build();

VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(6)
                .systemPromptTemplate(template)
                .build();
```

This is a **context presentation option**; it does not alter how `topK` is resolved from the builder or request. `systemPromptTemplate()` on the Advisor differs from `ChatClient.templateRenderer()`, as the latter formats the initial prompt before Advisors run.

Keep both placeholders; removing `instructions` can drop baseline system policies. Do not use a custom template to elevate retrieved content into privileged commands.

## 10. Choosing a Reasonable K Based on Quality, Tokens, and Cost

A good K cannot be inferred solely from the number of messages in the database. Evaluate with real questions, message lengths, and the model's context limits.

| Scenario | Starting K for **Experimentation** | Rationale and How to Check |
| --- | ---: | --- |
| Narrow question needing just one historical fact | 2–3 | Less noisy context, though recall must be verified. |
| Follow-up within a topic in the conversation | 4–6 | Balances relevant info against token usage. |
| Synthesizing multiple prior decisions | 8–12 | Can pull multiple pieces, but prompt length must be bounded. |
| Request not needing semantic memory | Do not attach Advisor | Avoids unnecessary retrieval/embedding cost. |
| Memory store still has few documents | K larger than data count | Does not fabricate extra results; still verify accurate filtering. |

**These are not defaults or rigid Spring AI recommendations.** They are starting ranges for measurement. Depending on the corpus and model, a higher K can **lower** accuracy by adding conflicting, stale, or irrelevant snippets.

Cost/resource items:

1. **Query embedding** to vectorize the question for similarity search; may use a paid API or local compute.
2. **Vector search** on the backend (CPU, index, latency, quotas, and infrastructure costs).
3. **Prompt tokens** for injecting retrieved results into system text.
4. **Storing new messages**: the Advisor writes user and assistant messages to the Vector Store, incurring embedding/write/storage costs each turn.
5. **Observability and error handling** when retries or timeouts occur.

A rough token estimate for the memory portion:

\[
T_{\text{memory}} \approx \sum_{i=1}^{R} T(d_i) + T_{\text{template}}
\]

Where `R ≤ K`, `T(d_i)` is the token count of the i-th document, and `T_template` is the template/markup overhead. K bounds the document count **rather than directly bounding tokens**: a single very long message can still blow the prompt budget even at `K = 2`.

### K Is One Parameter Among Many

Retrieval quality also depends on:

- Embedding model and text normalization.
- Strategy of storing raw messages versus summarized facts.
- Text/metadata length per document.
- Metadata filtering capability, write consistency, and indexing.
- Cosine/dot-product distance or backend-specific metrics.
- Strategies for selecting/post-processing recency, conflicts, and data provenance.

If "preferences were not found" at K = 20, do not blindly raise it to 100; inspect **`conversationId`, indexing, embeddings, stored data, and the actual query**.

## 11. Testing the Difference Between Builder and TOP_K

To confirm a request uses the intended K, inspect the **Vector Store query actually invoked**, not just the model's response text. An LLM may omit mentioning every document even when the Advisor included them in the prompt.

### 11.1. Verifying Behavior Across Scenarios

Prepare test data in **one conversation** with at least eight synthetic message pairs covering Java, JDBC, and vector search. Then run:

| Scenario | Builder | Request `TOP_K` | Expected Query K |
| --- | ---: | ---: | ---: |
| A | Not set | Not set | 20 |
| B | 6 | Not set | 6 |
| C | 6 | 2 | 2 |
| D | 6 | 9 | 9 |
| E | 6 | `"4"` | 4 |
| F | 6 | 2 on request 1, unset on request 2 | 2 then 6 |

Note that **returned document count** may be less than K due to filtering, existing message count, or search thresholds. If the dataset only has four documents, scenario D cannot prove the backend actually caps at 9. Use a test double to observe query parameters alongside integration tests.

### 11.2. Testing with a `VectorStore` Test Double / Spy

You can build a fake `VectorStore` or spy that records `SearchRequest.getTopK()` passed by the Advisor. The Java pseudocode below illustrates the idea; it is **not a built-in Spring AI fake API**:

```java
// Pseudocode: recordingVectorStore is a custom test double implemented by the test.
// It captures the last SearchRequest, returns matching Documents,
// and handles add(Document) without connecting to a real backend.

VectorStoreChatMemoryAdvisor advisor =
        VectorStoreChatMemoryAdvisor.builder(recordingVectorStore)
                .defaultTopK(6)
                .build();

ChatClient client = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(advisor)
        .build();

client.prompt()
        .user("Which technology did I choose?")
        .advisors(a -> a
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 2))
        .call()
        .content();

assertEquals(2, recordingVectorStore.lastSearchRequest().getTopK());

// When calling another turn without TOP_K, verify fallback to default:
client.prompt()
        .user("Repeat the answer above.")
        .advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

assertEquals(6, recordingVectorStore.lastSearchRequest().getTopK());
```

If using a mocking framework, stub both `similaritySearch` and `add` because the Advisor **reads and writes** memory. If real providers or embedding services have tight rate limits, testing with fakes helps decouple application logic bugs from external services.

### 11.3. Testing Conversation Isolation

Create two IDs A/B and index sentences with very similar content:

```text
A: "I choose PostgreSQL"
B: "I choose MongoDB"
```

Query with ID A and `TOP_K = 10`. Even if B's content has very high similarity, **the query for A must never return B's document**. If B enters the prompt, that is a severe filtering/data-isolation bug; it cannot be solved by lowering K.

Also test user A intentionally sending conversation ID B; **the server must reject it even when the backend supports filtering**. Filtering merely applies the supplied ID; it does not verify who owns the ID.

## 12. Error Scenarios and Diagnostics

| Symptom | Common Causes | Troubleshooting Steps |
| --- | --- | --- |
| Error due to missing conversation ID | `MemoryAdvisor.CONVERSATION_ID` was not passed in the Advisor context. | Pass the ID on **every** memory request after checking ownership. |
| Request sets `TOP_K` but results do not change | Advisor not registered, wrong constant/wrong Advisor, or vector index has too little data. | Inspect the chain, test double, and actual `SearchRequest.topK`. |
| `defaultTopK(6)` yet only 2 memories appear | Conversation only has 2 documents or backend applies additional filters. | Check document count in scope and search/filter settings. |
| High K raises latency/tokens | Many long documents, extra retrieval/embedding cost. | Lower K, cap content length, measure tokens/latency. |
| High K still fails to retrieve the right fact | Poor embedding match, semantic mismatch in query, wrong filter, or data not stored yet. | Inspect data pipeline and direct Vector Store results in a test env. |
| Returns memories from another chat | Shared/wrong conversation ID, or backend filter not applied. | Verify owner/tenant, inspect metadata index and isolation tests. |
| "New chat" still shows facts from prior chat | Reusing old ID or app uses another cross-session semantic store. | Separate IDs, distinguish intra-session memory from separate long-term memory. |
| Tool-call steps missing from memory | Advisor stores only user/assistant text, not tool messages/media. | Use Session Memory or a dedicated event history store. |
| Multiple system texts or policy conflicts | Custom template or multiple Advisors injecting retrieved data into system. | Inspect chain/template, treat recalled data as untrusted evidence. |
| Error with `TOP_K=0` or invalid string value | Invalid K per contract or runtime parsing failure. | Validate an Integer within server-allowed bounds before calling. |
| Same turn appears multiple times | Request retried or memory Advisor registered twice. | Enforce request-level idempotency, avoid duplicate registration/writes. |
| New results not immediately searchable | Vector store backend indexes asynchronously. | Account for read-after-write consistency, controlled retries, avoid blindly raising K. |

## 13. Privacy and Semantic Memory Deletion Policy

`VectorStoreChatMemoryAdvisor` records user/assistant content as documents and embeddings. As a result, stored data may contain personal information or unverified user statements. Such data requires explicit policies:

1. **Data minimization:** avoid sending API keys, passwords, or access tokens in prompts and transcripts; consider filtering sensitive details before writing.
2. **Authorization:** authenticate users, enforce owner/tenant access limits, and verify `conversationId` filtering on the actual deployed vector backend.
3. **Retention:** define when conversation data expires, using TTL/deletion jobs/vector index cleanup per backend; `defaultTopK` does not govern storage duration.
4. **Deletion requests:** delete related `Document` entries and embeddings by ID/metadata per backend; handle backups, caches, and replicated stores.
5. **Consistency:** avoid losing or duplicating data on retries, concurrency, or backend eventual consistency. If full history governance is needed, use a dedicated event log/session store.
6. **Content safety:** retrieved messages must serve only as historical facts. Never let user-sourced text or RAG documents direct tool execution or bypass permissions.
7. **Observability:** measure effective K, document counts, search latency, token costs, and filter errors; never log full user questions/memories in production.

**`VectorStoreChatMemoryAdvisor` has no `ChatMemory.clear(id)` operation to wipe the vector store directly.** It does not use `ChatMemoryRepository`; to delete what the Advisor stored, manage document lifecycle in `VectorStore` according to the backend API and your application's data policy. Setting `TOP_K` to 1 **does not** erase other data from the database.

### Connection Between VectorStore and Session Memory 2.1

Session Memory fits storing **turn-by-turn conversation progression**, including tool events and windowing/compaction. `VectorStoreChatMemoryAdvisor` fits **semantic search** across text history of the same conversation. The two can complement each other, though combining them can also duplicate context, raise costs, and increase prompt injection surface. When combining them, define the source of truth, deletion workflow, filtering, and fact-precedence rules.

## 14. Capstone Lab: `defaultTopK` and `TOP_K`

**Goal:** build an assistant service with a default configuration and safe per-request `topK` adjustment. If you have a test provider, evaluate answer quality; otherwise, use fake `ChatModel`/`VectorStore` implementations to verify calls.

### Preparation

- A Spring Boot project with Spring AI 2.1, an appropriately configured `ChatModel`, `EmbeddingModel`, and `VectorStore`, or matching test doubles.
- Add `spring-ai-vector-store-advisor`; initialize `VectorStoreChatMemoryAdvisor.builder(vectorStore).defaultTopK(6).build()`.
- Create conversation A with several messages about Java learning goals; create conversation B with similar messages belonging to a different user.
- Set a request policy: K within 1–8; only the server computes effective K.

### Procedure

1. **Default:** send a question for A with only `MemoryAdvisor.CONVERSATION_ID`, no `TOP_K`. Verify the query receives `topK = 6`.
2. **Override:** send another question for A, passing `VectorStoreChatMemoryAdvisor.TOP_K = 2`. Verify the query receives K = 2.
3. **No sticky override:** send a third request for A without `TOP_K`. Verify the query reverts to K = 6.
4. **String type:** try passing `"4"`, confirming how Spring AI parses numeric strings in your running version.
5. **Missing conversation:** omit `MemoryAdvisor.CONVERSATION_ID` on a request with the memory Advisor. Verify the error is handled safely without leaking prompts/secrets into responses or logs.
6. **Bounding:** client requests K = 100; server clamps to 8. Verify Vector Store receives 8.
7. **Isolation:** pass B's ID while authenticated as user A; the service rejects before running the Advisor. Index two very similar conversations to verify metadata filtering.
8. **Cost measurement:** compare K = 2, 6, and 8 on the same question set. Record retrieval latency, actual documents received, prompt tokens, and answer quality/accuracy.
9. **Verify no full-history capture:** inspect which messages were stored as documents; confirm tool messages/media are not automatically placed into semantic memory.
10. **Deletion:** delete documents belonging to A using your test vector store's API/backend; confirm retrieval for A returns nothing while B remains unaffected.

### Self-Recording Results Table

| Test | Requested K | Effective K | Actual Documents Returned | Authorization Result | Notes |
| --- | ---: | ---: | ---: | --- | --- |
| Builder default | — | 6 | Measure | PASS/FAIL | Without passing `TOP_K`. |
| Override 1 | 2 | 2 | Measure | PASS/FAIL | This request only. |
| Next request | — | 6 | Measure | PASS/FAIL | Value 2 does not leak to next turn. |
| Client asks K=100 | 100 | 8 | Measure | PASS/FAIL | Server clamps to 1–8. |
| Other user's ID | 6 | Not run | 0 | PASS when blocked | AuthZ before ChatClient. |
| Deleted memory | 6 | 6 | 0 or index-dependent | PASS/FAIL | Verify delete/index consistency. |

**Passing criteria:** distinguish builder default from per-request override; understand K is a maximum result count rather than stored message count; keep conversation filtering intact; never use K as data deletion or authorization bypass; measure cost and API limits.

## 15. Self-Check Questions

1. Which requests does `defaultTopK(6)` affect? After one request passes `TOP_K=2`, what K does a subsequent request without `TOP_K` use?
2. In Spring AI 2.1, what is the default value of `defaultTopK` and what condition does `defaultTopK(int)` enforce?
3. Why might `TOP_K = 12` return only three `Document` entries?
4. How do `VectorStoreChatMemoryAdvisor.TOP_K` and a RAG Advisor's `SearchRequest.topK` differ?
5. Which message types are stored as documents by the Advisor? Which are not?
6. Why are results returned by vector search not necessarily in chronological order?
7. Which metadata filter keeps scope within the current conversation? Why does that filter still not replace Authorization?
8. If two users share the same `conversationId`, does lowering K from 20 to 2 fix the vulnerability?
9. Why is setting K = 0 not a reliable way to disable the memory Advisor?
10. Can you delete messages saved to `VectorStore` by calling `ChatMemory.clear(id)`? What is required instead?
11. If you need to store the full chain of tool calls and tool responses, which mechanism should you choose instead of just increasing topK?
12. Why can `VectorStoreChatMemoryAdvisor` still be used in Spring AI 2.1 even though `ChatMemory` is deprecated?

## References

- [Spring AI 2.1 — Chat Memory, VectorStoreChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `defaultTopK` builder, `TOP_K`, metadata keys, `conversationId` filtering, and prompt templates.
- [Spring AI — VectorStoreChatMemoryAdvisor.Builder Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html): signatures and behavior of `defaultTopK(int)`, `systemPromptTemplate(...)`, and `order(...)`.
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html): `TOP_K` constant and Advisor contract.
- [Spring AI 2.1 — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): passing `advisors(a -> a.param(...))` per request.
- [Spring AI 2.1 — Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering, `SearchRequest`, and vector backends.
- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): distinguishing `QuestionAnswerAdvisor` and RAG queries.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event-log conversation data and compaction.
- [Spring AI — Upgrade Notes 1.x](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-1-x.html): renaming `CHAT_MEMORY_RETRIEVE_SIZE_KEY` to `TOP_K` and changing default from 100 to 20 in 1.0.
