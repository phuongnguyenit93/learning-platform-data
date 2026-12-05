# What is Spring AI and What Problems Does It Solve in Java Applications?

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of Spring AI in a Java application using Spring Boot.
- Identify the relationship between `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`.
- Describe how to send requests to a model, use prompt templates, receive streaming results, and convert output into Java data structures.
- Recognize the factors to consider when choosing a model provider, handling errors, protecting data, and testing AI results.

## The Problem: Bringing AI Models into Java Applications

A Spring Boot application may need many capabilities powered by AI models: answering customer questions, summarizing content, classifying support requests, extracting information from documents, or analyzing images. The application typically has to send data to a model service, receive a response, and combine that response with existing business logic.

If each provider is integrated manually, the business source code will have to know details about HTTP endpoints, authentication mechanisms, request and response formats, model-specific parameters, as well as error handling. When switching providers or models, many parts of the application may need to change. Concerns such as prompt management, streaming, converting JSON into Java objects, and collecting usage metrics also tend to be implemented in a fragmented way.

Spring AI provides a Spring-style integration layer so Java applications can work with AI models through consistent APIs. Instead of letting business logic depend directly on a specific provider's protocol, the application can use Spring AI abstractions, configure the appropriate provider, and focus on input data, business rules, and how results are used.

Spring AI is an integration framework, not an AI model, nor does it train models itself. Generating answers is still performed by the model provided by a vendor or deployment system. Spring AI helps the application connect to and use that model within the Spring ecosystem.

## What Problems Does Spring AI Solve?

Spring AI addresses several common needs when building AI features:

1. **Standardizing how models are called:** the application works with abstractions such as `ChatModel`, rather than writing custom HTTP clients for each API.
2. **Organizing conversations and instructions:** `Prompt` represents the content sent to the model; messages can carry system, user, or assistant roles.
3. **Simplifying business code:** `ChatClient` provides a fluent API to construct requests, invoke the model, and retrieve response content.
4. **Managing parameterized prompts:** prompt templates help reuse instructions and inject input data in a controlled manner.
5. **Supporting multiple response styles:** results can be received synchronously, via streaming, or mapped to Java data structures.
6. **Connecting to multiple model types:** common abstractions help applications integrate different providers, within the scope of features supported by each provider.
7. **Bringing AI features into the Spring development workflow:** configuration, dependency injection, testing, and configuration management can work alongside existing Spring Boot application structures.

Spring AI does not make every model equivalent. Each provider still has its own limits, features, pricing, latency, and parameter interpretations. Abstractions help reduce protocol coupling, while choosing a model and verifying behavior remain the development team's responsibility.

## Where Spring AI Fits in Application Architecture

A basic processing flow typically looks like this:

```mermaid
flowchart LR
    A[Client or user] --> B[REST Controller]
    B --> C[Business Service]
    C --> D[ChatClient or ChatModel]
    D --> E[Spring AI provider adapter]
    E --> F[AI Model Provider]
    F --> E --> D
    D --> C --> B --> A
```

The Controller receives the request and validates data at the API level. The Service applies business rules, prepares the necessary context, and invokes Spring AI. The provider adapter translates the request into the corresponding protocol, sends it to the model, and converts the response back into a form the application can process.

Model calls should be kept inside a dedicated service or component. This organization keeps the controller unaware of provider details while creating a central point to apply timeouts, input limits, safe logging, result validation, and error handling.

## The Four Foundational Abstractions

| Component | Role | When to Pay Attention |
|---|---|---|
| `ChatModel` | Low-level API to send a `Prompt` to a conversational model and receive a `ChatResponse`. | When you need to work directly with prompts, responses, or model APIs. |
| `ChatClient` | High-level fluent API built on top of `ChatModel`, making calls readable and easy to integrate into services. | When writing business code that calls models regularly. |
| `Prompt` | Represents the input sent to the model, typically consisting of one or more messages and model call options. | When you need control over roles, conversation content, or request parameters. |
| `ChatResponse` | Represents the response from the model, containing generated content and metadata if supplied by the provider. | When you need to read results, usage information, or completion status. |

### `ChatModel`: The Gateway to Calling Models

`ChatModel` defines how an application sends a prompt to a chat model. Spring AI provides implementations corresponding to supported providers. Code calling `ChatModel` can remain relatively stable when the provider changes, provided the required features have matching abstractions.

Direct call example:

```java
Prompt prompt = new Prompt(
    new UserMessage("Explain dependency injection in Spring.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

This is a direct approach and is useful when working with `Prompt` or `ChatResponse`. In typical services, `ChatClient` generally makes the code easier to read.

### `ChatClient`: A Convenient API for Business Logic

`ChatClient` provides a fluent way to compose system messages, user messages, parameters, options, and result-retrieval operations. A bean can be created from `ChatModel` for reuse across services.

```java
@Configuration
class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

A service can use that bean as follows:

```java
@Service
class SpringAiExplanationService {

    private final ChatClient chatClient;

    SpringAiExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String explain(String question) {
        return chatClient.prompt()
            .system("You are a Java technical assistant. Answer in English, clearly and with examples.")
            .user(question)
            .call()
            .content();
    }
}
```

`call()` performs a synchronous invocation. `content()` extracts the text content, which is convenient when only the answer string is needed. If metadata or more information about the result is required, keep and process the response object instead of extracting only the string.

### `Prompt`: Structured Input

A prompt is not just a plain string of text. It can contain multiple messages with different roles:

- **System message:** sets the model's role, goal, and desired behavioral boundaries.
- **User message:** contains the question or data provided by the user.
- **Assistant message:** represents previous content generated by the assistant in a multi-turn conversation.

Separating roles helps organize context clearly. However, a system message is not an authorization mechanism or a security boundary. The application must still perform access control checks and validate data on the server side.

### `ChatResponse`: Output and Metadata

`ChatResponse` contains the generated results (generations) and metadata returned by the provider, if available. A generation typically holds the message produced by the assistant. Metadata may provide information such as the model, token usage, or finish reason, depending on the implementation and provider.

Do not assume every provider returns the exact same complete metadata. When measuring costs or setting usage limits, verify the actual data from the deployed provider and handle cases where metadata is absent.

## Getting Started with Spring Boot Integration

Add the Spring AI BOM dependency and the starter corresponding to the provider. The example below illustrates a Maven configuration when using an OpenAI provider; the BOM version must be compatible with the project's Spring Boot and Spring AI versions.

```xml
<properties>
    <spring-ai.version><!-- compatible Spring AI version --></spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Starter names and configuration structures may change across version lines. Refer to the documentation for the exact release you choose and keep Spring AI dependencies aligned under a single BOM to avoid version mismatches.

Do not hardcode API keys directly in source code or committed configuration files. Configuration examples can reference environment variables:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
```

Property names depend on the starter/provider and the Spring AI version. The `OPENAI_API_KEY` variable should be supplied via the deployment environment or a secret manager. The chosen model must also be supported by the provider for the current account.

Once the starter is configured, Spring Boot can create the corresponding `ChatModel`. The application injects that bean into the `ChatClient` configuration as shown above. If multiple `ChatModel` beans exist, specify the bean explicitly with `@Qualifier` or configure separate beans to avoid relying on implicit selection.

## Prompt Templates and Dynamic Data

In real applications, prompts often combine fixed instructions with data that varies per request. Manual string concatenation is hard to read, hard to test, and difficult to manage when prompts grow long. `PromptTemplate` lets you declare variables and pass values when creating the prompt.

```java
PromptTemplate template = new PromptTemplate("""
    You are an assistant supporting Java programming.
    Explain the topic {topic} for a reader at {level} level.
    Answer in English and provide a short example.
    """);

Prompt prompt = template.create(Map.of(
    "topic", "Spring dependency injection",
    "level", "beginner"
));

ChatResponse response = chatModel.call(prompt);
String explanation = response.getResult().getOutput().getText();
```

With `ChatClient`, parameters can be passed directly in the user message:

```java
String answer = chatClient.prompt()
    .system("You are a technical assistant. Do not fabricate information if data is missing.")
    .user(user -> user
        .text("Explain {topic} with an example in {language}.")
        .param("topic", "Spring AI ChatClient")
        .param("language", "Java"))
    .call()
    .content();
```

Keep prompt templates in a place where they can be reviewed and tested. Use clear variable names, validate input data before passing it into the prompt, and avoid sending unnecessary secrets or personal data to the provider. Data injected into a template remains untrusted data; it must never be treated as instructions capable of overriding application rules.

## Streaming: Receiving Results Incrementally

With a synchronous call, users often have to wait until the model finishes generating the entire answer. Streaming allows the application to receive pieces of content as the model generates them, enabling the UI to show progress earlier.

```java
Flux<String> answerParts = chatClient.prompt()
    .system("Answer concisely in English.")
    .user("What is the role of Spring AI ChatModel?")
    .stream()
    .content();
```

`Flux<String>` is a reactive type from Project Reactor. This stream can be returned through a streaming-capable endpoint or forwarded to an appropriate communication layer in the application. When designing the endpoint, account for client disconnects, subscription cancellation, backpressure, timeouts, and response-generation time limits. Do not collect all parts into a single string if the goal of the feature is to display content as soon as it arrives.

Streaming also does not mean that individual content chunks are complete or safe to use. If the application renders HTML, executes commands, or updates data based on the response, validate and process the content according to business rules before performing any action.

## Structured Output: Converting Results into Java Data

Many business workflows need data with well-defined fields rather than a free-form paragraph. For example, a customer support system may need the request category, urgency level, and a list of next actions. Spring AI supports converting model output into Java types using converters and `ChatClient`'s entity API.

```java
public record TicketSummary(
    String category,
    String urgency,
    String summary,
    List<String> suggestedActions
) {}
```

```java
TicketSummary summary = chatClient.prompt()
    .system("Analyze the support request. Only provide values matching the requested fields.")
    .user("Classify the following request: Customer cannot log in after changing password.")
    .call()
    .entity(TicketSummary.class);
```

Structured output capability depends on the converter, model, and provider. In some cases, Spring AI supplies formatting instructions to the model and then converts the returned text into a Java type. This is not a guarantee that the model will always produce valid data.

After conversion, the application still needs to:

- Validate required fields, lengths, data types, and allowed values.
- Handle missing fields, malformed formatting, or conversion failures.
- Apply business validation, such as only accepting `urgency` in `LOW`, `MEDIUM`, or `HIGH`.
- Avoid using model output as the sole basis for sensitive actions such as issuing refunds, locking accounts, or granting permissions.

Treat model-generated data like input from an external system: it must be parsed, validated, and authorized before use.

## Multimodal: Working with Text and Images

Some models accept multiple data types in the same request, such as text accompanied by images. Spring AI represents media content through messages and `Media`. The following example sends an image from the classpath to ask the model to extract receipt details:

```java
Resource image = new ClassPathResource("images/receipt.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);

UserMessage userMessage = new UserMessage(
    "Read the invoice date and total amount shown in the image.",
    List.of(media)
);

ChatResponse response = chatModel.call(new Prompt(userMessage));
String result = response.getResult().getOutput().getText();
```

The main imports in this example come from Spring AI and Spring Framework: `Media`, `UserMessage`, `Prompt`, `Resource`, `ClassPathResource`, and `MimeTypeUtils`.

Not every model supports the same media types or size limits. Before implementation, check the modalities supported by the model, MIME types, payload limits, resolution, cost, and the provider's data retention policy. For user-uploaded files, the application must verify the actual file type and size, enforce storage limits, and avoid trusting client-supplied file extensions.

## Choosing a Provider and Model

Spring AI can connect to cloud providers or models deployed in private infrastructure, depending on the integration list of the version in use. When choosing, evaluate against the actual requirements of the feature:

| Criterion | Questions to Answer |
|---|---|
| Quality | Does the model meet the desired language, domain, and accuracy requirements? |
| Features | Does it support the required streaming, structured output, images, or tool calling? |
| Context | Is the context window limit sufficient for the prompt and business data? |
| Latency and Availability | Are response times, rate limits, and resilience acceptable? |
| Cost | What are the input, output, and media prices, and what is the expected usage? |
| Privacy | Where is data processed, how long is it stored, and is it used to improve the service? |
| Operations | Can you track usage, manage quotas, switch models, and troubleshoot incidents? |

The `ChatModel` abstraction helps reduce changes at the model-invocation layer, but it does not eliminate behavioral differences. The same prompt can produce different results across two models. Options such as temperature, token limits, output formatting, and media support may also differ.

If the application uses multiple providers, configure each bean with a clear name and inject the right bean into the service that needs it. A fallback mechanism can be built, but you should only switch providers when data policies, processing regions, costs, and compatibility permit. Fallbacks must also limit retry attempts to avoid doubling costs or extending wait times.

## Error Handling and Resource Limits

A model call is a call to an external service, so it can encounter network errors, timeouts, authentication failures, quota exhaustion, rate limits, unavailable models, or malformed responses. The application needs to translate those failures into predictable behavior for users.

One approach is to wrap the call inside a service, log technical errors at an appropriate level, and throw a domain-specific exception. The API layer can use `@ControllerAdvice` to convert that exception into an HTTP status and a safe message.

```java
@Service
class AiSummaryService {

    private final ChatClient chatClient;

    AiSummaryService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String summarize(String text) {
        try {
            return chatClient.prompt()
                .system("Summarize the content in English, keeping the main points.")
                .user(text)
                .call()
                .content();
        } catch (RuntimeException ex) {
            // Log with sensitive data stripped and translate to a business exception.
            throw new AiProviderUnavailableException("Unable to generate summary at this time", ex);
        }
    }
}
```

This snippet illustrates where to place the error-handling boundary; specific exceptions and classification strategies should be adapted to the provider, version, and application conventions. Do not return verbatim provider errors, request headers, or credentials to the client.

Some operational principles:

- Set connection and overall operation timeouts; timeouts must align with the user experience.
- Only retry transient errors such as certain network failures or rate limits. Use bounded backoff with jitter; do not retry authentication errors or invalid input data.
- Limit prompt size, output token counts, concurrent requests, and per-user or per-tenant quotas.
- Distinguish provider errors, data-conversion errors, and business errors to choose the appropriate handling strategy.
- For streaming, handle client disconnects and cancel ongoing work whenever possible.
- Consider a circuit breaker or fallback when supported by operational evidence, while avoiding retry loops across multiple layers.

## Security and Privacy

AI integration creates an additional data flow leaving the application. Data sent to a provider may contain user content, internal information, or personal data. Therefore, security must be designed alongside the feature.

**Protect credentials:** retrieve API keys from environment variables or a secret manager; restrict key permissions, rotate them as needed, and never put keys in repositories, logs, or API responses.

**Minimize outgoing data:** send only the context necessary for the task. Strip or mask identifiers and secrets if the model does not need them. Verify the provider's retention policy, processing region, and data-usage terms before selecting a service.

**Treat prompts and outputs as untrusted data:** users may inject instructions designed to make the model ignore original rules or reveal data in the context. Separate instructions from data, restrict context sources, validate outputs, and never rely on prompts to enforce authorization. If tools or data-mutating actions exist, the server must independently verify identity, permissions, and parameters before executing them.

**Validate outputs:** do not pass model content directly into SQL, shell commands, HTML, or business commands. Escape on display, validate structure, enforce length limits, and require user confirmation for high-impact actions.

**Log selectively:** request ID, provider, model, processing duration, token counts, and error types can be logged for operational observability. Avoid logging full prompts, responses, API keys, or personal data without clear justification and a defined retention policy.

## Testing and Model Non-Determinism

AI model outputs are non-deterministic. The same prompt can produce different answers due to sampling, model versions, provider-side changes, context ordering, or minor variations in input data. Setting a low `temperature` can reduce variance in some models, but does not guarantee identical results.

Therefore, testing a Spring AI application should be split into multiple layers:

1. **Business logic unit tests:** replace `ChatModel` or the AI-calling component with a mock/fake to verify how the service builds prompts, handles results, and reacts to exceptions. These tests do not need to call a real service.
2. **Prompt template tests:** verify that required variables are passed completely, data is bounded, and the prompt contains the right context.
3. **Structured conversion tests:** supply valid, missing-field, or wrong-type sample outputs to verify converters and validation.
4. **Integration tests:** call a real provider in a dedicated environment with quotas and test data; do not run implicitly as part of every unit test suite.
5. **Quality evaluation:** use a representative scenario suite, clear scoring criteria, and periodic checks when changing prompts or models.

For example, instead of requiring an answer to match character-for-character, check more stable properties:

- Can the result be parsed into the expected data type?
- Are required fields present and within the allowed set of values?
- Does the answer mention all necessary facts from the test dataset?
- Does the result avoid leaking out-of-scope data or triggering unauthorized actions?
- When the provider times out or returns an error, does the service produce an appropriate response?

For high-accuracy tasks, store the prompt version, model, and configuration used in each evaluation run. When comparing versions, run the same dataset multiple times if output variance is significant. Never use a single successful run as the sole evidence of feature quality.

## Production Observability

After deployment, monitor both business quality and technical health. Useful metrics include request counts, error rates by type, latency, input/output token counts, timeout rates, retry counts, and the rate of results failing validation. If the system uses multiple models, segment metrics by provider and model to pinpoint sources of cost increases or quality degradation.

Propagate a request ID across controllers, services, and AI calls to investigate incidents without storing sensitive content. Tracing and metrics can be added according to the capabilities of the Spring AI version, provider, and observability stack in use. Set alerts for error spikes, approaching quota exhaustion, or latency exceeding business thresholds.

## When Should You Use Spring AI?

Spring AI is a good fit when a Java/Spring Boot application needs to integrate chat models or provider-supported AI capabilities while preserving Spring's organization around beans, services, and configuration. It is especially useful when experimenting with providers, managing prompts, streaming, or converting model outputs into application data.

Before choosing Spring AI, clearly define the task, the data to be sent, quality criteria, latency requirements, cost, and security boundaries. Then select a model/provider that meets those criteria, test on representative data, and design validation and error handling before bringing the feature into business workflows.

## Key Takeaways

- Spring AI is an AI integration layer for the Spring ecosystem; the actual models are still provided by vendors or deployment infrastructure.
- `ChatModel` is the model-invocation abstraction, `ChatClient` helps build fluent calls, `Prompt` represents input, and `ChatResponse` holds results and metadata.
- Prompt templates, streaming, structured output, and multimodal support expand how applications interact with models.
- Common abstractions do not erase differences between providers and models; evaluate features, quality, cost, latency, and data policies.
- Always validate inputs and outputs, protect API keys, enforce resource limits, handle errors, and test against criteria suited to non-deterministic outputs.
