# Testing with a Local Model

Spring AI can call AI models running directly on a developer machine or inside an internal network. A convenient practice is to use **Ollama** as a local runtime: Ollama downloads and manages models and exposes a local HTTP API, while the Spring Boot application connects through the Spring AI Ollama starter. This lets you experiment with `ChatModel` and `ChatClient` without needing an API key for a cloud AI service.

This lesson walks through running a local chat model, testing the runtime independently, connecting from Spring Boot, sending prompts, spotting common errors, and understanding the limits of bringing a local setup into shared environments. The example uses `llama3.2`; you can substitute another Ollama-supported model if your machine has sufficient resources.

## 1. Architecture of the Test Run

In this hands-on setup, there are three components:

- **Model**: the downloaded model weights, such as `llama3.2`. Size, RAM/VRAM consumption, and model capabilities depend on the variant and quantization.
- **Ollama**: the runtime that manages models and exposes an HTTP API. By default, the local API listens on `http://localhost:11434`.
- **Spring Boot application**: uses the Spring AI Ollama integration to translate `ChatClient` or `ChatModel` calls into requests sent to Ollama.

```mermaid
flowchart LR
    U[Client / developer] --> APP[Spring Boot application]
    APP --> SA[Spring AI ChatClient / ChatModel]
    SA --> HTTP[HTTP API localhost:11434]
    HTTP --> O[Ollama runtime]
    O --> M[Local model]
    M --> O
    O --> HTTP
    HTTP --> SA
    SA --> APP
    APP --> U
```

Here, a local model means inference runs via a runtime on a machine or server under your control. This is not training a model from scratch. Pulling the model initially may still require Internet access; once downloaded, inference calls can run without connecting to a cloud AI service.

## 2. Prepare the Environment

### 2.1. Install Ollama

Download and install Ollama for your operating system from the [Ollama website](https://ollama.com/download). After installation, open a new terminal and verify the CLI:

```powershell
ollama --version
```

On Windows and macOS, the Ollama desktop app may automatically start the background runtime after login. On Linux or manual installations, you may need to start the service with:

```bash
ollama serve
```

If the runtime is already running, `ollama serve` may report that the port is already in use. In that case, check the existing application/service before starting another process.

### 2.2. Check Machine Resources

Before pulling a model, inspect available RAM, disk space, and GPU/VRAM if present. Larger models or longer contexts require more memory; with insufficient resources, the runtime may run slowly, fall back to CPU, or fail to load the model.

When choosing a model for testing, prefer a smaller variant suited to your hardware. Tag names can indicate version or quantization; review model details in the Ollama library and check license terms before using a model in production.

### 2.3. Pull a Model

Pull the `llama3.2` example:

```powershell
ollama pull llama3.2
```

This command downloads the model locally and may take time depending on model size and network speed. List available models:

```powershell
ollama list
```

You can start an interactive chat session to confirm the model runs:

```powershell
ollama run llama3.2
```

Enter a question, observe the answer, and type `/bye` to exit the interactive session. If `ollama run` has to download the model first, wait for the download to finish.

## 3. Verify Ollama Before Configuring Spring Boot

Test the runtime independently first. That way, if the application fails to connect, you know the problem likely lies in Spring AI configuration or networking between the two processes.

### 3.1. Check the Tags API

In PowerShell:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://localhost:11434/api/tags'
```

The JSON response lists the models recognized by Ollama. If you cannot connect, verify Ollama is running and that the host and port are correct.

### 3.2. Send a Direct Chat Request

You can test the chat API without going through Spring AI:

```powershell
$body = @{
    model = 'llama3.2'
    messages = @(
        @{ role = 'user'; content = 'Explain Spring AI in two sentences.' }
    )
    stream = $false
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post `
    -Uri 'http://localhost:11434/api/chat' `
    -ContentType 'application/json' `
    -Body $body
```

On success, the response includes the generated message content along with status/usage fields depending on the runtime version. Setting `stream` to `false` returns a single complete JSON response, which is convenient for an initial check.

If the tags API works but the chat API reports model not found, compare the model name in `ollama list` with the request's `model` field. The model name must include the matching tag if pulled with a specific tag.

## 4. Add Spring AI Ollama to the Application

### 4.1. Declare Dependencies

Use the Spring AI BOM to align Spring AI module versions. Maven example:

```xml
<properties>
    <spring-ai.version>YOUR_SPRING_AI_VERSION</spring-ai.version>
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
        <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>
</dependencies>
```

Replace `YOUR_SPRING_AI_VERSION` with a Spring AI version compatible with your project's Spring Boot version. Use Spring Initializr or the compatibility matrix in Spring AI documentation to select a release train; do not mix starters across versions. Some older projects used different starter names, so follow the guide for the exact version managed in your build.

If the project uses Gradle, the corresponding dependency is typically declared as follows after importing the BOM via appropriate dependency management:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
}
```

### 4.2. Configure Address and Model

In `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: http://localhost:11434
      chat:
        options:
          model: llama3.2
          temperature: 0.2
```

Meaning:

- `spring.ai.ollama.base-url` is the address of the Ollama runtime called by the application.
- `spring.ai.ollama.chat.options.model` selects a model already pulled and runnable on the runtime.
- `temperature` is a generation option; models and runtimes may support different options.

The model name in Spring AI configuration must match the pulled Ollama model. If you change models, update the configuration and verify that the model supports chat tasks.

For this hands-on exercise, `localhost` works when Spring Boot and Ollama run on the same machine. If the application runs inside a Docker container, `localhost` inside the container refers to that container itself. When Ollama runs on the host machine, you typically need `host.docker.internal` on Docker Desktop; if both run on the same Docker Compose network, use the Ollama service name as the host. Check the networking and DNS configuration of your actual environment.

## 5. Make the First Call from Spring Boot

### 5.1. Create a Service Using ChatClient

Once the starter is loaded and auto-configuration creates `ChatModel`, Spring AI can provide `ChatClient.Builder`. Build a client and use it in a service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LocalAssistantService {

    private final ChatClient chatClient;

    public LocalAssistantService(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("You are a technical assistant. Answer in English, clearly and concisely.")
            .build();
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

`ChatClient` is the application-side Java API. When `.call()` is invoked, the client uses the `ChatModel` configured by the Ollama integration. The provider integration converts the prompt into an HTTP request to Ollama and maps the response back to Spring AI types.

### 5.2. Create a REST Endpoint to Test

You can add a simple controller to send questions from an HTTP client:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/local-ai")
public class LocalAssistantController {

    private final LocalAssistantService assistant;

    public LocalAssistantController(LocalAssistantService assistant) {
        this.assistant = assistant;
    }

    @PostMapping
    public AnswerResponse ask(@RequestBody AskRequest request) {
        return new AnswerResponse(assistant.ask(request.question()));
    }

    public record AskRequest(String question) { }
    public record AnswerResponse(String answer) { }
}
```

Example request while the application runs on port 8080:

```powershell
$body = @{ question = 'How do local models differ from cloud APIs?' } | ConvertTo-Json

Invoke-RestMethod -Method Post `
    -Uri 'http://localhost:8080/api/local-ai' `
    -ContentType 'application/json' `
    -Body $body
```

The response will contain an `answer` field with text generated by the local model. The first call may take longer because the runtime must load the model into memory; subsequent calls may be faster while the model remains loaded in memory.

### 5.3. Call ChatModel Directly When the Full Response Is Needed

When you want to read metadata instead of only text, inject `ChatModel` and work with `Prompt` and `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LocalModelDiagnostics {

    private final ChatModel chatModel;

    public LocalModelDiagnostics(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse inspect(String question) {
        return chatModel.call(new Prompt(question));
    }
}
```

Keeping `ChatResponse` lets you inspect the generation and metadata returned by the provider, such as usage or finish reason when available. These fields may be absent or differ by model and integration version. `ChatClient` is convenient for regular business flows; `ChatModel` fits when you need lower-level control.

## 6. Streaming with a Local Model

Some models and Ollama integration versions support streaming. With Spring AI, you can use `ChatClient`'s streaming API to receive content chunks incrementally:

```java
import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

A web application can return `Flux<String>` over a streaming endpoint such as Server-Sent Events, depending on whether the project uses WebFlux or MVC. Verify that the provider, model, and starter all support streaming in your installed version. If you only need to validate the initial integration, using `.call()` first is easier to diagnose.

Chunks are incomplete fragments of content. Process final outcomes only after the stream completes; never execute tool calls or mutate business data based on an unverified partial output.

## 7. Environment-Specific Configuration

Do not force every environment to use the same address or model. You can place local configuration in `application-local-ai.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_MODEL:llama3.2}
          temperature: 0.2
```

Run the application with the corresponding profile, for example:

```powershell
.\mvnw spring-boot:run -Dspring-boot.run.profiles=local-ai
```

Or set the `OLLAMA_BASE_URL` and `OLLAMA_MODEL` environment variables in the runtime environment. This lets you switch models or runtimes without editing source code.

In real deployments, clearly define which profiles are permitted to use a local runtime, an internal runtime, or a cloud provider. Prevent local configuration from being accidentally activated in production.

## 8. Common Issues and How to Resolve Them

| Symptom | Possible cause | How to check |
|---|---|---|
| Connection refused to `localhost:11434` | Ollama is not running or wrong host/port | Check the Ollama process and call `/api/tags` directly |
| Model not found | Model not pulled or wrong tag | Run `ollama list`, then `ollama pull` with the exact name |
| Spring Boot cannot create `ChatModel` | Missing starter, misaligned dependencies, or auto-configuration inactive | Check dependency tree, BOM, and startup logs |
| CLI calls Ollama fine but app times out | Wrong `base-url`, different network namespace, or slow model loading | Call the API from the same environment running the app; raise timeout appropriately and measure model load time |
| Model responds very slowly | Model too large, insufficient RAM/VRAM, running on CPU, or long context | Try a smaller model, reduce context length, and check system resources |
| Output does not match expectations | Unclear prompt, unsuitable model, or sampling settings | Test prompts with explicit constraints and evaluate against a representative question set |
| Certain options have no effect | Model or Ollama does not support that option | Cross-check options against model/runtime docs and test parameters individually |

When diagnosing, follow this order: test the model via CLI, test the Ollama HTTP API, test connectivity from the Spring Boot runtime environment, and only then inspect Spring AI configuration and prompts. This layered isolation pinpoints the failing boundary faster.

Do not retry continuously when the runtime is unavailable or the model does not exist. For transient failures, use bounded retries with backoff; for configuration errors, fix the root cause first.

## 9. Security and Limitations of Running Locally

Running models on your own machine helps control where prompts are processed, but it does not automatically make the system secure or satisfy every data requirement.

- Keep the Ollama API bound to loopback or a trusted internal network. Never expose the runtime port directly to the public Internet without proper authentication, authorization, and network controls.
- Verify the download source, license, version, and provenance of a model before using it organization-wide or shipping products.
- Do not log prompts, responses, or personal data unnecessarily; apply data masking and appropriate retention limits.
- Verify user permissions before fetching data to inject into prompts. Local models can still fabricate content or leak data supplied in the context.
- Validate outputs and structured data against schemas and business rules before persisting or executing them.
- Monitor RAM, VRAM, CPU, disk usage, latency, and concurrent requests. A personal workstation may not handle multi-user concurrency.

Distinguish **local inference** from **fully offline**. Downloading models, updating the runtime, or resolving Maven/Gradle dependencies may require Internet access. If an air-gapped environment is required, prepare models, dependencies, licenses, and update procedures before disconnecting.

## 10. Integration Testing

Do not depend on a running Ollama instance in every unit test. Split tests into layers:

- **Service unit tests**: mock `ChatModel` or a business wrapper to test prompts, validation, error handling, and fallbacks.
- **Ollama integration tests**: use a dedicated profile and test runtime to verify the starter, endpoint, model name, and response mapping.
- **Evaluation tests**: run a representative set of questions and evaluate factual accuracy, language, structure, and safety rather than exact string matching.
- **Resilience tests**: simulate stopped runtime, timeouts, missing models, and invalid responses.

An integration test can be conditionally enabled via an environment variable or dedicated profile so CI does not accidentally depend on models installed on a developer's machine. If CI must run these tests, the pipeline must explicitly start Ollama and pull the selected model.

Model output is non-deterministic. Even with the same prompt and model, answers can vary due to sampling, model version, or runtime. Assert criteria such as non-empty responses, valid schemas, presence of required facts, and compliance with business rules.

## 11. When Should You Use a Local Model?

Local models are useful for learning integrations, developing offline once assets are prepared, prototyping prompts on sample data, or controlling the inference environment. They can also fit internal systems if the organization has operational capacity and model quality meets requirements.

Consider a cloud provider when you need larger models, specialized capabilities, high throughput, SLAs, or managed infrastructure your team does not want to operate. You can design business services around Spring AI abstractions so providers can be swapped via configuration/integration, but you must re-evaluate features, quality, cost, data policies, and error handling.

## 12. Hands-on Completion Checklist

- [ ] Installed Ollama and confirmed the CLI works.
- [ ] Pulled a model appropriate for machine resources.
- [ ] Ran the model with `ollama run` and received a response.
- [ ] Successfully called Ollama's `GET /api/tags` and `POST /api/chat`.
- [ ] Added the Spring AI Ollama starter and compatible BOM.
- [ ] Configured the right base URL and model name.
- [ ] Called the model via `ChatClient` from a Spring Boot service.
- [ ] Verified responses, connection errors, and response times.
- [ ] Confirmed local configuration is not accidentally enabled in other environments.

## Knowledge Check

1. What role does Ollama play in the architecture, and where does the local model reside?
2. Why should you test `/api/tags` and `/api/chat` before running the Spring Boot application?
3. What two settings do `spring.ai.ollama.base-url` and `spring.ai.ollama.chat.options.model` configure?
4. Why might `localhost` fail to reach the host machine when the application runs inside Docker?
5. When the CLI can call the model but Spring Boot times out, in what order should you troubleshoot?
6. Does running locally mean the system is completely offline and data is automatically safe? Explain.

## Conclusion

To test Spring AI with a local model, set up Ollama, pull an appropriate model, verify the runtime API, then configure the Spring AI Ollama starter and call it through `ChatClient` or `ChatModel`. Testing layer by layer separates runtime, model, network, and application errors. When moving from a developer machine to a shared environment, evaluate resources, security, licensing, concurrency, and output quality.

## References

- [Ollama – Download](https://ollama.com/download)
- [Ollama – Documentation](https://docs.ollama.com/)
- [Ollama – API](https://docs.ollama.com/api)
- [Ollama – Model library](https://ollama.com/library)
- [Spring AI – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
