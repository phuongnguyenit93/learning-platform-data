# Choosing Cloud Services or Local Models

When integrating Spring AI into a Spring Boot application, a key decision is choosing where the AI model runs. The application can call a provider-managed AI service over the Internet, or send requests to a model deployed on a development machine, a private server, or an organization's infrastructure cluster.

Spring AI provides abstractions such as `ChatModel`, `ChatClient`, and `EmbeddingModel` so application code can work across multiple integrations. As a result, choosing between cloud and local is often a deployment and operations decision. Even so, each provider and model still has its own capabilities, parameters, data formats, and limitations. To switch safely, the application needs to limit dependencies on provider-specific APIs and retest actual behavior.

## 1. Two ways to deploy models

### 1.1. Cloud AI services

With cloud models, the application sends requests over the network to a provider's API. The provider is responsible for operating the inference infrastructure and serving the model as a service.

Common examples in the Spring AI ecosystem include:

- OpenAI.
- Anthropic.
- Google GenAI.
- Amazon Bedrock.
- Mistral AI.
- Other services with dedicated integrations or OpenAI-compatible APIs.

The application typically needs an account, credentials, an endpoint, and a model ID. Costs may be billed by token, request, model, throughput capacity, or service agreement. Cloud is suitable when the development team wants provider-operated models, needs on-demand scaling, and does not want to manage inference servers themselves.

### 1.2. Local or private infrastructure models

With local models, the model is downloaded and run on a development machine or organization-managed infrastructure. The application calls the model over internal HTTP or a directly embedded runtime.

Some options you may encounter in Spring AI:

- **Ollama:** runs many models on a local machine or private server and exposes an HTTP API; Spring AI provides chat and embedding integrations.
- **Docker Model Runner:** exposes an OpenAI-compatible endpoint so applications can connect through the OpenAI integration; actual capabilities depend on the model being run.
- **Transformers (ONNX):** can run certain embedding tasks inside the JVM; this is an option for embeddings and should not be assumed to be a chat runtime.
- **Qxotic jinfer:** a community-maintained integration that can run chat, embedding, and audio models depending on the model.

Local does not mean the model must run on a developer's laptop. An Ollama service can be deployed on an internal GPU server and called by multiple application instances over a private network. Distinguish where the model computation runs from where the Spring Boot application runs.

## 2. Comparing cloud and local

| Criterion | Cloud service | Local / private infrastructure model |
| --- | --- | --- |
| Inference infrastructure | Operated by the provider | Operated by the development team or organization |
| Getting started | Usually fast once you have an account and credentials | Requires installing a runtime, downloading models, and preparing resources |
| Hardware | No need to buy GPUs for hosted services | Requires appropriate CPU/GPU, RAM/VRAM, storage, and networking |
| Scaling | Based on quotas, rate limits, and service capacity | Self-managed scaling of replicas, GPUs, queues, and load balancing |
| Cost | Typically pay-per-use or contract-based | Hardware, power, storage, operations, and depreciation |
| Data control | Depends on provider terms, configuration, and policies | Can keep data within private infrastructure boundaries if deployed properly |
| Model quality and selection | Access to hosted models and versions offered by the provider | Choose models that can run within available resource limits |
| Latency | Depends on network, service region, and provider load | Can be low on an internal network, but depends on hardware and machine load |
| Operations | Monitor quotas, credentials, errors, and provider SLAs | Manage runtimes, model artifacts, GPUs, patches, HA, and capacity |
| Capabilities | Depends on the model and API provided | Depends on the model, runtime, and deployment hardware |

There is no single best choice for every application. Cloud reduces the burden of operating inference infrastructure but introduces dependencies on provider services, policies, and pricing. Local increases deployment control but shifts responsibility for capacity, updates, and availability to the operations team.

## 3. Criteria to evaluate before choosing

### 3.1. Business requirements and output quality

Identify the specific task before comparing model names: Vietnamese Q&A, document summarization, classification, data extraction, code generation, image processing, or tool-calling conversations. A small local model may be good enough for simple classification, while multi-step tasks or complex reasoning may require a stronger hosted model.

Prepare a representative set of prompts and data for the application. Evaluate results using appropriate criteria such as correctness, completeness, schema compliance, Vietnamese language quality, citation accuracy, and the rate requiring human review. Do not select a model based on just a few demo prompts.

### 3.2. Technical capabilities

Verify whether the model and endpoint support the exact features the application needs:

- Streaming and time to first chunk.
- Tool/function calling and supported tool types.
- Structured output, JSON mode, or JSON Schema.
- Multimodal inputs such as images, audio, PDFs, or video.
- Context window size and output token limits.
- Embeddings, reranking, moderation, or other specialized models.
- Metadata, finish reason, usage, and observability.

Do not infer a model's capabilities solely from the provider name. One provider may offer many models with different feature sets; a compatible API also does not guarantee support for every feature of the original API.

### 3.3. Total cost

For cloud, estimate costs based on request volume, input/output tokens, chosen model, retries, and add-on services. Long prompts, large conversation histories, or RAG inserting many document chunks into the context all increase token counts.

For local, include the cost of buying or renting GPUs, RAM, servers, electricity, model storage, networking, backups, monitoring, and operational time. Servers may need to stay provisioned even during low request periods. Larger models can also increase load times, VRAM usage, and scaling costs.

Compare by total cost for an expected workload, such as cost per thousand requests achieving acceptable quality. Do not compare token prices only against GPU purchase prices.

### 3.4. Data, security, and compliance

List the types of data prompts may contain: personal information, customer data, trade secrets, source code, or internal documents. Check where data is processed, retention periods, whether data is used to improve the service, geographic regions, encryption mechanisms, access controls, and the provider's data processing agreement.

Local can help keep prompts within the organization's infrastructure, but only when data paths, logs, telemetry, backups, and administrative permissions are all controlled. If a local runtime sends telemetry externally or model artifacts come from untrusted sources, there are still risks to evaluate. Do not send sensitive data to the cloud simply because an API key is already configured.

### 3.5. Latency, availability, and serving capacity

Measure at least time to first token, total completion time, throughput, and error rate under expected load. Cloud services can hit rate limits or suffer service outages. Local deployments can encounter GPU bottlenecks, VRAM exhaustion, resource contention, or service unavailability when a host fails.

Define timeouts, concurrency limits, queues, circuit breakers, retries, and fallback strategies. Retries must be bounded to avoid driving up cloud bills or overloading local machines.

## 4. Example cloud provider configuration with OpenAI

With Spring AI 2.1.0, you can add the OpenAI starter and use the BOM to manage artifact versions.

Example Maven dependency:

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
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Set `spring-ai.version` to the Spring AI version compatible with your project's Spring Boot version. Example `application.yml` configuration:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: ${OPENAI_CHAT_MODEL}
```

Set the `OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` environment variables in your runtime environment. Do not commit API keys to Git or write them to logs. The model name must be one that the chosen account and endpoint are authorized to use.

After auto-configuration creates the `ChatModel`, the application can inject `ChatClient.Builder` and call the model through the common API:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

This example does not couple business code to OpenAI-specific implementation classes. Provider and model configuration stays in the integration layer.

## 5. Example running a local model with Ollama

Ollama provides a runtime to download and run models on a local machine or private server. The basic workflow consists of installing Ollama, pulling a model, verifying that the server is running, and configuring Spring AI to point to the Ollama address.

Pull a chosen model:

```bash
ollama pull <model-name>
```

The model name here is a placeholder; choose a model whose size fits your RAM/VRAM and business requirements. You can check downloaded models with `ollama list`.

Add the Ollama starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Configure `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        model: ${OLLAMA_CHAT_MODEL}
        temperature: 0.2
```

Set `OLLAMA_CHAT_MODEL` to the exact name of the pulled model. When Ollama runs on another server, replace `OLLAMA_BASE_URL` with an address the application can reach over the network. Do not use `localhost` inside an application container if Ollama runs in a different container or on another host; in that case `localhost` only points to the application container itself.

The application can still use `ChatClient` just as with a cloud provider:

```java
@Service
public class LocalAssistantService {
    private final ChatClient chatClient;

    public LocalAssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Answer in English. If facts are missing, state that clearly.")
            .user(question)
            .call()
            .content();
    }
}
```

If the application has only one auto-configured `ChatModel`, the builder will use that model. If multiple providers are on the classpath, configure the active provider or declare model beans explicitly according to the multi-model mechanism of the Spring AI version you are using.

## 6. OpenAI-compatible APIs and private model servers

Some cloud services, internal servers, or local runtimes expose an OpenAI-compatible API. In that case, the application can use the OpenAI integration and change the base URL and model name to connect to the compatible endpoint.

Conceptual example:

```yaml
spring:
  ai:
    openai:
      base-url: ${MODEL_SERVER_BASE_URL}
      api-key: ${MODEL_SERVER_API_KEY:local-placeholder}
      chat:
        model: ${MODEL_SERVER_MODEL}
```

Property names and endpoint paths must be checked against the OpenAI integration and the specific server. Some local servers do not require authentication, but the client may still require a non-empty API key value. Do not assume every compatible endpoint behaves identically to OpenAI: tool calling, structured output, usage metadata, streaming, and custom parameters may differ.

OpenAI-compatible is an API-level compatibility protocol. It does not indicate which model is running, whether data stays local, what quality it delivers, or whether it supports every OpenAI feature. You must inspect the endpoint and operational policies of the connected service.

## 7. Using multiple providers or combining cloud and local

An application can use multiple models for different tasks, for example:

- A local model handles simple classification or extraction.
- A cloud model handles tasks requiring high quality or specific multimodal capabilities.
- A dedicated embedding model generates vectors for semantic search.
- A fallback model handles requests when the primary provider fails, if data policies allow it.

High-level diagram:

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Task routing service]
    B -->|Internal / lightweight tasks| C[Local ChatModel]
    B -->|Tasks requiring cloud capabilities| D[Hosted ChatModel]
    C --> E[Ollama / private model server]
    D --> F[Cloud provider API]
    E --> G[Normalize and validate results]
    F --> G
    G --> H[Domain response]
```

When there are multiple `ChatModel` beans, name the beans and use `@Qualifier` to inject the right model. You can create a dedicated `ChatClient` from each model:

```java
@Configuration
public class ModelClientsConfiguration {

    @Bean
    ChatClient localChatClient(
            @Qualifier("localChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean
    ChatClient hostedChatClient(
            @Qualifier("hostedChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

This snippet assumes two `ChatModel` beans have already been declared with the corresponding qualifiers. Do not assume adding two starters automatically creates two beans named `localChatModel` and `hostedChatModel`; you must explicitly configure auto-configuration or create separate model beans according to the multi-model documentation of the version in use.

Routing should be based on explicit policies: task type, data classification, quality requirements, budget, latency, and provider status. Do not route sensitive data to the cloud as a fallback if the original request was routed locally due to data policy.

## 8. Portability and limitations when switching providers

If business code only uses `ChatClient`, `ChatModel`, `Prompt`, and `ChatResponse` in a generic way, changing providers mainly involves changing the starter dependency and `spring.ai.<provider>.*` properties. However, switching is not always a single-line configuration change.

Points to re-verify:

1. **Model ID:** model names and model versions differ across providers.
2. **Chat options:** temperature, top-p, token limits, stop sequences, and custom parameters may not be equivalent.
3. **Structured output:** one provider may support native JSON Schema while another uses a converter or prompt instructions.
4. **Tool calling:** tool formats, result-return conventions, and call loop limits may differ.
5. **Streaming:** chunk types, metadata, finish reasons, and cancellation behavior may differ.
6. **Multimodal:** supported media types, file sizes, and payload formats depend on the model.
7. **Errors and rate limits:** error codes, quotas, retries, and timeouts may differ.
8. **Output quality:** the same prompt is not guaranteed to produce equivalent answers.

Keep provider-specific options in an adapter layer or provider-specific configuration. If domain logic depends directly on provider-specific options classes, switching providers will require modifying more code.

## 9. Empirical evaluation workflow

To choose between cloud and local on solid evidence, build a benchmark representative of your application's load and data:

1. Select several cloud and local models suited to the business requirements.
2. Use the same set of prompts, data, and evaluation criteria.
3. Measure quality, completion rate, valid structured output rate, and human-correction rate.
4. Measure time to first chunk, total completion time, throughput, and error rate.
5. Estimate total cost at expected request volume, including tokens or local infrastructure.
6. Test cases involving sensitive data, prompt injection, and permission boundaries.
7. Test behavior when a provider is slow, disconnected, out of quota, or when a local model is overloaded.
8. Record the model ID, version, parameters, prompt version, and evaluation date for future comparison.

With non-deterministic outputs, avoid comparing based on a single run. Run multiple trials with the same data when appropriate, score against a rubric, and save representative failure cases. Averages should be paired with percentiles and error rates so high-latency tail requests are not hidden.

## 10. Security and operations

For cloud providers, store API keys in a secret manager or environment variables, scope key permissions, rotate them regularly, and configure budgets or usage alerts. Send only the data necessary for the task; review retention policies, processing regions, and provider terms.

For local models, control model download sources, artifact versions, endpoint access permissions, and runtime updates. Even if an endpoint is only used on a private network, enforce proper authentication and authorization; do not leave internal model APIs publicly exposed without controls. Monitor CPU, RAM, VRAM, model load time, concurrent requests, queue depth, and disk usage.

In both approaches, you should:

- Redact sensitive data in logs and traces.
- Set timeouts, request limits, and bounded retries.
- Validate outputs before using them or triggering side effects.
- Enforce tool permissions on the server rather than letting the model decide permissions.
- Track model, provider, prompt version, tokens, latency, and error categories.
- Have a clear fallback plan aligned with data classification and business requirements.

## 11. Quick selection guide by scenario

| Scenario | Reasonable starting direction | What to verify |
| --- | --- | --- |
| Prototype needing quick results | Cloud provider | API key, budget, suitable model, and data allowed to be sent |
| Learning or offline development | Local Ollama | Hardware, pulled models, and task quality |
| Data must remain within organizational infrastructure | Local or private deployment | Data boundaries, logs, telemetry, access control, and operational capacity |
| Highly variable traffic, no desire to operate GPUs | Cloud provider | Quotas, SLAs, rate limits, cost, and data regions |
| Multiple models needed for different tasks | Combine multiple `ChatModel` beans | Routing, qualifiers, quality, and data policy |
| Wanting to reduce dependency on provider APIs | Use Spring AI abstractions and a dedicated adapter | Avoid depending on provider-specific options or features outside the integration layer |

Do not choose local just to avoid an API key, and do not choose cloud just because the model is larger. Decisions should be based on measured quality, permissible data handling, total cost, latency, and the team's operational capacity.

## 12. References

- [Spring AI — Choosing a Model Provider](https://docs.spring.io/spring-ai/reference/get-started/choose-provider.html): compares hosted and local approaches, portability, and multi-model usage.
- [Spring AI — Model Providers](https://docs.spring.io/spring-ai/reference/integrations/models/index.html): list of integrations and supported model types.
- [Spring AI — Chat Model Comparison](https://docs.spring.io/spring-ai/reference/integrations/models/comparison.html): compares streaming, tool calling, structured output, and multimodal support by integration.
- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): starter, API key, and OpenAI configuration properties.
- [Spring AI — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): installing Ollama, pulling models, starter, and local endpoint configuration.
- [Spring AI — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): BOM and dependency management.

Dependency and configuration examples in this article follow the Spring AI 2.1.0 structure. If your project uses the 1.x line or another version, check the upgrade notes because starter names and configuration properties may differ. The provider matrix also changes by version and model; check the documentation before finalizing a production choice.
