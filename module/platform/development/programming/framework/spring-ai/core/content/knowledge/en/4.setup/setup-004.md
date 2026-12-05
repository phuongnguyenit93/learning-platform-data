# Minimal Project Structure for a Spring AI Application

## Lesson Objectives

After this lesson, you will be able to:

- Organize a small Spring Boot project with Spring AI integration across API, service, and configuration layers.
- Choose the Spring AI dependency matching a provider and manage versions with a BOM.
- Configure the API key and model outside the source code.
- Create a `ChatClient`, invoke the model from a service, and expose a simple endpoint.
- Run the application, test the business logic, and identify what needs to be added before deployment.

## Scope of the Sample Application

The application in this lesson is a small Spring Boot REST API that receives a question from a client, sends the question to a chat model via Spring AI, and returns the answer. The example uses OpenAI as the provider to illustrate dependencies and configuration; it can be replaced with another provider if supported by the corresponding starter, model, and Spring AI version.

Spring AI provides foundational APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. In this minimal structure, the service uses `ChatClient` to keep model invocation centralized. When direct control over the prompt or response metadata is needed, the service can use `ChatModel` and its related types.

The sample application does not persist conversation history, retrieve internal documents, or execute tools. Each request sends only the current question. Those capabilities require adding storage, retrieval, or callbacks and corresponding business rules.

## Recommended Directory Structure

```text
spring-ai-demo/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/springai/
    │   │       ├── SpringAiApplication.java
    │   │       ├── config/
    │   │       │   └── AiConfiguration.java
    │   │       ├── api/
    │   │       │   ├── AiChatController.java
    │   │       │   ├── AskRequest.java
    │   │       │   └── AskResponse.java
    │   │       └── service/
    │   │           └── AiChatService.java
    │   └── resources/
    │       └── application.yml
    └── test/
        └── java/
            └── com/example/springai/
                ├── api/
                │   └── AiChatControllerTest.java
                └── service/
                    └── AiChatServiceTest.java
```

Role of each component:

| Component | Responsibility |
|---|---|
| `SpringAiApplication` | Spring Boot entry point and component scan. |
| `config/AiConfiguration` | Creates the `ChatClient` bean from the builder auto-configured by Spring AI. |
| `api/` | Receives HTTP requests, validates input, and formats responses. |
| `service/` | Contains business logic for calling the model and handling AI results. |
| `application.yml` | Configures the application and references credentials from the environment. |
| `test/` | Tests the API and business logic without depending on live provider calls on every run. |

For a small project, you can start with the packages above. As the application grows, split out `domain`, `repository`, `client`, `exception`, or `observability` when specific responsibilities need management.

## Initialize the Project and Dependencies

You can generate the project from Spring Initializr with Java, Maven, Spring Boot, and Spring Web. Then add the Spring AI starter for the provider you need. The Maven example below uses the Spring AI BOM and the OpenAI starter.

```xml
<modelVersion>4.0.0</modelVersion>

<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.x.y</version>
    <relativePath/>
</parent>

<groupId>com.example</groupId>
<artifactId>spring-ai-demo</artifactId>
<version>0.0.1-SNAPSHOT</version>

<properties>
    <java.version>17</java.version>
    <spring-ai.version>1.x.y</spring-ai.version>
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

`3.x.y` and `1.x.y` are placeholders for concrete versions, not literal version numbers you can use directly. Choose a compatible Spring Boot and Spring AI version according to the compatibility table and documentation of the release being deployed. Do not mix different Spring AI versions within the same application; let the BOM manage Spring AI module versions.

Starter names may differ across Spring AI generations. For releases using the `spring-ai-starter-model-*` naming convention, use the exact artifact published for your chosen provider. If the project is on an older release, consult the migration guide instead of renaming dependencies blindly based on examples from a newer release.

If using Gradle, the principle remains the same: import the Spring AI BOM via a platform dependency and add the corresponding starter to `implementation`. You do not need to declare individual versions for each Spring AI module when the BOM manages them.

## Configure the Provider and Credentials

In `src/main/resources/application.yml`, declare the application name and provider properties. Example:

```yaml
spring:
  application:
    name: spring-ai-demo
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2

server:
  port: 8080
```

`OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` are supplied by the runtime environment. Never write real API keys into `application.yml`, source code, committed sample files, or logs. Property names and options structure depend on the starter/provider and Spring AI version; verify against the documentation for the exact release.

On PowerShell, you can set variables for the current session:

```powershell
$env:OPENAI_API_KEY = "<your-api-key>"
$env:OPENAI_CHAT_MODEL = "<provider-supported-model-id>"
```

On Linux or macOS:

```bash
export OPENAI_API_KEY="<your-api-key>"
export OPENAI_CHAT_MODEL="<provider-supported-model-id>"
```

Replace the placeholders with credentials issued by the provider. Do not include commands containing real keys in team documentation or commit history. In deployment environments, prefer a secret manager or the platform's secret management mechanism.

If switching providers, update the starter, configuration namespace, and corresponding model properties. The business logic can continue using `ChatClient` if the provider has a compatible adapter and the required features are supported.

## Create the Spring Boot Entry Point Class

File `SpringAiApplication.java`:

```java
package com.example.springai;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringAiApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringAiApplication.class, args);
    }
}
```

Place the remaining packages underneath `com.example.springai` so default component scanning finds the controller, service, and configuration. If you choose a different root package, ensure the scan scope covers those components.

## Declare `ChatClient`

When the model starter is properly configured, Spring AI Boot auto-configuration creates the provider connection beans, including `ChatModel` and the builder for `ChatClient` according to the corresponding version. You can expose a shared `ChatClient` bean.

File `config/AiConfiguration.java`:

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("You are a technical assistant. Answer clearly in English.")
            .build();
    }
}
```

`ChatClient.Builder` is provided by auto-configuration when the starter's conditions are met. `defaultSystem` sets the default instruction for requests using this client. Do not place secrets, private user data, or authorization rules inside the system message; access control must be enforced on the server.

If the application has multiple providers or multiple models for different purposes, create clearly named beans and use `@Qualifier` at injection points. This prevents selecting the wrong model when the Spring context contains multiple compatible beans.

## Create the Service Calling the Model

File `service/AiChatService.java`:

```java
package com.example.springai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

The service receives the validated string from the API layer, constructs the prompt, and calls the model synchronously. `call()` executes the request; `content()` retrieves the text content. When you need metadata, token usage, or other response details, inspect the full response using the API of your Spring AI version.

Keeping model calls inside the service decouples the controller from the provider. It is also the right place to add prompt templates, context limits, timeouts, metrics, error handling, and output validation.

## Create DTOs and the REST Controller

File `api/AskRequest.java`:

```java
package com.example.springai.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question
) {}
```

File `api/AskResponse.java`:

```java
package com.example.springai.api;

public record AskResponse(String answer) {}
```

File `api/AiChatController.java`:

```java
package com.example.springai.api;

import com.example.springai.service.AiChatService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @PostMapping("/chat")
    public AskResponse chat(@Valid @RequestBody AskRequest request) {
        String answer = aiChatService.ask(request.question());
        return new AskResponse(answer);
    }
}
```

The controller handles only HTTP concerns and basic validation. The service handles the AI call. DTOs establish a stable request/response contract for clients, avoiding direct coupling of the API to Spring AI's internal types.

## Overall Processing Flow

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as AiChatController
    participant S as AiChatService
    participant A as ChatClient / Spring AI
    participant P as Provider API
    participant M as Chat Model
    C->>R: POST /api/ai/chat
    R->>R: Validate AskRequest
    R->>S: ask(question)
    S->>A: Build prompt and invoke call()
    A->>P: Send request
    P->>M: Forward request to model
    M-->>P: Generated content
    P-->>A: Chat response
    A-->>S: content()
    S-->>R: answer
    R-->>C: AskResponse JSON
```

If input data is invalid, validation rejects the request before calling the provider. If the provider fails or runs out of quota, the service should translate the failure into an appropriate API response. Do not return credentials, request headers, or internal provider messages to the client.

## Run the Application

After setting up the Maven wrapper and configuring environment variables, run the application from the project directory:

```bash
./mvnw spring-boot:run
```

On Windows:

```powershell
.\mvnw.cmd spring-boot:run
```

If Maven is installed locally and the project lacks a wrapper, you can use `mvn spring-boot:run`. During startup, check the logs to confirm Spring Boot created the model/client beans and the application is listening on the configured port. Missing API keys, invalid model IDs, or incompatible dependencies typically surface during configuration or on the first request.

Send a test request:

```bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What is Spring AI ChatClient used for?"}'
```

A successful response looks like:

```json
{
  "answer": "ChatClient provides a convenient API for building and sending requests to conversational models..."
}
```

The `answer` content is generated by the model and may vary across calls. Do not use the literal example response as a fixed assertion in tests.

## Testing the Project

Keep unit tests independent of the AI service so they run fast and reliably:

- **Controller test:** mock `AiChatService`, send valid requests, and assert HTTP status and JSON response; send empty or oversized strings to verify validation.
- **Service test:** mock the abstraction used by the service or extract an internal interface to verify prompt construction, outputs, and error handling without making network calls.
- **Context test:** verify Spring beans are created when a valid provider configuration is supplied. Use an appropriate test configuration so unit tests do not require a real API key.
- **Integration test:** call the real provider in a dedicated profile or pipeline using securely provisioned secrets, limited quota, and non-sensitive data.
- **Evaluation test:** assess answer quality using a test prompt suite and clear criteria; assert output properties rather than exact string equality.

Tests can be organized under `api` and `service` packages as shown in the directory tree at the beginning of this lesson. When using `@WebMvcTest`, provide a mock for the service so the controller test does not initialize model connections. The mock bean annotation may differ by Spring Boot version; use the annotation recommended by your project's release.

## Error Handling, Security, and Environment Configuration

The initial example intentionally keeps the call flow simple. Before using it in a real application, add the following:

**Provider error handling:** distinguish authentication errors, rate limits, timeouts, network errors, and response conversion errors. Only retry transient errors with a capped retry count and backoff; never retry authentication failures or malformed inputs. Return appropriate HTTP statuses and messages without exposing internal details.

**Input and resource limits:** cap question size, concurrent requests, timeouts, and output tokens according to requirements. You can apply per-user or per-tenant quotas to control costs.

**Data protection:** send only necessary data to the provider; strip or mask sensitive information when unnecessary. Verify the provider's data retention and processing policies before selecting a service.

**Output protection:** treat model-generated content as untrusted data. Escape it when rendering, validate it when converting to Java objects, and never pass raw output directly into SQL, shell commands, or business actions.

**Observability:** log request ID, provider, model, latency, usage, and error type if applicable. Avoid logging API keys, full prompts, or personal data. Add metrics and tracing according to the capabilities of your Spring AI version and observability stack.

**Environment-specific configuration:** use profiles or environment variables for models, endpoints, timeouts, and limits tailored to each environment. Never share development API keys with production; manage secrets with your deployment platform's tooling.

## Expanding the Structure as Features Grow

As the application grows, expand according to need:

| Need | Components to add |
|---|---|
| Multiple prompts or use cases | A `prompt` package or dedicated services per task. |
| Multiple providers/models | Separate bean configurations, `@Qualifier`, and selection/fallback policies. |
| Multi-turn conversations | A `conversation` service and history store with user/tenant isolation. |
| Structured output | Dedicated DTOs/records, converters, and business validation. |
| Tool calling | A `tools` package or application service containing callbacks with permission checks. |
| RAG | Ingestion, embedding, vector store, retrieval, and document permission filtering components. |
| Streaming | Appropriate streaming endpoints and stream cancellation when the client disconnects. |
| Operational monitoring | Metrics, tracing, controlled logging, and quota/latency alerts. |

There is no need to create all packages upfront. Add components only when there is a concrete use case and a well-defined responsibility. For every extension, preserve the core principle: the controller handles communication, the service orchestrates business logic, and Spring AI bridges to the model.

## Minimal Application Completion Checklist

- [ ] Selected compatible Spring Boot and Spring AI versions.
- [ ] Added the BOM and starter for the right provider.
- [ ] Configured the API key and model via environment variables or a secret manager.
- [ ] Confirmed Spring AI auto-configuration creates `ChatModel` and `ChatClient.Builder`.
- [ ] Created a `ChatClient` bean and injected it into the service.
- [ ] Created validated DTOs and a REST endpoint.
- [ ] Sent a test request and received a response from the provider.
- [ ] Included unit tests that do not call the live provider and separate integration tests when needed.
- [ ] Enforced input limits, timeouts, usage caps, and sensitive log protection before deployment.

## Takeaways

- A minimal project can start with one provider starter, `ChatClient`, one service, and one REST controller.
- The BOM keeps Spring AI modules version-aligned; the starter provides auto-configuration for the chosen provider.
- API keys and model IDs must be configured outside source code.
- The controller receives and validates requests; the service calls `ChatClient`; the provider performs inference and returns the result.
- The sample application does not yet include memory, RAG, or tool execution; add persistence, retrieval, and permission checks when required by the use case.
- Before deployment, complete testing, error handling, resource limits, data security, and operational observability.
