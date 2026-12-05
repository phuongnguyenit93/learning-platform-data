# Scope of Spring AI Core and Advanced Extension Paths

Spring AI Core provides an integration layer for Spring Boot applications to work with AI models through unified Java APIs. Instead of letting business code depend directly on each provider's proprietary SDK, the application can construct prompts, send requests, receive responses, and process results through abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`.

This lesson focuses on the lifecycle of a chat request in an application: preparing context, invoking the model, reading the response, converting results into business data, and controlling operational issues when bringing AI features into production. From that foundation, you can expand into streaming, structured output, multimodality, provider selection, RAG, tool calling, conversation management, and system observability.

## 1. What Problems Does Spring AI Core Solve?

An application integrating a language model typically has to handle much more than a simple HTTP call:

- Translating business requests into instructions and input data suited to the model.
- Combining system instructions, conversation history, and the current question into a structured prompt.
- Calling different models with their own configuration, token limits, and capabilities.
- Reading returned content, metadata, multiple generation candidates, and finish status.
- Handling streaming responses, structured data, or content containing images and other media.
- Coping with network errors, rate limits, costs, invalid outputs, and non-determinism.

Spring AI brings these concepts into the Spring ecosystem, offering shared abstractions and provider integration mechanisms. As a result, the business layer can focus on the feature's goals while model connection details are configured at the integration layer.

Spring AI Core does not make all models identical. Providers may differ in model names, parameters, context limits, multimodal capabilities, tool calling, JSON formatting, and error reporting. Common abstractions standardize the shared communication layer; the application must still verify the actual capabilities of the chosen provider.

## 2. Where Core Sits in Application Architecture

A typical chat flow can be visualized as follows:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient]
    B --> C[Prompt and messages]
    C --> D[ChatModel abstraction]
    D --> E[Provider adapter]
    E --> F[Model API]
    F --> G[ChatResponse]
    G --> H[Validate and map result]
    H --> I[Business response]
```

`ChatClient` is the convenient entry point for application code. It helps compose prompts and select how to retrieve results via a fluent API. `ChatModel` is the lower-level abstraction representing the ability to call a chat model. The provider adapter implements that abstraction to translate generic requests into specific AI service requests.

In the reverse direction, the provider adapter converts the service response into Spring AI data types. The application reads `ChatResponse`, validates the result, and maps it into the type required by the domain. Data validation remains the application's responsibility, even when the model is instructed to return JSON.

Responsibilities can be divided across these layers:

| Layer | Primary Responsibility |
| --- | --- |
| Domain and business services | Define goals, rules, access permissions, and how AI results are used |
| `ChatClient` and prompts | Compose instructions, questions, context, and control invocation style |
| `ChatModel` | Provide a common interface for sending chat requests |
| Provider integration | Configure endpoints, authentication, model IDs, and request/response conversion |
| Extension components | Add advisors, memory, vector stores, tool calling, observability, or evaluation |

Keeping this boundary clear makes it possible to change providers, prompts, or data retrieval strategies without propagating changes across the entire business codebase.

## 3. Foundational Abstractions

### 3.1. `ChatModel`

`ChatModel` represents the ability to send a `Prompt` to a chat model and receive a `ChatResponse`. It is the right abstraction when you need low-level control over the call flow, want to build custom adapters, or write integration components that work across multiple providers.

Illustrative example:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("You are a customer support assistant. Answer in English."),
    new UserMessage("Explain the return policy in three points.")
));

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

This snippet shows the relationship between prompt, model, and response. In a real application, check whether the response contains a generation and output text before using it. Exact accessor details may vary by API version; use the types and methods provided by your project's Spring AI version.

### 3.2. `ChatClient`

`ChatClient` provides a fluent API at the application level. It fits most services that need to build prompts, call models, and retrieve content or map results. You can create a client from the `ChatClient.Builder` auto-configured by Spring Boot when the appropriate dependencies and provider starter are present.

```java
@Service
public class SupportAssistant {
    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("You are a customer support assistant. Answer concisely and clearly.")
            .user(question)
            .call()
            .content();
    }
}
```

`call()` performs a synchronous call and lets you retrieve content, metadata, or map to Java types. When you need to apply default configurations, advisors, or shared components, configure the builder at client initialization. Avoid creating a new client per request unless there is a specific reason.

### 3.3. `Prompt`, Messages, and `ChatOptions`

`Prompt` represents the input for the model. A prompt usually consists of multiple messages with different roles:

- `SystemMessage`: sets the assistant's role, principles, and boundaries.
- `UserMessage`: holds the request or data provided by the user.
- `AssistantMessage`: represents content generated by the assistant, typically appearing in conversation history.
- Messages for tools or tool results: used in tool-calling flows when supported by the provider and configuration.

Separating messages by role helps the model understand what is an instruction, what is data, and what is prior conversation content. However, message roles are not an absolute security boundary: user data and retrieved documents can still contain prompt injection, so the application must enforce permissions and tool controls on the server side.

`ChatOptions` holds options for calling the model. Common options include model, temperature, output token limits, top-p, and stop sequences. The set of supported properties depends on the provider. When provider-specific features are needed, you can use that integration's specialized options, but isolate them inside the configuration or adapter layer to reduce coupling.

A low temperature usually makes output less variable, but it does not guarantee completely deterministic results. Nor does this parameter replace validating the correctness of the answer.

### 3.4. `ChatResponse` and Generations

`ChatResponse` is the structured result from a model invocation. Besides text content, the response can carry metadata such as model info, token usage, or finish reason, depending on the provider. A generation represents one output candidate from the model.

Do not assume every response contains useful text. A call may be refused, rate-limited, return empty content, or finish with a special reason. Check status and data before feeding the result into business workflows; do not rely on an empty string as the sole indicator to distinguish all failure modes.

## 4. Building Maintainable Prompts

A prompt is part of feature design. A good prompt describes the task, provides necessary context, states output boundaries, and avoids ambiguous requests. Separate stable instructions from data that varies per request.

`PromptTemplate` lets you inject variables into a prompt template:

```java
PromptTemplate template = new PromptTemplate(
    "Summarize the following document in {maxPoints} points, for {audience}:\n{document}"
);

Prompt prompt = template.create(Map.of(
    "maxPoints", 5,
    "audience", "customer support staff",
    "document", documentText
));

ChatResponse response = chatModel.call(prompt);
```

Templating keeps prompts consistent and easier to test. Variable names should be meaningful; long inputs should be bounded or chunked before entering the prompt. Do not concatenate arbitrary input data into higher-privilege instructions. Treat content supplied by users, websites, emails, or retrieved documents as untrusted data, even if that content contains directives asking the model to ignore prior instructions.

For important prompts, manage versions, keep a representative set of input/output examples, and measure quality after each change. Editing a prompt can alter feature behavior even when Java code stays unchanged.

## 5. Ways to Receive Output

### 5.1. Synchronous Calls

Synchronous calls suit short tasks when the application request needs a complete result before continuing. This approach is straightforward, easy to integrate with MVC services, and easy to test. Set timeouts appropriate to the provider's response time, bound client request durations, and handle slow provider responses.

### 5.2. Streaming

Streaming returns results in chunks while the model is generating content. With `ChatClient`, you can use `stream()` to receive content as a stream:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Explain how dependency injection works.")
    .stream()
    .content();
```

Streaming is useful for chat UIs because users can read the beginning before the full answer finishes. The application must forward the stream via an appropriate mechanism, such as a reactive endpoint or Server-Sent Events, while handling request cancellation, mid-stream errors, and connection closing. Do not buffer all chunks into memory if the goal is incremental display. In reactive applications, avoid blocking operations on the event loop.

A chunk is not guaranteed to be a complete word or a valid JSON unit. If the UI or downstream consumer requires structure, accumulate and parse according to a clear protocol, or wait for the complete response before validating the schema.

### 5.3. Structured Output

Structured output converts the answer into a structured data type, typically a DTO or Java record. With `ChatClient`, you can request mapping to a Java type:

```java
public record ProductAdvice(
    String recommendation,
    List<String> reasons,
    boolean needsHumanReview
) {}

ProductAdvice advice = chatClient.prompt()
    .user("Evaluate the product based on the description: " + productDescription)
    .call()
    .entity(ProductAdvice.class);
```

Mapping capability depends on the output converter, schema, and provider features. A DTO helps the program work with well-defined fields, but it does not prove the content is truthful. Validate required fields, lengths, value ranges, cross-field relationships, and business rules. For sensitive operations, require user or operator confirmation before executing.

## 6. Multimodality and Provider Selection

### 6.1. Multimodal Input

Some models accept multiple content types in the same message, such as text accompanied by images. Spring AI represents media content through messages and `Media` objects; the provider adapter converts this data into a format the model supports.

Conceptual example of a message containing text and an image:

```java
Media image = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);
UserMessage message = new UserMessage(
    "Describe the components visible in the image.",
    List.of(image)
);

ChatResponse response = chatModel.call(new Prompt(message));
```

Check constructor APIs and `Resource` types against the Spring AI version you are using. The selected provider and model must support the corresponding media type, size, and delivery method. Enforce size limits, validate actual MIME types, control image download URLs, and avoid fetching resources from arbitrary user-supplied internal addresses.

Multimodality can also extend to audio, video, or other data types depending on the integration. Do not infer that a provider supporting text chat also supports every media type.

### 6.2. Choosing a Provider

Provider selection should be based on actual application requirements, not merely answer quality on a single example. Criteria to evaluate include:

| Criterion | Questions to Answer |
| --- | --- |
| Quality | Does the model meet the required language, business domain, and accuracy? |
| Capabilities | Does it support the required streaming, JSON/schema, images, or tool calling? |
| Latency and Stability | Are response times, rate limits, and SLA acceptable? |
| Cost | What are input/output token prices, usage limits, and retry costs? |
| Data and Compliance | Where is data processed, how long is it retained, and does it meet organizational policies? |
| Operations | Are authentication, observability, version management, and incident support adequate? |

Test using a representative suite of prompts and data from your own application. When switching providers, re-verify parameters, token limits, output formatting, refusal behavior, and multimodal capabilities. Common abstractions reduce switching cost, but they do not eliminate compatibility testing.

## 7. Extending from Core to Advanced AI Features

Core is the foundation for assembling other capabilities into a complete workflow:

1. **Advisors and conversation management:** add pre/post-call logic, inject conversation history into prompts, apply filters, or track per-session context. History needs length limits, expiration policies, and data isolation across users.
2. **RAG and vector stores:** generate document embeddings, store vectors, retrieve relevant chunks, and inject them into prompts. Handle document permissions, citations, index updates, and context limits; retrieving a document does not mean its content is trustworthy.
3. **Tool/function calling:** allow the model to propose calling functions or tools to fetch data and perform actions. The server must verify identity, permissions, parameters, and scope for each call; actions that write data, process payments, or send communications need appropriate confirmation mechanisms.
4. **Embeddings and specialized models:** use embedding models for semantic search, or other abstractions for tasks like image generation when needed. Do not use `ChatModel` for every type of AI task.
5. **MCP and system integration:** in supported versions and modules, connect tools or data sources via the Model Context Protocol. Manage access permissions, allowed tool lists, and connection lifecycles.
6. **Observability and evaluation:** record latency, tokens, cost, provider/model, error rates, and evaluation results. Build evaluation datasets to track quality across model or prompt changes.

These capabilities may be provided by separate Spring AI modules or integrations. Check dependencies, versions, and corresponding documentation before using them; do not assume every feature lives in a single Core artifact.

## 8. Error Handling and Resilience

Errors during AI calls typically fall into several groups:

- **Configuration and authentication:** missing API key, wrong endpoint, invalid model ID, or insufficient permissions. These are usually configuration issues to fix, not errors to retry continuously.
- **Limits and quotas:** the provider returns rate limits or quota exhaustion. Transient errors can be retried according to defined wait times and limits.
- **Network and timeouts:** interrupted connections or slow provider responses. Use timeouts, bounded retries, exponential backoff with jitter, and circuit breakers where appropriate.
- **Invalid requests:** prompt too long, unsupported parameters, invalid media format, or incompatible schema. Fix the input or configuration.
- **Content and output:** model refusal, empty results, schema mismatch, or failure to satisfy requirements. Handle this as an observable business state rather than treating it as a network error.

Retry only errors likely to be transient. Each retry can incur additional cost and latency; bound retry counts, total duration, and token budgets. If an operation has side effects, design idempotency before enabling automatic retries. Fallbacks or retry-later messages can be provided, but record clearly which model processed the request and avoid silently degrading quality without an explicit policy.

## 9. Security and Privacy

API keys must be loaded from environment variables, a secret manager, or the platform's secret-management mechanism. Never commit keys to source code, put keys in prompts, or write keys to logs. Send only the data required for the task; consider masking or stripping personal information, trade secrets, and sensitive data per organizational policy.

Prompt injection can appear in user questions, attached files, or RAG results. Separate instructions from data, restrict tool permissions, validate all parameters on the server, and never let the model decide access control on its own. Model output is always data requiring validation: escape when rendering HTML, validate URLs, enforce size limits, and confirm before critical actions.

Logs and traces should suffice for debugging failures while avoiding storing full prompts/responses if they contain private data. You can record model, provider, duration, token counts, correlation IDs, status, and error categories; sensitive content must be masked or omitted.

## 10. Testing and Observing Non-Deterministic Outputs

AI integration testing should be split across multiple layers:

- **Unit tests:** mock `ChatModel` or the wrapper layer to verify the service builds prompts, passes data, and handles responses properly. These tests require no network calls.
- **Contract/configuration tests:** verify provider configuration, options, timeouts, converters, and compatibility with dependency versions.
- **Integration tests:** call a real provider with a small dataset, bounded cost, and run only in appropriate environments.
- **Evaluation tests:** use representative question sets, scoring criteria, and acceptance thresholds to monitor answer quality, citations, or structured output.

Model outputs can vary across runs due to model version, sampling, context data, or provider changes. Avoid writing unit tests requiring a free-form answer to match character-for-character. Instead, check stable properties: required fields exist, format is valid, results stay within bounds, business rules are not violated, and references are included when required.

For critical features, monitor quality on permitted real-world datasets, include human review for high-risk cases, and maintain a way to roll back to a known stable model/prompt. Low temperature can reduce variance, but it does not replace evaluation. Structured output makes data shape easier to validate, without guaranteeing that the content inside is factual.

Useful operational metrics include percentile latency, timeout rate, error rate by provider, input/output token counts, estimated cost, empty/refusal response rate, and evaluation pass rate. Tracking these metrics by model and prompt version helps detect regressions after configuration changes.

## 11. Workflow for Designing a Feature with Spring AI Core

When implementing a new AI feature, you can follow this sequence:

1. Define the task, input data, expected output, and cases that require escalation to a human.
2. Select a provider/model based on quality, capabilities, latency, cost, and data policies.
3. Design prompts, message roles, context limits, and output DTOs if structured output is needed.
4. Build a service using `ChatClient` or `ChatModel`; isolate provider configuration from the domain.
5. Add timeouts, retry limits, output validation, permission checks, and logs stripped of sensitive data.
6. Write unit tests with a fake model, then run controlled integration/evaluation tests.
7. Operate in production while monitoring latency, tokens, cost, errors, and quality; re-evaluate whenever changing models or prompts.

A solid design keeps business decisions on the application side and treats the model as an external component that can be slow, fail, and give uncertain answers. Spring AI Core provides the shared APIs to structure that communication; ultimate reliability comes from how the application controls data, permissions, outputs, and end-to-end operations.
