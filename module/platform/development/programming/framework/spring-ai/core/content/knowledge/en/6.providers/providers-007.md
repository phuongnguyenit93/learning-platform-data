# Distinguishing Integration Libraries, Service Providers, and Actual Models

When integrating AI into a Spring Boot application, three concepts are often used interchangeably: the integration library, the service provider, and the AI model. They are connected, yet they sit at three distinct layers. Understanding each layer helps you pick the right dependencies, configure endpoints and credentials accurately, and know which model the application is actually calling.

In Spring AI, the integration library supplies the Java API and adapters to communicate with a provider. The provider operates the service or infrastructure that receives requests. The model is the AI system that runs inference and generates outputs. One provider can offer many models, and the same model family may be served across multiple different services.

This lesson distinguishes those three layers, traces the path of a request, gives configuration examples, and guides selection. Model names in this article are purely conceptual examples; verify exact model IDs, deployment names, and supported features with the service your project actually uses.

After this lesson, you will be able to:

- Distinguish the Spring AI library, the provider service, and the model invoked at runtime.
- Explain the roles of the starter, adapter, `ChatModel`, and `ChatClient`.
- Identify the endpoint, credentials, and model ID that must be configured.
- Understand why switching a provider and switching a model are two different changes.
- Choose an integration approach suited to technical, operational, and data requirements.

## 1. Three layers to distinguish

| Layer | Question to answer | Examples |
|---|---|---|
| Integration library | Which code or dependencies does the application use to call AI? | Spring AI Core, provider starter, adapter for a service's API. |
| Provider / service | Which service or infrastructure receives the request? | OpenAI API, Azure AI Foundry/Azure OpenAI, Amazon Bedrock, self-hosted Ollama server. |
| Actual model | Which AI component processes the prompt and produces output? | A specific model ID or deployment served by the provider. |

You can picture the three layers through an example: a Java application uses the Spring AI OpenAI integration library to send requests to the OpenAI API, while specifying a model ID that the account and endpoint are permitted to use. Spring AI is the integration layer; the OpenAI API is the provider service; the model ID is the runtime model selection.

Another example: an application uses the Spring AI integration for Ollama, sends requests to an Ollama server running on an internal network, and selects a model already pulled by that server. Ollama is the service/runtime providing the endpoint; the model downloaded and running on that infrastructure is the actual model. Adding a Spring AI dependency does not mean a model has been pulled or the server has been started.

## 2. Integration library layer: the code your application uses

Integration libraries are artifacts added to the project's build. In Spring AI, they supply common abstractions and adapters that translate between the Spring AI API and a provider's native protocol.

Common components:

- **Spring AI Core:** supplies shared abstractions and types such as `ChatModel`, `Prompt`, `ChatResponse`, and related APIs.
- **Provider integration:** implements communication with a specific provider, translates requests/responses, and applies provider-supported options.
- **Spring Boot starter:** bundles required dependencies and enables appropriate auto-configuration so the application is easier to configure.
- **Spring Boot auto-configuration:** creates beans based on classpath, properties, and conditions; for example, `ChatModel` or `ChatClient.Builder` beans when matching conditions are met.

Example declaring a starter in Maven:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Artifact names depend on the Spring AI version. Check the documentation and dependency management for the exact release train your project uses. The Spring AI BOM typically manages Spring AI module versions so dependencies in the same suite stay compatible.

Adding a starter means adding integration code to your application. A starter is not an AI service and normally does not contain model weights. With remote providers, the model runs on the service side. With local runtimes like Ollama, models are downloaded and managed separately by that runtime.

## 3. Provider layer: the service or infrastructure receiving requests

A provider is the entity supplying the endpoint and inference capacity to the application. A provider can be a cloud service operated by a company or an internal server deployed by your own team.

Providers typically determine:

- The endpoint or base URL the application connects to.
- Authentication methods such as API keys, IAM roles, managed identities, or environment credentials.
- The list of callable models or deployments.
- Request limits, quotas, rate limits, and billing policies.
- Data processing regions, retention policies, and network requirements.
- API capabilities such as streaming, tool calling, structured output, or multimodal inputs.

Examples of provider services:

| Provider / service | Deployment form | What to configure |
|---|---|---|
| OpenAI API | API service operated by OpenAI. | API key, model ID, and options supported by the endpoint. |
| Azure OpenAI / Azure AI services | Cloud service inside an Azure resource. | Endpoint, credentials, deployment name, and API version per service config. |
| Amazon Bedrock | Model service via AWS. | Region, credentials/role, model ID, or appropriate inference profile. |
| Ollama | Runtime/server runnable on a local machine or private infrastructure. | Base URL, name of a model present in the runtime, and resource configuration. |

A provider name is not a model name. For example, "OpenAI" denotes the service supplying the API; it does not tell you which model a request is using. Likewise, "Ollama" is the runtime serving models, not a specific model.

## 4. Model layer: the AI system performing inference

The model is the component that processes inputs and generates results. For chat tasks, the model takes messages or prompts and generates content. Other model types may generate embeddings, rerank results, or process images and audio.

One provider can offer many models with differing traits:

- Output quality and reasoning capability.
- Context window length and output limits.
- Response latency and concurrency capacity.
- Cost per token, per request, or per deployment resource.
- Support for function/tool calling, JSON/structured output, streaming, and multimodal inputs.
- Languages, domain knowledge, and task fitness.

A model ID is the identifier the API uses to select a model. This name can be a public version name, a runtime model tag, or an organization-defined deployment alias. Never infer the actual model solely from the provider name.

Illustrative examples of the relationship:

| Provider/runtime | Model or deployment identifier (illustrative) | Meaning |
|---|---|---|
| OpenAI API | `gpt-4o-mini` | Model ID sent in the request if supported by the endpoint and account. |
| Azure OpenAI | `support-chat-prod` | May be an organization-defined deployment name; check which model/version that deployment points to. |
| Amazon Bedrock | A Bedrock model ID or inference profile ID | Model/profile identifier following the service's naming conventions. |
| Ollama | `llama3.1:8b` | Model name/tag installed and served by the runtime. |

The strings above are purely illustrative examples of identifier types. Model names can change, be deprecated, or be unavailable in a given region or account. Check the catalog and endpoint configuration before deploying.

## 5. Request path in Spring AI

A request typically flows through the layers in this order:

~~~mermaid
flowchart LR
    A["Spring Boot application"] --> B["ChatClient"]
    B --> C["ChatModel abstraction"]
    C --> D["Provider integration / adapter"]
    D --> E["Provider endpoint"]
    E --> F["Model or deployment"]
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
~~~

Role of each step:

1. The business service initiates a call using `ChatClient`.
2. `ChatClient` prepares the prompt and options for the request.
3. `ChatModel` provides the shared abstraction for chat operations.
4. The provider integration converts the request to the service's API and protocol.
5. The provider authenticates the request, routes it to the specified model/deployment, and returns the result.
6. The adapter converts the response back into Spring AI types for the application to process.

Example using Spring AI's common API:

~~~java
@Service
public class ProductAssistant {

    private final ChatClient chatClient;

    public ProductAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("You are a product assistant. Answer in English.")
            .user(question)
            .call()
            .content();
    }
}
~~~

The business service does not need to build HTTP requests for each provider's custom protocol. The provider integration handles that communication. However, the chosen model and sent options still depend on provider configuration.

## 6. Configuring the provider and the model are two separate concerns

When configuring an integration, define at least three groups of settings:

| Group | Examples | Purpose |
|---|---|---|
| Provider connection | Base URL, region, endpoint | Specifies where to send requests. |
| Authentication | API key, IAM role, managed identity | Authorizes the application to use the service. |
| Model selection | Model ID, deployment name, model tag | Specifies which model handles the request. |

Illustrative example configuring the OpenAI API in Spring Boot:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Here, `OPENAI_API_KEY` authenticates with the service, while `OPENAI_CHAT_MODEL` selects a model provided by the service. Property names and endpoint configuration options can differ across Spring AI versions, so consult the reference docs for the version in use.

With a self-hosted runtime like Ollama, configuration usually requires a base URL and the name of a model pulled into the runtime:

~~~yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
~~~

The properties above are illustrative examples. Verify exact prefixes and property names against your Spring AI version. For local runtimes, beyond Spring Boot configuration, ensure the server is running, the model is pulled, and CPU/GPU resources meet requirements.

Never commit real credentials to a repository. Use environment variables during development and a secret manager or platform identity mechanisms when deploying.

## 7. How do switching providers and switching models differ?

These two changes affect different layers:

| Change | Usually adjusted parts | Factors to verify |
|---|---|---|
| Switching models within the same provider | Model ID or deployment name, possibly model options. | Context limits, output limits, API capabilities, cost, and quality. |
| Switching providers | Starter/integration, endpoint, credentials, region, and possibly model ID. | Protocol, authentication, feature compatibility, timeouts, quotas, and data policies. |

For example, switching from model A to model B on the same API might only require changing the model ID if both support the same request format. By contrast, moving from the OpenAI API to Amazon Bedrock typically requires a different provider integration, a different authentication mechanism, and different model identifiers.

Spring AI provides shared abstractions so most business code can keep a similar calling pattern. That does not mean all models and providers are completely interchangeable. Several differences can directly impact the application:

- Request and response structures include provider-specific fields.
- Tool calling, JSON mode, or structured output have different support levels.
- Streaming can differ in chunk structure, metadata, and finish reasons.
- Tokenization, context limits, and usage reporting can differ.
- Models may interpret prompts, follow instructions, and generate outputs differently.
- Some models support images or audio, while others accept text only.

Therefore, after changing a model or provider, re-run business evaluations and integration tests. Especially test the specific features your application relies on, rather than confirming only that a basic chat call succeeds.

## 8. Choosing a provider and model based on requirements

No single provider or model is best for every application. Define requirements before choosing:

| Criterion | Question to answer |
|---|---|
| Quality | Does the model handle the language, domain knowledge, and task complexity well? |
| Features | Does it support the required streaming, structured output, tool calling, or multimodal capabilities? |
| Latency | Does response time meet user experience targets? |
| Cost | Do token, request, storage, and infrastructure costs fit within budget? |
| Privacy | Where is data processed, how long is it retained, and is it used for other purposes? |
| Availability | Are appropriate quotas, SLAs, deployment regions, and fallback options available? |
| Operations | Can the team manage credentials, networking, scaling, updates, and observability? |
| Portability | Does the application need to switch providers or run locally in certain environments? |

A selection process can follow these steps:

1. Define the task: Q&A, summarization, classification, extraction, generation, or multimodal processing.
2. Classify the data: sensitivity, processing region, retention requirements, and access controls.
3. Shortlist providers whose endpoints and models satisfy mandatory constraints.
4. Pick candidate models and run them on the same evaluation dataset.
5. Measure quality, latency, error rate, and cost under near-production conditions.
6. Verify the exact features the application needs, not only text answer quality.
7. Lock in the model ID/deployment, provider, version, and configuration; document change and rollback procedures.

For high-risk tasks, rely on deterministic application rules and checks for critical decisions. Never delegate full decision authority to a model simply because its answer sounds convincing.

## 9. Distinguishing chat models from other model types

In AI systems, not every model has the same inputs and outputs:

| Model type | Inputs | Outputs | Common tasks |
|---|---|---|---|
| Chat / generative model | Messages, prompts, possibly accompanied by images or audio if supported. | Text, tool calls, or multimodal content. | Q&A, summarization, content generation. |
| Embedding model | Text or other data supported by the model. | Numeric vectors representing semantics. | Semantic search, RAG, and similarity comparison. |
| Reranking model | Query and list of documents/passages. | Relevance scores or ranked ordering. | Reordering retrieval results. |
| Image generation model | Prompt and optional image inputs. | Images. | Generating or editing images. |

A provider may offer multiple model types or support only a subset. In Spring AI, each capability group can have its own abstraction, integration, and starter. Do not treat a chat model as though it automatically provides embeddings or reranking.

## 10. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| Installing a starter installs the model | A starter is a Java dependency; the model may live on a remote service or separate runtime. | Verify the actual endpoint, model/deployment, and infrastructure. |
| The provider name is the model name | A provider typically offers many models. | Configure provider settings and model ID separately. |
| Changing models requires rewriting all integration code | Within the same provider and compatible API, you may only need to update the model ID/options. | Identify first whether the change is at the model layer or provider layer. |
| Switching providers only requires changing the model name | Providers may use different protocols, endpoints, and authentication. | Swap the integration and provider configuration, then retest. |
| Two similarly named models have identical capabilities | Versions, training, and supported features may differ. | Evaluate using your application's dataset and criteria. |
| Using a shared abstraction means every feature behaves identically | Abstractions cannot erase differences in capabilities and protocols. | Check feature support per specific model and provider. |
| Local models are always free | You may avoid API fees, yet still pay for servers, GPUs, electricity, storage, and operations. | Calculate total cost of ownership and maintenance. |

## 11. Observing actual runtime configuration

To know which layer your application is using, record configuration traceably:

- Integration/starter name and resolved dependency version.
- Selected provider, endpoint, or region (without logging credentials).
- Model ID or deployment name sent in requests.
- Key generation options such as temperature and output limits, if applicable.
- Response times, error states, and usage metadata when returned by the provider.
- Quality evaluation results after changing a model or provider.

Never log API keys, access tokens, or unnecessary personal data. If an endpoint contains internal details, log only safe identifiers or environment labels instead of full URLs.

When investigating an application calling the wrong model, check in order:

1. Does the dependency graph include the right integration/starter?
2. Which property source wins: config file, profile, environment variable, or command-line argument?
3. Which `ChatModel` bean is injected into `ChatClient`?
4. What is the actual model ID/deployment name sent in the request?
5. Which model/version does the provider map that deployment alias to?

A bean name or variable name in code is not enough to prove which model is actually running. When a provider uses aliases or deployments, inspect the provider-side deployment settings to identify the target model/version.

## 12. Practice exercise

Build a small Q&A service and clearly document the three integration layers:

1. Pick a provider with an appropriate test environment.
2. Add the corresponding Spring AI starter/integration and let the BOM manage versions.
3. Configure the endpoint and credentials via environment variables or a secret store.
4. Configure a model ID or deployment name provided by that service.
5. Use `ChatClient` to send a question and record relevant metadata.
6. Switch to another model within the same provider, then compare quality and latency.
7. If available, try a different provider and identify which dependencies, credentials, endpoints, and model identifiers had to change.
8. Write a summary table listing the actual library, provider, model/deployment, and version/configuration.

The deliverable is a working Spring AI call, configuration free of secrets in source code, and documentation stating clearly which integration, which service, and which model the application uses.

## 13. Key points to remember

- The integration library consists of the Java dependencies and adapters used by the application.
- The provider is the service or infrastructure receiving requests and handling authentication, quotas, and routing.
- The model is the AI component performing inference; it is selected by ID, tag, or deployment name depending on the provider.
- Adding a starter does not mean the model is downloaded or the service is ready.
- One provider can serve multiple models; the same model family can be hosted by different providers.
- Spring AI abstractions unify how calls are written, but do not make all providers and models identical in features or quality.
- When changing a model or provider, verify the actual configuration and re-run appropriate tests.
