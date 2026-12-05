# Roles of Prompt, Message, Generation, and ChatResponse

In the **SPRING_AI_CORE** module, a Spring Boot application invokes AI models through Spring AI abstractions such as `ChatModel` and `ChatClient`. To understand the data flowing through these APIs, it is necessary to distinguish four concepts: `Message` describes a single message in a conversation, `Prompt` encapsulates the input sent to the model, `Generation` represents a content option produced by the model, and `ChatResponse` is the overall response of the invocation.

These types form a structured data flow. Understanding their roles properly helps an application construct conversations, read results, leverage metadata, handle multiple response candidates, and distinguish complete responses from streaming data. This is also the foundation for implementing prompt templates, structured output, multimodality, provider selection, error handling, and observing non-deterministic output quality.

After this lesson, learners will be able to:

- Describe the relationship between `Message`, `Prompt`, `Generation`, and `ChatResponse`.
- Create a `Prompt` from messages with different roles and send it via `ChatModel`.
- Read the content and metadata of one or more `Generation` objects in a `ChatResponse`.
- Distinguish conversational results from prompt templates, streaming events, and provider invocation errors.
- Choose the appropriate abstraction level between `ChatModel` and `ChatClient` for each task.

## 1. Overview of the Data Flow

A chat request typically begins with messages prepared by the application. Spring AI bundles the messages along with model invocation options into a `Prompt`. `ChatModel` forwards the request to the configured provider and receives a `ChatResponse`. The response may contain one or more `Generation` objects; each generation holds the model-generated content, usually an `AssistantMessage`, along with its own metadata.

```mermaid
flowchart LR
    A[System message] --> D[Prompt]
    B[User message] --> D
    C[Conversation history] --> D
    D --> E[ChatModel]
    E --> F[AI provider]
    F --> G[ChatResponse]
    G --> H[Generation 1..N]
    H --> I[AssistantMessage + metadata]
```

| Component | Question the Component Answers | Primary Role |
|---|---|---|
| `Message` | Who is speaking and what is the content? | Represents one part of a conversation. |
| `Prompt` | What full request is the application sending? | Bundles messages and model invocation options. |
| `Generation` | What answer option did the model generate? | Represents a single generated result. |
| `ChatResponse` | What did the model call return? | Aggregates generations and response-level metadata. |

You can think of `Prompt` as the input package and `ChatResponse` as the output package. `Message` is the unit of content on the conversation side; `Generation` is the unit of result on the content-generation side. They are related to one another, but cannot be used interchangeably.

## 2. Message: The Conversational Message Unit

`Message` is the abstraction representing a message in a conversation with a model. A message has content and a message type, which indicates the role of that content in the chat context. Depending on the message type, the content can be text, media data, or information used for tool interaction.

### 2.1. Common Roles

Spring AI provides common message types in the `org.springframework.ai.chat.messages` package:

| Message Type | Meaning in Conversation | Usage Example |
|---|---|---|
| `SystemMessage` | Instructions or context set by the application for the model. | Defining the assistant's role, data scope, and how to handle missing evidence. |
| `UserMessage` | Content provided by the user. | Questions, requests, text, or media to analyze. |
| `AssistantMessage` | Content answered by the model or an assistant message in history. | A previous answer or a tool call request proposed by the model. |
| Tool response message | Result returned by the application after executing a requested tool. | Order lookup results or data from an internal service. |

Roles help the provider understand how to interpret each part of the conversation. The same piece of text can carry different meaning when sent under the system, user, or assistant role. For example, the sentence "Only answer based on the provided documents" placed in a `SystemMessage` is an application instruction; if placed in a `UserMessage`, it is a user request and carries different priority depending on how the provider handles roles.

Do not merge all content into one large string and lose role information. Separating messages preserves conversational structure, manages history, and protects instructions set by the application.

### 2.2. Creating Messages and Assembling a Prompt

The following example creates a request with a system message and a user message, then calls `ChatModel`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = List.of(
    new SystemMessage("You are a customer support assistant. Answer in English."),
    new UserMessage("Please explain standard delivery times.")
);

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
```

`SystemMessage` and `UserMessage` are two concrete implementations of `Message`. The message list is passed into `Prompt`, and then `ChatModel.call` sends the request to the configured model. `ChatModel` is the shared abstraction; application configuration determines the actual implementation/provider.

### 2.3. Conversation History Is an Ordered Sequence of Messages

To maintain multi-turn context, the application typically sends messages from previous turns together with the current request. Example:

```java
List<Message> conversation = List.of(
    new SystemMessage("You are a product consultation assistant."),
    new UserMessage("I need a computer for Java programming."),
    previousAssistantMessage,
    new UserMessage("How much memory should I prioritize?")
);

ChatResponse response = chatModel.call(new Prompt(conversation));
```

In the example, `previousAssistantMessage` is the assistant message saved from the previous turn. The application must manage ordering and only include in history content that belongs to the right conversation, the right user, and is still permitted for use. Resending history does not mean the model remembers previous turns on its own; the application is supplying the context again in the new request.

Long history can exceed context limits or increase token costs. Therefore, the application should limit the number of turns, summarize older portions when appropriate, and remove data that is no longer needed. Model-generated summaries also need verification if they contain information affecting subsequent decisions.

### 2.4. Messages Can Contain Media and Metadata

In multimodal requests, `UserMessage` can carry text content alongside media such as images. This allows users to send a question and a product photo in the same turn. Actual processing capabilities depend on the model and provider; not every model supports the same media types or size limits.

Messages can also carry additional metadata. Metadata helps pass structured or auxiliary information per the corresponding API. Arbitrary metadata should not be treated as security instructions or proof that content has been verified. The application must still verify data origin, access permissions, and data format before creating messages.

## 3. Prompt: The Request Package Sent to the Model

`Prompt` represents the input of a chat invocation. It typically includes a list of `Message` objects and may include `ChatOptions` to configure how content is generated. Thus, `Prompt` is not simply a text string. It holds the conversation structure and the options that the chat abstraction needs to pass to the model.

### 3.1. Prompt and PromptTemplate Are Two Different Concepts

Similar names can easily cause confusion:

- `Prompt` is the created request object ready to be sent to `ChatModel`.
- `PromptTemplate` is a tool for generating prompt content from a parameterized template. The template is populated with data before creating the complete request.

Example using `PromptTemplate`:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    Summarize the following document in at most {maxWords} words.
    Document:
    {document}
    """);

Prompt prompt = template.create(Map.of(
    "maxWords", 100,
    "document", documentText
));

ChatResponse response = chatModel.call(prompt);
```

Templates help reuse request structures and separate fixed instructions from variable data. `template.create(...)` produces a `Prompt` populated with values for the variables. If a variable is missing, misnamed, or the data is invalid, the application should detect it early instead of sending an incomplete request.

Do not inject untrusted data arbitrarily into system instructions. For user content or retrieved documents, clearly mark it as data to be analyzed. Prompts can guide the model, but do not replace backend authorization and validation checks.

### 3.2. ChatOptions Adjusts How the Call Runs

`Prompt` can carry `ChatOptions`, used to represent options such as model, temperature, output token limits, or provider-supported parameters. Parameter names and ranges may differ across providers. Some common options are standardized by the abstraction; others exist only in provider-specific configurations.

For example, temperature affects output diversity on models that support it. Lower values tend toward less variable results, but do not guarantee the answer is always accurate or identical. A token limit parameter can cause an answer to stop before finishing. Applications should inspect metadata/finish reason when available to detect cases where output was truncated.

When using `ChatClient`, applications can set default options or per-request options according to the Spring AI version's API. Clearly determine default configuration, per-request configuration, and how the provider resolves precedence when both sources provide values.

## 4. Generation: A Content Option Produced by the Model

`Generation` represents a single generated result within a chat response. The output of a generation is typically an `AssistantMessage`, containing the assistant content produced by the model. A generation can also carry its own metadata, such as finish reason or provider-specific details.

A generation is neither a single token nor an input message. It is one output candidate of the invocation. If the configuration asks for multiple candidates and the provider supports it, a single `ChatResponse` can contain multiple generations. If there is only one candidate, the list typically has just one element.

Example reading the first generation:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;

Generation generation = response.getResults().get(0);
AssistantMessage assistantMessage = generation.getOutput();
String answer = assistantMessage.getText();
```

Here:

- `response.getResults()` returns the list of generations.
- `generation.getOutput()` retrieves the generated assistant message.
- `assistantMessage.getText()` retrieves the text portion of the message.

In real-world applications, check that the results list is non-empty before accessing the first element. Do not assume every response contains text content: a result may contain a tool call request, multimodal content, or a special state depending on the model and task.

### 4.1. A Response Can Have Multiple Generations

When the model/provider supports generating multiple candidates, `ChatResponse` can contain multiple `Generation` objects. Each element is an independent candidate for the application to evaluate or select. For instance, a title suggestion task might request multiple candidates and display them for the user to choose from.

```java
for (Generation candidate : response.getResults()) {
    AssistantMessage message = candidate.getOutput();
    String candidateText = message.getText();
    // Pass candidateText through an evaluation step or display appropriately.
}
```

The ability to generate multiple candidates and the parameter controlling candidate count depend on the provider/model. If the application requires this feature, confirm that the provider in use supports it. Do not assume the list always has the exact requested count; the provider may cap, ignore, or not support the corresponding parameter.

### 4.2. Generation Metadata

Generation-level metadata provides information about a specific result. Depending on the provider and model, this information may include finish reason, content filter data, or other supplemental details. Examples of finish reasons include normal model completion, reaching a token limit, requesting a tool call, or being blocked by a content filter. Exact names and representations depend on the provider.

Applications should use metadata to understand output state. For example, if a result ended due to a token limit, the content may be incomplete; if there is a tool call request, the next step may be executing the tool under backend permissions and sending the result back to the model. Metadata does not prove an answer is accurate, and values not supported by the provider may be absent.

## 5. ChatResponse: Overall Response of the Invocation

`ChatResponse` is the result object returned by `ChatModel.call(Prompt)`. It combines the list of `Generation` objects and response-level metadata. Overall metadata can provide information such as the model, response ID, token usage, or other provider details, depending on the implementation.

Distinguishing the two metadata levels:

| Metadata Level | Attached To | Example Information |
|---|---|---|
| Generation metadata | A specific output candidate | Finish reason, content filter, or generation-specific details. |
| ChatResponse metadata | The entire request response | Model, response ID, token usage, or aggregate provider-supplied data. |

Example reading both content and metadata:

```java
ChatResponse response = chatModel.call(prompt);

if (response.getResults().isEmpty()) {
    throw new IllegalStateException("Model returned no generations");
}

Generation first = response.getResults().get(0);
String answer = first.getOutput().getText();

var responseMetadata = response.getMetadata();
var generationMetadata = first.getMetadata();

// Use metadata to record model, usage, or finish reason
// if the provider supplies the corresponding fields.
```

This snippet illustrates how to access both levels of metadata; exact field names must be checked against the Spring AI API and configured provider. Not every provider returns all fields. The application should handle missing metadata gracefully instead of assuming usage, model ID, or finish reason is always present.

### 5.1. Why Not Just Extract a String?

For a simple Q&A interface, an application might only need the text portion. However, reducing `ChatResponse` to a `String` too early causes the application to lose useful information:

- No longer knowing which provider/model produced the result.
- Difficulty tracking token usage and estimating costs.
- Inability to check the finish reason or output status.
- Inability to choose among multiple generations if present.
- Potentially missing tool calls or non-text content.

Therefore, retain `ChatResponse` in layers that need observability, evaluation, or decision-making. Only convert to a string at the boundary where the product truly only needs text, such as a simple answer API for the UI.

### 5.2. ChatClient Can Hide Some of the Response Structure

`ChatClient` provides a fluent API for conveniently building requests and reading results. Example:

```java
String answer = chatClient.prompt()
    .system("You are a Spring Boot technical assistant.")
    .user("Explain dependency injection.")
    .call()
    .content();
```

`content()` is suitable when the application only needs the text content of the default answer candidate. When you need access to the response structure, you can retrieve `ChatResponse` from the response spec:

```java
ChatResponse response = chatClient.prompt()
    .system("You are a Spring Boot technical assistant.")
    .user("Explain dependency injection.")
    .call()
    .chatResponse();
```

The convenience of `ChatClient` does not alter the meaning of the underlying objects. Underneath, the request is still represented as a prompt and the result still has the response/generation structure. Use `.content()` when a string is needed; use `ChatResponse` when metadata, multiple results, or advanced processing logic is needed.

## 6. Connecting the Components in a Conversation Turn

A basic chat turn can be described in these steps:

1. The application authenticates the user and prepares the required data.
2. The application creates `SystemMessage`, `UserMessage`, and appropriate history messages.
3. The messages are assembled into a `Prompt`, optionally accompanied by `ChatOptions`.
4. `ChatModel` sends the prompt to the configured provider.
5. The provider returns the result; Spring AI maps the result into a `ChatResponse`.
6. The application reads `Generation`, `AssistantMessage`, and required metadata.
7. The application validates the output, saves history if permitted, and decides the next response.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot App
    participant M as ChatModel
    participant P as AI Provider
    U->>A: Send question
    A->>A: Create Messages and Prompt
    A->>M: call(Prompt)
    M->>P: Forward request
    P-->>M: Generated content and metadata
    M-->>A: ChatResponse
    A->>A: Inspect Generation and output
    A-->>U: Processed answer
```

This processing loop is also where the application integrates other features. Prompt templates build input data; structured output converts content into typed data; streaming emits result parts over time; validators verify results; observability systems record metadata. These features share the same underlying data model while having their own processing workflows.

## 7. Distinguishing ChatResponse from Streaming and Errors

`ChatResponse` is typically understood as the response of a completed synchronous API call. With streaming, `StreamingChatModel` emits a stream of response parts over time (usually via `Flux<ChatResponse>`). Emitted items in the stream may contain only incremental content, not yet the completed final answer.

Example:

```java
Flux<ChatResponse> stream = streamingChatModel.stream(prompt);
```

The application can extract content from the chunks to display progressively. If you need to save the final answer, parse JSON, or perform a business action, wait for the stream to complete normally and then inspect the full result. Do not treat every streaming event as an independent complete `Generation`.

Provider call errors must also be distinguished from a `ChatResponse` containing content. Timeouts, authentication errors, rate limits, or network failures may be represented via exceptions or reactive stream error signals, depending on the API and provider. The application must handle these errors at the model invocation boundary. A response without generations, a generation with empty content, and a request throwing an exception are distinct situations that must be observed and handled explicitly.

## 8. Practical Considerations for Real-World Applications

### Maintain Clear Responsibility Boundaries

- `Message` holds the role and content of each part of the conversation.
- `Prompt` packages the request and options sent to the model.
- `Generation` describes each content option produced by the model.
- `ChatResponse` holds the overall results and metadata of the invocation.

Do not base business logic on the assumption that the model will always respond in a specific structure or role. Check the results list, content type, required fields, and data permissions before proceeding.

### Manage History and Sensitive Data

Only include messages necessary for the task in `Prompt`. History may contain personal information or secrets supplied by users; apply appropriate retention, masking, and access control policies. Do not include an account's entire history in every request without a business reason.

### Do Not Treat Metadata as Proof of Accuracy

Token usage, model ID, finish reason, or response ID help with measurement and investigation. They do not prove the generated content is correct. For answers involving policies, pricing, inventory, or transactions, the application must verify against authoritative data sources and validate business rules.

### Pay Attention to Provider Differences

Spring AI standardizes abstractions to reduce dependence on vendor-specific SDKs. However, how providers support roles, media, multiple generations, options, metadata, and tool calling can vary. When changing providers/models, re-verify `Prompt` behavior, message mapping, and returned data; do not rely on successful code compilation to conclude feature equivalence.

## 9. Checklist for Reading and Processing a ChatResponse

- [ ] Prompt contains the right messages, right roles, and right conversation order.
- [ ] Model invocation options match the configured model/provider.
- [ ] Application handles the case where `ChatResponse` has no generations.
- [ ] Each generation is read via its output message and checked for the expected content type.
- [ ] If multiple generations are present, the application clearly defines how to select or evaluate them.
- [ ] Generation-level and response-level metadata are distinguished; potentially absent fields are handled safely.
- [ ] Streaming is considered complete only when the stream terminates normally.
- [ ] Exceptions, timeouts, rate limits, and provider errors are handled separately from valid responses.
- [ ] Critical content is verified before being stored, displayed, or used for business actions.

By clearly understanding `Message`, `Prompt`, `Generation`, and `ChatResponse`, developers can work with Spring AI's input/output structure rather than seeing just a plain text string. This is the basis for building Spring Boot applications with clear conversations, intentional result management, effective metadata usage, and safe handling of situations arising from AI models.
