# Providers

## Configuration Characteristics When Integrating Anthropic, Gemini, or Azure OpenAI

Spring AI provides common abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`, but each provider has its own authentication method, connection endpoint, model identifier, and set of options. When switching from Anthropic to Gemini or Azure OpenAI, most business flows can continue using `ChatClient`; the parts that require careful review are the starter, connection configuration, and model-specific features.

The three integrations covered in this lesson have important differences:

| Provider | Common authentication | Identifier to configure | Points to watch |
| --- | --- | --- | --- |
| Anthropic Claude | Anthropic API key | Claude model ID | Output token limits, thinking options, prompt caching, and media support depend on the model |
| Google Gemini | Gemini Developer API key or Google Cloud credentials via Vertex AI | Gemini model ID, plus project/location when using Vertex AI | The two connection modes differ in authentication and feature scope; models may support multimodal inputs |
| Azure OpenAI / Microsoft Foundry | Azure API key or Microsoft Entra ID | Deployment name and resource endpoint | The deployment name may differ from the deployed model name; Spring AI integration changed between 1.x and 2.x |

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Choose provider and Spring AI release]
    B --> C{Provider?}
    C -->|Anthropic| D[API key + Claude model ID]
    C -->|Gemini| E[Developer API key or Vertex AI credentials]
    C -->|Azure OpenAI| F[Azure endpoint + deployment + API key or Entra]
    D --> G[Provider starter and auto-configuration]
    E --> G
    F --> H{Spring AI version?}
    H -->|1.x| I[Dedicated Azure OpenAI starter]
    H -->|2.0.0-M5 or later| J[OpenAI module with Microsoft Foundry]
    I --> G
    J --> G
    G --> K[ChatModel]
    K --> L[ChatClient]
    L --> M[Prompt and task-specific options]
    M --> N[Provider API]
    N --> O[ChatResponse]
```

### 1. Identify the Spring AI version before configuring

Starter names, property prefixes, and option structures have changed across release trains. A configuration valid for Spring AI 1.0 may no longer be valid for Spring AI 2.x. Therefore, before copying dependencies or `application.yml`, check the documentation for the exact version in use.

Examples in this article distinguish two configuration generations:

- **Spring AI 2.1.x:** uses current starters and flattened properties per the 2.x branch documentation.
- **Spring AI 1.x:** legacy examples are included only for maintaining 1.x applications, especially with Azure OpenAI.

Spring AI provides a BOM to synchronize artifact versions. Import the BOM for your chosen release train and declare starters without pinning individual versions on each starter. Do not mix starters from different release trains.

| Provider in Spring AI 2.1.x | Maven starter |
| --- | --- |
| Anthropic | `org.springframework.ai:spring-ai-starter-model-anthropic` |
| Google GenAI (Gemini) | `org.springframework.ai:spring-ai-starter-model-google-genai` |
| OpenAI module used for Azure / Microsoft Foundry | `org.springframework.ai:spring-ai-starter-model-openai` |

Starting from Spring AI `2.0.0-M5`, the `spring-ai-azure-openai` module and `spring-ai-starter-model-azure-openai` starter were removed. Applications using Azure OpenAI or Microsoft Foundry should migrate to the OpenAI module. Spring AI 1.x projects may still encounter the dedicated Azure starter in that release's documentation.

### 2. Integrating Anthropic Claude

Spring AI integrates Claude through the Anthropic Java SDK. The application requires an API key created in the Anthropic Console. With Spring AI 2.1.x, the starter is `spring-ai-starter-model-anthropic` and connection properties start with `spring.ai.anthropic`.

Example `application-anthropic.yml`:

```yaml
spring:
  ai:
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      timeout: 60s
      max-retries: 2
      chat:
        model: claude-sonnet-4-6
        max-tokens: 4096
```

Set `ANTHROPIC_API_KEY` in your runtime environment or secret store. Never commit API keys to the repository. `model` is the Claude model name supported by Anthropic; it is not an application-defined deployment name. Verify the model list and account access permissions before deploying.

Notable Anthropic configuration properties:

| Property | Role |
| --- | --- |
| `spring.ai.anthropic.api-key` | API key used to authenticate with Anthropic |
| `spring.ai.anthropic.base-url` | Base URL when a compatible endpoint or custom gateway is needed |
| `spring.ai.anthropic.timeout` | Default timeout of the HTTP client created at startup |
| `spring.ai.anthropic.max-retries` | Maximum client-level retry count |
| `spring.ai.anthropic.chat.model` | Claude model ID |
| `spring.ai.anthropic.chat.max-tokens` | Output token limit |
| `spring.ai.anthropic.chat.inference-geo` | Supported processing region such as `us` or `eu`, if data residency control is needed |
| `spring.ai.anthropic.chat.cache-options.*` | Prompt caching configuration according to Anthropic's capabilities |

One important difference in Spring AI 2.1.x is that Anthropic's `temperature`, `top-p`, and `top-k` options have been deprecated and ignored. Do not copy these properties from older examples; if they remain in configuration, the SDK may log warnings and ignore the values.

Claude can support extended thinking, prompt caching, tool calling, images, and PDFs depending on the model and API. JSON Schema structured output in the current integration requires a model supporting that feature—Spring AI documentation mentions Claude Sonnet 4.6 or later—and object schemas must declare `additionalProperties: false`. Verify model prerequisites before enabling features rather than assuming every Claude model shares identical capabilities.

Example using the common API after Spring Boot creates `ChatClient.Builder`:

```java
@Service
public class ClaudeAssistant {

    private final ChatClient chatClient;

    public ClaudeAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("You are a technical assistant. Answer clearly in English.")
            .user(question)
            .call()
            .content();
    }
}
```

This service uses the common abstraction. The specific Claude model is chosen via the starter and Spring Boot configuration. If the application needs multiple providers simultaneously, create explicitly named models/clients and inject the intended bean rather than assuming a default `ChatClient.Builder` will automatically select the desired model.

### 3. Integrating Google Gemini via Google GenAI

Current Spring AI integrates Gemini through Google GenAI. This integration supports two connection modes:

- **Gemini Developer API:** uses an API key from Google AI Studio; well suited for rapid development and prototyping.
- **Vertex AI:** uses a Google Cloud project, location, and Google Cloud credentials; suitable when the application runs in Google Cloud or needs integration with organizational IAM infrastructure.

Both modes use the same `spring-ai-starter-model-google-genai` starter, but do not share the same authentication method. When `spring.ai.google.genai.api-key` is supplied, the client uses the Gemini Developer API. When using Vertex AI, configure `project-id`, `location`, and credentials.

Example Gemini Developer API configuration in `application-gemini.yml`:

```yaml
spring:
  ai:
    google:
      genai:
        api-key: ${GEMINI_API_KEY}
        chat:
          model: gemini-2.5-flash
          temperature: 0.5
          max-output-tokens: 2048
```

Example Vertex AI configuration:

```yaml
spring:
  ai:
    google:
      genai:
        project-id: ${GOOGLE_CLOUD_PROJECT}
        location: ${GOOGLE_CLOUD_LOCATION}
        chat:
          model: gemini-2.5-flash
          temperature: 0.5
          max-output-tokens: 2048
```

In a development environment, you can sign in to Google Cloud and set up Application Default Credentials with `gcloud auth application-default login`. When deploying, prefer workload identity or the runtime environment's credential mechanism; avoid distributing service-account key files if the platform provides keyless authentication. `location` must be a region where the selected model and features are supported.

Common Gemini properties:

| Property | Role |
| --- | --- |
| `spring.ai.google.genai.api-key` | API key for the Gemini Developer API |
| `spring.ai.google.genai.project-id` | Google Cloud project when using Vertex AI |
| `spring.ai.google.genai.location` | Google Cloud region/location for Vertex AI |
| `spring.ai.google.genai.credentials-uri` | URI to credentials when an explicit credential source must be specified |
| `spring.ai.google.genai.chat.model` | Gemini model ID |
| `spring.ai.google.genai.chat.temperature` | Output randomness level; current documentation describes a range of 0.0 to 1.0 |
| `spring.ai.google.genai.chat.top-k` / `top-p` | Sampling parameters supported by the model |
| `spring.ai.google.genai.chat.max-output-tokens` | Output token limit |
| `spring.ai.google.genai.chat.response-mime-type` | Output MIME type, such as `text/plain` or `application/json` |
| `spring.ai.google.genai.chat.safety-settings` | Google GenAI safety filter categories and thresholds |

Gemini is designed for multimodal tasks. Depending on the model and API, prompts can include text, images, audio, video, or PDFs. Check supported media formats, size limits, model IDs, and regions before sending data.

Gemini also has dedicated options such as `thinking-budget` or `thinking-level`. These are two configuration approaches for different model generations and cannot be arbitrarily combined in the same request. For example, current documentation distinguishes thinking budget for certain Gemini 2.5 models and thinking level for Gemini 3.x models. Always verify against the exact model ID in use before setting them.

Google Search grounding is a server-side tool that can be enabled via `google-search-retrieval`. Current Spring AI documentation notes that observing server-side tool invocations is only supported with the Gemini Developer API, not Vertex AI. Do not confuse this feature with tool callbacks registered and executed by the Java application.

### 4. Integrating Azure OpenAI and Microsoft Foundry

Azure OpenAI uses an Azure resource endpoint and a deployment created in Azure AI Foundry / Azure Portal. Distinguish two names:

- **Model name:** the underlying model chosen when creating the deployment, such as a model from the GPT family.
- **Deployment name:** the deployment identifier the application passes when sending requests. This name is set by the resource administrator and may differ from the model name.

If you mistakenly configure the model name where a deployment name is expected, requests may fail with a deployment-not-found error even though the model is deployed.

#### Configuration for Spring AI 1.x

In the Spring AI 1.x branch, there is a dedicated Azure OpenAI starter. Example with API key configuration:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-azure-openai</artifactId>
</dependency>
```

```yaml
spring:
  ai:
    azure:
      openai:
        api-key: ${AZURE_OPENAI_API_KEY}
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

`endpoint` is the Azure resource endpoint, and `deployment-name` is the name of the created deployment. The properties in this example belong to the 1.x Azure OpenAI starter configuration; do not use this exact prefix for Spring AI 2.x.

Spring AI 1.x also supports Microsoft Entra ID in the corresponding configurations. With keyless authentication, provide the endpoint and let the Azure credential chain acquire tokens from the configured environment. Check the guide for your exact minor release and Azure Identity version because automatic credential resolution can vary across versions.

#### Configuration for Spring AI 2.0.2 and later

Starting in Spring AI `2.0.0-M5`, the separate Azure OpenAI module was folded into the OpenAI module. For Spring AI 2.x, use the OpenAI starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Example creating a Microsoft Foundry model using an API key with `OpenAiChatOptions`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FoundryConfiguration {

    @Bean
    ChatModel foundryChatModel(
            @Value("${AZURE_OPENAI_ENDPOINT}") String endpoint,
            @Value("${AZURE_OPENAI_DEPLOYMENT}") String deployment,
            @Value("${AZURE_OPENAI_API_KEY}") String apiKey) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(endpoint)
            .apiKey(apiKey)
            .deploymentName(deployment)
            .microsoftFoundry(true)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
```

The `OpenAiChatModel` and `OpenAiChatOptions` types belong to the `org.springframework.ai.openai` package. This configuration illustrates how to set the endpoint, API key, deployment name, and enable Microsoft Foundry mode using the Spring AI 2.x API. When using Spring Boot auto-configuration instead of manual bean creation, verify the supported properties in your exact minor release.

You can use Microsoft Entra ID instead of an API key. Starting in Spring AI 2.0.2, `AzureOpenAiCredentials` converts an Azure `TokenCredential` into credentials used by the OpenAI Java SDK:

```java
import com.azure.core.credential.TokenCredential;
import com.azure.identity.DefaultAzureCredentialBuilder;
import org.springframework.ai.openai.setup.AzureOpenAiCredentials;

@Configuration
public class FoundryIdentityConfiguration {

    @Bean
    TokenCredential azureTokenCredential() {
        return new DefaultAzureCredentialBuilder().build();
    }

    @Bean
    ChatModel foundryChatModel(
            @Value("${AZURE_OPENAI_ENDPOINT}") String endpoint,
            @Value("${AZURE_OPENAI_DEPLOYMENT}") String deployment,
            TokenCredential azureTokenCredential) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(endpoint)
            .deploymentName(deployment)
            .microsoftFoundry(true)
            .credential(AzureOpenAiCredentials.from(azureTokenCredential))
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
```

With this approach, add the `com.azure:azure-identity` dependency managed by your project's BOM or dependency management. Locally, `DefaultAzureCredential` can use your Azure CLI session; when running on Azure, use managed identity and grant the minimum required role on the resource. Do not configure both an API key and an Entra credential simultaneously unless there is an explicit reason.

Azure-specific items to check:

- The endpoint must belong to the right resource and cloud environment.
- The deployment name must match the exact deployment name in Azure.
- The model, API version, region, and quota must be supported by the Azure resource.
- The account or managed identity must have permission to invoke the deployment.
- If using Entra ID, verify role assignments, tenant, and token audience per Azure guidelines.
- If upgrading from Spring AI 1.x to 2.x, update starters, model classes, and property prefixes per the migration guide; do not just bump the BOM version.

### 5. Using ChatClient and per-provider options

Once the provider is configured, the application service can continue using `ChatClient` for standard chat flows:

```java
String answer = chatClient.prompt()
    .system("Answer in English, and clearly state limitations if data is missing.")
    .user(question)
    .call()
    .content();
```

When provider-specific features are needed, use the corresponding options class such as `AnthropicChatOptions`, `GoogleGenAiChatOptions`, or `OpenAiChatOptions`. These options are not fully interchangeable. For example, Gemini's `thinking-budget` is not a shared property for Anthropic or Azure; similarly, Anthropic's `inference-geo` has no meaning for Gemini.

In recent Spring AI versions, `ChatClient` accepts an options builder to partially override default configuration per request. Example with Gemini:

```java
String answer = chatClient.prompt()
    .user(question)
    .options(GoogleGenAiChatOptions.builder()
        .temperature(0.3)
        .maxOutputTokens(1200))
    .call()
    .content();
```

Method names and builder usage may change across releases. When calling `ChatModel.call(Prompt)` directly, provide a complete options object of the appropriate provider type if the prompt includes options; do not assume the model will merge individual fields with defaults the way `ChatClient` does.

If the application needs to run multiple providers in the same process, create distinct `ChatModel` and `ChatClient` beans with clear names and inject them via `@Qualifier`. Spring profiles are a simple option when each environment only needs one provider. With multiple concurrent providers, avoid relying on an unqualified default bean.

### 6. Comparing capabilities and choosing a provider

| Criterion | Anthropic Claude | Google Gemini | Azure OpenAI / Microsoft Foundry |
| --- | --- | --- | --- |
| Where credentials are managed | Anthropic Console | Google AI Studio or Google Cloud IAM | Azure resource or Microsoft Entra ID |
| Identifier for calling models | Claude model ID | Gemini model ID | Deployment name (with resource endpoint) |
| Multimodal data | Images and PDFs depending on model/API | Images, audio, video, PDFs depending on model/API | Depends on the deployed model and supported API |
| Model controls | Max tokens, thinking, caching, service tier, and custom options | Temperature, top-k/top-p, thinking, safety settings, and custom options | Token limits, response format, tool calling, and OpenAI model options |
| Keyless authentication | Not the standard Anthropic API configuration flow in this example | Vertex AI with Google Cloud credentials | Microsoft Entra ID and managed identity |
| Common pitfalls | Using sampling properties deprecated in newer releases | Confusing Developer API key with Vertex AI credentials or regions | Confusing model name with deployment name; using the old Azure starter in Spring AI 2.x |

No single provider is always best for every application. Choose based on actual models and features, data residency, authentication mechanisms, enterprise policies, deployment regions, cost, rate limits, and operational readiness. If you need to switch providers, retest features that use provider-specific options because common abstractions do not guarantee identical behavior.

### 7. Testing configuration before going to production

After configuring, verify layer by layer:

1. **Dependencies:** starter and BOM belong to the same release train; no legacy artifacts are mixed with newer modules.
2. **Credentials:** secrets exist in the proper runtime environment; keys are never logged.
3. **Connection:** endpoint, project/location, or deployment name points to the right resource.
4. **Model:** model ID/deployment exists, is authorized, and supports features required by the application.
5. **Options:** token limits, temperature, thinking, JSON mode, and tool choice are supported by the active model.
6. **Response:** inspect content, metadata, token usage, finish reason, and provider errors.
7. **Resilience:** timeouts and retries are bounded; authentication failures or invalid requests are never retried indefinitely.

You can write context tests to confirm provider beans are created without making network calls. For integration smoke tests, send a short prompt to a dedicated test account/model and cap spending. Never assert that generated text matches identically across runs; assert contracts such as non-empty responses, valid schemas, or required metadata.

Never put real API keys into test files or CI logs. Use pipeline secrets, a dedicated test profile, or mock `ChatModel` to test application logic without calling external services on every build.

### 8. Common configuration errors

| Symptom | Possible causes | Resolution |
| --- | --- | --- |
| `401` or `403` | Invalid API key, expired credentials, or missing role | Check secret, tenant, permissions, and authentication method |
| `404` or model/deployment not found | Wrong model ID, deployment name, endpoint, or region | Cross-check resource and model deployment in the portal/provider console |
| `400` due to invalid option | Sending a parameter unsupported by the model or API version | Remove unsupported options and consult docs for the specific model |
| Gemini fails to authenticate | Using an API key in Vertex AI mode or missing project/location | Pick either Developer API or Vertex AI and configure matching credentials |
| Claude warns about temperature/top-p/top-k | Configuration copied from an older release | Remove deprecated properties in Spring AI 2.1.x |
| Azure starter fails to resolve in Spring AI 2.x | Dedicated Azure OpenAI starter was removed | Use the OpenAI starter and configure Microsoft Foundry per the new release |
| Azure returns deployment not found | Using model name instead of deployment name | Use the exact deployment name created in Azure |
| `ChatModel` or `ChatClient` bean not found | Missing starter, auto-configuration not matching, or multiple models present | Check dependencies, condition report, beans, and qualifiers |

### 9. Provider-specific references

Artifact names, properties, and model capabilities may continue to evolve. When updating dependencies, consult documentation matching your project's release train:

- [Spring AI Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI Google GenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/google-genai-chat.html)
- [Spring AI OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI Azure OpenAI integration note](https://docs.spring.io/spring-ai/reference/api/chat/azure-openai-chat.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 1.0 Azure OpenAI configuration](https://docs.spring.io/spring-ai/reference/1.0/api/chat/azure-openai-chat.html)
- [AzureOpenAiCredentials API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/openai/setup/AzureOpenAiCredentials.html)

### Summary

Anthropic uses an API key and Claude model ID; Gemini lets you choose between a Gemini Developer API key and Vertex AI with Google Cloud credentials; Azure OpenAI requires an endpoint, deployment name, and either an API key or Microsoft Entra ID. Spring AI keeps a common chat API so application services can swap providers more easily, yet starters, property prefixes, authentication, and model options remain provider-specific. In particular, note the Azure OpenAI change starting in Spring AI `2.0.0-M5` so you select the right module and avoid mixing 1.x configuration into 2.x projects.
