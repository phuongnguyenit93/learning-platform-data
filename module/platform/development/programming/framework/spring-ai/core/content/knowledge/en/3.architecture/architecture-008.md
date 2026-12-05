# Extension Points and Lifecycle of a Model Invocation

A model invocation in a Spring Boot application consists of multiple steps: the application prepares data, Spring AI builds the prompt, extension components may augment or transform the request, `ChatModel` forwards the request to the provider, and the response travels back to the application to be converted and validated. Understanding this lifecycle helps you place the right logic in the right layer, adding capabilities like memory, retrieval, tool calling, and observability without cluttering business services.

In Spring AI, `ChatClient` is the convenient entry point for conversational flows. `Advisor` is one of the key extension mechanisms around client invocations. `ChatModel` is the abstraction executing model interactions; the provider integration handles communication with the specific service or runtime. Each layer has a distinct responsibility boundary.

## 1. The Big Picture of an Invocation

A synchronous flow typically looks like this:

```mermaid
flowchart TD
    A[Business service] --> B[ChatClient]
    B --> C[Build Prompt: system, user, context, options]
    C --> D[Pre-call advisor chain]
    D --> E[ChatModel]
    E --> F[Provider integration]
    F --> G[Provider API or runtime]
    G --> H[Model inference]
    H --> I[Provider response]
    I --> J[ChatResponse]
    J --> K[Post-call advisor chain]
    K --> L[content / entity / response]
    L --> M[Validate and apply business rules]
```

This is a conceptual diagram. Depending on enabled features, some steps may be nested or performed by the provider. For instance, tool calling may create an additional exchange loop between the model and tools before completing the answer.

## 2. Detailed Lifecycle of a Synchronous Call

### Step 1: Application Receives the Request and Prepares Context

The business service determines what the user wants to do, checks permissions, and retrieves required data. Data placed into the prompt may come from the current request, a database, conversation history, or a retrieval system.

This is where the application decides which data is permitted to leave the system. Do not let advisors or models decide business data access permissions on their own. Before calling AI, restrict content according to user permissions, processing purpose, and data policies.

### Step 2: ChatClient Builds the Request

`ChatClient` provides a fluent API to assemble system messages, user messages, templates, model options, and per-call parameters. Default settings can be configured when creating the client; data varying per request is passed at invocation time.

```java
String answer = chatClient.prompt()
        .system("You are a customer support assistant. Only use the provided information.")
        .user(question)
        .call()
        .content();
```

In this example, `prompt()` begins building a request, `system()` and `user()` add messages, `call()` executes the synchronous invocation, and `content()` extracts text content from the result. By this point, the application has described the request; sending HTTP traffic to the provider is handled by the model and provider integration layers.

If using prompt templates, variables are combined with input data before sending. Validate data injected into templates and avoid placing untrusted content verbatim in positions that could alter system instructions.

### Step 3: Advisor Chain Processes the Request

An advisor is an extension point for cross-cutting processing around `ChatClient` invocations. An advisor can inspect or transform the request, enrich context, apply memory, perform retrieval, check conditions, or process the response after the model returns.

Several built-in advisors in Spring AI serve needs such as chat memory and retrieval augmentation. Applications can also write custom advisors when a rule applies across multiple invocations.

Advisors can be registered at the client level to apply by default:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            Advisor conversationAdvisor) {
        return builder
                .defaultSystem("You are a customer support assistant.")
                .defaultAdvisors(conversationAdvisor)
                .build();
    }
}
```

The example assumes `conversationAdvisor` has been configured as a bean suited to the application. An advisor may require per-conversation parameters, such as conversation ID or tenant ID; these values must come from the application's authenticated context.

Advisors have an execution order. When multiple advisors exist, ordering affects how requests are transformed and how responses pass through post-call handlers. Clearly define which advisor must run first, which advisor needs to see already-processed results, and avoid letting two advisors overwrite the same data segment without a clear convention.

For synchronous processing, advisor APIs around calls are typically called call advisors. For streaming, streaming-capable advisors are needed; do not assume an advisor written only for synchronous request/response automatically handles every element of a stream properly.

### Step 4: ChatModel and Provider Integration Execute the Call

Once the request is prepared, `ChatClient` forwards the request to `ChatModel`. `ChatModel` provides the shared Java contract for invoking the model. The provider-specific implementation maps prompts, messages, options, and metadata into a request understood by the AI service or runtime.

The provider integration typically handles:

- Setting up endpoints, authentication, and required headers.
- Converting system/user/assistant messages and multimodal data into the API format.
- Mapping shared `ChatOptions` and provider-specific options.
- Sending the request, receiving the response, and converting data back into Spring AI types.
- Translating transport or service errors into appropriate application-layer exceptions.

The provider routes the request to the selected model. The model runs inference and generates one or more results according to service capabilities, configuration, and policies. Spring AI cannot make all providers share identical limits, capabilities, or behaviors.

### Step 5: Response Returns and Is Processed

The provider returns data to the `ChatModel` implementation, and the response is represented using Spring AI types such as `ChatResponse` and generations. The response can carry content, model metadata, finish info, and usage if supplied by the provider.

The advisor chain can continue processing the response. The application then chooses the level of data to read:

- `content()` retrieves text content conveniently for simple cases.
- `entity(MyDto.class)` requests conversion of the result into a Java type.
- `chatResponse()` or the corresponding response API is used when detailed metadata and generation inspection are needed.

Converting to a DTO does not mean the data is valid. The application must still validate required fields, value domains, permissions, and business rules before using it.

## 3. Main Extension Points

| Extension Point | Role | Usage Example |
| --- | --- | --- |
| `ChatClient.Builder` | Shared default configuration for the client | Default system message, advisors, options, or tool callbacks |
| Prompt template | Generates messages from templates and input data | Standardizing order summary prompts or policy-based responses |
| Advisor | Intercepts request/response around invocations | Memory, retrieval, validating or enriching context, shared processing logs |
| Tool callback | Provides operations the model can request to execute | Inventory lookup, fetching order status, or calculations via business services |
| Structured output | Converts content into Java types or defined structures | Request classification DTOs, summaries, or extraction results |
| `ChatModel` and `ChatOptions` | Customizes model invocation or provider integration | Selecting models, configuring custom parameters, or implementing an unsupported provider |
| Observation and tracing | Monitors activity and performance | Measuring latency, status, call counts, and usage when available |

Not every piece of processing should become an advisor. Business rules meaningful only to a single use case belong in the business service. Advisors fit cross-cutting behavior shared across many chat calls with a clear contract. Tool callbacks fit when the model needs to ask the application to execute a specific operation. Provider integration fits protocol differences at the AI service layer.

## 4. Tool Calling Adds Another Loop in the Lifecycle

Tool calling allows the model to propose calling a tool registered by the application. For example, a sales assistant may need to look up inventory before answering a customer.

```mermaid
sequenceDiagram
    participant App as Spring Boot Service
    participant AI as Spring AI / ChatModel
    participant Provider as Provider and model
    participant Tool as Tool callback
    App->>AI: Prompt + list of available tools
    AI->>Provider: Send request
    Provider-->>AI: Tool call request
    AI->>Tool: Execute callback with arguments
    Tool-->>AI: Tool result
    AI->>Provider: Send tool result in next turn
    Provider-->>AI: Completed answer
    AI-->>App: ChatResponse
```

This is a conceptual flow; the number of exchange rounds depends on the model and the tool calling process. The application registers tool callbacks and describes their functionality, while the model can choose to request a tool call based on the prompt. Spring AI and the provider integration coordinate the exchange of tool calls and results.

The model only proposes operations. The application still controls whether the operation is permitted. Tool callbacks must validate arguments, user identity, tenant, access permissions, and data limits. For impactful operations such as creating orders, canceling transactions, or sending notifications, appropriate business confirmation steps and duplicate-execution protections are required.

## 5. Streaming Has a Different Lifecycle from Synchronous Calls

With synchronous calls, the application usually waits for the complete response before processing. With streaming, the model emits results in multiple parts; Spring AI turns them into a stream for the application to consume progressively.

```java
Flux<String> answerStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

`stream()` initiates the stream; `content()` retrieves text content fragments. At the web layer, the application can forward these fragments to clients using an appropriate streaming protocol.

The streaming lifecycle requires attention to the following scenarios:

1. Advisors must support streaming if each element of the stream needs to be observed or transformed.
2. Errors can occur after some content fragments have already been sent; clients need to handle termination status and mid-stream errors.
3. When a user disconnects or cancels the subscription, the application should propagate cancellation signals down to the model call layer if the implementation supports it.
4. Do not execute business actions based solely on partial streaming content. If the entire result needs validation, accumulate the stream, wait for completion, and then inspect it.

Streaming improves time to first displayed token, but does not eliminate overall latency, token limits, or model non-determinism.

## 6. Errors Can Occur at Multiple Stages

Not all errors originate from the model. Categorizing by stage helps choose the right handling strategy:

| Stage | Example Error | Handling Approach |
| --- | --- | --- |
| Context preparation | Missing data, unauthorized access, or missing template variables | Return a business error or request missing data before calling the model |
| Advisor | Retrieval failure, memory error, or custom logic failure | Log the failing advisor; apply fallback only when the use case allows |
| Provider connection | Wrong API key, timeout, network failure, or rate limit | Check configuration; bounded retry with backoff for transient errors |
| Model inference | Model refusal, empty response, or abnormal termination | Handle returned status; display an appropriate message or reroute |
| Tool callback | Invalid arguments, insufficient permissions, or downstream business system failure | Validate inside the tool; return controlled errors without leaking internal data |
| Output conversion | Unparseable JSON or DTO missing fields | Return validation error, attempt bounded repair, or ask the user to supplement |
| Streaming | Stream interrupted or error after several chunks | Emit clear error/end state; never treat partial output as complete |

Never unconditionally retry every exception. Retries can incur extra cost and for generative calls may produce a different result. In particular, never automatically repeat a side-effecting tool callback without ensuring idempotency.

## 7. Observing and Tracing the Invocation Lifecycle

When a request is slow or returns abnormal results, you need to know where time was spent: data preparation, advisors, provider, model, or tool callbacks. Spring AI integrates with Micrometer's observation mechanism to support collecting observability data for AI operations; the level of detail depends on configuration and the provider.

A useful trace typically links the business request's correlation ID with the model call and related tool calls. You can track:

- Provider name, model or deployment, and operation type.
- Execution duration, success/error status, timeouts, and retry counts.
- Token usage or usage metadata when returned by the provider.
- Duration and status of critical advisors, retrieval steps, or tool callbacks.
- Prompt/template version and application version ID for comparing changes.

Do not log full prompts, responses, or tool data by default. These contents may contain personal data, trade secrets, or credentials. Prefer metadata, IDs, and sanitized data; restrict log access permissions and retention times according to system policy.

## 8. Principles for Choosing the Right Extension Point

When adding a capability, place it in the layer with the matching responsibility:

- Application-wide defaults such as system messages and options belong in `ChatClient.Builder`.
- Cross-cutting logic around multiple invocations such as memory, retrieval, or request/response inspection fits advisors.
- Operations the model can ask the application to execute belong in tool callbacks; permissions and validation remain controlled by the application.
- Rules specific to a single use case belong in the business service.
- Protocol differences, authentication, and provider request/response mapping belong in the provider integration or `ChatModel` implementation.
- Converting results into Java types belongs to structured output mechanisms; value validation remains the application's responsibility.
- Measuring duration and status belongs to observability, which can combine correlation IDs across layers.

Avoid placing the same responsibility in multiple layers. For example, if a service already appends conversation history, do not let another advisor automatically append the same history again. If a retrieval advisor already injects documents into the prompt, make sure the service does not insert the same documents twice.

## 9. Self-Check

1. Why does `ChatClient` not directly handle every HTTP detail of each provider?
2. Which parts of an invocation can an advisor intercept? Why does advisor ordering matter?
3. How does tool calling differ from a standard model invocation in the lifecycle?
4. Why does streaming require separate handling for mid-stream errors and cancellation signals?
5. Should data access permission checks be placed in an advisor or a business service? Explain each layer's responsibility.
6. When investigating a slow invocation, which metadata fields help identify the slow stage without logging the entire prompt?

Once you understand the lifecycle across services, `ChatClient`, the advisor chain, `ChatModel`, providers, and responses, you can extend a Spring AI application at clear extension points, control errors, and observe the behavior of every model invocation.
