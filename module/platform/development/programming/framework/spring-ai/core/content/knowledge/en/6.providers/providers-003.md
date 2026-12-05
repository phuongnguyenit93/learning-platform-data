# Connecting to Local Models via Ollama

Spring AI supports connecting to **Ollama**, a runtime that can download and run language models on a development machine or an organization-managed server. With this integration, a Spring Boot application calls a local model through Ollama's HTTP API while still using familiar abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`.

Ollama acts as the provider/runtime: it manages models, receives requests, executes inference, and returns results. Spring AI provides the `OllamaChatModel` adapter to translate between the Java API and the Ollama protocol. Integrating this way lets the application leverage local models without having to build an HTTP client, serialization, and response mapping by hand.

This article focuses on the provider integration boundary, Spring AI configuration, Ollama-specific options, supported features, and operations. Configuration examples follow Spring AI 2.1.0 per current documentation. Spring AI has changed starter names and several properties across versions; check the exact release train in your project before copying configuration.

## 1. Where does Ollama sit in the Spring AI architecture?

An application typically has four parts:

- **Model**: a specific model such as `llama3.2`, `qwen3`, or a vision model supported by Ollama.
- **Ollama runtime**: loads the model, manages memory, and executes inference.
- **Spring AI Ollama integration**: provides `OllamaChatModel`, converts `Prompt` and options into Ollama requests, and maps results back to `ChatResponse`.
- **Spring Boot application**: orchestrates prompts, data, access permissions, and business-level result handling.

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient or ChatModel]
    B --> C[OllamaChatModel]
    C -->|HTTP request| D[Ollama API]
    D --> E[Local model]
    E --> D
    D -->|HTTP response / stream| C
    C -->|ChatResponse / Flux| B
    B --> A
```

`OllamaChatModel` implements the `ChatModel` and `StreamingChatModel` abstractions. Therefore, business code can use the standard Spring AI API while the adapter handles Ollama's specifics. The Ollama runtime typically exposes its API at `http://localhost:11434`; you can change this address when the runtime runs on another machine or inside an internal network.

Models are downloaded separately into Ollama. Adding the Spring AI dependency does not install Ollama automatically and does not guarantee that a model already exists. You need to prepare the runtime and models beforehand, or explicitly configure a startup auto-pull strategy.

## 2. Preparing Ollama and models

Install Ollama from the [official download page](https://ollama.com/download), then verify the CLI:

```bash
ollama --version
```

Pull a sample chat model:

```bash
ollama pull llama3.2
ollama list
```

The model name and tag must match what is declared in Spring AI. You can test running it directly:

```bash
ollama run llama3.2
```

If the CLI responds, the runtime can load the model and run inference. However, the Spring Boot application still needs to verify the network address it sees. For example, `localhost` inside a container refers to that container itself, not the host machine running Ollama.

To verify the runtime API, send a request to the tags endpoint:

```bash
curl http://localhost:11434/api/tags
```

The output lists available models. If the endpoint does not respond, check the Ollama process, listening port, and firewall before troubleshooting Spring AI configuration.

## 3. Adding the Ollama integration to Spring Boot

### 3.1. Declaring dependencies

With Spring AI 2.1.x, use the following starter and manage versions through the Spring AI BOM:

```xml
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
        <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>
</dependencies>
```

Here `${spring-ai.version}` must be a version compatible with the Spring Boot version your project uses. If your project is on an older release train, the starter name or property structure may differ. Do not mix artifacts from multiple Spring AI versions.

With Gradle, the corresponding starter dependency is:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
}
```

The starter provides auto-configuration so Spring Boot creates the Ollama connection beans. If you want to configure the adapter manually, you can use the `spring-ai-ollama` dependency and instantiate `OllamaChatModel` manually; this suits cases requiring custom client control or dedicated bean setup.

### 3.2. Configuring connection and model

With Spring AI 2.1.x configuration, the basic properties look like this:

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: llama3.2
        temperature: 0.2
        keep-alive: 10m
```

Property meanings:

| Property | Meaning |
|---|---|
| `spring.ai.model.chat` | Selects the active default chat integration; set to `ollama` to use Ollama chat auto-configuration |
| `spring.ai.ollama.base-url` | Base URL of the Ollama API |
| `spring.ai.ollama.chat.model` | Default model name for chat |
| `spring.ai.ollama.chat.temperature` | Randomness level when generating content |
| `spring.ai.ollama.chat.keep-alive` | Duration to keep the model loaded in memory after a request |

In the 2.1.x configuration, `model` and request parameters such as `keep-alive` sit directly under `spring.ai.ollama.chat`; sampling options such as `temperature`, `top-k`, `top-p`, and `num-ctx` also live in the chat property group. Some older guides use `spring.ai.ollama.chat.options.model` or `spring.ai.ollama.chat.options.temperature`. Do not mix the two styles; follow the documentation for the imported version.

The `spring.ai.model.chat` property lets you choose which model integration is auto-configured. If the application needs multiple providers or models simultaneously, read the multi-model configuration guide for your exact version rather than assuming a default property can automatically route all requests.

### 3.3. Choosing the runtime address by environment

When Spring Boot and Ollama run on the same machine, `http://localhost:11434` is usually sufficient. When deploying in containers or on separate servers, the base URL must point to an address reachable by the Spring Boot process.

| Deployment setup | Common base URL |
|---|---|
| Spring Boot and Ollama on the same machine | `http://localhost:11434` |
| Spring Boot in Docker Desktop, Ollama on host | `http://host.docker.internal:11434` if the environment supports this hostname |
| Both on the same Docker Compose network | `http://ollama:11434` if the service is named `ollama` |
| Ollama on an internal server | `http://ollama.internal:11434` or the actual internal hostname |

Do not assume DNS, routing, and firewalls are identical across laptops, CI, and production. Test connectivity from within the application's own network namespace.

## 4. Calling Ollama via ChatModel and ChatClient

### 4.1. Using ChatClient for business logic

Once the starter is added and auto-configuration creates `ChatModel`, you can inject `ChatClient.Builder` to create a client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LocalKnowledgeService {

    private final ChatClient chatClient;

    public LocalKnowledgeService(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("You are a technical assistant. Answer in English and state clearly when facts are missing.")
            .build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

`ChatClient` is the high-level application-facing API. It builds the chat call and then uses the `ChatModel` configured for Ollama. The adapter handles HTTP communication and translates Ollama responses into Spring AI types.

### 4.2. Using ChatModel when you need request/response control

If you need access to metadata or want to pass Ollama-specific options, inject `ChatModel` and construct a `Prompt` directly:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LocalModelService {

    private final ChatModel chatModel;

    public LocalModelService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse ask(String question) {
        return chatModel.call(new Prompt(question));
    }
}
```

`ChatResponse` contains the generation and metadata provided by the integration. Metadata may include usage or finish reason; completeness depends on the model and Ollama version. If you only need the text content, `ChatClient.call().content()` is concise; if you need diagnostics or downstream processing, keep the full response.

## 5. Ollama-specific options

Spring AI provides `OllamaChatOptions` for Ollama-specific parameters. Beyond common options like temperature, Ollama can support context size, predicted token count, top-k, top-p, seed, keep-alive, format, and thinking mode. Actual availability depends on the Ollama version and running model.

### 5.1. Customizing per request

You can override the model or temperature for a single request using specific options:

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

Prompt prompt = new Prompt(
    "Generate three short titles for an article about Spring AI.",
    OllamaChatOptions.builder()
        .model("llama3.2")
        .temperature(0.4)
        .build()
);

ChatResponse response = chatModel.call(prompt);
```

Package names and builder APIs should be verified against the version in use. `OllamaChatOptions` is the dedicated type for chat; do not use older deprecated options classes if the current release provides the dedicated type.

When calling `ChatModel.call(Prompt)` directly, the options set on `Prompt` can act as a complete options set replacing the model's initialization options. If you want to use the model's default configuration, leave the `Prompt` options as `null`. With `ChatClient`, you can use per-request customizers to modify specific configuration fields.

### 5.2. Tuning context and model retention time

Two options that directly affect the operational experience are context size and keep-alive:

- **Context size (`num-ctx`)**: determines how much context the model can process in a single call. Larger contexts can require significantly more RAM/VRAM.
- **Keep-alive**: specifies how long the model stays loaded in memory after a request. Longer durations reduce model-load latency for subsequent requests but hold onto resources.
- **`num-predict`**: limits the number of generated tokens. An appropriate limit helps control output length and processing time.
- **`seed`**: can help make outputs reproducible under certain conditions; it does not guarantee identical results across model/runtime versions.

Do not increase context size, token counts, or keep-alive duration arbitrarily. Measure RAM/VRAM, latency, and actual load before adjusting.

### 5.3. Auto-pulling models on startup

Spring AI can automatically pull models at startup. Common strategies:

| Strategy | Behavior |
|---|---|
| `never` | Do not auto-pull models; suitable default when models are pre-provisioned |
| `when_missing` | Pull only if the runtime does not yet have the model |
| `always` | Always pull the model at startup |

Example:

```yaml
spring:
  ai:
    ollama:
      init:
        pull-model-strategy: when_missing
        timeout: 5m
        max-retries: 1
        chat:
          additional-models:
            - qwen2.5
```

The application may not finish starting until the model is ready. Downloading large models slows startup and depends on Internet connectivity. For production, prepare and verify models ahead of deployment, then use the `never` strategy so startup does not unexpectedly download large artifacts.

## 6. Capabilities Ollama can provide

Not every Ollama model supports all features. Always verify the capabilities of the model, runtime, and Spring AI version.

### 6.1. Structured output

Ollama supports the `json` response format and JSON Schema. With JSON Schema, the application can enforce a clearer structure:

```java
String schema = """
    {
      "type": "object",
      "properties": {
        "category": { "type": "string" },
        "priority": { "type": "string" }
      },
      "required": ["category", "priority"],
      "additionalProperties": false
    }
    """;

Prompt prompt = new Prompt(
    "Classify the request: I cannot log in to my account.",
    OllamaChatOptions.builder()
        .model("llama3.2")
        .outputSchema(schema)
        .build()
);

ChatResponse response = chatModel.call(prompt);
String json = response.getResult().getOutput().getText();
```

`.format("json")` requests JSON without necessarily locking down a schema. `.outputSchema(schema)` supplies the expected structure. Even when the model is format-constrained, the application must still parse, validate, and verify values before saving or executing.

### 6.2. Tool calling

`OllamaChatModel` can support tool calling: the model returns a request to invoke a tool, and Spring AI orchestrates the registered callback and feeds the tool result back into the conversation. The model does not execute Java code or access the system directly.

Tool calling requires a sufficiently recent Ollama version and a model trained/enabled for this feature. Current Spring AI documentation notes Ollama 0.2.8 or later for tool calling and 0.4.6 or later when using streaming. Check your actual runtime version before enabling.

Register only tools permitted by business rules. Validate parameters, user permissions, and side effects before executing actions like canceling orders, issuing refunds, or modifying accounts. Never treat a model-proposed tool call as an already-authorized command.

### 6.3. Multimodal inputs

Some Ollama models support images alongside text, such as models in the LLaVA family. Spring AI represents media via `Media` inside messages. You can send text content together with images when supported by both the model and integration.

```java
import org.springframework.ai.chat.messages.Media;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

var image = new ClassPathResource("/sample.png");
var userMessage = new UserMessage(
    "Describe the objects visible in the image.",
    new Media(MimeTypeUtils.IMAGE_PNG, image)
);
var prompt = new Prompt(
    userMessage,
    OllamaChatOptions.builder().model("llava").build()
);
ChatResponse response = chatModel.call(prompt);
```

This is an illustrative example for a vision model. Standard text-only models such as some Llama variants do not automatically understand images. Check supported media types, image sizes, and model limits before sending real data.

### 6.4. Thinking mode

Some reasoning models support thinking mode and return additional metadata related to the reasoning process. Spring AI provides options to enable or disable this mode for compatible models. This is a model-dependent feature, not a universal property of all Ollama models.

If the application needs this mode, process the metadata only for defined technical purposes. Do not expose raw reasoning traces to end users by default; distinguish internal diagnostic information from the final answer.

### 6.5. Streaming

Ollama supports streaming responses; Spring AI can convert them into `Flux<ChatResponse>` or text streams via `ChatClient`:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Explain the difference between ChatModel and ChatClient.")
    .stream()
    .content();
```

Each element is a fragment of the result. The client can render progressively, but you must handle mid-stream errors, subscription cancellation, and stream completion. Do not parse or act on structured data before receiving the full content and validating it.

## 7. Using Ollama via the OpenAI-compatible API

In addition to the native Ollama integration, Ollama provides an endpoint partially compatible with the OpenAI API. When you want to test a Spring AI OpenAI client against an Ollama runtime, you can configure the base URL to point to the `/v1` compatible endpoint and select a model served by Ollama.

This approach is useful when an application is already built around the OpenAI client or when testing protocol portability. However, API compatibility does not mean every OpenAI feature is supported by Ollama. Some Ollama-specific options must be passed through extension mechanisms like `extraBody`; metadata and tool calling also need per-model testing.

When the goal is to use native Ollama parameters such as `keep-alive`, `format`, `think`, `num-ctx`, or other provider-specific options, the native Ollama integration is usually clearer and requires less manual mapping.

## 8. Common errors when connecting to the provider

| Symptom | Possible causes | How to fix |
|---|---|---|
| Connection refused | Ollama is not running, wrong base URL, or port blocked | Check the process and call `/api/tags` from the application environment |
| Model not found | Model has not been pulled or wrong name/tag | Check `ollama list` and the model property |
| No `ChatModel` bean | Missing starter, wrong BOM, or chat auto-configuration disabled | Check dependencies and `spring.ai.model.chat` |
| Startup hangs for a long time | Auto-pulling a large model or runtime not ready | Check `spring.ai.ollama.init.*`, timeout, and pull strategy |
| Request timeout | Cold model load, model too large, or slow network | Measure cold-start time, check resources, and set an appropriate timeout |
| Options have no effect | Wrong property prefix or unsupported by model | Check Spring AI version, property names, and model capabilities |
| Structured output violates schema | Model does not support schema or schema is unsuitable | Use a supporting model, simplify schema, and validate responses |
| Tool calling does not run | Unsupported by Ollama/model or callback not registered | Check runtime version, model, and tool configuration |

Diagnose from the bottom up:

1. Verify Ollama is running and the model is in the list.
2. Send a native request directly to the Ollama API.
3. Verify Spring Boot reaches the right base URL within its network namespace.
4. Check dependencies, property prefixes, model name, and auto-configuration.
5. Only after the request succeeds, evaluate prompts, options, and output quality.

Retries are only appropriate for transient errors like timeouts or overload, and must be bounded with backoff. Never retry indefinitely for wrong model names, misconfiguration, or missing dependencies.

## 9. Security and operations

Local Ollama helps control where inference runs, but it does not automatically provide user authentication or protect the endpoint from unauthorized access.

- Keep the Ollama API on loopback or a controlled private network. Never expose the runtime port directly to the Internet.
- If network access is needed, place it behind a gateway or reverse proxy with authentication, TLS, rate limiting, and appropriate network policies.
- Manage models as dependencies: record names/tags, download sources, checksums if required by policy, licenses, and runtime versions.
- Pre-stage models before deployment. Avoid having production auto-pull large models during startup.
- Enforce authorization before placing documents or user data into prompts; local models can still hallucinate or leak context data.
- Limit request size, context, token count, concurrency, and processing time to prevent resource exhaustion.
- Do not log full API requests/responses if they contain sensitive data. Log essential metadata such as model, latency, token usage, and error codes after stripping sensitive information.

Monitor RAM, VRAM, CPU, model disk usage, model load time, latency, concurrent requests, and error rates. On a development machine, a model that performs well for one user may not handle concurrent traffic in a shared environment.

## 10. Testing the Ollama integration

Separate business unit tests from tests requiring a real runtime:

- **Unit tests**: mock `ChatModel` or the application wrapper interface to test prompts, validation, fallbacks, and error handling.
- **Integration tests**: launch a dedicated Ollama instance, ensure the model is ready, and verify beans, base URL, request/response mapping, and options.
- **Evaluation tests**: run representative question sets and score against business criteria such as factual accuracy, structure, safety, and refusal when data is missing.
- **Resilience tests**: simulate Ollama stopping, missing models, timeouts, empty responses, and resource limits.

You can use Testcontainers or a dedicated Ollama service in your pipeline if CI supports it. Do not make default unit tests depend on Ollama installed on a developer's laptop.

Models are non-deterministic. Outputs can vary with sampling, model tag, runtime, and hardware. Therefore, tests should assert meaningful conditions such as non-empty responses, valid JSON, presence of required fields, and adherence to business rules, rather than matching the entire response against a fixed string.

## 11. When should you choose Ollama?

Ollama fits development, experimentation, demos, internal inference, or environments needing control over where data is processed. This option is especially useful when models and workloads fit the resources your team can allocate.

When choosing Ollama, you take responsibility for provisioning hardware, updating the runtime, managing models, securing endpoints, monitoring resources, and designing resilience. If you need high throughput, SLAs, specialized models, or distributed operations, compare it with cloud providers and evaluate on real business datasets.

A unified `ChatModel` abstraction makes swapping integrations easier at the application layer, but it does not guarantee every model/provider delivers the same quality or supports the same features. Before switching providers, re-verify prompts, options, structured output, tool calling, media, metadata, latency, and cost.

## 12. Knowledge check

1. In the Spring AI architecture, is Ollama a model, a provider/runtime, or a Java API? What is the role of `OllamaChatModel`?
2. Which property configures the Ollama address and which selects the chat model in Spring AI 2.1.x?
3. Why shouldn't Spring AI 1.x and 2.x property prefixes be mixed?
4. When should you use `OllamaChatOptions` instead of portable `ChatOptions`?
5. Which operational aspects are affected by `keep-alive`, `num-ctx`, and `num-predict`?
6. Distinguish between JSON mode and JSON Schema mode. Why must the application still validate the result?
7. The model can request a tool call, so why must the application still verify permissions before executing?
8. Why does running a local model not automatically make the endpoint secure or the system completely offline?

## Conclusion

Integrate Ollama with Spring AI by adding the Ollama starter, configuring the base URL and model, and invoking it via `ChatClient` or `ChatModel`. `OllamaChatModel` translates requests and responses between Spring AI abstractions and the Ollama API. Options such as context size, keep-alive, structured output, tool calling, media, and streaming help unlock runtime capabilities, but must be verified against your Ollama version and model. Safe operations also require pre-staging models, securing endpoints, managing resources, and testing under realistic loads.

## References

- [Spring AI 2.1.0 – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Ollama – Documentation](https://docs.ollama.com/)
- [Ollama – API](https://docs.ollama.com/api)
- [Ollama – Model library](https://ollama.com/library)
