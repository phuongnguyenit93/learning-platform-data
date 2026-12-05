# Boundaries Between Application Code, Remote Models, and Local Models

When integrating AI into Spring Boot, three parts of the system must be distinguished: **application code**, **the model integration layer**, and **where the model actually runs**. Application code receives requests, applies business rules, and decides which data is permitted for use. The Spring AI integration layer translates requests into model invocations and standardizes responses. The model may run on a remote provider's infrastructure or in an environment controlled by the operations team.

This boundary lets the application switch providers or move between remote and local models without embedding each API's details into business logic. Even so, abstractions do not erase differences in capability, configuration, cost, latency, and operations across models. Applications still need clear contracts, data controls, and testing for each deployment configuration.

## 1. Three Parts with Distinct Responsibilities

### 1.1. Application Code and Business Rules

Application code is the Spring Boot layer serving the product. It receives requests from controllers, authenticates users, checks permissions, fetches business data, and orchestrates use cases. For example, when an employee asks about an order, the backend must determine whether that employee is authorized to view the order and retrieve the order status from the order management system.

The application also decides how AI is used: whether calling a model is necessary, what information goes into the prompt, what structure the output must conform to, and how the business flow handles cases where the model cannot answer. These decisions belong to the application because they are tied to product data, permissions, and commitments.

Never grant the model authority to decide access permissions on its own. The model can interpret data or propose actions, yet the backend must still verify permissions and check preconditions before reading sensitive data or performing impactful mutations.

### 1.2. Spring AI Integration Layer

Spring AI provides abstractions and adapters so applications can work with multiple AI systems more consistently. Common foundational components include:

| Component | Responsibility |
|---|---|
| `ChatClient` | High-level fluent API for assembling instructions, messages, templates, options, and reading response content |
| `ChatModel` | Low-level abstraction representing a chat model; accepts `Prompt` and returns `ChatResponse` |
| `Prompt` | Encapsulates messages and options sent to the model |
| `Message` | Represents content by role such as system, user, or assistant; some integrations support additional message types |
| `ChatOptions` | Represents options such as model, temperature, and output limits when supported by the provider |
| `ChatResponse` | Contains generated results along with metadata such as choice info, token usage, or completion status when supplied by the provider |

`ChatClient` is usually well-suited for application code expressing a concise chat request. `ChatModel` is useful when working directly with `Prompt`, `ChatResponse`, metadata, or lower-level integration flows. These two abstractions are not two separate models; they are two ways of working at different levels of abstraction.

Spring AI provides integrations for different providers and runtimes. The provider adapter is responsible for translating shared abstractions into concrete protocols, requests, and responses. For example, an adapter might call a cloud provider's HTTP API or call an HTTP endpoint of a model server running inside an internal network.

### 1.3. Where the Model Runs

The model is the computational component that produces embeddings or generated content. Where the model runs can be:

- **Remote service:** the provider operates the model server, hardware, scaling, and model lifecycle. The application sends requests over the network and receives responses.
- **Local runtime:** the organization operates a model server itself on a developer machine, dedicated server, internal cluster, or private cloud environment. The application calls an endpoint managed by the organization.

"Local" describes the relative location and operational ownership of the runtime, not necessarily that the model runs in the same JVM process or on the end user's device. An Ollama service running in a separate container is still a local runtime relative to the system if the organization controls that infrastructure.

## 2. Two Common Deployment Architectures

### 2.1. Calling Remote Models

In a remote architecture, the Spring Boot application uses a Spring AI adapter to send requests over the network to a provider's service. The provider takes responsibility for serving the model and typically manages hardware, model updates, scaling capacity, and parts of operations.

```mermaid
flowchart LR
    U[User] --> API[Controller and use case]
    API --> APP[Business rules and context preparation]
    APP --> SAI[Spring AI ChatClient / ChatModel]
    SAI --> AD[Provider adapter]
    AD -->|HTTPS / API| CLOUD[Remote model service]
    CLOUD --> AD
    AD --> SAI
    SAI --> APP
    APP --> API
    API --> U
```

Typical processing flow:

1. The controller receives the request and authenticates identity.
2. The use case checks permissions, queries business data, and prepares required context.
3. The integration component constructs a `Prompt` or uses `ChatClient` to send the request via Spring AI.
4. The adapter converts the request into the provider's protocol and calls the remote endpoint.
5. The provider performs inference and returns content along with metadata.
6. The application validates and converts the result into data types needed by the use case and returns the response.

Common advantages include getting started quickly, avoiding managing GPUs or model servers yourself, and easy access to high-capability models. In return, the system depends on network connectivity, rate limits, data policies, service pricing, and provider availability. Each request can incur charges per token or per the service's billing model.

### 2.2. Calling Local Models

With local models, the application can still use Spring AI abstractions. The main difference lies in the adapter and endpoint: instead of sending requests to an external service, the application calls a runtime operated by the organization, such as a model server on the same machine, internal network, or private cluster.

```mermaid
flowchart LR
    U[User] --> API[Controller and use case]
    API --> APP[Business rules and context preparation]
    APP --> SAI[Spring AI ChatClient / ChatModel]
    SAI --> AD[Local model adapter]
    AD -->|HTTP over internal network| RUNTIME[Organization-operated model server]
    RUNTIME --> MODEL[(Model weights)]
    RUNTIME --> AD
    AD --> SAI
    SAI --> APP
    APP --> API
    API --> U
```

A local runtime can be a standalone process or service. It loads model weights, prepares tokenizers and compute resources, and exposes an API to the application. Depending on the runtime, hardware may be CPU, GPU, or other accelerators; performance depends on model size, quantization, memory, concurrent requests, and serving configuration.

Advantages include stronger organizational control over data storage locations and network paths, ability to customize the runtime, and avoiding per-request provider API fees. However, the organization takes responsibility for downloading and managing model artifacts, version updates, resource allocation, monitoring, endpoint security, and overload handling. Running locally does not automatically mean free, faster, or completely secure.

## 3. Architectural Boundaries Inside a Spring Boot Application

A maintainable design usually places business contracts in the application layer, while Spring AI and provider details live in the infrastructure layer. For instance, a use case needs the ability to generate a product explanation. It only needs a port describing that capability, without knowing which provider requests will go to.

```mermaid
flowchart TB
    CTRL[Web controller] --> UC[Use case / application service]
    UC --> PORT[ProductExplanationPort]
    ADAPTER[Spring AI adapter] -. implements .-> PORT
    ADAPTER --> CLIENT[ChatClient or ChatModel]
    CLIENT --> PROVIDER[Provider adapter]
    PROVIDER --> TARGET[Remote API or local runtime]
```

The business contract can be declared simply:

```java
public interface ProductExplanationPort {
    String explain(String productName, String productFacts);
}
```

Adapter implementing the contract with Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
public class SpringAiProductExplanationAdapter
        implements ProductExplanationPort {

    private final ChatClient chatClient;

    public SpringAiProductExplanationAdapter(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String explain(String productName, String productFacts) {
        return chatClient.prompt()
            .system("""
                You are a product information explanation assistant.
                Only use the facts provided.
                If data is missing, clearly state what is missing.
                """)
            .user(user -> user.text("""
                Product: {name}
                Permitted facts to use:
                <facts>{facts}</facts>
                Write a concise explanation for the customer.
                """)
                .param("name", productName)
                .param("facts", productFacts))
            .call()
            .content();
    }
}
```

The use case calls `ProductExplanationPort` and handles results solely according to product rules. It does not need to import provider-specific classes. In larger applications, the adapter can be placed in an `infrastructure.ai` package, while ports and use cases reside in application/domain packages fitting the project structure.

The example above illustrates layering, not a complete configuration for every version. `ChatClient.Builder` is typically auto-configured by Spring AI when the corresponding starter and provider are present. Package names, starter dependencies, and some APIs may vary by Spring AI version; use the exact version chosen for the application.

## 4. Choosing Remote or Local via Configuration

If the business adapter depends only on `ChatClient` or `ChatModel`, configuration can determine the provider. The examples below illustrate two common Spring AI 1.x configurations. They are two separate deployment profiles; the application must have the corresponding starter dependencies and should activate only the configuration matching the running environment.

Example profile calling a remote OpenAI service:

```yaml
# application-remote.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

Example profile calling a local Ollama runtime:

```yaml
# application-local.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

A profile can be selected using the environment variable `SPRING_PROFILES_ACTIVE=remote` or `SPRING_PROFILES_ACTIVE=local`. Property names and default models in the examples must be verified against your starter version and installed models. For containerized applications, `localhost` points to the application container itself; if the model server is another container, use the service name or network address reachable by the application.

Do not assume changing a single URL line makes all providers equivalent. Providers can differ in model names, supported parameters, token limits, streaming support, structured output, tool calling, images, or audio. Choose a common capability baseline that the use case truly requires, then test the adapter against each provider. If two starters both create `ChatModel` beans, explicitly configure which bean is injected, such as via profiles, `@Qualifier`, or `@Primary`; avoid letting the application start with ambiguous beans.

## 5. What Abstractions Hide and What Must Still Be Handled

Spring AI standardizes prompt creation and result reading, but important differences remain:

| Aspect | Remote Model | Local Model |
|---|---|---|
| Inference resources | Managed by provider | Allocated and operated by organization |
| Connectivity | Usually over Internet or private link to provider | Usually over loopback, internal network, or private network |
| Cost | Per token, request, plan, or usage tier | Infrastructure, power, storage, operations, and staffing |
| Scaling | Typically bound by quotas and service capacity | Requires planning replicas, GPUs, memory, and queues |
| Model updates | Follows provider versions and release schedule | Organization manages model artifacts and upgrade schedule |
| Data control | Depends on provider contracts and policies | Can control data path and storage within own infrastructure |
| Operations | Depends on SLA, quotas, and service status | Self-monitoring of runtime, hardware, and serving capacity |

A shared abstraction also does not mean model outputs will be identical. The same prompt can produce answers differing in content, structure, length, and consistency. When changing models or providers, retest quality and behaviors the product depends on, including structured output and handling of missing data.

### 5.1. Data Boundaries and Security

The application must decide precisely which data is sent externally. Before invoking a model, authenticate the user, check access permissions, filter sensitive fields, and extract only the necessary data. Do not send entire entities or database records just because a prompt could hold them.

For remote providers, API keys must be stored in a secret manager or deployment environment variables, never hardcoded in source code or written to logs. Evaluate retention policies, data usage terms, processing regions, and provider agreements before sending personal or internal data.

For local runtimes, data may stay inside a private network, yet the endpoint still needs authentication, network authorization, encrypted connections where appropriate, access restrictions, and patch updates. Secure logs, telemetry, backups, and access to model artifacts as well. "Running inside an internal network" does not by itself establish a complete security boundary.

Model outputs are untrusted data. If the application uses results to generate SQL, invoke tools, modify orders, or send notifications, the backend must check schemas, validate parameters, and enforce permissions just like any external input. Do not let model-generated text decide permissions on its own.

### 5.2. Latency, Errors, and Resilience

Model calls are typically slower than in-memory operations and can fail for many reasons. For remote providers, anticipate network errors, timeouts, rate limits, authentication failures, and service outages. For local runtimes, anticipate unloaded models, out-of-memory errors, overloaded GPUs, crashed processes, or long queues.

Applications should set timeouts aligned with user experience, cap concurrent requests, and enforce load shedding. Retries should be bounded, with backoff and jitter when appropriate; never retry indefinitely or retry every error. For impactful operations, consider idempotency so resending a request does not cause duplicate side effects.

Fallback to another provider or model can be designed, but fallback must be intentional. The backup model may lack the same capabilities, have different data limits, or produce different outputs. Only route to fallback when the use case allows, and record which model actually processed the request so quality and cost can be investigated.

### 5.3. Observability and Cost Control

Track at least processing time, provider, model, input/output token counts when available, completion status, retry counts, and error rates. Separate data retrieval time from model call time to pinpoint bottlenecks. Do not log full prompts or responses containing sensitive data; use redaction and correlation IDs to investigate without exposing content.

For remote models, monitor quotas, usage-based pricing, and rate-limit errors. For local models, monitor CPU/GPU, VRAM, RAM, model load time, queue length, and throughput. Measure on representative workloads because a small model may fit classification tasks while falling short in quality on long reasoning tasks.

## 6. Streaming and Other Capabilities Across Provider Boundaries

Some applications want to display answers as the model generates them. Spring AI provides streaming interfaces in appropriate abstractions, yet actual streaming capability still depends on the provider and runtime. For example, with `ChatClient`, the streaming API typically looks like:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("Briefly explain how caching works.")
    .stream()
    .content();
```

This snippet illustrates a content stream; Reactor must be on the classpath and the provider in use must be confirmed to support streaming. At the web layer, this stream can be forwarded as Server-Sent Events or an appropriate protocol. Controllers need to handle connection cancellation, timeouts, mid-stream errors, and resource cleanup. Not every provider shares the same chunk semantics or end-of-stream metadata.

Similarly, structured output, tool calling, and multimodality must be treated as capabilities requiring verification. One model may accept images while another accepts only text; one provider may support JSON schemas while another only supports prompt-guided formatting. Declare the use case's capability requirements and test the actual contract before switching providers.

## 7. Testing at Each Boundary

Separating the application layer from the model makes tests faster and more deterministic:

1. **Use case unit tests:** mock `ProductExplanationPort` to verify business rules, data validation, and how the application handles results or errors.
2. **Adapter tests:** verify how the adapter builds prompts, passes parameters, and converts responses into business types. Mock `ChatModel` or use a test double appropriate for the chosen API.
3. **Configuration tests:** verify the right profile, endpoint, model, and secrets are loaded in each environment; prevent the application from starting with an unintended model when configuration is missing.
4. **Integration tests:** call the remote provider or local runtime in a controlled environment to verify connectivity, timeouts, streaming, and response formatting.
5. **Quality evaluation:** use a representative question set and scoring rubric to compare models/providers, covering accuracy, format adherence, refusal when data is missing, and stability across multiple runs.

Do not rely on a single fixed long text answer as the sole criterion for all integration tests. Outputs can be non-deterministic and may change across model versions. For unit tests, focus on the application contract; for model evaluation, use controlled criteria or datasets and record the model version and configuration.

## 8. Choosing the Right Architecture

Select where the model runs based on use case requirements and organizational operational capacity:

- Choose a remote service when you need to start quickly, need high-capability models, have variable traffic, or do not want to operate inference infrastructure yourself—while accepting dependence on network, quotas, costs, and provider policies.
- Choose a local runtime when you need control over infrastructure and data paths, have matching internal operational requirements, and the organization can manage models, hardware, security, and monitoring.
- Combine both when different task groups have different requirements, such as running sensitive tasks in a private network while other tasks use a remote service. When combining them, route based on explicit policies and prevent sensitive data from accidentally traversing a disallowed path.

Before deciding, measure quality on representative data, end-to-end latency, total cost, and operational capacity. Do not compare only token generation speed or list pricing; context retrieval time, queuing, infrastructure costs, error rates, and maintenance effort all affect outcomes.

Keep design boundaries clear: the application owns business rules and access control; Spring AI provides abstractions and adapters for communicating with models; the provider or runtime is responsible for executing inference. When each part has a clear contract, a Spring Boot application can switch where models run in a controlled manner while still measuring and testing real behavior.
