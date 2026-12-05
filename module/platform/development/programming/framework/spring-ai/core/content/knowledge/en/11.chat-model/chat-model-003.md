# Calling a Model with Prompt and Receiving ChatResponse

`ChatModel` is Spring AI's core abstraction for sending a conversational request to a model and receiving the result. The application prepares a `Prompt`, calls `ChatModel.call(...)`, and then reads `ChatResponse` to extract the model-generated content and provider-supplied metadata. Understanding this flow clarifies what responsibilities belong to the application, Spring AI, and the model, while building the foundation for using `ChatClient` at a higher level of abstraction.

In `SPRING_AI_CORE`, `ChatModel` is typically auto-configured by Spring Boot from the selected provider starter. Business code only needs to depend on the `ChatModel` interface; the provider adapter handles the specific protocol. The Java examples below follow common Spring AI 1.x APIs. Package names, provider options, and some signatures may change across versions, so check them against the dependency BOM in use.

## 1. What Does ChatModel Do?

`ChatModel` represents a conversational model capable of receiving a prompt and returning a response. It decouples application code from provider-specific API call details. For example, an application can use a `ChatModel` configured for OpenAI, Ollama, or another provider while the service layer calls the same methods at the abstraction level.

Basic processing flow:

1. The application receives a request and validates data and access permissions.
2. The application constructs a `Prompt` from the necessary messages and options.
3. `ChatModel` passes the prompt through the provider adapter.
4. The adapter sends the request to the model server or remote service.
5. The model performs inference and the provider returns the result.
6. Spring AI converts the response into a `ChatResponse` for the application to process.

```mermaid
sequenceDiagram
    participant C as Controller / Use case
    participant M as ChatModel
    participant A as Provider adapter
    participant P as Model provider
    C->>C: Check permissions and prepare data
    C->>M: call(Prompt)
    M->>A: Convert prompt to provider request
    A->>P: Send request
    P-->>A: Generated content and metadata
    A-->>M: ChatResponse
    M-->>C: ChatResponse
    C->>C: Validate and transform result
```

`ChatModel` performs the inference call. It does not fetch business data from a database on its own, does not authenticate user permissions, and does not guarantee that answers are always accurate. Those responsibilities belong to the application.

## 2. Distinguishing ChatModel, Prompt, and ChatResponse

| Component | Role | Question it answers |
|---|---|---|
| `ChatModel` | Interface for calling a conversational model | How is the request sent to the model? |
| `Prompt` | Input for an inference call | Which messages and options are sent? |
| `Message` | A piece of conversational content with a specific role | Who is speaking and what is the content? |
| `ChatOptions` | Portable or provider-specific generation options | How is the model configured to generate? |
| `ChatResponse` | Overall response from the call | Which results and metadata did the model return? |
| `Generation` | A single generated result in the response | What is one specific output candidate? |

`Prompt` typically holds a list of messages and may include options. `ChatResponse` can hold one or more `Generation` instances along with response metadata. In the common case where only a single result is needed, `getResult()` is a shortcut to the first generation; if you need to process multiple candidates, iterate over `getResults()`.

## 3. Creating a Prompt from Messages

A conversational prompt can contain multiple messages with different roles:

- `SystemMessage`: stable instructions regarding role, boundaries, and how to respond.
- `UserMessage`: the user's request or data.
- `AssistantMessage`: prior assistant content in the history, if the application sends a multi-turn conversation.

Example of creating a prompt with a system message and a user message:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(List.of(
    new SystemMessage("You are a technical assistant. Answer clearly in English."),
    new UserMessage("Explain the difference between ChatModel and ChatClient.")
));
```

Separating roles helps the model distinguish general rules from specific requests. When the application maintains a conversation, relevant history must be appended in order. Do not send the entire history unboundedly; cap length, select useful parts, and respect data access permissions.

A shorter prompt can be created using the string constructor:

```java
Prompt prompt = new Prompt("Briefly explain dependency injection in Spring.");
```

The string constructor is convenient for experiments or simple requests. For applications that need control over roles, history, and formatting, construct messages explicitly.

## 4. Calling ChatModel and Reading Response Content

The provider starter typically auto-configures the `ChatModel` bean. You can inject this interface into a service via constructor injection:

```java
package com.example.ai;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class TechnicalAnswerService {

    private final ChatModel chatModel;

    public TechnicalAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(question);
        ChatResponse response = chatModel.call(prompt);

        if (response == null || response.getResults().isEmpty()) {
            throw new IllegalStateException("Model returned no generation");
        }

        Generation generation = response.getResult();
        String text = generation.getOutput().getText();

        if (text == null || text.isBlank()) {
            throw new IllegalStateException("Model returned empty content");
        }

        return text;
    }
}
```

The `call(Prompt)` method is a synchronous call: the calling thread waits for the provider to respond or throw an error. After receiving `ChatResponse`, the service checks whether generations exist and then reads the text content from `Generation` → `AssistantMessage` → `getText()`.

In real applications, validate input before building the prompt and handle provider errors at the service boundary. Do not expose stack traces or credentials via the API. The example above intentionally throws an exception when the response has no content so the caller can translate it into an appropriate business error or HTTP response.

## 5. Reading ChatResponse and Generation

`ChatResponse` is the overall response object. The parts most commonly of interest are:

- `getResults()`: list of generations returned by the model.
- `getResult()`: the first generation, convenient for standard cases.
- `getMetadata()`: response-level metadata, which may contain model info, usage, or provider-supplied data.

Each `Generation` holds an output message and metadata specific to that generation candidate. The output is usually an `AssistantMessage`, whose text can be read with `getText()`. Generation metadata may provide a finish reason or related information depending on the version and provider.

Example of iterating over all generations:

```java
ChatResponse response = chatModel.call(prompt);

for (Generation generation : response.getResults()) {
    String candidateText = generation.getOutput().getText();
    System.out.println(candidateText);
}
```

In production, avoid `System.out.println` for content that might contain sensitive data. Use configured logging, mask sensitive information, and log only fields truly needed for diagnostics.

If the application requires a single result, define an explicit policy for selecting a generation. Do not assume every provider always returns exactly one generation or that generations are sequential tokens. They are distinct output candidates.

## 6. Reading Metadata and Usage

Beyond content, `ChatResponse` can provide useful metadata for observability and cost control:

| Information | Meaning | How to use |
|---|---|---|
| Model | Model or model ID used if returned by the provider | Record to compare quality and trace changes |
| Usage | Input, output, or total token counts if supplied by the provider | Estimate costs and detect overly long prompts |
| Finish reason | Reason generation stopped if supplied by the provider | Detect outputs truncated by token limits or other conditions |
| Provider metadata | Adapter/provider-specific details | Diagnose integration behavior when needed |

Not all providers return complete metadata. Usage fields may be absent, differ across models, or evolve with API versions. Therefore, applications should treat metadata as optional; never let a missing usage field cause the entire answer feature to fail.

Example of accessing overall metadata:

```java
ChatResponse response = chatModel.call(prompt);

var metadata = response.getMetadata();
var usage = metadata.getUsage();

if (usage != null) {
    // Send available usage metrics to metrics/telemetry.
    // Exact accessor names depend on the Spring AI version.
}
```

When recording telemetry, store the model/provider, duration, status, usage if available, and correlation ID. Do not log API keys, authorization headers, or full prompts/responses if they may contain personal data or business secrets.

## 7. Passing Options to a Call

`Prompt` can carry `ChatOptions`. Portable options represent common parameters such as model, temperature, or output limits when supported by the abstraction and provider. Providers may supply their own options class with provider-specific properties.

Illustrative example with OpenAI options in Spring AI 1.x:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4o-mini")
    .temperature(0.2)
    .maxTokens(300)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Summarize the role of ChatModel in 3 sentences.")),
    options
);

ChatResponse response = chatModel.call(prompt);
```

This is an example following the OpenAI API of a Spring AI 1.x release; model IDs, option names, and limits may vary by provider or version. Not every model supports every parameter. If unsupported options are passed, the request may be rejected or the provider may ignore them.

Temperature affects sampling in supported providers; it does not directly control length or accuracy. The output token limit caps generated content volume, but setting it too low can truncate answers or JSON structures. Choose values based on the use case and test with the actual model.

## 8. Distinguishing ChatModel and ChatClient

`ChatModel` is the direct abstraction for working with `Prompt` and `ChatResponse`. `ChatClient` is a higher-level fluent API that makes composing messages, templates, advisors, tools, and result conversions convenient.

| Criterion | ChatModel | ChatClient |
|---|---|---|
| Abstraction level | Lower, closer to the model's request/response | Higher, focused on building requests fluently |
| Input | `Prompt` | Fluent builder for system/user messages and options |
| Output | `ChatResponse` | Can retrieve `.content()`, `.entity(...)`, or response depending on API |
| When to use | Need direct control over prompt, generations, and metadata | Need readable conversational code, templates, advisors, or tool calling |

Both abstractions can share the configured provider. Choose `ChatModel` when you need to inspect or handle the response at a low level; choose `ChatClient` when you want a convenient API for business flows. There is no need to create two separate model connections just because you use both abstractions.

## 9. Error Handling When Calling the Model

Calling `chatModel.call(prompt)` can fail due to configuration, network, authentication, quota, or provider errors. Classify errors at the integration layer:

| Error category | Examples | How to handle |
|---|---|---|
| Configuration | Missing bean, invalid model ID | Detect at startup and report a clear configuration error |
| Authentication/permissions | Invalid API key, lacking model permissions | Do not auto-retry; verify secrets and permissions with the provider |
| Usage limits | Rate limit, quota, or billing limit | Limit concurrency, use bounded backoff, and monitor quota |
| Network/service | Timeout, DNS, TLS, temporary provider outage | Explicit timeouts, conditional retry, and fallback if use case allows |
| Response | No generations, empty content, or truncated output | Inspect response and finish reason; handle per output contract |

Some transient errors can be retried with exponential backoff and jitter. Do not retry indefinitely, do not retry authentication or invalid request errors, and do not re-send side-effecting operations without ensuring idempotency. When returning errors to users, use standardized messages without exposing stack traces or internal provider details.

## 10. Streaming Calls When Incremental Results Are Needed

In addition to synchronous `call(Prompt)`, `ChatModel` in Spring AI 1.x APIs typically provides `stream(Prompt)` returning `Flux<ChatResponse>`. This fits UIs that want to display content progressively while the model generates.

```java
import reactor.core.publisher.Flux;

public Flux<String> answerStream(Prompt prompt) {
    return chatModel.stream(prompt)
        .map(response -> response.getResult().getOutput().getText())
        .filter(text -> text != null && !text.isBlank());
}
```

Each item in the stream is a response/chunk according to how the adapter implements it; do not assume each item always corresponds to exactly one token. Providers may emit empty chunks or metadata-only items. The application must handle mid-stream errors, client disconnects, timeouts, and resource cleanup. Streaming capability must be confirmed with the provider/model in use.

## 11. Testing Services That Use ChatModel

Testing should be split into two layers:

1. **Unit tests:** mock `ChatModel` to verify that the service constructs prompts and handles empty responses, valid responses, or exceptions. No real provider call is needed.
2. **Integration tests:** use a real provider or local runtime in a controlled environment to verify credentials, model ID, connectivity, metadata, and generation capability.

Unit tests should verify deterministic behaviors, such as the service rejecting empty questions, forwarding the expected messages to the model, and not returning blank content. Integration tests may consume tokens or compute resources; tag them separately, run them intentionally, and never commit secrets to source control.

Because model outputs are non-deterministic, do not require integration tests to match an answer verbatim against a fixed string. Instead, verify that the response has content, valid structure, and meets appropriate quality criteria.

## 12. Workflow for Calling a Model in an Application

1. Receive the request and authenticate the user and access permissions.
2. Validate input data and size limits.
3. Prepare messages, relevant history, and the `Prompt`.
4. Select `ChatOptions` appropriate for the provider and use case.
5. Call `ChatModel.call(prompt)` or `stream(prompt)`.
6. Inspect generations, content, metadata, and finish status.
7. Validate the output against the business contract before returning it to the caller.
8. Record safe telemetry to monitor latency, usage, and errors.

`ChatModel` provides a unified invocation point between Spring Boot applications and AI providers. `Prompt` defines the input for an inference call; `ChatResponse` tells you which generations and metadata the model returned. By reading and validating responses intentionally, the application can handle results more reliably, observe costs and errors, and keep business logic independent of provider details.
