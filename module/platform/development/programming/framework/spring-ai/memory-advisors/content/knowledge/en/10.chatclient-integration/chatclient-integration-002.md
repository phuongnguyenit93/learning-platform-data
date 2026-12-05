# Registering Per-Request Advisors with advisors

In the **ChatClient Integration** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, an application often handles multiple kinds of requests sharing the same model: standalone Q&A, continuing a previous conversation, looking up information in documents with RAG, or performing tasks that need extra observability. These requests may require different `Advisor` instances. Spring AI supports registering Advisors **right at the call site** with `ChatClient.prompt().advisors(...)`, alongside global configuration via `ChatClient.Builder.defaultAdvisors(...)`.

This lesson focuses on **how to attach Advisors and parameters per request**, using `MessageChatMemoryAdvisor` with `ChatMemory`/`ChatMemoryRepository`, adding `VectorStore` retrieval when appropriate, and controlling execution order, privacy, cost, and consistency. The Java examples follow the ChatClient/Advisor API of Spring AI 1.x–2.1; the final section presents the **Session Memory** approach for Spring AI 2.1 and later.

## 1. One Request May Need a Different Advisor Chain from Another

`ChatClient` provides a fluent interface for constructing prompts and invoking models. An `Advisor` is a pre-/post-call processing component, typically used to add context, retrieve documents, manage memory, observe calls, or validate output.

Examples in a Spring AI learning assistant:

- **Standalone knowledge question:** “What is `ChatClient`?” may only need the model and shared configuration.
- **Follow-up question:** “Continue explaining the example above” needs an Advisor that retrieves **the right conversation history** by `conversationId`.
- **Internal documentation question:** “What is the project's timeout policy?” may need a RAG Advisor to find relevant passages in a `VectorStore`.
- **Debugging request:** a request in a local environment may need diagnostic details with **sensitive data scrubbed**; normal production requests should not automatically log entire prompts.

These choices depend on **request type and server-verified permissions**, not on a client sending an arbitrary flag to turn on internal features.

```mermaid
flowchart LR
    U["Request from user"] --> A["Authenticate + authorize"]
    A --> C{"What does the request need?"}
    C --> M["Memory Advisor + conversationId"]
    C --> R["RAG Advisor + document filter"]
    C --> O["Safe observability Advisor"]
    M --> P["ChatClient.prompt().advisors(...)"]
    R --> P
    O --> P
    P --> L["LLM"]
    L --> Z["Return result"]
```

This mechanism lets you share a single `ChatClient` while still applying only the additional behaviors needed by the current call.

## 2. Per-Call Advisor Registration API

Spring AI provides a set of `.advisors(...)` overloads directly on the request spec:

```java
// Conceptual API signatures of ChatClientRequestSpec.
ChatClientRequestSpec advisors(Advisor... advisors);
ChatClientRequestSpec advisors(List<Advisor> advisors);
ChatClientRequestSpec advisors(Consumer<AdvisorSpec> customizer);
```

Inside the lambda, `AdvisorSpec` offers these operations:

| Method | Meaning | When to Use |
| --- | --- | --- |
| `advisors(Advisor... advisors)` | Registers one or more Advisors for the current request. | Advisor instances are already available. |
| `advisors(List<Advisor> advisors)` | Registers Advisors from a list. | Selecting an Advisor set via server logic. |
| `param(String key, Object value)` | Sets a parameter in the request's *advisor context*. | `conversationId`, RAG filters, runtime options. |
| `params(Map<String, Object> params)` | Sets multiple parameters at once. | Passing a group of values for Advisors. |

Concise way to register **a single Advisor**:

```java
// Assumes chatClient and an advisor are properly configured.
String answer = chatClient.prompt()
        .user("Explain the Advisor mechanism in Spring AI.")
        .advisors(advisor)
        .call()
        .content();
```

Registering **multiple Advisors**:

```java
String answer = chatClient.prompt()
        .user("Answer based on the documents allowed to be viewed.")
        .advisors(memoryAdvisor, ragAdvisor)
        .call()
        .content();
```

The snippet above only illustrates registration. If `memoryAdvisor` is a conversation-management Advisor, you **must** pass `conversationId` as shown in the next example; otherwise the request will fail at runtime in current Spring AI versions.

Registering an Advisor **along with runtime parameters** using a lambda is the most useful form when managing memory:

```java
String answer = chatClient.prompt()
        .user("Continue the Java example from the previous turn.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In Spring AI 2.1, `MemoryAdvisor.CONVERSATION_ID` is the recommended constant. For code based on the 1.x/2.0 Chat Memory API, `ChatMemory.CONVERSATION_ID` is the familiar constant; in 2.1 both constants hold the same context key value. They are **not text added to the prompt**; they are control metadata used by the Advisor to locate the right conversation.

### Distinguishing the Three Overloads

Do not confuse `.advisors(memoryAdvisor)` with `.advisors(spec -> spec.param(...))`:

- Passing **an Advisor instance** adds a new behavior to the request's chain.
- Passing **a lambda that only calls `param`** supplies context for an Advisor registered elsewhere, typically via `defaultAdvisors`.
- A lambda can **both register Advisors and set parameters**, which is especially suitable when each request needs a different pipeline.

If you call `.advisors(spec -> spec.param(...))` on a `ChatClient` that has no Advisor reading that parameter, setting the context may produce no useful effect. Conversely, having a memory Advisor without setting a conversation ID will throw an error.

## 3. Comparing defaultAdvisors with Per-Request advisors

A `ChatClient` can be created with:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(commonAdvisor)
        .build();
```

Here `commonAdvisor` is configured as the client's default Advisor. With `.advisors(...)` on a request, the application adjusts the Advisor list/params for that specific request.

| Perspective | `defaultAdvisors(...)` on builder | `advisors(...)` on prompt |
| --- | --- | --- |
| Scope | Configured when creating `ChatClient`, used as default. | Configured when creating **each request**. |
| Suitable use cases | Common observability, default processing, rules applied to every request. | Conditionally enabling memory/RAG/logging; attaching per-call context. |
| `conversationId` | Should not hardcode a shared ID on the builder. | Pass the verified ID for each request. |
| Cost | An Advisor that retrieves data on every request can waste resources. | Retrieves only when the call actually needs it. |
| Governance | Easy to standardize shared behavior. | Easy to customize per workflow and request permissions. |

Example with a **default Advisor**, while `conversationId` varies per request:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String conversationId = "user-42:conversation-7"; // example server-controlled ID

String reply = client.prompt()
        .user("I am learning about ChatMemoryRepository.")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

This pattern fits when **every** call on the client needs memory. When only some business flows need memory, you can build the client without registering default memory and attach the memory Advisor only to those requests.

**Note on configuration merging:** do not assume that `.advisors(...)` always means “clear all default advisors”. The overloads and merging semantics can differ from replacing a single builder value. If you want a flow with completely no memory, explicitly design a client without default memory or configure a dedicated client, and verify the actual chain. Never omit `conversationId` intentionally as a hack to “disable memory”.

## 4. Attaching MessageChatMemoryAdvisor Per Request

### 4.1. Preparing ChatMemory and the Advisor Once

`MessageWindowChatMemory` limits the number of active conversation messages. `ChatMemoryRepository` determines whether data is stored in RAM, JDBC, or another configured backend.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

// chatModel is a ChatModel bean configured by the application.
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(12)
        .build();

Advisor memoryAdvisor = MessageChatMemoryAdvisor.builder(memory).build();
ChatClient client = ChatClient.builder(chatModel).build();
```

This example uses an in-memory repository to focus on the per-request Advisor. When moving to production, swap the repository according to persistence and concurrency requirements. `maxMessages(12)` means **12 message objects**, not 12 turns or a 12-token limit. Storing in a database **does not** automatically mean storing the entire full history, because `MessageWindowChatMemory` may still evict old messages.

Because `memoryAdvisor` is reusable configuration, it can be initialized once and registered on requests that need memory. **Do not create a new memory instance for each HTTP request** if your goal is to continue the same conversation.

### 4.2. First Turn and Follow-Up Turn with the Same ID

```java
String conversationId = "user-42:conversation-7";

String first = client.prompt()
        .user("I want to learn Spring AI's ChatClient.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();

String next = client.prompt()
        .user("Give an example using an Advisor for the topic just mentioned.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Both calls use the same `conversationId` and the same memory repository, so the follow-up turn can retrieve the content of the earlier turn. Using a different ID starts a different conversation. If there is **no memory Advisor** on the request, the model will normally not receive prior turns solely from the ID; an ID only helps when a registered component reads it.

### 4.3. Conversation ID Must Be Verified on the Server

A serious mistake is accepting an arbitrary `conversationId` from an HTTP query/body and passing it straight into the memory Advisor. If two users use the same ID, data can be mixed or read across users. The server must authenticate identity, verify conversation ownership, and then provide an internal ID:

```java
// Illustrative service implemented by the application; not a built-in Spring AI API.
String ownedConversationId = conversationAccessService
        .requireOwnedConversationId(authenticatedUserId, requestedConversationId);

String answer = client.prompt()
        .user(userText)
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .call()
        .content();
```

`conversationAccessService` represents business authorization rules. Do not infer ownership from an ID that looks hard to guess; do not delegate data/memory access decisions to instructions sent to the LLM.

**Note:** in recent Spring AI releases, memory advisors require `MemoryAdvisor.CONVERSATION_ID`/`ChatMemory.CONVERSATION_ID` to be present and non-`null`. `ChatMemory.DEFAULT_CONVERSATION_ID` and the legacy `.conversationId(...)` setter on the memory advisor builder have been removed; supply the ID on each request.

## 5. Enabling Advisors Conditionally by Business Logic

Suppose an assistant has two flows: standalone requests that **do not need memory** and conversations that need memory. You can use a `ChatClient` with no default memory attached:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

// ChatModel and ChatMemory are injected from application configuration.
public final class LearningAssistant {

    private final ChatClient client;
    private final Advisor memoryAdvisor;

    public LearningAssistant(ChatClient.Builder builder, ChatMemory chatMemory) {
        this.client = builder.build(); // do not attach default memory here
        this.memoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory).build();
    }

    public String askStandalone(String question) {
        return client.prompt()
                .user(question)
                .call()
                .content();
    }

    public String askInConversation(
            String question, String authorizedConversationId) {

        // Caller must verify the ID belongs to the current user before calling this method.
        return client.prompt()
                .user(question)
                .advisors(spec -> spec
                        .advisors(memoryAdvisor)
                        .param(MemoryAdvisor.CONVERSATION_ID,
                                authorizedConversationId))
                .call()
                .content();
    }
}
```

Each call creates **its own request spec**; never store a request spec populated with user A's data in a shared field and reuse it for user B. `ChatClient` can be shared across requests; parameters such as conversation ID, document filters, and business flags are attached to **the current call**.

If the project's `ChatClient.Builder` already has a customizer attaching a global default Advisor, inspect what is installed on the builder before assuming `askStandalone` is completely free of that Advisor. In complex applications, building two `ChatClient` instances with explicit policies is often easier to reason about.

## 6. Attaching a RAG Advisor Per Request from VectorStore

`QuestionAnswerAdvisor` implements a basic RAG flow: taking the current question, searching for relevant chunks in `VectorStore`, and appending the selected chunks to the prompt. When a question does not need documentation, attaching RAG on every request can increase retrieval latency and token cost.

### 6.1. Attaching RAG Only for Documentation Questions

```java
// Assumes vectorStore contains ingested documents with access control applied.
Advisor ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder().topK(4).build())
        .build();

// General request: do not register RAG.
String general = client.prompt()
        .user("In Java, what is an interface used for?")
        .call()
        .content();

// Lookup request: register the RAG Advisor for this specific call.
String fromDocs = client.prompt()
        .user("What does the Spring AI documentation say about the advisor chain?")
        .advisors(ragAdvisor)
        .call()
        .content();
```

Here `Advisor` and `SearchRequest` are Spring AI API types corresponding to the RAG dependency. In Spring AI 2.1, use `spring-ai-vector-store-advisor` for `QuestionAnswerAdvisor`; `VectorStore` and the embedding provider typically also require the vector backend starter. Creating the Advisor **does not** automatically ingest data into the vector store.

### 6.2. Passing a Per-Request RAG Filter

When using a single `QuestionAnswerAdvisor` across multiple document types, you can pass `QuestionAnswerAdvisor.FILTER_EXPRESSION` in the **request's** `advisor context`. The following example assumes the index contains only public documents with a `visibility` metadata field:

```java
String answer = client.prompt()
        .user("Find the public description of ChatMemoryRepository.")
        .advisors(spec -> spec
                .advisors(ragAdvisor)
                .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
                        "visibility == 'public'"))
        .call()
        .content();
```

`FILTER_EXPRESSION` is an expression for the vector store's metadata filtering mechanism, not an instruction to the LLM. For tenant-private documents, the server must construct the filter from **the authenticated tenant/user**, verify the backend's filtering capabilities, and ensure mandatory conditions cannot be removed by a client-supplied request parameter.

**Important warning:** if a runtime filter parameter can **replace the Advisor's default filter**, do not rely on a default filter to enforce access control while allowing arbitrary requests to override it. Enforce access-control filters at the retrieval layer / tenant-aware repository, or query an index/partition containing only documents the request is authorized to read.

### 6.3. Combining Conversation Memory and RAG on the Same Request

```java
String answer = client.prompt()
        .user("According to the docs, how should the example just discussed be designed?")
        .advisors(spec -> spec
                .advisors(memoryAdvisor, ragAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId)
                .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
                        "visibility == 'public'"))
        .call()
        .content();
```

In this example, memory provides history to understand “the example just discussed”, while RAG provides documentary evidence. **These two context sources do not replace each other**: conversation history is dialogue data with the user; RAG documents are reference knowledge with their own provenance and permissions.

You should verify the Advisor execution order in your active dependency version. Do not assume that writing `memoryAdvisor` first in the list **always guarantees** it runs before RAG; actual execution order is also determined by `getOrder()`.

## 7. Execution Order in the Advisor Chain

The Advisor chain processes both input and output. Each Advisor has `getOrder()`; a **lower value runs earlier** on the request path and **later** on the response path. The Advisor at the end of the chain is used by the framework to send the request to the model.

```mermaid
flowchart LR
    Q["Prompt / Request"] --> A["Advisor A: low order"]
    A --> B["Advisor B: higher order"]
    B --> L["ChatModel"]
    L --> C["Advisor B: response"]
    C --> D["Advisor A: response"]
    D --> R["Result"]
```

Example:

| Order | Request Direction | Response Direction |
| --- | --- | --- |
| `A.getOrder() = 100` | A runs before B. | A runs after B. |
| `B.getOrder() = 200` | B runs after A. | B runs before A. |

If multiple Advisors share the same order, do not rely on their declaration order to infer a stable execution order. When designing custom Advisors, assign explicit orders and test against the exact Spring AI version your project uses.

For memory/RAG integration, key design questions are:

- Does memory need to load history before RAG so retrieval runs on a contextualized question?
- Should RAG see the original question or an enriched question?
- Does tool calling sit inside or outside the memory Advisor; should intermediate tool messages be stored?
- Can an input-checking Advisor **short-circuit** the request without calling the LLM, or which Advisor's response must be observed first?

**Ordering is not just a performance optimization.** If tools or retrieved documents contain untrusted content, ensure they are not elevated into higher-privilege system instructions; data access permissions must be verified before documents enter the prompt.

### Relation to ToolCallingAdvisor in Spring AI 2.0+

Spring AI 2.1 includes `ToolCallingAdvisor`, which `ChatClient` registers by default (unless disabled). This Advisor orchestrates tool-calling loops. The position of the memory Advisor relative to the tool loop determines whether it sees **only the initial/final call** or also intermediate messages.

Spring AI documentation notes that `ToolCallingAdvisor` defaults to an order near `Ordered.HIGHEST_PRECEDENCE + 300`. If customizing the chain, inspect orders, the repository's ability to store tool messages, and idempotency; never add the same memory Advisor twice on a single request.

## 8. Passing Multiple Parameters with params(Map)

`AdvisorSpec.params(Map<String, Object>)` groups multiple runtime parameters in one place, such as the conversation ID and a RAG filter:

```java
import java.util.Map;

Map<String, Object> context = Map.of(
        MemoryAdvisor.CONVERSATION_ID, ownedConversationId,
        QuestionAnswerAdvisor.FILTER_EXPRESSION, "visibility == 'public'"
);

String result = client.prompt()
        .user("Summarize documentation related to the topic just learned.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor, ragAdvisor)
                .params(context))
        .call()
        .content();
```

`Map.of` disallows `null` keys and values. That can help catch a missing ID early, but the application must still validate the ID format, ownership, length limits, and valid filter expressions. Do not put raw HTTP headers, API keys, or entire user profiles into the context if Advisors do not need them.

Difference between **Advisor context** and **prompt variables**:

| Advisor Context | Prompt Variables |
| --- | --- |
| Passed via `.advisors(spec -> spec.param(...))`. | Typically passed via `.user(u -> u.text(...).param(...))` or `.system(...)`. |
| Read by Advisors to choose conversation, filter, or runtime handling. | Used to render message/template content sent to the LLM. |
| Not prompt text by default. | Becomes prompt text after template rendering. |
| Must be protected because Advisors/logs may still read it. | Must be protected because it goes to the model provider. |

Do not assume values placed in the context are automatically “encrypted” or “unloggable”. Any Advisor with access to the context can inspect those values during execution.

## 9. Integrating with Streaming and Concurrent Tasks

For a `ChatClient` with streaming-capable Advisors, per-call registration works similarly:

```java
Flux<String> chunks = client.prompt()
        .user("Explain step by step how to use ChatMemory.")
        .advisors(spec -> spec
                .advisors(memoryAdvisor)
                .param(MemoryAdvisor.CONVERSATION_ID, ownedConversationId))
        .stream()
        .content();
```

`Flux` is a type from Reactor. Do not assume every custom Advisor supports both invocation modes: `CallAdvisor` is for `.call()`, and `StreamAdvisor` is for `.stream()`. If you write a custom Advisor that only implements the synchronous branch, test real streaming to avoid missing behavior on `.stream()`.

With streaming, responses arrive in chunks; when the assistant message is saved or how stream errors are handled depends on the memory/Advisor implementation. Avoid treating a single received chunk as confirmation that the entire answer was saved successfully. When a request is canceled mid-stream, check the repository state and retry rules before sending a new turn.

A shared `ChatClient` used across multiple threads can accept separate request specs. However, if two concurrent requests use **the same conversation ID**, history write cycles can contend in the repository, especially if the implementation uses read–modify–saveAll. Serialize or coordinate per conversation and apply versioning/transactions when needed.

## 10. Privacy, Logging, and Cost

Registering Advisors per request reduces unnecessary retrievals/logging, yet data protection requirements must still be enforced on the server.

**Conversation authorization:** before passing `conversationId`, check access permissions for the authenticated user. Do not use a global default ID for all users. `ChatMemoryRepository` or `SessionRepository` may hold private information; setting a context parameter does not replace ACL checks.

**RAG document authorization:** retrieve with mandatory filters in the data store; metadata such as `tenantId`/`documentId` must come from an authenticated source. Allow the Advisor to read only documents permitted for the user/tenant. Retrieved content may contain prompt injection; treat it as reference data, not system instructions.

**Logging:** `SimpleLoggerAdvisor` can log full requests/responses and is helpful for local debugging. In production, avoid enabling raw loggers for every request; if observability is needed, add redaction functions or collect metrics/traces without plaintext conversations, keys, tokens, or sensitive documents. Do not attach `.advisors(new SimpleLoggerAdvisor())` on real user data just to inspect token counts.

**Cost:** a memory Advisor increases input tokens with each retained message; a RAG Advisor adds vector queries and document chunks; some Advisors even make extra model calls to rewrite/rerank/validate. Attach components only when needed, and control `maxMessages`, `topK`, token budgets, and timeouts. The decision to run RAG should be based on query need and permissions, not an unverified client flag.

**Consistency:** do not both register `MessageChatMemoryAdvisor` and manually call `chatMemory.add` for the same turn the Advisor already saves. Do not register multiple memory Advisors against the same repository and conversation ID unless you have an explicit design preventing double writes.

**Data retention:** `MessageWindowChatMemory` selects recent history; it does not automatically keep a complete transcript for auditing. If you need a full record, use a dedicated history store or a Session Memory mechanism with an appropriate retention policy. `VectorStoreChatMemoryAdvisor` has its own semantic storage/retrieval behavior and requires access control, deletion/expiration, and embedding cost management.

## 11. Common Mistakes When Using Per-Request advisors

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Request fails with `IllegalArgumentException` when memory Advisor is active | Missing `MemoryAdvisor.CONVERSATION_ID` or ID is `null`. | Pass a valid ID via `.advisors(spec -> spec.param(...))` on **every** request using memory. |
| Follow-up turn forgets previous topic | Memory Advisor not attached on follow-up turn, different ID used, or memory only lived for one request. | Reuse the same repository/Advisor; confirm the exact ID and persistence setup. |
| Standalone question still sees old history | A default memory Advisor is active, or the request reuses the same ID. | Inspect client creation and the chain; use a non-memory client/flow when appropriate. |
| RAG runs even on simple questions | RAG registered by default for every request. | Register `QuestionAnswerAdvisor` per request when business logic allows. |
| RAG returns another tenant's documents | Missing filter or filter overridden by client-controlled context. | Enforce ACLs in the retrieval layer and derive filters from authenticated identity. |
| Every prompt appears twice in history | Manual write and Advisor both process the turn, or two memory Advisors attached. | Choose a single write path; handle retries/idempotency. |
| Wrong ordering between Memory and RAG | Relying on declaration order instead of `getOrder()`. | Inspect orders and chain execution on your exact dependency version. |
| `.call()` works properly but `.stream()` lacks behavior | Custom Advisor only implements the synchronous branch. | Properly support and test both `CallAdvisor` and `StreamAdvisor`. |
| Logs contain sensitive content | `SimpleLoggerAdvisor` or raw payload tracing enabled in production. | Redact, restrict logging, and lock down endpoints and access permissions. |
| Latency/tokens spike when adding Advisors | Adding both history and RAG unnecessarily or retrieving too many documents. | Measure usage, `topK`, memory window, and per-request purpose. |

## 12. Transitioning to Session Memory from Spring AI 2.1

Starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are **deprecated**, scheduled for removal in 3.0.0. For new projects, documentation recommends `SessionService` and `SessionAdvisors`. The **per-request context** principle stays the same: each call must identify the user's proper session/conversation.

Spring AI 2.1 example:

```java
// Assumes sessionService is configured with a SessionRepository.
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Continue the ChatClient section.")
        .advisors(SessionAdvisors.session(ownedSessionId))
        .call()
        .content();
```

Here `SessionAdvisors.builder(...).build()` builds the Advisors needed for the session lifecycle; `SessionAdvisors.session(ownedSessionId)` provides the session ID **specifically for this call**. When only a subset of requests should use sessions, organize clients/Advisors with clear scopes and ensure all session Advisors are registered completely and in the proper order.

Comparison:

| Legacy Chat Memory API | Session Memory 2.1 |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(chatMemory).build()` | `SessionAdvisors.builder(sessionService).build()` |
| `.advisors(spec -> spec.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` or compatible key context. |
| `MessageWindowChatMemory.maxMessages` | Active view, `EventFilter`, or turn/token-based compaction. |
| `ChatMemoryRepository` for message windows | `SessionRepository` holding the event log. |
| Intermediate tool messages may not be stored | `SessionAdvisors` is designed to manage events inside the tool-calling loop. |

Note that `SessionRepository` and `ChatMemoryRepository` **do not share a schema by default**, so switching to Session Memory does not automatically read legacy Chat Memory database history. If existing data must carry over, you must plan a migration.

## 13. Lab Exercise: Three Requests with Three Different Pipelines

**Goal:** build an assistant capable of selecting the right Advisors per request and proving memory is never mixed across users.

### Preparation

Use `ChatClient` with a mock model/provider or a configured test provider. Initialize `MessageWindowChatMemory` with an in-memory repository (or a persistent test store) and `QuestionAnswerAdvisor` backed by a `VectorStore` containing dummy permitted documents. No real internal documents or production keys are required.

### Steps

1. Create a client without default memory/RAG registered, and create `memoryAdvisor` and `ragAdvisor` as shown in the examples.
2. **Request A – standalone question:** call `client.prompt().user(...).call()`. Record which Advisors the app registered and the cost.
3. **Request B – conversation:** call `.advisors(spec -> spec.advisors(memoryAdvisor).param(MemoryAdvisor.CONVERSATION_ID, idA))` twice with the same ID A; verify the follow-up question retains context.
4. **Request C – with RAG:** call `.advisors(spec -> spec.advisors(memoryAdvisor, ragAdvisor).param(...).param(QuestionAnswerAdvisor.FILTER_EXPRESSION, ...))`. Confirm only documents within the permitted scope are retrieved.
5. Create user B with a different ID and attempt to access user A's conversation. The service layer must reject it before calling `ChatClient`.
6. Add a `.stream()` call to verify the Advisors support streaming and handle stream completion/cancellation properly.
7. Change the order or configure the order of a test custom Advisor and record the actual request/response sequence. Do not log sensitive content.
8. If using Spring AI 2.1, create an alternative Session Memory flow, pass the session ID per request, and compare the stored history with legacy Chat Memory.

### Evaluation Criteria

| Check | Passing Condition |
| --- | --- |
| Advisor scope | Request A does not automatically use memory/RAG; B uses only memory; C uses both. |
| Conversation ID | Every request uses a server-verified ID and the same ID when continuing the same conversation. |
| User isolation | User B cannot read or update user A's conversation. |
| RAG | Documents are retrieved according to the permission filter; no out-of-scope documents leak. |
| Ordering | Observe expected ordering in both request and response directions. |
| Cost | Measure differences in retrieval latency, prompt size, and token usage. |
| Consistency | No duplicate writes per turn and no lost messages on retry/concurrency. |
| Version | Context API and Session Memory match actual project dependencies. |

### Self-Check Questions

1. When should an Advisor be placed in `defaultAdvisors(...)`, and when should `.advisors(...)` be chosen per request?
2. What is the difference between `.advisors(memoryAdvisor)` and `.advisors(spec -> spec.param(...))`?
3. Why must the conversation ID be verified by the server even when passed via Advisor context?
4. Why can setting `QuestionAnswerAdvisor.FILTER_EXPRESSION` directly from the client cause authorization flaws?
5. How does `getOrder()` affect the request and response paths?
6. If a default memory Advisor already saves history, what can happen if you also call `ChatMemory.add`?
7. Why does enabling both memory and RAG increase token cost and latency?
8. Starting in Spring AI 2.1, what part of the per-request context problem does `SessionAdvisors.session(id)` address?

## References

- [Spring AI 2.1 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, `defaultAdvisors`, `advisors`, `AdvisorSpec`, parameters, and streaming.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor lifecycle, `CallAdvisor`, `StreamAdvisor`, `getOrder()`, and observability.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, conversation ID, window limits, and transition to Session Memory.
- [Spring AI 2.1 — RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, Vector Store retrieval, and per-request `FILTER_EXPRESSION`.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session IDs, and interaction with tool calling.
- [Spring AI 2.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): mandatory conversation ID changes, deprecated memory Advisors, and migration guidance.
