# ChatResponse Structure, Generation List, and Primary Result

## Lesson Objectives

After this lesson, you will be able to:

- Explain why the result from `ChatModel` is a `ChatResponse` rather than just a text string.
- Recognize response-level metadata and per-`Generation` metadata.
- Read the `Generation` list, `AssistantMessage` content, and the primary result using `getResult()`.
- Distinguish the primary result from all returned candidates.
- Handle empty responses, tool calls, finish reasons, and usage according to provider capabilities.
- Write services and tests based on the response structure rather than assuming every call returns only a piece of text.

## Why Understand the `ChatResponse` Structure?

When calling a chat model, an application usually cares about the answer content. However, the response can also contain multiple candidates, information about the model used, token usage, finish reason, per-generation metadata, or data for tool calling.

If you only extract a text string immediately after the call, the application misses useful information for controlling quality, cost, and operations. For example, the answer might be cut off due to hitting a token limit; a response might contain multiple candidates; or the assistant might request a tool call instead of answering the user directly.

Spring AI represents the chat result using `ChatResponse`. This is the high-level response object containing a list of `Generation` objects and shared response metadata. Each `Generation` represents a generated result, typically carrying an `AssistantMessage` along with its own metadata.

## Overall Structure of ChatResponse

You can visualize the structure as follows:

```mermaid
flowchart TD
    A[ChatResponse] --> B[results: List<Generation>]
    A --> C[ChatResponseMetadata]
    B --> D[Generation 0]
    B --> E[Generation 1]
    B --> F[Generation n]
    D --> G[AssistantMessage output]
    D --> H[Generation metadata]
    E --> I[AssistantMessage output]
    E --> J[Generation metadata]
    C --> K[Model, ID, usage, and shared metadata]
```

Main components:

| Component | Role | Common Contents |
|---|---|---|
| `ChatResponse` | Represents the response of a single chat model call. | List of generations and response-level metadata. |
| `getResults()` | Returns the list of generations. | One or more `Generation` objects, depending on the request and provider. |
| `getResult()` | Accesses the first generation as a convenient primary result. | A `Generation` or no result if the list is empty, depending on the version's implementation. |
| `Generation` | Represents a single generated result. | `AssistantMessage` and generation-specific metadata. |
| `getOutput()` | Gets the assistant content of the generation. | Text, tool calls, or other output data supported by the API. |
| `getMetadata()` | Gets metadata. | At the response level, includes model/usage info; at the generation level, may include finish reason or provider metadata. |

Commonly used classes and packages in Spring AI:

- `org.springframework.ai.chat.model.ChatResponse`
- `org.springframework.ai.chat.model.Generation`
- `org.springframework.ai.chat.messages.AssistantMessage`
- `org.springframework.ai.chat.metadata.ChatResponseMetadata`
- `org.springframework.ai.chat.metadata.ChatGenerationMetadata`

The API may change across releases. When implementing, verify the packages and accessors against the Spring AI version your project uses.

## `ChatResponse`: The Outer Response Wrapper

`ChatResponse` is the result returned from a `ChatModel` call. It contains the list of generations along with shared metadata provided by the adapter/provider.

Direct call example:

```java
Prompt prompt = new Prompt(
    new UserMessage("Briefly explain what a Spring Bean is.")
);

ChatResponse response = chatModel.call(prompt);
```

At this point, `response` is not yet text content. To read the answer, the application needs to access the generation and its corresponding output. To track the model or usage, the application reads metadata at the response level.

Even a successful response does not guarantee there is text to display. The model might return a tool call, the response might have no generations, or the provider might return content that does not match the task's expectations. Therefore, check the structure before using it.

## `Generation`: A Generated Result

`Generation` is an element in the `ChatResponse.getResults()` list. Each generation typically contains:

- **Output:** an `AssistantMessage` created by the model.
- **Metadata:** information attached to that generation, such as the finish reason or provider-supplied data.

Example of reading the first generation:

```java
Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();
String answer = output.getText();
```

`getResult()` is a convenience accessor to retrieve the first generation. If the application needs to iterate through all candidates, use `getResults()`.

Do not confuse a `Generation` with a token or a streaming chunk. A generation is a generated candidate/result in a synchronous response. A streaming chunk is a unit of data arriving over time in a stream, with its own lifecycle and processing API.

## Primary Result and `getResult()`

In the common case where there is only one generation, `getResult()` retrieves the result without accessing the list by index:

```java
ChatResponse response = chatModel.call(prompt);

if (response.getResults().isEmpty()) {
    throw new IllegalStateException("Model did not return any generations");
}

Generation primaryGeneration = response.getResult();
AssistantMessage primaryOutput = primaryGeneration.getOutput();
String answer = primaryOutput.getText();
```

Here, "primary result" means the first generation in response order and the result returned by the convenience API `getResult()`. Do not interpret it as the "best candidate" in terms of quality or correctness. If a provider returns multiple candidates, the ordering alone does not prove the first candidate is the most suitable for your business requirements.

When the application only needs text content, you can call `getText()` after checking the output. If the response contains a tool call or another output type, `getText()` may be empty or not contain the content the application expects. Always check both metadata and tool calls when the use case involves tools.

## Multiple Generation List

Some APIs/providers allow requesting multiple candidates in a single call, often via an option similar to `n`. When supported and properly configured, `ChatResponse.getResults()` can contain multiple `Generation` objects.

```java
List<Generation> generations = response.getResults();

for (int i = 0; i < generations.size(); i++) {
    Generation generation = generations.get(i);
    AssistantMessage output = generation.getOutput();

    System.out.println("Candidate " + i + ": " + output.getText());
}
```

The list may contain a single element if the provider/model does not support multiple candidates, or if the request only asked for one result. Do not assume all adapters support `n` or return the exact number of candidates requested.

If your application actually needs to select one candidate among multiple results, define clear selection criteria. For example, with structured output, you can parse each candidate and validate its schema, enums, and business rules. If multiple candidates are valid, you can pick one based on application-defined rules or let the user choose.

Do not select a candidate solely based on length or an unverified self-evaluation. For critical tasks, candidate selection still requires validation against authoritative data and rules.

## Output as `AssistantMessage`

`Generation.getOutput()` returns the assistant's message. For text answers, the content is usually read via `getText()`:

```java
AssistantMessage assistantMessage = response.getResult().getOutput();
String text = assistantMessage.getText();
```

However, an assistant message can carry additional information such as tool calls or metadata depending on the API and provider. Therefore, do not assume every assistant message is a complete text block ready to be displayed directly.

With tool calling, the model can return a request to invoke a tool. The application must detect the tool call, verify permissions and parameters, execute the corresponding callback or service, and send the tool result back into the conversation loop. A tool call is a request created by the assistant, not an execution result.

With structured output, the assistant content may contain JSON or a structure that a converter transforms into a Java type. After conversion, the application must still validate the data. `AssistantMessage` only represents the output; it does not certify that the data is valid for business use.

## ChatResponse-Level Metadata

`ChatResponse.getMetadata()` returns shared response metadata. Depending on the provider and adapter version, metadata may contain:

- Response or request ID from the provider.
- The actual model used.
- Usage information such as input tokens, output tokens, and total tokens.
- Rate limit info or other metadata if provided by the provider.

Example of reading metadata:

```java
ChatResponseMetadata metadata = response.getMetadata();

String responseId = metadata.getId();
String modelName = metadata.getModel();
Usage usage = metadata.getUsage();
```

Fields may be absent or unsupported by the provider. Do not assume `usage` is always present, especially with streaming or adapters that do not map all metadata. Accessor names on `Usage` may also vary across versions; verify the API for your release before recording token metrics.

Metadata is useful for operational observability. For example, the response ID helps correlate application logs with provider support records; the model name identifies the actual model used; and usage helps estimate costs. Avoid logging full prompts or user data just to record metadata.

## Generation-Level Metadata

Each generation can have its own metadata. One important piece of information is the finish reason: why the model stopped generating content.

Example of accessing it according to the metadata API of your version:

```java
ChatGenerationMetadata generationMetadata =
    response.getResult().getMetadata();

String finishReason = generationMetadata.getFinishReason();
```

Finish reason values depend on the provider. Common cases include:

| Meaning | Interpretation |
|---|---|
| Normal completion | The model finished the answer under normal conditions. |
| Limit reached | Output may be truncated due to token limits or service limits. |
| Tool call requested | The model ended its turn so the application can execute a tool. |
| Filtered or refused | The provider/model applied a safety policy or content filter. |
| Other or unknown | The adapter did not provide a reason or the provider uses a custom code. |

Do not compare finish reasons against a fixed set of strings assuming every provider uses the same values. Map provider codes to internal statuses if the application needs consistent logic across multiple models.

If the finish reason indicates the output was limited, the application can notify the user of an incomplete result or suggest breaking the task down. Do not silently use a truncated summary as if it were complete.

## Safely Reading Content and Metadata

A service can separate text extraction from response validation:

```java
public String extractPrimaryText(ChatResponse response) {
    if (response == null || response.getResults().isEmpty()) {
        throw new AiEmptyResponseException("Model returned no results");
    }

    Generation generation = response.getResult();
    if (generation == null || generation.getOutput() == null) {
        throw new AiEmptyResponseException("Generation has no assistant output");
    }

    String text = generation.getOutput().getText();
    if (text == null || text.isBlank()) {
        throw new AiEmptyResponseException("Model returned no text content");
    }

    return text;
}
```

`AiEmptyResponseException` is an application-defined exception. The code snippet illustrates null/empty checks before using text. For tasks that support tool calling or multimodality, do not immediately treat output without text as an error; classify the output according to the content type expected by the use case.

Provider calls can also fail by throwing exceptions due to timeouts, authentication errors, rate limits, or network errors. These failures are usually handled at the service/resilience layer; not all of them are represented as a `ChatResponse` with an error status.

## Using ChatClient When You Need Full ChatResponse

`ChatClient` can return simple content using `.content()`. When you need metadata or the entire generation list, use `.chatResponse()`:

```java
ChatResponse response = chatClient.prompt()
    .user("List three key points when using Spring Beans.")
    .call()
    .chatResponse();

if (response.getResults().isEmpty()) {
    throw new AiEmptyResponseException("No generations available");
}

String answer = response.getResult().getOutput().getText();
String model = response.getMetadata().getModel();
```

`.content()` is convenient when you only need the main content. `.chatResponse()` is suitable when the service needs usage, model, response ID, finish reason, or multiple candidates. Choose the API based on the data the business layer actually needs.

## Differences Between Synchronous Response and Streaming

`ChatResponse` is typically processed after a synchronous call completes. With streaming, the application receives partial results over time through a reactive stream, such as a `Flux` from `ChatClient.stream()` or `ChatModel.stream()`.

Do not confuse the `Generation` list in a completed response with the chunks in a stream. A chunk may contain only part of the content; metadata and usage may only appear in the final event or not be supported by the provider. If you need to aggregate into a final response, you must use the streaming mechanism appropriate for your Spring AI version.

## Testing ChatResponse

Unit tests can construct or mock a `ChatResponse` with sample generations to verify how the service handles:

- A response with one generation containing valid text.
- A response with multiple generations where the service selects the right candidate according to policy.
- A response with no generations.
- A generation with no output or empty text.
- Output containing a tool call instead of a text answer.
- Metadata missing usage or model ID.
- A finish reason indicating truncated content or a tool call request.
- The provider throwing an exception due to timeout, rate limit, or authentication error.

Test examples should not compare model-generated answers verbatim in integration tests. Instead, check response structure, finish status, required fields, and business criteria. For unit tests, use fixed response fixtures to test application processing logic.

When you need to verify real metadata, run separate integration tests against the deployed provider/model. Metadata can differ across adapters, so a fixture from one provider does not represent all providers.

## Observability and Error Handling in Production

Metadata fields can support logging and monitoring:

- Actual provider and model.
- Response ID or request ID.
- Token usage and estimated cost if sufficient data is available.
- Finish reason and generation count.
- Processing latency, error types, and retry counts.

Combine these fields with an internal request ID to trace a call across controller, service, and provider. Do not log API keys, authorization headers, or full sensitive user data.

If a response has no generations, the application should handle it according to the use case: retry with limits when the error may be transient, route to review when data is insufficient, or return an appropriate error. If the provider reports technical errors via exceptions, classify the error before deciding to retry. Never retry indefinitely and never forward raw internal errors directly to the user.

## Key Takeaways

- `ChatResponse` is the response object containing a list of `Generation` objects and shared metadata.
- `Generation` contains the `AssistantMessage` output along with generation-specific metadata.
- `getResults()` returns the list of candidates; `getResult()` is a convenient way to get the first generation.
- Primary result does not mean best candidate; if there are multiple candidates, the application needs clear selection criteria.
- `AssistantMessage.getText()` retrieves text content when the output is actually text; tool calls and other outputs must be handled by type.
- Response-level metadata may contain model, ID, and usage; generation-level metadata may contain finish reason.
- Check for empty responses, empty outputs, missing metadata, and provider exceptions before using results in business logic.
