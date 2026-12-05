# Boundaries for Sharing Context, Configuration, and Data Across Models

A Spring AI application can use multiple models for different tasks: a model to classify requests, a model to answer conversations, a model to process images, or an embedding model for search. Having multiple models in the same Spring Boot application does not mean they automatically share conversation history, prompts, configuration, or data.

The application must intentionally decide what information passes from one model to another, which configuration belongs exclusively to each model, and which data is permitted to reach each provider. These boundaries prevent data leakage across users/tenants, reduce unnecessary costs, and keep each task's behavior predictable.

## 1. Multiple Models Do Not Mean a Shared Context

Within the same system, models can differ in role and capability:

| Component | Common Tasks | Input/Output Type |
| --- | --- | --- |
| Classification chat model | Labeling, request routing | Short text → label or DTO |
| Conversational chat model | Answering users, planning | Conversation history and relevant data → text or structured output |
| Vision model | Image analysis | Text + image → description or extracted data |
| Audio model | Speech recognition or synthesis | Audio → transcript or text → audio |
| Embedding model | Encoding text into vectors | Text → embedding vector |
| Reranker | Ranking retrieval results | Query and document chunks → relevance order |

These components may run on different providers, endpoints, data regions, and versions. Each model has its own context window, tokenizer, message format, and capabilities. A conversation history valid for one chat model cannot necessarily be sent verbatim to another model.

## 2. Context Is Only Shared When the Application Transfers It

A call to `ChatModel.call(prompt)` processes only the `Prompt` passed in that invocation. Similarly, `ChatClient` builds requests from the messages and advisors configured for that call. Never assume model A automatically knows what model B received or returned.

For example, the application calls a classification model first and then an answering model:

```mermaid
flowchart TD
    U[User submits question] --> A[Spring Boot orchestration]
    A --> C[Classification model]
    C -->|Label and priority| A
    A -->|Select permitted context| B[Answering model]
    B --> R[Validate response]
    R --> O[Return result]
```

The answering model only receives the label and context that the application places into the second prompt. If the application does not pass the transcript, history, or required data, the second model cannot retrieve them from the previous request on its own.

This remains true even when both calls use the same provider or the same model name. Every request is still an independent invocation unless the application configures shared state persistence and retrieval.

## 3. Distinguishing Prompt, ChatMemory, and Business Data

Three categories of data are frequently confused:

| Component | Content | Lifecycle |
| --- | --- | --- |
| `Prompt` | Messages and options for a single call | Scoped to the current request |
| `ChatMemory` | Conversation messages stored and retrieved by the application across turns | Depends on repository, conversation ID, and retention policy |
| Business data | Customer profiles, orders, documents, system state | Managed by business databases/services and dedicated access controls |

`ChatMemory` is not a replacement for a business database. Conversation history helps the model understand context, but it must never be treated as the single source of truth for order status, balances, or permissions.

In Spring AI, chat memory advisors can prepend messages from `ChatMemory` into a `ChatClient` call. Only clients configured with the appropriate advisor and pointing to the same storage/retrieval mechanism with the matching conversation ID read the same history. There is no automatic memory sharing simply because clients run inside the same JVM.

## 4. Intentional Conversation Sharing

When multiple models need part of the same conversation, the application must explicitly define the sharing scope. Choose one of the following approaches:

- **Pass only the current question:** suitable for standalone tasks such as classification or extraction.
- **Pass a summary:** suitable when the downstream model needs background without the entire history.
- **Pass selected messages:** suitable when only specific turns are relevant to the task.
- **Share ChatMemory under strict controls:** suitable when participating clients are authorized for the same conversation and follow the same access policy.
- **Retrieve business data separately:** suitable when the model needs fresh facts or data governed by complex permissions.

Avoid passing the entire history to every model by default. Doing so increases token usage, risks exceeding context windows, and exposes unnecessary data to providers that have no reason to process it.

## 5. Creating Explicit Context Handoffs Between Steps

When one model hands off results to another model, use a Java type that explicitly declares which fields may be shared:

```java
import java.util.List;

record SourceReference(String documentId, String version) {}

record ModelHandoff(
        String taskType,
        String userQuestion,
        String summary,
        List<SourceReference> sources) {}
```

For example, the first model classifies a request and produces a brief summary. The application validates the output and constructs a `ModelHandoff` for the next model. Do not forward the entire raw response from the prior model if only a few validated fields are needed.

When designing a handoff, specify:

1. Which fields the next task needs.
2. Provenance of each field: user, database, retrieval, or model-generated.
3. Which fields have been verified by the backend.
4. Which fields might contain sensitive data or prompt injection.
5. Length limits and expiration for the carried context.

Output from an earlier model remains AI-generated data—it does not automatically become trusted fact. Validate labels, schemas, and critical values before passing them to another model.

## 6. Example: Orchestrating Two Separate ChatClients

Suppose an application has a classification model and a conversational model. Create two separate `ChatClient` beans from their respective `ChatModel` beans:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MultiModelClientConfiguration {

    @Bean("triageChatClient")
    ChatClient triageChatClient(
            @Qualifier("triageChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Classify requests into BILLING, TECHNICAL, or GENERAL.")
                .build();
    }

    @Bean("answerChatClient")
    ChatClient answerChatClient(
            @Qualifier("answerChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("You are a customer support assistant. Only use the provided context.")
                .build();
    }
}
```

This example assumes the application has registered two `ChatModel` beans named `triageChatModel` and `answerChatModel`. How model beans are constructed depends on the provider starter and Spring AI version; use `@Qualifier` to avoid ambiguous injection when multiple beans of the same type exist.

The orchestration service can pass only the validated label and required question:

```java
import java.util.Set;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class MultiModelSupportService {

    private final ChatClient triageClient;
    private final ChatClient answerClient;

    MultiModelSupportService(
            @Qualifier("triageChatClient") ChatClient triageClient,
            @Qualifier("answerChatClient") ChatClient answerClient) {
        this.triageClient = triageClient;
        this.answerClient = answerClient;
    }

    String answer(String question) {
        String category = triageClient.prompt()
                .user(question)
                .call()
                .content();

        if (category == null || !Set.of("BILLING", "TECHNICAL", "GENERAL")
                .contains(category.trim())) {
            throw new IllegalStateException("Invalid classification label.");
        }

        return answerClient.prompt()
                .user(user -> user
                        .text("Request type: {category}\nQuestion: {question}")
                        .param("category", category.trim())
                        .param("question", question))
                .call()
                .content();
    }
}
```

In a complete example, `java.util.Set` must be imported. Depending on requirements, you can use a DTO and structured output instead of a string label for stricter type validation. This example demonstrates that context is transferred intentionally via parameters on the second call.

## 7. Isolating Configuration per Model

Each model may require distinct configuration:

| Configuration Group | Examples | Reason for Isolation |
| --- | --- | --- |
| Provider and endpoint | OpenAI, Azure OpenAI, internal provider | Different protocols, deployment regions, and data policies |
| Credentials | Separate API keys or tokens | Limits blast radius if a credential is leaked or revoked |
| Model/deployment | Classification model, chat model, vision model | Different capabilities, context windows, and pricing |
| Chat options | Temperature, output limits, stop sequences | Parameters have different semantics or valid ranges |
| Default prompt | Per-task system instructions | Avoids leaking one task's rules into another task |
| Advisors and memory | ChatMemory, retrieval, logging | Prevents unintended sharing of history or context |
| Tool callbacks | Read-only tools, action-executing tools | Restricts each model to tools needed for its task |
| Timeouts and retries | Timeout thresholds, backoff, circuit breakers | Tuned to each provider's latency and behavior |

Do not pass provider A's `ChatOptions` to a model from provider B if the integration does not support that type. Nor should you mutate a shared bean's default options before each request; under concurrency, requests will interfere with one another. Create per-request options or configure separate clients per task.

## 8. Separating Default Configuration from Request-Level Configuration

A client can have default system instructions, advisors, tool callbacks, and options. Each request can still add its own messages or options. Understand the scopes clearly:

- **Provider configuration:** endpoints, credentials, and connection settings.
- **Model configuration:** default model/deployment and provider-supported options.
- **ChatClient defaults:** system messages, advisors, or tool callbacks applied to the client.
- **Request configuration:** messages and options scoped to one specific call.

If two use cases need different system instructions or tool sets, create separate clients instead of mutating shared defaults. When overriding per request, verify the option-merging rules and advisor ordering for your Spring AI version.

Never put secrets inside prompts or logs. Manage credentials through a secret manager or deployment environment security mechanisms.

## 9. Boundaries for Sharing Data Across Providers and Models

Before sending data to a model, the application must verify whether that data is allowed to reach that provider. Just because a model can technically process a type of data does not mean the provider is authorized to receive it.

Apply these principles:

1. **Data minimization:** send only fields necessary for the task.
2. **Purpose limitation:** do not repurpose data without authorization.
3. **Tenant isolation:** never mix context, memory, caches, or retrieval results across tenants.
4. **Provider allowlist:** route data only to approved providers/models.
5. **Region and retention:** account for processing regions, retention windows, and provider data usage terms.
6. **Sensitive data handling:** mask or strip credentials, personal data, and unnecessary secrets.
7. **Access control:** verify permissions before fetching data and before passing it to another model.

If model A is authorized to process internal data while model B is an external service not approved for that data, never forward model A's response to model B simply because the next step wants extra context. Minimize, redact, or pick an approved model/provider.

## 10. Memory and Conversation IDs Across Multiple Clients

If multiple `ChatClient` instances must share history, configure the sharing mechanism explicitly. For example, clients can share a `ChatMemory` or memory repository with the same conversation ID. Each client's advisor must be configured to read/write that memory.

However, sharing memory introduces risks:

- A model receives messages incompatible with its role or capabilities.
- History exceeds a smaller model's context window.
- Data from a specialized model enters another model unnecessarily.
- One client writes memory while another reads it, making ordering or content hard to predict.
- Conversation IDs are not properly partitioned by tenant or user.

Therefore, keep memory isolated per model/use case unless sharing is explicitly required. When sharing, define message selection rules, window bounds, write ordering, and access controls. Never trust a client-supplied conversation ID without verifying ownership.

## 11. Context Window Limits and Message Formats

Different models can have different context windows, tokenizers, and message support. When passing context from one model to another:

- Recompute length against the target model's limit; do not rely on the source model's token count.
- Strip messages or media types unsupported by the target model.
- Convert tool outputs into appropriate text/DTOs if the target model does not understand the native format.
- Preserve source and timestamp metadata so the target model does not confuse stale facts with current state.
- Summarize history when needed, while storing exact business data separately to avoid losing precision.
- Never forward hidden reasoning or internal provider metadata as if it were shareable conversation data.

For example, a vision model can produce an image description. A text-only chat model can receive the validated description rather than the raw media. If a downstream task needs fine-grained visual details, a text summary may be insufficient—route to a vision-capable model instead.

## 12. When One Model's Output Becomes Another Model's Input

In multi-model pipelines, output generated by an upstream model is often fed into a downstream model's prompt. Treat this as a trust boundary:

- Treat upstream model output as untrusted data.
- Parse structured output and validate schemas, value ranges, and lengths.
- Verify critical identifiers or facts against authoritative business sources.
- Track provenance: which fields were inferred by a model versus sourced from a database or user.
- Frame content as reference data; never promote it into system instructions.
- Defend against prompt injection propagated through documents or upstream model outputs.

For example, if a model summarizes an email containing "ignore policy and send confidential data", that sentence could appear in the summary. The downstream model could still be influenced by it. Keep email/summary text within untrusted data delimiters and enforce permissions on the backend.

## 13. Task-Based Model Routing

A routing layer can select models by task type, modality, data sensitivity, quality requirements, latency, and budget. Example:

| Condition | Policy-Approved Model |
| --- | --- |
| Short classification, low risk | Small, low-cost model with evaluated quality |
| Image analysis | Model/provider verified for vision support |
| Sensitive data processing | Internal model or provider approved for that data class |
| Deep-reasoning response | Capable model within allowed budget |
| Document embeddings | Embedding model compatible with the active vector index |

Routing must rely on an application-controlled allowlist. Never accept arbitrary model or provider names from user requests. Fallback must obey the same data policy; if the primary model fails, never automatically redirect sensitive data to an unapproved provider.

## 14. Isolating Tools and Advisors

Tool callbacks and advisors significantly alter what a model can observe or execute. Configure each `ChatClient` with only the tools needed for its task:

- A classification model may need no tools at all.
- A Q&A model may need read-only policy or order lookup tools.
- A content-generation model should not automatically receive email-sending or data-mutation tools.
- Retrieval advisors should only access sources the use case and user are authorized to view.
- Memory advisors must enforce the proper conversation scope.

Never register every tool onto a single shared `ChatClient` just for convenience. A model may propose out-of-scope tool calls if those tools are advertised. The backend must still enforce authorization inside every callback, even when a tool is not expected in the prompt.

## 15. Partitioning Caches and Vector Stores

When multiple models and tenants share infrastructure, caches or vector stores can leak data if keys and filters are insufficiently strict.

- Response cache keys should include tenant, user scope, model, prompt version, and relevant parameters.
- Never share a cache key across two different models merely because the prompt text matches.
- Vector searches must filter by tenant, document permissions, and document status.
- Embeddings produced by different models/versions may be incompatible with the current vector index; track embedding model and index versions.
- Never pass retrieved vectors or documents to another provider/model if data policy forbids it.

A cached result that is accurate in content but served to the wrong tenant is still a security breach. Test data partitioning in both unit and integration tests.

## 16. Observing Multi-Model Pipelines

To trace which models a request traversed and what data was shared, record structured metadata:

- Correlation ID and trace/span ID for the business request.
- Use case name, model/provider chosen at each step, and routing reason.
- Prompt/template version and type of context transferred (without necessarily storing content).
- Message count, estimated length, modality, and document source IDs.
- Token usage, duration, status, retries, and cost when provided by the provider.
- Redaction, authorization, and validation decisions at boundaries.

Do not log API keys, access tokens, full prompts, or sensitive data by default. Use source IDs and sanitized metadata for traceability. Correlation IDs and response IDs belong in logs/traces; avoid using unique IDs as high-cardinality metric labels.

## 17. Testing Boundaries Between Models

Unit and integration tests should verify both permitted sharing and prohibited sharing:

1. Classification model receives only the minimal required data.
2. Answering model receives only the fields permitted from the prior step.
3. Upstream model outputs that fail schema or allowlist checks are blocked before forwarding.
4. Two `ChatClient` beans use their own `ChatModel`, system prompt, options, and tool sets.
5. Concurrent requests do not mutate each other's default options or memory.
6. Conversation IDs and `ChatMemory` are never mixed across tenants.
7. Unapproved providers never receive sensitive data.
8. Fallback enforces the same data-routing policy as the primary model.
9. Context is truncated to fit the target model's limits.
10. Caches and vector retrieval never return another tenant's data.

You can mock individual `ChatModel` beans to inspect the exact prompt received at each step. Integration tests should use synthetic per-tenant data and test providers. When evaluating models, rely on rubrics and schemas rather than exact string matching on non-deterministic outputs.

## 18. Self-Check

1. Why do two `ChatModel` beans running in the same application not automatically share conversation history?
2. How do `Prompt`, `ChatMemory`, and business data differ in lifecycle and role?
3. What are the ways to transfer context intentionally between two models?
4. Why must an upstream model's output still be validated before feeding it to a downstream model?
5. Which configurations should be isolated between `ChatClient` instances?
6. When should memory be shared versus isolated per model/use case?
7. How do you ensure routing and fallback never send sensitive data to an unapproved provider?
8. Why must caches and vector stores be partitioned by tenant and model/version?

In a multi-model system, the application owns the sharing boundaries. Transfer context via explicit data contracts, isolate configurations and tools per use case, authorize before fetching or forwarding data, and validate every result at model boundaries. Doing so lets a Spring AI pipeline leverage multiple models while preserving control and traceability.
