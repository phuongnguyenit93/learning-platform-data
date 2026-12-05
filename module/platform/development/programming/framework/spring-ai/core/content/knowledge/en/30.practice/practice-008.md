# Switching Between a Local Model and a Remote Provider

In this hands-on exercise, you will build a Spring Boot application that can run the same chat feature with two options: a model running locally via Ollama and a hosted model via the OpenAI API. You will switch between them using Spring profiles and configuration while keeping the business service using `ChatClient` unchanged.

After this lab, you will be able to explain the differences between running locally and remotely, configure each provider, choose a provider at application startup, test real requests, and evaluate trade-offs around privacy, latency, machine resources, and cost. This exercise uses Spring AI 2.1.0; choose a compatible Spring Boot version according to the project's compatibility matrix.

## 1. Target Outcome

The application exposes a `POST /api/chat` endpoint. When running with the `local` profile, requests are sent to Ollama on your machine or internal network. When running with the `remote` profile, the same endpoint sends requests to OpenAI. The controller and service do not need to know which provider is active.

```mermaid
flowchart TD
    A[POST /api/chat] --> B[ChatService]
    B --> C[ChatClient]
    C --> D{Spring profile}
    D -->|local| E[OllamaChatModel]
    D -->|remote| F[OpenAiChatModel]
    E --> G[Local Ollama runtime]
    F --> H[OpenAI API]
    G --> I[Chat response]
    H --> I
    I --> J[JSON response]
```

In this lab, only one chat model is auto-configured per run. This is environment/deployment-level provider switching. If your application needs to call both local and remote models in the same process or choose a model per request, see the extension section at the end of the exercise.

## 2. Prepare the Environment

You need:

- JDK and Maven Wrapper of your Spring Boot project.
- Spring AI BOM 2.1.0 with a compatible Spring Boot version.
- Ollama installed locally to run a local model.
- A valid OpenAI API key for the remote profile.
- A terminal capable of running the application on port `8080`.

Check Java and the Maven Wrapper:

```bash
java -version
./mvnw -version
```

On Windows PowerShell, use `java -version` and `./mvnw.cmd -version`.

### 2.1. Prepare Ollama

Install Ollama from the official site, start the service, and pull a model suited to your hardware. For example:

```bash
ollama pull llama3.2
ollama list
```

Verify Ollama is listening at `http://localhost:11434`. If your application runs inside a Docker container, `localhost` inside the container refers to the container itself; use the Ollama service hostname or appropriate host address for your environment.

A local model needs sufficient RAM/VRAM and context window for prompts. Larger models may yield better quality on some tasks, but start more slowly, consume more resources, and may not run on low-spec machines.

### 2.2. Prepare the Remote Provider

Create an API key in the OpenAI dashboard and store it in the `OPENAI_API_KEY` environment variable. Do not commit keys to Git, do not write keys in `application-remote.yml`, and do not send keys from the browser to the backend as part of a chat request.

Remote APIs require Internet connectivity and may incur usage-based charges. Only send data authorized for processing by an external provider; for internal or personal data, apply classification, minimization, and masking rules before sending.

## 3. Add Dependencies for Both Providers

In a Maven project, import the Spring AI BOM and add both starters. The BOM manages module versions to avoid version mismatches across Spring AI components.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

If your project already imports the Spring AI BOM or uses Spring Boot dependency management, do not add a second BOM. Simply add both starters to your existing `dependencies`. For Gradle, the equivalent configuration is:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.ai:spring-ai-starter-model-ollama"
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
```

Both starters sit on the classpath, while profile configuration determines which chat provider is enabled for the current run.

## 4. Configure the Local and Remote Profiles

Create three configuration files in `src/main/resources`.

### 4.1. `application.yml`

The shared file sets the default profile to `local`:

```yaml
spring:
  application:
    name: provider-switch-lab
  profiles:
    default: local

server:
  port: 8080
```

### 4.2. `application-local.yml`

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
      init:
        pull-model-strategy: never
```

`spring.ai.model.chat: ollama` selects Ollama auto-configuration. `base-url` points to the Ollama server; `chat.model` is the pulled model name. `pull-model-strategy: never` requires preparing the model before startup, avoiding unexpected model download delays when the application starts.

### 4.3. `application-remote.yml`

```yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: gpt-5-mini
```

`spring.ai.model.chat: openai` selects OpenAI chat auto-configuration. The API key comes from an environment variable. The model ID is an illustrative configuration; replace it with a model your project and account are permitted to use. Do not arbitrarily add `temperature`: some reasoning models do not support this parameter.

If `OPENAI_API_KEY` is not set, the `${OPENAI_API_KEY}` placeholder cannot be resolved and the application will fail with a configuration error. Provide the secret before starting the `remote` profile; do not substitute a fake key to run real requests.

> In Spring AI 2.1, enabling/disabling chat auto-configuration is controlled by `spring.ai.model.chat`. The properties `spring.ai.ollama.chat.enabled` and `spring.ai.openai.chat.enabled` have been removed; do not use them in new configurations.

## 5. Write a Service That Depends Only on ChatClient

Create `ChatClient` from the builder provided by Spring AI auto-configuration. Since each profile activates only one `ChatModel`, the builder is bound to the corresponding model.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("You are a technical assistant. Answer in English, clearly and accurately.")
                .build();
    }
}
```

The service does not import `OllamaChatModel`, `OpenAiChatModel`, or provider-specific options classes:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ChatService {

    private final ChatClient chatClient;

    public ChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String message) {
        return chatClient.prompt()
                .user(message)
                .call()
                .content();
    }
}
```

This is the key point of the lab: the same `chatClient.prompt()` call routes to the model selected by the Spring profile and `spring.ai.model.chat`. If the service starts checking `if (provider == "ollama")` to build separate prompts, reconsider why that difference belongs at the business layer.

## 6. Create an Endpoint to Test Both Modes

Create the request record:

```java
public record ChatRequest(String message) {
}
```

Create the controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatService chatService;

    public ChatController(ChatService chatService) {
        this.chatService = chatService;
    }

    @PostMapping
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request.message() == null || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "message must not be blank");
        }

        return new ChatReply(chatService.answer(request.message()));
    }

    public record ChatReply(String answer) {
    }
}
```

The endpoint returns the same JSON contract whether the model runs locally or remotely. In a real application, add authentication, request size limits, rate limiting, and business validation.

## 7. Run with the Local Model

Ensure Ollama is running and the model is in the list:

```bash
ollama list
```

If `llama3.2` is not present yet, pull the model:

```bash
ollama pull llama3.2
```

Start the application with the `local` profile:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

On Windows:

```powershell
./mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=local
```

Send a request:

```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Explain dependency injection in Spring Boot with a short example."}'
```

You can also open another terminal and run `ollama ps` to see which model is currently loaded. The first call may be slower because the runtime must load weights into RAM/VRAM; subsequent requests may be faster while the model remains in memory.

## 8. Run with the Remote Provider

Set the API key in the environment before starting. Example on macOS/Linux:

```bash
export OPENAI_API_KEY="your-api-key"
./mvnw spring-boot:run -Dspring-boot.run.profiles=remote
```

On Windows PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
./mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=remote
```

Send the exact same request from the previous step. The controller, service, and JSON contract remain unchanged. The difference lies in the profile, model, endpoint, and credentials.

When finished, remove the environment variable from the terminal session if no longer needed:

```powershell
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
```

Never print API key values to logs or include them in screenshots, commits, or support tickets.

## 9. Switch Providers Without Changing Code

You can switch using any of the following methods:

| How You Run | Selected Profile | Chat Model |
|---|---|---|
| No profile passed, uses `spring.profiles.default` | `local` | Ollama |
| `-Dspring-boot.run.profiles=local` | `local` | Ollama |
| `-Dspring-boot.run.profiles=remote` | `remote` | OpenAI |
| `SPRING_PROFILES_ACTIVE=remote` | `remote` | OpenAI |

The profile is determined at application startup. After changing the profile, you must restart the application so Spring creates the application context with the corresponding `ChatModel`. Do not mutate `spring.ai.model.chat` during a request and expect auto-configuration to recreate beans immediately.

When configuring via environment/containers, you can set `SPRING_PROFILES_ACTIVE=remote` and `OPENAI_API_KEY` in the deployment's secrets/environment. For local environments, use `SPRING_PROFILES_ACTIVE=local` and an Ollama address reachable from the application's network namespace.

## 10. Compare Both Modes with the Same Prompt Suite

Run the same set of prompts locally and remotely, for example:

1. Explain a Spring concept in 5 sentences.
2. Convert a short description into a JSON list containing `title`, `summary`, and `tags`.
3. Find a bug in a short Java snippet and propose a fix.
4. Answer a question based solely on provided context.

Record the following metrics:

| Metric | How to Observe |
|---|---|
| Time to first response | Time from sending the request to receiving the first response |
| Total latency | Total time to process the request |
| Output quality | Accuracy, completeness, adherence to requirements, and format compliance |
| Local resource usage | RAM, VRAM, CPU/GPU, and model loading time |
| Network dependency | Whether Internet is required, network latency, and endpoint reachability |
| API usage/cost | Token usage and cost from the remote provider |
| Privacy boundary | Which data leaves the local machine/internal network |

Do not compare quality based on a single answer. LLMs have non-deterministic output; use multiple representative prompts and a fixed evaluation rubric. When comparing latency, run multiple iterations, distinguish cold-start model loading from warmed-up calls, and record exact model IDs and configurations.

## 11. Verify Which Model and Provider Were Actually Selected

You can observe active profiles using Spring Boot Actuator or startup configuration logs. If adding Actuator, expose only necessary endpoints and secure management endpoints.

A simple lab approach is logging the profile and provider selector without logging secrets:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ProviderStartupInfo {

    private static final Logger log =
            LoggerFactory.getLogger(ProviderStartupInfo.class);

    @Bean
    ApplicationRunner logProvider(Environment environment,
            @Value("${spring.ai.model.chat}") String chatProvider) {
        return args -> {
            String[] profiles = environment.getActiveProfiles();
            if (profiles.length == 0) {
                profiles = environment.getDefaultProfiles();
            }
            log.info("AI chat provider={}, selectedProfiles={}",
                    chatProvider, String.join(",", profiles));
        };
    }
}
```

This code checks both active and default profiles: when `local` is used via `spring.profiles.default`, `Environment.getActiveProfiles()` may be empty. This is configuration information, not proof that the provider has successfully processed requests. Send a smoke test request and check the corresponding provider's logs/metrics. Do not log prompts, responses, or API keys solely to confirm connectivity.

When comparing usage, retrieve `ChatResponse` instead of only the content string:

```java
var response = chatClient.prompt()
        .user(message)
        .call()
        .chatResponse();

var metadata = response.getMetadata();
var usage = metadata == null ? null : metadata.getUsage();
if (usage != null) {
    log.info("promptTokens={} completionTokens={} totalTokens={}",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
```

Usage availability depends on adapter/provider capabilities; missing data should be recorded as unavailable rather than defaulting to 0. For local models, API token costs may not apply, but latency and hardware resources should still be measured.

## 12. Test Configuration per Profile

You can write a context test for each profile to catch configuration errors or missing beans. These tests do not need to call a real model:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("local")
class LocalProviderContextTest {

    @Autowired
    ChatClient chatClient;

    @Test
    void createsChatClientForLocalProfile() {
        assertThat(chatClient).isNotNull();
    }
}
```

Create a similar test with `@ActiveProfiles("remote")`. The remote test may need `OPENAI_API_KEY` declared in the test environment or test properties. Do not put real keys in source code. Context tests only verify wiring; they do not prove Ollama is running or that the API key has permission to call the model.

To verify real connectivity, run separate smoke tests per profile and clearly mark them as integration tests that may consume resources or incur cost:

- Local: call the pulled Ollama model and verify a non-empty response.
- Remote: call the hosted model using an authorized CI environment key, keep output short, and monitor usage.
- Failure path: stop Ollama or use an invalid endpoint/key in a dedicated test environment to verify error reporting.

## 13. Troubleshoot Common Errors

| Symptom | Cause | How to Fix |
|---|---|---|
| Ollama model not found | Model not pulled yet or wrong name in YAML | Run `ollama list`, `ollama pull`, and match the exact model ID |
| Connection refused to `localhost:11434` | Ollama not running or app in a container on a different network | Start Ollama and adjust base URL to match network topology |
| Remote returns 401/403 | Wrong, expired, or unauthorized API key | Check secret and project permissions; do not fall back to local to hide auth errors |
| Remote returns 429 | Rate limit or quota exceeded | Reduce concurrency, check quota, and retry per `Retry-After` if present |
| Startup fails to resolve `ChatModel` | No provider enabled or `spring.ai.model.chat` misconfigured | Check active profile and selector value |
| Multiple `ChatModel` beans cause ambiguity | Multiple auto-configurations active or custom beans lack `@Primary` | For this lab enable only one provider; if running simultaneously, configure multiple models explicitly |
| App runs local even though remote was intended | Remote profile not activated or wrong environment variable | Check `SPRING_PROFILES_ACTIVE` and startup logs |
| Answers differ widely | Different models, tokenizers, prompt handling, and sampling | Use the same rubric, record model ID/options, and do not expect identical output |
| Local responds slowly on first request | Model must load into RAM/VRAM or machine lacks resources | Warm up, pick a smaller model, or scale hardware |
| Remote works but local does not | Providers differ in capabilities or behavior | Check model capabilities, context limits, and Ollama-specific options |

## 14. Extension Exercises

### Exercise A — Switch Profiles via Environment Variable

1. Run local without passing a profile, confirming `local` is the default.
2. Run remote using `SPRING_PROFILES_ACTIVE=remote`.
3. Keep the request identical and compare results.
4. Record the model ID, latency, and usage for each run.

**Completion criteria:** the same endpoint works with both providers; no controller/service changes when switching profiles.

### Exercise B — Add Model Selection to Configuration

Change the local model name in `application-local.yml` to another pulled Ollama model. Change the remote model to another model ID your account is allowed to call. Re-run the same prompt suite and record changes in latency, quality, and capability errors.

**Completion criteria:** models are selected purely via configuration; the application reports clear errors if a model does not exist or the provider does not support the request.

### Exercise C — Create an Evaluation Table

Build a table with at least 10 representative prompts. Score each output on a 1–5 rubric for accuracy, completeness, format compliance, and source faithfulness. Record latency and remote cost. Compute average scores and inspect where local and remote differ significantly.

**Completion criteria:** repeatable data to decide which tasks fit local models and which require a remote provider.

## 15. When Should You Run Local, Remote, or Both?

| Criterion | Local with Ollama | Remote Provider |
|---|---|---|
| Sensitive data | Can stay on local machine/internal network if entire pipeline is local | Must evaluate data sent to provider and processing terms |
| Infrastructure | Requires RAM/VRAM, model storage, and runtime management | Requires Internet, credentials, and quota |
| Startup | May take time to load model | No need to download weights into the application |
| Latency | Depends on hardware, model size, and local load | Depends on network, provider, and service queues |
| Quality | Depends on local model and machine resources | Can select larger or specialized hosted models |
| Cost | Infrastructure and electricity; not necessarily free | API usage, quota, tiers, and service fees |
| Operations | Self-manage models, versions, disk space, and updates | Manage keys, quotas, availability, and API changes |

Local fits when you need data control, offline testing, or tasks adequately served by modest models. Remote fits when you need hosted models, prefer not to operate weights, or need capabilities local hardware cannot support. A system can combine both, but routing decisions must be based on data classification, capabilities, cost, and SLAs.

## 16. Extension: Using Local and Remote Simultaneously in One Process

Profiles in this lab select one provider at startup. If business requirements demand calling both within the same JVM, declare multiple named `ChatModel`/`ChatClient` beans and inject them with `@Qualifier`. When building clients from different model types, use `ChatClientBuilderConfigurer` to preserve Spring AI customizers and observability; do not build a builder arbitrarily and accidentally bypass observability configuration.

When multiple `ChatModel` beans exist, the auto-configured `ChatClient.Builder` may encounter ambiguity because it does not know which model is the default. Choose `@Primary` or define builders/clients explicitly. Refer to the Spring AI 2.1.0 "Working with Multiple Chat Models" guide before migrating from a single-provider profile setup to a multi-client architecture.

If selecting providers per request, do not let users submit arbitrary bean names or URLs. Use a backend-managed enum/allowlist, verify access permissions, and route only to configured models. Never send sensitive data to a remote provider merely because the client requested it.

## 17. Lab Completion Checklist

- [ ] Added Ollama and OpenAI starters under the same Spring AI BOM.
- [ ] Prepared a local model in Ollama and confirmed the server is reachable.
- [ ] Stored the OpenAI API key in an environment variable/secret.
- [ ] Created `application-local.yml` and `application-remote.yml`.
- [ ] Used `spring.ai.model.chat` to select the provider.
- [ ] Created a shared `ChatClient` and service used by both profiles.
- [ ] Called the same endpoint while running local and remote.
- [ ] Confirmed active profile/provider in startup logs.
- [ ] Recorded latency, quality, usage, and resource consumption.
- [ ] Tested missing model, connection, credential, and quota errors.
- [ ] Did not commit or log the API key.
- [ ] Evaluated which data is permitted to be sent to the remote provider.
- [ ] Understood that switching profiles requires restarting the application.

## References

- [Spring AI 2.1.0 – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.0 – OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/api/chatclient.html#working-with-multiple-chat-models)
- [Spring AI 2.1.0 – Project Setup and BOM](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Ollama – Download and Model Library](https://ollama.com/)

## Conclusion

You have built a Spring AI application capable of switching between local Ollama and remote OpenAI using Spring profiles. `ChatClient` stays unchanged in the business layer, while `spring.ai.model.chat` and provider-specific properties determine which model is auto-configured at startup. When choosing between local and remote, weigh privacy, hardware, latency, capabilities, and cost. If you need multiple models concurrently, move to explicitly named `ChatModel` and `ChatClient` beans while keeping observability and routing controls on the backend.
