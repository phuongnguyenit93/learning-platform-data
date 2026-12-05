# Prerequisites and Learning Sequence for Spring AI Core

Spring AI Core provides abstractions for Spring Boot applications to send messages to AI models, receive answers, process response streams, and convert results into data the application can use. To learn effectively, establish a solid foundation in Java and Spring Boot first, then progress from a simple model invocation to structured prompts, streaming, structured output, multimodality, provider selection, security, and testing.

This lesson defines the prerequisite knowledge, explains the core components, and lays out an ordered hands-on roadmap. The examples use common Spring AI APIs; starter names, configuration properties, and certain capabilities may vary across versions or providers. When creating a project, select a Spring AI version compatible with your Spring Boot version and consult the documentation for that exact version.

## 1. Understanding the Scope of Spring AI Core

Spring AI creates an integration layer between Spring business code and model provider APIs. The application works with Spring AI's shared data types and interfaces; the provider adapter translates requests into the AI service's specific protocol.

```mermaid
flowchart LR
    A[Controller or background task] --> B[Business service]
    B --> C[ChatClient or ChatModel]
    C --> D[Prompt and Messages]
    C --> E[Provider adapter]
    E --> F[AI model API]
    F --> G[ChatResponse or response stream]
    G --> B
    B --> H[Application result]
```

Components to learn by role:

| Component | Role | Key Point to Understand |
|---|---|---|
| `ChatModel` | Model-level interface to send a `Prompt` and receive a `ChatResponse`; typically offers synchronous and streaming calls | This is the abstraction closest to model operations, useful when explicit control over requests and responses is needed |
| `ChatClient` | Application-level fluent API to build prompts, invoke models, and extract content or map results | Keeps service code readable and makes it easy to combine system messages, user messages, and processing steps |
| `Prompt` | Wraps one or more messages along with model-invocation options | A prompt is not just a plain string; message roles and ordering carry meaning |
| `ChatResponse` | Represents the model's response, including generated results and metadata if supplied by the provider | You need to know how to read content, finish status, and resource usage information when available |
| `ChatOptions` | Holds options controlling the call, such as output limits or sampling parameters | Some options are portable, while others depend on the model or provider |

`ChatModel` and `ChatClient` complement each other. `ChatModel` helps you understand the integration boundary and request/response structure. `ChatClient` is usually the convenient starting point for business code. Regardless of which API you use, the final call still depends on the capabilities, configuration, and limits of the chosen model.

## 2. Prerequisites

### 2.1. Java and Data Processing

Learners should be comfortable enough with Java to write a small service on their own and read generic APIs. Topics to review include:

- Classes, interfaces, composition, constructor injection, and package organization.
- Collections, generics, exceptions, `Optional`, lambdas, and the Stream API.
- Records or POJOs, annotations, and representing input/output data.
- JSON serialization/deserialization, especially how Jackson maps JSON to objects.
- HTTP client fundamentals: understanding requests, responses, headers, status codes, timeouts, and connection errors.

Java records are very convenient when modeling DTOs for structured output. However, the fact that a model returns well-formed JSON does not automatically guarantee the data satisfies business rules; the application must still validate fields and values.

### 2.2. Spring Boot

Spring AI is used inside Spring applications, so you should understand:

- Dependency injection, beans, `@Configuration`, `@Bean`, and constructor injection.
- Spring Boot auto-configuration and how starters register beans into the application context.
- Configuration via `application.yml` or `application.properties`, environment variables, and Spring profiles.
- Building REST controllers, services, DTOs, validation, and exception handling.
- Running the application, reading logs, and configuring tests with Spring Boot Test.

Without understanding auto-configuration, learners often mistakenly assume that merely adding a dependency makes every provider work automatically. In practice, you need the right starter, required configuration, and valid credentials for the chosen provider.

### 2.3. HTTP, External Services, and Operations

An AI call usually travels over the network to an external service. You need to know how to handle:

- API keys or authentication mechanisms, HTTPS, and proxy configuration if required by the environment.
- Timeouts, DNS/connection failures, HTTP 4xx and 5xx errors.
- Rate limits, quotas, request size limits, and usage-based costs.
- Distinguishing errors caused by invalid requests, authentication failures, and transient service errors.

This knowledge helps design predictable failure behavior. A request rejected due to missing permissions or malformed input is rarely fixed by retrying repeatedly.

### 2.4. Language Model Fundamentals

You do not need deep machine learning background to start with Spring AI Core, but you must understand these concepts:

- **Tokens and context window:** text is processed in tokens; total input and output content is bounded by the model.
- **Message roles:** system messages set general instructions, user messages carry requests or data, and assistant messages represent model-generated content.
- **Prompts:** how instructions and data are structured strongly affects results.
- **Temperature and sampling:** generation parameters can change answer diversity; setting a low value does not make outputs completely deterministic.
- **Hallucination:** models can produce plausible-sounding information unsupported by data.
- **Structured output:** asking the model to produce structured data, such as JSON; must be parsed and validated before use.
- **Prompt injection:** untrusted input content may attempt to make the model ignore instructions or leak data.

Treat model output as external data requiring validation, just like data received from any other API.

### 2.5. Reactive Programming and Streaming

For synchronous calls using `call()` and reading the entire answer, the Java and Spring Boot fundamentals above suffice. When learning streaming, you should know Reactor and its two common types, `Mono` and `Flux`:

- `Mono` represents zero or one result.
- `Flux` represents a sequence of zero or more items over time.
- Subscribers consume items incrementally; cancelling a subscription stops stream consumption.
- Backpressure and streaming HTTP responses avoid buffering entire results in memory.

Streaming is an extension you can learn after your first synchronous call. Do not start with reactive programming if your immediate goal is simply understanding how to send a prompt and receive a response.

## 3. Preparing Your Learning Environment

Before writing code, choose a compatible set of versions for the JDK, Spring Boot, Spring AI, and build tool. Use the Spring AI BOM when guided by the project's version documentation, avoiding mixing disparate Spring AI module versions. Pick one provider and add its corresponding starter; expand to a second provider only after the basic flow works reliably.

Configure credentials via environment variables or your deployment environment's secret manager. Never put API keys into Git, committed configuration files, logs, or examples shared with others. Maintain separate configurations for local, test, and production; each environment should have appropriate quotas and access permissions.

Before moving on, verify that the application starts, Spring creates the required beans, provider configuration loads properly, and a test request reaches the service. If the connection fails, check dependencies, version compatibility, property names, environment variables, API permissions, and network connectivity in order.

## 4. Recommended Learning Sequence

### Step 1: Call the Model Directly with `ChatModel`

Start with a short prompt and read the content inside `ChatResponse`. The following example illustrates a synchronous flow; imports are omitted:

```java
ChatResponse response = chatModel.call(new Prompt("Explain dependency injection in Spring with a short example."));
String answer = response.getResult().getOutput().getText();
```

At this step, focus on understanding how `Prompt` is sent, how `ChatResponse` is received, and where the assistant content lives inside the response. Try varying the question, observe how the application handles empty responses or exceptions, and inspect metadata when returned by the provider.

Completion goal: write a service that accepts an input string, calls `ChatModel`, and returns the response content; know which requests fail and how errors propagate back to the caller.

### Step 2: Use `ChatClient` in a Spring Service

After understanding the model-level API, move to `ChatClient` to write more readable business code. In Spring Boot configuration, you can build a client from the auto-configured builder:

```java
@Configuration
class AiConfiguration {
    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

A service can use the client as follows:

```java
@Service
class ExplanationService {
    private final ChatClient chatClient;

    ExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String explain(String question) {
        return chatClient.prompt()
                .system("You are an assistant explaining Java concepts clearly and concisely.")
                .user(question)
                .call()
                .content();
    }
}
```

The exact builder and beans supplied may depend on the project's Spring AI configuration. If the project already has a configured `ChatClient`, reuse that configuration instead of creating unnecessary extra clients.

Completion goal: understand the `.prompt()` chain, declaring messages, `.call()`, and retrieving `.content()`; distinguish the client's fluent API from the underlying `ChatModel` interface.

### Step 3: Structure Prompts, Messages, and Templates

Do not mash everything into a single long string. Separate stable instructions from user-supplied data. Use system messages to define the role, scope, and desired format; use user messages to pass specific requests. Set clear boundaries and specify what the model should do when data is missing.

When prompts contain variables, use templates instead of manual string concatenation:

```java
PromptTemplate template = new PromptTemplate(
        "Explain the concept {concept} for a beginner with {style}."
);

Prompt prompt = template.create(Map.of(
        "concept", "dependency injection",
        "style", "a short Java example"
));

ChatResponse response = chatModel.call(prompt);
```

Validate data passed into templates, especially when variables hold user-entered content. Templates enable deliberate variable substitution; they do not automatically eliminate prompt injection or verify content accuracy.

Practice further with conversation history: decide which messages to retain, cap history length, and avoid sending irrelevant prior data. When the context window nears capacity, summarize or selectively prune context.

Completion goal: construct prompts with system messages, user messages, and variables; explain why each part is included in the request.

### Step 4: Tune Model Invocation Options

Once prompts work, learn how to configure options such as temperature, output token limits, and model-supported parameters. Prefer portable options whenever possible; use provider-specific options only when business needs truly require them.

Do not pick parameters by random trial and treat a single output as proof. Create a representative question set, run it multiple times, and evaluate accuracy, consistency, length, latency, and cost. Some models ignore or support the same option differently.

Completion goal: configure appropriate options, identify which options are provider-dependent, and observe their effects across multiple runs.

### Step 5: Receive Streaming Responses

When you want to display answers incrementally, use the streaming API. Example with Reactor:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Explain the lifecycle of a Spring bean stage by stage.")
        .stream()
        .content();
```

`Flux` emits content chunks over time. An emitted piece does not necessarily correspond to a single token; the application should treat it as a data chunk. For web UIs, streams can be forwarded via an appropriate event transport, such as Server-Sent Events, if supported by the application architecture.

Handle client disconnects, streams ending with errors, models emitting no content, and prolonged response times. Do not buffer all chunks in memory if the user needs to see results immediately. If streaming is unnecessary, synchronous calls are simpler.

Completion goal: consume a `Flux`, display chunks in order, and handle stream completion or cancellation.

### Step 6: Map Structured Output

For workflows needing structured data, define a DTO or record and ask the model to return specific fields. Example:

```java
record TicketSummary(String category, String summary, boolean urgent) {}

TicketSummary result = chatClient.prompt()
        .user("Classify the following support request and summarize briefly: " + ticketText)
        .call()
        .entity(TicketSummary.class);
```

Structured output converts responses into objects, but it does not replace validation. After mapping, check required fields, lengths, allowed value sets, and business rules. If parsing fails or results are invalid, return a controlled error or request manual handling; never silently substitute defaults that could corrupt business logic.

Completion goal: map responses into DTOs, validate data, and handle cases where the model returns missing or malformed fields.

### Step 7: Experiment with Multimodal Input

After mastering text, try sending data such as images or other media types supported by your active model and provider. Example illustrating a user message containing an image:

```java
UserMessage message = UserMessage.builder()
        .text("Describe the components visible in this image.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(message));
```

`imageResource` is a Spring `Resource` pointing to an image accepted and validated by the application. Enforce file size limits, verify MIME types, check access permissions, and avoid trusting user-supplied filenames. Not every model or endpoint supports the same media types; verify the provider's capability matrix before implementing.

Completion goal: build messages with media, send them to a compatible model, and handle errors caused by unsupported media formats or capabilities.

### Step 8: Compare and Select a Provider

Only compare providers once the application flow is working. Use the same representative task suite and evaluate against these criteria:

| Criterion | Questions to Check |
|---|---|
| Quality | Are results accurate, complete, and suited to the language/domain? |
| Capabilities | Does the model support streaming, structured output, and required media types? |
| Latency | Do average and high-percentile response times meet requirements? |
| Cost | Do input/output tokens, per-request pricing, and quotas fit projected load? |
| Security and Data | Do processing regions, retention policies, terms, and data-usage rights meet requirements? |
| Operations | Are metrics, usage metadata, rate limits, and error details sufficient for monitoring? |

Spring AI's shared abstractions reduce coupling to specific APIs, yet they do not guarantee identical behavior or features across all providers. Keep provider-specific configuration in explicit profiles or configuration classes, and re-test prompts and outputs whenever switching models.

Completion goal: select a provider using measurable criteria, document provider-dependent features, and switch configurations cleanly in a test environment.

### Step 9: Error Handling, Security, and Resource Limits

Design failure flows before releasing AI features to production:

- Set timeouts for external calls and return helpful messages when services are slow or unavailable.
- Distinguish authentication errors, invalid requests, quota/rate limits, transient errors, and internal errors.
- Retry only appropriate transient errors; limit attempts, use backoff, and avoid duplicate requests that inflate costs.
- Enforce size limits on prompts, media files, conversation history, and streaming duration.
- Treat outputs as untrusted data: validate, encode on display, and never directly execute model-generated commands.
- Never put API keys, passwords, sensitive data, or unnecessary information into prompts.
- Treat user content and retrieved documents as untrusted data; design so prompt injection cannot grant privileges or bypass application access controls.
- Log selectively. Prefer correlation IDs, model, duration, status, error codes, and usage metadata; mask or strip sensitive content.

Models only propose or generate content. Impactful decisions such as granting permissions, processing payments, deleting data, or changing critical state must be verified by application-controlled rules and authorization.

Completion goal: enforce timeouts, error classification, retry limits, output validation, and secret/data protection along the request path.

### Step 10: Testing and Observing Non-Deterministic Outputs

Do not write unit tests that depend on the model returning an exact sentence verbatim. Outputs can vary by model, version, parameters, context data, and call timing.

Divide testing into layers:

1. **Unit tests:** replace `ChatModel` or the wrapper layer with fakes/mocks to verify the service builds prompts properly, passes the right data, and handles responses/errors.
2. **Mapping and validation tests:** use sample JSON to test DTOs, required fields, bounds, and business rules without calling any provider.
3. **Integration tests:** run separately under a dedicated profile or test group configured with a real provider; use small requests, control quotas, and exclude them from running by default in every build.
4. **Evaluation tests:** use a representative input set and scoring criteria such as accuracy, coverage, formatting, and safety. Allow evaluation thresholds instead of exact full-answer matching.

Monitor model/provider, latency, errors, token counts or usage metadata if available, the rate of results needing human review, and costs. Store prompt versions alongside model configurations so you can explain why results changed. If sample requests/responses must be stored for evaluation, strip sensitive data and follow the system's retention policy.

Completion goal: unit tests run offline without network access, integration tests are isolated, and a representative evaluation suite exists to detect quality regressions.

## 5. End-to-End Practice Exercise Along the Roadmap

A good exercise is building a customer support request summarization service. Implement it incrementally:

1. Create an endpoint receiving ticket content and using `ChatModel` to answer a simple question.
2. Refactor the service to `ChatClient`; separate the system message from ticket data.
3. Use a template to parameterize language, length, and summarization goal.
4. Map the result to `TicketSummary` containing issue category, summary, and a flag for staff review; validate the fields.
5. Add streaming for a progress view if the user experience requires incremental feedback.
6. Test an attached image with a media-capable provider; validate file size and type before sending.
7. Configure timeouts, handle rate limits, protect API keys, and limit data placed in prompts.
8. Write unit tests with a fake model, validation tests with sample JSON, and an optional integration test against a real provider.

The exercise is complete when the service handles valid inputs, safely rejects or handles invalid inputs, returns controlled errors during provider outages, and never uses unvalidated output directly to mutate business data.

## 6. Self-Assessment Checklist Before Advanced Topics

- [ ] I can create a Spring service and inject beans via constructors.
- [ ] I understand starters, auto-configuration, profiles, and loading environment variables.
- [ ] I can explain the differences between `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`.
- [ ] I have called a model synchronously and handled responses and exceptions.
- [ ] I know how to separate system messages, user messages, and variables in prompt templates.
- [ ] I understand `Flux` well enough to consume and cancel streams.
- [ ] I can map structured output and validate DTOs.
- [ ] I know how to check model/provider media capabilities before sending multimodal data.
- [ ] I know how to protect secrets, bound requests, and treat model outputs as data requiring verification.
- [ ] I have network-free unit tests and know how to evaluate non-deterministic results using criteria.

If any item is not yet met, revisit the corresponding step before adding more features. Once the foundation is solid, you can advance to extended Spring AI topics such as tool/function calling, retrieval-augmented generation, memory, and deep observability integration.
