# Making the First Call and Verifying Connectivity

After adding Spring AI to a Spring Boot application, the most important verification step is sending a real chat request to the configured model and receiving a valid response. A successful application startup only proves that the Spring context and required beans can be created; it does not prove that the API key is valid, the endpoint is reachable, the model exists, or the provider accepts requests.

This lesson sets up a first call via `ChatClient`, demonstrates the lower-level call using `ChatModel`, and guides you through verifying connectivity with a remote provider or local runtime. The examples use Spring AI 1.x API conventions. Starter names, properties, and packages must be cross-checked against the Spring AI version compatible with your project's Spring Boot release.

## 1. Prepare Before Calling the Model

Before writing code, identify four details:

1. **Provider or runtime:** for example, the remote OpenAI service or Ollama running in a team-managed environment.
2. **Model ID:** the model name that your account or runtime is actually authorized to use.
3. **Credentials:** API key, token, or authentication mechanism appropriate for the provider.
4. **Endpoint address and networking:** whether the application can reach the endpoint through DNS, proxy, firewall, and TLS.

Not every model supports the same capabilities. For the first call, choose a text-capable chat model and use a simple prompt. Capabilities such as streaming, tool calling, JSON schema, or vision can be tested in subsequent lessons.

## 2. Add the Spring AI Dependency

Spring AI provides a separate starter for each provider. Use the Spring AI BOM to manage module versions consistently instead of selecting independent versions for each dependency.

Maven example for an application using OpenAI:

```xml
<properties>
    <spring-ai.version>1.0.0</spring-ai.version>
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

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

`1.0.0` here is an illustrative version for the Spring AI 1.x line. Select a Spring AI version supported by your project's Spring Boot version and check the migration guide if upgrading from a milestone or older release train. Some older releases used different artifact names, so do not copy dependencies across versions without verifying.

If using Ollama, replace the OpenAI starter with the corresponding starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Add only the starters your application needs. If multiple providers create `ChatModel` beans simultaneously, specify explicitly which bean gets injected or scope configurations using profiles. Never let model selection depend on bean initialization order.

## 3. Configure a Remote Provider

With the OpenAI starter, configure the API key and model in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Placeholders require the deployment environment to supply values. If a variable is missing, Spring Boot may raise an error while loading configuration or when initializing the component that consumes the value, depending on how the property is bound. Never write API keys directly into committed config files, source code, container images, or logs.

Set environment variables before running the application. For example, in PowerShell:

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"
$env:OPENAI_CHAT_MODEL = "<authorized-model-id>"
./mvnw spring-boot:run
```

In a Bash-style shell:

```bash
export OPENAI_API_KEY="<your-api-key>"
export OPENAI_CHAT_MODEL="<authorized-model-id>"
./mvnw spring-boot:run
```

Replace placeholders with values provisioned via your organization's secret management channel. Setting variables this way applies only to the current shell session. For deployment environments, use a secret manager or the platform's secret injection mechanism; avoid passing keys as CLI arguments recorded in shell history or pipeline logs.

## 4. Configure a Local Runtime with Ollama

To run models in an organization-managed environment, you can use Ollama as an example of a runtime exposing an HTTP API. Install and start Ollama, then pull a model suited to your machine's resources.

```bash
ollama pull llama3.2
ollama serve
```

By default, Ollama's API listens on `http://localhost:11434`. Configure Spring AI:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

If the application and Ollama run in two separate containers, `localhost` inside the application container points to the application container itself. In that case, use the Ollama service's hostname on the shared network, such as `http://ollama:11434`, and ensure the port is reachable under network policies. The model must be pulled on the exact runtime the application calls; having a model on a development machine does not mean it exists on another server.

## 5. Make the First Call with ChatClient

`ChatClient` is the fluent API suited for most conversational flows in an application. The provider starter typically auto-configures `ChatClient.Builder` based on the `ChatModel` created from configuration. You can inject the builder into a service and build the client:

```java
package com.example.ai;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String message) {
        return chatClient.prompt()
            .system("You are a technical assistant. Answer concisely in English.")
            .user(message)
            .call()
            .content();
    }
}
```

The fluent chain makes each step clear:

- `prompt()` starts building a request.
- `system(...)` sets the system instruction for the call.
- `user(...)` adds the user message content.
- `call()` executes a synchronous call to the model.
- `content()` extracts the text content of the response.

Calling `call()` can wait on the network and model inference for a noticeable duration. Do not invoke it on latency-sensitive threads without designing proper timeouts, concurrency limits, and error handling.

### 5.1. Create a Test Endpoint in Development

To test from outside the application, you can add a small POST endpoint. Protect this endpoint behind appropriate authentication and enable it only in development or test environments.

```java
package com.example.ai;

public record ChatRequest(String message) {
}
```

```java
package com.example.ai;

public record ChatReply(String content) {
}
```

```java
package com.example.ai;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @PostMapping("/chat")
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request.message() == null || request.message().isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "message must not be blank");
        }

        return new ChatReply(aiChatService.ask(request.message()));
    }
}
```

Send a test request with curl:

```bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Reply with exactly one word: READY"}'
```

If connectivity and configuration are correct, the JSON response will contain a `content` field generated by the model. Do not assert that the response must equal `READY` verbatim in every case; the model may add punctuation or phrase it differently. For a smoke test, verifying that the response is non-empty and the request completes successfully is sufficient.

This sample endpoint is not a production-ready API. Before deploying, add authentication, authorization, request size caps, rate limiting, timeouts, and standardized error handling. Never allow anonymous users to invoke an endpoint that incurs provider costs.

## 6. Low-Level Calls with ChatModel and Reading ChatResponse

When you need direct access to the response and metadata, inject `ChatModel`. `Prompt` encapsulates the outgoing messages; `ChatResponse` holds the result and response metadata supported by the provider.

```java
package com.example.ai;

import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LowLevelAiChatService {

    private final ChatModel chatModel;

    public LowLevelAiChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String ask(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Answer in English."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

In this example, the application constructs the messages and `Prompt` directly, then calls `ChatModel.call(...)`. When you need to inspect metadata, keep the `ChatResponse` and read the metadata fields according to your version's API. Some providers do not return complete usage or finish-reason details; never assume every field is populated.

`ChatClient` and `ChatModel` typically share the underlying model configured by Spring AI. Choose `ChatClient` when you want concise code that easily composes templates, advisors, or output converters. Choose `ChatModel` when you need direct control over `Prompt`, `ChatResponse`, or lower-level processing.

## 7. Verify Connectivity Properly

A single successful call to the model verifies multiple components at once: the application loaded its configuration, the model bean was created, credentials were accepted, the endpoint is reachable, the model processed the request, and the adapter parsed the response.

Verify in sequence:

1. **Application startup:** Spring Boot loads the right profile and creates the `ChatClient.Builder` or `ChatModel` bean.
2. **Configuration supplied:** environment variables are present in the exact process running the app; model ID and endpoint match the provider.
3. **Endpoint reachable:** DNS, proxy, firewall, TLS, and container networking permit the connection.
4. **Real request completes:** call the test endpoint or integration test and receive a non-empty response.
5. **Response handled by application:** the controller returns the expected HTTP status and response body without leaking secrets or unintended internal details.

Do not treat the application's health check as absolute proof that the model is ready. Liveness should usually only confirm the process is alive. Readiness can inspect dependencies according to operational policy, but calling the model on every health check costs money, consumes quota, and increases load. If a model probe is needed, use a separate check with bounded frequency and short timeouts.

### 7.1. Controlled Smoke Test

You can write an integration test that runs only when credentials are configured in the environment. For example:

```java
package com.example.ai;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Tag("integration")
@EnabledIfEnvironmentVariable(named = "OPENAI_API_KEY", matches = ".+")
class AiChatServiceIT {

    @Autowired
    private AiChatService aiChatService;

    @Test
    void shouldReachConfiguredModel() {
        String answer = aiChatService.ask("Answer concisely in English.");

        assertThat(answer).isNotBlank();
    }
}
```

This is a real integration test: it sends a request to the provider and can incur costs or consume quota. Tag it separately, run it intentionally in an appropriate environment, and never put API keys in source control. When testing a local model, use the corresponding environment condition and ensure the runtime already serves the required model.

## 8. Diagnosing Connection Failures

When a request fails, classify the error by layer rather than blindly increasing timeouts or switching models at random.

| Symptom | Possible cause | How to check |
|---|---|---|
| Cannot create `ChatModel` or `ChatClient.Builder` bean | Missing starter, version mismatch, auto-configuration disabled, or conflicting beans | Check dependency tree, BOM, active profile, and startup logs |
| Missing API key or `401` authentication error | Environment variable not passed to the process, wrong key, or revoked/expired key | Check variable names and secret injection; do not print key values to logs |
| `403` permission error | Account or key lacks permission to use the model/project/endpoint | Check account permissions and provider policies |
| Model not found or unsupported | Wrong model ID, model not provisioned, or unavailable at that endpoint | Cross-check model ID and access permissions with the provider |
| `429` or quota error | Rate limit, quota, or billing balance exceeded | Check quota, concurrency limits, and retry policy |
| Timeout, DNS, or TLS error | Wrong endpoint, blocked network, proxy, or untrusted certificate | Verify URL, DNS, proxy, firewall, and trust store from the app's runtime environment |
| Ollama not responding | Runtime not running, wrong base URL, or model not pulled | Check process status, endpoint, and model list in the target runtime |
| Empty response or conversion error | Provider returned unexpected payload, model truncated/filtered, or incompatible adapter | Record safe status and metadata; inspect model, token limits, and starter version |

Error handling principles:

- Never retry authentication errors, configuration errors, or invalid model IDs in an infinite loop.
- For transient errors like rate limits or service busy, retry only with bounded attempts and backoff; honor retry hints from the provider when present.
- Configure appropriate timeouts and cap concurrent requests so a slow provider does not exhaust application threads or queues.
- Return standardized errors to clients; never expose raw stack traces, API keys, authentication headers, or internal provider responses.
- Log correlation ID, provider, model, latency, error category, and relevant status; mask prompts, personal data, and secrets.

## 9. Checklist Before Declaring Connectivity Ready

- [ ] Spring Boot and Spring AI versions are compatible; starters are managed by the BOM.
- [ ] Selected the right provider/runtime and an authorized model ID.
- [ ] Credentials are injected via environment variables or a secret manager, not in source code.
- [ ] Endpoint is reachable from the exact environment running the application.
- [ ] A real call via `ChatClient` or `ChatModel` returns valid content.
- [ ] The application configures timeouts, load limits, and provider error handling.
- [ ] Test endpoints are protected and cannot trigger unexpected costs.
- [ ] Logs and telemetry do not leak credentials or sensitive data.

Once these steps are complete, your application has a working baseline connection to the model. This serves as the foundation for building prompt templates, streaming, structured output, multimodality, and more complex AI workflows. Each additional capability must be verified individually, because a successful text chat connection alone does not prove the provider supports every feature.
