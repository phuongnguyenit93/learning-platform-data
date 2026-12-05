# Distinguishing Model Capabilities from Framework Features

## Lesson Objectives

After this lesson, you can:

- Distinguish the inherent capabilities of an AI model from features of the provider API, Spring AI, and the Spring Boot application.
- Explain why a feature typically requires multiple layers working together to function in an application.
- Analyze streaming, structured output, tool calling, multimodal inputs, context windows, memory, and RAG by identifying the responsible layer for each part.
- Choose models and integration approaches based on empirical verification rather than solely on feature names or provider marketing.

## Why Separate the Layers?

When reading documentation about an AI model, we often see descriptions such as "supports JSON", "can use tools", "accepts images", "supports streaming", or "has a large context window". In framework documentation, we also encounter terms like `ChatClient`, prompt templates, structured output, tool callbacks, or streaming APIs.

These two sets of descriptions are related, yet they do not mean the same thing. The model provides reasoning and generation capabilities. The provider exposes those capabilities through a specific API. Spring AI standardizes how Java applications send requests and receive responses. The application still has to organize data, enforce business rules, and control actions.

If you misattribute framework features to the model, a development team might expect the model to save conversations on its own, query databases directly, or execute Java code itself. If you misattribute model capabilities to the framework, you might assume that calling one API enables every model to read images, call tools, or emit properly structured outputs. Both misunderstandings easily lead to flawed designs.

## Four Layers to Distinguish

An AI feature in a Spring Boot application typically flows through these four layers:

```mermaid
flowchart TB
    U[User or client] --> A[Spring Boot Application\nBusiness logic, data, access control]
    A --> S[Spring AI\nChatClient, ChatModel, Prompt, converters]
    S --> P[Provider API and runtime\nAuth, protocol, quotas, transport]
    P --> M[AI Model\nContent generation, reasoning, modality handling]
    M --> P --> S --> A --> U
```

| Layer | Primary responsibility | Examples |
|---|---|---|
| AI model | Capabilities arising from the model's architecture, training data, and inference process. | Generating text, recognizing image content if multimodal, emitting tool-call requests, processing context within model limits. |
| Provider API and runtime | How the provider hosts, configures, and exposes the model as a service. | Endpoints, authentication, quotas, rate limits, streaming transport, JSON schema mode, data processing region, and usage metadata. |
| Spring AI | Abstractions and integration mechanisms in the Spring ecosystem. | `ChatModel`, `ChatClient`, `Prompt`, `ChatResponse`, prompt templates, media mapping, streaming API, and converting outputs to Java objects. |
| Application | Business rules, data, security, and the end behavior experienced by users. | Authorization, history persistence, internal document retrieval, result validation, and deciding whether to execute actions. |

Boundaries between layers sometimes depend on the implementation. For example, streaming involves the model's generation process, the provider's API, and Spring AI's return types. What matters is identifying what each layer contributes rather than attributing the entire feature to a single component.

## Capabilities Belonging to the AI Model

The model is the component performing inference on inputs and generating outputs. The following capabilities are generally described at the model level, although actual support depends on the version and how the provider exposes the model.

### Language Generation and Understanding

A chat model can accept messages and generate text content based on context. Answer quality, instruction following, reasoning ability, learned knowledge, language handling, and consistency are model characteristics that must be evaluated.

Spring AI can send a `Prompt` and receive a `ChatResponse`, but the framework does not create the model's reasoning ability. If a model performs poorly on specialized Vietnamese or frequently confuses a concept, switching from `ChatModel` to `ChatClient` will not fix that limitation by itself.

### Context Window

The context window is the token limit the model can ingest and process in a single inference call. This limit usually covers input messages, conversation history, retrieved data, and output allowance, according to the model's or provider's rules.

Spring AI helps the application assemble message lists and send them. Using `ChatClient` or prompt templates does not expand the context window. If total input exceeds the limit, the provider may reject, truncate, or fail the request depending on the service.

The application must decide how to manage context: keep only recent turns, summarize older turns, retrieve relevant chunks, or reject oversized requests. Never assume the model automatically remembers everything sent in previous requests.

### Multimodal Capabilities

A multimodal model can process multiple data types, such as text and images, or audio and video in supported configurations. This is a capability of the model or model family. A text-only model will not suddenly understand images simply because the application attaches an image file to the request.

The provider must expose that capability via an appropriate endpoint and payload format. Spring AI supplies message/media representations so adapters can transmit data in the provider's protocol. The application is responsible for checking file validity, MIME types, sizes, and data access permissions.

### Tool Calling Capability

Some models can generate a tool-call request in a structure defined by the chat protocol. The model can propose a tool name and arguments based on the descriptions supplied. That does not mean the model actually ran a Java method or gained system access.

The model generates the *intent to call a tool*. The provider API defines how tool calls are represented. Spring AI can help register callbacks and orchestrate the call loop. The application supplies the real execution, validates arguments, enforces permissions, and decides whether to allow the action.

### Structured Output Capability

Models can be instructed to produce JSON or a specific structure. Some models/providers also support schema-guided or constrained decoding modes. Structural compliance and accuracy must be verified against the exact model, endpoint, and application dataset.

Merely asking "please reply in JSON" in a prompt does not guarantee valid JSON every time. A model may prepend commentary, omit fields, or return values outside the allowed set. Framework converters can transform content, but they cannot turn a wrong answer into valid business data.

## Features Belonging to the Provider API and Runtime

The provider operates the service delivering the model to the application. A provider may offer many API-layer features, not all of which are intrinsic capabilities of the model.

- **Endpoints and protocols:** API paths, request/response formats, how messages and media are transmitted.
- **Authentication and limits:** API keys, quotas, rate limits, request size limits, timeouts, and billing policies.
- **Streaming transport:** whether the endpoint emits events or chunks while the model generates the answer or returns only the final result.
- **Constrained output modes:** whether the API accepts JSON schemas, grammars, or supported formatting configurations.
- **Model management:** allowed model names, versions, aliases, deployment regions, and model update policies.
- **Metadata:** token counts, actual model used, finish reason, request IDs, or safety signals returned by the service.
- **Data policies:** processing location, retention period, data usage purposes, and service terms.

Two providers can serve the same model family yet expose different features. A model may technically accept images while a specific endpoint disables image input or requires a different media format. A provider can also enforce lower limits than the model's theoretical maximum.

Therefore, when documentation says "the model supports X", verify whether the provider enables X on the target endpoint, whether your account has access to it, and whether your current Spring AI version integrates that protocol.

## Features Provided by Spring AI

Spring AI lets application code work with models through familiar Spring abstractions. These abstractions standardize invocation and reduce custom glue code, but they do not replace the model's reasoning ability.

### `ChatModel` and `ChatClient`

`ChatModel` is the abstraction for sending prompts to a chat model and receiving responses. Concrete implementations connect to their respective providers.

`ChatClient` provides a fluent API for constructing requests, combining system/user messages, setting options, calling synchronously or streaming, and extracting output content. `ChatClient` makes business code cleaner to read; it is not a new model and does not make answers smarter on its own.

```java
String answer = chatClient.prompt()
    .system("You are a Java assistant. Explain concisely in English.")
    .user("What is dependency injection in Spring?")
    .call()
    .content();
```

In this example, Spring AI constructs and sends the request, while the explanation content is generated by the model configured behind `ChatClient`.

### `Prompt` and Prompt Templates

`Prompt` represents the input to a model, typically composed of one or more messages with distinct roles. Prompt templates let you reuse instructions and substitute variables with runtime data.

```java
PromptTemplate template = new PromptTemplate("""
    Explain {concept} for a learner at the {level} level.
    Use English and provide a Java example.
    """);

Prompt prompt = template.create(Map.of(
    "concept", "Spring Bean",
    "level", "beginner"
));

ChatResponse response = chatModel.call(prompt);
```

A template is a framework mechanism for building input text. It does not train the model, does not add new knowledge to model weights, and does not guarantee the model understands every interpolated value properly.

### `ChatResponse` and Output Conversion

`ChatResponse` exposes the result returned by the model alongside metadata supplied by the provider. Spring AI can provide converters to map content into Java types, for example via `ChatClient`'s `entity()` API.

```java
public record ProductAnswer(String name, String category, List<String> features) {}

ProductAnswer answer = chatClient.prompt()
    .system("Answer according to the fields of ProductAnswer.")
    .user("Briefly describe a mechanical keyboard.")
    .call()
    .entity(ProductAnswer.class);
```

Three distinct things happen here: the model generates content, the provider returns that content, and Spring AI converts it into a Java object. The application still needs to validate `name`, `category`, and `features` before storing or using them.

### Streaming API

Spring AI can represent content streams through reactive types such as `Flux<String>`. This lets the application process text chunks as they arrive.

```java
Flux<String> chunks = chatClient.prompt()
    .user("Briefly explain Spring Boot.")
    .stream()
    .content();
```

For this stream to deliver incremental data, the model/runtime must emit partial outputs and the provider API must support streaming for that request. Spring AI maps the provider stream onto an API the application can consume. If the provider or model configuration does not support streaming for that request, calling `.stream()` alone cannot create that capability.

## Breaking Down Frequently Confused Features

| Feature visible in the app | Model contribution | Provider/API contribution | Spring AI and application contribution |
|---|---|---|---|
| Answer generation | Ability to follow instructions and generate text. | Provides endpoint, model ID, auth, and limits. | `ChatModel`/`ChatClient` sends the prompt; application decides how to display and use the answer. |
| Streaming | Generates output incrementally during inference. | Delivers chunks/events over a streaming endpoint. | Spring AI exposes a reactive stream; application forwards to the client and handles disconnects. |
| Structured output | Produces content following the requested structure; some models support tighter constraints. | May provide constrained JSON/schema mode. | Converters map to Java types; application validates data and business rules. |
| Image reading | Visual understanding of a multimodal model. | Endpoint accepts media and defines formats and limits. | Spring AI represents media; application validates files and access permissions. |
| Tool calling | Generates a tool-call request with name and arguments. | Protocol for expressing tool calls and tool results. | Spring AI helps dispatch callbacks; application implements functions, validates, and authorizes. |
| Multi-turn conversation | Processes messages sent in the current request. | Accepts message sequences per protocol. | Application stores history and selects messages to send; Spring AI may provide memory integration abstractions. |
| RAG | Reads and synthesizes context supplied in the prompt. | Provides the model and possibly separate embedding/vector services. | Application or retrieval component locates documents; Spring AI provides integration abstractions; document access control rests with the application. |

The table above describes typical responsibilities. Actual features may depend on the Spring AI version, adapter, provider, and model in use.

## Example: One Request, Multiple Layers Collaborating

Suppose an application helps staff look up order statuses in natural language. A user asks: "Has order A102 been delivered yet?". The system needs to answer based on real data.

The model can understand the question and emit a request to call the tool `findOrderStatus` with ID `A102`. However, the model does not know the current status in the database, nor does it have permission to access the database on its own.

The provider transmits the tool call according to its API protocol. Spring AI can receive that request and dispatch the registered callback. The application executes the lookup function, verifies that the user is authorized to view order A102, and returns the tool result into the conversation loop. The model then generates the final answer based on that result.

The processing flow can be illustrated as follows:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant S as Spring AI
    participant P as Provider API
    participant M as Model
    participant D as Database
    U->>A: Ask status of order A102
    A->>S: Build prompt and declare tool
    S->>P: Send request with tool description
    P->>M: Forward request to model
    M-->>P: Propose calling findOrderStatus(A102)
    P-->>S: Return tool call
    S->>A: Dispatch callback
    A->>A: Authenticate identity and order view permission
    A->>D: Query order status
    D-->>A: Delivery result
    A-->>S: Return tool result
    S->>P: Send result for model to finish answer
    P->>M: Pass tool result
    M-->>P: Generate answer
    P-->>S: Final response
    S-->>A: Answer content
    A-->>U: Display result
```

If the model emits the right tool name and arguments, yet the application lacks a matching callback, the operation still cannot complete. If the callback queries the database without checking permissions, the application could leak data. The model only participates in interpretation and proposing actions; the application owns execution.

## Memory and RAG Are Not the Model's Own Memory

Models generally process only the context included in the current request. When a new request does not resend history, never assume the model remembers the earlier conversation. The model's trained weights are also not private storage for each user's data.

To deliver a multi-turn conversational experience, the application must store messages or a summary in a data store and inject relevant portions into the prompt on the next turn. Spring AI can provide abstractions to plug in chat memory mechanisms, but choosing where to store data, retention periods, tenant isolation, and read permissions remain application decisions.

RAG (Retrieval-Augmented Generation) works in a similar way. A retrieval component finds relevant document passages, and the application injects those passages into context for the model to synthesize. The model does not automatically know the contents of internal document repositories simply because the application uses Spring AI. Search, permission filtering, index updates, and source attribution all must be designed explicitly.

Embedding models and chat models also play two distinct roles. An embedding model converts text into vectors to support similarity search; a chat model generates answers. Some providers offer both, yet you should never assume an arbitrary chat model can substitute for an embedding model.

## Limitations That Cannot Be Solved by the Framework Alone

Several concerns sit outside the scope of integration abstractions:

- **The model does not know the application's private data:** you must retrieve appropriate data, supply it in context, and enforce access control.
- **The model can answer incorrectly or hallucinate:** you need reliable data sources, validation, quality evaluation, and fallback responses when evidence is missing.
- **The model has no inherent business permissions:** the server must authenticate users, authorize actions, and validate every operation.
- **The model has context and modality limits:** the framework cannot expand the context window on its own or turn a text-only model into an image-reading model.
- **Outputs can vary:** the same prompt can generate different answers; evaluate against defined criteria and acceptable thresholds.
- **Services can fail or be throttled:** applications need timeouts, concurrency limits, rate-limit handling, and sensible retry policies.

The framework can supply abstractions and extension points to implement these safeguards. It cannot guarantee data quality, access control, or result correctness if the application does not design those rules.

## How to Verify Which Layer Owns a Feature

When you see a claim like "the model supports JSON" or "Spring AI supports tool calling", check step by step:

1. **What can the model actually do?** Can the model truly accept this data type, produce the desired structure, or emit tool calls in test scenarios?
2. **What does the provider expose?** Do the endpoint, account, and model version enable that feature? Are there request, schema, media, or streaming restrictions?
3. **How does Spring AI integrate it?** Does your current version have the matching adapter/API? What configuration and data types are required? Are there differences across providers?
4. **What else must the application do?** Does it need to store history, retrieve data, validate, enforce authorization, confirm actions, or handle errors?
5. **Has it been tested end-to-end?** Run against the actual model, endpoint, adapter, and deployment config; do not conclude from a single demo snippet or documentation for a different layer.

A small compatibility matrix helps record findings before deep development:

| Requirement | Model | Provider/API | Spring AI version/adapter | Test result |
|---|---|---|---|---|
| Generate domain-specific Vietnamese | Needs quality evaluation | Model available on endpoint | Matching `ChatModel` exists | Record prompt set and grading criteria |
| Streaming | Generates incrementally | Endpoint supports streaming | Adapter maps to `Flux` | Verify chunks, timeouts, and cancellation |
| Structured output | Follows schema at required fidelity | With or without schema mode | Converter supports target type | Test malformed JSON, missing fields, and edge values |
| Read images | Model supports vision | Endpoint accepts target media | Adapter supports `Media` | Test MIME types, sizes, and hard-to-read images |
| Tool calling | Emits valid tool calls | API supports tool protocol | Tool registration/dispatch mechanism exists | Test invalid arguments and execution permissions |

Update this matrix whenever changing models, providers, starters, or Spring AI versions. The fact that a feature works with provider A does not prove it will behave identically with provider B.

## Design Choices in a Spring Boot Application

To keep boundaries clean, organize the application around these principles:

- Place `ChatClient` or `ChatModel` calls inside dedicated services rather than letting controllers depend on provider details.
- Keep prompt templates and context-building rules where they can be reviewed, versioned, and tested.
- Treat responses and structured outputs as untrusted input requiring validation before entering business logic.
- Keep tool execution inside application services with authorization checks; never delegate decision authority to model-generated content.
- Manage conversation history and retrieved data in appropriate stores, partitioned by user or tenant.
- Store API keys and sensitive configuration in a secret manager or environment variables; minimize data sent to providers.
- Monitor provider, model, latency, usage, and error categories; avoid logging sensitive content.
- When changing models or providers, re-run relevant prompt, structured output, streaming, and tool-calling evaluations.

You do not need to invent a brand-new abstraction layer for every feature. Separate responsibilities where doing so helps manage change, security, testing, or provider choice. The goal is knowing clearly who owns the data and actions at every step.

## Self-Check Exercises

For each statement below, identify the primary responsible layer and explain which other layers must collaborate:

1. "The model can read an invoice image and recognize the total amount."
2. "The application receives parts of the answer incrementally via `Flux<String>`."
3. "The system remembers what the user asked last week."
4. "The model proposes calling a function to look up an account balance."
5. "The result is mapped to `TicketSummary` and contains no `urgency` value outside the allowed set."

Analysis hints:

- (1) Visual capability belongs to the model; the provider must accept images, and Spring AI must map the media properly.
- (2) `Flux<String>` is how Spring AI represents a stream; the provider needs streaming support, and the model/runtime must emit output incrementally.
- (3) This is memory managed by the application or a storage system; relevant history must be fed back into context when needed.
- (4) The model emits the tool call; the provider transmits it; Spring AI can dispatch it; the application executes it after authentication and authorization.
- (5) The model generates the content, the converter maps it into `TicketSummary`, and validation against the allowed value set belongs to application rules.

## Key Takeaways

- The model supplies reasoning and generation capabilities; the provider supplies the API and runtime; Spring AI standardizes integration; the application owns business logic, data, and security.
- `ChatClient`, `ChatModel`, `Prompt`, templates, streaming APIs, and converters are integration components, not proof that a model supports a capability it lacks.
- Streaming, structured output, tool calling, and multimodal inputs typically require multiple layers working together.
- Memory, RAG, authorization, and action execution require application logic or infrastructure; models do not inherently possess data or access rights.
- Always verify capabilities against the exact model, endpoint, provider, adapter, and Spring AI version, then confirm with end-to-end tests.
