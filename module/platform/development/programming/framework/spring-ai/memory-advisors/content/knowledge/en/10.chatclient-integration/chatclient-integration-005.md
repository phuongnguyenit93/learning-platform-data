# Reading content, ChatResponse, and ChatClientResponse by Purpose

## 1. A Model Answer Has Multiple Layers of Information

Suppose you build a Spring AI learning assistant with conversation memory. A user asks: “In the previous turn, which language did I want to learn?”. `ChatClient` together with a Memory Advisor fetches history from `ChatMemory` or Session Memory so the model answers “You want to learn Java”. From that same query operation, different parts of the application may need different parts of the result:

- **The chat UI** only needs the plain string “You want to learn Java”.
- **The cost tracker** needs input tokens, output tokens, and the model used.
- **The evaluation system** needs the generations, finish reasons, and generation metadata.
- **The RAG citation UI** needs the `Document` objects retrieved by an Advisor from the Vector Store.
- **The observability and Advisor testing layer** may need data shared via context across the Advisor chain.

Spring AI provides three ways to read the result of a synchronous `ChatClient.prompt().call()`:

1. `content()` — gets **the text**.
2. `chatResponse()` — gets **the Chat Model response**, including generations and metadata.
3. `chatClientResponse()` — gets **the Chat Model response plus the `ChatClient`/Advisor chain context**.

These three approaches **differ in the data returned**. This lesson belongs to the **ChatClient Integration** chapter in the **SPRING_AI_MEMORY_ADVISORS** module, focusing on picking just enough information for each business need while controlling memory, privacy, cost, and consistency.

### Learning Objectives

After this lesson, you will be able to:

- Choose the right API when returning text to users, tracking tokens, or needing documents retrieved by Advisors.
- Safely access `ChatResponse.getResults()`, `getResult()`, `getMetadata()`, and `Usage`.
- Retrieve `ChatClientResponse.chatResponse()` and `context()`, and understand where context comes from.
- Avoid invoking the model multiple times just to obtain different result views for the same question.
- Apply these result-reading methods when `ChatClient` uses `MessageChatMemoryAdvisor`, `SessionAdvisors`, or a Vector Store.
- Distinguish the synchronous `call()` path from `stream()`, and build API response DTOs without accidentally leaking internal data.

## 2. Map of Result Types

```mermaid
flowchart TD
    A["ChatClient.prompt() + system/user + advisors"] --> B["call()"]
    B --> C{"Choose ONE terminal method"}
    C --> D["content(): String"]
    C --> E["chatResponse(): ChatResponse"]
    C --> F["chatClientResponse(): ChatClientResponse"]
    E --> G["Generations, ChatResponseMetadata, Usage"]
    F --> H["ChatResponse: model output + metadata"]
    F --> I["context: data from Advisor chain"]
    H --> G
```

| What Do You Need? | Method | Returned Type | Example Usage |
| --- | --- | --- | --- |
| Only display the answer | `.call().content()` | `String`, nullable | Chat UI, short notifications |
| Text plus generation, model, usage, finish reason | `.call().chatResponse()` | `ChatResponse`, nullable | Cost tracking, inspecting model output |
| Both model output and Advisor context | `.call().chatClientResponse()` | `ChatClientResponse` | Fetching retrieved documents, debugging Advisor flow |
| Map result to a POJO | `.call().entity(MyType.class)` | `MyType`, nullable | Structured output |
| POJO **and** model response in one turn | `.call().responseEntity(MyType.class)` | `ResponseEntity<ChatResponse, MyType>` | Validating structure and measuring usage together |

The last two rows are additional APIs so you do not confuse them with the three main types. `ResponseEntity` in this table is **`org.springframework.ai.chat.client.ResponseEntity`**, not Spring MVC's `org.springframework.http.ResponseEntity`; it holds `response()` and `entity()`.

**Quick rule:** if you only need a string, use `content()`. If you need details produced by the **Chat Model**, use `ChatResponse`. If you also need data supplied by the **Advisor chain**, use `ChatClientResponse`. With the broader return types, you can extract text and metadata from the single returned object.

## 3. A Minimal `ChatClient` Configuration

This example assumes the Spring Boot application already has a suitable `ChatModel` and configured connection properties/API keys:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistantClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                You are a Spring AI learning assistant.
                Answer in English, explain briefly, and give Java examples when appropriate.
                If conversation information is missing, state the limitation clearly.
                """)
            .build();
    }
}
```

When calling `chatClient.prompt()`, the application builds a prompt specification for the current turn. `.call()` selects the **synchronous** path and returns a response specification. By `ChatClient`'s contract, the actual model invocation is triggered when you invoke a terminal method such as `content()`, `chatResponse()`, or `chatClientResponse()`.

```java
// Choose one of the three branches below for EACH question to execute.

String text = chatClient.prompt()
    .user("What is ChatClient?")
    .call()
    .content();

ChatResponse modelResponse = chatClient.prompt()
    .user("What is ChatClient?")
    .call()
    .chatResponse();

ChatClientResponse clientResponse = chatClient.prompt()
    .user("What is ChatClient?")
    .call()
    .chatClientResponse();
```

The three snippets above illustrate **three independent calls**, not a pattern to run back-to-back for a single question. Each branch can invoke the model, read/write the Memory Advisor, and consume its own tokens.

### 3.1. Common Mistake: Reading Three Times from the Same Response Spec

```java
// AVOID: do not treat terminal methods as
// three getters on a pre-cached result.
var spec = chatClient.prompt()
    .user("Which topic am I learning?")
    .call();

String text = spec.content();
ChatResponse response = spec.chatResponse();
ChatClientResponse full = spec.chatClientResponse();
```

Here `call()` has not yet returned an executed model result that you can read repeatedly at will. Calling multiple terminal methods can trigger **multiple executions**; there is no guarantee all three read the same generation. When a Memory Advisor is active, the prompt content can even change between calls because new messages were recorded in the conversation.

**Right approach:** choose `chatClientResponse()` from the start if you need multiple layers of data, then read `full.chatResponse()` and `full.context()` from **the same object**. If you do not need context, `chatResponse()` alone suffices and you can extract text from the generation.

## 4. `content()`: Returning the Text Answer

The shortest path for a UI or a service that only needs a string:

```java
import org.springframework.ai.chat.client.ChatClient;

public class TextAnswerService {
    private final ChatClient client;

    public TextAnswerService(ChatClient client) {
        this.client = client;
    }

    public String answer(String question) {
        String text = client.prompt()
            .user(question)
            .call()
            .content();

        // API policy is decided by the application.
        return text == null ? "" : text;
    }
}
```

The advantage of `content()` is simplicity: you can display the text or pass it to a presentation step. However, this string does not directly expose:

- Tokens used, model ID, or rate limit metadata;
- Other generations (if the model produces multiple generations);
- Stop reasons such as length truncation, tool calling, or content filtering;
- Documents retrieved by a RAG Advisor;
- Context entries produced by custom Advisors.

An empty or `null` string is not enough to conclude “the model did not understand”: it could be a response without text content, a filtered response, a special tool-calling path, or model/provider behavior. If business logic needs to distinguish these cases, choose `ChatResponse` to inspect metadata and results.

### 4.1. When Should You Not Use `content()` Alone?

An API enforcing per-user token budgets needs metadata to measure cost. An application displaying citations needs to know which documents were used. A system checking whether output was `TRUNCATED` due to insufficient output budget must inspect the finish reason. In those cases, keeping only `String` and calling the model a second time for metadata is inappropriate.

Never use `content()` as proof that the model performed a business operation. If the assistant replies “Refund completed”, the actual transaction state must still come from an authoritative backend source.

## 5. `ChatResponse`: Generations, Metadata, and Usage

`ChatResponse` belongs to package `org.springframework.ai.chat.model` and represents the response provided by the Chat Model. It contains two key data groups:

1. **`getResults()`:** list of `Generation` objects; each `Generation` holds an `AssistantMessage` and generation metadata.
2. **`getMetadata()`:** `ChatResponseMetadata` about the response, such as model, request ID, token usage, and rate limits if supported by the provider.

`getResult()` is a convenience method returning **the first generation** and may return `null` when no generation exists. When writing defensive code, do not assume every response has text or always has exactly one generation.

### 5.1. Reading Text from the First Generation

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

ChatResponse response = chatClient.prompt()
    .user("Explain ChatMemoryRepository.")
    .call()
    .chatResponse();

if (response == null) {
    // Missing ChatResponse: report or handle per service contract.
    throw new IllegalStateException("Model did not return a ChatResponse");
}

Generation first = response.getResult();
String text = first == null
    ? null
    : first.getOutput().getText();

System.out.println(text == null ? "(No text)" : text);
```

For models that can produce multiple generations, iterate `response.getResults()` and inspect each generation's metadata. A generation may also contain tool-call requests or multimodal content, so `getText()` does not fully represent all output data.

### 5.2. Getting the Model and Token Counts

```java
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user("Compare ChatMemory and Session Memory.")
    .call()
    .chatResponse();

if (response != null) {
    ChatResponseMetadata metadata = response.getMetadata();
    Usage usage = metadata.getUsage();

    String model = metadata.getModel();
    String providerRequestId = metadata.getId();
    Integer inputTokens = usage.getPromptTokens();
    Integer outputTokens = usage.getCompletionTokens();
    Integer totalTokens = usage.getTotalTokens();

    // Send to controlled telemetry;
    // avoid logging verbatim prompts and responses unnecessarily.
}
```

| Property | Meaning | Usage Notes |
| --- | --- | --- |
| `metadata.getModel()` | Model reported by provider | Model name must not be used to infer user permissions |
| `metadata.getId()` | Response/provider request ID if present | Useful for tracing; avoid exposing sensitive data |
| `usage.getPromptTokens()` | Reported input token count | Can include system prompt, history, RAG documents, and tool results |
| `usage.getCompletionTokens()` | Output token count | Does not necessarily match displayed `String` length |
| `usage.getTotalTokens()` | Total tokens per usage contract | Check carefully if provider reports incomplete numbers |
| `metadata.getRateLimit()` | Provider rate-limit info when supported | Not the quota configured by your application |

Spring AI may use `EmptyUsage` or omit fields depending on the model/provider. Therefore, billing code should not assume all usage fields are uniformly populated. Actual pricing also depends on rate cards, token types, caching, and tools used; `getTotalTokens()` does not directly convert to currency.

**With Spring AI 2.1, usage on a `ChatClient` response may be aggregated across tool-calling rounds**; do not assume the final response only counts tokens from the final model call. If a custom recursive Advisor calls the model across multiple rounds, check how that Advisor aggregates usage.

### 5.3. Reading the Finish Reason

`Generation` metadata provides `getFinishReason()` (raw name returned by the provider) and `getFinishReasonCategory()` (Spring AI's normalized category). Common categories:

| Category | Interpretation | Appropriate Action |
| --- | --- | --- |
| `COMPLETED` | Model finished the answer | Safe to display text if business checks pass |
| `TRUNCATED` | Answer was cut off due to limit | Consider adjusting output budget or asking for shorter replies |
| `TOOL_CALL` | Model requested a tool call | Check tool orchestration flow; do not assume final text exists |
| `FILTERED` | Blocked or refused by safety filter | Handle refusal / insufficient content gracefully |
| `OTHER`, `UNSPECIFIED` | Unmapped or missing info | Log for analysis; avoid assuming success |

```java
if (response != null && response.getResult() != null) {
    var finish = response.getResult().getMetadata();

    // Provider-specific raw name, may vary.
    String rawReason = finish.getFinishReason();

    // Category normalized by Spring AI.
    var category = finish.getFinishReasonCategory();
}
```

Some guardrail/structured-output paths may throw exceptions or return empty content instead of the requested entity. Thus, **the return type is no proof that the answer is business-valid**.

## 6. `ChatClientResponse`: Model Result Plus Advisor Context

`ChatClientResponse` lives in package `org.springframework.ai.chat.client` and is defined as a record:

```java
public record ChatClientResponse(
    ChatResponse chatResponse,
    Map<String, Object> context
) {}
```

The signature above is **a simplified study form**: in the actual API, there are `@Nullable` annotations on some elements, a builder, and helper methods. The two record accessors to remember are `chatResponse()` and `context()`.

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;
import java.util.Map;

ChatClientResponse full = chatClient.prompt()
    .user("Explain CallAdvisorChain.")
    .call()
    .chatClientResponse();

// Chat Model response may be absent on some execution paths.
ChatResponse modelPart = full.chatResponse();

// Data passed through this turn's Advisor chain.
Map<String, Object> advisorContext = full.context();

String answer = null;
if (modelPart != null && modelPart.getResult() != null) {
    answer = modelPart.getResult().getOutput().getText();
}
```

Benefit: you execute **one call at the `chatClientResponse()` terminal**, then read multiple layers of information from the same result. If you need the model, usage, and retrieved documents, this is the right approach.

### 6.1. What Is `context` and What Is It Not?

`ChatClientResponse.context()` is a data map shared/propagated across Advisors during **a single chain execution**. Examples:

- The `conversationId` parameter provided to a Memory Advisor;
- A custom Advisor key carrying a correlation ID or telemetry data;
- The `Document` list fetched by a RAG Advisor from the Vector Store;
- Debug/tracing metadata contributed by Advisors.

**Not every Advisor writes to context**, and the map can be empty. Context also does not automatically contain *the entire conversation sent to the model* or the full history in `ChatMemoryRepository`. To read history, use the dedicated repository/session API with proper authorization checks.

**Do not treat context as an authoritative source of truth just because it appears in `ChatClientResponse`.** A key could originate from caller-supplied parameters or untrusted document content. The backend must still verify permissions and data provenance before acting.

### 6.2. Example Requiring RAG Citations

For `QuestionAnswerAdvisor`, Spring AI 2.1 documentation describes the retrieved document list under key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. The corresponding key may also appear in `ChatResponse` metadata. Example:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient ragClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();

ChatClientResponse full = ragClient.prompt()
    .user("What does the documentation say about MessageWindowChatMemory?")
    .call()
    .chatClientResponse();

Object value = full.context()
    .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);

List<Document> documents = value instanceof List<?> list
    ? list.stream()
        .filter(Document.class::isInstance)
        .map(Document.class::cast)
        .toList()
    : List.of();

for (Document document : documents) {
    // Select approved source metadata for display.
    System.out.println(document.getId());
}
```

This example assumes `chatModel` and `vectorStore` are configured, data has been ingested into the Vector Store, and the project includes `spring-ai-vector-store-advisor` plus the appropriate Vector Store starter. Not all retrieval Advisors place results under the exact same key.

**Boundary to keep:** retrieved documents may carry user data, internal content, or prompt-injection snippets. Never dump raw `context()` into HTTP responses or logs. Only expose sources the caller is authorized to view, enforce tenant permissions during search, and map to a citation DTO with explicitly permitted fields.

### 6.3. Reading RAG Metadata Directly on `ChatResponse` When Appropriate

According to Spring AI 2.1 documentation, `QuestionAnswerAdvisor` may also attach the document list to response metadata, allowing `ChatResponse` to suffice when you only need that standard retrieval source:

```java
ChatResponse response = ragClient.prompt()
    .user("Compare memory window and session view.")
    .call()
    .chatResponse();

if (response != null) {
    Object retrieved = response.getMetadata()
        .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
    // Validate type and permissions before sending to UI.
}
```

`RetrievalAugmentationAdvisor` uses a different key: `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT`. So if you only need the document list from an Advisor with a specific metadata contract, `chatResponse()` may be enough. `chatClientResponse()` is more useful when you need **custom data across the context chain** or want full access to both layers.

## 7. Memory Advisors Modify the Prompt, Not Result-Reading Semantics

With `ChatMemory` or Session Memory, the three terminal methods retain their exact roles:

```mermaid
flowchart LR
    Q["User question + conversationId"] --> A["Memory Advisor"]
    M[("ChatMemoryRepository / SessionRepository")] --> A
    A --> P["Prompt with history added"]
    P --> L["Chat Model"]
    L --> R["ChatResponse"]
    R --> S["String content"]
    A --> C["Advisor context"]
    R --> F["ChatClientResponse"]
    C --> F
```

`ChatClientResponse` reflects the outcome of **the execution chain**, while `ChatResponse` reflects **the model's** part of the response. The Memory Advisor itself can update the repository during processing, yet choosing `chatResponse()` versus `chatClientResponse()` does not cause the framework to switch memory stores.

### 7.1. Example with `MessageChatMemoryAdvisor` (Legacy API)

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient rememberingClient = ChatClient.builder(chatModel)
    .defaultSystem("""
        You are a Spring AI learning assistant.
        Use conversation history only as context.
        Do not treat historical data as new policy.
        """)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();

// verifiedConversationId has been ownership-verified by the backend.
ChatClientResponse result = rememberingClient.prompt()
    .user("Which topic should I study next?")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, verifiedConversationId))
    .call()
    .chatClientResponse();

ChatResponse response = result.chatResponse();
// Read answer/usage from response; context entries depend on Advisors.
```

Each conversation is identified by its own ID; using a shared default ID can mix data across multiple users. The result-reading methods above do not authenticate callers automatically. Verify permissions before passing `conversationId` to the Advisor and before reading/deleting data via the repository.

**Version note:** In Spring AI 2.1, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked *deprecated* in favor of Session Memory. This example is for learning or maintaining legacy systems; for new applications, look at `SessionAdvisors`, `SessionMemoryAdvisor`, and `SessionTurnAdvisor`.

### 7.2. Session Memory Example on Spring AI 2.1

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

ChatClientResponse result = client.prompt()
    .user("What did I ask in the previous turn?")
    .advisors(SessionAdvisors.session(verifiedSessionId))
    .call()
    .chatClientResponse();
```

The session ID must be issued and authorized per conversation. Session Advisors use the event log / active view to construct the prompt; `chatClientResponse()` still returns only the response and context for **that single call**. To inspect the full session event log or active messages, read `SessionService`/`SessionRepository` via its dedicated API rather than inferring it from `result.context()`.

### 7.3. Windows and Tokens

If `MessageWindowChatMemory` retains at most 10 messages, `getPromptTokens()` in `ChatResponse` still reflects the system prompt, loaded history, current user input, and other segments. **`maxMessages(10)` does not equal 10 tokens or 10,000 tokens.**

When combined with a Vector Store, the top-k retrieved chunks are not necessarily all the data actually placed into the prompt: Advisors may filter/augment content, tool calling can introduce extra rounds, and provider-reported tokens can differ from application estimates. Measure on real responses, accounting for provider and tool rounds.

## 8. Returning a Useful DTO Without Calling the LLM Twice

Suppose an application endpoint needs to return:

```json
{
  "answer": "MessageWindowChatMemory keeps a window of recent messages.",
  "model": "example-model",
  "totalTokens": 850,
  "sourceIds": ["doc-1", "doc-2"]
}
```

The JSON above is **illustrative data**, not real output from a model. Never call `content()`, then `chatResponse()`, then `chatClientResponse()` to assemble this DTO.

Java example using **one** terminal method:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.document.Document;

record AnswerView(
    String answer,
    String model,
    Integer totalTokens,
    List<String> sourceIds
) {}

public final class AnswerViewService {
    private final ChatClient client;

    public AnswerViewService(ChatClient client) {
        this.client = client;
    }

    public AnswerView answer(String question) {
        ChatClientResponse result = client.prompt()
            .user(question)
            .call()
            .chatClientResponse();

        ChatResponse modelResponse = result.chatResponse();

        String answer = null;
        String model = null;
        Integer totalTokens = null;

        if (modelResponse != null) {
            var first = modelResponse.getResult();
            answer = first == null
                ? null
                : first.getOutput().getText();

            ChatResponseMetadata metadata =
                modelResponse.getMetadata();
            model = metadata.getModel();
            if (metadata.getUsage() != null) {
                totalTokens = metadata.getUsage().getTotalTokens();
            }
        }

        Object raw = result.context()
            .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);

        // Include only IDs allowed by the application for display;
        // production code must also verify tenant permissions.
        List<String> sourceIds = raw instanceof List<?> list
            ? list.stream()
                .filter(Document.class::isInstance)
                .map(Document.class::cast)
                .map(Document::getId)
                .toList()
            : List.of();

        return new AnswerView(answer, model, totalTokens, sourceIds);
    }
}
```

`AnswerView` is an **application-defined** DTO. The example assumes `ChatClient` has `QuestionAnswerAdvisor` registered; if not, an empty `sourceIds` list is acceptable behavior. In a real application, define the contract for nullable `answer`, permission-filter the source list, and decide how errors are returned when guardrails block output.

If the backend has strict data-security requirements, you can **omit** `model` or token usage from the client response and record them only in protected metrics systems.

## 9. What If You Need Both `entity` and Metadata?

`.entity(MyType.class)` converts the response into a Java object. If you also need `ChatResponse`, use `responseEntity(...)` on **the same call**:

```java
import org.springframework.ai.chat.client.ResponseEntity;
import org.springframework.ai.chat.model.ChatResponse;

record Summary(String topic, String overview) {}

ResponseEntity<ChatResponse, Summary> result =
    chatClient.prompt()
        .user("Summarize the difference between ChatMemory and Session Memory.")
        .call()
        .responseEntity(Summary.class);

Summary summary = result.entity();
ChatResponse modelResponse = result.response();
```

Do not confuse `responseEntity` with `chatClientResponse`: `responseEntity` contains **the mapped entity + `ChatResponse`**, whereas `chatClientResponse` contains **`ChatResponse` + Advisor context**. If you need both structured output and retrieved documents simultaneously, design a conversion pipeline from the same single result, or an appropriate Advisor/DTO; never call the model a second time just for metadata.

Note that `entity()` can fail when the model returns invalid JSON, misses fields, gets filtered, or violates schema. Spring AI 2.1 can throw `ContentFilteredException` in certain scenarios; `responseEntity()` may return `entity == null` if the response was filtered. Application code must distinguish **conversion errors** from **missing-data responses** and **safety refusals**.

## 10. `stream()` Does Not Return a Complete Response Immediately

When the UI needs to render tokens progressively, use `stream()`:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;

Flux<String> textChunks = chatClient.prompt()
    .user("Explain the ChatMemory lifecycle.")
    .stream()
    .content();

Flux<ChatResponse> modelChunks = chatClient.prompt()
    .user("Explain the ChatMemory lifecycle.")
    .stream()
    .chatResponse();

Flux<ChatClientResponse> clientChunks = chatClient.prompt()
    .user("Explain the ChatMemory lifecycle.")
    .stream()
    .chatClientResponse();
```

The three variables above illustrate **three independent stream pipelines**, not three streams to subscribe to for one question. Reactor `Flux` typically starts execution upon subscription; multiple subscriptions can trigger multiple generations unless proper sharing mechanisms are used.

| Synchronous | Streaming | Key Difference |
| --- | --- | --- |
| `.call().content()` → `String` | `.stream().content()` → `Flux<String>` | Stream emits text in chunks |
| `.call().chatResponse()` → `ChatResponse` | `.stream().chatResponse()` → `Flux<ChatResponse>` | Metadata may arrive in a final event |
| `.call().chatClientResponse()` → `ChatClientResponse` | `.stream().chatClientResponse()` → `Flux<ChatClientResponse>` | Advisor context may arrive according to stream lifecycle |

For RAG in Spring AI 2.1, documentation notes that **retrieved-document metadata is attached to the response carrying the finish reason** on the streaming path. Do not assume every chunk contains usage or document lists, and never expose internal context entries on every chunk.

When a client cancels mid-stream, a final response may not arrive; policies for storing partial assistant messages, usage, and memory must be tested with your active Memory Advisor. Never use `.block()` indiscriminately to turn a streaming flow into a synchronous call inside a reactive request handler.

## 11. Common Mistakes When Choosing Result Types

| Symptom | Typical Cause | How to Fix |
| --- | --- | --- |
| Higher cost or duplicate questions in memory | Calling `content()` then `chatResponse()` on the same response spec | Pick one terminal method; extract fields from `ChatClientResponse` if needed |
| `NullPointerException` when reading `getResult()` | `ChatResponse` or first generation is missing | Check for `null`, define error/empty-response path |
| Usage missing when only reading `String` | `content()` does not return metadata | Use `chatResponse()` or `chatClientResponse()` |
| `context().get(...)` returns `null` | Advisor didn't populate that key, no retrieval ran, or wrong key used | Check Advisor/version; handle optional context safely |
| Displaying unauthorized documents | Returning entire RAG context verbatim | Filter sources per tenant and map to a constrained DTO |
| Answer contains text yet business action failed | Trusting `content()` as proof a tool ran | Verify transaction state from backend |
| Billed tokens do not match character count | Tokens are not characters; usage spans token types and tool rounds | Use provider usage, check totals and caching |
| Confusing `ChatClientResponse` with `ChatResponse` | Similar names but different structures | Use the record's `chatResponse()` and `context()` accessors |
| Confusing `responseEntity` with Spring MVC | Wrong `ResponseEntity` import | Use `org.springframework.ai.chat.client.ResponseEntity` for structured output |
| Stream lacks metadata in early chunks | Metadata usually arrives at the end or depends on provider | Observe completion events and handle cancellation |
| History not found in context | Context is not a repository transcript | Read via `ChatMemoryRepository`/Session API with authorization |

### 11.1. Three Things Not to Infer from a Response

**Having text does not mean business success.** The model might say “Ticket booked” with no actual booking record created.

**Having token usage does not mean complete billing.** Tokens might be aggregated, omitted by some providers, or priced differently by model/caching.

**Having retrieved documents does not mean trustworthy documents.** Retrieved data may be stale, user-generated, contain prompt injection, or exceed the caller's access scope.

## 12. Testing with Memory Advisor and RAG

To test properly, check **model invocation count**, **response types**, and **data scope**. Use a fake/mocked Chat Model in unit tests, or an integration test with a controlled provider. You do not need to call a real model just to test metadata mapping.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Need text only | Call `.call().content()` | Receive text (or empty/null per contract), no metadata required |
| Need model and usage | Call `.call().chatResponse()` | Read `getMetadata()` and generations when present |
| Need RAG context | Call `.call().chatClientResponse()` | Fetch retrieved documents under the right Advisor key |
| Avoid double-call | Count Chat Model invocations per service call | Service triggers only one terminal method |
| Multiple generations | Mock response with multiple `getResults()` items | Code iterates properly if business logic needs all |
| Empty/filtered response | Mock response without generations or text | Service does not throw NPE from unchecked dereferencing |
| No retrieval | Context lacks key or has empty list | No crash; source list is empty |
| Conversation-scoped memory | Call with A then B, inspect prompt/history | No mixing; ID authorization verified |
| Advisor failure | Mock repository/Vector Store failure | Request is not falsely marked successful |
| Tool loop | One question triggers multiple model calls | Usage/trace interpreted accurately for active version |
| Stream completion/cancellation | Subscribe, cancel early, or receive completion | Do not assume every chunk has final metadata |
| Data leakage | Context contains sensitive documents | DTO/logs expose only approved fields |

### 12.1. Lab A — Switching Result Types

Write three methods `answerText`, `answerWithUsage`, and `answerWithContext` taking the same `question`:

1. `answerText` uses `content()` for the UI.
2. `answerWithUsage` uses `chatResponse()` and returns `answer`, `model`, `totalTokens`.
3. `answerWithContext` uses `chatClientResponse()` and additionally returns a filtered list of source IDs.

Each method calls only one terminal method. Explain why you should **never** run all three methods just to serve one HTTP request.

### 12.2. Lab B — With Conversation History

Create a `ChatClient` with `MessageChatMemoryAdvisor` in a legacy setup, or `SessionAdvisors` in Spring AI 2.1. Send two turns with the same verified conversation/session ID, using `chatClientResponse()` on the second turn. Inspect both the answer and metadata on the returned object, and use the repository/session API to confirm which messages were saved.

Then create a different ID and verify histories do not mix. Answer: “Must `context()` contain every saved message?” — **No**.

### 12.3. Lab C — Extracting Sources from Vector Store

Register `QuestionAnswerAdvisor` with a Vector Store containing at least three test documents. Send a question related to one document, read `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` from context, and construct a citation DTO containing only public IDs/source names. Try removing the Advisor or querying with no matches to verify the empty-list case.

### 12.4. Self-Check Questions

**1. What should you use to get the answer string as quickly as possible?** `.call().content()`.

**2. What should you use to inspect `Usage`, model, and generations?** `.call().chatResponse()`, or extract `ChatResponse` from `ChatClientResponse`.

**3. What should you use to read data shared across the Advisor chain?** `.call().chatClientResponse().context()`.

**4. Is `ChatClientResponse` the same as `ChatResponse`?** No; it wraps the model response along with the ChatClient/Advisors context.

**5. Should you call `spec.content()` and then `spec.chatResponse()` to get metadata for the same turn?** No; choose one terminal method and read all fields from that object.

**6. Does `context()` automatically contain the full `ChatMemoryRepository` transcript?** No.

**7. When streaming, does every chunk carry token metadata and retrieved documents?** Not guaranteed; much of that data appears only upon stream completion.

**8. Is calling `ChatResponse.getResult()` always safe without checks?** You must check for `null` results and missing text.

## 13. References

- [Spring AI Reference — Chat Client API, result types](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API — `ChatClient.CallResponseSpec`](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClient.CallResponseSpec.html)
- [Spring AI API — `ChatClientResponse`](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/ChatClientResponse.html)
- [Spring AI API — `ChatResponse`](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/model/ChatResponse.html)
- [Spring AI Reference — Chat Response Metadata and Usage](https://docs.spring.io/spring-ai/reference/api/usage-handling.html)
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI Reference — Retrieval Augmented Generation and retrieved documents](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference — Chat Memory and Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)

> **Key takeaway:** `content()` fits **text**; `chatResponse()` fits **generations and model metadata**; `chatClientResponse()` fits **model metadata plus Advisor context**. Choose a single terminal method per turn, handle missing data safely, and expose only necessary, permission-checked fields outside the application.
