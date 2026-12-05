# Choosing a Starter and Model with Tool Calling Support

For a Spring AI application to call tools, you need to select both the right provider integration library and the right chat model. The starter provides the `ChatModel` implementation along with auto-configuration for a provider; the selected model must support tool calling on the API and version in use. Only then does the application register a `ToolCallback` or an object with `@Tool` methods so Spring AI can translate model requests into application code invocations.

These three conditions are related but independent. Having a starter does not mean every model from that provider supports tool calling. A model supporting tool calling is also not enough if the endpoint, API version, or integration your application uses does not support that feature. Finally, a model requesting a tool call does not automatically grant permission to perform business actions.

## Identify requirements before choosing

Before adding dependencies, determine how the application will use tools:

- Does the application only need the model to request one tool and wait for the result, or does it require multiple consecutive turns to fulfill a request?
- Does it need multiple tool calls in one response, parallel calls, or forcing the model to choose a specific tool?
- Are the tools read-only, or can they create, update, delete data, or cause external side effects?
- Is data allowed to be sent to an external model service, or must it run inside private infrastructure?
- What response time, cost limits, data residency, and availability levels does the application require?

These answers help narrow down the choice of provider and model. For a first hands-on exercise, start with a chat model documented as supporting function/tool calling, a simple read-only tool, and a non-sensitive test dataset.

## Four layers that must be compatible

| Layer | What to confirm | Why it matters |
| --- | --- | --- |
| Spring Boot and Spring AI | The Spring AI version is compatible with the project's Spring Boot version | Starters and APIs can change across version lines. |
| Starter/provider integration | The integration supports tool calling for the API type in use | The starter creates `ChatModel`, maps requests/responses, and sends tool definitions to the provider. |
| Model or deployment | The specific model supports tool calling on the configured endpoint and API version | Capabilities can differ between models, deployments, or endpoints within the same provider. |
| Application tools | Input schemas, callbacks, and authorization policies are designed properly | The model only generates requests; the application is responsible for validation and execution. |

Do not infer tool calling capability from the provider name or starter name. Check the feature matrix and documentation for the exact model, endpoint, and integration version before deciding.

## Choosing a starter by provider

Spring AI provides dedicated starters for model integrations. With Spring AI 1.x, common artifacts include:

| Provider / environment | Maven artifact | What to check |
| --- | --- | --- |
| OpenAI | `spring-ai-starter-model-openai` | Selected chat model and endpoint support tool calling; the account has access to that model. |
| Azure OpenAI | `spring-ai-starter-model-azure-openai` | Deployment points to a tool-capable model; API version and Azure configuration are compatible. |
| Anthropic | `spring-ai-starter-model-anthropic` | Selected Claude model supports tool use and the active integration supports the required parameters. |
| Ollama | `spring-ai-starter-model-ollama` | Ollama version and the specific local model support tool calling; capabilities can vary across models. |

Artifact names may differ in older Spring AI lines. If your project uses a pre-1.x version, consult that version's documentation instead of copying 1.x starter names. Do not mix starters from different version lines in the same application.

### Recommended starting choice

For a prototype application that needs to validate a tool calling flow quickly, you can start with the OpenAI starter and a chat model confirmed in provider documentation to support function calling. This setup is relatively straightforward: an API key, a model ID, and a `ChatClient` built from the auto-configured `ChatModel`.

If the system runs on Azure, needs centralized deployment governance, or has Azure networking and identity requirements, choose the Azure OpenAI starter. If data must stay inside private infrastructure, you can evaluate Ollama, but you must test the exact local model intended for deployment; Ollama supporting tool calling does not mean every pulled model supports it. With Anthropic, confirm that the specific model supports tool use and the endpoint you use meets the application's requirements.

## Managing versions with the Spring AI BOM

Use the Spring AI BOM so dependencies within the same ecosystem have aligned versions. The Maven example below demonstrates adding the OpenAI starter; the version value must be chosen from your project's Spring Boot and Spring AI compatibility matrix.

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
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

With Gradle Kotlin DSL, the equivalent configuration is:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Do not specify a separate version for the starter when the BOM already manages versions. When upgrading Spring AI, upgrade the BOM and re-check the APIs, starter names, configuration properties, and the provider integration's tool calling support.

## Configuring model and credentials

Example OpenAI configuration in `application.yml`:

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

`OPENAI_API_KEY` is the environment variable holding the API key. `OPENAI_CHAT_MODEL` is a model ID permitted for your active account and endpoint, and it must support tool calling. Keeping the model ID in environment configuration lets you switch models across development, testing, and deployment without editing Java code.

Example setting environment variables in PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
$env:OPENAI_CHAT_MODEL = "your-tool-capable-chat-model"
```

Do not put API keys into Git, shared configuration files, logs, or screenshots. In deployment environments, retrieve keys from a secret manager or the platform's secret management mechanism. If using Azure OpenAI, Anthropic, or Ollama, use the connection property group corresponding to the chosen starter; do not copy `spring.ai.openai` settings verbatim to another provider.

The model ID must be an identifier accepted by the endpoint. With Azure OpenAI, the configured value typically corresponds to the deployment name created by your organization, not necessarily the underlying base model name. With Ollama, ensure the model is already pulled and the runtime is listening at the address configured by the application.

## Creating ChatClient from the starter

When the starter and configuration are valid, Spring Boot auto-configures a `ChatModel` for the provider. You can create a `ChatClient` from the builder provided by Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

If the application has multiple `ChatModel` beans, explicitly configure which model builds each `ChatClient` to avoid relying on unintended default bean selection. Also keep provider configuration outside business classes so endpoints or models can change without modifying tool logic.

## Verifying that the model can call tools

A chat call returning text successfully does not prove tool calling works. Run a test with a controlled callback to confirm all three things: the tool definition is sent to the model, the callback is actually executed, and the callback result is returned to the conversation.

Example of a read-only tool:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
class DemoCatalogTools {

    @Tool(description = "Look up a product name by SKU code")
    public String findProductName(
            @ToolParam(description = "SKU code to look up") String sku) {
        if (!"SKU-100".equals(sku)) {
            return "Product not found";
        }
        return "Test mechanical keyboard";
    }
}
```

Registering the tool in a `ChatClient` request:

```java
String answer = chatClient.prompt()
    .user("Please look up the product name for SKU-100 and reply to me.")
    .tools(demoCatalogTools)
    .call()
    .content();
```

In this example, `demoCatalogTools` is a bean injected into the service containing the `ChatClient` call. Specific imports and APIs must match your project's Spring AI version. When testing, use a callback whose invocation count can be observed or mock the service behind the callback; do not merely assert that the answer mentions the product name.

The model decides whether to call a tool based on the request and the tool description. Therefore, an unclear prompt or one that does not need tool data may cause the model to answer directly. To verify, ask for information that only the test callback provides and confirm the callback was invoked.

## Criteria for evaluating a model before finalizing

| Criterion | Evaluation question | How to test |
| --- | --- | --- |
| Basic tool calling | Does the model generate tool calls matching the provided schema? | Invoke a read-only tool with simple parameters. |
| Parameter quality | Does the model populate correct types, required fields, and bounded values? | Test natural-language inputs with varied phrasing and easily confused fields. |
| Multiple tools | Does the model pick the right tool when multiple descriptions are similar? | Register two tools with distinct purposes and test multiple requests. |
| Multi-turn | Does the model use prior tool results to decide the next step? | Design a scenario requiring a lookup before performing a calculation or summary. |
| Parallel capability | Do the provider, model, and integration support multiple tool calls in one response? | Check documentation and run a test; do not infer from single-tool-call support. |
| Advanced schemas | Are the data types and schema constraints needed by the application supported? | Test realistic schemas, including optional fields, enums, and nested structures. |
| Operations | Do latency, cost, rate limits, and stability meet requirements? | Measure on a representative request set in an environment close to production. |
| Privacy | Does data sent to the provider comply with organizational policies? | Review contracts, data processing regions, and internal policies. |

A model that excels at ordinary conversation is not necessarily suitable for tool calling flows. Evaluate using tools, schemas, and queries close to real business scenarios. If the application requires multiple tool calls, complex schemas, or consistent outputs, include those cases in your model selection test suite.

## Common configuration errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Starter or dependency not found | Artifact name does not match the active Spring AI line or BOM is not configured | Cross-check docs for the exact version; use a BOM and starter from the same line. |
| Cannot create `ChatModel` or `ChatClient.Builder` | Missing starter, invalid provider configuration, or auto-configuration not activated | Check dependencies, endpoint configuration, API key, and auto-configuration conditions. |
| Normal chat succeeds but no tool calls occur | Model/deployment unsupported, endpoint unsupported, tools not attached to request, or prompt does not need a tool | Check support matrix, exact model ID/API version, `.tools(...)` registration, and test with a prompt requiring tool-only data. |
| Provider rejects request containing tools | Incompatible schema or parameters, model lacks the feature, or wrong API version | Read the returned error, simplify the schema to isolate the cause, and check provider limits. |
| Authentication fails | Wrong API key, insufficient permissions, or incorrect endpoint/deployment | Verify secret, access permissions, endpoint URL, and deployment name; never log keys. |
| Application calls tools unexpectedly many times | Unclear prompt, overlapping tool descriptions, or tool output insufficient for the model to finish | Clarify descriptions, standardize outputs, and enforce loop limits in the orchestration layer. |

When the model responds with text instead of a tool call, do not immediately assume the provider is broken. First confirm that the callback was attached to that exact request, the tool description is clear, the request genuinely requires a tool, and the model supports tool calling on the active endpoint.

## Access control starting from tool selection

The starter and model determine how the application communicates with the provider. They are not a business authorization layer. Only register the tools needed for each flow; do not expose administrative or broadly privileged callbacks to every request.

For read-only tools, the callback must identify the user and tenant from trusted context passed by the application. For tools with side effects such as creating orders, canceling transactions, or sending notifications, enforce permissions in the service layer, require confirmation when business rules demand it, and protect repeated actions with appropriate idempotency. Do not rely on prompts, tool descriptions, or JSON Schema as a security mechanism.

## Process for selecting and validating configuration

1. Lock the Spring Boot version and choose a compatible Spring AI line.
2. Select a provider based on deployment requirements, privacy, cost, and latency.
3. Add the matching provider starter and manage versions via the Spring AI BOM.
4. Pick a model or deployment documented to support tool calling on the target endpoint.
5. Configure the API key, endpoint, and model ID via environment variables or a secret manager.
6. Create `ChatClient` and attach a read-only test callback.
7. Verify the callback executes and its result returns to the conversation; also test invalid parameters, service errors, and unauthorized user cases.
8. Measure quality, latency, and cost across business scenarios before finalizing the model for deployment.

Completing these steps gives your project a compatible foundation for implementing business tools. Choosing the right starter lets Spring AI connect to the provider; choosing the right model ensures the provider accepts tool calling requests; and the correctness and safety of operations remain under the application's control.
