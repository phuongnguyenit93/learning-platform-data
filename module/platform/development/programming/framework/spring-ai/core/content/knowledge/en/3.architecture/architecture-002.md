# Relationship Between ChatModel, StreamingChatModel, and ChatClient

In Spring AI Core, `ChatModel`, `StreamingChatModel`, and `ChatClient` participate together in a chat model interaction flow, but they sit at different abstraction layers. `StreamingChatModel` describes the contract for receiving results as a stream; `ChatModel` extends that contract and adds synchronous calls; `ChatClient` provides an application-level fluent API for building prompts, choosing how to receive results, and converting responses.

Understanding this relationship properly helps you choose the right abstraction when writing Spring Boot services, organize dependency injection, and handle the difference between complete responses and incrementally generated data parts. Within the scope of Spring AI Core, this is the foundation for building chat, streaming, structured output, and provider integration features in a controlled manner.

## 1. Architectural Overview

The three components are not three equivalent ways of making a call. They connect to one another in the following structure:

```mermaid
flowchart TB
    A[Spring Boot service] --> B[ChatClient]
    B --> C[Prompt]
    C --> D[ChatModel]
    D -. extends .-> E[StreamingChatModel]
    D --> F[call Prompt]
    E --> G[stream Prompt]
    F --> H[ChatResponse]
    G --> I[Flux ChatResponse]
    H --> J[Complete result]
    I --> K[Result parts over time]
```

The diagram can be read in three points:

1. `StreamingChatModel` is the low-level contract describing the `stream(Prompt)` operation returning `Flux<ChatResponse>`.
2. `ChatModel` extends `StreamingChatModel` and adds `call(Prompt)` returning a single `ChatResponse`. A `ChatModel` implementation can therefore provide both interaction styles.
3. `ChatClient` sits at the consumer layer. It accepts a `ChatModel`, helps build prompts via a fluent API, and lets you choose `call()` or `stream()` at execution time.

In Spring AI 1.0.x and 2.x APIs, the inheritance relationship between `ChatModel` and `StreamingChatModel` is expressed directly in the interface definition. Check the Javadoc matching your project's exact dependency version when working with older releases or changed APIs.

## 2. `StreamingChatModel`: The Contract for Returning Results as a Stream

`StreamingChatModel` represents the capability to send a `Prompt` and receive parts of the response over time. The core API looks like this:

```java
public interface StreamingChatModel {
    Flux<ChatResponse> stream(Prompt prompt);
}
```

`Flux` comes from Project Reactor. It represents a sequence of elements that can be emitted after the method returns, rather than requiring the application to wait for the entire result before receiving a single object.

Direct invocation example:

```java
Prompt prompt = new Prompt(
    new UserMessage("Explain dependency injection in Spring.")
);

Flux<ChatResponse> responseStream = streamingChatModel.stream(prompt);

responseStream.subscribe(response -> {
    String chunk = response.getResult().getOutput().getText();
    System.out.print(chunk);
});
```

In this example, each emitted `ChatResponse` element contains the data received at a given moment during generation. An element is not necessarily a complete word, sentence, or paragraph. Chunk boundaries depend on the provider and how the model transmits data.

Streaming is suitable for chat UIs that need to display content incrementally, tasks with long generation times, or reactive pipelines. Applications can forward text fragments to the browser via Server-Sent Events or another streaming protocol.

Several aspects need to be handled:

- **Completion:** knowing when the stream ends normally to close the generating state.
- **Mid-stream errors:** errors may occur after the user has already received part of the answer. The UI needs to indicate an incomplete result.
- **Cancellation:** when a user leaves the screen or cancels the request, cancellation must propagate down to the subscription to avoid continuing to consume resources.
- **Backpressure:** the subscriber may consume slower than the emission rate; design the pipeline appropriately for actual load.
- **Non-blocking:** avoid calling `.block()` on the event loop of a reactive application.

Not every provider or model supports streaming to the same degree. An implementation may not implement this capability or may throw `UnsupportedOperationException` when `stream()` is called. Having a variable typed as `StreamingChatModel` only declares the Java contract; the application must still verify the capabilities of the configured provider/model.

## 3. `ChatModel`: The Chat Contract Including Synchronous and Streaming

`ChatModel` is the primary abstraction for interacting with a chat model. It extends `StreamingChatModel` and adds synchronous invocation:

```java
public interface ChatModel
        extends Model<Prompt, ChatResponse>, StreamingChatModel {

    ChatResponse call(Prompt prompt);
}
```

Because it extends `StreamingChatModel`, a `ChatModel` provides both operations:

| Operation | Return Type | How the Application Receives Results |
| --- | --- | --- |
| `call(Prompt)` | `ChatResponse` | Receives the response after the call finishes |
| `stream(Prompt)` | `Flux<ChatResponse>` | Receives response parts over time |

Synchronous invocation example:

```java
Prompt prompt = new Prompt(
    new UserMessage("State three benefits of dependency injection.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

The application receives a single `ChatResponse` after the model finishes the call. This approach is easy to use in business services that need the result before performing the next step, such as generating a summary or classifying a request.

If the same model supports streaming, you can call the inherited method:

```java
Flux<ChatResponse> chunks = chatModel.stream(prompt);
```

Therefore, `ChatModel` is usually the right dependency when a component needs the option to choose between synchronous and streaming modes. If a component only needs streaming, you can declare the dependency with the narrower `StreamingChatModel` type to express that exact requirement.

`ChatResponse` is the common result structure. It can hold one or more `Generation` objects along with metadata, depending on the model and configuration. With streaming, each chunk may contain only a portion of the content. Do not treat a chunk as if it were the complete response if the business logic requires the full text or a complete JSON structure.

## 4. `ChatClient`: Fluent API at the Application Layer

`ChatClient` provides a more readable usage experience for Spring Boot services. It is built on top of a `ChatModel`, helping the application assemble parts of a `Prompt`, execute the call, and retrieve the result in the desired type.

In Spring Boot, once the provider starter and appropriate configuration are set up, the application can typically receive `ChatClient.Builder` via dependency injection:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("You are a technical assistant. Answer concisely and accurately.")
            .user(question)
            .call()
            .content();
    }
}
```

Here, `ChatClient` takes care of building the prompt through `.system()` and `.user()` calls. When calling `.call().content()`, the client uses synchronous mode and returns the text content after the model finishes.

If streaming is needed, the service can use the same client:

```java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .system("You are a technical assistant. Answer clearly part by part.")
        .user(question)
        .stream()
        .content();
}
```

`stream().content()` returns `Flux<String>` so the application can forward text fragments to the presentation layer. If fuller response information needs to be preserved, you can choose the method returning `ChatResponse` or the corresponding response type in the API version being used.

`ChatClient` also offers different ways to retrieve results:

| Retrieval Method | Purpose |
| --- | --- |
| `call().content()` | Retrieve text content |
| `call().chatResponse()` | Retrieve `ChatResponse` and metadata |
| `call().entity(MyDto.class)` | Convert output to a Java type |
| `stream().content()` | Receive text fragments via `Flux<String>` |
| `stream().chatResponse()` | Receive structured response parts via stream |

Specific method names may vary across versions. The unchanging architectural point is that `ChatClient` shapes the application-layer API experience, while `ChatModel` executes the model communication contract.

## 5. Processing Flow When Calling Through ChatClient

For a synchronous call, the general flow is as follows:

1. The service calls `chatClient.prompt()` and adds system messages, user messages, history, or required data.
2. `ChatClient` creates a `Prompt` from the configured content.
3. The client invokes `ChatModel.call(prompt)`.
4. The provider integration converts the prompt into the AI service's request and sends it.
5. The provider returns the result; the integration maps the result into a `ChatResponse`.
6. `ChatClient` provides the content, response, or converts to a Java type according to the method the application chose.

With streaming, the steps for preparing the prompt and selecting the model remain similar. The main difference lies in the invocation operation: the client uses `stream(prompt)` and forwards response parts to the subscriber. The application can start displaying results before the entire content finishes generating.

```mermaid
sequenceDiagram
    participant S as Service
    participant C as ChatClient
    participant M as ChatModel
    participant P as Provider API
    S->>C: prompt().user(question)
    alt Synchronous call
        S->>C: call().content()
        C->>M: call(Prompt)
        M->>P: Send request
        P-->>M: Complete response
        M-->>C: ChatResponse
        C-->>S: String content
    else Streaming
        S->>C: stream().content()
        C->>M: stream(Prompt)
        M->>P: Send streaming request
        loop While data arrives
            P-->>M: Partial result
            M-->>C: Flux chunk
            C-->>S: String chunk
        end
        P-->>M: End of stream
    end
```

The diagram illustrates logical responsibilities. Details such as the HTTP client, scheduler, advisors, and how the provider chunks data depend on configuration and the specific implementation.

## 6. When Should You Use Which Abstraction?

The choice depends on the code layer you are writing and the level of control required:

| Need | Suitable Choice | Reason |
| --- | --- | --- |
| Service needs to quickly build prompts and retrieve text | `ChatClient` | Fluent API clearly expresses instructions and input data |
| Service needs metadata or the full response | `ChatClient` with `chatResponse()` or `ChatModel` | Can access `ChatResponse` rather than just a text string |
| Service needs to choose synchronous or streaming at a low level | `ChatModel` | Provides both `call()` and `stream()` |
| Component only consumes streaming data | `StreamingChatModel` | Depends strictly on the contract the component requires |
| Building an adapter, orchestrator, or custom integration layer | `ChatModel` or `StreamingChatModel` | Direct control over prompt, response, and model call lifecycle |
| Application needs advisors, default prompt configuration, or DTO conversion | `ChatClient` | Provides extension points at the application layer |

For most business services in a Spring Boot application, `ChatClient` is a convenient starting point. Use `ChatModel` directly when you need fine-grained request/response control or are building a higher-level abstraction. Use `StreamingChatModel` when you want to explicitly declare that a component depends solely on streaming capability.

You should not create a wrapper class around `ChatClient` just to rename a few methods. A surrounding service is useful when it genuinely adds business rules, prompt management, result validation, retry policies, or access control.

## 7. Dependency Injection and Configuration

An implementation supplied by a provider starter can be configured by Spring Boot as a `ChatModel` bean. Because `ChatModel` extends `StreamingChatModel`, that bean can also be used via the `StreamingChatModel` type if the implementation supports streaming operations.

Example injecting `ChatModel` so a service can use both modes:

```java
@Service
public class ModelGateway {
    private final ChatModel chatModel;

    public ModelGateway(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse complete(Prompt prompt) {
        return chatModel.call(prompt);
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return chatModel.stream(prompt);
    }
}
```

If only streaming is needed, you can inject the `StreamingChatModel` type:

```java
@Service
public class StreamingGateway {
    private final StreamingChatModel streamingChatModel;

    public StreamingGateway(StreamingChatModel streamingChatModel) {
        this.streamingChatModel = streamingChatModel;
    }

    public Flux<ChatResponse> stream(Prompt prompt) {
        return streamingChatModel.stream(prompt);
    }
}
```

These are two interchangeable ways to declare dependencies based on the component's needs. If the application has multiple providers or multiple beans implementing the same interface, you must configure the selected bean using `@Qualifier`, `@Primary`, or an appropriate selection mechanism. Do not rely on bean initialization order to select a provider.

`ChatClient.Builder` is typically auto-configured based on a `ChatModel` already present in the context. When multiple clients with different default prompts or advisors are needed, you can create separate clients from a configured builder. Check how the builder is provided in your project's Spring AI version to avoid accidentally sharing stateful configuration across request flows.

## 8. Key Differences Between call and stream

The two modes share the goal of receiving the model's answer, but have different lifecycles:

| Aspect | `call()` | `stream()` |
| --- | --- | --- |
| Result type | A single `ChatResponse` | `Flux<ChatResponse>` |
| When data is received | After the call completes | As each data part becomes ready |
| UI experience | Displayed after result is complete | Can be displayed incrementally |
| Error handling | Call-level error | Errors may occur after several chunks |
| Cancellation | Request cancellation or client timeout | Subscription and streaming connection cancellation |
| Resources | May hold request during wait time | Keeps subscription/connection open throughout the stream |

Streaming does not make the model infer faster; it changes how the application receives and forwards data. Total completion time may be similar to a synchronous call, while time to first displayed content is typically shorter. When measuring performance, separate time to first chunk, inter-chunk latency, and total completion time.

A text chunk is not necessarily a complete sentence. If the application needs to inspect JSON, validate a DTO, or make a business decision based on the entire answer, wait for the stream to finish or use an appropriate aggregation mechanism before processing. Do not execute side effects just because a partial transient output looks valid.

## 9. Common Design Mistakes

**Confusing `ChatClient` with the model:** `ChatClient` is an application-layer facade. Provider integration is wired through `ChatModel`; changing models typically involves the configuration or `ChatModel` bean that the client uses.

**Assuming `ChatModel` only supports synchronous calls:** in the 1.0.x and 2.x APIs, `ChatModel` extends `StreamingChatModel`. Even so, verify whether the implementation actually supports streaming.

**Assuming having a `Flux` guarantees the provider can stream:** the return type expresses the reactive contract, while execution capability depends on the implementation. Some models may reject streaming operations.

**Using `.block()` in a reactive flow:** this operation can block the event loop and degrade request throughput. Return `Flux` to the appropriate layer or offload blocking work to a scheduler designed for that purpose.

**Treating a chunk as the final response:** a chunk may contain incomplete content. Aggregate or wait for completion when JSON, DTOs, or business decisions are needed.

**Letting `ChatClient` replace business validation:** mapping to a `String` or DTO does not prove the answer is correct. The service still needs to validate data, check permissions, and enforce business rules.

## 10. Testing the Relationships Between Abstractions

Testing should verify the service's behavior and how it uses the abstractions, rather than requiring the model to return a fixed sentence.

- For a service using `ChatModel`, mock `call(Prompt)` and verify the prompt is constructed correctly; check that the result maps properly to the domain.
- For a service using `StreamingChatModel`, supply a `Flux` consisting of multiple chunks and verify that the application forwards, aggregates, or cancels the stream as expected.
- For a service using `ChatClient`, verify system/user message content, model options, and how `content`, `chatResponse`, or `entity` is retrieved.
- For integration tests, verify that the real provider supports `call()` and `stream()` as expected by configuration; limit request count and cost.
- For error tests, simulate timeouts, exceptions at stream start, and errors after a few chunks to verify the application does not mark an incomplete answer as successful.

AI output is non-deterministic. Unit tests should check structure, rules, and state; evaluation tests use representative datasets to track quality. When changing providers or model versions, retest both synchronous and streaming modes because metadata, finish reasons, chunking behavior, and feature support may differ.

## 11. References

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): defines `ChatModel`, `StreamingChatModel`, `Prompt`, and `ChatResponse`.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): how to build prompts, invoke synchronously, stream, and retrieve responses via `ChatClient`.
- [Spring AI 1.0.x Javadoc — ChatModel](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/model/ChatModel.html) and [StreamingChatModel](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/model/StreamingChatModel.html): interface contracts of the 1.0.x line.

When implementing, use the documentation matching the Spring AI version declared in your project. Examples in this article illustrate API relationships and usage; imports, constructors, builders, and some utility methods may change across versions.
